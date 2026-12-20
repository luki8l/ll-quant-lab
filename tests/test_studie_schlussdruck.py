import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from lab.studien import gamma as G
from lab.studien import rueckprall as R
from lab.studien import schlussdruck as S


def kette(tage, S0, strikes, verfall, sigma, oi):
    """Erfundene Kette ohne Zins: Preise nach Black und Scholes, Geld gleich Brief fast."""
    z = []
    for t in tage:
        for e in verfall:
            T = (e - t).days / 365
            if T < 0:
                continue
            for K in strikes:
                v = max(sigma * np.sqrt(T), 1e-9)
                d1 = np.log(S0 / K) / v + v / 2
                c = S0 * norm.cdf(d1) - K * norm.cdf(d1 - v)
                for art, p in (("call", c), ("put", c - S0 + K)):
                    z.append((t, e, K, art, max(p - .001, 0), p + .001, oi[art] if K == 100 else 0))
    return pd.DataFrame(z, columns=G.SPALTEN)


def test_gex_stimmt_mit_der_formel():
    tage = pd.bdate_range("2015-01-05", periods=10)
    kurs = pd.DataFrame({"close": 100.0, "dividend_amount": 0.0}, pd.bdate_range("2014-11-03", "2015-03-31"))
    zins = pd.Series(0.0, pd.period_range("2014-01", "2016-01", freq="M"))
    e = pd.Timestamp("2015-02-20")
    o = kette(tage, 100, range(80, 121, 2), [e], .2, {"call": 1000, "put": 3000})
    aus = dict(G.buecher(o, kurs, zins))
    assert len(aus) == 9 and tage[0] not in aus  # der erste Tag hat keinen Vortag
    t, v = tage[3], tage[2]
    ganz, rest = np.busday_count(v.date(), e.date()), np.busday_count(t.date(), e.date())
    w = .2**2 * (e - v).days / 365 * rest / ganz
    gamma = norm.pdf(np.sqrt(w) / 2) / (100 * np.sqrt(w))
    assert aus[t].gex(100, 0.0) == pytest.approx((1000 - 3000) * 100 * gamma * 100**2 * .01, rel=2e-3)
    assert abs(aus[t].gex(100, 1 / 13)) < abs(aus[t].gex(100, 0.0))  # mehr Zeit, weniger Gamma am Geld


def test_heute_verfallende_zaehlen_nur_vor_schluss():
    b = G.Buch(np.array([1.0]), np.array([np.log(100)]), np.array([.0001]), np.array([0.0]), np.array([1.0]))
    assert b.gex(100, 0.0) == 0 and b.gex(100, 1 / 13) > 0


def test_kippunkt_liegt_zwischen_puts_und_calls():
    b = G.Buch(np.array([-5.0, 5.0]), np.log([95.0, 105.0]), np.array([.001, .001]), np.array([5.0, 5.0]), np.array([6.0, 6.0]))
    assert b.kippunkt(99) == pytest.approx(100, abs=.3)
    assert b.gex(96, 0) < 0 < b.gex(104, 0)


def minuten(tag, kurse):
    return pd.DataFrame([(pd.Timestamp(tag), m, p, p + .1, p - .1, p) for m, p in kurse.items()], columns=["tag", "m", "open", "high", "low", "close"])


def test_marken_nutzen_nichts_aus_der_zukunft():
    k = {m: 100 + (m - 570) * .01 for m in range(570, 960)}
    a = S.marken(pd.concat([minuten("2020-01-06", k), minuten("2019-11-29", k)]))
    assert list(a.index) == [pd.Timestamp("2020-01-06")]  # halber Tag fällt weg
    z = a.iloc[0]
    assert z["vor930"] == pytest.approx(k[929]) and z["ein930"] == pytest.approx(k[931]) and z["ende"] == pytest.approx(k[959])
    assert z["hoch"] == pytest.approx(k[949] + .1)


def test_handel_richtung_und_kosten():
    i = pd.bdate_range("2020-01-06", periods=4)
    a = pd.DataFrame({"r930": [.01, -.01, .02, 0.0], "z930": [.001, -.002, .003, .004], "gex930": [-1.0, -1, 1, -1], "umsatz": 1.0, "schwankung": .015}, i)
    h = S.handel(a)
    assert list(h["brutto"]) == pytest.approx([.001, .002, .003]) and list(h["neg"]) == [True, True, False]
    assert list(h["netto"]) == pytest.approx([.0008, .0018, .0028]) and list(h["gross"]) == [False, False, True]
    g = S.tage({"a": h}, "netto", lambda x: x["neg"], i)
    assert list(g) == pytest.approx([.0008 / 3, .0018 / 3, 0, 0])


def test_unterschied_ist_der_abstand_der_mittel():
    r = np.random.default_rng(0)
    h = pd.DataFrame({"neg": r.random(4000) < .5}, pd.bdate_range("2005-01-03", periods=2000).repeat(2))
    h["brutto"] = r.normal(0, .001, 4000) + .0005 * h["neg"]
    d, t = S.unterschied(h)
    assert d == pytest.approx(h["brutto"][h["neg"]].mean() - h["brutto"][~h["neg"]].mean()) and t > 8


