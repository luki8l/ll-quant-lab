"""Studie 7, Israelov (2019): Schützen Put-Optionen besser als weniger Aktien?

Versichert ist der PPUT-Index der Cboe. Die Gegenseite hält eine feste Quote S&P 500 mit Dividenden, der Rest liegt in T-Bills.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import BP, cboe, depot, geldmarkt, kennzahlen, monatsenden, schluss, t_wert

QUOTE_VON, QUOTE_BIS, TEST = "2016-01-01", "2018-12-31", "2019-01-01"
FENSTER = (21, 63, 126, 252)
KRISEN = {"2020": ("2020-02-19", "2020-04-30"), "2022": ("2022-01-03", "2022-10-31")}
SEITEN = ("put", "weniger", "voll")


def beta(y: pd.Series, x: pd.Series) -> float:
    return float(np.cov(y, x)[0, 1] / np.var(x, ddof=1))


def verlust(stand: np.ndarray) -> np.ndarray:
    """Größter Verlust von Hoch zu Tief je Zeile, der erste Stand zählt mit."""
    return (stand / np.maximum.accumulate(stand, axis=-1) - 1).min(axis=-1)


def kleinerer_verlust(put: pd.Series, weniger: pd.Series, tage: int) -> tuple[float, int]:
    """Anteil aller überlappenden Fenster, in denen weniger Aktien den kleineren Verlust hatte, und Anzahl der Fenster."""
    a, b = (verlust(np.lib.stride_tricks.sliding_window_view((1 + r).cumprod().to_numpy(), tage + 1)) for r in (put, weniger))
    return float(np.mean(b > a)), len(a)


def seiten(px: pd.DataFrame, cash: pd.Series, quote: float, von: str, bis: str | None = None) -> pd.DataFrame:
    """Tagesrenditen der drei Seiten. Signal am letzten Handelstag vor `von`, alle drei starten zum Schluss des Tages danach."""
    r = px.pct_change().fillna(0)
    i0 = int(np.flatnonzero(px.index < von)[-1])
    ende = len(px) if bis is None else int((px.index <= bis).sum())
    r, cash = r.iloc[:ende], cash.iloc[:ende]
    d = depot(r[["voll"]], cash, {int(i): np.array([quote]) for i in monatsenden(px.index) if i0 <= i < ende - 1}, 10 * BP)
    out = pd.DataFrame({"put": r["put"], "weniger": d["netto"], "voll": r["voll"]}).loc[d.index]
    out.iloc[0, [0, 2]] = 0.0  # Starttag: gekauft wird erst zum Schluss
    return out


def auswertung(x: pd.DataFrame, cash: pd.Series) -> dict:
    k = {s: kennzahlen(x[s], cash) for s in SEITEN}
    f = {str(n): kleinerer_verlust(x["put"], x["weniger"], n) for n in FENSTER if len(x) > n}
    return {"seiten": k, "fenster": {n: a for n, (a, _) in f.items()}, "anzahl_fenster": {n: z for n, (_, z) in f.items()}, "preis": k["weniger"]["rendite"] - k["put"]["rendite"]}


def krise(x: pd.DataFrame, von: str, bis: str) -> dict:
    """Vom Schluss am Tag `von` bis zum Schluss am Tag `bis`."""
    stand = (1 + x).cumprod().loc[von:bis]
    return {"von": str(stand.index[0].date()), "bis": str(stand.index[-1].date())} | {s: {"verlust": float(verlust(stand[s].to_numpy())), "rendite": float(stand[s].iloc[-1] / stand[s].iloc[0] - 1)} for s in SEITEN}


def urteil(kriterien: list[dict]) -> str:
    return ["kippt", "teils", "haelt"][sum(k["erfuellt"] for k in kriterien)]


def auswerten(put: pd.Series, voll: pd.Series, zins) -> dict:
    """put und voll sind Indexstände, zins(Kalender) gibt die Tagesrendite von T-Bills."""
    luecken = voll.index[voll.index >= "1990-01-01"].difference(put.index)
    px = pd.concat([put.rename("put"), voll.rename("voll")], axis=1, join="inner")
    cash, r = zins(px.index), px.pct_change().dropna()
    steht = r.index[(r["put"] == 0) & (r["voll"].abs() > .001) & (r.index >= "1990-01-01")]
    eich = r.loc[QUOTE_VON:QUOTE_BIS]
    quote = beta(eich["put"], eich["voll"])
    x = seiten(px, cash, quote, TEST)
    a = auswertung(x, cash)
    s = a["seiten"]
    kriterien = [
        {"text": "Weniger Aktien bringt mehr Rendite pro Jahr als die Versicherung (Unterschied)", "wert": a["preis"], "grenze": 0, "erfuellt": a["preis"] > 0},
        {"text": "Weniger Aktien hat den kleineren größten Verlust (Unterschied)", "wert": s["weniger"]["maxdd"] - s["put"]["maxdd"], "grenze": 0, "erfuellt": s["weniger"]["maxdd"] > s["put"]["maxdd"]},
    ]
    m = (1 + x).groupby(x.index.to_period("M")).prod() - 1
    pm = put[put.index <= "2021-06-30"].resample("ME").last().pct_change().dropna()
    return {
        "urteil": urteil(kriterien), "von": str(x.index[0].date()), "bis": str(x.index[-1].date()), "kriterien": kriterien,
        "kennzahlen": {"put_steht_still": [str(t.date()) for t in steht], "quote": quote, "quote_tage": len(eich), "quote_korrelation": float(eich.corr().iloc[0, 1]), "beta_im_test": beta(x["put"].iloc[1:], x["voll"].iloc[1:]),
                       "t_monatsdifferenz": t_wert((m["weniger"] - m["put"]).to_numpy()), "monate": len(m), "anzahl_fenster": a["anzahl_fenster"],
                       "probe_monate_ab_6_prozent_verlust": {"von": str(pm.index[0].date()), "bis": str(pm.index[-1].date()), "anzahl": int((pm <= -.06).sum()), "laut_cboe": 18}},
        "bild": {"seiten": s, "quote": quote, "fenster": a["fenster"], "krisen": {n: krise(x, *z) for n, z in KRISEN.items()},
                 "seit1990": auswertung(seiten(px, cash, quote, "1990-01-01", QUOTE_BIS), cash), "preis": a["preis"]},
        "hinweise": [
            "PPUT und der S&P 500 laufen als Index ohne Handelskosten und Gebühren. Nur weniger Aktien zahlt 10 bp je Umschichtung.",
            "Das Paper wählt die Aktienquote so, dass beide Seiten gleich viel Rendite bringen. Hier kommt sie aus dem Beta und fällt höher aus. Die 97 bis 100 % aus dem Paper sind deshalb kein Vergleichswert.",
            "Die Quote stammt aus 2016 bis 2018. Für die Zeit ab 1990 ist sie im Rückblick gewählt, diese Zahlen sind nur zur Ansicht.",
            f"In der PPUT-Datei fehlen seit 1990 {len(luecken)} Handelstage ({', '.join(str(t.date()) for t in luecken)}). Sie sind auf beiden Seiten mit dem Folgetag zusammengelegt.",
        ],
    }


def rechnen() -> dict:
    return auswerten(cboe("PPUT"), schluss(["^SP500TR"])["^SP500TR"], geldmarkt)
