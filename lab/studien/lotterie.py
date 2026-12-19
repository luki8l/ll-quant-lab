"""Studie 9, Lotterie (Bali, Cakici, Whitelaw 2011): Enttäuschen Aktien nach einem riesigen Tagessprung?

Festgelegt vor der ersten Rechnung, wo REGELN.md offen ist:
- A: Datei DecilesVW. B: Datei LiqScreen_ME_gt_NYSE20pct, Zehntel neu gebildet aus den Firmen über dem 20-%-Punkt der NYSE, ebenfalls nach Börsenwert gewichtet.
- Open Source Asset Pricing dreht das Signal um: Port 10 ist das ruhigste Zehntel, Port 01 das wildeste.
- t-Wert nach Newey-West mit 6 Lags. Jahreswert = Monatsmittel mal 12.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import werkzeug as w
from .verfall import QUELLE, komma

VON, BIS = "2012-01", "2025-12"
ALT = ("1962-07", "2005-12")  # Zeitraum des Papers
PORTS = [f"{i:02d}" for i in range(1, 11)]


def zehntel(d: pd.DataFrame, vorzeichen: float, name: str = "MaxRet") -> tuple[pd.DataFrame, float]:
    """Monatsrenditen als Dezimalzahl, Spalten 1 (ruhigstes) bis 10 (wildestes), dazu Firmen je Zehntel im Testfenster. Prüft Lücken und Richtung."""
    d = d[d["signalname"] == name]
    d = d.assign(date=pd.PeriodIndex(pd.to_datetime(d["date"]), freq="M"))
    r = d.pivot(index="date", columns="port", values="ret").astype(float).loc[ALT[0]: BIS] / 100
    if (np.diff(r.index.asi8) != 1).any() or str(r.index[0]) != ALT[0] or str(r.index[-1]) != BIS or r[[*PORTS, "LS"]].isna().any().any():
        raise RuntimeError("Zehntel haben Lücken")
    if (r["LS"] - r["10"] + r["01"]).abs().max() > 1e-6:
        raise RuntimeError("LS ist nicht Port 10 minus Port 01")
    sprung = (d[d["port"].isin(PORTS)].assign(s=lambda x: x["signallag"] * vorzeichen)).groupby("port")["s"].median()
    ports = PORTS[::-1] if vorzeichen < 0 else PORTS
    if not sprung[ports].is_monotonic_increasing:
        raise RuntimeError("Richtung der Zehntel passt nicht zum Signal")
    firmen = d[d["port"].isin(PORTS) & (d["date"] >= pd.Period(VON, "M"))]["Nlong"].mean()
    return r[ports].set_axis(range(1, 11), axis=1), float(firmen)


def abstand(r: pd.DataFrame, von: str, bis: str) -> dict:
    """Ruhigstes minus wildestes Zehntel, positiv heißt: Das Paper hat recht."""
    x = (r[1] - r[10]).loc[von:bis]
    return {"monate": len(x), "pro_monat": float(x.mean()), "pro_jahr": float(x.mean() * 12), "t": w.t_wert(x.to_numpy()), "t_einfach": float(x.mean() / x.std(ddof=1) * len(x) ** .5)}


def urteil(a: float, b: float) -> str:
    return ["kippt", "teils", "haelt"][(a >= 2) + (b >= 2)]


def auswerten(alle: pd.DataFrame, ohne: pd.DataFrame, doc: pd.DataFrame) -> dict:
    zeile = doc.set_index("Acronym").loc["MaxRet"]
    ra, na = zehntel(alle, zeile["Sign"])
    rb, nb = zehntel(ohne, zeile["Sign"])
    alt = {"A": abstand(ra, *ALT), "B": abstand(rb, *ALT)}
    if alt["A"]["pro_monat"] <= 0:
        raise RuntimeError("Vorzeichen im Originalzeitraum stimmt nicht")
    a, b = abstand(ra, VON, BIS), abstand(rb, VON, BIS)
    ta, tb = ra.loc[VON:BIS], rb.loc[VON:BIS]
    noetig = 200 * abs(a["pro_monat"] / a["t"])
    wert = lambda x: 100 * (1 + x).cumprod()
    je_jahr = lambda x: float((1 + x).prod() ** (12 / len(x)) - 1)
    return {
        "urteil": urteil(a["t"], b["t"]), "von": VON, "bis": BIS, "quelle": QUELLE,
        "kriterien": [
            {"text": "Alle Aktien: Das ruhigste Zehntel schlägt das wildeste mit t-Wert ab 2.", "wert": a["t"], "grenze": 2, "erfuellt": a["t"] >= 2},
            {"text": "Ohne Kleinstfirmen: Das ruhigste Zehntel schlägt das wildeste mit t-Wert ab 2.", "wert": b["t"], "grenze": 2, "erfuellt": b["t"] >= 2}],
        "kennzahlen": {
            "A": a, "B": b, "original": {"von": ALT[0], "bis": ALT[1], **alt, "paper": {"pro_monat": float(zeile["Return"]) / 100, "t": float(zeile["T-Stat"])}},
            "rendite_pro_jahr": {"alle": {"ruhig": je_jahr(ta[1]), "wild": je_jahr(ta[10])}, "ohne_kleinste": {"ruhig": je_jahr(tb[1]), "wild": je_jahr(tb[10])}},
            "vola_pro_jahr": {"alle": {"ruhig": float(ta[1].std() * 12**.5), "wild": float(ta[10].std() * 12**.5)}, "ohne_kleinste": {"ruhig": float(tb[1].std() * 12**.5), "wild": float(tb[10].std() * 12**.5)}},
            "aus_100_dollar": {"alle": {"ruhig": float(wert(ta[1]).iloc[-1]), "wild": float(wert(ta[10]).iloc[-1])}, "ohne_kleinste": {"ruhig": float(wert(tb[1]).iloc[-1]), "wild": float(wert(tb[10]).iloc[-1])}},
            "firmen_je_zehntel": {"alle": na, "ohne_kleinste": nb}},
        "bild": {
            "zehntel": {"alle": (ta.mean() * 12).tolist(), "ohne_kleinste": (tb.mean() * 12).tolist()}, "markt": None,
            "kurve": {"start": str(pd.Period(VON, "M") - 1), "reihen": {n: [100.0, *wert(ta[s]).round(1)] for n, s in (("ruhig", 1), ("wild", 10))}}},
        "hinweise": [
            "Zehntel 1 ist das ruhigste, Zehntel 10 das wildeste. Die Höhe ist das Monatsmittel mal 12, nicht die Rendite mit Zinseszins.",
            "Ohne Kleinstfirmen heißt: Die Zehntel werden neu gebildet, nur aus Firmen über dem 20-%-Punkt der NYSE beim Börsenwert.",
            f"Geringe Trennschärfe: Für t = 2 müsste der Abstand über alle Aktien {komma(noetig, 2)} % pro Monat betragen. Im Originalzeitraum waren es {komma(100 * alt['A']['pro_monat'], 2)} %.",
            "Der Gesamtmarkt steht nicht in den Daten von Open Source Asset Pricing.",
            "Renditen mit Dividenden, vor Handelskosten und Leihgebühr. Die Zehntel werden jeden Monat neu gebildet.",
            "Die Kurve startet Ende Dezember 2011 bei 100. Der erste Testmonat ist Januar 2012."]}


def rechnen() -> dict:
    ort = "Portfolios/Full Sets Alt/PredictorAltPorts_"
    return auswerten(w.osap(ort + "DecilesVW.parquet"), w.osap(ort + "LiqScreen_ME_gt_NYSE20pct.parquet"), w.osap("SignalDoc.csv"))
