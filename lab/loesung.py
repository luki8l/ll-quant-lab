"""Familien-Fallstudie, Teil 2: der Zehn-Monats-Trend auf dem Aktienanteil. Regeln in REGELN.md.

Der Filter macht aus der Aktienreihe eine neue Reihe: in Aktien oder in Cash, mit 0,1 % Kosten bei jedem Wechsel.
Danach rechnen Entnahme, Krisen und Auswahl genau wie in Teil 1 (lab/fallstudie.py)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from lab.entnahme import auswerten, mischen
from lab.fallstudie import FAMILIE, KANDIDATEN, krise, nr, waehlen

ROOT = Path(__file__).resolve().parents[1]
KOSTEN_WECHSEL = 0.001


def lage(aktien: list[float], monate: int = 10, abstand: int = 2) -> np.ndarray:
    """1 = Aktienanteil in Aktien, 0 = in Cash, für jeden Monat. Signal am Ende von Monat t gilt für Monat t + abstand."""
    idx = np.cumprod(1 + np.asarray(aktien, dtype=float))
    drin = np.ones(len(idx))
    for t in range(monate - 1, len(idx) - abstand):
        drin[t + abstand] = 1.0 if idx[t] >= idx[t - monate + 1 : t + 1].mean() else 0.0
    return drin


def gefiltert(r: dict, monate: int = 10, abstand: int = 2) -> tuple[list[float], np.ndarray]:
    """Neue Aktienreihe mit Filter und Handelskosten, dazu die Lage je Monat."""
    drin = lage(r["aktien"], monate, abstand)
    a, c = np.asarray(r["aktien"], dtype=float), np.asarray(r["cash"], dtype=float)
    neu = np.where(drin == 1, a, c)
    wechsel = np.r_[0, np.abs(np.diff(drin))]
    neu = (1 + neu) * (1 - KOSTEN_WECHSEL * wechsel) - 1
    return list(neu), drin


def bewerten(r: dict, d: dict) -> list[dict]:
    f, start = FAMILIE, nr(d["start"])
    aus = []
    for name, mix in KANDIDATEN:
        e = auswerten(r, mix, f["satz"], f["jahre"], f["kosten"])
        m = mischen(r, mix)
        kr = {k: krise(m, r["preise"], nr(ym) - start + 1, f["krisenmonate"], f["satz"], f["kosten"]) for k, ym in d["krisen"].items()}
        schlimm = min(kr, key=lambda k: kr[k]["tief"])
        aus.append({"name": name, "mix": mix, **{k: e[k] for k in ("reicht", "erhalten", "sicher", "sicher90", "schlimmster", "schlimmster_weg", "mitte_ende")},
                    "krisen": kr, "schlimmste_krise": schlimm, "krisentief": kr[schlimm]["tief"],
                    "ziel1": e["reicht"] == 1.0, "ziel2": all(x["tief"] >= f["grenze"] * 100 for x in kr.values())})
    return aus


def variante(r: dict, d: dict, monate: int, abstand: int) -> dict:
    neu, drin = gefiltert(r, monate, abstand)
    k = bewerten({**r, "aktien": neu}, d)
    sieger, weg = waehlen(k)
    return {"monate": monate, "abstand": abstand, "kandidaten": k, "sieger": sieger, "weg": weg,
            "cash_anteil": round(float(1 - drin.mean()), 4), "wechsel_pro_jahr": round(float(np.abs(np.diff(drin)).sum() / (len(drin) / 12)), 3)}


def rechnen() -> dict:
    d = json.loads((ROOT / "app/src/data/studien/krisen.json").read_text())
    r = d["renditen"]
    haupt = variante(r, d, 10, 2)
    s = next(x for x in haupt["kandidaten"] if x["name"] == haupt["sieger"])
    neu, drin = gefiltert(r, 10, 2)
    ohne = bewerten(r, d)
    # Bild: Depotauszug des Siegers ab September 1929, mit und ohne Filter, 100 am Start, fünf Jahre
    def pfad(reihen: dict) -> list[float]:
        m, p, i0 = mischen(reihen, s["mix"]), reihen["preise"], nr(d["krisen"]["1929"]) - nr(d["start"]) + 1
        w, preis, a0, aus = 100.0, 1.0, 100.0 * FAMILIE["satz"] / 12, [100.0]
        for t in range(FAMILIE["krisenmonate"]):
            w = max(0.0, (w - a0 * preis) * (1 + m[i0 + t]) * (1 - FAMILIE["kosten"] / 12))
            preis *= 1 + p[i0 + t]
            aus.append(round(w, 3))
        return aus
    i29 = nr(d["krisen"]["1929"]) - nr(d["start"]) + 1
    return {
        "start": d["start"], "ende": d["ende"], "familie": FAMILIE, "geloest": bool(s["ziel1"] and s["ziel2"]),
        "haupt": haupt, "ohne": ohne,
        "vergleich": {"naechster_monat": variante(r, d, 10, 1), "zwoelf_monate": variante(r, d, 12, 2)},
        "bild": {"pfad_1929_mit": pfad({**r, "aktien": neu}), "pfad_1929_ohne": pfad(r), "lage_1929": [int(x) for x in drin[i29 : i29 + FAMILIE["krisenmonate"]]]},
    }


if __name__ == "__main__":
    aus = rechnen()
    (ROOT / "app/src/data/loesung.json").write_text(json.dumps(aus, ensure_ascii=False, indent=1) + "\n")
    h = aus["haupt"]
    for x in h["kandidaten"]:
        print(f"{x['name']:13} reicht {x['reicht']:.3f} erhalten {x['erhalten']:.3f} sicher {x['sicher']:.3f} krisentief {x['krisentief']:.1f} ({x['schlimmste_krise']}) z1 {x['ziel1']} z2 {x['ziel2']}")
    print("Sieger:", h["sieger"], h["weg"], "geloest:", aus["geloest"], "cash", h["cash_anteil"], "wechsel/jahr", h["wechsel_pro_jahr"])
    for n, v in aus["vergleich"].items():
        print(n, v["sieger"], v["weg"], [(x["name"], x["ziel1"], x["ziel2"], round(x["krisen"]["1929"]["tief"], 1)) for x in v["kandidaten"]])
