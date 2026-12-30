"""Datenprobe zu Nr. 53: Welche Kursquellen antworten gerade? Keine Renditen."""
import requests

from .minifonds_daten import MINUTEN


def rechnen() -> dict:
    aus = {}
    for u in [MINUTEN.format(m) for m in ("2008-10", "2009-06", "2015-03", "2026-03", "2026-06")] + ["https://huggingface.co/api/datasets/mito0o852/OHLCV-1m", "https://huggingface.co/api/datasets/syncster-data/historical-market-data"]:
        r = requests.get(u, stream=True, timeout=60)
        aus[u[-60:]] = [r.status_code, r.headers.get("content-length"), dict(list(r.headers.items())[:0]), r.raw.read(200).decode("latin1")[:200] if "json" in r.headers.get("content-type", "") or not r.ok else ""]
        r.close()
    j = requests.get("https://huggingface.co/api/datasets/mito0o852/OHLCV-1m/tree/main/data?limit=1000", timeout=60)
    aus["baum"] = [j.status_code, [(x["path"], x.get("size")) for x in j.json()][:3] + [(x["path"], x.get("size")) for x in j.json()][-3:] if j.ok else j.text[:300]]
    s = requests.get("https://huggingface.co/api/datasets?search=ohlcv+1m&limit=30&sort=downloads", timeout=60)
    aus["suche"] = [(x["id"], x.get("lastModified"), x.get("downloads")) for x in s.json()] if s.ok else s.status_code
    s = requests.get("https://huggingface.co/api/datasets?search=stock+delisted&limit=30", timeout=60)
    aus["suche2"] = [(x["id"], x.get("lastModified"), x.get("downloads")) for x in s.json()] if s.ok else s.status_code
    return aus
