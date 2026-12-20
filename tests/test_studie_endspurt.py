import numpy as np
import pandas as pd
import pytest

from lab.studien import endspurt as E


def kerzen(tag, preise, umsatz=100.0):
    return pd.DataFrame([(pd.Timestamp(tag), m, p, p, umsatz) for m, p in preise.items()], columns=["tag", "m", "open", "close", "volume"])


def test_marken_zeiten_und_einstieg():
    a = {m: 100.0 + (m - 570) * .01 for m in range(570, 960)}
    b = {m: 50.0 for m in range(570, 960)}
    x = E.marken(pd.concat([kerzen("2020-01-06", a), kerzen("2020-01-07", b)]))
    z = x.loc["2020-01-06"]
    assert z["vor930"] == pytest.approx(a[929]) and z["ein930"] == pytest.approx(np.mean([a[m] for m in range(930, 935)]))
    assert z["ende"] == pytest.approx(a[959]) and z["eroeffnung"] == pytest.approx(a[570]) and z["w959"] == pytest.approx(a[959])
    assert x.loc["2020-01-07", "vortag"] == pytest.approx(a[959]) and np.isnan(z["vortag"])


def test_alter_kurs_zaehlt_nicht():
    a = {m: 10.0 for m in list(range(570, 900)) + list(range(935, 960))}
    z = E.marken(kerzen("2020-01-06", a)).iloc[0]
    assert np.isnan(z["vor930"]) and np.isnan(z["ein930"])


def test_split_wird_erkannt():
    v = pd.Series([400.0, 100, 100, 100, 30])
    e = pd.Series([100.5, 70, 99, 49.8, 20])
    assert list(E.split(v, e)) == [True, False, False, True, True]


def test_mitglieder_zeitpunkt():
    liste = pd.DataFrame({"ticker": ["A", "B", "B"], "start_date": pd.to_datetime(["2016-01-01", "2016-01-06", "2016-01-11"]), "end_date": pd.to_datetime([None, "2016-01-07", None])})
    m = E.mitglieder(liste, pd.bdate_range("2016-01-04", "2016-01-12"))
    assert m["A"].all() and list(m["B"]) == [False, False, True, True, False, True, True]


def test_tagesgewinn_seiten_und_kosten():
    i = pd.bdate_range("2020-01-06", periods=2)
    r = pd.DataFrame(np.tile(np.arange(200.0), (2, 1)), i)
    dann = pd.DataFrame(np.tile(np.where(np.arange(200) < 20, .01, np.where(np.arange(200) >= 180, -.01, 0.0)), (2, 1)), i)
    x = E.tagesgewinn(r, dann, .10)
    assert list(x["brutto"]) == pytest.approx([.01, .01]) and list(x["netto"]) == pytest.approx([.01 - 3e-4] * 2)
    k = E.tagesgewinn(r.iloc[:, :50], dann.iloc[:, :50], .10)
    assert list(k["netto"]) == [0, 0]  # zu wenige Aktien


def test_t_wert_wie_bekannt():
    r = np.random.default_rng(4).normal(.1, 1, 40000)
    assert E.t_wert(r) == pytest.approx(r.mean() / r.std() * 200, rel=.05)


def test_vorteil_wird_gefunden_zufall_nicht():
    rng = np.random.default_rng(2)
    tage = pd.bdate_range("2016-01-04", "2026-10-23")
    n = 150
    cols = [f"T{i}" for i in range(n)] + ["SPY"]

    def welt(rueck):
        b = {}
        vortag = pd.DataFrame(100.0, tage, cols)
        tag = rng.normal(0, .02, (len(tage), n + 1))
        for z in E.ZEITEN:
            b[f"vor{z}"] = vortag * (1 + tag)
            b[f"ein{z}"] = b[f"vor{z}"]
        b["ende"] = b["ein930"] * (1 - rueck * np.sign(tag) * .002 + rng.normal(0, .004, tag.shape))
        b["vortag"], b["eroeffnung"], b["umsatz"] = vortag, vortag, vortag * 1e6
        for m in E.WEG:
            b[f"w{m}"] = b["ende"]
        mit = pd.DataFrame(True, tage, cols)
        mit["SPY"] = False
        return b, mit, pd.DataFrame({"mitglieder": n, "mit_kursen": n}, tage)

    assert E.auswerten(*welt(1))["urteil"] == "haelt"
    assert E.auswerten(*welt(0))["urteil"] == "kippt"
