"""Familien-Fallstudie, Teil 3: alle Mixe in 10-Prozent-Schritten, ohne und mit Trendfilter. Regeln in REGELN.md.

Derselbe Rechenweg wie lab/entnahme.py und lab/fallstudie.krise, nur für alle Varianten zugleich (numpy).
Das ist eine Suche über die Geschichte, kein Test."""
from __future__ import annotations

import itertools
import json
from pathlib import Path

import numpy as np

from lab.fallstudie import FAMILIE, nr
from lab.loesung import gefiltert

ROOT = Path(__file__).resolve().parents[1]
ANLAGEN = ("aktien", "staat", "gold", "rohstoffe", "cash")


def mixe(schritt: int = 10) -> list[tuple[int, ...]]:
    n = 100 // schritt
    return [tuple(x * schritt for x in c) for c in itertools.product(range(n + 1), repeat=5) if sum(c) == n]


def reihen(r: dict, liste: list[tuple[int, ...]], filter_an: bool) -> np.ndarray:
    """Monatsrenditen aller Mixe (Mixe x Monate)."""
    q = {**r, "aktien": gefiltert(r)[0]} if filter_an else r
    A = np.array([q[a] for a in ANLAGEN], dtype=float)
    return np.array(liste, dtype=float) / 100 @ A


def lauf(M: np.ndarray, p: np.ndarray, satz: np.ndarray, jahre: int, kosten: float) -> tuple[np.ndarray, np.ndarray]:
    """Für jede Variante und jeden Start: reicht das Geld (bool) und Endwert in Kaufkraft. satz je Variante."""
    n, s = jahre * 12, M.shape[1] - jahre * 12 + 1
    w, preis = np.full((M.shape[0], s), 100.0), np.ones(s)
    a0, ok = (100.0 * satz / 12)[:, None], np.ones((M.shape[0], s), dtype=bool)
    for t in range(n):
        a = a0 * preis
        ok &= w >= a - 1e-9
        w = np.where(ok, (w - a) * (1 + M[:, t : t + s]) * (1 - kosten / 12), 0.0)
        preis = preis * (1 + p[t : t + s])
    return ok, w / preis


def krisen(M: np.ndarray, p: np.ndarray, d: dict, satz: np.ndarray, kosten: float, fenster: int) -> dict[str, np.ndarray]:
    """Tiefster Depotauszug in den ersten Monaten jeder Krise, 100 am Start, je Variante."""
    aus, start = {}, nr(d["start"])
    for k, ym in d["krisen"].items():
        i0 = nr(ym) - start + 1
        w, preis, tief = np.full(M.shape[0], 100.0), 1.0, np.full(M.shape[0], 100.0)
        a0 = 100.0 * satz / 12
        for t in range(min(fenster, M.shape[1] - i0)):
            a = a0 * preis
            w = np.where(w < a - 1e-9, 0.0, (w - a) * (1 + M[:, i0 + t]) * (1 - kosten / 12))
            preis *= 1 + p[i0 + t]
            tief = np.minimum(tief, w)
        aus[k] = tief
    return aus


def bewerten(M: np.ndarray, p: np.ndarray, d: dict, satz: float, kosten: float) -> dict:
    f = FAMILIE
    s = np.full(M.shape[0], satz)
    ok, ende = lauf(M, p, s, f["jahre"], kosten)
    kr = krisen(M, p, d, s, kosten, f["krisenmonate"])
    tief = np.min(np.array(list(kr.values())), axis=0)
    return {"reicht": ok.mean(axis=1), "erhalten": (ende >= 100).mean(axis=1), "krisen": kr, "krisentief": tief,
            "ziel1": ok.all(axis=1), "ziel2": tief >= f["grenze"] * 100}


def waehlen(idx: np.ndarray, e: dict, liste: list, filt: np.ndarray, nach: np.ndarray) -> int:
    best = nach[idx].max()
    nah = [i for i in idx if nach[i] >= best - 0.01]
    return min(nah, key=lambda i: (liste[i][0], filt[i], -nach[i]))


def eintrag(i: int, e: dict, liste: list, filt: np.ndarray, satz: float, kosten: float) -> dict:
    return {"mix": list(liste[i]), "filter": bool(filt[i]), "satz": satz, "kosten": kosten, "reicht": float(e["reicht"][i]), "erhalten": float(e["erhalten"][i]),
            "krisentief": float(e["krisentief"][i]), "krisen": {k: round(float(v[i]), 2) for k, v in e["krisen"].items()}, "ziel1": bool(e["ziel1"][i]), "ziel2": bool(e["ziel2"][i])}


