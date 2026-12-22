"""Gegenrechnung Nr. 42 mit erfundenen Daten."""
import numpy as np
import pandas as pd

from lab.studien import gegenmonatsende as g


def kurve(y: np.ndarray, tage: pd.DatetimeIndex) -> pd.DataFrame:
    return pd.DataFrame({"SVENY09": y, "SVENY10": y}, tage)


def test_flache_kurve_verdient_den_zins():
    tage = pd.DatetimeIndex(["2020-01-02", "2020-01-03", "2020-01-06"])
    r = g.nullkupon(kurve(np.full(3, 5.), tage), 10)
    assert np.allclose(r, [.05 / 365, .05 * 3 / 365])


def test_renditesprung_von_hand():
    tage = pd.DatetimeIndex(["2020-01-02", "2020-01-03"])
    k = pd.DataFrame({"SVENY09": [4., 4.1], "SVENY10": [4.2, 4.3]}, tage)
    h = 1 / 365
    assert np.isclose(g.nullkupon(k, 10).iloc[0], (10 * 4.2 - (10 - h) * (4.3 * (1 - h) + 4.1 * h)) / 100)


def test_svensson_ohne_zweiten_buckel_und_gerade_nahe_dran():
    tage = pd.bdate_range("1975-01-01", periods=300)
    z = np.random.default_rng(1)
    k = pd.DataFrame({"BETA0": 7 + z.normal(0, .05, 300).cumsum(), "BETA1": -2., "BETA2": 1., "BETA3": 0., "TAU1": 2., "TAU2": -999.99}, tage)
    a = 10 / 2
    s = (1 - np.exp(-a)) / a
    assert np.isclose(g.svensson(k, 10.).iloc[0], k["BETA0"].iloc[0] - 2 * s + s - np.exp(-a))
    k["SVENY09"], k["SVENY10"] = g.svensson(k, 9.), g.svensson(k, 10.)
    assert (g.nullkupon(k, 10, True) - g.nullkupon(k, 10)).abs().max() < 5e-6  # 0,05 Basispunkte je Tag


def test_datei_mit_kopf():
    roh = b"Hinweis, viel Text\nZeile zwei\n\nDate,BETA0,SVENY09,SVENY10\n1971-08-16,1,NA,6.5\n1971-08-17,1,6.4,6.6\n"
    k = g.kurve_lesen(roh)
    assert len(k) == 2 and np.isnan(k["SVENY09"].iloc[0]) and k["SVENY10"].iloc[1] == 6.6


def test_zins_ueber_feiertage_und_nach_dem_ende():
    rf = pd.Series([1., 2., 3., 4.], pd.DatetimeIndex(["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07"]))
    tage = pd.DatetimeIndex(["2020-01-02", "2020-01-03", "2020-01-07", "2020-01-08"])  # der 6. fehlt der Anlage
    assert list(g.zins(tage, rf)) == [2, 7, 4] and list(g.zins(tage, rf, True)) == [2, 4, 4]


def test_fenster_monatsende_und_angefangener_monat():
    tage = pd.bdate_range("2020-01-01", "2020-03-10")
    d = g.zaehlen(pd.DataFrame({"r": .01, "z": 0.}, tage))
    assert str(d["m"].max()) == "2020-02"
    assert list(d.index[(d["hinten"] <= 3) & (d["m"] == "2020-01")].day) == [29, 30, 31]
    assert np.allclose(g.summe(d, d["hinten"] <= 3), .03)
    assert np.allclose(g.summe(d, d["hinten"] <= 3, True, 1), 1.01**3 - 1 - 2e-4)


def test_newey_west_gegen_summenformel():
    x = np.random.default_rng(2).normal(.1, 1, 150)
    u, n = x - x.mean(), len(x)
    v = u @ u / n + 2 * sum((1 - j / 7) * (u[j:] @ u[:-j]) / n for j in range(1, 7))
    assert np.isclose(g.nw_t(x), x.mean() / np.sqrt(v / n))


def test_effekt_wird_gefunden_zufall_nicht():
    tage = pd.bdate_range("1990-01-01", "2018-12-31")
    r = pd.Series(np.random.default_rng(3).normal(0, .004, len(tage)), tage)
    d = g.zaehlen(pd.DataFrame({"r": r, "z": 0.}))
    assert abs(g.zahlen(g.summe(d, d["hinten"] <= 3))["t"]) < 2
    d.loc[d["hinten"] <= 3, "r"] += .001
    assert g.zahlen(g.summe(d, d["hinten"] <= 3))["t"] > 4 and abs(g.zahlen(g.summe(d, d["hinten"] > 3))["t"]) < 2
