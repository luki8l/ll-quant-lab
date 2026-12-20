"""Zielzonen der 20 Aktien: jede Woche rechnen, einfrieren, alte Zonen nachkontrollieren. Läuft nur auf GitHub (`zonen.yml`).

Rechenkerne: lab/zone.py (Wochen und Monate) und lab/langfrist.py (zehn Jahre). Der Ordner `zonen/` wächst nur, nichts darin wird geändert.
Im Repo stehen nur Abstände in Prozent, keine Kurse.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import langfrist, technik_zonen
from . import zone as z
from .data import ROOT
from .studien import werkzeug as w
from .studien import zone as studie

SPRUNG = .65  # so große Log-Sprünge in den letzten fünf Tagen sehen eher nach vergessenem Aktiensplit aus
BESTAETIGT: set[str] = set()  # von Hand geprüfte echte Sprünge, Form "NVDA 2026-11-23"
ORDNER, APP = ROOT / "zonen", ROOT / "app/src/data"


def pruefe(d: z.Daten) -> None:
    """Lieber keine neuen Zonen als falsche: Jede Aktie braucht den letzten Handelstag."""
    fehlt = [t for i, t in enumerate(d.namen) if i >= d.n_test and not np.isfinite(d.kurs[-1, i])]
    if fehlt:
        raise RuntimeError(f"Kein Kurs am {d.tage[-1].date()} bei {', '.join(fehlt)}")
    r = np.diff(np.log(d.kurs[-6:]), axis=0)
    wild = [f"{d.namen[i]} {d.tage[len(d.tage) - len(r) + t].date()}" for t, i in zip(*np.nonzero(np.abs(np.nan_to_num(r)) > SPRUNG)) if i >= d.n_test]
    if offen := [x for x in wild if x not in BESTAETIGT]:
        raise RuntimeError(f"Riesensprung, erst prüfen und dann in BESTAETIGT eintragen: {', '.join(offen)}")


def einfrieren(stand: str, kurz: dict, lang: dict, ordner: Path = ORDNER) -> bool:
    """Legt die Zonen dieses Standes ab, wenn es ihn noch nicht gibt. Vorhandene Dateien bleiben, wie sie sind."""
    p = ordner / f"{stand}.json"
    if p.exists():
        return False
    ordner.mkdir(exist_ok=True)
    daten = {"stand": stand, "methode": {"kurz": "Zone 1.0", "lang": "Langfrist 1.1"},
             "kurz": {t: {"zone": x["zone"], "taschenrechner": x["taschenrechner"]} for t, x in kurz.items()},
             "lang": {t: {"zone": x["zone"]} | ({"chance": x["chance"], "rendite": x["rendite"][2], "umsatz_jahr1": x["umsatz_jahr1"], "rang": x["rang"]} if x["zone"] else {}) for t, x in lang.items()}}
    p.write_text(json.dumps(w.rund(daten), ensure_ascii=False, indent=1) + "\n")
    return True


def kontrolle(d: z.Daten, ordner: Path = ORDNER) -> dict:
    """Wie oft lag der Kurs am Ende wirklich in der eingefrorenen Zone? Gezählt werden nur abgelaufene Fenster."""
    tage, lp = {str(t.date()): i for i, t in enumerate(d.tage)}, np.log(d.kurs)
    aus = {str(n): {"faellig": 0, "zone": 0, "taschenrechner": 0} for n in z.HORIZONTE}
    for p in sorted(ordner.glob("*.json")):
        f = json.loads(p.read_text())
        t = tage.get(f["stand"])
        for ticker, x in f["kurz"].items() if t is not None else ():
            if ticker not in d.namen[d.n_test:]:
                continue
            i = d.namen.index(ticker, d.n_test)
            for n in z.HORIZONTE:
                if t + n >= len(d.tage) or not np.isfinite(r := np.expm1(lp[t + n, i] - lp[t, i])):
                    continue
                aus[str(n)]["faellig"] += 1
                for weg in ("zone", "taschenrechner"):
                    u, o = x[weg][str(n)]
                    aus[str(n)][weg] += int(u <= r <= o)
    return aus


def main() -> None:
    d, _ = studie.laden()
    pruefe(d)
    e = z.rechnen(d, eigene=(21,))
    heute = studie.heute(e, studie.paper(e)["faktor"]["gemeinsam"])
    langfrist.main()
    lang = json.loads((APP / "langfrist.json").read_text())["firmen"]
    kurz = {t: x | {k: {n: np.asarray(v).tolist() for n, v in x[k].items()} for k in ("zone", "taschenrechner")} for t, x in heute["aktien"].items()}
    neu = einfrieren(heute["stand"], kurz, lang)
    aktien = {t: x["zone"] | {k: x[k] for k in ("schwankung", "gruppe", "quartal", "quartal_faktor")} for t, x in kurz.items()}
    kt, lt = (json.loads((APP / f"studien/{n}.json").read_text()) for n in ("zone", "langfrist"))
    test = {"treffer": {n: v["zone"] for n, v in kt["bild"]["treffer"].items()}, "quartalswoche": kt["bild"]["quartal"]["mit"]["zone"], "umsatz": [v["umsatz"]["im_band"] for v in lt["bild"]["treffer"].values()]}
    aus = {"stand": heute["stand"], "test": test, "zins": float(w.yahoo("^IRX", False)["Close"].iloc[-1]) / 100, "aktien": aktien,
           "kontrolle": kontrolle(d), "seit": min(p.stem for p in ORDNER.glob("*.json"))}
    (APP / "zonen.json").write_text(json.dumps(w.rund(aus), ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(w.rund(aus), ensure_ascii=False), "neu eingefroren" if neu else "schon vorhanden")
    technik_zonen.lauf(d)


if __name__ == "__main__":
    main()
