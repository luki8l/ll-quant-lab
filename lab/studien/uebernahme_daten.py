"""Nr. 50, Übernahme-Prämie: Verträge über Übernahmen gegen Bargeld bei der SEC sammeln und lesen. Hier kommen keine Kurse vor.

DEFM14A: Einladung zur Abstimmung über den Verkauf der Firma. SC TO-T: Angebot des Käufers direkt an die Aktionäre."""
from __future__ import annotations

import gzip
import json
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from . import werkzeug as w
from .kleinvorrang_daten import BASIS, _takt, saeubern
from .kleinvorrang_text import DATUM, KURSWORT, SYMBOL, Z, tag, zahl

JAHRE = range(2001, 2027)
ARTEN = ("DEFM14A", "SC TO-T")
KOPF, ROH = 30_000, 2_500_000
GELD = re.compile(r"\$ ?\d")
STELLE = re.compile(r"cash|clos|last (?:reported )?(?:sale|trad)|net to the seller", re.I)


def verzeichnis() -> pd.DataFrame:
    z = []
    for j in JAHRE:
        for q in (1, 2, 3, 4):
            if pd.Timestamp(j, 3 * q - 2, 1) > pd.Timestamp.now():
                continue
            _takt()
            alt = 7 if pd.Timestamp(j, 3 * q, 28) > pd.Timestamp.now() - pd.Timedelta(days=60) else 4000
            t = gzip.decompress(w.holen(f"{BASIS}edgar/full-index/{j}/QTR{q}/form.gz", f"form_{j}_{q}.gz", w.sec_kopf(), tage=alt)).decode("latin-1")
            for a in t.splitlines():
                if a.startswith(ARTEN) and (m := re.match(r"(DEFM14A|SC TO-T)\s+(.*?)\s+(\d+)\s+(\d{4}-\d{2}-\d{2})\s+(\S+)\s*$", a)):
                    z.append(m.groups())
    d = pd.DataFrame(z, columns=["art", "firma", "cik", "tag", "pfad"])
    return d.assign(nummer=d["pfad"].str.split("/").str[-1]).drop_duplicates("nummer").reset_index(drop=True)  # dieselbe Einreichung steht bei Käufer und Ziel


def auszug(roh: str) -> dict:
    """Kopf des Dokuments und alle Stellen rund um Dollarbeträge, die nach Barpreis oder Börsenkurs klingen."""
    sic = re.search(r"STANDARD INDUSTRIAL CLASSIFICATION:[^\n\[]*\[(\d+)\]", roh)
    ziel = re.search(r"SUBJECT COMPANY:.{0,400}?COMPANY CONFORMED NAME:\s*([^\n]+)", roh, re.S)
    t = saeubern(roh)
    fenster: list[list[int]] = []
    for m in GELD.finditer(t, KOPF):
        a, b = max(KOPF, m.start() - 380), m.end() + 200
        if STELLE.search(t, a, b):
            if fenster and a <= fenster[-1][1]:
                fenster[-1][1] = b
            else:
                fenster.append([a, b])
    teile, n = [], 0
    for a, b in fenster:
        teile.append(t[a:b])
        n += b - a
        if n > 60_000:
            break
    zeichen = [t[max(0, m.start() - 100): m.end() + 90] for m in re.compile(r"symbols?\b").finditer(t, KOPF)][:12]
    zaehl = lambda p: len(re.findall(p, t, re.I))
    return {"fassung": 2, "sic": sic.group(1) if sic else None, "ziel": ziel.group(1).strip() if ziel else None, "laenge": len(t), "kopf": t[:KOPF], "stellen": teile, "zeichen": zeichen,
            "treuhand": zaehl(r"trust account"), "umtausch": zaehl(r"exchange ratio"), "wertrecht": zaehl(r"contingent value right|\bCVRs?\b"), "alle": zaehl(r"\ball\b[^.$]{0,60}\boutstanding\b[^.$]{0,60}\b(?:shares|common stock)"),
            "wahl": zaehl(r"(?:cash|stock) election"), "anteile": zaehl(r"limited partnership|\bUnits\b")}


