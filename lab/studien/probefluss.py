"""Nur eine Datenprobe, keine Rendite: Abdeckung Leerverkäufe und Optionsfluss je Aktie."""
import io

import pandas as pd
import requests

B = "https://huggingface.co/datasets/syncster-data/historical-market-data/resolve/main/data/other"


def lade(ordner, n, spalten):
    return pd.concat([pd.read_parquet(io.BytesIO(requests.get(f"{B}/{ordner}/part-{i:04d}.parquet", timeout=300).content), columns=spalten) for i in range(n)], ignore_index=True)


def rechnen() -> dict:
    si = lade("short_interest", 33, ["settlement", "short_shares", "avg_daily_volume", "days_to_cover", "symbol"])
    si["settlement"] = pd.to_datetime(si["settlement"])
    g = si.groupby("symbol")["settlement"].agg(["min", "max", "size"])
    print("SI Zeilen", len(si), "Symbole", si.symbol.nunique(), "erste", si.settlement.min(), "letzte", si.settlement.max())
    print("SI Start je Symbol", g["min"].dt.year.value_counts().sort_index().to_dict(), "Ende", g["max"].dt.to_period("Q").astype(str).value_counts().sort_index().tail(8).to_dict())
    print("SI je Stichtag", si.groupby("settlement").size().describe().round(0).to_dict(), "Stichtage", si.settlement.nunique(), sorted(si.settlement.unique())[:6])
    print("SI Länge Symbol", si.symbol.str.len().value_counts().sort_index().to_dict(), "endet F", int(si.symbol.drop_duplicates().str.match(r"^[A-Z]{4}[FY]$").sum()))
    print("DTC", si.days_to_cover.describe().round(2).to_dict(), "Prüfung DTC", float(((si.short_shares / si.avg_daily_volume) / si.days_to_cover).median()))
    mc = lade("market_cap", 4, ["date", "close", "market_cap", "symbol"])
    mc["date"] = pd.to_datetime(mc["date"])
    print("MC Symbole", mc.symbol.nunique(), "gemeinsam mit SI", len(set(mc.symbol) & set(si.symbol)), "Tage", mc.date.nunique(), mc.date.min(), mc.date.max())
    letzte = mc[mc.date == mc.date.max()]
    print("MC heute Größe", letzte.market_cap.describe(percentiles=[.1, .25, .5, .75, .9]).round(-6).to_dict())
    erste = mc[mc.date == mc.date.min()]
    print("MC 2016 vorhanden", len(erste), "davon heute noch", int(erste.symbol.isin(letzte.symbol).sum()), "heute da aber 2016 nicht", int((~letzte.symbol.isin(erste.symbol)).sum()))
    tot = mc.groupby("symbol").date.max()
    print("MC endet vor 2026-09", int((tot < "2026-09-01").sum()), list(tot[tot < "2026-09-01"].index[:30]))
    x = mc[mc.symbol == "AAPL"].set_index("date").close
    print("AAPL Split 2020", x.loc["2020-08-26":"2020-09-03"].to_dict())
    sv = lade("short_volume", 2, ["date", "symbol"])
    print("SV Beispiel Symbole", sv.symbol.nunique())
    f = lade("options_flow_5m", 11, ["symbol", "ts"])
    s = f.groupby("symbol")["ts"].agg(["min", "max", "size"])
    print("Fluss Symbole", len(s), "Start je Jahr", s["min"].dt.year.value_counts().sort_index().to_dict(), "Zeilen Median", float(s["size"].median()))
    t = f[f.symbol == "AAPL"].ts.dt.date.value_counts().sort_index()
    print("Fluss AAPL Tage je Jahr", pd.Series(pd.to_datetime(t.index).year).value_counts().sort_index().to_dict())
    return {"start": "probe"}
