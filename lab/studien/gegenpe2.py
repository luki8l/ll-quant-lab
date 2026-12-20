"""Nachfrage zur Gegenrechnung 16: Fehlt IJS bei Yahoo eine Ausschüttung? B verfehlt die Messlatte nur um 0,07 Punkte."""
from __future__ import annotations

import pandas as pd

from .gegenpe import BIS, START, VON, kassenbuch, monatsrenditen, monatsweise, pa
from .werkzeug import french, yahoo


def rechnen() -> dict:
    roh = next(iter(french("F-F_Research_Data_Factors_CSV.zip").values()))
    rf = (roh["RF"] / 100).set_axis(pd.PeriodIndex(pd.DatetimeIndex(roh.index), freq="M"))
    out, m = {}, {}
    for t in ("IJS", "SLYV", "IJR", "IJT"):
        b, r = yahoo(t)["Close"], yahoo(t, False)["Close"]
        f = (b / r).pct_change()
        f = f[f.abs() > 5e-5].loc["2015-12":"2025-12"]
        out[t] = {"je_jahr": {str(j): f"{len(x)}x {x.sum():.2%}" for j, x in f.groupby(f.index.year)}, "2019_bis_2021": {str(d.date()): round(float(x), 5) for d, x in f.loc["2019":"2021"].items()}}
        m[t] = monatsweise(b)
    d = (m["IJS"] - m["SLYV"]).loc[START:BIS]
    out["ijs_minus_slyv"] = {"mittel_jahr_fenster": float(d.loc[VON:].mean() * 12), "je_jahr": {str(j): float(x.sum()) for j, x in d.groupby(d.index.year)}, "groesste": {str(i): float(d[i]) for i in d.abs().nlargest(10).index}}
    lauf = lambda k: pa(monatsrenditen(kassenbuch(k.loc[:BIS], rf, START, kosten=.001)["ek"], VON, BIS))
    out["nachbau"] = {"ijs": lauf(m["IJS"])}
    for monat in ("2020-03", "2020-06", "2020-09", "2020-12"):  # Wie viel macht eine Ausschüttung von 0,3 % aus?
        k = m["IJS"].copy()
        k[pd.Period(monat, "M")] += .003
        out["nachbau"][f"ijs_plus_0.3_{monat}"] = lauf(k)
    return out
