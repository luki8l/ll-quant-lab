"""Studie 8, Pontiff und Woodgate (2008): Schlagen Firmen mit Rückkäufen die, die ständig Aktien ausgeben?

NI ist die Änderung der splitbereinigten Aktienzahl im letzten Geschäftsjahr. Ken French sortiert jedes Jahr Ende Juni.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import french, t_wert

TEST, ORIGINAL = ("2008-07", "2026-10"), ("1970-07", "2003-12")
GRUPPEN = {"< 0": "NI < 0", "ZERO": "NI = 0", "Lo 20": "Fünftel 1", "Qnt 2": "Fünftel 2", "Qnt 3": "Fünftel 3", "Qnt 4": "Fünftel 4", "Hi 20": "Fünftel 5"}
LAGS = 6


def regression(y: np.ndarray, x: np.ndarray, lags: int = LAGS) -> tuple[np.ndarray, np.ndarray]:
    """Kleinste Quadrate mit Konstante vorne. Koeffizienten und t-Werte nach Newey-West."""
    z = np.column_stack([np.ones(len(y)), x])
    b = np.linalg.lstsq(z, y, rcond=None)[0]
    g, inv = z * (y - z @ b)[:, None], np.linalg.inv(z.T @ z)
    s = g.T @ g
    for k in range(1, lags + 1):
        c = g[k:].T @ g[:-k]
        s += (1 - k / (lags + 1)) * (c + c.T)
    return b, b / np.sqrt(np.diag(inv @ s @ inv))


def differenzen(einfach: pd.DataFrame, groesse: pd.DataFrame) -> pd.DataFrame:
    """Monatsrendite NI < 0 minus oberstes Fünftel, für alle und je Größe."""
    d = {"alle": einfach["< 0"] - einfach["Hi 20"], "gross": groesse["BIG NegNI"] - groesse["BIG HiNI"]}
    d["klein"] = sum(groesse[f"ME{i} NegNI"] - groesse[f"ME{i} HiNI"] for i in (2, 3)) / 2
    return pd.DataFrame(d)


def zeitraum(einfach: pd.DataFrame, groesse: pd.DataFrame, faktoren: pd.DataFrame, von: str, bis: str) -> dict:
    """Alle Kennzahlen eines Zeitraums. Eingaben sind Monatsrenditen als Anteile."""
    e, g, f = (t.loc[von:bis] for t in (einfach, groesse, faktoren))
    soll = len(pd.period_range(von, bis, freq="M"))
    d = differenzen(e, g)
    if not (len(e) == len(g) == len(f) == soll) or d.isna().any().any():
        raise RuntimeError(f"{von} bis {bis}: {len(e)}, {len(g)}, {len(f)} statt {soll} Monate, {int(d.isna().sum().sum())} leere Werte")
    b, t = regression(d["alle"].to_numpy(), f[["Mkt-RF"]].to_numpy())
    return {
        "von": von, "bis": bis, "monate": soll,
        "gruppen": {n: float(e[s].mean() * 12) for s, n in GRUPPEN.items()},
        "differenz": {"monat": float(d["alle"].mean()), "t": t_wert(d["alle"].to_numpy(), LAGS), "schwankung_monat": float(d["alle"].std(ddof=1))},
        "groesse": {n: {"monat": float(d[n].mean()), "t": t_wert(d[n].to_numpy(), LAGS)} for n in ("gross", "klein")},
        "alpha": {"monat": float(b[0]), "t": float(t[0]), "beta": float(b[1])},
        "markt": float((f["Mkt-RF"] + f["RF"]).mean() * 12),
    }


def urteil(diff: float, t: float, gross: float, klein: float) -> str:
    if diff <= 0 or t < 1:
        return "kippt"
    return "haelt" if t >= 2 and gross > 0 and klein > 0 else "teils"


def aufbau(tabellen: dict[str, pd.DataFrame]) -> dict:
    """Was in den Gruppen steckt: mittleres Wachstum der Aktienzahl je Sortierjahr und Zahl der Firmen, im Testfenster."""
    ni, n = tabellen["Value-Weighted Average of NI"].loc[TEST[0][:4]:TEST[1][:4]] / 100, tabellen["Number of Firms in Portfolios"].loc[TEST[0]:TEST[1]]
    return {"aktienwachstum": {g: float(ni[s].mean()) for s, g in GRUPPEN.items()}, "kleinstes_wachstum_fuenftel_1": float(ni["Lo 20"].min()), "firmen": {g: float(n[s].mean()) for s, g in GRUPPEN.items()}}


def auswerten(einfach: pd.DataFrame, groesse: pd.DataFrame, faktoren: pd.DataFrame) -> dict:
    neu, alt = (zeitraum(einfach, groesse, faktoren, *z) for z in (TEST, ORIGINAL))
    diff, t, gross, klein = neu["differenz"]["monat"], neu["differenz"]["t"], neu["groesse"]["gross"]["monat"], neu["groesse"]["klein"]["monat"]
    beide = lambda s: {"test": neu[s], "original": alt[s]}
    return {
        "urteil": urteil(diff, t, gross, klein), "von": f"{TEST[0]}-01", "bis": str(einfach.loc[: TEST[1]].index[-1].date()),
        "kriterien": [
            {"text": "Rückkäufer bringen pro Monat mehr als die größten Ausgeber", "wert": diff, "grenze": 0, "erfuellt": diff > 0},
            {"text": "Der Abstand ist mehr als Zufall (t-Wert)", "wert": t, "grenze": 2, "erfuellt": t >= 2},
            {"text": "Auch bei den Großen positiv, pro Monat", "wert": gross, "grenze": 0, "erfuellt": gross > 0},
            {"text": "Auch bei den Kleinen positiv, pro Monat", "wert": klein, "grenze": 0, "erfuellt": klein > 0},
        ],
        "kennzahlen": {"test": neu, "original": alt, "nachrechnung_linnainmaa_roberts": {"original": {"monat": .0030, "t": 3.40}, "nach_der_entdeckung": {"monat": .0004, "t": .42}}},
        "bild": {s: beide(s) for s in ("gruppen", "differenz", "groesse", "alpha", "markt")},
        "hinweise": [
            "Die Portfolios rechnen ohne Handelskosten und ohne Leihkosten für die Leerverkäufe. Die zahlt man in echt auf beiden Seiten.",
            "Das Original misst die Aktienzahl anders (Monat t−18 bis t−6, gleich gewichtet, Regression). Ken French sortiert einmal im Jahr und gewichtet nach Börsenwert.",
            "Die Fünftel teilen nur Firmen, deren Aktienzahl wächst. Fünftel 5 sind die größten Ausgeber.",
            "Nicht blind: Linnainmaa und Roberts hatten die ersten Jahre nach 2008 schon gerechnet.",
        ],
    }


def rechnen() -> dict:
    tabellen = french("Portfolios_Formed_on_NI_CSV.zip")
    groesse = french("25_Portfolios_ME_NI_5x5_CSV.zip")["Average Value Weighted Returns -- Monthly"]
    faktoren = next(iter(french("F-F_Research_Data_Factors_CSV.zip").values()))
    d = auswerten(tabellen["Value Weighted Returns -- Monthly"] / 100, groesse / 100, faktoren / 100)
    d["kennzahlen"]["aufbau"] = aufbau(tabellen)
    return d
