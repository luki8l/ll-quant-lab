"""Familien-Fallstudie: eine erfundene Familie bekommt eine Anlagerichtlinie. Regeln in REGELN.md, Abschnitt Familien-Fallstudie.

Liest die Monatsrenditen aus app/src/data/studien/krisen.json und schreibt app/src/data/fallstudie.json."""
from __future__ import annotations

import json
from pathlib import Path

from lab.entnahme import auswerten, mischen

ROOT = Path(__file__).resolve().parents[1]
FAMILIE = {"vermoegen": 40_000_000, "bedarf": 1_200_000, "kosten": 0.006, "jahre": 50, "grenze": 0.70, "krisenmonate": 60}
FAMILIE["satz"] = FAMILIE["bedarf"] / FAMILIE["vermoegen"]
KANDIDATEN = [
    ("Nur Aktien", [100, 0, 0, 0, 0]),
    ("80/20", [80, 20, 0, 0, 0]),
    ("60/40", [60, 40, 0, 0, 0]),
    ("40/60", [40, 60, 0, 0, 0]),
    ("Vier Viertel", [25, 25, 25, 0, 25]),
    ("Familienmix", [50, 30, 10, 0, 10]),
]


def nr(ym: str) -> int:
    return int(ym[:4]) * 12 + int(ym[5:7]) - 1


def krise(m: list[float], p: list[float], i0: int, monate: int, satz: float, kosten: float) -> dict:
    """Depotauszug in Dollar nach Entnahmen und Kosten, 100 am Start. Tiefster Stand am Monatsende und wann."""
    w, preis, a0, tief, wann = 100.0, 1.0, 100.0 * satz / 12, 100.0, 0
    n = min(monate, len(m) - i0)
    for t in range(n):
        a = a0 * preis
        w = 0.0 if w < a - 1e-9 else (w - a) * (1 + m[i0 + t]) * (1 - kosten / 12)
        preis *= 1 + p[i0 + t]
        if w < tief:
            tief, wann = w, t + 1
    return {"tief": round(w if n == 0 else tief, 4), "wann": wann, "monate": n}


def waehlen(k: list[dict]) -> tuple[str, str]:
    """Die Regel aus REGELN.md. Gibt den Sieger und den Weg zurück, auf dem er gewann."""
    aktien = {x["name"]: x["mix"][0] / sum(x["mix"]) for x in k}
    beide = [x for x in k if x["ziel1"] and x["ziel2"]]
    if beide:
        best = max(x["erhalten"] for x in beide)
        nah = [x for x in beide if x["erhalten"] >= best - 0.01]
        return min(nah, key=lambda x: (aktien[x["name"]], -x["erhalten"]))["name"], "beide"
    zwei = [x for x in k if x["ziel2"]]
    if zwei:
        return max(zwei, key=lambda x: x["reicht"])["name"], "nur_ziel2"
    return max(k, key=lambda x: x["krisentief"])["name"], "keiner"


def rechnen() -> dict:
    d = json.loads((ROOT / "app/src/data/studien/krisen.json").read_text())
    r, f, start = d["renditen"], FAMILIE, nr(d["start"])
    kand = []
    for name, mix in KANDIDATEN:
        e = auswerten(r, mix, f["satz"], f["jahre"], f["kosten"])
        m = mischen(r, mix)
        kr = {k: krise(m, r["preise"], nr(ym) - start + 1, f["krisenmonate"], f["satz"], f["kosten"]) for k, ym in d["krisen"].items()}
        schlimm = min(kr, key=lambda k: kr[k]["tief"])
        kand.append({"name": name, "mix": mix, **{k: e[k] for k in ("reicht", "erhalten", "sicher", "sicher90", "schlimmster", "schlimmster_weg", "mitte_ende")},
                     "krisen": kr, "schlimmste_krise": schlimm, "krisentief": kr[schlimm]["tief"],
                     "ziel1": e["reicht"] == 1.0, "ziel2": all(x["tief"] >= f["grenze"] * 100 for x in kr.values())})
    sieger, weg = waehlen(kand)
    return {"start": d["start"], "ende": d["ende"], "familie": f, "kandidaten": kand, "sieger": sieger, "weg": weg}


if __name__ == "__main__":
    aus = rechnen()
    (ROOT / "app/src/data/fallstudie.json").write_text(json.dumps(aus, ensure_ascii=False, indent=1) + "\n")
    for x in aus["kandidaten"]:
        print(f"{x['name']:13} reicht {x['reicht']:.3f} erhalten {x['erhalten']:.3f} sicher {x['sicher']:.3f} krisentief {x['krisentief']:.1f} ({x['schlimmste_krise']}) ziel1 {x['ziel1']} ziel2 {x['ziel2']}")
    print("Sieger:", aus["sieger"], aus["weg"])
