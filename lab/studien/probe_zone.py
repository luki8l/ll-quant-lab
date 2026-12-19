"""Vorprüfung zu Studie 14, ohne Kurse und Renditen: Wikipedia-Stände, Zeitzone der SEC, Börsenmäntel. Wird vor der Rechnung gelöscht."""
import json
import re
import time
from collections import Counter

from . import werkzeug as w

WIKI = {"User-Agent": "LLQuantLab research (github)"}


def wiki(titel: str, name: str, **p) -> list[dict]:
    teile = {"action": "query", "format": "json", "formatversion": "2", "prop": "revisions", "redirects": "1", "titles": titel.replace(" ", "%20").replace("&", "%26")} | p
    d = json.loads(w.holen("https://en.wikipedia.org/w/api.php?" + "&".join(f"{k}={v}" for k, v in teile.items()), name, WIKI))
    return d["query"]["pages"][0].get("revisions", [])


def sec(url: str, name: str) -> bytes:
    if not (w.ORT / name).exists():
        time.sleep(.15)
    return w.holen(url, name, w.sec_kopf())


def rechnen() -> dict:
    aus = {}
    for kurz, titel in (("gross", "List of S&P 500 companies"), ("klein", "List of S&P 600 companies")):
        liste = wiki(titel, f"probe_{kurz}_liste.json", rvprop="ids|timestamp|size", rvlimit="500", rvstart="2020-12-31T00:00:00Z", rvdir="older")
        vor = [r for r in liste if r["timestamp"] < "2018-06-01"][:12]
        nach = [r for r in liste if r["timestamp"] >= "2018-06-01"][-12:]
        aus[kurz] = {"anzahl_seit": len(liste), "aelteste": liste[-1] if liste else None, "vor": vor, "nach": nach}
        r = wiki(titel, f"probe_{kurz}_text.json", rvprop="ids|timestamp|content", rvslots="main", rvlimit="1", rvstart="2018-06-01T00:00:00Z", rvdir="older")
        if r:
            t = r[0]["slots"]["main"]["content"]
            i = t.find("{|")
            aus[kurz] |= {"revision": r[0]["revid"], "zeit": r[0]["timestamp"], "laenge": len(t), "anfang": t[:600], "tabelle": t[i:i + 1800], "mitte": t[len(t) // 2:len(t) // 2 + 900], "zeilen": len(re.findall(r"\n\|-", t)),
                          "vorlagen": Counter(re.findall(r"\{\{\s*([A-Za-z ]+)\|", t)).most_common(12), "cik": len(set(re.findall(r"\b0\d{9}\b", t)))}
    zeiten = {}
    for name, cik in (("AAPL", 320193), ("IBM", 51143), ("COST", 909832), ("LMT", 936468), ("RGTI", 1838359), ("SOUN", 1840856)):
        kopf = json.loads(sec(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", f"sub_{cik:010d}.json"))
        f = kopf["filings"]["recent"]
        z = [dict(zip(f, v)) for v in zip(*f.values())]
        for alt in kopf["filings"]["files"]:
            g = json.loads(sec("https://data.sec.gov/submissions/" + alt["name"], alt["name"]))
            z += [dict(zip(g, v)) for v in zip(*g.values())]
        q = [a for a in z if a["form"] == "8-K" and "2.02" in a["items"]]
        x = {"name": kopf["name"], "ticker": kopf["tickers"], "frueher": kopf["formerNames"], "dateien": [a["name"] for a in kopf["filings"]["files"]], "meldungen": len(z), "quartal": len(q),
             "je_jahr": Counter(a["filingDate"][:4] for a in q), "stunden": Counter(a["acceptanceDateTime"][11:13] for a in q), "mantel": [(a["filingDate"], a["reportDate"], a["items"]) for a in z if a["form"] == "8-K" and "5.06" in a["items"]]}
        stich = []
        for a in (q[:: max(1, len(q) // 5)] if name in ("AAPL", "IBM", "COST") else q[:1]):
            nr = a["accessionNumber"]
            seite = sec(f"https://www.sec.gov/Archives/edgar/data/{cik}/{nr.replace('-', '')}/{nr}-index.htm", f"probe_{nr}.htm").decode("utf8", "replace")
            m = re.search(r"Accepted</div>\s*<div class=\"info\">([^<]+)<", seite)
            stich.append((a["acceptanceDateTime"], a["filingDate"], m and m.group(1)))
        zeiten[name] = x | {"stichprobe": stich}
    t = json.loads(sec("https://www.sec.gov/files/company_tickers.json", "company_tickers.json"))
    aus["sec"] = zeiten
    aus["ticker_liste"] = {"anzahl": len(t), "beispiel": list(t.values())[:3]}
    return aus
