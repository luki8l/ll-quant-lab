"""Gegenrechnung zu Studie 21 mit erfundenen Kursen."""
import json

import numpy as np
import pandas as pd

from lab.studien import gegen21 as g
from lab.studien import werkzeug as w


def test_signal_und_verzug():
    i = pd.bdate_range("2024-01-01", periods=6)  # Montag bis Montag
    vix, v3 = pd.Series([15, 20, np.nan, 20, 18, 15.0], i), pd.Series([16, 19, 30, 20, 19, 16.0], i)
    s = g.signal(vix, v3, i)
    assert s.tolist() == [1, 0, 0, 0, 1, 1]  # Lücke: Stand vom Vortag, Gleichstand: aus
    assert g.signal(vix, v3, i, werte_fort=True).tolist() == [1, 0, 1, 0, 1, 1]
    assert g.wirksam(s).tolist() == [0, 0, 1, 0, 0, 0]  # Signal vom Montag verdient die Rendite vom Mittwoch
    assert g.wirksam(s, 0).tolist() == [0, 1, 0, 0, 0, 1] and g.wirksam(s, 2).tolist() == [0, 0, 0, 1, 0, 0]


def test_fahren_von_hand():
    i = pd.DatetimeIndex(["2018-02-26", "2018-02-27", "2018-02-28", "2018-03-01"])
    assert g.svxy_gewicht(i).tolist() == [.5, .5, 1, 1]
    r, c = pd.Series([.1, -.2, .1, .05], i), pd.Series(.001, i)
    x = g.fahren(pd.Series([.5, .5, 1, 0], i), r, c)
    soll = [(1 + .05 + .0005) * (1 - .0005) - 1, -.1 + .0005, 1.1 * (1 - .0005) - 1, 1.001 * (1 - .001) - 1]
    assert np.allclose(x, soll)
    # Leerverkauf: halbes Gewicht, 1,5 in Cash, Leihe 3 % auf 0,5
    y = g.fahren(pd.Series(-.5, i), r, c)
    assert np.isclose(y.iloc[1], .1 + 1.5 * .001 - .5 * .03 / 365) and np.isclose(y.iloc[0], (1 - .05 + .0015 - .5 * .03 / 365) * .9995 - 1)
    assert np.isclose(g.fahren(pd.Series(-.5, i), r, c, erloes_verzinst=False).iloc[1], .1 + .001 - .5 * .03 / 365)
    # Mitlaufendes Gewicht: 0,5 wird nach +10 % zu 0,55 / 1,0505
    t = g.treiben(pd.Series(.5, i), r, c)
    h = .55 / 1.0505
    assert np.isclose(t.iloc[0], soll[0]) and np.isclose(t.iloc[1], h * -.2 + (1 - h) * .001)
    n = g.fahren(pd.Series(.5, i), r, c, nachstellen=True)
    assert np.isclose(n.iloc[1], (1 - .1 + .0005) * (1 - .001 * (h - .5)) - 1)


def test_wochen():
    i = pd.DatetimeIndex(["2012-01-03", "2012-01-04", "2012-01-05", "2012-01-06", "2012-01-09", "2012-01-13", "2012-01-17"])
    x = g.wochen(pd.Series([.01, .01, 0, .02, .03, .01, .5], i))
    assert np.allclose(x, [1.01**2 * 1.02 - 1, 1.03 * 1.01 - 1])  # die angefangene Woche fehlt
    k = g.kurven({"a": pd.Series([.1, -.5], pd.DatetimeIndex(["2012-01-03", "2012-02-01"]))})
    assert k == {"start": "2011-12", "reihen": {"a": [100.0, 110.0, 55.0]}}


