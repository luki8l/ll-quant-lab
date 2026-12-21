"""Nr. 39 Quartals-Saison mit erfundenen Monatsrenditen."""
import numpy as np
import pandas as pd

from lab.studien.quartal import alle_regeln, depot, einzel, guo_wachter, mischung, nw_regression, stelle


def monate(werte, start="2000-01-31"):
    return pd.Series(werte, index=pd.date_range(start, periods=len(werte), freq="ME"), dtype=float)


def test_stelle_im_quartal():
    i = pd.date_range("2000-01-31", periods=12, freq="ME")
    assert list(stelle(i)) == [1, 2, 3] * 4


def test_a1_und_c4_von_hand():
    # Jan +, Feb -, Mär +, Apr -, Mai +, ...
    r = monate([0.01, -0.01, 0.01, -0.01, 0.01, 0.02, 0.01, 0.0, 0.0, 0.0, 0.01, 0.0])
    a1 = einzel(r, 1, 3, +1)
    assert a1["2000-04-30"] == 1 and a1["2000-07-31"] == 0 and a1["2000-01-31"] == 0  # April schaut auf Januar, Juli auf April
    c4 = einzel(r, 2, 1, +1)
    assert c4["2000-02-29"] == 1 and c4["2000-05-31"] == 0 and c4["2000-08-31"] == 1  # Februar schaut auf Januar
    b1 = einzel(r, 1, 3, -1)
    assert b1["2000-07-31"] == 1
    assert einzel(r, 2, 1, -1)["2000-11-30"] == 0  # Oktober ist null: nichts


def test_mischungen():
    r = monate([0.01, -0.01, 0.01, -0.01, 0.01, 0.02, 0.01, 0.0, 0.0, 0.0, 0.02, 0.0])
    m1, m2, m4 = mischung(r, 1), mischung(r, 2), mischung(r, 4)
    assert (m1[stelle(r.index) == 3] == 0).all() and m1["2000-04-30"] == 1 and m1["2000-05-31"] == 0
    assert (m2[stelle(r.index) == 1] == 1).all()
    assert m4["2000-12-31"] == 1 and mischung(r, 2)["2000-12-31"] == 0  # November im Plus
    assert len(alle_regeln(r)) == 4 + 24


def test_depot_cash_und_kosten():
    r, rf = monate([0.05, -0.02, 0.03]), monate([0.001, 0.001, 0.001])
    drin = monate([1.0, 0.0, 1.0])
    d = depot(drin, r, rf, 0.001)
    assert np.allclose(d.to_numpy(), [0.05 - 0.001, 0.001 - 0.001, 0.03 - 0.001])


def test_nw_regression_findet_achsenabschnitt():
    g = np.random.default_rng(1)
    x = g.normal(0, 0.04, 2000)
    y = 0.002 + 0.5 * x + g.normal(0, 0.001, 2000)
    b, t = nw_regression(y, x)
    assert abs(b[0] - 0.002) < 1e-4 and abs(b[1] - 0.5) < 0.01 and t[0] > 20


def test_eingebautes_muster_wird_gefunden():
    # Zweiter Monat folgt dem ersten, erster Monat des nächsten Quartals dreht den zweiten
    g = np.random.default_rng(2)
    n = 1200
    r = g.normal(0.005, 0.04, n)
    st = (np.arange(n) % 3) + 1
    for i in range(1, n):
        if st[i] == 2:
            r[i] += 0.5 * r[i - 1]
        if st[i] == 1 and i >= 2:
            r[i] -= 0.5 * r[i - 2]
    gw = guo_wachter(monate(r, "1900-01-31"), monate(np.zeros(n), "1900-01-31"))
    assert gw["fortsetzung"]["steigung"] > 0.3 and gw["fortsetzung"]["t"] > 3
    assert gw["umkehr"]["steigung"] < -0.3 and gw["umkehr"]["t"] < -3


def test_zufall_kein_muster():
    g = np.random.default_rng(3)
    r = monate(g.normal(0.005, 0.04, 1200), "1900-01-31")
    gw = guo_wachter(r, r * 0)
    assert abs(gw["fortsetzung"]["t"]) < 3 and abs(gw["umkehr"]["t"]) < 3


def test_ganzer_ablauf(monkeypatch):
    import lab.studien.quartal as q
    g = np.random.default_rng(7)
    tage = pd.bdate_range("1993-01-29", "2026-12-18")

    def yahoo(ticker, *a, **k):
        return pd.DataFrame({"Close": 50 * np.exp(np.cumsum(g.normal(0.0003, 0.01, len(tage))))}, index=tage)

    mi = pd.date_range("1926-07-31", "2026-10-31", freq="ME")

    def french(name):
        return {"Haupttabelle": pd.DataFrame({"Mkt-RF": g.normal(0.6, 5, len(mi)), "SMB": 0.0, "HML": 0.0, "RF": 0.3}, index=mi)}

    monkeypatch.setattr(q, "yahoo", yahoo)
    monkeypatch.setattr(q, "french", french)
    out = q.rechnen()
    k = out["kennzahlen"]
    assert out["urteil"] in ("haelt", "teils", "kippt")
    assert k["french_vor_spy"]["von"] == "1926-10" and k["french_vor_spy"]["bis"] == "1993-01"
    assert k["spy_mit_kosten"]["von"] == "1993-02" and k["spy_mit_kosten"]["bis"] == "2026-10"
    assert list(k["nach_paper"]) == ["2026-11"] and k["naechster_monat"]["monat"] == "2026-12" and k["naechster_monat"]["mischung1"] == 0
    assert 0.3 < k["spy_mit_kosten"]["mischung1"]["im_markt"] < 0.6