def tag_daten(n=400, seed=1):
    r = np.random.default_rng(seed)
    i = pd.bdate_range("2015-01-05", periods=n)
    c = 100 * np.exp(np.cumsum(r.normal(0, .01, n)))
    u = pd.DataFrame({"close": c, "high": c * (1 + r.random(n) * .01), "low": c * (1 - r.random(n) * .01), "volume": 1e6, "dividend_amount": 0.0}, i)
    return u, pd.Series(r.normal(0, 1e7, n), i), pd.Series(0.0, pd.period_range("2014-12", "2017-12", freq="M"))


def test_signal_schaut_nicht_in_die_zukunft():
    u, g, z = tag_daten()
    d = R.signale(u, g, z)
    u2, g2 = u.copy(), g.copy()
    u2.iloc[350:] *= 2
    g2.iloc[350:] = -5
    e = R.signale(u2, g2, z)
    for v in R.VARIANTEN:
        assert R.richtung(d, v).iloc[:350].equals(R.richtung(e, v).iloc[:350])


def test_gewinn_drei_tranchen_und_kosten():
    i = pd.bdate_range("2020-01-06", periods=6)
    d = pd.DataFrame({"ueber": [0, .01, .02, .03, .04, .05]}, i)
    s = pd.Series([1.0, 0, 0, 0, 0, 0], i)
    assert list(R.gewinn(d, s, 3, 0)) == pytest.approx([0, .01 / 3, .02 / 3, .01, 0, 0])
    assert R.gewinn(d, s, 3, .003).sum() == pytest.approx(.02 - 2 * .001)
    assert list(R.gewinn(d, s, 1, 0)) == pytest.approx([0, .01, 0, 0, 0, 0])
    assert list(R.je_kauf(d, s, 3)) == pytest.approx([.06])


def test_kauf_am_morgen_laesst_die_nacht_aus():
    i = pd.bdate_range("2020-01-06", periods=5)
    d = pd.DataFrame({"ueber": [0, .03, .02, .01, .05], "tagsueber": [0, .01, 0, 0, 0]}, i)
    s = pd.Series([1.0, 0, 0, 0, 0], i)
    assert R.morgen(d, s, 3).sum() == pytest.approx((.01 + .02 + .01) / 3 - 2 * R.KOSTEN / 3)


def test_newey_west_trifft_den_bekannten_wert():
    r = np.random.default_rng(3)
    x = r.normal(0, 1, 20000)
    b, t = R.nw(.1 + .5 * x + r.normal(0, 1, 20000), x)
    assert b == pytest.approx([.1, .5], abs=.03) and t[0] == pytest.approx(.1 * np.sqrt(20000), rel=.15)


def test_urteil_schlussdruck_erkennt_eingebauten_vorteil():
    r = np.random.default_rng(5)
    i = pd.bdate_range("2016-01-05", "2025-12-12")
    tafeln, wege = {}, {}
    for s in ("a", "b", "c"):
        a = pd.DataFrame({"schwankung": .01, "umsatz": 1e9}, i)
        neg = r.random(len(i)) < .5
        for m in S.ZEITEN.values():
            a[f"r{m}"], a[f"gex{m}"] = r.normal(0, .01, len(i)), np.where(neg, -1e8, 1e8) * (1 + r.random(len(i)))
            a[f"z{m}"] = np.sign(a[f"r{m}"]) * .001 * neg + r.normal(0, .002, len(i))
        a["vor930"], a["ende"] = 100.0, 100 * (1 + a["z930"])
        tafeln[s], wege[s] = a, pd.DataFrame(100.0, i, range(899, 960))
    assert S.auswerten(tafeln, wege)["urteil"] == "haelt"
    for a in tafeln.values():
        for m in S.ZEITEN.values():
            a[f"z{m}"] = r.normal(0, .002, len(i))
    assert S.auswerten(tafeln, wege)["urteil"] == "kippt"


def test_urteil_rueckprall_laeuft_durch():
    i = pd.bdate_range("2008-01-02", "2025-12-12")
    tafeln = {}
    for n, s in enumerate(("a", "b", "c")):
        r = np.random.default_rng(n)
        c = 100 * np.exp(np.cumsum(r.normal(.0002, .01, len(i))))
        u = pd.DataFrame({"close": c, "high": c * (1 + r.random(len(i)) * .01), "low": c * (1 - r.random(len(i)) * .01), "volume": 1e6, "dividend_amount": 0.0}, i)
        tafeln[s] = R.signale(u, pd.Series(r.normal(0, 1e7, len(i)), i), pd.Series(0.0, pd.period_range("2007-12", "2025-12", freq="M"))).assign(tagsueber=0.0)
    e = R.auswerten(tafeln)
    assert e["urteil"] == "kippt" and len(e["kennzahlen"]["varianten"]) == 24