def test_regression_gegen_langen_weg():
    rng = np.random.default_rng(1)
    m = rng.normal(.002, .02, 700)
    y = .001 + .5 * m + rng.normal(0, .01, 700)
    a = g.regression(y, m)
    assert abs(a["alpha"] - .052) < .04 and abs(a["beta"][0] - .5) < .05 and a["t"] > 1.5
    # Summe über alle Paare, Gewicht 1 - |i-j| / 9
    X = np.column_stack([np.ones(700), m])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    u = X * (y - X @ b)[:, None]
    K = np.maximum(0, 1 - np.abs(np.subtract.outer(np.arange(700), np.arange(700))) / 9)
    inv = np.linalg.inv(X.T @ X)
    assert np.isclose(a["t"], b[0] / np.sqrt((inv @ u.T @ K @ u @ inv)[0, 0]))


def test_urteil():
    assert g.urteil([True] * 3, (.5, .6), (-1, 0)) == "haelt"
    assert g.urteil([True, False, True], (.5, .4), (.2, .1)) == "teils"
    assert g.urteil([True, False, True], (.5, .4), (.2, .3)) == "kippt" and g.urteil([False] * 3, (.5, .4), (-.1, -.3)) == "kippt"


def lauf(monkeypatch, echt: bool) -> dict:
    """Markt mit ruhigen und unruhigen Phasen. echt: In unruhigen Phasen verliert die Wette auf Ruhe, sonst ist das Signal Zufall."""
    rng, i = np.random.default_rng(11), pd.bdate_range("2011-01-03", "2026-12-18", name="Date")
    n = len(i)
    phase = np.zeros(n, bool)
    for t in range(1, n):
        phase[t] = phase[t - 1] if rng.random() > (.1 if phase[t - 1] else .015) else not phase[t - 1]
    lage = phase if echt else np.roll(phase, 1777)
    vy = np.where(lage, .012, -.004) + rng.normal(0, .03, n)
    markt = rng.normal(.0004, .01, n) - .05 * vy
    hebel = np.where(i <= "2018-02-27", -1, -.5)
    vix = 15 * np.exp(rng.normal(0, .02, n))
    v3 = vix * np.where(phase, .95, 1.1) * np.exp(rng.normal(0, .01, n))
    v3[100] = np.nan
    kurs = lambda x: 100 * np.cumprod(1 + x)
    tab = {"^VIX": vix, "^VIX3M": v3, "SVXY": kurs(hebel * vy), "VIXY": kurs(vy), "VIXM": kurs(.45 * vy), "SPY": kurs(markt), "^IRX": np.full(n, 2.0)}
    laden = lambda t, b=True, ab="": pd.DataFrame({"Open": tab[t], "High": tab[t], "Low": tab[t], "Close": tab[t]}, i).dropna()
    monkeypatch.setattr(g, "yahoo", laden)
    monkeypatch.setattr(w, "yahoo", laden)
    monkeypatch.setattr(g, "ZUEGE", 400)
    monkeypatch.setattr(g.ziehen, "__defaults__", (g.BLOCK, 400))
    return g.rechnen()


def test_findet_echtes_und_verwirft_zufall(monkeypatch):
    a = lauf(monkeypatch, True)
    assert a["urteil"] == "haelt" and all(k["erfuellt"] for k in a["kriterien"])
    assert a["von"] == "2012-01-03" and a["bis"] == "2026-12-18" and len(a["kennzahlen"]["ansicht"]["februar_2018"]) == 4
    assert a["kennzahlen"]["skeptiker"]["scheinsignal"]["anteil_mindestens_so_gut"] < .05
    d = a["kennzahlen"]["daten"]
    assert abs(d["svxy_gegen_vixy"]["hebel_bis_27_2_2018"] + 1) < .01 and abs(d["svxy_gegen_vixy"]["hebel_danach"] + .5) < .01 and d["gleichlauf_gesamt"][1] > .6
    text = json.dumps(w.rund(a))
    assert len(text) < 60_000 and set(a) == {"urteil", "von", "bis", "kriterien", "kennzahlen", "bild"} and "NaN" not in text
    b = lauf(monkeypatch, False)
    assert not b["kriterien"][1]["erfuellt"] and b["urteil"] != "haelt"
