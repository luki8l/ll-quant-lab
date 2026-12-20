"""Studie 21, offline: Signal, Verzögerung, Einsatz, Kosten und Leihgebühr von Hand."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import vixkurve as v


def test_signal_und_luecke():
    t = pd.bdate_range("2020-01-01", periods=5)
    vix, drei = pd.Series([15.0, 20, 25, 18, 18], t), pd.Series([17.0, 20, np.nan, 19, 17], t)
    assert v.signal(vix, drei, t).tolist() == [1, 0, 0, 1, 0]  # gleich hoch zählt nicht, Lücke nimmt den Vortag


def test_handel_einen_tag_spaeter_mit_kosten():
    t = pd.bdate_range("2020-01-06", periods=7)  # Montag bis Dienstag der Folgewoche
    s = pd.Series([1.0, 1, 1, 0, 0, 1, 1], t)
    x, e = pd.Series(.10, t), pd.Series(1.0, t)
    y = v.strategie(x, e, s)
    assert y.iloc[:2].tolist() == [0, 0] and y.iloc[2] == pytest.approx(.099)  # Signal Montag wirkt ab Mittwoch
    assert y.iloc[3:5].tolist() == pytest.approx([.1, .1]) and y.iloc[5] == pytest.approx(-.001) and y.iloc[6] == 0
    assert v.strategie(x, e, s, 0).iloc[1] == pytest.approx(.099) and (v.strategie(x, e, None) == .1).all()


def test_einsatz_und_leihe():
    t = pd.DatetimeIndex(["2018-02-26", "2018-02-27", "2018-02-28"])
    assert v.einsatz(t, "svxy").tolist() == [.5, .5, 1] and v.einsatz(t, "vixm").tolist() == [.5] * 3
    r, c = pd.Series([.02, -.01, 0], t), pd.Series(.0001, t)
    assert v.ueber_cash(r, c, "svxy").tolist() == pytest.approx([.0199, -.0101, -.0001])
    assert v.ueber_cash(r, c, "vixm").iloc[0] == pytest.approx(-.0199 - .03 / 365)


def test_wochen_und_kennzahlen():
    t = pd.bdate_range("2020-01-03", periods=260)
    r = pd.Series(0.0, t)
    r.iloc[5] = -.5
    k = v.kurz(r, pd.Series(0.0, t))
    assert k["verlust"] == pytest.approx(-.5) and k["schlechtester_tag"] == [str(t[5].date()), -.5]
    assert v.woche(pd.Series([.1, .1], pd.DatetimeIndex(["2020-01-06", "2020-01-10"]))).iloc[0] == pytest.approx(.21)