def laden(pfad: str) -> dict:
    import requests

    for warten in (0, 5, 30):
        time.sleep(warten)
        _takt()
        try:
            with requests.get(BASIS + pfad, headers=w.sec_kopf(), timeout=60, stream=True) as r:
                if r.status_code == 404:
                    return {"leer": True}
                if not r.ok:
                    continue
                teile, n = [], 0
                for c in r.iter_content(131072):
                    teile.append(c)
                    n += len(c)
                    if n > ROH:
                        break
        except requests.RequestException:
            continue
        return auszug(b"".join(teile).decode("utf-8", "replace"))
    return {"leer": True}


def nochmal(z: dict) -> bool:
    """Die erste Fassung schnitt die Stellen mit dem Kürzel falsch aus. Wer dadurch keins hat, wird noch einmal geladen."""
    return not z.get("leer") and z.get("fassung") != 2 and grund(lesen(z)) == "kein Kürzel im Text"


def sammeln() -> list[dict]:
    """Alle Auszüge, je Jahr eine gepackte Datei im Zwischenspeicher."""
    v, aus = verzeichnis(), []
    print(v.groupby([v["tag"].str[:4], "art"]).size().unstack().to_string(), flush=True)
    for j, g in v.groupby(v["tag"].str[:4]):
        p = w.ORT / "uebernahme" / f"{j}.json.gz"
        da = {x["pfad"]: x for x in json.loads(gzip.decompress(p.read_bytes()))} if p.exists() else {}
        fehlt = [z for z in g.to_dict("records") if z["pfad"] not in da or nochmal(da[z["pfad"]])]
        if fehlt:
            t0 = time.time()
            with ThreadPoolExecutor(10) as ex:
                for z, a in zip(fehlt, ex.map(lambda z: laden(z["pfad"]), fehlt)):
                    da[z["pfad"]] = z | a
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(gzip.compress(json.dumps(list(da.values()), ensure_ascii=False).encode(), 6))
            print(j, len(fehlt), "geladen in", round(time.time() - t0), "s, leer", sum(1 for z in da.values() if z.get("leer")), flush=True)
        aus += da.values()
    return aus


# --- Lesen ------------------------------------------------------------------------------------------------------------

BAR = [re.compile(p, re.I) for p in (
    rf"(?:right to receive|entitled to receive|will receive|receive|converted into[^$]{{0,60}}?|consideration of|price of|for|at|equal to) {Z}(?: per (?:share|ads)[^$.]{{0,40}}?)?,? (?:per share,? )?(?:net )?(?:to (?:the seller|you|such holder)[^$.]{{0,20}}?,? )?in cash",
    rf"{Z},? (?:per share )?(?:for each share |per share |a share )?(?:net )?(?:to the (?:seller|holder)s?[^$.]{{0,20}} )?,? ?in cash,? ?(?:without interest|less any|per share|for each|and without|\(|,|payable)",
    rf"purchase price of {Z},? (?:per|net|for each|in cash)")]
FALSCH = re.compile(r"(?:termination fee|break-?up fee|aggregate|approximately|dividend|par value|exercise price|reimburse|million|per warrant|option|closing (?:sale )?price|book value|high|low|average|premium (?:of|to)|previous|initial(?:ly)? (?:offer|propos)|proposal)[^$]{0,60}$", re.I)
TEIL = re.compile(r"\b(?:purchase|buy|acquire|tender)\b(?: for cash)?,? up to (?:an? (?:aggregate|total)(?: number)? of |approximately )?(?:[\d,]{6,}|\d{1,2}(?:\.\d+)? ?(?:%|percent)) (?:of |issued |outstanding |shares|class |common )", re.I)
AKTIEN = re.compile(r"(?:and|plus|or|receive|into) (?:a fraction of |approximately )?\d?\.\d{2,6} (?:of (?:a|one) |validly issued |shares? of|newly issued )", re.I)


