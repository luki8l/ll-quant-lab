"""Studie 14: Stimmt eine 80-Prozent-Zone für einzelne Aktien? Lädt die Daten, misst und urteilt. Der Rechenkern steht in lab/zone.py."""
from __future__ import annotations

import json
import re
import time

import numpy as np
import pandas as pd

from .. import zone as z
from . import werkzeug as w

AB, STICHTAG, ZUFALL = "2005-01-01", "2018-06-01", 20261219
ZWANZIG = "LLY ATRC IBM RGTI PLTR SOUN LMT VVX AAPL ATEN NVDA POWI CRWD RPD GEV PLPC ROK KAI COST COCO".split()
MANTEL = {"RGTI": "2022-03-02", "SOUN": "2022-04-26"}  # Zusammenschluss mit dem Börsenmantel
WIKI = {"User-Agent": "LLQuantLab research (github)"}
MITTEL = 856739040  # Stand der Seite vom 27.08.2018, der nur die 400 Mittleren enthält
FUELLWORT = set("THE INC INCORPORATED CORP CORPORATION CO COMPANY COMPANIES COS PLC LTD LIMITED LLC LP NV SA AG GROUP HOLDINGS HOLDING INTERNATIONAL INTL OF AND DE NEW CL CLASS A B C COM TRUST".split())


# --- Mitgliederlisten ---------------------------------------------------------------------------------------------------

def mitglieder(text: str) -> dict[str, tuple[str, int | None]]:
    """Ticker -> (Name, CIK) aus der Tabelle mit den meisten Tickern im Wikitext."""
    return max((_tabelle(t.split("\n|}")[0]) for t in text.split("{|")[1:]), key=len, default={})


def _tabelle(text: str) -> dict[str, tuple[str, int | None]]:
    aus = {}
    for zeile in re.split(r"\n\s*\|-", text):
        m = re.search(r"\{\{\s*(?:nyse|nasdaq|amex|bats)[^|{}]*\|\s*([A-Z][A-Z.\-]*)\s*(?:\|[^{}]*)?\}\}", zeile, re.I)
        if not m:
            continue
        rest = zeile.replace(m.group(0), "")
        links = re.findall(r"\[\[(?:[^\]|]*\|)?([^\]|]+)\]\]", rest)
        feld = [f.strip() for f in re.split(r"\|\|?|\n\|", rest) if f.strip()]
        cik = re.search(r"CIK=0*(\d{4,10})\b", zeile) or re.search(r"\b0(\d{9})\b", zeile)
        aus.setdefault(m.group(1).upper(), ((links or feld or [""])[0], int(cik.group(1)) if cik else None))
    return aus


def wiki(titel: str, name: str, **p: str) -> list[dict]:
    teile = {"action": "query", "format": "json", "formatversion": "2", "prop": "revisions", "rvprop": "ids|timestamp|content", "rvslots": "main", "titles": titel.replace(" ", "%20").replace("&", "%26")} | p
    d = json.loads(w.holen("https://en.wikipedia.org/w/api.php?" + "&".join(f"{k}={v}" for k, v in teile.items()), name, WIKI))
    return d["query"]["pages"][0].get("revisions", [])


def text(r: dict) -> str:
    return r["slots"]["main"].get("content", "")


def liste_gross() -> tuple[dict, dict]:
    r = wiki("List of S&P 500 companies", "wiki_gross.json", rvstart=STICHTAG + "T00:00:00Z", rvdir="older", rvlimit="1")[0]
    m = mitglieder(text(r))
    return m, {"revision": r["revid"], "zeit": r["timestamp"], "mitglieder": len(m)}


def liste_klein() -> tuple[dict, dict]:
    """Die Seite entstand erst am 27.08.2018 und listete anfangs S&P 400 und S&P 600 zusammen: erst die 400 (Stand MITTEL), zwei Tage später kamen die 600 dazu.

    Genommen wird der erste Stand, in dem ohne die 400 mindestens 500 Ticker übrig sind. SEC-Nummern stehen erst in späteren Ständen derselben Seite.
    """
    seite = "List of S&P 600 companies"
    erste = wiki(seite, "wiki_klein_1.json", rvstart=STICHTAG + "T00:00:00Z", rvdir="newer", rvlimit="30")
    mittel = mitglieder(text(next(r for r in erste if r["revid"] == MITTEL)))
    spaeter = mitglieder(text(wiki(seite, "wiki_klein_2.json", rvstart="2021-01-01T00:00:00Z", rvdir="older", rvlimit="1")[0]))
    for r in erste:
        m = {t: v for t, v in mitglieder(text(r)).items() if t not in mittel}
        if r["revid"] > MITTEL and len(m) >= 500:
            cik = {t: spaeter[t][1] for t in m if t in spaeter and gleich(m[t][0], spaeter[t][0])}
            return {t: (n, c or cik.get(t)) for t, (n, c) in m.items()}, {"revision": r["revid"], "zeit": r["timestamp"], "mitglieder": len(m), "ohne_400_aus": MITTEL}
    raise RuntimeError("keine brauchbare Liste der Kleinen")


