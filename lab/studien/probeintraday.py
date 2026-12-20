"""Nur eine Datenprobe, keine Rendite: Minutenkurse der Index-ETFs auf Hugging Face."""
import io

import pandas as pd
import requests

B = "https://huggingface.co/datasets/syncster-data/historical-market-data"


def rechnen() -> dict:
    for s in ("SPY", "QQQ", "IWM", "DIA", "MDY"):
        p = [f"data/stocks/1m/{s[0]}/{s}.parquet"]
        d = pd.read_parquet(io.BytesIO(requests.get(f"{B}/resolve/main/{p[0]}", timeout=300).content))
        ts = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
        tag = ts.dt.date
        n = tag.value_counts()
        print(s, p[0], len(d), ts.min(), ts.max(), "Tage", n.size, "Minuten je Tag", n.describe()[["min", "25%", "50%", "75%", "max"]].to_dict(), "Uhrzeiten", ts.dt.time.min(), ts.dt.time.max())
        print("  Tage je Jahr", pd.Series(pd.to_datetime(list(n.index)).year).value_counts().sort_index().to_dict(), "doppelt", int(ts.duplicated().sum()), "leer", int(d["close"].isna().sum()))
        x = d.assign(t=ts, tag=tag, m=ts.dt.hour * 60 + ts.dt.minute)
        for m in (570, 899, 900, 929, 930, 931, 950, 958, 959, 960):
            q = x[x.m == m]
            print("  Minute", f"{m // 60}:{m % 60:02d}", "Tage", q.tag.nunique(), "Volumen Median", float(q.volume.median()) if len(q) else None)
        k = x[(x.m >= 570) & (x.m < 960)].groupby("tag").agg(h=("high", "max"), l=("low", "min"), c=("close", "last"), n=("close", "size"))
        import yfinance as yf
        y = yf.Ticker(s).history(start="2016-01-01", auto_adjust=False)
        y.index = y.index.tz_localize(None).date
        j = k.join(y[["Close", "High", "Low"]], how="inner")
        q = (j.c / j.Close - 1).abs()
        print("  gegen Yahoo: Tage", len(j), "von", len(y.loc[:k.index.max()]), "Abstand Schluss Median", float(q.median()), "99 %", float(q.quantile(.99)), "ueber 0,5 %", int((q > .005).sum()), [(str(a), round(float(b), 4)) for a, b in (j.c / j.Close - 1)[q > .005].items()][:12])
        print("  fehlende Tage", [str(a) for a in y.index if a <= k.index.max() and a not in set(k.index)][:30])
        print("  kurze Tage", [(str(a), int(b)) for a, b in n[n < 380].sort_index().items()][:40])
    return {"start": "probe"}
