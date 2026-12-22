"""Gegenrechnung zu Nr. 43 (Vorrang für Kleine), nur nach REGELN.md und ohne Blick in den Lab-Code geschrieben. Texte: gegenkleinvorrang_lesen.py."""
from __future__ import annotations

import datetime as dt
import json
import math
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from . import gegenkleinvorrang_lesen as g
from . import werkzeug as w

LISTE = Path(__file__).with_name("gegenkleinvorrang_liste.json")
HF = "https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{}.parquet"
KOSTEN, STUECK, TOLERANZ = .005, 99, .03
ENDE_KURSE = "2026-03"


def angebote() -> tuple[list[dict], int]:
    """Die Liste ohne doppelte Einreichungen (dieselbe Nummer oder dieselbe Firma am selben Tag). Nachträge ab dem nächsten Angebot derselben Firma gehören zu diesem."""
    alle, da, r = json.loads(LISTE.read_text()), set(), []
    starts = defaultdict(set)
    for a in alle:
        starts[a["cik"]].add(a["tag"])
    for a in alle:
        schluessel = {a["pfad"].rsplit("/", 1)[-1], (a["cik"], a["tag"])}
        if schluessel & da:
            continue
        da |= schluessel
        weiter = min((t for t in starts[a["cik"]] if t > a["tag"]), default="9999")
        r.append(a | {"nachtraege": [n for n in a["nachtraege"] if n[0] < weiter], "fremde": sum(n[0] >= weiter for n in a["nachtraege"])})
    return r, len(alle) - len(r)


def _lesen(a: dict) -> dict:
    try:
        return g.lesen(a)
    except Exception as e:  # noqa: BLE001
        return {"da": False, "fehler": f"{type(e).__name__} {str(e)[:80]}"}


# --- Kurse -------------------------------------------------------------------------------------------------------------

def tagesschluss(t: pd.DataFrame) -> pd.DataFrame:
    """Letzter Minutenkurs mit Beginn zwischen 9:30 und vor 16:00 Uhr New York, je Kürzel und Tag."""
    ny = t["timestamp"].dt.tz_convert("America/New_York")
    m = ny.dt.hour * 60 + ny.dt.minute
    t = t.assign(tag=ny.dt.date.astype(str), minute=m)[(m >= 570) & (m < 960) & (t["close"] > 0)]
    t = t.sort_values(["ticker", "tag", "minute"], kind="stable")
    return t.groupby(["ticker", "tag"], as_index=False).agg(schluss=("close", "last"), stueck=("volume", "sum"))


def monat_laden(monat: str, kuerzel: set[str]) -> pd.DataFrame:
    """Eine Monatsdatei holen, auf die Kürzel filtern, verdichten und sofort löschen. Nur die Tagesschlüsse bleiben im Zwischenspeicher."""
    ziel, liste = g.ABLAGE / f"kurs_{monat}.parquet", g.ABLAGE / f"kurs_{monat}.json"
    alt = set(json.loads(liste.read_text())) if ziel.exists() and liste.exists() else set()
    if kuerzel <= alt:
        return pd.read_parquet(ziel)
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    import requests

    with tempfile.NamedTemporaryFile(suffix=".parquet") as f:
        for versuch in range(4):
            try:
                f.seek(0)
                f.truncate()
                with requests.get(HF.format(monat), stream=True, timeout=120) as q:
                    q.raise_for_status()
                    for b in q.iter_content(1 << 22):
                        f.write(b)
                f.flush()
                p = pq.ParquetFile(f.name)
                break
            except Exception as e:  # noqa: BLE001
                print("Kurse", monat, "Versuch", versuch, type(e).__name__, flush=True)
                time.sleep(10 * (versuch + 1))
        else:
            raise RuntimeError(f"Kurse {monat} nicht ladbar")
        menge, teile = pa.array(sorted(kuerzel)), []
        for i in range(p.num_row_groups):
            x = p.read_row_group(i, columns=["timestamp", "close", "volume", "ticker"])
            x = x.filter(pc.is_in(x["ticker"].cast(pa.string()), value_set=menge))
            if x.num_rows:
                teile.append(x)
        d = tagesschluss(pa.concat_tables(teile).to_pandas()) if teile else pd.DataFrame(columns=["ticker", "tag", "schluss", "stueck"])
    ziel.parent.mkdir(parents=True, exist_ok=True)
    d.to_parquet(ziel)
    liste.write_text(json.dumps(sorted(kuerzel)))
    return d


