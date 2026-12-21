"""Gegenprüfung Nr. 40, Faktor-Momentum (Rönkkö, Holmi 2026): unabhängig vom Lab-Code, nur nach REGELN.md gerechnet.

Vorab entschieden, wo die Regel offen ist:
- Rendite (Summe, Mittel) genau null heißt kurz, wörtlich „sonst kurz“. Wie oft das vorkommt, steht im Ergebnis.
- 120 Monate Daten: alle Monate mit LS-Rendite im ganzen Datensatz, auch nach 2024.
- Zählen in t: Rendite in t und in allen zwölf Kalendermonaten t-12 bis t-1. Nach einer Lücke beginnt das Zählen neu.
- Fester Hang: Mittel aller vorhandenen Renditen des Faktors seit seinem ersten Monat bis t-1 (wegen der Zählregel mindestens zwölf).
- Frage 1 nimmt alle Monate 1963-07 bis 2024-12 mit mindestens einem zählenden Faktor, die Zehnergrenze steht nur bei Frage 2.
- Alpha pro Jahr = Monatsalpha mal zwölf. Newey-West mit Bartlett-Gewichten, 6 Lags, ohne Kleinstichproben-Korrektur.
- Anteil mit t ≥ 2: eigene Wette (Seite mal Rendite) jedes Faktors 1963-07 bis 2024-12, nur Faktoren mit mindestens
  120 zählenden Monaten darin, t des Mittels nach Newey-West.
- „Ab 2001“ heißt 2001-01 bis 2024-12, die Monate ab 2025 stehen getrennt.
- Seitenwechsel: Anteil der Faktor-Monate 1963-07 bis 2024-12 (Faktor zählt in t und t-1) mit anderer Seite als im Vormonat.
- Momentum-Kategorie: alle Spalten von SignalDoc mit „econ“ im Namen. Weg, wenn dort „momentum“ steht.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import french, osap

F1, F2, AB2001 = ("1963-07", "2024-12"), ("1927-01", "1963-06"), ("2001-01", "2024-12")
LAGS, MINDEST, MIN_F2 = 6, 120, 10
FF5, FF3 = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "UMD"], ["Mkt-RF", "SMB", "HML", "UMD"]


# --- Daten ------------------------------------------------------------------------------------------------------------

def breit(lang: pd.DataFrame) -> pd.DataFrame:
    """Lang-kurz-Renditen in Prozent als Tabelle Monat x Signal, lückenloser Monatskalender."""
    d = lang[lang["port"].astype(str) == "LS"]
    datum = d["date"]
    if pd.api.types.is_numeric_dtype(datum):
        datum = pd.to_datetime(datum.astype(int).astype(str), format="%Y%m")
    x = pd.DataFrame({"m": pd.to_datetime(datum).dt.to_period("M").to_numpy(), "s": d["signalname"].astype(str).to_numpy(), "r": d["ret"].astype(float).to_numpy()})
    if x.duplicated(["m", "s"]).any():
        raise RuntimeError("doppelte Zeilen je Monat und Signal")
    w = x.pivot(index="m", columns="s", values="r")
    return w.reindex(pd.period_range(w.index.min(), w.index.max(), freq="M"))


def auswahl(r: pd.DataFrame, doc: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Faktoren nach der Regel und die Gründe für alle, die wegfallen."""
    spalten = [c for c in doc.columns if "econ" in str(c).lower()]
    if not spalten:
        raise RuntimeError(f"keine wirtschaftliche Kategorie in SignalDoc: {list(doc.columns)}")
    p = doc[doc["Cat.Signal"].astype(str).str.strip() == "Predictor"]
    kuerzel = p["Acronym"].astype(str).str.strip()
    nach_kuerzel = kuerzel.str.contains("mom", case=False)
    nach_kat = p[spalten].astype(str).agg(" ".join, axis=1).str.contains("momentum", case=False)
    momentum = set(kuerzel[nach_kuerzel | nach_kat])
    rest = [s for s in r.columns if s in set(kuerzel) and s not in momentum]
    n = r[rest].notna().sum()
    return r[sorted(n.index[n >= MINDEST])], {
        "momentum_kuerzel": sorted(kuerzel[nach_kuerzel]), "momentum_nur_kategorie": sorted(kuerzel[nach_kat & ~nach_kuerzel]),
        "momentum_in_daten": sorted(momentum & set(r.columns)), "nicht_predictor": sorted(set(r.columns) - set(kuerzel)),
        "unter_120_monate": sorted(n.index[n < MINDEST]), "spalten_kategorie": spalten,
        "werte_kategorie": sorted(set(p[spalten].astype(str).agg(" | ".join, axis=1)))}


