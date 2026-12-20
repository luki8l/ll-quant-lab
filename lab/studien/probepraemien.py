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
    print("Arten", d["type"].value_counts().to_dict(), "TIPS-Spalte", [c for c in d.columns if "tip" in c.lower()][:5])
    print("Schluss Beispiel", d["competitiveAuctionCloseDate"].head(3).tolist(), d["issueDate"].head(2).tolist(), d["type"].unique()[:10])
    d["a"] = pd.to_datetime(d["competitiveAuctionCloseDate"].str[:10], errors="coerce")
    d = d[(d["type"].isin(["Note", "Bond"])) & (d["floatingRate"] != "Yes")]
    print("Zeilen", len(d), "von", d.a.min(), "bis", d.a.max())
    print("Laufzeiten", d.groupby("securityTerm").size().sort_values().tail(30).to_dict())
    print("je Jahr", d.groupby(d.a.dt.year).size().to_dict())
    v = (d.a - pd.to_datetime(d["announcementDate"])).dt.days
    print("Ankündigung vorher Tage", v.describe().round(1).to_dict())
    print("Beispiel", d.sort_values("a").tail(4)[["securityTerm", "competitiveAuctionCloseDate", "announcementDate", "issueDate", "offeringAmount", "reopening", "originalSecurityTerm"]].to_dict("records"))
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