def alle_kurse(kuerzel: set[str], tage: set[dt.date]) -> dict[str, pd.Series]:
    monate = sorted({str(t)[:7] for t in tage if "2000-11" <= str(t)[:7] <= ENDE_KURSE})
    t0, teile = time.time(), []
    for i, m in enumerate(monate):
        teile.append(monat_laden(m, kuerzel))
        if i % 25 == 0:
            print("Kurse", m, i + 1, "von", len(monate), round(time.time() - t0), "s", flush=True)
    d = pd.concat(teile)
    d["tag"] = pd.to_datetime(d["tag"])
    return {k: x.drop_duplicates("tag").set_index("tag").sort_index() for k, x in d.groupby("ticker")}


# --- Ein Angebot durchrechnen ------------------------------------------------------------------------------------------

def nach(k: pd.DataFrame, tag: str | dt.date, tage: int = 7) -> tuple[pd.Timestamp, float] | None:
    """Erster Tag mit Handel nach dem Stichtag, höchstens eine Woche später."""
    t = pd.Timestamp(tag)
    x = k.loc[(k.index > t) & (k.index <= t + pd.Timedelta(days=tage))]
    return (x.index[0], float(x["schluss"].iloc[0])) if len(x) else None


def pruefen(e: dict, kurse: dict) -> tuple[str | None, str]:
    """Welches Kürzel hat am genannten Tag auf 3 % den genannten Kurs? Sonst der Grund."""
    daten, bester = False, None
    for k in e["kuerzel"]:
        if k not in kurse:
            continue
        for d, x in e["kurs"]:
            t = pd.Timestamp(d)
            if t in kurse[k].index:
                daten = True
                q = float(kurse[k].loc[t, "schluss"]) / x
                if abs(q - 1) <= TOLERANZ:
                    return k, ""
                bester = q if bester is None or abs(math.log(q)) < abs(math.log(bester)) else bester
    return None, f"passt nicht {bester:.3f}" if daten else "keine Kursdaten"


def rechnen_ein(a: dict, e: dict, kurse: dict, spy: pd.Series, cad: pd.Series | None = None) -> dict:
    """Grund, warum ein Angebot herausfällt, oder alle Zahlen dazu."""
    r = {"firma": a["firma"], "tag": a["tag"], "grund": "", "kuerzel": ""}
    p = e.get("preis", {})
    if not e["da"]:
        return r | {"grund": "nicht geladen"}
    if not e["kuerzel"]:
        return r | {"grund": "kein Kürzel"}
    if not p["art"]:
        return r | {"grund": "kein Preis"}
    if not e["kurs"]:
        return r | {"grund": "kein Kurs im Text"}
    if e["klein"]["ohne"] and e["klein"]["dafuer"] <= 6:
        return r | {"grund": "ausdrücklich ohne Vorrang"}
    if e["tausch"]:
        return r | {"grund": "nicht in bar"}
    k, warum = pruefen(e, kurse)
    if not k:
        return r | {"grund": warum.split(" 0")[0].split(" 1")[0].split(" 2")[0] if warum[0] == "k" else "Kurs passt nicht", "abstand": warum}
    r["kuerzel"] = k
    kauf = nach(kurse[k], a["tag"])
    if not kauf:
        return r | {"grund": "kein Kurs am Kauftag"}
    tag, ein = kauf
    letzter = a["nachtraege"][-1][0] if a["nachtraege"] else ""
    x = g.ergebnis(e, a)
    if e["kanada"]:  # Preis in kanadischen Dollar: umrechnen, der Kurs aus New York ist in US-Dollar
        if cad is None:
            return r | {"grund": "kanadische Dollar"}
        f0, f1 = float(cad.loc[:tag].iloc[-1]), float(cad.loc[:pd.Timestamp(letzter or tag)].iloc[-1])
        p = p | {"min": p["min"] * f0, "max": p["max"] * f0}
        x = x | {"preis": x["preis"] and x["preis"] * f1}
    r |= {"art": p["art"], "min": p["min"], "max": p["max"], "kauf": str(tag.date()), "abstand": p["min"] / (ein * (1 + KOSTEN)) - 1, "regel": ein * (1 + KOSTEN) < p["min"], "was": x["was"], "zahlt": x["preis"], "am": x["am"],
          "letzter": letzter, "quote": x["quote"], "auch_ab": x.get("auch_ab", 0), "ohne_preis": x.get("ohne_preis", False), "ein": ein, "text": x["text"], "stueck": float(kurse[k].loc[tag, "stueck"]), "kanada": e["kanada"]}
    if x["was"] == "gezahlt" and not p["min"] * .9999 <= x["preis"] <= p["max"] * 1.5:
        r["was"] = "unplausibel"
    s0, ende = spy.loc[tag], letzter or str((pd.Timestamp(a["tag"]) + pd.Timedelta(days=45)).date())
    s1 = spy.loc[:pd.Timestamp(ende)].iloc[-1] if pd.Timestamp(ende) >= tag else s0
    r["spy"] = float(s1 / s0 - 1)
    raus = nach(kurse[k], ende)
    r["markt"] = None if not raus or raus[0] <= tag else raus[1] / ein - 1 - KOSTEN
    r["tage"] = (pd.Timestamp(ende) - tag).days
    if r["was"] in ("gezahlt", "unplausibel"):
        r["rendite"] = x["preis"] / ein - 1 - KOSTEN
    elif r["was"] == "abbruch":
        r["rendite"] = r["markt"]
        if r["markt"] is None:
            r["was"] = "unklar"
    else:
        r["rendite"] = None
    return r


