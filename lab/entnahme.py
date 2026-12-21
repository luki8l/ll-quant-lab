"""Entnahme-Rechner: Wie viel kann man jedes Jahr entnehmen? Regeln in REGELN.md, Abschnitt Entnahme-Rechner.

Liest die Monatsrenditen aus app/src/data/studien/krisen.json und schreibt Prüfwerte nach app/src/data/entnahme.json.
Derselbe Rechenkern steht noch einmal in app/src/lib/entnahme.ts für die Regler im Browser."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANLAGEN = ("aktien", "staat", "gold", "rohstoffe", "cash")


def mischen(r: dict[str, list[float]], mix: list[float]) -> list[float]:
    """Monatsrendite des Mix, jeden Monat zurück auf die Anteile."""
    s = sum(mix) or 1.0
    return [sum(mix[j] / s * r[a][i] for j, a in enumerate(ANLAGEN)) for i in range(len(r["aktien"]))]


def lauf(m: list[float], p: list[float], i0: int, monate: int, satz: float, kosten: float, regel: str) -> dict:
    """Ein Start im Monat i0. 100 am Start. Gibt Monat des Aufbrauchens (oder None), Endwert in Kaufkraft und kleinstes Einkommen zurück."""
    w, preis, a0 = 100.0, 1.0, 100.0 * satz / 12
    tief = 1.0
    for t in range(monate):
        a = a0 * preis if regel == "betrag" else w * satz / 12
        if regel == "betrag" and w < a - 1e-9:
            return {"weg": t, "ende": 0.0, "tief": tief}
        if regel == "anteil" and a0 > 0:
            tief = min(tief, a / preis / a0)
        w = (w - a) * (1 + m[i0 + t]) * (1 - kosten / 12)
        preis *= 1 + p[i0 + t]
    return {"weg": None, "ende": w / preis, "tief": tief}


def auswerten(r: dict[str, list[float]], mix: list[float], satz: float, jahre: int, kosten: float, regel: str = "betrag") -> dict:
    m, p, n = mischen(r, mix), r["preise"], jahre * 12
    starts = range(len(m) - n + 1)
    laeufe = [lauf(m, p, i, n, satz, kosten, regel) for i in starts]
    betrag = laeufe if regel == "betrag" else [lauf(m, p, i, n, satz, kosten, "betrag") for i in starts]

    def reicht(k: int) -> float:
        return sum(lauf(m, p, i, n, k / 1000, kosten, "betrag")["weg"] is None for i in starts) / len(starts)

    def hoechster(quote: float) -> float:
        lo, hi = 0, 200  # in Zehntelprozent
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if reicht(mid) >= quote:
                lo = mid
            else:
                hi = mid - 1
        return lo / 1000

    weg = [x["weg"] for x in betrag]
    schlimm = min(range(len(betrag)), key=lambda i: (weg[i] if weg[i] is not None else n + 1, betrag[i]["ende"]))
    return {
        "starts": len(laeufe),
        "reicht": round(sum(x is None for x in weg) / len(weg), 6),
        "erhalten": round(sum(x["ende"] >= 100 for x in laeufe) / len(laeufe), 6),
        "sicher": hoechster(1.0),
        "sicher90": hoechster(0.9),
        "schlimmster": schlimm,
        "schlimmster_weg": weg[schlimm],
        "mitte_ende": round(sorted(x["ende"] for x in laeufe)[len(laeufe) // 2], 4),
        "tief": round(min(x["tief"] for x in laeufe), 6),
    }


FAELLE = {
    "voreinstellung": ([60, 40, 0, 0, 0], 0.04, 30, 0.005, "betrag"),
    "aktien_ohne_kosten": ([100, 0, 0, 0, 0], 0.04, 30, 0.0, "betrag"),
    "familie_50_jahre": ([60, 30, 10, 0, 0], 0.03, 50, 0.01, "betrag"),
    "anteil": ([60, 40, 0, 0, 0], 0.05, 30, 0.005, "anteil"),
    "vorsichtig_20": ([30, 50, 10, 0, 10], 0.06, 20, 0.002, "betrag"),
}


def rechnen() -> dict:
    d = json.loads((ROOT / "app/src/data/studien/krisen.json").read_text())
    r = d["renditen"]
    return {"start": d["start"], "ende": d["ende"], "pruef": {k: {"eingabe": {"mix": f[0], "satz": f[1], "jahre": f[2], "kosten": f[3], "regel": f[4]}, **auswerten(r, *f)} for k, f in FAELLE.items()}}


if __name__ == "__main__":
    aus = rechnen()
    (ROOT / "app/src/data/entnahme.json").write_text(json.dumps(aus, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(aus["pruef"], ensure_ascii=False, indent=1))
