"""Bilanz über die Studien: Wie viel vom Vorteil aus dem Paper bleibt in unserem Test? Schreibt app/src/data/bilanz.json.

Die Zahl aus dem Paper steht hier fest im Code, mit Quelle in REGELN.md. Unsere Zahl kommt immer aus dem Ergebnis der Studie.
Beides vor Kosten, gemessen so wie im Paper (Sharpe Ratio oder mittlerer Gewinn)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORT = ROOT / "app/src/data/studien"


def hol(d: dict, pfad: str) -> float:
    for k in pfad.split("."):
        d = d[k]
    return float(d)


# id, Kurzname, Zahl im Paper, Einheit, wie das Paper misst, Pfad zu unserer Zahl vor Kosten, Faktor, Pfad zu unserem Gewinn nach Kosten pro Jahr
EINTRAEGE = [
    ("chartbild", "KI liest Charts", 7.2, "Sharpe", "Sharpe Ratio, gleich gewichtet", "bild.signale.ki.sharpe", 1, "bild.signale.ki.netto"),
    ("schlussdruck", "Gamma am Schluss", 1.73, "Sharpe", "Sharpe Ratio, im Paper mit Index-Futures", "kennzahlen.brutto.sharpe", 1, "kennzahlen.haupt.pro_jahr"),
    ("endspurt", "Verlierer drehen", 3.55, "bp am Tag", "Gewinn, nach Größe gewichtet", "kennzahlen.brutto.pro_jahr", 1e4 / 252, "kennzahlen.pruefung.pro_jahr"),
    ("auktionen", "Anleihe-Auktionen", 1.08, "Sharpe", "Sharpe Ratio, im Paper 1980 bis 2008", "kennzahlen.varianten.vor_kosten.sharpe", 1, "kennzahlen.haupt.pro_jahr"),
    ("waehrung", "Währungs-Carry", .78, "Sharpe", "Sharpe Ratio, im Paper 1976 bis 2013", "kennzahlen.vor_kosten.sharpe", 1, "kennzahlen.haupt.pro_jahr"),
    ("eindeckung", "Eindeckungstage", .79, "% im Monat", "Gewinn ohne die kleinsten 20 % der Firmen", "kennzahlen.vor_kosten.pro_monat", 100, "kennzahlen.haupt.pro_jahr"),
    ("leerfluss", "Leerverkaufsfluss", 2.2, "bp am Tag", "Gewinn bei großen Firmen, im Paper gegen drei Faktoren", "kennzahlen.vor_kosten.pro_tag_bp", 1, "kennzahlen.haupt.pro_jahr"),
    ("insider", "Insider-Käufe", .82, "% im Monat", "Gewinn nach Börsenwert, im Paper gegen fünf Faktoren", "kennzahlen.vor_kosten.pro_monat", 100, "kennzahlen.haupt.pro_jahr"),
]


def rechnen() -> dict:
    zeilen = []
    for i, name, paper, einheit, wie, pfad, faktor, netto in EINTRAEGE:
        p = ORT / f"{i}.json"
        if not p.exists():
            continue
        d = json.loads(p.read_text())
        wir = hol(d, pfad) * faktor
        zeilen.append({"id": i, "name": name, "paper": paper, "wir": round(wir, 4), "einheit": einheit, "wie": wie, "rest": round(max(wir, 0) / paper, 4), "netto": round(hol(d, netto), 5), "urteil": d["urteil"]})
    v = json.loads((ORT / "verfall.json").read_text())
    rest = sorted(z["rest"] for z in zeilen)
    mitte = rest[len(rest) // 2] if len(rest) % 2 else (rest[len(rest) // 2 - 1] + rest[len(rest) // 2]) / 2
    return {"zeilen": zeilen, "median_rest": round(mitte, 4), "nach_kosten_plus": sum(z["netto"] > 0 for z in zeilen), "verfall_rest": round(1 - float(v["kriterien"][0]["wert"]), 4), "verfall_signale": int(v["kennzahlen"]["signale"])}


if __name__ == "__main__":
    aus = rechnen()
    (ROOT / "app/src/data/bilanz.json").write_text(json.dumps(aus, ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(aus, ensure_ascii=False, indent=1))
