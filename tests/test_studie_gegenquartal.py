"""Gegenprüfung Nr. 39 mit erfundenen Daten."""
import json

import numpy as np
import pandas as pd

from lab.studien import gegenquartal as g
from lab.studien import werkzeug as w


def monate(r, start: str = "2000-01") -> pd.Series:
    return pd.Series(np.asarray(r, float), pd.period_range(start, periods=len(r), freq="M"))


def test_lagen_von_hand():
    s = monate([.01, -.02, .03, -.01, .02, 0, .04, .01, -.03, 0, .02, -.01])
    lg = g.lagen(s)
    assert lg["A1"].tolist() == [0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0]
    assert lg["C4"].tolist() == [0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0]
    assert lg["M1"].tolist() == [0, 1, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0]
    assert lg["M2"].tolist() == [1, 1, 0, 1, 0, 0, 1, 1, 0, 1, 0, 0]
    assert lg["M3"].tolist() == [0, 1, 0, 1, 0, 0, 0, 1, 0, 1, 0, 1]
    assert lg["M4"].tolist() == [1, 1, 0, 1, 0, 0, 1, 1, 0, 1, 0, 1]
    assert lg["B3"].tolist() == [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0]
    assert lg["D1"].tolist() == [0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0]
    assert lg["E4"].tolist() == [0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0]
    assert lg["F5"].tolist() == [0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    assert len(g.REGELN) == 24


def test_monatsenden_und_angefangener_monat():
    i = pd.to_datetime(["2001-01-30", "2001-01-31", "2001-02-27", "2001-02-28", "2001-03-05"])
    r = g.monatsrenditen(pd.Series([1.0, 2.0, 2.5, 3.0, 9.0], i), pd.Timestamp("2001-03-06"))
    assert r.index.astype(str).tolist() == ["2001-02"] and np.isclose(r.iloc[0], .5)
    r = g.monatsrenditen(pd.Series([1.0, 2.0, 2.5, 3.0, 9.0], i), pd.Timestamp("2001-04-01"))
    assert np.allclose(r.to_numpy(), [.5, 2.0])


def test_depot_und_kosten_von_hand():
    x = g.depot(np.array([.1, -.05, .02, .03]), np.full(4, .001), np.array([1, 0, 0, 1.0]), .0002)
    assert np.allclose(x, [1.1 * .9998 - 1, 1.001 * .9998 - 1, .001, 1.03 * .9998 - 1])


def test_kein_blick_nach_vorn():
    r = np.random.default_rng(1).normal(.005, .04, 240)
    for t in (50, 121, 200):
        a, b = g.lagen(monate(r)), g.lagen(monate(np.r_[r[:t], -r[t:]]))
        assert a.iloc[: t + 1].equals(b.iloc[: t + 1])


def test_regression_von_hand():
    rng = np.random.default_rng(2)
    x = rng.normal(0, 1, 300)
    y = .3 + .7 * x + rng.normal(0, 1, 300) * (1 + np.abs(x))
    r = g.regression(y, x, lags=0)
    assert np.allclose(r["b"][::-1], np.polyfit(x, y, 1))
    X = np.column_stack([np.ones(300), x])
    e = y - X @ r["b"]
    inv = np.linalg.inv(X.T @ X)
    white = inv @ (X.T * e**2) @ X @ inv
    assert np.allclose(r["t"], r["b"] / np.sqrt(np.diag(white)))
    z = rng.normal(.1, 1, 200)
    d = z - z.mean()
    s = sum(d[t] ** 2 for t in range(200)) + 2 * sum((1 - l / 3) * sum(d[t] * d[t - l] for t in range(l, 200)) for l in (1, 2))
    assert np.isclose(g.regression(z, None, lags=2)["t"][0], z.mean() / np.sqrt(s / 200**2))


def quartale(n: int, rng, folge: float) -> pd.Series:
    """n Quartale: Monat 2 folgt Monat 1 mit Steigung folge, Monat 1 des nächsten Quartals kehrt Monat 2 um."""
    r = np.zeros(3 * n)
    for q in range(n):
        vor = r[3 * q - 2] if q else 0.0
        r[3 * q] = .005 - folge * vor + rng.normal(0, .04)
        r[3 * q + 1] = .005 + folge * r[3 * q] + rng.normal(0, .04)
        r[3 * q + 2] = .005 + rng.normal(0, .04)
    return monate(r, "1900-01")


def test_effekt_wird_gefunden_zufall_nicht():
    rng = np.random.default_rng(3)
    rf = pd.Series(.002, pd.period_range("1900-01", periods=2400, freq="M"))
    s = quartale(800, rng, .5)
    gw = g.guo_wachter(s - rf.reindex(s.index))
    assert gw["fortsetzung"]["steigung"] > .35 and gw["fortsetzung"]["t"] > 5
    assert gw["umkehr"]["steigung"] < -.35 and gw["umkehr"]["t"] < -5
    f = g.fenster(s, s, rf, s.index[3], s.index[-1], 0.0, ["M1", "C4"])
    assert f["C4"]["alpha"] > 0 and f["C4"]["t"] > 3
    treffer = 0
    for _ in range(10):
        s = quartale(300, rng, 0.0)
        f = g.fenster(s, s, rf, s.index[3], s.index[-1], 0.0, ["M1"])
        gw = g.guo_wachter(s - rf.reindex(s.index))
        treffer += f["M1"]["t"] >= 2 or abs(gw["fortsetzung"]["t"]) >= 2.6
    assert treffer <= 2
    assert [g.urteil(a, b) for a, b in ((1, 1), (1, 0), (0, 1), (0, 0))] == ["haelt", "teils", "teils", "kippt"]


def test_rechnen_mit_erfundenen_quellen(monkeypatch):
    rng = np.random.default_rng(4)
    i = pd.date_range("1926-07-31", "2026-10-31", freq="ME")
    m = rng.normal(.008, .045, len(i))
    ff = pd.DataFrame({"Mkt-RF": 100 * (m - .003), "SMB": 0.0, "HML": 0.0, "RF": .3}, index=i)
    monkeypatch.setattr(w, "french", lambda name: {"Kopf": ff, "Annual Factors: January-December": pd.DataFrame({"RF": [1.0]}, index=["1927"])})
    tage = pd.bdate_range("1993-01-29", "2026-11-30")
    k = pd.Series(np.cumprod(1 + rng.normal(.0004, .01, len(tage))), tage)
    monkeypatch.setattr(w, "yahoo", lambda t, *a, **kw: pd.DataFrame({"Close": k}))
    d = g.rechnen()
    assert d["urteil"] in ("haelt", "teils", "kippt") and d["von"] == "1926-10" and d["bis"] == "2026-10"
    assert d["kennzahlen"]["frage1"]["monate"] == 12 * 66 + 4 and d["kennzahlen"]["frage2"]["monate"] == 405
    assert [x["monat"] for x in d["kennzahlen"]["danach"]] == ["2026-11"]
    assert 0 < d["kennzahlen"]["frage1"]["im_markt"] < 1
    text = json.dumps(w.rund(d))

    def laengste(x) -> int:  # längste Zahlenliste: keine Reihen im Ergebnis
        if isinstance(x, dict):
            return max([0] + [laengste(v) for v in x.values()])
        if isinstance(x, list):
            return max([sum(isinstance(v, (int, float)) for v in x)] + [laengste(v) for v in x])
        return 0

    assert laengste(json.loads(text)) <= 5 and len(text) < 60000
