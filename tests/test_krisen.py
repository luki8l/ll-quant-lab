"""Krisen-Simulator, offline: Anleiheformel, Nähte und Verlauf von Hand nachgerechnet."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import krisen as k


def monate(n, start="2000-01-31"):
    return pd.date_range(start, periods=n, freq="ME")


def test_anleihe():
    z = pd.Series([5.0, 5.0, 6.0, 4.0], monate(4))
    r = k.anleihe(z)
    assert r.iloc[1] == pytest.approx(.05 / 12, abs=2e-4)  # Zins unverändert: nur der Kupon
    assert r.iloc[2] == pytest.approx(-.0744 + .05 / 12, abs=.002) and r.iloc[3] > .16


def test_naht_ohne_luecke_und_ohne_doppelte():
    a, b = pd.Series(1.0, monate(10)), pd.Series(2.0, monate(12))
    x = k.stueckeln([("2000-04-30", a), (None, b)])
    assert x.tolist() == [1] * 4 + [2] * 8 and not x.index.duplicated().any()


def test_verlauf():
    t = monate(4)
    r = pd.DataFrame({"aktien": [.5, -.5, .1, .1], "cash": [0, 0, 0, .0], "preise": [0, .1, 0, 0]}, t)
    v = k.verlauf(r, {"aktien": .5, "cash": .5}, "2000-01", 3)
    assert v.tolist() == pytest.approx([100, 75, 78.75, 82.6875])
    assert k.verlauf(r, {"aktien": 1}, "2000-01", 2, real=True).tolist() == pytest.approx([100, 50 / 1.1, 55 / 1.1])


def test_weltbank_liest_die_richtige_spalte(tmp_path):
    pytest.importorskip("openpyxl")
    t = pd.DataFrame([["World Bank", None, None], ["", "Energy", "Total Index"], ["", "iENERGY", "iTOTAL"], ["1960M01", 1, 10], ["1960M02", 2, 11]])
    t.to_excel(tmp_path / "x.xlsx", sheet_name="Monthly Indices", header=False, index=False)
    s = k.weltbank((tmp_path / "x.xlsx").read_bytes())
    assert s.tolist() == [10, 11] and str(s.index[0].date()) == "1960-01-31"


def test_fed_und_tagestief():
    s = k.fed(b'"Series Description","3-month"\n"Time Period","RIFSGFSM03_N.M"\n1934-01,0.72\n1934-02,0.62\n1934-03,ND\n')
    assert s.tolist() == [.72, .62] and str(s.index[0].date()) == "1934-01-31"
    t = pd.bdate_range("2000-01-03", "2004-12-31")
    x = pd.Series(100.0, t)
    x["2001-01-15"] = 200
    x["2002-06-03"], x["2004-10-01"] = 80, 10  # das zweite Tief liegt nach den 36 Monaten
    assert k.tagestief(x, "2000-12") == pytest.approx(-.6)


def test_bauen_ohne_luecken():
    t = monate(30, "1959-01-31")
    sh = pd.DataFrame({"SP500": np.linspace(100, 130, 30), "Dividend": [12.0] * 20 + [np.nan] * 10, "Long Interest Rate": 5.0}, t)
    eins = pd.Series(np.linspace(1, 2, 30), t)
    k_ab, k.AB = k.AB, "1959-02-28"
    r = k.bauen(sh, eins, eins, eins[t >= "1960-01-31"], pd.Series(6.0, t[5:]), eins)
    k.AB = k_ab
    assert len(r) == 29 and r.notna().all().all()
    assert r["cash"].iloc[4] == 0 and r["cash"].iloc[5] == pytest.approx(.005)
    assert r["aktien"].iloc[-1] == pytest.approx((130 + 1) / sh["SP500"].iloc[-2] - 1)


def test_gold_amtlich():
    g = k.amtlich(pd.Series([17.06, 17.06, 37.0], pd.to_datetime(["1931-06-30", "1940-01-31", "1968-03-31"])))
    assert g.tolist() == [20.67, 35.0, 37.0]
