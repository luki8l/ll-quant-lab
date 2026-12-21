"""Nr. 40 Faktor-Momentum: Reicht bei Faktoren ein einziger Monat Momentum? Regeln in REGELN.md, Nr. 40, mit Nachtrag 1.

Rönkkö und Holmi (2026), Gegenstimme Fan, Li, Liao und Liu (2022). Daten: Open Source Asset Pricing (Chen und Zimmermann,
CC BY 4.0), wertgewichtete Lang-kurz-Zehntel, dazu die Faktoren von Ken French nur für das Alpha. Im Ergebnis nur Kennzahlen."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import werkzeug as w

MIN_MONATE = 120
MIN_FAKTOREN_VOR = 10
FRAGE1 = (pd.Period("1963-07", "M"), pd.Period("2024-12", "M"))
FRAGE2 = (pd.Period("1927-01", "M"), pd.Period("1963-06", "M"))
AB_2001, AB_2025 = pd.Period("2001-01", "M"), pd.Period("2025-01", "M")


def auswahl(R: pd.DataFrame, doc: pd.DataFrame) -> tuple[list[str], dict]:
    """Predictor-Signale ohne Momentum und mit mindestens 120 Monaten. Gibt auch die Gründe für alle, die fehlen."""
    p = doc[doc["Cat.Signal"] == "Predictor"].set_index("Acronym")
    kat = next((c for c in doc.columns if "economic" in c.lower()), None)
    mom = p.index.str.contains("mom", case=False)
    if kat:
        mom = mom | p[kat].astype(str).str.contains("momentum", case=False).to_numpy()
    momentum = sorted(p.index[mom])
    rest = [s for s in p.index[~mom] if s in R.columns]
    kurz = sorted(s for s in rest if R[s].count() < MIN_MONATE)
    fehlt = sorted(set(p.index[~mom]) - set(R.columns))
    return sorted(set(rest) - set(kurz)), {"momentum": momentum, "unter_120_monaten": kurz, "nicht_in_den_daten": fehlt, "kategorie_spalte": kat}


def strategien(R: pd.DataFrame) -> dict[str, pd.DataFrame | pd.Series]:
    """Vorzeichen je Faktor und Monat für die drei Strategien und die Monatsrenditen zu gleichen Teilen."""
    zwoelf = R.rolling(12, min_periods=12).sum().shift(1)
    zaehlt = R.notna() & zwoelf.notna()
    seite = {
        "ein_monat": np.where(R.shift(1) > 0, 1.0, -1.0),
        "zwoelf_monate": np.where(zwoelf > 0, 1.0, -1.0),
        "fester_hang": np.where(R.expanding(min_periods=12).mean().shift(1) > 0, 1.0, -1.0),
    }
    out: dict = {"zaehlt": zaehlt, "n": zaehlt.sum(axis=1)}
    for k, s in seite.items():
        s = pd.DataFrame(s, index=R.index, columns=R.columns).where(zaehlt)
        out[f"{k}_seite"] = s
        out[k] = (s * R).where(zaehlt).mean(axis=1)
    return out


def nw_ols(y: np.ndarray, X: np.ndarray, lags: int = 6) -> tuple[np.ndarray, np.ndarray]:
    """Kleinste Quadrate mit Achsenabschnitt vorn, Standardfehler nach Newey-West."""
    X = np.column_stack([np.ones(len(y)), X])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    g = X * (y - X @ b)[:, None]
    S = g.T @ g
    for k in range(1, lags + 1):
        G = g[k:].T @ g[:-k]
        S += (1 - k / (lags + 1)) * (G + G.T)
    XX = np.linalg.inv(X.T @ X)
    return b, b / np.sqrt(np.diag(XX @ S @ XX))


def kennzahlen(x: pd.Series) -> dict:
    x = x.dropna()
    if len(x) < 12:
        return {"monate": int(len(x))}
    return {"monate": int(len(x)), "mittel_jahr": float(x.mean() * 12), "sharpe": float(x.mean() / x.std(ddof=1) * np.sqrt(12)), "t": w.t_wert(x.to_numpy())}


def alpha(y: pd.Series, X: pd.DataFrame) -> dict:
    d = pd.concat([y.rename("y"), X], axis=1).dropna()
    if len(d) < 24:
        return {"monate": int(len(d))}
    b, t = nw_ols(d["y"].to_numpy(), d.drop(columns="y").to_numpy())
    out = {"monate": int(len(d)), "alpha_jahr": float(b[0] * 12), "t": float(t[0]), "ladungen": {c: float(v) for c, v in zip(d.columns[1:], b[1:])}}
    if "fester_hang" in X.columns:
        out["hang_t"] = float(t[-1])
    return out


def zeitraum(s: dict, F: pd.DataFrame, von, bis, modell: list[str], min_n: int = 1) -> dict:
    sl = slice(von, bis)
    n = s["n"].loc[sl]
    monate = n.index[n >= min_n]
    out = {"von": str(monate[0]) if len(monate) else None, "bis": str(monate[-1]) if len(monate) else None, "faktoren_mittel": float(n.loc[monate].mean()) if len(monate) else 0.0,
           "faktoren_min": int(n.loc[monate].min()) if len(monate) else 0}
    hang = s["fester_hang"].loc[monate].rename("fester_hang")
    X = pd.concat([F[modell].reindex(monate), hang], axis=1)
    for k in ("ein_monat", "zwoelf_monate", "fester_hang"):
        y = s[k].loc[monate]
        out[k] = {**kennzahlen(y), "alpha": alpha(y, X if k != "fester_hang" else F[modell].reindex(monate))}
    out["ein_monat_minus_hang"] = kennzahlen(s["ein_monat"].loc[monate] - hang)
    seite = s["ein_monat_seite"].loc[monate]
    vorher = s["ein_monat_seite"].shift(1).loc[monate]
    beide = seite.notna() & vorher.notna()
    out["seitenwechsel"] = float((seite != vorher)[beide].sum().sum() / beide.sum().sum()) if beide.values.any() else float("nan")
    return out


def je_faktor(R: pd.DataFrame, s: dict, von, bis) -> dict:
    """Anteil der Faktoren, deren eigene Wette t ≥ 2 hat (mindestens 60 Monate im Zeitraum)."""
    out = {}
    for k in ("ein_monat", "zwoelf_monate"):
        x = (s[f"{k}_seite"] * R).loc[von:bis]
        t = pd.Series({c: w.t_wert(x[c].to_numpy()) for c in x.columns if x[c].count() >= 60})
        out[k] = {"faktoren": int(len(t)), "anteil_t2": float((t >= 2).mean()) if len(t) else float("nan"), "median_t": float(t.median()) if len(t) else float("nan")}
    return out


def faktoren() -> pd.DataFrame:
    def monat(d: pd.DataFrame) -> pd.DataFrame:
        d = d.copy()
        d.index = pd.PeriodIndex(d.index, freq="M")
        return d / 100
    ff5 = monat(next(iter(w.french("F-F_Research_Data_5_Factors_2x3_CSV.zip").values())))
    ff3 = monat(next(iter(w.french("F-F_Research_Data_Factors_CSV.zip").values())))
    umd = monat(next(iter(w.french("F-F_Momentum_Factor_CSV.zip").values())))
    # Ab Juli 1963 alle fünf aus der Fünf-Faktoren-Datei (dort ist SMB anders gebaut), davor Markt, SMB, HML aus der Drei-Faktoren-Datei (Nachtrag 1)
    F = ff3[["Mkt-RF", "SMB", "HML"]].copy()
    F[["RMW", "CMA"]] = np.nan
    F.loc[ff5.index.intersection(F.index), ["Mkt-RF", "SMB", "HML", "RMW", "CMA"]] = ff5[["Mkt-RF", "SMB", "HML", "RMW", "CMA"]]
    F["UMD"] = umd.iloc[:, 0].reindex(F.index)
    return F


def lsrenditen() -> tuple[pd.DataFrame, pd.DataFrame]:
    z = w.osap("Portfolios/Full Sets Alt/PredictorAltPorts_DecilesVW.parquet")
    R = z[z["port"] == "LS"].pivot(index="date", columns="signalname", values="ret").rename_axis(columns=None)
    R.index = pd.PeriodIndex(pd.to_datetime(R.index), freq="M")
    R = R.sort_index().astype(float) / 100
    if R.index.duplicated().any():
        raise RuntimeError("Monate doppelt")
    return R, w.osap("SignalDoc.csv")


def rechnen() -> dict:
    R0, doc = lsrenditen()
    namen, weg = auswahl(R0, doc)
    R = R0[namen]
    F = faktoren()
    s = strategien(R)
    m6 = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "UMD"]
    m4 = ["Mkt-RF", "SMB", "HML", "UMD"]
    z1 = zeitraum(s, F, *FRAGE1, m6)
    z2 = zeitraum(s, F, *FRAGE2, m4, MIN_FAKTOREN_VOR)
    ende = R.index[-1]
    k = {"nachbau": z1, "vor_1963": z2, "ab_2001": zeitraum(s, F, AB_2001, ende, m6), "ab_2025": zeitraum(s, F, AB_2025, ende, m6),
         "je_faktor_nachbau": je_faktor(R, s, *FRAGE1), "je_faktor_vor_1963": je_faktor(R, s, *FRAGE2),
         "faktoren": len(namen), "weggelassen": weg, "daten_bis": str(ende), "daten_von": str(R.index[0]),
         "paper": {"faktoren": 138, "anteil_12": .196, "anteil_1": .391}}
    a1, a2 = z1["ein_monat"]["alpha"], z2["ein_monat"]["alpha"]
    f1 = bool(a1.get("alpha_jahr", 0) > 0 and a1.get("t", 0) >= 2)
    f2 = bool(a2.get("alpha_jahr", 0) > 0 and a2.get("t", 0) >= 2)
    urteil = "haelt" if f1 and f2 else ("teils" if f1 or f2 else "kippt")
    return {
        "urteil": urteil, "von": z2["von"], "bis": z1["bis"],
        "kriterien": [
            {"text": "Ein Monat, Juli 1963 bis Dezember 2024: Alpha gegen sechs Faktoren und festen Hang über null, t ≥ 2", "wert": a1.get("t"), "grenze": 2.0, "erfuellt": f1},
            {"text": "Dasselbe von 1927 bis Juni 1963, mit vier Faktoren und festem Hang", "wert": a2.get("t"), "grenze": 2.0, "erfuellt": f2},
        ],
        "kennzahlen": k,
        "bild": {"sharpe": {z: {s_: k[z][s_].get("sharpe") for s_ in ("ein_monat", "zwoelf_monate", "fester_hang")} for z in ("vor_1963", "nachbau", "ab_2001")},
                 "anteil": {z: {s_: k[f"je_faktor_{z}"][s_]["anteil_t2"] for s_ in ("ein_monat", "zwoelf_monate")} for z in ("vor_1963", "nachbau")}},
        "hinweise": ["Papierrenditen ohne Handelskosten, wie im Paper. Die Ein-Monat-Wette wechselt oft die Seite, das kostet in echt.",
                     "Unsere Faktoren sind die Signale von Open Source Asset Pricing, nicht die 138 Faktoren aus dem Paper.",
                     "Vor 1963 gibt es nur wenige Faktoren, vor allem solche aus Kursen und Börsenwerten."],
    }
