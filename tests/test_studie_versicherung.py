"""Studie Versicherung mit erfundenen Kursen, ohne Netz."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import versicherung as v


def kurse(put_aus, seed=1, von="1989-06-01", bis="2026-12-18"):
    """S&P 500 als Zufall, put_aus macht daraus die Tagesrenditen der versicherten Seite."""
    i = pd.bdate_range(von, bis)
    i = i[i.dayofyear > 1]  # Neujahr ist kein Handelstag
    m = pd.Series(np.random.default_rng(seed).normal(.0004, .011, len(i)), i)
    m.iloc[0] = 0
    return 100 * (1 + put_aus(m)).cumprod(), 100 * (1 + m).cumprod()


ohne_zins = lambda i: pd.Series(0.0, i)


def test_verlust_und_fenster_von_hand():
    assert v.verlust(np.array([100, 120, 90, 110, 88.0])) == pytest.approx(88 / 120 - 1)
    assert v.verlust(np.array([1.0, 1.1, 1.2])) == 0
    i = pd.bdate_range("2020-01-01", periods=4)
    put, weniger = pd.Series([0, -.10, .0, -.02], i), pd.Series([0, -.05, .0, -.04], i)
    assert v.kleinerer_verlust(put, weniger, 2) == (.5, 2)  # erstes Fenster -10 gegen -5 %, zweites -2 gegen -4 %


def test_krise_zaehlt_ab_dem_schluss_des_ersten_tags():
    i = pd.to_datetime(["2020-02-18", "2020-02-19", "2020-02-20", "2020-04-30", "2020-05-01"])
    x = pd.DataFrame({s: [0, .5, -.2, .1, -.9] for s in v.SEITEN}, i)
    k = v.krise(x, "2020-02-19", "2020-04-30")
    assert k["put"]["verlust"] == pytest.approx(-.2) and k["put"]["rendite"] == pytest.approx(.8 * 1.1 - 1)


def test_quote_haengt_nicht_am_testfenster_und_start_am_ersten_handelstag():
    p, m = kurse(lambda m: .6 * m)
    a = v.auswerten(p, m, ohne_zins)
    p2 = p.copy()
    p2.loc["2019-01-01":] *= np.linspace(1, 3, len(p2.loc["2019-01-01":]))
    b = v.auswerten(p2, m, ohne_zins)
    assert a["bild"]["quote"] == pytest.approx(.6) and b["bild"]["quote"] == a["bild"]["quote"]
    assert a["von"] == "2019-01-02" and a["bis"] == "2026-12-18" and a["kennzahlen"]["quote_tage"] == len(m.loc["2016":"2018"])


def test_gegenseite_ist_feste_quote_mit_kosten():
    p, m = kurse(lambda m: .6 * m)
    i0 = m.index.get_loc(pd.Timestamp("2019-01-02"))
    cash = pd.Series(.0001, m.index)
    x = v.seiten(pd.DataFrame({"put": p, "voll": m}), cash, .6, v.TEST)
    r = m.pct_change()
    assert x["weniger"].iloc[0] == pytest.approx(-.6 * .001) and x["put"].iloc[0] == 0 and x["voll"].iloc[0] == 0
    assert x["weniger"].iloc[1] == pytest.approx(.6 * r.iloc[i0 + 1] + .4 * .0001)
    # Umschichtung: Signal 31.01., Handel zum Schluss am 01.02., am Tag danach gilt wieder die Quote
    t = m.index.get_loc(pd.Timestamp("2019-02-01"))
    assert x["weniger"].loc[m.index[t + 1]] == pytest.approx(.6 * r.iloc[t + 1] + .4 * .0001)


def test_teure_versicherung_haelt_und_geschenkte_kippt():
    teuer = v.auswerten(*kurse(lambda m: .6 * m - .0003 - .003 * (np.arange(len(m)) % 50 == 0)), ohne_zins)
    assert teuer["urteil"] == "haelt" and teuer["bild"]["preis"] > 0 and teuer["bild"]["fenster"]["252"] > .8
    geschenkt = v.auswerten(*kurse(lambda m: .6 * m + .0005), ohne_zins)
    assert geschenkt["urteil"] == "kippt" and geschenkt["bild"]["fenster"]["252"] < .2


def test_reiner_zufall_gibt_keinen_deutlichen_unterschied():
    t = []
    for s in range(12):
        rausch = np.random.default_rng(100 + s).normal(0, .003, 20000)
        t.append(v.auswerten(*kurse(lambda m: .6 * m + rausch[: len(m)], seed=s), ohne_zins)["kennzahlen"]["t_monatsdifferenz"])
    assert np.mean(np.abs(t) > 2) < .3


def test_luecken_werden_auf_beiden_seiten_zusammengelegt():
    p, m = kurse(lambda m: .6 * m)
    weg = pd.to_datetime(["2018-12-03", "2020-10-16"])
    a = v.auswerten(p.drop(weg), m, ohne_zins)
    assert "2018-12-03, 2020-10-16" in a["hinweise"][3] and a["bild"]["quote"] == pytest.approx(.6, abs=1e-3)
