"""Hilfslauf zu Nr. 43: Textstellen zum Vorrang für die Fälle, die die Regel erfüllen. Gibt es einen Stichtag?"""
from __future__ import annotations

import pandas as pd

from . import werkzeug as w
from .kleinvorrang import handeln, kurse, pruefen, texte
from .kleinvorrang_daten import laden, schnipsel


def rechnen() -> dict:
    d = texte()
    k = kurse(d)
    h = handeln(pruefen(d, k), k, w.yahoo("SPY")["Close"])
    s = h[h["sicher"]]
    pf = d.set_index(["firma", "tag"])["pfad"]
    aus = []
    for r in s.itertuples():
        p = pf.loc[(r.firma, r.tag)]
        for q in ([p] if isinstance(p, str) else list(p)):
            t = laden(q)
            aus.append({"firma": r.firma, "tag": str(r.tag.date()), "pfad": q, "art": r.art, "netto": r.netto, "ueber": r.ueber, "quote": r.quote, "unten": r.unten, "oben": r.oben, "bezahlt": r.bezahlt,
                        "vorrang": schnipsel(t, r"(?:fewer|less) than (?:one hundred|100)|99 (?:shares )?or (?:fewer|less)", 260, 300, 3), "stichtag": schnipsel(t, r"record date|as of the close of business on|(?:owned|held|hold|own)[^.]{0,60} as of ", 160, 220, 4)})
    return {"faelle": aus}
