"""Gegenprüfung zu Nr. 1: Hält das Urteil ohne die Signale, deren Portfolios weit mehr Papiere enthalten als das Signal Size?"""
from __future__ import annotations

import pandas as pd

from .gegenuniversum import firmen
from .gegenverfall import auswahl, breit, spanne
from .werkzeug import french, osap


def rechnen() -> dict:
    doc = osap("SignalDoc.csv").drop_duplicates("Acronym").set_index("Acronym")
    doc = doc[(doc["Cat.Signal"] == "Predictor") & (pd.to_numeric(doc["Year"]) <= 2015)]
    ls = breit(osap("Portfolios/Full Sets OP/PredictorLSretWide.parquet"))
    o, t, _ = auswahl(ls, doc)
    voll = osap("Portfolios/Full Sets OP/PredictorPortsFull.parquet")
    n = firmen(voll)["2016-03":"2025-12"].mean().reindex(o.columns)
    viel = n > 1.1 * n["Size"]
    aus: dict = {"urteil": "-", "grenze": float(1.1 * n["Size"]), "viele": sorted(n.index[viel])}
    for k, s in {"ohne_viele": ~viel, "nur_viele": viel, "ohne_viele_und_io_short": ~viel & (o.columns != "IO_ShortInterest")}.items():
        aus[k] = {"signale": int(s.sum()), "original": float(o.loc[:, s].mean().mean()), "test": float(t.loc[:, s].mean().mean())} | spanne(o.loc[:, s], t.loc[:, s])
    io = voll[(voll["signalname"] == "IO_ShortInterest") & (voll["port"].astype(str) == "LS") & (pd.to_datetime(voll["date"]) >= "2016-03-01")]
    aus["io_short_firmen"] = {"lang": float(io["Nlong"].median()), "kurz": float(io["Nshort"].median())}
    v = french("Portfolios_Formed_on_VAR_CSV.zip")["Value Weighted Returns -- Monthly"] if "Value Weighted Returns -- Monthly" in french("Portfolios_Formed_on_VAR_CSV.zip") else next(iter(french("Portfolios_Formed_on_VAR_CSV.zip").values()))
    d = (v["Lo 10"] - v["Hi 10"]).rename("f")
    d.index = d.index.to_period("M")
    a = osap("Portfolios/Full Sets Alt/PredictorAltPorts_DecilesVW.parquet")
    a = breit(a[a["signalname"] == "MaxRet"])["MaxRet"]
    g = pd.concat([d, a.rename("a")], axis=1)["2012-01":"2025-12"].dropna()
    aus["korrelation_maxret_french"] = float(g.corr().iloc[0, 1])
    return aus
