"""Einmalige Datenkontrolle: Ist der Ausreißer IO_ShortInterest ein Fehler, und warum fehlen Signale bei den Zehnteln? Wird wieder gelöscht."""
import pandas as pd

from . import werkzeug as w


def rechnen() -> dict:
    op = w.osap("Portfolios/Full Sets OP/PredictorPortsFull.parquet")
    x = op[op.signalname == "IO_ShortInterest"].copy()
    x["date"] = pd.to_datetime(x["date"])
    for name, a, b in (("original", "1980-01", "2002-12"), ("test", "2016-03", "2025-12")):
        y = x[(x.date >= a) & (x.date < pd.Timestamp(b) + pd.offsets.MonthBegin(1))]
        print(name, y.groupby("port").agg(n=("ret", "count"), mittel=("ret", "mean"), median=("ret", "median"), tief=("ret", "min"), hoch=("ret", "max"), long_=("Nlong", "median"), short_=("Nshort", "median")).round(2).to_string())
    doc = w.osap("SignalDoc.csv").set_index("Acronym")
    print(doc.loc["IO_ShortInterest", ["SampleStartYear", "SampleEndYear", "Return", "T-Stat", "Stock Weight", "LS Quantile", "Filter", "Detailed Definition"]].to_string())
    dez = set(w.osap("Portfolios/Full Sets Alt/PredictorAltPorts_DecilesVW.parquet").signalname.unique())
    p = doc[doc["Cat.Signal"] == "Predictor"]
    print("ohne Zehntel:", p[~p.index.isin(dez)]["Cat.Form"].value_counts().to_dict(), "mit:", p[p.index.isin(dez)]["Cat.Form"].value_counts().to_dict())
    return {}
