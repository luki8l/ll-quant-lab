import numpy as np
import pandas as pd
import pytest

from lab.studien import leerfluss as L


def test_anteil_fuenf_tage():
    t = pd.bdate_range("2020-01-01", periods=6)
    s = pd.DataFrame({"A": [1, 2, 3, 4, 5, 6.0]}, t)
    tot = pd.DataFrame({"A": [10, 10, 10, 10, 0, 10.0]}, t)
    q = L.anteil(pd.concat({"short": s, "total": tot}, axis=1))
    assert np.isnan(q["A"].iloc[2]) and q["A"].iloc[4] == pytest.approx(.25) and q["A"].iloc[5] == pytest.approx((.2 + .3 + .4 + .6) / 4)


def test_tranche_haelt_tage_zwei_bis_einundzwanzig():
    t = pd.bdate_range("2020-01-01", periods=40)
    tr = pd.DataFrame(0.0, t, ["A", "B"])
    tr.iloc[5] = [1.0, -1.0]
    r = pd.DataFrame({"A": .01, "B": 0.0}, t)
    d = L.depot(tr, r, handel=0, leihe=0)
    assert (d["brutto"].iloc[:7] == 0).all() and d["brutto"].iloc[7] == pytest.approx(.01 / 20) and d["brutto"].iloc[26] == pytest.approx(.01 / 20) and d["brutto"].iloc[27] == 0


def test_gruppen_gleich_gewichtet():
    t = pd.bdate_range("2020-01-01", periods=2)
    sig = pd.DataFrame(np.tile(np.arange(100.0), (2, 1)), t, [f"S{i}" for i in range(100)])
    tr = L.tranchen(sig, sig.notna())
    assert tr.iloc[0, :20].sum() == pytest.approx(1) and tr.iloc[0, -20:].sum() == pytest.approx(-1) and (tr.iloc[0, 20:80] == 0).all()


def welt(effekt, seed=0):
    rng = np.random.default_rng(seed)
    t = pd.bdate_range("2018-08-01", "2026-10-21")
    n = 250
    namen = [f"S{i}" for i in range(n)]
    sig = pd.DataFrame(rng.uniform(.2, .7, (len(t), n)), t, namen).rolling(20, min_periods=1).mean()
    r = pd.DataFrame(rng.normal(.0003, .015, (len(t), n)), t, namen) - effekt * (sig.shift(2) - .45) * .01
    return sig, r


def fak(t):
    r = np.random.default_rng(7)
    return pd.DataFrame(r.normal(0, .01, (len(t), 7)), t, ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF", "Mom"])


def test_vorteil_gefunden_zufall_nicht():
    sig, r = welt(1.0)
    assert L.auswerten(L.tranchen(sig, sig.notna()), r, fak(r.index))["urteil"] == "haelt"
    sig, r = welt(0.0, 3)
    assert L.auswerten(L.tranchen(sig, sig.notna()), r, fak(r.index))["urteil"] == "kippt"
