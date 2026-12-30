"""Hilfslauf zur Gegenrechnung von Nr. 53: einzelne Posten aus den SEC-Berichten ansehen (öffentliche Zahlen, keine Kurse)."""
import pandas as pd

from . import werkzeug as w

FRAGEN = [(92380, ["WeightedAverageNumberOfDilutedSharesOutstanding", "EarningsPerShareDiluted", "EarningsPerShareBasic", "EntityCommonStockSharesOutstanding", "NetIncomeLoss"], "2010-01-01", "2012-03-31"),
          (1613103, ["WeightedAverageNumberOfDilutedSharesOutstanding", "EarningsPerShareDiluted", "EntityCommonStockSharesOutstanding", "NetIncomeLoss", "ProfitLoss"], "2014-09-01", "2015-12-31"),
          (64670, ["WeightedAverageNumberOfDilutedSharesOutstanding", "EarningsPerShareDiluted", "EntityCommonStockSharesOutstanding", "NetIncomeLoss"], "2014-09-01", "2015-12-31")]


def rechnen() -> dict:
    f = pd.read_parquet(w.ORT / "mf_fakten.parquet")
    aus = {}
    for c, p, a, b in FRAGEN:
        x = f[(f["cik"] == c) & f["posten"].isin(p) & (f["eingereicht"] >= a) & (f["eingereicht"] <= b)].sort_values(["posten", "eingereicht", "ende"])
        aus[str(c)] = [[t.posten[:40], str(t.start)[:10], str(t.ende)[:10], str(t.eingereicht)[:10], t.wert] for t in x.itertuples()]
    return aus
