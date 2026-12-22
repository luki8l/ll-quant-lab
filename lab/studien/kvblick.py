"""Letzter Vorab-Blick vor der Rechnung zu Nr. 43: Wie gut sind die Texte gelesen, passen die Börsenkurse? Keine Renditen."""
from __future__ import annotations

import re

import pandas as pd

from .kleinvorrang import kurse, pruefen, texte
from .kleinvorrang_daten import laden, schnipsel


def rechnen() -> dict:
    d = texte()
    print(d["art"].value_counts().to_dict(), flush=True)
    k = kurse(d)
    d = pruefen(d, k)
    print(d["grund"].value_counts().to_dict(), flush=True)
    import json

    from .kleinvorrang import LISTE
    na = {x["pfad"]: x["nachtraege"] for x in json.loads(LISTE.read_text())}
    aus = []
    for x in d.itertuples():
        e = {"firma": x.firma, "tag": str(x.tag.date()), "pfad": x.pfad, "unten": x.unten, "oben": x.oben, "symbol": x.symbol, "kurs": x.kurs, "kurs_tag": None if pd.isna(x.kurs_tag) else str(x.kurs_tag.date()), "art": x.art, "bezahlt": x.bezahlt,
             "quote": x.quote, "am": None if pd.isna(x.am) else str(x.am.date()), "grund": x.grund, "faktor": x.faktor, "steuer30": x.steuer30, "vorrang": x.vorrang}
        if x.art == "unklar" and pd.notna(x.unten):
            t = laden(na[x.pfad][-1][1], 1_000_000) if na[x.pfad] else ""
            e["laenge"] = len(t)
            e["text"] = schnipsel(t, r"accept|results|expired|terminat|purchased", 60, 420, 3)
        elif x.art == "abbruch":
            t = laden(na[x.pfad][-1][1], 1_000_000)
            e["text"] = schnipsel(t, r"terminat|withdraw|cancel", 120, 260, 2)
        elif x.grund == "zählt" and re.search(r"[05]$", x.pfad.split("-")[-1].split(".")[0]):
            t = laden(na[x.pfad][-1][1], 1_000_000)
            e["probe"] = schnipsel(t, r"accepted for|has accepted|purchased", 60, 420, 1)
        aus.append(e)
    return {"gruende": d["grund"].value_counts().to_dict(), "faelle": aus}
