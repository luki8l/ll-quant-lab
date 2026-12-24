"""Datenprobe für Nr. 49: Wie viele Aktien haben Minutenkurse? Keine Renditen."""
from __future__ import annotations

import io
import time
from collections import Counter

import pandas as pd
import requests

D = "https://huggingface.co/datasets/syncster-data/historical-market-data"


def baum(ort: str) -> dict[str, int]:
    aus, url = {}, f"{D.replace('/datasets/', '/api/datasets/')}/tree/main/{ort}?recursive=true&limit=1000"
    while url:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        aus |= {x["path"]: x.get("size", 0) for x in r.json() if x["type"] == "file"}
        url = r.links.get("next", {}).get("url")
    return aus


def rechnen() -> dict:
    oben = requests.get(f"{D.replace('/datasets/', '/api/datasets/')}/tree/main/data", timeout=120).json()
    print([x["path"] for x in oben], flush=True)
    for o in oben:
        if o["type"] == "directory":
            u = requests.get(f"{D.replace('/datasets/', '/api/datasets/')}/tree/main/{o['path']}", timeout=120).json()
            print(o["path"], [(x["path"], x.get("size", 0)) for x in u][:40], flush=True)
    f = baum("data/stocks/1m")
    g = sorted(f.values())
    print("Minuten-Dateien", len(f), "GB", sum(g) / 1e9, "Median MB", g[len(g) // 2] / 1e6, "größte", [round(x / 1e6) for x in g[-5:]], flush=True)
    print("Anfangsbuchstaben", Counter(k.split("/")[-2] for k in f).most_common(40), flush=True)
    namen = {k.split("/")[-1][:-8]: k for k in f}
    weg = ["TWTR", "SIVB", "FRC", "BBBY", "ATVI", "SBNY", "XLNX", "CELG", "TIF", "RHT", "MNK", "WLL", "CHK", "HTZ", "JCP", "GME", "AMC", "NKLA", "SPCE", "WISH", "CLOV", "RIDE", "MULN", "LK", "TLRY", "FSR", "WE", "LCID", "SMCI", "HOOD"]
    print("dabei", [x for x in weg if x in namen], "fehlt", [x for x in weg if x not in namen], flush=True)
    t0 = time.time()
    for s in ["GME", "SMCI", "HOOD", "TWTR", "SIVB", "NVDA"]:
        if s not in namen:
            continue
        r = requests.get(f"{D}/resolve/main/{namen[s]}", timeout=300)
        d = pd.read_parquet(io.BytesIO(r.content))
        t = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
        print(s, len(r.content) / 1e6, "MB", len(d), t.iloc[0], t.iloc[-1], list(d.columns), round(time.time() - t0, 1), "s", flush=True)
        # Sind die Kurse um Splits bereinigt? NVDA 10:1 am 10.06.2024, GME 4:1 am 22.07.2022
        if s in ("NVDA", "GME"):
            for tag in (("2024-06-07", "2024-06-10") if s == "NVDA" else ("2022-07-21", "2022-07-22")):
                x = d[t.dt.strftime("%Y-%m-%d") == tag]
                print("  ", tag, "Größenordnung Schluss", round(float(x["close"].iloc[-1]), -1), "Umsatz", int(x["volume"].sum()), flush=True)
    return {"urteil": "teils", "dateien": len(f), "gb": sum(g) / 1e9}
