"""Hilfslauf zu Nr. 43: Belege zu jedem Angebot, das die Regel erfüllt."""
from __future__ import annotations

import json

from . import werkzeug as w
from .kleinvorrang import LISTE, handeln, kurse, pruefen, texte
from .kleinvorrang_daten import laden, schnipsel


def rechnen() -> dict:
    na = {x["pfad"]: x["nachtraege"] for x in json.loads(LISTE.read_text())}
    d = texte()
    k = kurse(d)
    d = pruefen(d, k)
    h = handeln(d, k, w.yahoo("SPY")["Close"])
    h = h[h["sicher"]].merge(d[["firma", "tag", "pfad", "symbol", "faktor"]], on=["firma", "tag"])
    aus = []
    for x in h.itertuples():
        e = {"firma": x.firma, "tag": str(x.tag.date()), "pfad": x.pfad, "symbol": x.symbol, "art": x.art, "verpasst": x.verpasst, "unten": x.unten, "oben": x.oben, "bezahlt": None if x.bezahlt != x.bezahlt else x.bezahlt,
             "quote": None if x.quote != x.quote else x.quote, "kauf": str(x.kauf.date()), "ende": str(x.ende.date()), "netto": round(x.netto, 4), "abstand": round(x.unten / x.p0 - 1, 4), "nach": []}
        for tag, p in na[x.pfad]:
            t = laden(p, 1_000_000)
            e["nach"].append([tag, schnipsel(t[:400000], r"accepted for (?:purchase|payment)|(?:has|have) accepted|final results|preliminary results|terminat|withdr[ae]w", 160, 420, 3)])
        aus.append(e)
    return {"faelle": aus}