def ziehen(gross: dict, klein: dict) -> list[tuple[str, str]]:
    """60 Große und 60 Kleine aus den alphabetisch sortierten Listen. Unsere zwanzig nehmen nicht teil, weil sie nicht zählen dürfen."""
    rng = np.random.default_rng(ZUFALL)
    return [(k, t) for k, m in (("gross", gross), ("klein", klein)) for t in sorted(rng.choice(sorted(set(m) - set(ZWANZIG)), 60, replace=False).tolist())]


# --- SEC: Firma finden, Quartalsmeldungen mit Uhrzeit -------------------------------------------------------------------

def sec(url: str, name: str) -> dict:
    if not (w.ORT / name).exists():
        time.sleep(.15)  # höchstens rund sechs Abfragen je Sekunde
    return json.loads(w.holen(url, name, w.sec_kopf()))


def akte(cik: int) -> dict:
    return sec(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", f"sec_{cik:010d}.json")


def meldungen(cik: int) -> pd.DataFrame:
    """Alle 8-K einer Firma mit Uhrzeit in New York. acceptanceDateTime ist UTC, geprüft an den Deckblättern von 2004 bis 2026."""
    a = akte(cik)["filings"]
    teile = [a["recent"]] + [sec("https://data.sec.gov/submissions/" + f["name"], f"sec_{f['name']}") for f in a["files"]]
    d = pd.concat([pd.DataFrame({k: t[k] for k in ("form", "items", "reportDate", "acceptanceDateTime")}) for t in teile], ignore_index=True)
    d = d[d.form == "8-K"].copy()
    d["zeit"] = pd.to_datetime(d.acceptanceDateTime, utc=True, format="ISO8601").dt.tz_convert("America/New_York")
    d["punkte"] = d["items"].fillna("").str.split(",")
    return d


def worte(name: str) -> list[str]:
    return [x for x in re.sub(r"[^A-Z0-9 ]", "", name.upper().replace("&AMP;", "&").replace("-", " ").replace("/", " ")).split() if x not in FUELLWORT]


def gleich(a: str, b: str) -> bool:
    """Selber Firmenname, wenn das erste tragende Wort stimmt oder der eine zusammengeschrieben mit dem anderen beginnt."""
    x, y = worte(a), worte(b)
    if not x or not y:
        return False
    p, q = "".join(x), "".join(y)
    return x[0] == y[0] or p.startswith(q) or q.startswith(p)


def firma(ticker: str, name: str, cik: int | None, boerse: dict[str, dict]) -> dict:
    """Findet zur Firma von 2018 den heutigen Ticker und die SEC-Nummern. Umbenannte Firmen bleiben dieselbe Firma, ein neu vergebener Ticker ist eine andere."""
    y = ticker.replace(".", "-")
    heute = boerse.get(y)
    if cik is None and heute:
        a = akte(heute["cik_str"])
        if any(gleich(name, n) for n in [a["name"]] + [f["name"] for f in a["formerNames"]]):
            cik = heute["cik_str"]
    if cik is None:
        return {"ticker": y, "cik": [], "art": "ohne CIK" if not heute else f"Ticker gehört heute {heute['title']}", "name": name}
    a = akte(cik)
    f = {"ticker": y, "cik": [cik], "art": "gleich", "name": name, "sec_name": a["name"]}
    if y in a["tickers"]:
        return f
    if a["tickers"]:
        return f | {"ticker": a["tickers"][0], "art": "umbenannt"}
    if heute and any(gleich(name, n) for n in [heute["title"]]):  # neue Dachfirma, gleicher Name und Ticker
        return f | {"cik": [cik, heute["cik_str"]], "art": "neue Dachfirma", "sec_name": heute["title"]}
    return f | {"art": "nicht mehr notiert" if not heute else f"Ticker gehört heute {heute['title']}"}


# --- Kurse --------------------------------------------------------------------------------------------------------------

def kerzen(ticker: str, kalender: pd.DatetimeIndex, start: str | None = None) -> tuple[pd.DataFrame, dict]:
    """Bereinigte Tageskerze und Schlusskurs ohne Dividenden auf dem Börsenkalender, unmögliche Zeilen gestrichen."""
    b, r = (w.yahoo(ticker, x) for x in (True, False))
    d = b.join(r["Close"].rename("Kurs"), how="inner")[start or AB:]
    d = d[d.index.isin(kalender)]
    ok = z.saeubern(*(d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close"))) & (d["Kurs"].to_numpy() > 0)
    gut = d[ok]
    if not len(gut):
        raise RuntimeError(f"{ticker}: keine brauchbare Zeile")
    luecke = np.diff(kalender.searchsorted(gut.index))
    wie_gestern = (d["Open"].to_numpy()[1:] == d["Close"].to_numpy()[:-1])
    alt = d.index[1:] < "2010-01-01"
    info = {"von": str(gut.index[0].date()), "bis": str(gut.index[-1].date()), "zeilen": len(gut), "gestrichen": int((~ok).sum()), "laengste_luecke": int(luecke.max() - 1) if len(luecke) else 0,
            "eroeffnung_wie_gestern_vor2010": float(wie_gestern[alt].mean()) if alt.any() else None, "eroeffnung_wie_gestern_ab2010": float(wie_gestern[~alt].mean()) if (~alt).any() else None}
    return gut.reindex(kalender), info


def laden() -> tuple[z.Daten, dict]:
    boerse = {v["ticker"]: v for v in reversed(list(sec("https://www.sec.gov/files/company_tickers.json", "sec_company_tickers.json").values()))}
    (gross, g_info), (klein, k_info) = liste_gross(), liste_klein()
    gezogen = ziehen(gross, klein)
    kalender = w.yahoo("SPY").loc[AB:].index
    spalten, info, fehlend, termine, seite = [], {}, {}, [], []
    for gruppe, t in gezogen + [("zwanzig", t) for t in ZWANZIG]:
        name, cik = (gross if gruppe == "gross" else klein)[t] if gruppe != "zwanzig" else (boerse[t]["title"], boerse[t]["cik_str"])
        f = firma(t, name, cik, boerse)
        if f["art"].startswith("Ticker gehört"):
            fehlend[t] = f
            continue
        m = pd.concat([meldungen(c) for c in f["cik"]]) if f["cik"] else None
        mantel = None if m is None else m[m.punkte.map(lambda p: "5.06" in p) & (m.reportDate > AB)].reportDate.max()
        start = MANTEL.get(t) or (mantel if isinstance(mantel, str) else None)
        try:
            k, i = kerzen(f["ticker"], kalender, start)
        except RuntimeError as e:
            fehlend[t] = f | {"grund": str(e)}
            continue
        if gruppe != "zwanzig" and not (i["von"] < STICHTAG <= i["bis"]):
            fehlend[t] = f | {"grund": f"Kurse nur von {i['von']} bis {i['bis']}"}
            continue
        q = np.zeros(len(kalender), bool)
        if m is not None:
            tag = np.array([z.reaktionstag(x, kalender) for x in m[m.punkte.map(lambda p: "2.02" in p)].zeit if x.tz_localize(None) >= pd.Timestamp(AB)], int)
            q[tag[tag < len(kalender)]] = True
        spalten.append(k)
        termine.append(q)
        seite.append(gruppe)
        info[t if gruppe != "zwanzig" else f"{t} (zwanzig)"] = f | i | {"mantel": start, "termine": int(q.sum())}
    x = {k: np.column_stack([s[k].to_numpy(float) for s in spalten]) for k in ("Open", "High", "Low", "Close", "Kurs")}
    d = z.Daten(kalender, [t.split()[0] for t in info], sum(s != "zwanzig" for s in seite), x["Open"], x["High"], x["Low"], x["Close"], x["Kurs"], np.column_stack(termine))
    return d, {"listen": {"gross": g_info, "klein": k_info}, "gezogen": gezogen, "fehlend": fehlend, "aktien": info, "seite": seite}
