"""Familien-Fallstudie, Teil 4: Teil 3 nur mit Anlagen, die man kaufen konnte. Regeln in REGELN.md.

Hauptrechnung ohne Rohstoffe, strenger Vergleich ohne Rohstoffe und Gold. Rechenkern aus lab/preis.py."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from lab.fallstudie import FAMILIE
from lab.preis import ANLAGEN, mixe, reihen, suche

ROOT = Path(__file__).resolve().parents[1]
OHNE = {"haupt": ("rohstoffe",), "streng": ("rohstoffe", "gold")}


def auswahl(ohne: tuple[str, ...]) -> list[tuple[int, ...]]:
    """Alle Mixe in 10er-Schritten, bei denen die genannten Anlagen 0 sind, in der Reihenfolge von mixe()."""
    weg = [ANLAGEN.index(a) for a in ohne]
    return [m for m in mixe() if all(m[i] == 0 for i in weg)]


def rechnen() -> dict:
    d = json.loads((ROOT / "app/src/data/studien/krisen.json").read_text())
    r = d["renditen"]
    p = np.asarray(r["preise"], dtype=float)
    aus = {"start": d["start"], "ende": d["ende"], "familie": FAMILIE}
    for name, ohne in OHNE.items():
        basis = auswahl(ohne)
        liste, filt = basis + basis, np.array([0] * len(basis) + [1] * len(basis))
        M = np.vstack([reihen(r, basis, False), reihen(r, basis, True)])
        e = suche(M, p, d, liste, filt)
        e.pop("wolke")
        aus[name] = {"ohne": list(ohne), "mixe": len(basis), **e}
    return aus


if __name__ == "__main__":
    aus = rechnen()
    (ROOT / "app/src/data/kaufbar.json").write_text(json.dumps(aus, ensure_ascii=False, separators=(",", ":")) + "\n")
    for k in OHNE:
        print(k, {x: y for x, y in aus[k].items() if x != "grenze"})
