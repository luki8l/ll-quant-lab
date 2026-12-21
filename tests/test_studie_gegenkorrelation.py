"""Gegenrechnung 38 mit erfundenen Daten, ohne Netz."""
import itertools

import numpy as np
import pandas as pd

from lab.studien import gegenkorrelation as g


def test_korrelation_wie_pandas():
    rng = np.random.default_rng(3)
    r = pd.DataFrame(rng.normal(0, .01, (150, 4)) + rng.normal(0, .01, (150, 1)))
    k = g.mittlere_korrelation(r.to_numpy(), 20)
    paare = [r[a].rolling(20).corr(r[b]) for a, b in itertools.combinations(range(4), 2)]
    soll = pd.concat(paare, axis=1).mean(axis=1).to_numpy()
    assert np.isnan(k[:19]).all() and np.allclose(k[19:], soll[19:], atol=1e-10)


def test_anteil_und_depot_von_hand():
    tage = pd.bdate_range("2024-01-01", periods=4)
    kk = pd.Series([.5, .56, .66, .30], tage)
    kl = pd.Series([np.nan, .5, .5, .5], tage)
    h = g.anteil(kk, kl, [1.12, 1.20, 1.25])  # 0,56 > 0,56? nein; 0,66 > alle drei
    assert np.isnan(h.iloc[0]) and list(h.iloc[1:]) == [0, 1, 0]
    rm = pd.Series([.01, .02, -.01, .03], tage)
    d = g.depot(rm, pd.Series([0, .5, .5, 1.0], tage), 2)
    assert list(d["halten"]) == [0, .5, .5]
    assert np.allclose(d["depot"], [.02, -.005 - .5 * 2e-4, .015])
    d = g.depot(rm, pd.Series([1.0, 1.0, 0, 0], tage), 5)  # Start ungesichert: erster Tag kostet den ganzen Wechsel
    assert np.allclose(d["depot"], [-5e-4, 0, .03 - 5e-4]) and np.allclose(d["kurz"], [-.02 - 5e-4, .01, -5e-4])


def test_nw_ols():
    rng = np.random.default_rng(5)
    x = rng.normal(0, 1, 500)
    y = .3 + 2 * x + rng.normal(0, 1, 500)
    b, t = g.nw_ols(y, x)
    assert np.allclose(b, np.polyfit(x, y, 1)[::-1])
    b0, t0 = g.nw_ols(y, np.zeros((500, 0)), lags=0)
    e = y - y.mean()
    assert np.isclose(t0[0], y.mean() * 500 / np.sqrt(e @ e))
    ts = [g.nw_ols(rng.normal(0, 1, 400), rng.normal(0, 1, 400))[1][0] for _ in range(300)]
    assert .85 < np.std(ts) < 1.2 and np.mean(np.abs(ts) >= 2) < .1


def erfunden(effekt: float, seed: int) -> tuple:
    """Sektoren mit wechselnder Marktschwankung (Korrelation springt). Markt am Tag nach einem Signal um effekt schlechter."""
    rng = np.random.default_rng(seed)

    def teil(start: str, T: int, N: int) -> tuple[pd.DataFrame, pd.Series]:
        tage = pd.bdate_range(start, periods=T)
        vol = np.repeat(rng.choice([.004, .012], T // 25 + 1), 25)[:T]
        r = pd.DataFrame(vol[:, None] * rng.normal(0, 1, (T, 1)) + rng.normal(0, .01, (T, N)), tage)
        kk, kl = g.korrelationen(r, 20, 60)
        h = g.anteil(kk, kl, g.BEREICH).shift(1).fillna(0).to_numpy()
        return r, pd.Series(.0004 - effekt * h + rng.normal(0, .01, T), tage)

    er, spy = teil("2019-06-03", 1960, 9)
    fr, fm = teil("1985-01-02", 6000, 12)
    er.columns = g.SEKTOREN
    return lambda: (er, spy, fr, fm, [])


def test_effekt_wird_gefunden(monkeypatch):
    monkeypatch.setattr(g, "laden", erfunden(.006, 1))
    e = g.rechnen()
    assert e["urteil"] == "haelt"
    k = e["kennzahlen"]
    assert k["frage2_etf"]["2bp"]["alpha_jahr"] < k["frage2_etf"]["0bp"]["alpha_jahr"]
    assert k["signaltag"]["etf"]["unterschied"] < 0 and len(k["je_x"]["etf_0bp"]) == 26
    assert k["frage1_french_vor1998"]["0bp"]["bis"] <= "1998-11-30"
    assert k["nach_veroeffentlichung_etf_2bp"]["tage"] > 0


def test_zufall_wird_nicht_gefunden(monkeypatch):
    urteile = []
    for seed in range(4):
        monkeypatch.setattr(g, "laden", erfunden(0, 10 + seed))
        urteile.append(g.rechnen()["urteil"])
    assert urteile.count("haelt") == 0 and urteile.count("kippt") >= 3