def preis(t: str) -> tuple[float, int, int] | None:
    """Barpreis je Aktie: der am häufigsten genannte. Dazu, wie oft er genannt wird und wie oft der zweithäufigste."""
    c: Counter = Counter()
    gesehen = set()
    for p in BAR:
        for m in p.finditer(t):
            if m.start(1) in gesehen or FALSCH.search(t, max(0, m.start(1) - 75), m.start(1) - 1):
                continue
            n = t[m.end(1): m.end(1) + 12]
            if re.match(r" ?(?:million|billion|,\d)", n):
                continue
            gesehen.add(m.start(1))
            if .5 <= (x := zahl(m.group(1))) < 3000:
                c[x] += 1
    if not c:
        return None
    n = c.most_common(2)
    return n[0][0], n[0][1], n[1][1] if len(n) > 1 else 0


def kurse_im_text(t: str, eingereicht: pd.Timestamp) -> list[tuple[pd.Timestamp, float]]:
    """Alle im Dokument genannten Schlusskurse mit Datum aus den 400 Tagen vor der Einreichung, die häufigsten zuerst."""
    f = []
    for m in re.finditer(Z, t):
        davor = t[max(0, m.start() - 340): m.start()].rsplit("$", 1)[-1]
        tage = list(re.finditer(DATUM, davor))
        if tage:
            d, zwischen = tag(tage[-1]), davor[tage[-1].end():]
        else:  # „closing price of $20.10 on March 3, 2015“
            nach = re.match(rf"[^$]{{0,120}}?\bon {DATUM}", t[m.end(): m.end() + 220])
            if not nach or not KURSWORT.search(davor[-90:]):
                continue
            d, zwischen = tag(nach), davor[-90:]
        if d is None or not (eingereicht - pd.Timedelta(days=400) <= d <= eingereicht):
            continue
        if KURSWORT.search(re.split(r"\. (?=[A-Z])", zwischen)[-1]) and not re.search(r"high|dividend|average|premium of ?$", zwischen[-60:], re.I):
            f.append((d, zahl(m.group(1))))
    return [x for x, _ in Counter(f).most_common(6)]


def kuerzel(z: dict) -> list[str]:
    f = [m.group(1) for s in [z["kopf"], *z["stellen"], *z["zeichen"]] for m in SYMBOL.finditer(s)]
    f = [x for x in f if x not in {"THE", "AND", "FOR", "ON", "OF", "IS", "A", "NYSE", "I", "ADS", "CUSIP"}]
    return [x for x, _ in Counter(f).most_common(3)]


def lesen(z: dict) -> dict:
    t = " § ".join([z["kopf"], *z["stellen"]])
    p = preis(t)
    return {k: z.get(k) for k in ("art", "firma", "ziel", "cik", "tag", "pfad", "sic", "laenge", "treuhand", "umtausch", "wertrecht", "alle", "wahl", "anteile")} | {
        "preis": p[0] if p else None, "genannt": p[1] if p else 0, "zweiter": p[2] if p else 0, "aktien": len(AKTIEN.findall(t)), "teil": len(TEIL.findall(z["kopf"][:12000])), "kuerzel": kuerzel(z), "kurse": [(str(d.date()), k) for d, k in kurse_im_text(t, pd.Timestamp(z["tag"]))]}


def grund(x: dict) -> str:
    """Warum ein Dokument nicht zählt, nur aus dem Text. Leer heißt: Es zählt."""
    if x.get("leer"):
        return "Dokument leer"
    if x["sic"] == "6770" or x["treuhand"] >= 5:
        return "Börsenmantel (SPAC)"
    if x["preis"] is None:
        return "kein Barpreis im Text"
    if x["umtausch"] >= 15 or x["wahl"] >= 2 or x["aktien"] >= 2:  # wenige Nennungen sind meist nur die Umrechnung der Mitarbeiteraktien
        return "auch Aktien als Bezahlung"
    if x["art"] == "SC TO-T" and (not x["alle"] or x["teil"]):  # „teil“: Nachtrag 1, zum Beispiel „bis zu 20.000.000 Aktien“ bei Ford
        return "Angebot nur für einen Teil"
    if x["genannt"] < 2 or x["zweiter"] > .5 * x["genannt"]:
        return "Barpreis nicht eindeutig"
    if not x["kuerzel"]:
        return "kein Kürzel im Text"
    if not x["kurse"]:
        return "kein Börsenkurs im Text"
    return ""
