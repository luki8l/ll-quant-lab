"""Hilfslauf zu Nr. 43: Was steht in den Nachträgen über die Kleinstbesitzer? Wurden sie wirklich voll bedient?"""
from __future__ import annotations

import json
from pathlib import Path

from . import werkzeug as w
from .kleinvorrang import LISTE
from .kleinvorrang_daten import laden, schnipsel


def rechnen() -> dict:
    f = json.loads((w.ROOT / "app/src/data/studien/kvstichtag.json").read_text())["faelle"]
    na = {x["pfad"]: x["nachtraege"] for x in json.loads(Path(LISTE).read_text())}
    aus = []
    for p in sorted({x["pfad"] for x in f}):
        t = laden(p)
        e = {"pfad": p, "reihenfolge": schnipsel(t, r"(?:following|order of) (?:order of )?priority|first,? (?:we will|the company will|from|to)[^.]{0,120}(?:odd|100)|odd lots?[^.]{0,80}(?:proration|priority)|priority[^.]{0,60}odd", 60, 420, 2), "nach": []}
        for tag, q in na[p]:
            u = laden(q, 1_000_000)
            if len(u) < 200000:
                e["nach"].append({"tag": tag, "odd": schnipsel(u, r"odd[ -]lots?|fewer than 100|less than 100", 200, 260, 2), "quote": schnipsel(u, r"prorat", 140, 200, 2)})
        aus.append(e)
    return {"faelle": aus}
