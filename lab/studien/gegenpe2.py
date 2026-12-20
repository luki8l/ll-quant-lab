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
    # Lücke schätzen: Am Ex-Tag ohne gebuchte Ausschüttung fällt der bereinigte Kurs gegen den Zwilling um genau diesen Betrag
    tag = pd.DataFrame({t: yahoo(t)["Close"].pct_change() for t in ("IJS", "SLYV", "IJR", "IJT")}).loc["2015":"2025"]
    a, b_ = tag["IJS"] - tag["SLYV"], tag["IJS"] + tag["IJT"] - 2 * tag["IJR"]
    out["tage"] = {"streuung_zwilling_2020h2": float(a.loc["2020-07":"2020-11"].std()), "streuung_misch_2020h2": float(b_.loc["2020-07":"2020-11"].std()),
                   "zwilling_dez2020": {str(d.date()): float(x) for d, x in a.loc["2020-12-07":"2020-12-24"].items()}, "misch_dez2020": {str(d.date()): float(x) for d, x in b_.loc["2020-12-07":"2020-12-24"].items()},
                   "zwilling_sep2021": {str(d.date()): float(x) for d, x in a.loc["2021-09-15":"2021-09-30"].items()}}
    f = lambda t: (lambda x: x[x.abs() > 5e-5])((yahoo(t)["Close"] / yahoo(t, False)["Close"]).pct_change())
    q = lambda t: f(t).loc["2018":"2022"]
    i, j = q("IJS"), q("IJR")
    v = (i.groupby(i.index).sum() / j.reindex(i.index)).dropna()
    out["verhaeltnis_ijs_zu_ijr"] = {"median": float(v.median()), "min": float(v.min()), "max": float(v.max()), "anzahl": len(v)}
    for g in (.0025, .003, .00325, .0035, .004, .0045, .005):
        k = m["IJS"].copy()
        k[pd.Period("2020-12", "M")] = (1 + k[pd.Period("2020-12", "M")]) * (1 + g) - 1
        out["nachbau"][f"ijs_dez2020_{g}"] = lauf(k)
    k = m["SLYV"].copy()
    k[pd.Period("2021-09", "M")] += .005
    out["nachbau"] |= {"slyv": lauf(m["SLYV"]), "slyv_plus_0.5_2021-09": lauf(k)}
    return out
