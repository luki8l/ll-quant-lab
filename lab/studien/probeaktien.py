"""Nur eine Datenprobe, keine Rendite: Welche S&P-500-Mitglieder seit 2016 haben Minutenkurse?"""
import concurrent.futures as cf
import io
import time

import pandas as pd
import requests

H = "https://huggingface.co/datasets/syncster-data/historical-market-data/resolve/main/"
L = "https://raw.githubusercontent.com/fja05680/sp500/master/sp500_ticker_start_end.csv"


def rechnen() -> dict:
    namen, url = {}, "https://huggingface.co/api/datasets/syncster-data/historical-market-data/tree/main/data/stocks/1m?recursive=true&limit=1000"
    while url:
        r = requests.get(url, timeout=120)
        for x in r.json():
            if x["type"] == "file":
                namen[x["path"].split("/")[-1][:-8]] = (x["path"], x["size"])
        url = r.links.get("next", {}).get("url")
    print("Aktiendateien", len(namen), "GB", round(sum(v[1] for v in namen.values()) / 1e9, 1))
    d = pd.read_csv(L, parse_dates=["start_date", "end_date"])
    d = d[d["end_date"].isna() | (d["end_date"] >= "2016-01-04")]
    d["da"] = d["ticker"].isin(namen)
    print("Mitglieder seit 2016", d.ticker.nunique(), "mit Datei", d[d.da].ticker.nunique(), "GB", round(sum(namen[t][1] for t in d[d.da].ticker.unique()) / 1e9, 2))
    fehlt = d[~d.da]
    print("fehlen", [(t, str(s.date()), str(e.date()) if pd.notna(e) else "") for t, s, e in fehlt[["ticker", "start_date", "end_date"]].itertuples(index=False)])
    tage = pd.bdate_range("2016-01-04", "2026-10-23", freq="BMS")
    print("Anteil vorhanden je Jahr", {t.year: round(float(d[(d.start_date <= t) & (d.end_date.isna() | (d.end_date >= t))].da.mean()), 3) for t in tage if t.month == 1})
    print("tote Ticker vorhanden", {t: t in namen for t in ("TWTR", "ATVI", "SIVB", "FRC", "CELG", "XLNX", "VMW", "PXD", "BBBY", "FB", "ANTM", "CERN", "UTX", "RTN", "BRK.B", "BRK-B", "BF.B", "TIF", "SBNY")})
    bsp = [x for x in ("TWTR", "SIVB", "CELG", "AAPL", "F", "ATVI", "META", "FB", "GE", "NVDA") if x in namen]

    def lade(t):
        t0 = time.time()
        x = pd.read_parquet(io.BytesIO(requests.get(H + namen[t][0], timeout=300).content))
        z = pd.to_datetime(x["ts"], utc=True).dt.tz_convert("America/New_York")
        m = z.dt.hour * 60 + z.dt.minute
        n = ((m >= 570) & (m < 960)).groupby(z.dt.date).sum()
        tag = x[(m >= 570) & (m < 960)].groupby(z.dt.date)["close"].last()
        sprung = tag.pct_change().abs()
        return t, round(namen[t][1] / 1e6, 1), len(x), str(z.min()), str(z.max()), len(n), float(n.median()), [(str(a), round(float(tag.pct_change()[a]), 2)) for a in sprung[sprung > .35].index][:6], round(time.time() - t0, 1)

    with cf.ThreadPoolExecutor(2) as p:
        for x in p.map(lade, bsp):
            print(x)
    return {"start": "probe"}
