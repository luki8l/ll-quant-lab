"""Gegenrechnung zu Nr. 1 (Verfall), nur nach REGELN.md."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .gegenhelfer import zieh_zaehler
from .werkzeug import osap

TEST = (pd.Period("2016-03", "M"), pd.Period("2025-12", "M"))


def breit(d: pd.DataFrame) -> pd.DataFrame:
    sp = next(c for c in d.columns if c.lower() in ("date", "yyyymm"))
    d = d.set_index(pd.PeriodIndex(pd.to_datetime(d[sp]), freq="M")).drop(columns=sp)
    if "signalname" in d.columns:
        d = d[d["port"].astype(str) == "LS"].reset_index(names="m").pivot(index="m", columns="signalname", values="ret")
    if d.index.duplicated().any():
        raise ValueError("doppelte Monate")
    d = d.astype(float)
    return d.reindex(pd.period_range(d.index.min(), d.index.max(), freq="M"))


def fenster(d: pd.DataFrame, von: pd.Series, bis: pd.Series) -> pd.DataFrame:
    """Nur Monate zwischen Januar von und Dezember bis je Signal, sonst leer."""
    jahr = pd.Series(d.index.year, d.index)
    return pd.DataFrame({s: d[s].where((jahr >= von[s]) & (jahr <= bis[s])) for s in von.index if s in d.columns})


def auswahl(d: pd.DataFrame, doc: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    orig = fenster(d, doc["SampleStartYear"], doc["SampleEndYear"])
    test = d.loc[TEST[0]:TEST[1], orig.columns]
    gut = (orig.notna().sum() >= 60) & (test.notna().sum() >= 60)
    return orig.loc[:, gut], test.loc[:, gut], doc.loc[gut.index[gut]]


def schnitt(x: pd.DataFrame, z: np.ndarray) -> np.ndarray:
    """Je Zug: erst Mittel je Signal über die gezogenen Monate, dann Mittel über die Signale."""
    m = x.notna().to_numpy(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        je = (z @ np.nan_to_num(x.to_numpy())) / (z @ m)
    return np.nanmean(je, axis=1)


def spanne(orig: pd.DataFrame, test: pd.DataFrame, zuege: int = 10_000) -> dict:
    o = orig.loc[orig.notna().any(axis=1).idxmax(): orig.index[orig.notna().any(axis=1)][-1]]
    a = schnitt(o, zieh_zaehler(len(o), 12, zuege, 11))
    b = schnitt(test, zieh_zaehler(len(test), 12, zuege, 12))
    r = 1 - b / a
    return {"rueckgang": float(1 - test.mean().mean() / orig.mean().mean()), "unten": float(np.percentile(r, 2.5)), "oben": float(np.percentile(r, 97.5)),
            "orig_unten": float(np.percentile(a, 2.5)), "test_unten": float(np.percentile(b, 2.5)), "test_oben": float(np.percentile(b, 97.5)),
            "orig_monate": len(o), "orig_von": str(o.index[0])}


def rechnen() -> dict:
    roh = osap("SignalDoc.csv")
    print(list(roh.columns))
    klasse = next(c for c in roh.columns if c.startswith("Cat.Signal"))
    print(roh[klasse].value_counts().to_dict())
    doc = roh.drop_duplicates("Acronym").set_index("Acronym")
    for c in ("Year", "SampleStartYear", "SampleEndYear"):
        doc[c] = pd.to_numeric(doc[c], errors="coerce")
    doc = doc[(doc[klasse] == "Predictor") & (doc["Year"] <= 2015)]
    op = breit(osap("Portfolios/Full Sets OP/PredictorLSretWide.parquet"))
    print("OP", op.shape, op.index[0], op.index[-1], "fehlt in OP:", sorted(set(doc.index) - set(op.columns)))
    orig, test, d = auswahl(op, doc)
    nach = fenster(op, d["Year"] + 1, d["Year"] * 0 + 2025)
    zw = fenster(op, d["SampleEndYear"] + 1, d["Year"])
    je = pd.DataFrame({"o": orig.mean(), "t": test.mean(), "z": zw.mean(), "n": nach.mean()})
    anteil = 1 - je["t"] / je["o"]
    aus = {"urteil": "-", "signale": len(d), "monate_test": len(test), "test_von": str(test.index[0]), "test_bis": str(test.index[-1]),
           "mittel": {k: float(v) for k, v in je.mean().items()}, "median_orig": float(je["o"].median()), "median_test": float(je["t"].median()),
           "anteil_test_negativ": float((je["t"] < 0).mean()), "anteil_mehr_als_halb_weg": float((anteil >= .5).mean()), "anteil_test_besser": float((je["t"] >= je["o"]).mean()), "orig_negativ": int((je["o"] <= 0).sum()),
           "zwischen_rueckgang": float(1 - je["z"].mean() / je["o"][je["z"].notna()].mean()), "ohne_zwischen": int(je["z"].isna().sum()),
           "op": spanne(orig, test), "optionen_enden_frueh": int((test.notna().sum() < 110).sum())}
    # andere Lesart: nur Monate zählen, nicht Signale
    aus["gepoolt"] = float(1 - np.nanmean(test.to_numpy()) / np.nanmean(orig.to_numpy()))
    vw = breit(osap("Portfolios/Full Sets Alt/PredictorAltPorts_DecilesVW.parquet"))
    o2, t2, d2 = auswahl(vw, doc)
    aus["vw"] = {"signale": len(d2), "orig": float(o2.mean().mean()), "test": float(t2.mean().mean())} | spanne(o2, t2)
    gem = orig.columns.intersection(o2.columns)
    aus["vw_gleiche_signale"] = {"signale": len(gem), "op": float(1 - test[gem].mean().mean() / orig[gem].mean().mean()), "vw": float(1 - t2[gem].mean().mean() / o2[gem].mean().mean())}
    r = aus["op"]
    aus["urteil"] = "haelt" if r["rueckgang"] >= .5 and r["unten"] > 0 else "kippt" if r["rueckgang"] < .25 else "teils"
    return aus
