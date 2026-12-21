"""Nr. 35 Komplexität: Kelly, Malamud, Zhou (2024) gegen Nagel (2025). Regeln in REGELN.md, Nr. 35.

Daten: Monatsdatei von Amit Goyal (Welch und Goyal), nur auf GitHub geladen. Im Ergebnis stehen nur Kennzahlen.

Lesarten, vor dem ersten Lauf festgelegt: Standardabweichung der Prädiktoren mit ddof=1, die der Merkmale im Fenster mit ddof=0,
die Varianz für das Momentum mit ddof=1 über die 12 Trainingsmonate. Der Kontrolllauf nimmt 15 Zufallsreihen über die ganze Länge,
je AR(1) mit der Autokorrelation des echten standardisierten Prädiktors, und standardisiert sie wie die echten. Zufallsströme:
Hauptlauf default_rng(35), Zufallsreihen default_rng([35, 1]), Merkmale im Kontrolllauf default_rng([35, 2])."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from .werkzeug import holen

URL = "https://docs.google.com/spreadsheets/d/1bM7vCWd3WOt95Sf9qjLPZjoiafgF_8EG/gviz/tq?tqx=out:csv&sheet=Monthly"
NAMEN = ["dfy", "infl", "svar", "de", "lty", "tms", "tbl", "dfr", "dp", "dy", "ltr", "ep", "bm", "ntis", "ret_lag"]
T, P, GAMMA, ZIEHUNGEN, START = 12, 12_000, 2.0, 100, 35
Z = {"z1e3": 1e3, "z1e-3": 1e-3}
ABSCHNITTE = {"1930_1974": (193001, 197412), "1975_2020": (197501, 202012), "ab_2021": (202101, 999912)}


# --- Daten ---------------------------------------------------------------------------------------------------------------

def tabelle(roh: bytes) -> pd.DataFrame:
    """Monatsdatei lesen. Spaltennamen klein, Zahlen ohne Tausenderzeichen."""
    d = pd.read_csv(io.BytesIO(roh), dtype=str)
    d.columns = [str(c).strip().lower() for c in d.columns]
    for c in d.columns:
        d[c] = pd.to_numeric(d[c].str.replace(",", "", regex=False).str.strip(), errors="coerce")
    d = d.dropna(subset=["yyyymm"]).astype({"yyyymm": int}).set_index("yyyymm").sort_index()
    return d


def praediktoren(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Die 15 Prädiktoren wie bei KMZ und die Überrendite des Markts, je Monat."""
    ret = d["crsp_spvw"] - d["rfree"]
    g = pd.DataFrame(index=d.index)
    g["dfy"] = d["baa"] - d["aaa"]
    g["infl"] = d["infl"].shift(1)  # erst einen Monat später bekannt
    g["svar"] = d["svar"]
    g["de"] = np.log(d["d12"]) - np.log(d["e12"])
    g["lty"] = d["lty"]
    g["tms"] = d["lty"] - d["tbl"]
    g["tbl"] = d["tbl"]
    g["dfr"] = d["corpr"] - d["ltr"]
    g["dp"] = np.log(d["d12"]) - np.log(d["index"])
    g["dy"] = np.log(d["d12"]) - np.log(d["index"].shift(1))
    g["ltr"] = d["ltr"]
    g["ep"] = np.log(d["e12"]) - np.log(d["index"])
    g["bm"] = d["b/m"]
    g["ntis"] = d["ntis"]
    g["ret_lag"] = ret  # bekannt am Monatsende, für die Vorhersage des nächsten Monats
    voll = g.notna().all(axis=1) & ret.notna()
    erst, letzt = voll.idxmax(), voll[::-1].idxmax()
    g, ret = g.loc[erst:letzt], ret.loc[erst:letzt]
    if g.isna().any().any() or ret.isna().any():
        raise RuntimeError(f"Lücken in den Daten: {g.isna().sum().to_dict()}")
    return g, ret


def standardisieren(g: np.ndarray, r: np.ndarray, mindest: int = 36) -> tuple[np.ndarray, np.ndarray]:
    """Prädiktoren durch die Standardabweichung aller Monate bis heute (mindestens 36), nicht entmittelt.
    Zielrendite durch die Wurzel des Mittels der letzten 12 quadrierten Renditen bis zum Vormonat. Fehlt etwas: nan."""
    n = len(r)
    gs, rs = np.full_like(g, np.nan), np.full(n, np.nan)
    for t in range(mindest - 1, n):
        gs[t] = g[t] / g[: t + 1].std(axis=0, ddof=1)
    for t in range(12, n):
        rs[t] = r[t] / np.sqrt(np.mean(r[t - 12 : t] ** 2))
    return gs, rs


