"""Datenprobe für Nr. 49: Gibt es Einzelkurse oder Sekunden, die die unklare Einstiegsminute auflösen? Keine Renditen."""
import io

import pandas as pd
import requests

D = "https://huggingface.co/datasets/syncster-data/historical-market-data"


def rechnen() -> dict:
    url, f = f"{D.replace('/datasets/', '/api/datasets/')}/tree/main/data/other/stocks_tape?recursive=true&limit=1000", {}
    while url:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        f |= {x["path"]: x.get("size", 0) for x in r.json() if x["type"] == "file"}
        url = r.links.get("next", {}).get("url")
    k = sorted(f)
    print("Dateien", len(f), "GB", sum(f.values()) / 1e9, k[:5], k[-5:], flush=True)
    klein = min((x for x in k if x.endswith(".parquet") and f[x] > 1000), key=lambda x: f[x])
    d = pd.read_parquet(io.BytesIO(requests.get(f"{D}/resolve/main/{klein}", timeout=600).content))
    print(klein, len(d), list(d.columns), d.head(4).to_dict("records"), d.tail(2).to_dict("records"), flush=True)
    print(requests.get(f"{D}/raw/main/README.md", timeout=60).text[:6000], flush=True)
    return {"urteil": "teils", "dateien": len(f)}