# --- Auswertung --------------------------------------------------------------------------------------------------------

def zahlen(z: list[dict], feld: str = "mehr") -> dict:
    x = np.array([q[feld] for q in z if q.get(feld) is not None], float)
    n = len(x)
    if n < 2:
        return {"n": n, "mittel": float(x.mean()) if n else None}
    return {"n": n, "mittel": x.mean(), "median": float(np.median(x)), "t": x.mean() / (x.std(ddof=1) / math.sqrt(n)), "gewinner": float((x > 0).mean()), "schlechtester": x.min(), "bester": x.max()}


def quartale(z: list[dict]) -> dict:
    d = defaultdict(list)
    for q in z:
        d[pd.Period(q["tag"], "Q")].append(q["mehr"])
    return zahlen([{"mehr": float(np.mean(v))} for v in d.values()])


def teilen(z: list[dict]) -> dict:
    return {"2001-2015": zahlen([q for q in z if q["tag"] < "2016"]), "2016-heute": zahlen([q for q in z if q["tag"] >= "2016"])}


def rechnen() -> dict:
    liste, doppelt = angebote()
    pfade = [a["pfad"] for a in liste] + [n[1] for a in liste for n in a["nachtraege"]]
    t0 = time.time()
    fehlt = g.alle_laden(pfade)
    with ProcessPoolExecutor() as ex:
        e = list(ex.map(_lesen, liste, chunksize=8))
    print("geladen", len(pfade) - len(fehlt), "von", len(pfade), "gelesen", sum(x["da"] for x in e), round(time.time() - t0), "s", Counter(x.get("fehler") for x in e), flush=True)

    kuerzel, tage = set(), set()
    for a, x in zip(liste, e):
        if x["da"] and x["kuerzel"] and x["kurs"] and x["preis"]["art"]:
            kuerzel |= set(x["kuerzel"])
            t = dt.date.fromisoformat(a["tag"])
            l = dt.date.fromisoformat(a["nachtraege"][-1][0]) if a["nachtraege"] else t + dt.timedelta(45)
            tage |= {d for d, _ in x["kurs"]} | {t + dt.timedelta(1), t + dt.timedelta(7), l + dt.timedelta(1), l + dt.timedelta(7)}
    kurse = alle_kurse(kuerzel, tage)
    spy = w.yahoo("SPY")["Close"]
    try:
        cad = w.yahoo("CADUSD=X", False)["Close"]
    except Exception as f:  # noqa: BLE001
        print("CADUSD", type(f).__name__)
        cad = None
    print("Kürzel", len(kuerzel), "davon mit Kursen", len(kurse), "SPY", spy.index[0].date(), spy.index[-1].date(), round(time.time() - t0), "s", flush=True)

    z = []
    for i, (a, x) in enumerate(zip(liste, e)):
        q = rechnen_ein(a, x, kurse, spy, cad)
        q["nr"] = i
        if q.get("rendite") is not None:
            q["mehr"] = q["rendite"] - q["spy"]
        z.append(q)
        kurz = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in q.items() if k not in ("text", "ein", "firma", "tag")}
        print(f"@@{i}|{a['firma']}|{a['tag']}|{x.get('zeit')}|{json.dumps(kurz, ensure_ascii=False)}|{json.dumps({'k': x.get('kuerzel'), 'p': (x.get('preis') or {}).get('n'), 'f': x.get('frist'), 'e': x.get('einbehalt'), 's': (x.get('klein') or {}).get('stich'), 'r': (x.get('klein') or {}).get('record'), 'd': (x.get('klein') or {}).get('dafuer'), 'o': (x.get('klein') or {}).get('ohne'), 't': x.get('tausch'), 'c': x.get('kanada'), 'fr': a['fremde'], 'sp': [x['preis']['spannen'][:2], x['preis']['feste'][:2]] if x['da'] else None}, ensure_ascii=False)}")
        if q.get("was"):
            print("  AUSGANG:", q["text"][:900 if q["regel"] or q["was"] == "unklar" else 420])
        if q.get("regel") or x["klein"]["ohne"] or x["tausch"] or x["kanada"]:
            st = x["stellen"]
            print("  VORRANG:", " ## ".join(st["klein"]), "\n  ODD:", " ## ".join(st["odd"]) if x["klein"]["dafuer"] <= 6 else "-", "\n  PREIS:", " ## ".join(st["preis"]), "\n  KANADA:", " ## ".join(st["kanada"]), "\n  TITEL:", x["titel"][-140:])
        if x["klein"]["stich"]:
            print("  STICHTAG:", x["klein"]["text"][:600])
        if q.get("grund") in ("Kurs passt nicht", "keine Kursdaten"):
            print("  KURS:", [(str(d), v) for d, v in x["kurs"][:3]])

    gezaehlt = [q for q in z if q.get("was") in ("gezahlt", "abbruch")]
    regel = [q for q in gezaehlt if q["regel"]]
    offen = []
    for q in z:
        if q.get("regel") and q.get("was") in ("unklar", "unplausibel", "gezahlt", "abbruch"):
            m = q["mehr"] if q["was"] in ("gezahlt", "abbruch") else None if q["markt"] is None else q["markt"] - q["spy"]
            if m is not None:
                offen.append(q | {"mehr": m})
    gesenkt = regel + [q for q in z if q.get("regel") and q.get("was") == "unplausibel"]
    stich = [bool(e[q["nr"]]["klein"]["stich"]) for q in regel]
    frueh = teilen(regel)
    ja = [f["n"] >= 20 and f["mittel"] > 0 and f.get("t", 0) >= 2 for f in frueh.values()]
    dollar = defaultdict(float)
    for q in regel:
        dollar[q["tag"][:4]] += STUECK * q["ein"] * q["rendite"]
    jahre = 2026.25 - 2001
    netto = {f"{int(s * 100)} %": {k: zahlen([{"mehr": q["mehr"] - (s * q["zahlt"] / q["ein"] if q["was"] == "gezahlt" else 0)} for q in regel if (q["tag"] < "2016") == (k == "2001-2015")]) for k in frueh} for s in (.15, .30)}
    return {
        "urteil": "haelt" if all(ja) else "teils" if any(ja) else "kippt", "von": "2001-01", "bis": ENDE_KURSE,
        "angebote": len(liste), "doppelt": doppelt, "gelesen": sum(x["da"] for x in e), "gruende": dict(Counter(q["grund"] or q["was"] for q in z).most_common()), "kurspruefung_bestanden": sum(bool(q["kuerzel"]) for q in z),
        "ausgang_mit_regel": dict(Counter(q["was"] for q in z if q.get("regel"))), "regel": frueh, "regel_alle": zahlen(regel), "quartale": {"2001-2015": quartale([q for q in regel if q["tag"] < "2016"]), "2016-heute": quartale([q for q in regel if q["tag"] >= "2016"])},
        "rendite_ohne_spy_abzug": {k: zahlen([q for q in regel if (q["tag"] < "2016") == (k == "2001-2015")], "rendite") for k in frueh},
        "ohne_abstand": teilen(gezaehlt), "fest": teilen([q for q in regel if q["art"] == "fest"]), "spanne": teilen([q for q in regel if q["art"] == "spanne"]), "mit_unklaren_zum_markt": teilen(offen), "mit_gesenkten_zum_gezahlten_preis": teilen(gesenkt),
        "stichtag": {"dokumente": sum(bool((x.get("klein") or {}).get("stich")) for x in e), "von": len(e), "in_regel": sum(stich), "regel": len(regel)}, "ohne_ausreisser": {k: zahlen(sorted([q for q in regel if (q["tag"] < "2016") == (k == "2001-2015")], key=lambda q: q["mehr"])[1:-1]) for k in frueh},
        "ohne_stichtag": teilen([q for q, s in zip(regel, stich) if not s]), "nur_stichtag": teilen([q for q, s in zip(regel, stich) if s]), "dollar_je_jahr": {"mittel": sum(dollar.values()) / jahre, "jahre": dict(sorted(dollar.items())), "je_angebot": sum(dollar.values()) / max(1, len(regel))},
        "einbehalt": {"dokumente": sum(bool(x.get("einbehalt")) for x in e), "von": len(e), "in_regel": sum(bool(e[q["nr"]]["einbehalt"]) for q in regel), "danach": netto},
        "faelle": [{"firma": q["firma"], "tag": q["tag"], "art": q["art"], "min": q["min"], "gezahlt": q["zahlt"], "was": q["was"], "rendite": round(q["rendite"], 4), "mehr": round(q["mehr"], 4), "stichtag": s} for q, s in zip(regel, stich)],
    }
