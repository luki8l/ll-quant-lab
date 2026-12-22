"""Vorab-Blick für Nr. 41 (Kleinstbesitzer-Vorrang): Welche Rückkaufangebote gibt es, wie sehen die Texte aus?
Holt nur Dokumente der SEC (SC TO-I und die letzten SC TO-I/A). Keine Kurse, keine Renditen."""
from __future__ import annotations

import gzip
import html
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from . import werkzeug as w

BASIS = "https://www.sec.gov/Archives/"
JAHRE = range(2001, 2027)
_schloss, _letzter = threading.Lock(), [0.0]


def _takt() -> None:
    """Höchstens rund sieben Anfragen pro Sekunde, die SEC erlaubt zehn."""
    with _schloss:
        warte = _letzter[0] + .14 - time.time()
        if warte > 0:
            time.sleep(warte)
        _letzter[0] = time.time()


def laden(pfad: str, grenze: int = 3_000_000) -> str:
    """Eine Einreichung als Text, höchstens die ersten drei Millionen Zeichen. Mit Zwischenspeicher."""
    import requests

    p = w.ORT / "kv" / (pfad.replace("/", "_") + ".gz")
    if p.exists():
        return gzip.decompress(p.read_bytes()).decode("utf-8", "replace")
    for warten in (0, 5, 30):
        time.sleep(warten)
        _takt()
        try:
            with requests.get(BASIS + pfad, headers=w.sec_kopf(), timeout=120, stream=True) as r:
                if r.status_code == 404:
                    return ""
                if not r.ok:
                    continue
                teile, n = [], 0
                for c in r.iter_content(65536):
                    teile.append(c)
                    n += len(c)
                    if n > grenze:
                        break
        except requests.RequestException:
            continue
        t = b"".join(teile).decode("utf-8", "replace")
        t = saeubern(t)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(gzip.compress(t.encode()))
        return t
    return ""


def saeubern(t: str) -> str:
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
    t = html.unescape(re.sub(r"<[^>]{1,2000}>", " ", t))
    t = t.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'").replace("\xa0", " ")
    return re.sub(r"\s+", " ", t)[:1_500_000]


def verzeichnis() -> pd.DataFrame:
    zeilen = []
    for j in JAHRE:
        for q in (1, 2, 3, 4):
            if pd.Timestamp(j, 3 * q - 2, 1) > pd.Timestamp.now():
                continue
            _takt()
            alt = 7 if pd.Timestamp(j, 3 * q, 28) > pd.Timestamp.now() - pd.Timedelta(days=60) else 4000
            t = gzip.decompress(w.holen(f"{BASIS}edgar/full-index/{j}/QTR{q}/form.gz", f"form_{j}_{q}.gz", w.sec_kopf(), tage=alt)).decode("latin-1")
            for z in t.splitlines():
                if z.startswith("SC TO-I"):
                    m = re.match(r"(SC TO-I(?:/A)?)\s+(.*?)\s+(\d+)\s+(\d{4}-\d{2}-\d{2})\s+(\S+)\s*$", z)
                    if m:
                        zeilen.append(m.groups())
    return pd.DataFrame(zeilen, columns=["art", "firma", "cik", "tag", "pfad"]).drop_duplicates()


BOERSE = re.compile(r"New York Stock Exchange|\bNYSE\b|Nasdaq|American Stock Exchange|NYSE American|NYSE MKT", re.I)


def schnipsel(t: str, muster: str, vor: int = 120, nach: int = 260, hoechstens: int = 2) -> list[str]:
    out = []
    for m in re.finditer(muster, t, re.I):
        out.append(t[max(0, m.start() - vor): m.end() + nach])
        if len(out) >= hoechstens:
            break
    return out