# --- Rechenkern ----------------------------------------------------------------------------------------------------------

def gewichte(G: np.ndarray, starts: np.ndarray, rng: np.random.Generator, ziehungen: int, p: int = P) -> np.ndarray:
    """Für jede Vorhersage t die Gewichte auf die 12 Trainingsrenditen, je z, gemittelt über die Ziehungen.

    Ridge in dualer Form: Vorhersage = k' (zT I + K)^-1 y mit K = S S' und k = S s_t, die Merkmale im Fenster
    durch ihre Standardabweichung über die 12 Trainingsmonate geteilt. Rückgabe: (len(Z), len(starts), T)."""
    aus = np.zeros((len(Z), len(starts), T))
    zs = np.array(list(Z.values()))
    for _ in range(ziehungen):
        W = rng.standard_normal((p // 2, G.shape[1]))
        A = GAMMA * G @ W.T
        F = np.hstack([np.sin(A), np.cos(A)])
        for j, t in enumerate(starts):
            S = F[t - T : t]
            sd = S.std(axis=0)
            sd[sd < 1e-12] = 1.0
            S = S / sd
            s = F[t] / sd
            K, k = S @ S.T, S @ s
            for i, z in enumerate(zs):
                aus[i, j] += np.linalg.solve(z * T * np.eye(T) + K, k)
    return aus / ziehungen


def momentum(G: np.ndarray, y: np.ndarray, starts: np.ndarray) -> np.ndarray:
    """Nagel (2025), Gleichung 14: Kehrwert der mittleren Varianz der Prädiktoren im Fenster mal linear fallend gewichtetes Mittel der letzten 12 Zielrenditen."""
    w = np.arange(T, 0, -1) / 78.0  # jüngste Rendite 12/78
    aus = np.zeros(len(starts))
    for j, t in enumerate(starts):
        var = G[t - T : t].var(axis=0, ddof=1).mean()
        aus[j] = (w @ y[t : t - T : -1]) / var
    return aus


def hac(y: np.ndarray, X: np.ndarray, lags: int = 6) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Kleinste Quadrate mit Achsenabschnitt, Newey-West-Standardfehler. Gibt Koeffizienten, t-Werte und Reste zurück."""
    X = np.column_stack([np.ones(len(y)), X])
    XtX = np.linalg.inv(X.T @ X)
    b = XtX @ X.T @ y
    e = y - X @ b
    u = X * e[:, None]
    S = u.T @ u
    for k in range(1, lags + 1):
        g = u[k:].T @ u[:-k]
        S += (1 - k / (lags + 1)) * (g + g.T)
    se = np.sqrt(np.diag(XtX @ S @ XtX))
    return b, b / se, e


def bewerten(strat: np.ndarray, markt: np.ndarray, mom: np.ndarray) -> dict:
    """Sharpe, Alpha gegen den Markt und gegen Markt plus Momentum, mal Wurzel aus 12 wo sinnvoll."""
    sr = lambda x: float(x.mean() / x.std(ddof=1) * np.sqrt(12))  # noqa: E731
    b1, t1, e1 = hac(strat, markt)
    b2, t2, e2 = hac(strat, np.column_stack([markt, mom]))
    bm, tm, em = hac(mom, markt)
    return {"monate": len(strat), "sharpe": sr(strat), "sharpe_markt": sr(markt), "sharpe_mom": sr(mom),
            "alpha_t": float(t1[0]), "ir": float(b1[0] / e1.std(ddof=1) * np.sqrt(12)),
            "alpha_t_mom": float(t2[0]), "ir_mom": float(b2[0] / e2.std(ddof=1) * np.sqrt(12)), "beta_mom_t": float(t2[2]),
            "mom_alpha_t": float(tm[0]), "mom_ir": float(bm[0] / em.std(ddof=1) * np.sqrt(12)), "korrelation": float(np.corrcoef(strat, mom)[0, 1])}


def lauf(G: np.ndarray, ys: dict[str, np.ndarray], monate: np.ndarray, rng: np.random.Generator) -> dict:
    """Ganze Rechnung für eine Prädiktor-Matrix G (schon standardisiert) und mehrere Zielrenditen."""
    gueltig = np.isfinite(G).all(axis=1) & np.isfinite(ys["standard"])
    erst = int(np.argmax(gueltig))
    starts = np.arange(erst + T, len(monate) - 1)
    starts = starts[[bool(gueltig[t - T : t + 1].all() and np.isfinite(ys["standard"][t - T + 1 : t + 2]).all()) for t in starts]]
    a = gewichte(G, starts, rng, ZIEHUNGEN, P)
    aus = {"erster": int(monate[starts[0] + 1]), "letzter": int(monate[starts[-1] + 1]), "gewichte": {}}
    for name, y in ys.items():
        train = np.stack([y[t - T + 1 : t + 1] for t in starts])  # Zielrenditen der Paare s = t-12 ... t-1
        ziel, mom = y[starts + 1], momentum(G, y, starts) * y[starts + 1]
        for i, zn in enumerate(Z):
            vor = (a[i] * train).sum(axis=1)
            strat = vor * ziel
            teile = {"alles": np.ones(len(starts), bool)} | {k: (monate[starts + 1] >= v[0]) & (monate[starts + 1] <= v[1]) for k, v in ABSCHNITTE.items()}
            aus[f"{name}_{zn}"] = {k: bewerten(strat[m], ziel[m], mom[m]) if m.sum() > 24 else None for k, m in teile.items()}
    for i, zn in enumerate(Z):
        g = a[i][:, ::-1]  # Spalte 0 = jüngster Monat
        aus["gewichte"][zn] = (g.mean(axis=0) / np.abs(g.mean(axis=0)).sum()).tolist()
    return aus


def zufall(G: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Kontrolle: 15 Zufallsreihen über die ganze Länge, so träge wie die echten Prädiktoren (AR(1) mit deren Autokorrelation), ohne Information."""
    ok = np.isfinite(G).all(axis=1)
    X = np.zeros_like(G)
    for j in range(G.shape[1]):
        x = G[ok, j]
        rho = float(np.corrcoef(x[1:], x[:-1])[0, 1])
        e = rng.standard_normal(len(G))
        X[0, j] = e[0]
        for t in range(1, len(G)):
            X[t, j] = rho * X[t - 1, j] + np.sqrt(1 - rho**2) * e[t]
    return X


def urteilen(a: dict) -> str:
    if a["alpha_t"] < 2:
        return "kippt"
    return "teils" if a["alpha_t_mom"] < 2 else "haelt"


def rechnen() -> dict:
    d = tabelle(holen(URL, "goyal_monthly.csv", tage=30))
    g, ret = praediktoren(d)
    monate = g.index.to_numpy()
    gs, rs = standardisieren(g.to_numpy(float), ret.to_numpy(float))
    ys = {"standard": rs, "roh": ret.to_numpy(float)}
    rng = np.random.default_rng(START)
    echt = lauf(gs, ys, monate, rng)
    gz, _ = standardisieren(zufall(gs, np.random.default_rng([START, 1])), rs)
    kontrolle = lauf(gz, {"standard": rs, "roh": ys["roh"]}, monate, np.random.default_rng([START, 2]))
    h = echt["standard_z1e3"]["alles"]
    return {
        "urteil": urteilen(h), "von": str(echt["erster"]), "bis": str(echt["letzter"]),
        "kriterien": [
            {"text": "Alpha gegenüber dem Markt mit t ≥ 2", "wert": h["alpha_t"], "grenze": 2.0, "erfuellt": h["alpha_t"] >= 2},
            {"text": "Alpha bleibt mit Momentum in der Regression bei t ≥ 2", "wert": h["alpha_t_mom"], "grenze": 2.0, "erfuellt": h["alpha_t_mom"] >= 2},
        ],
        "kennzahlen": {"haupt": echt["standard_z1e3"], "ridgeless": echt["standard_z1e-3"], "roh": echt["roh_z1e3"], "roh_ridgeless": echt["roh_z1e-3"],
                       "kontrolle": kontrolle["standard_z1e3"], "kontrolle_roh": kontrolle["roh_z1e3"], "datei_bis": int(monate[-1]), "datei_von": int(monate[0]),
                       "ziehungen": ZIEHUNGEN, "p": P, "t": T, "monate_haupt": h["monate"]},
        "bild": {"gewichte": echt["gewichte"], "gewichte_kontrolle": kontrolle["gewichte"], "nagel": (np.arange(T, 0, -1) / 78.0).tolist()},
        "hinweise": ["Nur Kennzahlen, keine Reihen aus der Datei von Goyal und CRSP.", "Wir mitteln die Vorhersage über 100 Ziehungen, KMZ die Kennzahlen über 1.000."],
    }
