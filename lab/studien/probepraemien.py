"""Nur eine Datenprobe, keine Rendite: Auktionen, Zinsen, Wechselkurse."""
import io

import pandas as pd
import requests

H = {"User-Agent": "Mozilla/5.0 (compatible; LLQuantLab research)"}


def zeig(name, url, n=1500):
    try:
        r = requests.get(url, timeout=120, headers=H)
        print("###", name, r.status_code, len(r.content), r.headers.get("content-type"), "\n", r.text[:n].replace("\n", " | "), flush=True)
        return r
    except Exception as e:  # noqa: BLE001
        print("###", name, "FEHLER", str(e)[:300], flush=True)


def rechnen() -> dict:
    a = zeig("fiscaldata auktionen", "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?page[size]=3&sort=-auction_date", 4000)
    if a is not None and a.ok:
        j = a.json()
        print("FELDER", list(j["data"][0].keys()), "META", j.get("meta", {}).get("total-count"))
        b = requests.get("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query?fields=auction_date,announcemt_date,security_type,security_term,offering_amt,reopening,issue_date&filter=auction_date:gte:2000-01-01,security_type:in:(Note,Bond)&page[size]=10000", timeout=120, headers=H).json()
        d = pd.DataFrame(b["data"])
        print("Noten und Bonds seit 2000", len(d), d.head(3).to_dict("records"))
        print(d.groupby("security_term").size().sort_values().tail(25).to_dict())
        d["auction_date"] = pd.to_datetime(d["auction_date"])
        d["vorlauf"] = (d["auction_date"] - pd.to_datetime(d["announcemt_date"], errors="coerce")).dt.days
        print("Tage Ankündigung bis Auktion", d["vorlauf"].describe().to_dict())
        print("je Jahr", d.groupby(d.auction_date.dt.year).size().to_dict())
    zeig("treasurydirect", "https://www.treasurydirect.gov/TA_WS/securities/auctioned?format=json&type=Note&pagesize=2", 800)
    zeig("par yields", "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2024/all?type=daily_treasury_yield_curve&field_tdr_date_value=2024&page&_format=csv", 600)
    zeig("ezb wechselkurse", "https://data-api.ecb.europa.eu/service/data/EXR/D.USD+JPY+GBP+CHF+AUD+NZD+CAD+NOK+SEK.EUR.SP00.A?format=csvdata&startPeriod=2026-12-01", 800)
    zeig("oecd dataflows", "https://sdmx.oecd.org/public/rest/dataflow/OECD.SDD.STES/all/latest", 300)
    r = requests.get("https://sdmx.oecd.org/public/rest/dataflow/OECD.SDD.STES/all/latest", timeout=120, headers=H)
    if r.ok:
        import re
        print("FLUSS", sorted(set(re.findall(r'id="(DF_[A-Z_]+)"', r.text))))
    for u in ["https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,/AUS+CAN+CHE+GBR+JPN+NOR+NZL+SWE+USA+EA19.M.IR3TIB.PA.....?startPeriod=2026-01&dimensionAtObservation=AllDimensions&format=csvfilewithlabels",
              "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/.M.IR3TIB......?startPeriod=2026-06&format=csvfile"]:
        zeig("oecd zinsen", u, 2500)
    zeig("bis leitzinsen", "https://stats.bis.org/api/v1/data/WS_CBPOL/D.US+JP+GB+CH+AU+NZ+CA+NO+SE+XM/all?startPeriod=2026-12-01&format=csv", 1500)
    zeig("ezb euribor", "https://data-api.ecb.europa.eu/service/data/FM/M.U2.EUR.RT.MM.EURIBOR3MD_.HSTA?format=csvdata&startPeriod=2026-06", 600)
    return {"start": "probe"}
