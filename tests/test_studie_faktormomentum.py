"""Nr. 40 Faktor-Momentum mit erfundenen Faktoren."""
import numpy as np
import pandas as pd

from lab.studien.faktormomentum import auswahl, je_faktor, nw_ols, strategien, zeitraum


def tafel(n=400, k=20, rho=0.0, seed=1, start="1950-01"):
    g = np.random.default_rng(seed)
    e = g.normal(0.003, 0.03, (n, k))
    x = np.zeros_like(e)
    x[0] = e[0]
    for t in range(1, n):
        x[t] = rho * x[t - 1] + e[t]
    return pd.DataFrame(x, index=pd.period_range(start, periods=n, freq="M"), columns=[f"F{j}" for j in range(k)])


def test_seiten_von_hand():
    R = pd.DataFrame({"A": [0.01] * 12 + [-0.02, 0.03, 0.01]}, index=pd.period_range("2000-01", periods=15, freq="M"))
    s = strategien(R)
    assert s["n"].iloc[:12].sum() == 0 and s["n"].iloc[12] == 1  # erst nach zwölf Monaten
    assert s["ein_monat_seite"]["A"].iloc[13] == -1 and s["ein_monat_seite"]["A"].iloc[14] == 1
    assert abs(s["ein_monat"].iloc[13] - (-0.03)) < 1e-12 and abs(s["ein_monat"].iloc[12] - (-0.02)) < 1e-12
    assert s["zwoelf_monate_seite"]["A"].iloc[12] == 1 and s["fester_hang_seite"]["A"].iloc[14] == 1


def test_auswahl_ohne_momentum_und_zu_kurze():
    R = pd.DataFrame({"Mom12m": np.ones(200), "BM": np.ones(200), "Kurz": [np.nan] * 100 + [1.0] * 100, "Plac": np.ones(200)})
    doc = pd.DataFrame({"Acronym": ["Mom12m", "BM", "Kurz", "Plac", "Fehlt"], "Cat.Signal": ["Predictor", "Predictor", "Predictor", "Placebo", "Predictor"],
                        "Cat.Economic": ["momentum", "valuation", "x", "y", "z"]})
    namen, weg = auswahl(R, doc)
    assert namen == ["BM"] and weg["momentum"] == ["Mom12m"] and weg["unter_120_monaten"] == ["Kurz"] and weg["nicht_in_den_daten"] == ["Fehlt"]


def test_nw_ols():
    g = np.random.default_rng(2)
    X = g.normal(size=(3000, 2))
    y = 0.01 + X @ np.array([0.5, -0.2]) + g.normal(0, 0.01, 3000)
    b, t = nw_ols(y, X)
    assert abs(b[0] - 0.01) < 1e-3 and abs(b[1] - 0.5) < 0.01 and t[0] > 20


def faktoren_null(idx):
    return pd.DataFrame(np.random.default_rng(9).normal(0, 0.04, (len(idx), 6)), index=idx, columns=["Mkt-RF", "SMB", "HML", "RMW", "CMA", "UMD"])


def test_eingebaute_fortsetzung_wird_gefunden():
    R = tafel(rho=0.25)
    s = strategien(R)
    z = zeitraum(s, faktoren_null(R.index), R.index[0], R.index[-1], ["Mkt-RF", "SMB", "HML", "UMD"])
    assert z["ein_monat"]["alpha"]["alpha_jahr"] > 0 and z["ein_monat"]["alpha"]["t"] > 3
    assert je_faktor(R, s, R.index[0], R.index[-1])["ein_monat"]["anteil_t2"] > 0.5


def test_zufall_wird_nicht_gefunden():
    ts = []
    for seed in range(4):
        R = tafel(rho=0.0, seed=seed)
        z = zeitraum(strategien(R), faktoren_null(R.index), R.index[0], R.index[-1], ["Mkt-RF", "SMB", "HML", "UMD"])
        ts.append(z["ein_monat"]["alpha"]["t"])
    assert max(abs(t) for t in ts) < 3


def test_ganzer_ablauf(monkeypatch):
    import lab.studien.werkzeug as w
    import lab.studien.faktormomentum as fm
    g = np.random.default_rng(5)
    monate = pd.period_range("1926-07", "2025-12", freq="M")
    zeilen = []
    for j in range(30):
        start = 0 if j < 12 else 444  # zwölf Faktoren schon vor 1963
        for p in monate[start:]:
            zeilen.append({"date": p.to_timestamp(how="end").normalize(), "signalname": f"S{j}", "port": "LS", "ret": g.normal(0.3, 3)})
            zeilen.append({"date": p.to_timestamp(how="end").normalize(), "signalname": f"S{j}", "port": "01", "ret": 0.0})
    z = pd.DataFrame(zeilen)
    doc = pd.DataFrame({"Acronym": [f"S{j}" for j in range(30)] + ["Mom6m"], "Cat.Signal": "Predictor", "Cat.Economic": ["x"] * 30 + ["momentum"]})

    def osap(datei):
        return z if datei.endswith(".parquet") else doc

    me = pd.date_range("1926-07-31", "2026-10-31", freq="ME")

    def french(name):
        if "5_Factors" in name:
            d = pd.DataFrame(g.normal(0, 3, (len(me), 6)), index=me, columns=["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"]).loc["1963-07":]
        elif "Momentum" in name:
            d = pd.DataFrame({"Mom": g.normal(0.6, 4, len(me))}, index=me).loc["1927-01":]
        else:
            d = pd.DataFrame(g.normal(0, 3, (len(me), 4)), index=me, columns=["Mkt-RF", "SMB", "HML", "RF"])
        return {"Haupttabelle": d}

    monkeypatch.setattr(w, "osap", osap)
    monkeypatch.setattr(w, "french", french)
    out = fm.rechnen()
    k = out["kennzahlen"]
    assert out["urteil"] in ("haelt", "teils", "kippt") and k["faktoren"] == 30 and k["weggelassen"]["momentum"] == ["Mom6m"]
    assert k["nachbau"]["von"] == "1963-07" and k["nachbau"]["bis"] == "2024-12"
    assert k["vor_1963"]["von"] == "1927-07" and k["vor_1963"]["bis"] == "1963-06" and k["vor_1963"]["faktoren_min"] >= 10
    assert "RMW" not in k["vor_1963"]["ein_monat"]["alpha"]["ladungen"]
    assert k["ab_2025"]["bis"] == "2025-12"