def tabelle(name: str) -> pd.DataFrame:
    """Erste Monatstabelle einer French-Datei, Monatsindex."""
    t = next(d for d in french(name).values() if isinstance(d.index, pd.DatetimeIndex)).copy()
    t.index = t.index.to_period("M")
    return t


def french_faktoren() -> tuple[pd.DataFrame, pd.DataFrame]:
    f3, f5, m = tabelle("F-F_Research_Data_Factors_CSV.zip"), tabelle("F-F_Research_Data_5_Factors_2x3_CSV.zip"), tabelle("F-F_Momentum_Factor_CSV.zip")
    umd = m[[c for c in m.columns if c.lower().startswith("mom")][0]].rename("UMD")
    return f5[FF5[:-1]].join(umd, how="inner").dropna(), f3[FF3[:-1]].join(umd, how="inner").dropna()


# --- Rechnen ----------------------------------------------------------------------------------------------------------

def seiten(r: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Wer in t zählt und die Seite jeder Strategie (+1 lang, -1 kurz), nur aus Renditen bis t-1."""
    da = r.notna()
    zaehlt = da & (da.astype(float).shift(1).rolling(12, min_periods=12).sum() == 12)
    vor = r.shift(1)
    signal = {"ein": vor, "zwoelf": vor.rolling(12, min_periods=12).sum(), "hang": vor.expanding(min_periods=1).mean()}
    return zaehlt, {k: pd.DataFrame(np.where(v.to_numpy() > 0, 1.0, -1.0), r.index, r.columns).where(zaehlt) for k, v in signal.items()}


def strategien(r: pd.DataFrame, zaehlt: pd.DataFrame, pos: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Monatsrendite in Prozent, alle zählenden Faktoren zu gleichen Teilen, und ihre Zahl."""
    d = pd.DataFrame({k: (p * r).mean(axis=1) for k, p in pos.items()} | {"n": zaehlt.sum(axis=1)})
    return d[d["n"] > 0]


def ols_nw(y: np.ndarray, x: np.ndarray | None = None, lags: int = LAGS) -> tuple[np.ndarray, np.ndarray]:
    """Kleinste Quadrate mit Konstante zuerst, t-Werte nach Newey-West (Bartlett), ohne Korrektur für kleine Stichproben."""
    y = np.asarray(y, float)
    X = np.ones((len(y), 1)) if x is None or np.size(x) == 0 else np.column_stack([np.ones(len(y)), np.asarray(x, float)])
    a = np.linalg.inv(X.T @ X)
    b = a @ (X.T @ y)
    z = X * (y - X @ b)[:, None]
    s = z.T @ z
    for l in range(1, min(lags, len(y) - 1) + 1):
        g = z[l:].T @ z[:-l]
        s = s + (1 - l / (lags + 1)) * (g + g.T)
    return b, b / np.sqrt(np.diag(a @ s @ a))


def zeit(s: pd.DataFrame | pd.Series, von: str, bis: str):
    return s.loc[pd.Period(von, "M"):pd.Period(bis, "M")]


def lage(x: pd.Series) -> dict:
    x = x.dropna()
    if len(x) < 3:
        return {"monate": len(x)}
    b, t = ols_nw(x.to_numpy())
    return {"mittel_jahr": b[0] * 12 / 100, "sharpe": x.mean() / x.std(ddof=1) * 12**.5, "t": t[0], "monate": len(x)}


def alpha(y: pd.Series, f: pd.DataFrame, hang: pd.Series | None) -> dict:
    """Alpha pro Jahr (Dezimal) und t, Regression auf f und den festen Hang."""
    d = pd.concat([y.rename("_y"), f] + ([hang.rename("_hang")] if hang is not None else []), axis=1, join="inner").dropna()
    if len(d) < 24:
        return {"monate": len(d)}
    b, t = ols_nw(d["_y"].to_numpy(), d.drop(columns="_y").to_numpy())
    out = {"alpha_jahr": b[0] * 12 / 100, "t": t[0], "monate": len(d), "von": str(d.index[0]), "bis": str(d.index[-1])}
    return out | ({"beta_hang": b[-1], "t_hang": t[-1]} if hang is not None else {})


def anteil(r: pd.DataFrame, pos: dict[str, pd.DataFrame], von: str, bis: str) -> dict:
    """Anteil der Faktoren, deren eigene Wette t ≥ 2 hat (und t ≤ -2), mit mindestens 120 zählenden Monaten im Fenster."""
    out = {}
    for k in ("ein", "zwoelf", "hang"):
        w = zeit(pos[k] * r, von, bis)
        n = w.notna().sum()
        t = pd.Series({c: ols_nw(w[c].dropna().to_numpy())[1][0] for c in n.index[n >= MINDEST]}, dtype=float)
        out[k] = {"anteil_t2": float((t >= 2).mean()) if len(t) else None, "anteil_t_minus2": float((t <= -2).mean()) if len(t) else None, "faktoren": len(t)}
    return out


def wechsel(pos: dict[str, pd.DataFrame], zaehlt: pd.DataFrame, von: str, bis: str) -> dict:
    beide = zeit(zaehlt & zaehlt.shift(1, fill_value=False), von, bis)
    out = {}
    for k, p in pos.items():
        neu = zeit(p != p.shift(1), von, bis) & beide
        q = float(neu.to_numpy().sum() / beide.to_numpy().sum())
        out[k] = {"anteil_monate": q, "pro_jahr": 12 * q}
    return out


def faktorzahl(s: pd.DataFrame, zaehlt: pd.DataFrame, von: str, bis: str, mindest: int = 1) -> dict:
    x = zeit(s, von, bis)
    x = x[x["n"] >= mindest]
    if not len(x):
        return {"monate": 0}
    z = zaehlt.loc[x.index]
    return {"faktoren": int(z.any().sum()), "je_monat_mittel": float(x["n"].mean()), "je_monat_min": int(x["n"].min()), "je_monat_max": int(x["n"].max()),
            "monate": len(x), "von": str(x.index[0]), "bis": str(x.index[-1])}


def fenster(s: pd.DataFrame, f: pd.DataFrame, von: str, bis: str, mindest: int = 1) -> dict:
    x = zeit(s, von, bis)
    x = x[x["n"] >= mindest]
    return {"lage": {k: lage(x[k]) for k in ("ein", "zwoelf", "hang")},
            "alpha": {k: alpha(x[k], f, x["hang"]) for k in ("ein", "zwoelf")},
            "alpha_ohne_hang": {k: alpha(x[k], f, None) for k in ("ein", "zwoelf")},
            "ein_minus_hang": lage(x["ein"] - x["hang"])}


def ja(a: dict) -> bool:
    return bool(a.get("alpha_jahr") is not None and a["alpha_jahr"] > 0 and a["t"] >= 2)


def auswerten(roh: pd.DataFrame, doc: pd.DataFrame, ff5: pd.DataFrame, ff3: pd.DataFrame) -> dict:
    r, weg = auswahl(roh, doc)
    zaehlt, pos = seiten(r)
    s = strategien(r, zaehlt, pos)
    e1, e2 = fenster(s, ff5[FF5], *F1), fenster(s, ff3[FF3], *F2, MIN_F2)
    q1, q2 = ja(e1["alpha"]["ein"]), ja(e2["alpha"]["ein"])
    urteil = "haelt" if q1 and q2 else "teils" if q1 or q2 else "kippt"
    ende = str(s.index[-1])
    null = (r.shift(1) == 0) & zaehlt
    kennzahlen = {
        "faktoren_gesamt": r.shape[1], "signale_roh": roh.shape[1], "weggelassen": weg,
        "nachbau_1963_2024": e1, "vorher_1927_1963": e2,
        "ab_2001": fenster(s, ff5[FF5], *AB2001), "ab_2001_bis_ende": fenster(s, ff5[FF5], AB2001[0], ende),
        "ab_2025": {"lage": {k: lage(zeit(s[k], "2025-01", ende)) for k in ("ein", "zwoelf", "hang")}, "ein_minus_hang": lage(zeit(s["ein"] - s["hang"], "2025-01", ende))},
        "anteil_t2_1963_2024": anteil(r, pos, *F1), "anteil_t2_alles": anteil(r, pos, str(s.index[0]), ende),
        "seitenwechsel_1963_2024": wechsel(pos, zaehlt, *F1),
        "faktorzahl": {"1963_2024": faktorzahl(s, zaehlt, *F1), "1927_1963": faktorzahl(s, zaehlt, *F2, MIN_F2), "1927_1963_alle_monate": faktorzahl(s, zaehlt, *F2),
                       "ab_2025": faktorzahl(s, zaehlt, "2025-01", ende)},
        "rendite_null_im_vormonat": {"alle": int(null.to_numpy().sum()), "1963_2024": int(zeit(null, *F1).to_numpy().sum())},
    }
    # Nach dem Vergleich ergänzt, nur zur Ursachensuche: SMB und HML aus der Drei-Faktoren-Datei statt aus der Fünf-Faktoren-Datei.
    mix = ff3[["Mkt-RF", "SMB", "HML"]].join(ff5[["RMW", "CMA", "UMD"]], how="inner")
    x1 = zeit(s, *F1)
    gemeinsam = zeit(ff5, *F1).index.intersection(ff3.index)
    kennzahlen["diagnose_smb_hml_aus_drei_faktoren"] = {
        "alpha": {k: alpha(x1[k], mix[FF5], x1["hang"]) for k in ("ein", "zwoelf")},
        "max_abstand_smb": float((ff5.loc[gemeinsam, "SMB"] - ff3.loc[gemeinsam, "SMB"]).abs().max()),
        "max_abstand_hml": float((ff5.loc[gemeinsam, "HML"] - ff3.loc[gemeinsam, "HML"]).abs().max()),
        "max_abstand_markt": float((ff5.loc[gemeinsam, "Mkt-RF"] - ff3.loc[gemeinsam, "Mkt-RF"]).abs().max())}
    a1, a2 = e1["alpha"]["ein"], e2["alpha"]["ein"]
    return {
        "urteil": urteil, "von": F1[0], "bis": F1[1],
        "kriterien": [
            {"text": "Frage 1: Alpha der Ein-Monat-Strategie 1963-07 bis 2024-12 über null, t nach Newey-West", "wert": a1.get("t"), "grenze": 2, "erfuellt": q1},
            {"text": "Frage 2: dasselbe 1927-01 bis 1963-06 mit Markt, SMB, HML, UMD, festem Hang, mindestens zehn Faktoren", "wert": a2.get("t"), "grenze": 2, "erfuellt": q2},
        ],
        "kennzahlen": kennzahlen, "bild": {},
        "hinweise": [f"OSAP LS {roh.index[0]} bis {roh.index[-1]}, {roh.shape[1]} Signale; Strategien ab {s.index[0]}",
                     f"French fünf Faktoren und UMD {ff5.index[0]} bis {ff5.index[-1]}, drei Faktoren und UMD {ff3.index[0]} bis {ff3.index[-1]}",
                     "Gegenprüfung, eigener Code; aus werkzeug nur die Lader osap und french"],
    }


def rechnen() -> dict:
    roh = breit(osap("Portfolios/Full Sets Alt/PredictorAltPorts_DecilesVW.parquet"))
    return auswerten(roh, osap("SignalDoc.csv"), *french_faktoren())