def blick(z) -> dict | None:
    t = laden(z.pfad)
    if not t:
        return {"pfad": z.pfad, "leer": True}
    return {"pfad": z.pfad, "firma": z.firma, "cik": z.cik, "tag": z.tag, "odd": len(re.findall(r"odd lot", t, re.I)), "boerse": bool(BOERSE.search(t)), "laenge": len(t),
            "preis": schnipsel(t, r"(?:price|prices) (?:of )?(?:not|no) (?:greater|less|more|higher|lower)[^.]{0,200}\$", 60, 220, 1) or schnipsel(t, r"at a (?:purchase )?price of \$", 80, 200, 1),
            "kurs": schnipsel(t, r"(?:last reported|closing|last) (?:reported )?(?:sales?|sale|per share|closing|trading)? ?prices?[^.]{0,160}\$", 60, 160, 1),
            "ende": schnipsel(t, r"(?:will )?expire at", 60, 160, 1), "symbol": schnipsel(t, r"under the (?:trading |ticker )?symbols?", 40, 60, 1),
            "vorrang": schnipsel(t, r"odd lots?", 160, 260, 1), "quelle": schnipsel(t, r"withh(?:o|e)ld[^.]{0,200}30%", 100, 200, 1)}


def sammeln() -> dict:
    v = verzeichnis()
    neu = v[v["art"] == "SC TO-I"].drop_duplicates("pfad")
    print("Verzeichnis:", v["art"].value_counts().to_dict(), neu["tag"].str[:4].value_counts().sort_index().to_dict(), flush=True)
    with ThreadPoolExecutor(6) as ex:
        z = [x for x in ex.map(blick, neu.itertuples(index=False)) if x]
    leer = sum(1 for x in z if x.get("leer"))
    d = [x for x in z if not x.get("leer")]
    kand = [x for x in d if x["odd"] >= 2 and x["boerse"]]
    print("leer", leer, "geladen", len(d), "Kandidaten", len(kand), flush=True)
    je = pd.Series([x["tag"][:4] for x in kand]).value_counts().sort_index().to_dict()
    kand.sort(key=lambda x: x["tag"])
    # letzte Nachträge zu jedem Kandidaten
    na = v[v["art"] == "SC TO-I/A"].drop_duplicates("pfad")
    na["zeit"] = pd.to_datetime(na["tag"])

    def ende(x: dict) -> None:
        t0 = pd.Timestamp(x["tag"])
        s = na[(na["cik"] == x["cik"]) & (na["zeit"] >= t0) & (na["zeit"] <= t0 + pd.Timedelta(days=150))].sort_values("zeit")
        x["nachtraege"] = [(r.tag, r.pfad) for r in s.itertuples()]
        x["ergebnis"] = []
        for r in list(s.itertuples())[-2:]:
            t = laden(r.pfad, 1_000_000)
            x["ergebnis"].append({"tag": r.tag, "text": schnipsel(t, r"(?:purchase price|price) of (?:approximately )?\$", 220, 260, 2), "prorata": schnipsel(t, r"proration factor|prorat", 80, 160, 1),
                                  "abbruch": schnipsel(t, r"terminat(?:ed|ion of) (?:the|its) (?:tender )?offer|withdr(?:ew|awn) (?:the|its)", 80, 160, 1)})

    with ThreadPoolExecutor(6) as ex:
        list(ex.map(ende, kand))
    return {"anzahl": {"verzeichnis": v["art"].value_counts().to_dict(), "leer": leer, "geladen": len(d), "kandidaten_je_jahr": je}, "kandidaten": kand}


def zuordnen(liste: list[dict], v: pd.DataFrame) -> list[dict]:
    """Die letzten drei Nachträge je Angebot. Beginnt dieselbe Firma vorher ein neues Angebot, gehören spätere Nachträge zu dem neuen (Nachtrag 1)."""
    v = v.assign(zeit=pd.to_datetime(v["tag"]))
    neu, na = v[v["art"] == "SC TO-I"].drop_duplicates("pfad"), v[v["art"] == "SC TO-I/A"].drop_duplicates("pfad")
    aus = []
    for x in liste:
        t0 = pd.Timestamp(x["tag"])
        spaeter = neu.loc[(neu["cik"] == x["cik"]) & (neu["zeit"] > t0 + pd.Timedelta(days=5)), "zeit"]
        bis = min([t0 + pd.Timedelta(days=150), *(spaeter - pd.Timedelta(days=1))])
        s = na[(na["cik"] == x["cik"]) & (na["zeit"] >= t0) & (na["zeit"] <= bis)].sort_values(["zeit", "pfad"])
        aus.append({**x, "nachtraege": [[r.tag, r.pfad] for r in s.tail(3).itertuples()]})
    return aus
