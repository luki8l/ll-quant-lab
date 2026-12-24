"""Nr. 47 und 48 mit erfundenen Daten."""
import json

import numpy as np
import pandas as pd

from lab.studien import indikatoren as k, vwap as v


def kerzen(n=900, saat=1, drift=.0003):
    g = np.random.default_rng(saat)
    c = 100 * np.exp(np.cumsum(g.normal(drift, .012, n)))
    o = np.r_[c[0], c[:-1]] * np.exp(g.normal(0, .004, n))
    h, l = np.maximum(o, c) * np.exp(np.abs(g.normal(0, .004, n))), np.minimum(o, c) * np.exp(-np.abs(g.normal(0, .004, n)))
    return pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": g.lognormal(14, .4, n)}, index=pd.bdate_range("2010-01-01", periods=n))


def test_kein_blick_in_die_zukunft():
    d = kerzen()
    e = d.copy()
    e.iloc[700:] *= 1.5
    m1, q1 = k.messen(d)
    m2, q2 = k.messen(e)
    t = d.index[699]
    pd.testing.assert_frame_equal(m1.loc[:t], m2.loc[:t])
    pd.testing.assert_frame_equal(q1.loc[:t], q2.loc[:t])
    assert list(m1.columns) == list(k.NAMEN) and len(k.NAMEN) == 24 and len(k.TREND) == 15 and len(k.ETFS) == 42


def test_rsi_nach_wilder_von_hand():
    c = pd.Series([10, 11, 10.5, 11.5, 11, 12.0])
    auf = ab = None
    for i, x in enumerate(c.diff().dropna()):
        g, v_ = max(x, 0), max(-x, 0)
        auf, ab = (g, v_) if auf is None else (auf + (g - auf) / 3, ab + (v_ - ab) / 3)
    assert abs(k.rsi(c, 3).iloc[-1] - 100 * auf / (auf + ab)) < 1.5  # der erste Tag ohne Veränderung zählt beim Anlauf mit


def test_trendfolger_im_aufwaertstrend_und_pendel_kaufen_tief():
    n = 600
    c = pd.Series(100 * np.exp(np.arange(n) * .002), pd.bdate_range("2010-01-01", periods=n))
    d = pd.DataFrame({"Open": c * .999, "High": c * 1.001, "Low": c * .997, "Close": c, "Volume": 1e6})
    _, q = k.messen(d)
    assert (q.iloc[-1][["sma200", "golden", "ema", "supertrend", "sar", "ichimoku", "dmi", "aroon", "donchian", "roc", "trix", "obv", "cmf", "heikin"]] == 1).all()
    assert (q.iloc[-1][[x for x in k.PENDEL if x != "stochrsi"]] == 0).all()  # Stoch-RSI ist bei festem RSI nicht bestimmt
    e = pd.Series([0, 1, 0, 0, 0, 1], dtype=bool), pd.Series([0, 0, 0, 1, 0, 0], dtype=bool)
    assert k.halten(*e).tolist() == [0, 1, 1, 0, 0, 1]


def test_koennen_ist_null_bei_fester_quote_und_findet_echtes_timing():
    i = pd.bdate_range("2015-01-01", periods=1500)
    g = np.random.default_rng(3)
    r = pd.DataFrame(g.normal(.0005, .01, (1500, 12)), i)
    fest = k.koennen(pd.DataFrame(1.0, i, r.columns), r, 5e-4)
    assert abs(fest["brutto"]).max() < 1e-12 and abs(fest["netto"].iloc[0] + 5e-4) < 1e-12
    gut = k.kenn(k.koennen((r > 0).astype(float), r, 0))
    assert gut["t"] > 10 and .45 < gut["quote"] < .6
    zufall = k.kenn(k.koennen(pd.DataFrame(g.integers(0, 2, r.shape), i, r.columns).astype(float), r, 0))
    assert abs(zufall["t"]) < 3


def test_benjamini():
    assert k.benjamini({"a": 4.0, "b": 2.5, "c": 0.0, "d": -1.0}) == ["a", "b"]
    assert k.benjamini({c: 1.3 for c in "abcdefgh"}) == ["a", "b", "c", "d", "e", "f", "g", "h"] and k.benjamini({c: 1.0 for c in "abcd"}) == []


def test_ganzer_lauf(monkeypatch):
    monkeypatch.setattr(k, "ETFS", [f"E{i}" for i in range(11)])
    monkeypatch.setattr(k, "MARKT", {"A": k.ETFS[:6], "B": k.ETFS[6:]})
    monkeypatch.setattr(k, "kurse", lambda t: kerzen(1900, sum(map(ord, t))))
    monkeypatch.setattr(k, "kurse_irx", lambda: pd.Series(1e-4, pd.bdate_range("2009-01-01", "2019-01-01")))
    a = k.rechnen()
    assert .3 < sum(a["kennzahlen"]["anteil"][:2]) < .95 and len(a["bild"]["korrelation"]) == 24 and len(a["kennzahlen"]["bestanden"]) <= 3
    json.dumps(a, allow_nan=False)


def minuten_tag(kurse, tag="2020-01-02", volumen=None):
    c = np.array(kurse, float)
    return pd.DataFrame({"tag": pd.Timestamp(tag), "m": 570 + np.arange(len(c)), "open": np.r_[c[0], c[:-1]], "high": c, "low": c, "close": c, "volume": 100.0 if volumen is None else volumen})


def test_vwap_linie_und_handel_eine_minute_spaeter():
    d = minuten_tag([100, 101, 102, 103], volumen=[1, 1, 2, 4])
    assert np.allclose(v.linie(d), [100, 100.5, (100 + 101 + 204) / 4, (100 + 101 + 204 + 412) / 8])
    x = v.tage(d, kosten=0)
    # Minute 0: Kurs gleich Linie, kein Signal. Minute 1: darüber, also Long ab Eröffnung Minute 2 (Kurs 101) bis zum Schluss (103).
    assert abs(x["brutto"].iloc[0] - (103 / 101 - 1)) < 1e-12 and x["wege"].iloc[0] == 2
    assert abs(v.tage(d, kosten=.01)["r"].iloc[0] - (103 / 101 - 1)) < 3e-4


def test_vwap_ueber_nacht_nie_investiert_und_short():
    a, b = minuten_tag([100, 99, 98, 97]), minuten_tag([200, 201, 202, 203], "2020-01-03")
    x = v.tage(pd.concat([a, b], ignore_index=True), kosten=0)
    assert abs(x["brutto"].iloc[0] - ((1 + (1 - 98 / 99)) * (1 + (1 - 97 / 98)) - 1)) < 1e-12 and x["wege"].tolist() == [2, 2]
    assert v.tage(a, seite=1, kosten=0)["brutto"].iloc[0] == 0
