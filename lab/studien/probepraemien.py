"""Nur eine Datenprobe, keine Rendite: Tiefe der Auktions- und Zinsdaten."""
import io

import pandas as pd
import requests

H = {"User-Agent": "Mozilla/5.0 (compatible; LLQuantLab research)"}


def rechnen() -> dict:
    teile = []
    for art in ("Note", "Bond"):
        r = requests.get(f"https://www.treasurydirect.gov/TA_WS/securities/search?type={art}&startDate=1990-01-01&endDate=2026-12-31&format=json", timeout=300, headers=H)
        print(art, r.status_code, len(r.content), flush=True)
        if r.ok:
            teile.append(pd.DataFrame(r.json()))
    d = pd.concat(teile)
    print("Spalten", [c for c in d.columns if any(w in c.lower() for w in ("date", "term", "amount", "reopen", "type", "tips", "floating", "cusip"))])
    d["a"] = pd.to_datetime(d["auctionDate"])
    d = d[(d.get("tips", "No") != "Yes") & (d.get("floatingRate", "No") != "Yes")]
    print("Zeilen", len(d), "von", d.a.min(), "bis", d.a.max())
    print("Laufzeiten", d.groupby("securityTerm").size().sort_values().tail(30).to_dict())
    print("je Jahr", d.groupby(d.a.dt.year).size().to_dict())
    v = (d.a - pd.to_datetime(d["announcementDate"])).dt.days
    print("Ankündigung vorher Tage", v.describe().round(1).to_dict())
    print("Beispiel", d.sort_values("a").tail(4)[["securityTerm", "auctionDate", "announcementDate", "issueDate", "offeringAmount", "reopening", "originalSecurityTerm"]].to_dict("records"))
    r = requests.get("https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/.M.IR3TIB......?startPeriod=1990-01&format=csvfile", timeout=300, headers=H)
    z = pd.read_csv(io.StringIO(r.text))
    print("OECD Gebiete", {k: (g.TIME_PERIOD.min(), g.TIME_PERIOD.max(), len(g)) for k, g in z.groupby("REF_AREA")})
    for t in ("SHY", "IEI", "IEF", "TLH", "TLT", "GOVT", "BIL", "SPY"):
        import yfinance as yf
        h = yf.Ticker(t).history(start="1990-01-01")
        print(t, h.index.min(), len(h))
    e = requests.get("https://data-api.ecb.europa.eu/service/data/EXR/D.USD+JPY+GBP+CHF+AUD+NZD+CAD+NOK+SEK.EUR.SP00.A?format=csvdata", timeout=300, headers=H)
    x = pd.read_csv(io.StringIO(e.text))
    print("EZB", {k: (g.TIME_PERIOD.min(), g.TIME_PERIOD.max(), len(g)) for k, g in x.groupby("CURRENCY")})
    return {"start": "probe"}
