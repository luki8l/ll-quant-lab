"""Hilfslauf zum Papierdepot: Basis rechnen und prüfen, ob Yahoo auf GitHub Minutenkerzen liefert."""
from __future__ import annotations

from .. import papier as p


def rechnen() -> dict:
    from .ibsschluss import ZEIT, ehrlich
    mi = p.minuten()
    z = {e: {str(t.date()): [len(g), int(g["m"].min()), int(g["m"].max()), round(float(ehrlich(g, ZEIT).iloc[0]), 4)] for t, g in d.groupby("tag")} for e, d in mi.items()}
    return {"minuten": z, "basis": p.basis_rechnen()}
