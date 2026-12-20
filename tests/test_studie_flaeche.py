"""Studie 20, offline mit erfundenen Optionen: Formeln, Auswahl, Gewinnrechnung."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import flaeche as f


def markt(iv=.20, echt=.20, tage=260, r=.03, seed=1, spanne=.0):
    """Ein ETF mit Schwankung `echt`, Optionen überall mit Volatilität `iv`, vier Verfallstage."""
    rng = np.random.default_rng(seed)
    t = pd.bdate_range("2015-01-02", periods=tage)
    S = 100 * np.exp(np.r_[0, np.cumsum(rng.normal(r / 252 - echt**2 / 504, echt / 252**.5, tage - 1))])
    verfall = pd.date_range("2015-01-16", periods=80, freq="7D")
    z = []
    for i, d in enumerate(t):
        for e in verfall[(verfall > d) & (verfall <= d + pd.Timedelta(days=110))]:
            T = (e - d).days / 365
            K = np.arange(60, 161, 1.0)
            for c in (True, False):
                p = f.preis(S[i] * np.exp(r * T), K, T, iv, np.exp(-r * T), c)
                z.append(pd.DataFrame({"date": d, "expiration": e, "strike": K, "type": "call" if c else "put", "bid": p * (1 - spanne), "ask": p * (1 + spanne)}))
    kurs = pd.DataFrame({"close": S, "dividend_amount": 0.0}, t)
    return f.Kette(pd.concat(z, ignore_index=True), kurs, pd.Series(r, pd.period_range("2014-01", "2017-12", freq="M")))


@pytest.fixture(scope="module")
def fair():
    return markt()


def test_formel_und_volatilitaet():
    assert float(f.preis(100, 100, 1, .2, 1, True)) == pytest.approx(7.9656, abs=1e-3)
    K = np.array([80.0, 100, 120])
    p = f.preis(102, K, .5, np.array([.3, .2, .25]), .99, K >= 102)
    assert f.vola(p, 102, K, .5, .99, K >= 102) == pytest.approx([.3, .2, .25], abs=1e-6)
    d = (f.preis(101, 100, .5, .2, .99, True) - f.preis(99, 100, .5, .2, .99, True)) / 2
    assert f.delta(100, 100, 100, .5, .2, .99, True) == pytest.approx(float(d), abs=1e-3)


def test_kette(fair):
    e = f.waehle(fair, 20, f.KURZ)
    assert 21 <= e - fair.tz[20] <= 45
    K, s, F, df, T = fair.kurve(20, e)
    assert F == pytest.approx(fair.S[20] * np.exp(.03 * T), rel=1e-4)
    assert fair.iv(20, 30) == pytest.approx(.2, abs=1e-3) and fair.iv(20, 90) == pytest.approx(.2, abs=1e-3)
    k25 = f.strike(fair, 20, e, -.25, False)
    assert abs(f.delta(fair.S[20], F, k25, T, .2, df, False) + .25) < .05


def test_faire_optionen_bringen_nichts(fair):
    """Volatilität im Preis gleich der echten: im Mittel kein Gewinn, klein gegen die Prämie."""
    tag, sig = f.handeln(fair)
    for b in f.BAUSTEINE:
        assert abs(f.woche(tag[b, "immer", "vor"]).mean()) < 4e-4, b
    assert sig["straddle"].notna().mean() > .95


def test_teure_optionen_bringen_etwas():
    k = markt(iv=.30, echt=.15, spanne=.01)
    tag, _ = f.handeln(k)
    g = {b: tag[b, "immer", "vor"].sum() for b in f.BAUSTEINE}
    assert all(g[b] > .005 for b in ("straddle", "put25", "call25", "kondor"))
    # Straddle: Prämie ungefähr 0,8 * S * (0,30 - 0,15) * Wurzel(T) je Woche, ein Viertel des Kapitals
    _, sig = f.handeln(k)
    T = 30 / 365
    assert g["straddle"] == pytest.approx(len(sig) * .25 * .8 * .15 * T**.5, rel=.2)
    assert all(tag[b, "immer", "nach"].sum() < g[b] for b in f.BAUSTEINE)


def test_kalender_ist_beim_start_vega_neutral(fair):
    e1, e2 = f.waehle(fair, 20, f.KURZ), f.waehle(fair, 20, f.LANG)
    t = f.beine(fair, 20, "kalender", e1, e2)
    v = sum(q * f.vega(fair.kurve(20, e)[2], K, fair.kurve(20, e)[4], .2, fair.kurve(20, e)[3]) for e, K, _, q in t)
    assert abs(v) < 1e-2


def test_signale_und_flaeche(fair):
    x = f.flaechen(fair)
    g = np.array(x["vola"][10]).reshape(len(f.TAGE), len(f.MONEY))
    assert g[1, 4] == pytest.approx(200, abs=2) and g[3, 1] == pytest.approx(200, abs=4) and g[5, 0] == -1
    rng = np.random.default_rng(0)
    m = rng.normal(0, .02, 2000)
    a, t, b = f.alpha(.001 + .5 * m + rng.normal(0, .005, 2000), m)
    assert b == pytest.approx(.5, abs=.02) and a == pytest.approx(.052, abs=.015) and t > 5


def test_dividenden_aus_yahoo(monkeypatch):
    t = pd.bdate_range("2020-01-01", periods=6)
    roh = pd.Series([100.0, 101, 100, 102, 103, 101], t)
    fak = pd.Series([(1 - 2 / 101) * (1 - 1 / 102)] * 2 + [1 - 1 / 102] * 2 + [1.0] * 2, t)  # 2 Dollar am dritten, 1 Dollar am fünften Tag
    monkeypatch.delenv("OPTIONEN_ORT", raising=False)
    monkeypatch.setattr(f.w, "yahoo", lambda s, b: pd.DataFrame({"Close": roh * fak if b else roh}))
    assert f.dividenden("iwm").tolist() == pytest.approx([0, 0, 2, 0, 1, 0], abs=1e-9)


def test_streng_ohne_stoerung_gleich_und_mit_dividende_schlechter(fair):
    e1 = f.waehle(fair, 20, f.KURZ)
    t = f.beine(fair, 20, "call25", e1, None)
    _, nach, streng = f.lauf(fair, 20, fair.letzter[e1], t)
    assert streng == pytest.approx(nach, abs=2e-5)  # Optionen und ETF laufen hier gleichzeitig, keine Dividende
    i = 20 + 5
    tief = [(e1, 80.0, True, -1.0)]
    alt = fair.D
    fair.D = alt.copy()
    fair.D[i] = 1.5
    _, nach, streng = f.lauf(fair, 20, fair.letzter[e1], tief)
    fair.D = alt
    assert (nach - streng).sum() == pytest.approx((1.5 - 80 * .03 * fair.T(i - 1, e1)) / fair.S[20], abs=2e-3)
