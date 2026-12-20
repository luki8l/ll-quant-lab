"""Nur eine Datenprobe, keine Rendite: Minutenkurse der Index-ETFs auf Hugging Face."""
import io

import pandas as pd
import requests

B = "https://huggingface.co/datasets/syncster-data/historical-market-data"


def rechnen() -> dict:
    t = requests.get("https://huggingface.co/api/datasets/syncster-data/historical-market-data", timeout=60).json()
    print("Karte", {k: t.get(k) for k in ("cardData", "lastModified", "downloads")}.__repr__()[:1500])
    namen = [x["rfilename"] for x in t.get("siblings", [])]
    ind = [x for x in namen if "indices" in x]
    print("Dateien", len(namen), "indices", ind[:60])
    print("andere", sorted({"/".join(x.split("/")[:3]) for x in namen})[:60])
    print(requests.get(f"{B}/resolve/main/README.md", timeout=60).text[:6000])
    for s in ("SPY", "QQQ", "IWM", "DIA", "MDY"):
        p = [x for x in ind if x.endswith(f"/{s}.parquet")]
        if not p:
            print(s, "fehlt")
            continue
        d = pd.read_parquet(io.BytesIO(requests.get(f"{B}/resolve/main/{p[0]}", timeout=300).content))
        ts = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
        tag = ts.dt.date
        n = tag.value_counts()
        print(s, p[0], len(d), ts.min(), ts.max(), "Tage", n.size, "Minuten je Tag", n.describe()[["min", "25%", "50%", "75%", "max"]].to_dict(), "Uhrzeiten", ts.dt.time.min(), ts.dt.time.max())
        print("  Tage je Jahr", pd.Series(pd.to_datetime(list(n.index)).year).value_counts().sort_index().to_dict(), "doppelt", int(ts.duplicated().sum()), "leer", int(d["close"].isna().sum()))
        print("  kurze Tage", [(str(a), int(b)) for a, b in n[n < 380].sort_index().items()][:40])
    return {"start": "probe"}
