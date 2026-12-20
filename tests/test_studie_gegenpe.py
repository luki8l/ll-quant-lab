import numpy as np
import pandas as pd
import pytest

from lab.studien import gegenpe as g


def reihe(werte, start="2011-12"):
    return pd.Series(np.asarray(werte, float), pd.period_range(start, periods=len(werte), freq="M"))


def test_von_hand():
    """Zwei Tranchen, Einsatz 2, Kosten 1 %, Zins 1 % im Monat, Aufschlag 12 % im Jahr."""
    korb, rf = reihe([0, .10, -.05, .2]), reihe([0, .01, .01, .01])
    b = g.kassenbuch(korb, rf, korb.index[0], einsatz=2, kosten=.01, aufschlag=.12, n=2)
    # t0: kauf 1, kasse 1-1.01=-.01, ek .99
    assert b["ek"].iloc[0] == pytest.approx(.99)
    # t1: wert 1.1, kasse -.01*1.02; ek 1.0898; kauf 1.0898
    k1 = -.0102 - 1.0898 * 1.01
    assert b["ek"].iloc[1] == pytest.approx(1.1 + 1.0898 + k1)
    # t2: tranche 0 = 1.045 verkauft, tranche 1 = 1.0898*.95
    k2 = k1 * 1.02 + 1.045 * .99
    e2 = 1.0898 * .95 + k2
    assert b["ek"].iloc[2] == pytest.approx(1.0898 * .95 + e2 + k2 - e2 * 1.01)
    assert b["buch"].iloc[2] == pytest.approx(1.0898 + e2 + k2 - e2 * 1.01)


def test_beide_wege_gleich():
    z = np.random.default_rng(1)
    korb, rf = reihe(z.normal(.01, .06, 200)), reihe(np.full(200, .002))
    a = g.kassenbuch(korb, rf, korb.index[0], kosten=.005)["ek"].to_numpy()
    b = g.schnell(korb.to_numpy()[:, None], rf.to_numpy(), 2.0, .005, .005)[:, 0]
    assert np.allclose(a, b[: len(a)])


def test_ohne_schwankung_gleich_zins():
    """Bringt der Korb genau den Zins, bringt auch das Depot den Zins, egal mit welchem Einsatz."""
    korb = rf = reihe(np.full(170, .003))
    e = g.kassenbuch(korb, rf, korb.index[0], aufschlag=0)["ek"]
    assert g.pa(g.monatsrenditen(e, g.VON, e.index[-1])) == pytest.approx(1.003**12 - 1)


def test_pleite():
    korb = reihe(np.r_[0, np.full(60, .01), -.9, np.zeros(20)])
    b = g.kassenbuch(korb, reihe(np.zeros(len(korb))), korb.index[0])
    assert b["pleite"].iloc[-1] and len(b) == 62


def test_ziehung_und_tief():
    for fest in (True, False):
        i = g.ziehung(120, 500, 12, fest, np.random.default_rng(0))
        assert i.shape == (120, 500) and i.min() >= 0 and i.max() < 120
        assert 8 < 120 / ((np.diff(i, axis=0) % 120 != 1).sum(0).mean() + 1) < 15
    assert g.tief(reihe([.1, -.5, .2]))[0] == pytest.approx(-.5)


def test_nachgestellt():
    """Einsatz bleibt bei 2, ohne Kosten gleich der Formel 2r - z, sobald voll."""
    z = np.random.default_rng(4)
    korb, rf = reihe(z.normal(.01, .05, 150)), reihe(np.full(150, .002))
    b = g.nachgestellt(korb, rf, korb.index[0], aufschlag=0)
    assert np.allclose(b["hebel"].iloc[48:], 2)
    r = (b["ek"] / b["ek"].shift(1) - 1).iloc[49:]
    assert np.allclose(r, 2 * korb.iloc[49:] - .002)
