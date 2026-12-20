import numpy as np
import pandas as pd
import pytest

from lab.studien import eindeckung as E


def test_split_wird_erkannt_und_echter_absturz_nicht():
    t = pd.bdate_range("2020-01-01", periods=200)
    close = pd.DataFrame({"A": 100.0, "B": 100.0}, t)
    close.loc[t[50]:, "A"] = 50.5  # Split 2:1 mit +1 % am Tag
    close.loc[t[50]:, "B"] = 50.0  # echter Absturz, Aktienzahl bleibt
    shares = pd.DataFrame({"A": 1e6, "B": 1e6}, t)
    shares.loc[t[80]:, "A"] = 2e6
    r, n = E.tagesrenditen(close, shares)
    assert n == 1 and r.loc[t[50], "A"] == pytest.approx(.01) and r.loc[t[50], "B"] == pytest.approx(-.5)


def test_gruppen_und_gewichte():
    dtc = pd.Series(np.arange(100.0), [f"S{i}" for i in range(100)])
    g = E.bilden(dtc)
    assert g.sum() == pytest.approx(0) and g[:10].sum() == pytest.approx(1) and g[-10:].sum() == pytest.approx(-1) and (g[10:90] == 0).all()
    v = E.bilden(dtc, pd.Series(np.r_[np.full(10, 1.0), np.ones(80), np.r_[np.full(9, 1.0), 91]], dtc.index))
    assert v.iloc[-1] == pytest.approx(-.91)


def test_signal_nimmt_nur_gemeldete_stichtage():
    t = pd.bdate_range("2020-01-01", "2020-03-31")
    close = pd.DataFrame({f"S{i}": 10.0 for i in range(60)}, t)
    cap = close * 1e9
    si = pd.DataFrame([(pd.Timestamp(d), f"S{i}", i * 1.0 + k, 1e5, 1e6) for k, d in enumerate(["2020-01-15", "2020-01-31", "2020-02-14", "2020-02-28"]) for i in range(60)], columns=["settlement", "symbol", "days_to_cover", "short_shares", "avg_daily_volume"])
    sig, _ = E.signale(si, close, cap, E.monatsenden(t))
    e = pd.Timestamp("2020-02-28")
    assert sig[e]["S0"] == 2.0  # Stichtag 14.2., nicht 28.2.


def welt(effekt, seed=0):
    rng = np.random.default_rng(seed)
    t = pd.bdate_range("2017-12-01", "2026-10-15")
    n = 300
    namen = [f"S{i}" for i in range(n)]
    dtc = rng.uniform(0, 20, n)
    r = pd.DataFrame(rng.normal(.0003, .02, (len(t), n)) - effekt * (dtc - 10) / 10 * .001, t, namen)
    close = (1 + r).cumprod() * 50
    cap = close * 1e8
    st = [d for d in pd.date_range("2017-12-15", "2026-09-30", freq="SMS")]
    si = pd.DataFrame([(d, s, dtc[i] + rng.normal(0, 1), 1e5, 1e6) for d in st for i, s in enumerate(namen)], columns=["settlement", "symbol", "days_to_cover", "short_shares", "avg_daily_volume"])
    sig, gross = E.signale(si, close, cap, E.monatsenden(t))
    return r, sig, gross


def fak():
    i = pd.period_range("2017-01", "2026-12", freq="M")
    r = np.random.default_rng(9)
    return pd.DataFrame(r.normal(0, .03, (len(i), 7)), i, ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF", "Mom"])


def test_eingebauter_vorteil_gefunden_zufall_nicht():
    assert E.auswerten(*welt(1.0), fak())["urteil"] == "haelt"
    assert E.auswerten(*welt(0.0, 2), fak())["urteil"] == "kippt"


def test_monat_ohne_blick_nach_vorn():
    t = pd.bdate_range("2020-01-01", periods=40)
    r = pd.DataFrame({"A": 0.01}, t)
    a, b = t[10], t[20]
    assert E.monat(r, a, b)["A"] == pytest.approx(1.01**10 - 1)
