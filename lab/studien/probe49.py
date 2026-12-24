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
    import re

    import numpy as np

    from lab.studien.eindeckung import KUERZEL
    f = {k.split("/")[-1][:-8]: (k, v) for k, v in baum("data/stocks/1m").items()}
    mc = baum("data/other/market_cap")
    print("market_cap", len(mc), sum(mc.values()) / 1e6, "MB", list(mc)[:3], flush=True)
    m = pd.concat([pd.read_parquet(io.BytesIO(requests.get(f"{D}/resolve/main/{k}", timeout=300).content)) for k in sorted(mc)], ignore_index=True)
    print(list(m.columns), len(m), m.head(3).to_dict("records"), flush=True)
    tag = [c for c in m.columns if "date" in c.lower() or c == "ts" or c == "tag"][0]
    m[tag] = pd.to_datetime(m[tag])
    sy = "symbol" if "symbol" in m else "ticker"
    alle = [s for s in m[sy].unique() if re.match(KUERZEL, s)]
    beide = sorted(set(alle) & set(f))
    print("Kürzel im Börsenwert", m[sy].nunique(), "davon Aktienform", len(alle), "auch mit Minuten", len(beide), "GB", sum(f[s][1] for s in beide) / 1e9, m[tag].min(), m[tag].max(), flush=True)
    c = m[m[sy].isin(alle)].pivot_table(index=tag, columns=sy, values="close")
    gross = (c >= 5).sum(axis=1)
    ab = (c[beide] >= 5).sum(axis=1)
    print("Anteil mit Minuten je Jahr, Kurs ab 5 Dollar", {j: (int(gross[gross.index.year == j].mean()), round(float((ab / gross)[gross.index.year == j].mean()), 3)) for j in sorted(set(c.index.year))}, flush=True)
    # Splits: Sprung im rohen Kurs von mindestens 1,8 nach unten, Umsatz davor und danach in den Minuten
    q = (c[beide] / c[beide].shift(1)).loc["2016-03-01":]
    kand = [(t, s, q.at[t, s]) for t, s in q.stack()[lambda x: (x < .55) | (x > 1.9)].index]
    rng = np.random.default_rng(1)
    aus = []
    for k in rng.permutation(len(kand)):
        t, s, x = kand[k]
        if len(aus) >= 45:
            break
        d = pd.read_parquet(io.BytesIO(requests.get(f"{D}/resolve/main/{f[s][0]}", timeout=300).content), columns=["ts", "close", "volume"])
        z = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
        d["tag"], mi = z.dt.tz_localize(None).dt.normalize(), z.dt.hour * 60 + z.dt.minute
        g = d[(mi >= 570) & (mi < 960)].groupby("tag").agg(close=("close", "last"), volume=("volume", "sum"))
        fak = (c[s] / g["close"]).dropna()
        a, b = fak[fak.index < t].tail(1), fak[fak.index >= t].head(1)
        if not len(a) or not len(b):
            continue
        sprung = float(a.iloc[0] / b.iloc[0])
        if abs(np.log(sprung)) < .3:
            continue  # echter Kurssprung, kein Split
        va, vb = g["volume"][g.index < t].tail(15).median(), g["volume"][g.index >= t].head(15).median()
        aus.append((s, str(t.date()), round(sprung, 2), round(float(vb / va), 2)))
    print("Split, Faktor, Umsatz danach/davor", aus, flush=True)
    l = np.array([(np.log(x[2]), np.log(x[3])) for x in aus if x[3] > 0])
    print("Steigung Umsatz gegen Faktor", np.polyfit(l[:, 0], l[:, 1], 1), "1 heißt roh, 0 heißt bereinigt", flush=True)
    # Abweichung der Faktoren an normalen Tagen
    return {"urteil": "teils", "aktien": len(beide)}
