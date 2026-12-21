"""Gegenprüfung Faktor-Momentum mit erfundenen Daten, ohne Netz."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import gegenfaktormomentum as g

MONATE = pd.period_range("1926-07", "2024-12", freq="M")


def doku(namen: list[str], **neu) -> pd.DataFrame:
    return pd.DataFrame({"Acronym": namen, "Cat.Signal": "Predictor", "Cat.Economic": "value"} | neu)


def french(seed: int = 1) -> tuple[pd.DataFrame, pd.DataFrame]:
    x = pd.DataFrame(np.random.default_rng(seed).normal(0, 4, (len(MONATE), 6)), MONATE, g.FF5)
    return x.loc["1963-07":], x[g.FF3]


def test_von_hand():
    m = pd.period_range("2000-01", "2001-03", freq="M")
    s0 = [1.0] * 12 + [3.0, -1.0, 2.0]
    s1 = [np.nan, np.nan] + [-1.0] * 13
    s2 = [1.0] * 11 + [0.0, 5.0, 1.0, 1.0]  # Rendite genau null im Vormonat heißt kurz
    r = pd.DataFrame({"S0": s0, "S1": s1, "S2": s2}, m)
    z, pos = g.seiten(r)
    assert z["S0"].tolist() == [False] * 12 + [True] * 3 and z["S1"].tolist() == [False] * 14 + [True]
    assert pos["ein"].loc["2001-01", "S2"] == -1 and pos["zwoelf"].loc["2001-01", "S2"] == 1
    s = g.strategien(r, z, pos)
    assert s["n"].tolist() == [2, 2, 3]
    assert s["ein"].tolist() == pytest.approx([(3 - 5) / 2, (-1 + 1) / 2, (-2 + 1 + 1) / 3])
    assert s["zwoelf"].tolist() == pytest.approx([(3 + 5) / 2, (-1 + 1) / 2, (2 + 1 + 1) / 3])
    assert s["hang"].tolist() == pytest.approx([(3 + 5) / 2, (-1 + 1) / 2, (2 + 1 + 1) / 3])


def test_luecke_beginnt_neu():
    m = pd.period_range("2000-01", "2002-12", freq="M")
    x = np.ones(len(m))
    x[15] = np.nan
    z, _ = g.seiten(pd.DataFrame({"A": x}, m))
    assert z["A"].sum() == (15 - 12) + (len(m) - 16 - 12)


def test_auswahl():
    m = pd.period_range("2000-01", "2015-12", freq="M")
    r = pd.DataFrame(1.0, m, ["A", "Mom12m", "IndMOM", "Res", "Kurz", "Fremd"])
    r.loc[: "2006-12", "Kurz"] = np.nan
    doc = doku(["A", "Mom12m", "IndMOM", "Res", "Kurz", "Fremd"], **{"Cat.Economic": ["value", "x", "y", "Residual Momentum", "value", "value"],
                                                                  "Cat.Signal": ["Predictor"] * 5 + ["Placebo"]})
    f, weg = g.auswahl(r, doc)
    assert list(f.columns) == ["A"] and weg["momentum_in_daten"] == ["IndMOM", "Mom12m", "Res"]
    assert weg["momentum_nur_kategorie"] == ["Res"] and weg["unter_120_monate"] == ["Kurz"] and weg["nicht_predictor"] == ["Fremd"]


def test_breit():
    lang = pd.DataFrame({"date": pd.to_datetime(["2000-01-31", "2000-03-31", "2000-01-31"]), "signalname": ["A", "A", "A"], "port": ["LS", "LS", "01"], "ret": [1.0, 2.0, 9.0]})
    w = g.breit(lang)
    assert len(w) == 3 and w["A"].iloc[0] == 1 and np.isnan(w["A"].iloc[1])


def test_newey_west_wie_statsmodels():
    sm = pytest.importorskip("statsmodels.api")
    rng = np.random.default_rng(3)
    x = rng.normal(0, 1, (300, 3))
    y = .2 + x @ [.5, -.3, 0] + np.convolve(rng.normal(0, 1, 304), np.ones(5) / 2, "valid")
    b, t = g.ols_nw(y, x)
    f = sm.OLS(y, sm.add_constant(x)).fit(cov_type="HAC", cov_kwds={"maxlags": 6, "use_correction": False})
    assert b == pytest.approx(f.params) and t == pytest.approx(f.tvalues)


def test_eingebauter_effekt_wird_gefunden():
    rng = np.random.default_rng(7)
    e = rng.normal(0, 3, (len(MONATE), 30))
    x = np.zeros_like(e)
    for i in range(1, len(MONATE)):
        x[i] = .2 * x[i - 1] + e[i]
    r = pd.DataFrame(x, MONATE, [f"S{i}" for i in range(30)])
    out = g.auswerten(r, doku(list(r.columns)), *french())
    assert out["urteil"] == "haelt" and out["kennzahlen"]["nachbau_1963_2024"]["alpha"]["ein"]["t"] > 4
    assert out["kennzahlen"]["anteil_t2_1963_2024"]["ein"]["anteil_t2"] > .5


def test_reiner_zufall_mit_hang_wird_nicht_gefunden():
    rng = np.random.default_rng(11)
    r = pd.DataFrame(.5 + rng.normal(0, 3, (len(MONATE), 30)), MONATE, [f"S{i}" for i in range(30)])
    out = g.auswerten(r, doku(list(r.columns)), *french())
    k = out["kennzahlen"]["nachbau_1963_2024"]
    assert k["lage"]["ein"]["mittel_jahr"] > 0 and k["lage"]["hang"]["t"] > 5  # meist lang, der Hang erklärt das
    assert abs(k["alpha"]["ein"]["t"]) < 2 and abs(out["kennzahlen"]["vorher_1927_1963"]["alpha"]["ein"]["t"]) < 2 and out["urteil"] == "kippt"
    assert out["kennzahlen"]["seitenwechsel_1963_2024"]["ein"]["anteil_monate"] == pytest.approx(.5, abs=.03)
