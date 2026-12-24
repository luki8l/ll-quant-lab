"""Datenprobe für das Papierdepot, Teil 3: Welche freien Quellen liefern täglich Kurse, Börsenwert und Leihgebühr? Keine Renditen."""
import ftplib
import io
import time

import pandas as pd
import requests

KOPF = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36", "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9"}


def versuch(name, f):
    t = time.time()
    try:
        r = f()
        print(f"--- {name}: ok, {time.time() - t:.1f} s", flush=True)
        return r
    except Exception as x:  # noqa: BLE001
        print(f"--- {name}: {type(x).__name__} {str(x)[:200]}", flush=True)
        return None


def leihe(host):
    b = io.BytesIO()
    with ftplib.FTP(host, timeout=60) as f:
        f.login("shortstock", "")
        print(host, [x for x in f.nlst()][:40])
        f.retrbinary("RETR usa.txt", b.write)
    z = b.getvalue().decode("latin-1").splitlines()
    print(len(z), z[:4], z[-2:])
    d = pd.DataFrame([x.split("|")[:8] for x in z[2:] if x.count("|") >= 7], columns=["sym", "cur", "name", "con", "isin", "rebate", "fee", "frei"])
    d["fee"] = pd.to_numeric(d["fee"], errors="coerce")
    print("Gebühr in % im Jahr:", d["fee"].describe(percentiles=[.5, .9, .95, .99]).round(2).to_dict(), "verfügbar 0:", int((d["frei"] == "0").sum()), d["frei"].head(5).tolist())
    return d


def rechnen() -> dict:
    d = None
    for h in ("ftp2.interactivebrokers.com", "ftp3.interactivebrokers.com", "ftp.interactivebrokers.com"):
        d = d if d is not None else versuch(h, lambda h=h: leihe(h))
    n = versuch("Nasdaq", lambda: requests.get("https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25&offset=0&download=true", headers=KOPF, timeout=60).json())
    if n:
        z = pd.DataFrame(n["data"]["rows"])
        print(len(z), list(z.columns), z.head(2).to_dict("records"))
        z["mc"], z["p"], z["v"] = pd.to_numeric(z["marketCap"], errors="coerce"), pd.to_numeric(z["lastsale"].str.replace("$", ""), errors="coerce"), pd.to_numeric(z["volume"], errors="coerce")
        k = z[(z["mc"] > 0) & (z["mc"] < 1.2e9) & (z["p"] > 4) & (z["v"] > 5e5)]
        print("klein, Kurs über 4, Umsatz über 500.000:", len(k), "davon mit Leihgebühr:", None if d is None else int(k["symbol"].isin(set(d["sym"])).sum()))
        if d is not None:
            print("Gebühr dieser Aktien:", d[d["sym"].isin(set(k["symbol"]))]["fee"].describe(percentiles=[.5, .75, .9, .95]).round(2).to_dict())
        import yfinance as yf
        l = k["symbol"].str.replace("/", "-").tolist()
        def tag():
            x = yf.download(l, period="3mo", auto_adjust=False, progress=False, threads=4)
            print("Yahoo Tage", x["Close"].shape, "ohne Kurs", int(x["Close"].iloc[-1].isna().sum()), str(x.index[-1]))
            return x
        versuch("Yahoo Tage", tag)
        def fuenf():
            x = yf.download(l[:40], period="1mo", interval="5m", auto_adjust=False, prepost=False, progress=False, threads=4)
            v = x["Volume"]
            e = v[v.index.tz_convert("America/New_York").strftime("%H:%M") == "09:30"]
            print("Yahoo 5 Minuten", v.shape, "Eröffnungskerzen", e.shape, "Anteil ohne Umsatz", float((e.fillna(0) == 0).mean().mean()))
        versuch("Yahoo 5 Minuten", fuenf)
    return {"urteil": "teils"}
