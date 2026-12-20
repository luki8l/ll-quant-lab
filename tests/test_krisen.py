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
