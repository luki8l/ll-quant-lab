"""Gegenrechnung zu Nr. 9 (Lotterie), nur nach REGELN.md."""
from __future__ import annotations

import pandas as pd

from .gegenhelfer import einfach_t, hac_t
from .werkzeug import osap

DATEIEN = {"A": "PredictorAltPorts_DecilesVW", "B": "PredictorAltPorts_LiqScreen_ME_gt_NYSE20pct"}


def kurz(x: pd.Series) -> dict:
    x = x.dropna()
    return {"monate": len(x), "von": str(x.index[0]), "bis": str(x.index[-1]), "mittel": float(x.mean()), "t_nw6": hac_t(x), "t_einfach": einfach_t(x)}


def rechnen() -> dict:
    doc = osap("SignalDoc.csv").set_index("Acronym").loc["MaxRet"]
    print(doc.to_string())
    aus: dict = {"urteil": "-"}
    for k, datei in DATEIEN.items():
        d = osap(f"Portfolios/Full Sets Alt/{datei}.parquet")
        d = d[d["signalname"] == "MaxRet"].copy()
        print(k, list(d.columns), d["port"].astype(str).value_counts().to_dict())
        d["m"], d["port"] = pd.to_datetime(d["date"]).dt.to_period("M"), d["port"].astype(str)
        p = d.pivot(index="m", columns="port", values="ret").astype(float)
        beine = sorted((c for c in p.columns if c != "LS"), key=int)
        unten, oben = p[beine[0]], p[beine[-1]]
        probe = float((p["LS"] - (oben - unten)).abs().max())  # OSAP dreht das Vorzeichen schon in den Beinen
        probe2 = float((p["LS"] - (unten - oben)).abs().max())
        mk = {c: float(p[c][:"2005-12"].mean()) for c in beine}
        sp = {c: float(p[c]["2012-01":"2025-12"].mean()) for c in beine}
        vol = {c: float(p[c]["2012-01":"2025-12"].std()) for c in beine}
        firmen = d[d["port"] != "LS"].assign(n=lambda z: z[[c for c in z.columns if c in ("Nlong", "Nshort")]].sum(axis=1)).pivot(index="m", columns="port", values="n")["2012-01":"2025-12"].mean()
        aus[k] = {"LS_test": kurz(p["LS"]["2012-01":"2025-12"]), "LS_original": kurz(p["LS"][:"2005-12"]), "LS_1962_07": kurz(p["LS"]["1962-07":"2005-12"]), "LS_gegen_oben_minus_unten": probe, "LS_gegen_unten_minus_oben": probe2,
                  "mittel_vor_2006": mk, "mittel_test": sp, "streuung_test": vol, "firmen": {str(i): float(v) for i, v in firmen.items()}}
    g = sum(aus[k]["LS_test"]["t_nw6"] >= 2 for k in "AB")
    aus["urteil"] = ["kippt", "teils", "haelt"][g]
    aus["urteil_einfach_t"] = ["kippt", "teils", "haelt"][sum(aus[k]["LS_test"]["t_einfach"] >= 2 for k in "AB")]
    return aus
