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

ALLERWELT = set("AMERICAN FIRST NATIONAL UNITED GENERAL GLOBAL CENTRAL SOUTHERN NORTHERN WESTERN EASTERN PACIFIC ATLANTIC US".split())


# --- Mitgliederlisten ---------------------------------------------------------------------------------------------------

def mitglieder(text: str) -> dict[str, tuple[str, int | None]]:
    """Ticker -> (Name, CIK) aus der Tabelle mit den meisten Tickern im Wikitext."""
    return max((_tabelle(t.split("\n|}")[0]) for t in text.split("{|")[1:]), key=len, default={})


def _tabelle(text: str) -> dict[str, tuple[str, int | None]]:
    """Der Name steht in der Zelle nach dem Ticker, in neueren Ständen davor. Anfangs ließen die Autoren ihn oft leer."""
    aus = {}
    for zeile in re.split(r"\n\s*\|-", text):
        m = re.search(r"\{+\s*(?:nyse|nasdaq|amex|bats)[^|{}]*\|\s*([A-Z][A-Z.\-]*)\s*(?:\|[^{}]*)?\}+", zeile, re.I)  # auch mit fehlender Klammer
        if not m:
            continue
        cik = re.search(r"CIK=0*(\d{4,10})\b", zeile) or re.search(r"\b0(\d{9})\b", zeile)
        rest = re.sub(r"\[https?://[^\]]*\]|<ref.*?(?:/>|</ref>)", "", zeile.replace(m.group(0), "@TICKER@"), flags=re.S)
        rest = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]|]+)\]\]", r"\1", rest)
        zellen = [c.strip() for c in re.split(r"\|\||\n\s*\|", "\n" + rest.strip())[1:]]
        i = next((j for j, c in enumerate(zellen) if "@TICKER@" in c), 0)
        name = zellen[i - 1] if i else (zellen + ["", ""])[i + 1]
        aus.setdefault(m.group(1).upper(), (name, int(cik.group(1)) if cik else None))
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

    Genommen wird der erste Stand, in dem ohne die 400 mindestens 500 Ticker übrig sind. Er bestimmt die Mitglieder. Namen und SEC-Nummern trugen die Autoren erst später ein,
    sie kommen deshalb aus dem jeweils frühesten späteren Stand, der sie nennt.
    """
    seite = "List of S&P 600 companies"
    staende = wiki(seite, "wiki_klein_a.json", rvstart=STICHTAG + "T00:00:00Z", rvdir="newer", rvlimit="50")
    staende += [r for j in (2019, 2021) for r in wiki(seite, f"wiki_klein_{j}.json", rvstart=f"{j}-01-01T00:00:00Z", rvdir="older", rvlimit="1")]
    tafeln = [(r["revid"], r["timestamp"], mitglieder(text(r))) for r in staende]
    mittel = next(m for nr, _, m in tafeln if nr == MITTEL)
    k = next(i for i, (nr, _, m) in enumerate(tafeln) if nr > MITTEL and len(set(m) - set(mittel)) >= 500)
    aus = {}
    for t in set(tafeln[k][2]) - set(mittel):
        stellen = [m[t] for _, _, m in tafeln[k:] if t in m]
        aus[t] = next((x for x in stellen if x[1]), None) or next((x for x in stellen if x[0]), ("", None))  # Stände mit SEC-Nummer zuerst: davor waren Namen zeitweise um eine Zeile verrutscht
    return aus, {"revision": tafeln[k][0], "zeit": tafeln[k][1], "mitglieder": len(aus), "ohne_400_aus": MITTEL}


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
    p, q, n = "".join(x), "".join(y), 2 if x[0] in ALLERWELT else 1
    return x[:n] == y[:n] or p.startswith(q) or q.startswith(p)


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
    if stamm := [t for t in a["tickers"] if "-P" not in t]:  # Vorzugsaktien einer gekauften Firma zählen nicht
        return f | {"ticker": stamm[0], "art": "umbenannt"}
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
        weg, leer = f["art"] in ("nicht mehr notiert", "ohne CIK"), w.ORT / f"leer_{f['ticker']}"
        try:
            if weg and leer.exists():
                raise RuntimeError(f"{t}: Yahoo liefert nichts")
            k, i = kerzen(f["ticker"], kalender, start)
        except RuntimeError as e:
            if not weg:  # notierte Firma ohne Kurse ist eine Störung bei Yahoo, kein fehlender Titel
                raise
            leer.touch()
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


# --- Messen und urteilen ------------------------------------------------------------------------------------------------

BAND = {5: (.78, .82), 21: (.77, .83), 63: (.75, .85)}
BLOCK, ZUEGE = {5: 13, 21: 13, 63: 26}, 10_000
WEGE = ("zone", "taschenrechner", "historie")


def messen(e: z.Zonen, n: int) -> dict[str, np.ndarray]:
    """Je Freitag und Aktie: getroffen oder nicht und Winkler-Score, für alle drei Wege auf denselben Fenstern."""
    t = z.wochenschluesse(e.d.tage, STICHTAG)
    t = t[t + n < len(e.d.tage)]
    aus = {k: np.full((len(t), len(e.d.namen)), np.nan) for k in ["unten", "oben", "unterwegs", *(f"{a}_{b}" for a in WEGE for b in ("treffer", "winkler", "breite"))]}
    for i, s in enumerate(t):
        x, c = e.y[n][s], z.taschenrechner(e, n, s)
        grenzen = {"zone": z.zone(e, n, s), "taschenrechner": (-c, c), "historie": z.eigene_historie(e, n, s)}
        ok = np.isfinite(x) & np.all([np.isfinite(g) for paar in grenzen.values() for g in paar], 0)
        for k, (u, o) in grenzen.items():
            aus[k + "_treffer"][i] = np.where(ok, (x >= u) & (x <= o), np.nan)
            aus[k + "_winkler"][i] = np.where(ok, z.winkler(x, u, o) / np.sqrt(e.lr[s] * n), np.nan)
            aus[k + "_breite"][i] = np.where(ok, o - u, np.nan)
        u, o = grenzen["zone"]
        weg = e.lp[s + 1:s + n + 1] - e.lp[s]
        aus["unten"][i], aus["oben"][i] = np.where(ok, x < u, np.nan), np.where(ok, x > o, np.nan)
        aus["unterwegs"][i] = np.where(ok, ((weg < u) | (weg > o)).any(0), np.nan)
    return aus | {"t": t}


def ziehungen(x: np.ndarray, n: int) -> np.ndarray:
    """Mittel über alle Aktienwochen in 10.000 Block-Bootstraps. Alle Aktien einer Woche bleiben zusammen."""
    i = w.bloecke(len(x), BLOCK[n], ZUEGE)
    return np.nansum(x, 1)[i].sum(1) / np.isfinite(x).sum(1)[i].sum(1)


def urteilen(treffer: dict[int, float], anteil21: float, winkler: dict[int, dict[str, float]]) -> str:
    im_band = {n: BAND[n][0] <= treffer[n] <= BAND[n][1] for n in BAND}
    if not im_band[21] or winkler[21]["zone"] > winkler[21]["taschenrechner"]:
        return "kippt"
    nie_schlechter = all(v["zone"] <= v[k] for v in winkler.values() for k in WEGE[1:])
    return "haelt" if all(im_band.values()) and anteil21 >= .95 and nie_schlechter else "teils"


def urteilen_paper(q: dict[str, float]) -> str:
    return ("kippt", "teils", "haelt")[(q["gemeinsam"] < q["je_aktie"]) + (q["gemeinsam"] < q["tage63"])]


def paper(e: z.Zonen, n: int = 21) -> dict:
    """QLIKE der drei Schwankungsprognosen an denselben Freitagen. Das Niveau wird je Weg einmal aus der Zeit vor dem Test angepasst."""
    k, tage = e.d.n_test, e.d.tage
    y = z.vorwaerts(np.nan_to_num(e.r) ** 2, n)
    f = {"gemeinsam": np.exp(e.prognose[n]) * z.fenster(e, n), "je_aktie": np.exp(e.eigene[n]) * z.fenster(e, n), "tage63": n * pd.DataFrame(np.nan_to_num(e.r)).rolling(63).var().to_numpy()}
    ok = np.isfinite(e.y[n]) & (y > 0) & np.all([np.isfinite(x) & (x > 0) for x in f.values()], 0)
    ok[:, k:] = False
    vor = ok & (np.arange(len(tage)) + n < tage.searchsorted(pd.Timestamp(STICHTAG)))[:, None]
    t = z.wochenschluesse(tage, STICHTAG)
    test = ok[t]
    faktor = {a: float((y[vor] / x[vor]).mean()) for a, x in f.items()}
    mass = {a: np.where(test, z.qlike(np.where(test, y[t], 1), np.where(test, x[t], 1) * faktor[a]), np.nan) for a, x in f.items()}
    hat = test.any(1)
    zug = {a: ziehungen(m[hat], n) for a, m in mass.items()}
    ziel, alt = z.ziel(e, n), (np.arange(len(tage)) + n <= tage.searchsorted(pd.Timestamp("2014-09-30")))[:, None]
    alt = alt & ok & np.isfinite(ziel)
    r2 = {a: float(1 - ((ziel - p[n])[alt] ** 2).sum() / ((ziel[alt] - ziel[alt].mean()) ** 2).sum()) for a, p in (("gemeinsam", e.prognose), ("je_aktie", e.eigene))}
    roh = {a: float(np.mean(z.qlike(y[t][test], x[t][test]))) for a, x in f.items()}
    jahr = tage[t].year.to_numpy()
    je_jahr = {str(j): {a: float(np.nanmean(m[jahr == j])) for a, m in mass.items()} for j in np.unique(jahr[hat])}
    return {"qlike": {a: float(np.nanmean(m)) for a, m in mass.items()}, "nur_ansicht": {"ohne_niveau_anpassung": roh, "jahre": je_jahr}, "faktor": faktor, "fenster": int(test.sum()), "r2_bis_2014": r2, "besser_als": {a: float((zug["gemeinsam"] < zug[a]).mean()) for a in ("je_aktie", "tage63")}}


def heute(e: z.Zonen, niveau: float) -> dict:
    """Zonen unserer zwanzig am letzten Handelstag, nur als Abstand vom Schlusskurs. Dieselbe Methode wie im Test, geschätzt nur aus den Testaktien."""
    d, t, aus = e.d, len(e.d.tage) - 1, {}
    grenzen, einfach = {n: np.expm1(z.zone(e, n, t)) for n in z.HORIZONTE}, {n: np.expm1(np.outer([-1, 1], z.taschenrechner(e, n, t))) for n in z.HORIZONTE}
    for i in range(d.n_test, len(d.namen)):
        erwartet = [x for x in d.tage[d.quartal[:, i] & np.isfinite(d.c[:, i])] + pd.Timedelta(days=364) if x > d.tage[-1]]
        tag = e.lp[t - 21:t + 1, i]
        aus[d.namen[i]] = {"zone": {str(n): grenzen[n][:, i] for n in z.HORIZONTE}, "taschenrechner": {str(n): einfach[n][:, i] for n in z.HORIZONTE},
                           "schwankung": float(np.sqrt(niveau * np.exp(e.prognose[21][t, i]) * e.lr[t, i] * 252)), "gruppe": ("ruhig", "mittel", "wild")[e.gruppe[21][t, i]],
                           "quartal": str(min(erwartet).date()) if erwartet else None, "quartal_faktor": float(e.faktor[t, i]), "letzte_monatsrendite": float(np.expm1(tag[-1] - tag[0])), "max_sprung": float(np.expm1(np.diff(tag)).max())}
    return {"stand": str(d.tage[-1].date()), "aktien": aus}


def auswerten(d: z.Daten, seite: list[str]) -> dict:
    e = z.rechnen(d, eigene=(21,))
    k, m, jahr = d.n_test, {n: messen(e, n) for n in z.HORIZONTE}, {}
    mittel = lambda x: float(np.nanmean(x))
    test = lambda n, name: m[n][name][:, :k]
    treffer = {n: mittel(test(n, "zone_treffer")) for n in z.HORIZONTE}
    score = {n: {a: mittel(test(n, f"{a}_winkler")) for a in WEGE} for n in z.HORIZONTE}
    zug = {n: {a: ziehungen(test(n, f"{a}_winkler"), n) for a in WEGE} for n in z.HORIZONTE}
    anteil = {n: {a: float((zug[n]["zone"] < zug[n][a]).mean()) for a in WEGE[1:]} for n in z.HORIZONTE}
    vorsprung = min(1 - v["zone"] / v[a] for v in score.values() for a in WEGE[1:])
    pap = paper(e)
    q = pap["qlike"]
    for j in np.unique(d.tage[m[21]["t"]].year):
        zeile = d.tage[m[21]["t"]].year == j
        jahr[str(j)] = {a: mittel(test(21, f"{a}_treffer")[zeile]) for a in WEGE[:2]}
    kum = np.vstack([np.zeros((1, len(d.namen))), np.cumsum(d.quartal, 0)])
    drin = (kum[m[5]["t"] + 6] - kum[m[5]["t"] + 1] > 0)[:, :k]
    mit_terminen = d.quartal[:, :k].any(0)
    gross = np.array([s == "gross" for s in seite[:k]])
    spanne = {n: np.quantile(ziehungen(test(n, "zone_treffer"), n), [.05, .95]) for n in z.HORIZONTE}
    prozent = lambda x: f"{100 * x:.0f}"
    ab = d.tage.searchsorted(pd.Timestamp(STICHTAG))
    echte = d.quartal[ab:, :k]
    return {
        "urteil": urteilen(treffer, anteil[21]["taschenrechner"], score), "urteil_paper": urteilen_paper(q), "von": str(d.tage[m[5]["t"][0]].date()), "bis": str(d.tage[-1].date()),
        "kriterien": [{"text": f"Trefferquote bei {n} Tagen zwischen {prozent(BAND[n][0])} und {prozent(BAND[n][1])} %", "wert": treffer[n], "grenze": None, "band": BAND[n], "erfuellt": BAND[n][0] <= treffer[n] <= BAND[n][1]} for n in z.HORIZONTE]
        + [{"text": "Anteil der Bootstraps, in denen die Zone bei 21 Tagen besser ist als der Taschenrechner (Winkler-Score)", "wert": anteil[21]["taschenrechner"], "grenze": .95, "erfuellt": anteil[21]["taschenrechner"] >= .95},
           {"text": "Kleinster Vorsprung beim Winkler-Score gegen beide Vergleiche über alle drei Horizonte", "wert": vorsprung, "grenze": 0, "erfuellt": vorsprung >= 0},
           {"text": "Paper: Gemeinsame Formel schlägt die Formel je Aktie (QLIKE, Vorsprung)", "wert": 1 - q["gemeinsam"] / q["je_aktie"], "grenze": 0, "erfuellt": q["gemeinsam"] < q["je_aktie"]},
           {"text": "Paper: Gemeinsame Formel schlägt die Schwankung der letzten 63 Tage (QLIKE, Vorsprung)", "wert": 1 - q["gemeinsam"] / q["tage63"], "grenze": 0, "erfuellt": q["gemeinsam"] < q["tage63"]}],
        "kennzahlen": {str(n): {"fenster": int(np.isfinite(test(n, "zone_treffer")).sum()), "wochen": len(m[n]["t"]), "treffer_spanne90": spanne[n], "breite": {a: float(np.nanmedian(test(n, f"{a}_breite"))) for a in WEGE}} for n in z.HORIZONTE} | {"paper": pap, "termin_im_erwarteten_fenster": float((e.erwartet[ab:len(d.tage), :k][echte] > 0).mean())},
        "bild": {
            "treffer": {str(n): {a: mittel(test(n, f"{a}_treffer")) for a in WEGE} | {"unten": mittel(test(n, "unten")), "oben": mittel(test(n, "oben"))} for n in z.HORIZONTE}, "jahre": jahr,
            "winkler": {str(n): score[n] | {"besser_als_taschenrechner": anteil[n]["taschenrechner"], "besser_als_historie": anteil[n]["historie"]} for n in z.HORIZONTE},
            "quartal": {name: {a: mittel(test(5, f"{a}_treffer")[:, mit_terminen][x[:, mit_terminen]]) for a in WEGE[:2]} | {"fenster": int((np.isfinite(test(5, "zone_treffer")) & x)[:, mit_terminen].sum())} for name, x in (("mit", drin), ("ohne", ~drin))},
            "gross_klein": {name: {str(n): {a: mittel(test(n, f"{a}_treffer")[:, s]) for a in WEGE[:2]} for n in z.HORIZONTE} for name, s in (("gross", gross), ("klein", ~gross))},
            "unterwegs": mittel(test(21, "unterwegs")), "paper": q,
            "zwanzig": {d.namen[i]: {"treffer": mittel(x) if np.isfinite(x := m[21]["zone_treffer"][:, i]).any() else None, "fenster": int(np.isfinite(x).sum())} for i in range(k, len(d.namen))}},
        "live": heute(e, pap["faktor"]["gemeinsam"]), "hinweise": []}


def rechnen() -> dict:
    d, info = laden()
    k, akt, fehlt = d.n_test, info["aktien"], info["fehlend"]
    r = np.abs(np.diff(np.log(pd.DataFrame(d.c).ffill().to_numpy()), axis=0))[:, :k]
    print("Größte Tagessprünge der Testaktien:", [(str(d.tage[i + 1].date()), d.namen[j], round(float(r[i, j]), 2)) for i, j in (divmod(x, k) for x in np.argsort(-np.nan_to_num(r).ravel())[:20])])
    print("Letzter Tag fehlt bei:", [t for i, t in enumerate(d.namen) if not np.isfinite(d.c[-1, i])], "nie gemeldet:", [t for i, t in enumerate(d.namen) if not d.quartal[:, i].any()])
    aus = auswerten(d, info["seite"])
    test = {t: v for t, v in akt.items() if "zwanzig" not in t}
    seite = dict((t, s) for s, t in info["gezogen"])
    aus["bild"]["aktien120"] = {"gezogen": len(info["gezogen"]), "gerechnet": k, "fehlend": {s: {"anzahl": len(x), "ticker": x} for s in ("gross", "klein") if (x := [t for t in fehlt if seite[t] == s]) is not None}}
    aus["listen"] = info["listen"]
    umbenannt, ohne = [f"{t} ({v['ticker']})" for t, v in test.items() if v["ticker"] != t.replace(".", "-")], [t for t, v in test.items() if not v["cik"]]
    ende = [t for t, v in test.items() if v["bis"] < str(d.tage[-5].date())]
    aus["hinweise"] = [
        f"Die Liste der Kleinen gibt es bei Wikipedia erst seit dem {info['listen']['klein']['zeit'][:10]}, nicht vor dem 01.06.2018. Sie entstand aus einer Liste aller 1.000 mittleren und kleinen Firmen ohne die 400 mittleren.",
        f"{len(fehlt)} der {len(info['gezogen'])} gezogenen Firmen fehlen bei Yahoo, meist nach Übernahme oder Pleite. Getestet wird also an {k} Firmen, die alle bis heute notiert sind. Die Ränder wirken deshalb zu brav.",
        f"{len(umbenannt)} Firmen laufen heute unter neuem Ticker: {', '.join(umbenannt)}." if umbenannt else "", f"{len(ohne)} Firmen ohne SEC-Nummer, dort ohne Quartalstage gerechnet: {', '.join(ohne)}." if ohne else "",
        f"Bei {', '.join(ende)} enden die Kurse vorzeitig." if ende else "",
        f"{sum(v['gestrichen'] for v in test.values())} Tageszeilen mit unmöglichen Spannen gestrichen.", "Künftige Quartalstermine werden auch heute nur aus dem Vorjahr geschätzt, wie im Test.",
        "Börsenmantel: SoundHound ab 26.04.2022, so auch in der SEC-Meldung. Rigetti ab 02.03.2022, die SEC-Meldung nennt als erstes Ereignis den 01.03.2022."]
    aus["hinweise"] = [h for h in aus["hinweise"] if h]
    return aus
