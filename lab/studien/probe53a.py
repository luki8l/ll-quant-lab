"""Datenprobe zu Nr. 53: Die Kurssammlung mito0o852/OHLCV-1m antwortet seit Ende Dezember nicht mehr. Welche öffentliche Sammlung nennt Herkunft und Lizenz? Keine Renditen."""
import requests


def rechnen() -> dict:
    aus = {}
    for n in ("DissidentAI/OHLCV-1m-PARQUET_1992_2026_MARKET_DATA", "Rrishab/OHLCV-1m", "oddzilla/OHLCV-1m"):
        j = requests.get(f"https://huggingface.co/api/datasets/{n}", timeout=60)
        x = j.json() if j.ok else {}
        t = requests.get(f"https://huggingface.co/datasets/{n}/raw/main/README.md", timeout=60)
        b = requests.get(f"https://huggingface.co/api/datasets/{n}/tree/main?recursive=true&limit=1000", timeout=60)
        d = [(y["path"], y.get("size")) for y in b.json() if y["path"].endswith("parquet")] if b.ok else []
        aus[n] = {"status": j.status_code, "gesperrt": x.get("gated"), "privat": x.get("private"), "abgeschaltet": x.get("disabled"), "marken": x.get("tags"), "stand": x.get("lastModified"), "dateien": len(d), "erste": d[:2], "letzte": d[-2:], "text": t.text[:5000] if t.ok else t.status_code}
    return aus
