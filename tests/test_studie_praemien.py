import numpy as np
import pandas as pd
import pytest

from lab.studien import auktionen as A
from lab.studien import waehrung as W


def test_positionen_fenster_und_grenze():
    t = pd.bdate_range("2020-01-01", periods=30)
    p = A.positionen(t, pd.Series([t[10]]))
    assert list(p.iloc[4:17]) == [0, -1, -1, -1, -1, -1, -1, 1, 1, 1, 1, 1, 0]
    q = A.positionen(t, pd.Series([t[10], t[12]]))
    assert q.iloc[11] == 0 and q.iloc[13] == 1 and q.min() == -1 and q.max() == 1
    assert list(A.positionen(t, pd.Series([t[10]]), kurz=False).iloc[9:17]) == [0, 0, 1, 1, 1, 1, 1, 0]


def test_gewinn_kosten_und_leihe():
    t = pd.bdate_range("2020-01-01", periods=4)
    pos, u = pd.Series([-1.0, -1, 1, 0], t), pd.Series([.01, -.02, .03, .04], t)
    g = A.gewinn(pos, u)
    assert list(g) == pytest.approx([-.01 - 1e-4 - .005 / 252, .02 - .005 / 252, .03 - 2e-4, -1e-4])


def test_fenster_symmetrisch_um_den_schluss():
    t = pd.bdate_range("2020-01-01", periods=20)
    u = pd.Series(np.arange(20) / 1000, t)
    f = A.fenster(u, pd.Series([t[10]]))
    assert f["vor"].iloc[0] == pytest.approx((6 + 7 + 8 + 9 + 10) / 1000) and f["nach"].iloc[0] == pytest.approx((11 + 12 + 13 + 14 + 15) / 1000)


def welt(effekt: float, seed=0):
    r = np.random.default_rng(seed)
    t = pd.bdate_range("2002-01-01", "2026-11-30")
    auk = []
    for m in pd.period_range("2002-01", "2026-11", freq="M"):
        tage = t[t.to_period("M") == m]
        auk += [(tage[7], 10, False, 1e10), (tage[-4], 5, False, 1e10), (tage[-3], 7, True, 1e10), (tage[-5], 2, False, 1e10), (tage[8], 30, False, 1e10), (tage[6], 3, False, 1e10)]
    auk = pd.DataFrame(auk, columns=["tag", "jahre", "auf", "betrag"])
    ueber = {}
    for e, lz in A.ETFS.items():
        x = pd.Series(r.normal(0, .004, len(t)), t)
        p = A.positionen(t, auk.loc[auk["jahre"].isin(lz), "tag"])
        ueber[e] = x + effekt * p
    return ueber, auk


def test_auktion_vorteil_wird_gefunden_zufall_nicht():
    assert A.auswerten(*welt(.001))["urteil"] == "haelt"
    assert A.auswerten(*welt(0, 1))["urteil"] == "kippt"


def test_monatsende():
    t = pd.bdate_range("2020-01-01", "2020-02-28")
    f = A.monatsende(t)
    a = pd.DataFrame({"tag": [pd.Timestamp("2020-01-27"), pd.Timestamp("2020-01-23"), pd.Timestamp("2020-02-24")]})
    assert list(f(a)) == [True, False, True]


def test_gewichte_eq_und_varianten():
    z = pd.Series({"USD": .02, "EUR": .01, "JPY": 0, "GBP": .03, "CHF": .02, "AUD": .04, "NZD": .05, "CAD": .025, "NOK": .035, "SEK": .015})
    g = W.gewichte(z)
    assert g["USD"] == 0 and g["CHF"] == 0 and g["AUD"] == pytest.approx(1 / 9) and g["JPY"] == pytest.approx(-1 / 9) and (g != 0).sum() == 8
    d = W.gewichte(z, "drei")
    assert set(d[d > 0].index) == {"NZD", "AUD", "NOK"} and set(d[d < 0].index) == {"JPY", "EUR", "SEK"} and d.sum() == pytest.approx(0)
    o = W.gewichte(z, "ohne_dollar")
    assert o["USD"] == 0 and (o > 0).sum() == 4 and (o < 0).sum() == 4


def fx(effekt: float, seed=0):
    r = np.random.default_rng(seed)
    t = pd.bdate_range("1999-01-04", "2026-11-30")
    rate = {c: .01 + .01 * i for i, c in enumerate(W.WAEHRUNGEN + ["USD"])}
    rate["USD"] = .045
    Z = pd.DataFrame({c: v for c, v in rate.items()}, t)
    S = pd.DataFrame({c: np.exp(np.cumsum(r.normal(0, .003, len(t)) - (rate[c] - rate["USD"]) / 252 * (1 - effekt))) for c in W.WAEHRUNGEN}, t)
    S["USD"] = 1.0
    return S, Z


def test_carry_findet_eingebaute_praemie_und_keine_bei_uip():
    assert W.auswerten(*fx(1.0))["urteil"] == "haelt"
    assert W.auswerten(*fx(0.0, 3))["urteil"] == "kippt"


def test_monate_kein_blick_nach_vorn():
    S, Z = fx(1.0)
    m1 = W.monate(S, Z).loc[:"2010-12-31"]
    S2, Z2 = S.copy(), Z.copy()
    S2.loc["2011-01-03":] *= 3
    Z2.loc["2011-01-01":] = .2
    m2 = W.monate(S2, Z2).loc[:"2010-12-31"]
    pd.testing.assert_frame_equal(m1, m2)
