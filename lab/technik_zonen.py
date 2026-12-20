"""Kauf- und Verkaufszonen der 20 Aktien: jede Woche rechnen, einfrieren, alte Zonen nachkontrollieren. Läuft in lab/zonen.py mit.

Regeln: REGELN.md, Nr. 17 und „Kauf- und Verkaufszonen in der App“. Der Ordner `zonen/technik/` wächst nur, nichts darin wird geändert.
Eingefroren werden nur Abstände in Prozent. Deshalb stimmen alte Zonen auch nach einem Aktiensplit.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from . import technik as k
from . import zone as z
from .data import ROOT
from .studien import technik as studie
from .studien import werkzeug as w

ORDNER, APP = ROOT / "zonen/technik", ROOT / "app/src/data"
METHODE = "Technik 1.0"


def runden(x: float, breite: float) -> float:
    """Dollar, gerundet auf höchstens ein Fünftel der Zonenbreite, in Schritten von 1, 2 oder 5."""
    stufe = 10.0 ** math.floor(math.log10(breite / 5))
    schritt = max(s * stufe for s in (1, 2, 5) if s * stufe <= breite / 5 * (1 + 1e-9))
    return round(round(x / schritt) * schritt, 4)


def chance(tafel: list[dict], abstand: float) -> dict:
    x = [g["abstand"] for g in tafel]
    lesen = lambda y: float(np.interp(abstand, x, y))
    return {"p": lesen([g["p"] for g in tafel]), "spanne90": [lesen([g["spanne90"][i] for g in tafel]) for i in (0, 1)]}


def wellen(a: dict) -> dict:
    """Die Zählung hinter der Elliott-Zone, nur als gerundete Abstände vom Kurs in Prozent. Ohne Zone die letzten Wendepunkte."""
    e = a["elliott"].get(-1) or a["elliott"].get(1)
    punkte, lauf = a["zickzack"][e.schwelle if e else 1.0]
    n, t = (e.punkte if e else min(5, len(punkte))), None
    ende = max([lauf[0]] + [p[0] for p in punkte])
    linie = [(p[0], p[1]) for p in punkte[len(punkte) - n:]] + [lauf]
    return {"trend": e.trend if e else 0, "gezaehlt": n if e else 0, "linie": [[int(j), round(100 * math.expm1(x - a["c"]))] for j, x in linie], "ende": int(ende)}


def heute(d: z.Daten, test: dict) -> dict[str, dict]:
    """Zonen am letzten Handelstag. Dollar sind gerechnete Werte, der Schlusskurs selbst wird nicht gespeichert."""
    aus, r, app = {}, studie.reihen(d), test["app"]
    blase = k.blasenwert([(r[i]["c"], len(r[i]["c"]) - 1) for i in range(d.n_test, len(d.namen))])
    for n, i in enumerate(range(d.n_test, len(d.namen))):
        ticker, x = d.namen[i], r[i]
        a = k.zonen(x["h"], x["l"], x["c"], len(x["c"]) - 1)
        if a is None:
            continue
        liste = []
        leer = {q: k.Zone(q, a["c"] + q * (1 + k.HALB) * a["d"], a["d"], "S") for q in (-1, 1) if q not in a["elliott"] and q not in a["halt"]}
        for name, gruppe in (("elliott", a["elliott"]), ("halt", a["halt"]), ("schwankung", leer)):
            for seite, y in sorted(gruppe.items()):
                q, m = studie.SEITEN[seite], y.abstand(a["c"])
                breite = abs(math.exp(y.fern) - math.exp(y.nah))
                dollar = lambda v: runden(math.exp(v), breite)
                drehen = app["drehen"][name][q]
                eigen = drehen["aktien"].get(ticker) or drehen["ohne_geschichte"]
                liste.append({"verfahren": name, "seite": q, "art": y.art, "trend": y.trend, "punkte": y.punkte, "abstand_d": m, "nah": math.expm1(y.nah - a["c"]), "fern": math.expm1(y.fern - a["c"]),
                              "dollar": sorted([dollar(y.nah), dollar(y.fern)]), "gedreht": dollar(y.nah - seite * y.d), "gebrochen": dollar(y.nah + seite * y.d),
                              "erreichen": chance(app["erreichen"][q], m), "drehen": {"p": eigen["p"], "spanne90": eigen["spanne90"]}, "zufall": drehen["zufall"]})
        g, b = app["blase"], blase[n]
        hat = [bool(np.isfinite(b[s]) and b[s] >= g[f"grenze_{u}"] and b[s] * b[2] >= 2 - 1e-9) for s, u in enumerate(("oben", "unten"))]
        v = wellen(a)
        v["linie"] = [[j + a["ab"] - (len(x["c"]) - 1), p] for j, p in v["linie"]]
        aus[ticker] = {"monat": math.expm1(a["d"]), "d": a["d"], "zonen": liste, "wellen": {s: v[s] for s in ("trend", "gezaehlt", "linie")},
                       "blase": {"oben": round(b[0] * b[2]) if np.isfinite(b[0]) else None, "unten": round(b[1] * b[2]) if np.isfinite(b[1]) else None, "fenster": int(b[2]), "alarm": "oben" if hat[0] else "unten" if hat[1] else None}}
    return aus


def einfrieren(stand: str, aktien: dict, ordner: Path = ORDNER) -> bool:
    p = ordner / f"{stand}.json"
    if p.exists():
        return False
    ordner.mkdir(parents=True, exist_ok=True)
    felder = ("verfahren", "seite", "art", "trend", "punkte", "nah", "fern", "erreichen", "drehen")
    p.write_text(json.dumps(w.rund({"stand": stand, "methode": METHODE, "aktien": {t: {"d": x["d"], "blase": x["blase"], "zonen": [{f: y[f] for f in felder} for y in x["zonen"]]} for t, x in aktien.items()}}), ensure_ascii=False, indent=1) + "\n")
    return True


def stand_der_zone(x: dict, e: int, nah: float, d: float, seite: int) -> tuple[str, int | None]:
    """offen, nicht erreicht, berührt, gedreht oder gebrochen, dazu der eigene Tag der Berührung."""
    da = len(x["c"]) - 1 - e  # so viele Tage sind seitdem vergangen
    if da <= 0:
        return "offen", None
    tag, dreh = k.ausgang(k.wege(x["h"], x["l"], x["c"], e, d)[None], np.array([seite * (nah - x["c"][e]) / d]), seite)
    if tag[0] < 0:
        return ("nicht erreicht" if da >= k.WARTEN else "offen"), None
    weg = seite * (x["c"][e + 1 + tag[0]:e + 1 + tag[0] + k.LAUFEN] - nah) / d
    if len(weg) < k.LAUFEN and not (np.abs(weg) >= 1).any():
        return "berührt", e + 1 + int(tag[0])
    return ("gedreht" if dreh[0] else "gebrochen"), e + 1 + int(tag[0])


def kontrolle(d: z.Daten, ordner: Path = ORDNER) -> tuple[dict, list[dict]]:
    """Alle eingefrorenen Zonen mit denselben Regeln wie im Test. Dazu die Zonen, in denen gerade etwas läuft."""
    r, zeile = studie.reihen(d), {str(t.date()): i for i, t in enumerate(d.tage)}
    aus = {a: {s: 0 for s in ("offen", "nicht erreicht", "berührt", "gedreht", "gebrochen")} for a in ("elliott", "halt", "schwankung")}
    laeuft: dict[tuple, dict] = {}
    for p in sorted(ordner.glob("*.json")):
        f = json.loads(p.read_text())
        for ticker, y in f["aktien"].items():
            if f["stand"] not in zeile or ticker not in d.namen[d.n_test:]:
                continue
            x = r[d.namen.index(ticker, d.n_test)]
            e = x["zeile"][zeile[f["stand"]]]
            if e < 0:
                continue
            for q in y["zonen"]:
                seite, nah, fern = -1 if q["seite"] == "kauf" else 1, *(x["c"][e] + math.log1p(q[v]) for v in ("nah", "fern"))
                s, am = stand_der_zone(x, e, nah, y["d"], seite)
                aus[q["verfahren"]][s] += 1
                if s == "berührt":
                    breite = abs(math.exp(fern) - math.exp(nah))
                    laeuft[ticker, q["verfahren"], q["seite"]] = {"ticker": ticker, "verfahren": q["verfahren"], "seite": q["seite"], "stand": f["stand"], "am": str(d.tage[np.flatnonzero(x["zeile"] == am)[0]].date()),
                                                                  "dollar": sorted(runden(math.exp(v), breite) for v in (nah, fern)), "gedreht": runden(math.exp(nah - seite * y["d"]), breite), "gebrochen": runden(math.exp(nah + seite * y["d"]), breite)}
    return aus, list(laeuft.values())


def lauf(d: z.Daten) -> None:
    test = json.loads((APP / "studien/technik.json").read_text())
    stand, aktien = str(d.tage[-1].date()), heute(d, test)
    neu = einfrieren(stand, aktien)
    zaehlung, laeuft = kontrolle(d)
    aus = {"stand": stand, "seit": min(p.stem for p in ORDNER.glob("*.json")), "test": test["bild"]["verfahren"], "eichtest": {n: test["bild"]["eichtest"][n] for n in ("erreichen_ok", "drehen_ok", "drehen")},
           "grenzen": test["app"]["blase"], "aktien": {t: {f: v for f, v in x.items() if f != "d"} for t, x in aktien.items()}, "kontrolle": zaehlung, "laeuft": laeuft}
    (APP / "technik.json").write_text(json.dumps(w.rund(aus), ensure_ascii=False, indent=1) + "\n")
    print("Technik-Zonen", stand, "neu eingefroren" if neu else "schon vorhanden", json.dumps(w.rund(aus), ensure_ascii=False))
