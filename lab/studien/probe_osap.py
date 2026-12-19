"""Nur Dateikunde für Open Source Asset Pricing: Namen, Spalten, Zeiträume, Firmenzahlen. Keine Renditen. Wird wieder gelöscht."""
import json

import numpy as np
import pandas as pd

from . import werkzeug as w

API = "https://huggingface.co/api/datasets/OpenSourceAP/CrossSection/tree/Data-Release-2026.10/"


def ports(name: str, d: pd.DataFrame) -> None:
    print(f"\n## {name}: {d.shape}, Spalten {dict(d.dtypes.astype(str))}, Signale {d.signalname.nunique()}, doppelt {d.duplicated(['signalname', 'port', 'date']).sum()}")
    print("Ports über alles:", d.port.value_counts().to_dict())
    m = d[d.signalname == "MaxRet"].copy()
    m["date"] = pd.to_datetime(m["date"])
    print("MaxRet je Port:", m.groupby("port").agg(n=("ret", "count"), leer=("ret", lambda x: int(x.isna().sum())), von=("date", "min"), bis=("date", "max"), lag=("signallag", "unique")).to_string())
    for j in ("1975-06", "2005-12", "2012-01", "2025-12"):
        x = m[m.date.dt.strftime("%Y-%m") == j]
        print(j, {p: (a, b) for p, a, b in zip(x.port, x.Nlong, x.Nshort)})


def rechnen() -> dict:
    for ort in ("Portfolios/Full Sets Alt", "Portfolios/Full Sets OP"):
        for f in json.loads(w.holen(API + ort.replace(" ", "%20"), "liste_" + ort[-3:].strip() + ".json")):
            print(f.get("size"), f["path"])
    doc = w.osap("SignalDoc.csv")
    print("\n## SignalDoc", doc.shape, list(doc.columns))
    print(doc["Cat.Signal"].value_counts(dropna=False).to_dict(), "doppelte Namen", doc.Acronym.duplicated().sum())
    p = doc[doc["Cat.Signal"] == "Predictor"]
    print(p[["Year", "SampleStartYear", "SampleEndYear", "Return", "T-Stat", "Sign"]].describe().to_string(), p.Year.dtype)
    print("bis 2015:", (p.Year <= 2015).sum(), "Stichprobe endet nach 2014:", p.loc[(p.Year <= 2015) & (p.SampleEndYear >= 2015), ["Acronym", "Year", "SampleEndYear"]].values.tolist(),
          "Stichprobe endet im Erscheinungsjahr oder später:", p.loc[p.SampleEndYear >= p.Year, ["Acronym", "Year", "SampleEndYear"]].values.tolist())
    print("Vorzeichen:", p.Sign.value_counts(dropna=False).to_dict())
    print("Autoren:", sorted(p.Authors.astype(str).unique()))
    print("MaxRet:", p[p.Acronym == "MaxRet"].T.to_string())
    ls = w.osap("Portfolios/Full Sets OP/PredictorLSretWide.parquet")
    t = pd.to_datetime(ls["date"]).dt.to_period("M")
    print("\n## LSretWide", ls.shape, "Monate lückenlos und einmalig:", bool((np.diff(t.astype("int64")) == 1).all()), t.iloc[0], t.iloc[-1], "leer", set(ls.dtypes.astype(str)))
    print("nur in einer Datei:", sorted(set(ls.columns[1:]) ^ set(p.Acronym)))
    n = ls.drop(columns="date")
    ende = n.apply(lambda s: str(t[s.last_valid_index()]))
    print("Enden vor 2025-12:", ende[ende < "2025-12"].to_dict())
    innen = n.apply(lambda s: int(s.loc[s.first_valid_index(): s.last_valid_index()].isna().sum()))
    print("Lücken innen:", innen[innen > 0].to_dict())
    dez = w.osap("Portfolios/Full Sets Alt/PredictorAltPorts_DecilesVW.parquet")
    ports("DecilesVW", dez)
    op = w.osap("Portfolios/Full Sets OP/PredictorPortsFull.parquet")
    ports("PortsFull (Original)", op)
    a, b = (x[x.signalname == "MaxRet"].set_index(["port", "date"]).ret for x in (dez, op))
    print("MaxRet Original gleich DecilesVW? größte Abweichung:", (a - b).abs().max(), "gemeinsame Zeilen", len(a.index.intersection(b.index)), len(a), len(b))
    try:
        ports("LiqScreen ME > NYSE20", w.osap("Portfolios/Full Sets Alt/PredictorAltPorts_LiqScreen_ME_gt_NYSE20pct.parquet"))
    except Exception as e:  # noqa: BLE001
        print("LiqScreen:", str(e)[:300])
    try:
        notiz = w.holen(w.OSAP + "Release%20Notes%202026.10.md", "osap_notes.md").decode()
        print("\n## Release Notes\n", notiz[:9000])
    except Exception as e:  # noqa: BLE001
        print("Notes:", str(e)[:300])
    return {}