def rechnen() -> dict:
    d = json.loads((ROOT / "app/src/data/studien/krisen.json").read_text())
    r, f = d["renditen"], FAMILIE
    p = np.asarray(r["preise"], dtype=float)
    basis = mixe()
    liste = basis + basis
    filt = np.array([0] * len(basis) + [1] * len(basis))
    M = np.vstack([reihen(r, basis, False), reihen(r, basis, True)])
    return {"start": d["start"], "ende": d["ende"], "familie": f, **suche(M, p, d, liste, filt)}


def suche(M: np.ndarray, p: np.ndarray, d: dict, liste: list, filt: np.ndarray) -> dict:
    """Frage bei 3,0 %, die drei Preise und die Grenze für die Varianten in M (eine Zeile je Variante)."""
    f = FAMILIE
    # Grenze des Möglichen (Nachtrag, rein beschreibend): je Satz von 1,5 bis 3,5 %
    grenze, e3, p1 = [], None, None
    for z in range(35, 14, -1):
        e = bewerten(M, p, d, z / 1000, f["kosten"])
        z1, beide = np.nonzero(e["ziel1"])[0], np.nonzero(e["ziel1"] & e["ziel2"])[0]
        g = {"satz": z / 1000, "ziel1": int(len(z1)), "ziel2": int(e["ziel2"].sum()), "beide": int(len(beide))}
        if len(z1):
            i = int(z1[np.argmax(e["krisentief"][z1])])
            g |= {"bestes_tief": round(float(e["krisentief"][i]), 2), "mix": list(liste[i]), "filter": bool(filt[i])}
        grenze.append(g)
        if z == int(round(f["satz"] * 1000)):
            e3 = e
        if p1 is None and z <= int(round(f["satz"] * 1000)) and len(beide):
            p1 = {**eintrag(waehlen(beide, e, liste, filt, e["erhalten"]), e, liste, filt, z / 1000, f["kosten"]), "anzahl": int(len(beide))}
    beide = np.nonzero(e3["ziel1"] & e3["ziel2"])[0]
    aus = {"varianten": len(liste), "ziel1_bei_3": int(e3["ziel1"].sum()), "ziel2_bei_3": int(e3["ziel2"].sum()), "beide_bei_3": int(len(beide)), "geloest_bei_3": bool(len(beide)),
           "grenze": grenze[::-1]}
    if len(beide):
        aus["loesung_bei_3"] = eintrag(waehlen(beide, e3, liste, filt, e3["erhalten"]), e3, liste, filt, f["satz"], f["kosten"])
    # Preis 1: weniger entnehmen (höchster Satz bis 3,0 % mit beiden Zielen)
    if p1:
        aus["preis1"] = p1
    # Preis 2: mehr Schwankung aushalten, bei 3,0 %
    idx = np.nonzero(e3["ziel1"])[0]
    if len(idx):
        best = e3["krisentief"][idx].max()
        kandidaten = idx[e3["krisentief"][idx] >= best - 1e-9]
        aus["preis2"] = eintrag(waehlen(kandidaten, e3, liste, filt, e3["erhalten"]), e3, liste, filt, f["satz"], f["kosten"])
    # Preis 3: billiger anlegen
    eb = bewerten(M, p, d, f["satz"], 0.002)
    idx = np.nonzero(eb["ziel1"] & eb["ziel2"])[0]
    if len(idx):
        aus["preis3"] = {**eintrag(waehlen(idx, eb, liste, filt, eb["erhalten"]), eb, liste, filt, f["satz"], 0.002), "geloest": True, "anzahl": int(len(idx))}
    else:
        idx = np.nonzero(eb["ziel1"])[0]
        best = eb["krisentief"][idx].max()
        kandidaten = idx[eb["krisentief"][idx] >= best - 1e-9]
        aus["preis3"] = {**eintrag(waehlen(kandidaten, eb, liste, filt, eb["erhalten"]), eb, liste, filt, f["satz"], 0.002), "geloest": False}
    # Bild: alle Varianten bei 3,0 %, schlimmster Krisenstand gegen Vermögen erhalten
    aus["wolke"] = {"krisentief": [round(float(x), 1) for x in e3["krisentief"]], "erhalten": [round(float(x), 3) for x in e3["erhalten"]], "reicht": [round(float(x), 3) for x in e3["reicht"]],
                    "ziel1": [int(x) for x in e3["ziel1"]], "filter": [int(x) for x in filt], "aktien": [x[0] for x in liste]}
    return aus


if __name__ == "__main__":
    aus = rechnen()
    (ROOT / "app/src/data/preis.json").write_text(json.dumps(aus, ensure_ascii=False, separators=(",", ":")) + "\n")
    print({k: v for k, v in aus.items() if k not in ("wolke", "familie")})
