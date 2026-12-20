"""Nur eine Datenprobe, keine Rendite: Optionsflüsse und Leerverkäufe je Aktie."""
import io

import pandas as pd
import requests

B = "https://huggingface.co/datasets/syncster-data/historical-market-data"


def baum(pfad):
    aus, url = [], f"https://huggingface.co/api/datasets/syncster-data/historical-market-data/tree/main/{pfad}?recursive=true&limit=1000"
    while url:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        aus += [x for x in r.json() if x["type"] == "file"]
        url = r.links.get("next", {}).get("url")
    return aus


def rechnen() -> dict:
    for p in ("data/other/options_flow_daily", "data/other/short_volume", "data/other/short_interest", "data/other/open_interest", "data/other/options_flow_5m", "data/other/market_cap", "data/other/stocks_tape"):
        try:
            f = baum(p)
        except Exception as e:  # noqa: BLE001
            print("###", p, "FEHLER", str(e)[:200])
            continue
        print("###", p, "Dateien", len(f), "GB", round(sum(x["size"] for x in f) / 1e9, 2), [x["path"] for x in f[:4]], [x["path"] for x in f[-3:]], flush=True)
        if not f:
            continue
        for x in [y for y in f if any(s in y["path"] for s in ("/AAPL", "/SPY", "/F."))][:2] or f[:1]:
            if x["size"] > 4e8:
                print("  zu groß", x["path"], x["size"])
                continue
            d = pd.read_parquet(io.BytesIO(requests.get(f"{B}/resolve/main/{x['path']}", timeout=300).content))
            print("  ", x["path"], d.shape, d.dtypes.to_dict())
            print(d.head(3).to_dict("records"))
            for c in d.columns:
                if any(k in c.lower() for k in ("date", "ts", "time", "day")):
                    try:
                        t = pd.to_datetime(d[c], utc=True, errors="coerce")
                        print("   Zeit", c, t.min(), t.max(), t.dt.date.nunique())
                    except Exception:  # noqa: BLE001
                        pass
            if "symbol" in d.columns:
                print("   Symbole", d["symbol"].nunique(), d["symbol"].value_counts().head(5).to_dict())
    r = requests.get(f"{B}/resolve/main/README.md", timeout=60).text
    for w in ("options_flow", "short_volume", "short_interest", "open_interest", "Source", "source", "provenance", "license"):
        i = r.find(w)
        if i >= 0:
            print("README", w, r[max(0, i - 200):i + 600].replace("\n", " | "))
    return {"start": "probe"}
