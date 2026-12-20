"""Nur eine Datenprobe, keine Rendite: Stimmen die Laufzeiten der Auktionen?"""
import json

import pandas as pd
import requests

H = {"User-Agent": "Mozilla/5.0 (compatible; LLQuantLab research)"}


def rechnen() -> dict:
    d = pd.concat([pd.DataFrame(requests.get(f"https://www.treasurydirect.gov/TA_WS/securities/search?type={a}&startDate=2008-01-01&endDate=2026-12-31&format=json", timeout=300, headers=H).json()) for a in ("Note", "Bond")])
    d["tag"] = pd.to_datetime(d["competitiveAuctionCloseDate"].str[:10])
    d["lauf"] = ((pd.to_datetime(d["maturityDate"]) - pd.to_datetime(d["issueDate"])).dt.days / 365.25).round(2)
    d["orig"] = d["originalSecurityTerm"].str.extract(r"(\d+)-Year")[0].astype(float)
    x = d[(d.tag >= "2008-07-01") & (d.tag <= "2026-11-30")]
    print("Zeilen", len(x), x.groupby("orig").size().to_dict())
    m = x.assign(monat=x.tag.dt.to_period("M"))
    zwei = m[m.orig == 2].groupby("monat").size()
    alle = pd.period_range("2008-07", "2026-11", freq="M")
    print("Monate ohne 2-Jahres-Auktion", [str(p) for p in alle if p not in zwei.index])
    sieben = m[m.orig == 7].groupby("monat").size()
    print("Monate mit mehr als einer 7-Jahres-Auktion", {str(k): int(v) for k, v in sieben[sieben > 1].items()})
    v = m[(m.orig == 7) & m.monat.isin(sieben[sieben > 1].index)][["tag", "securityTerm", "originalSecurityTerm", "lauf", "cusip", "reopening", "offeringAmount", "type"]]
    print("Verdacht 7", v.to_dict("records")[:40])
    w = x[(x.lauf - x.orig).abs() > .6][["tag", "securityTerm", "originalSecurityTerm", "lauf", "reopening", "cusip"]]
    print("Laufzeit passt nicht", len(w), w.to_dict("records")[:40])
    zehn = m[m.orig == 10].groupby("monat").size()
    print("Monate mit mehr als einer 10-Jahres-Auktion", {str(k): int(v) for k, v in zehn[zehn > 1].items()})
    return {"start": "probe"}
