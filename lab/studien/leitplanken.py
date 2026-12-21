"""Nr. 32 Leitplanken: Guyton und Klinger (2006) auf echten Verläufen seit 1926. Regeln in REGELN.md, Nr. 32.

Liest die Monatsrenditen aus app/src/data/studien/krisen.json (frei nutzbare Reihen, siehe Krisen-Simulator)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

np.seterr(divide="ignore", invalid="ignore")  # ein aufgebrauchtes Depot steht auf null, die Quote zählt dort nicht

ROOT = Path(__file__).resolve().parents[2]
ANLAGEN = ("aktien", "staat", "gold", "rohstoffe", "cash")
MIX_PAPER = [65, 35, 0, 0, 0]
SATZ, JAHRE = 0.052, 40
FAMILIE = {"satz": 0.03, "kosten": 0.006, "jahre": 50, "grenze": 70.0, "boden": 0.75, "fenster": 60}
KANDIDATEN = [("Nur Aktien", [100, 0, 0, 0, 0]), ("80/20", [80, 20, 0, 0, 0]), ("60/40", [60, 40, 0, 0, 0]),
              ("40/60", [40, 60, 0, 0, 0]), ("Vier Viertel", [25, 25, 25, 0, 25]), ("Familienmix", [50, 30, 10, 0, 10])]


def laden() -> dict:
    return json.loads((ROOT / "app/src/data/studien/krisen.json").read_text())


def mischen(r: dict, mix: list[float]) -> np.ndarray:
    s = sum(mix) or 1.0
    return sum(np.asarray(r[a], dtype=float) * (w / s) for a, w in zip(ANLAGEN, mix))


def lauf(m: np.ndarray, p: np.ndarray, starts: np.ndarray, jahre: int, satz: float, kosten: float = 0.0, regeln: bool = True, fenster: int = 0, pfad: bool = False, monate: int | None = None) -> dict:
    """Alle Starts zugleich. 100 am Start, Jahresbetrag satz*100, monatlich ein Zwölftel am Monatsanfang.

    regeln=True: die vier Regeln aus REGELN.md Nr. 32 am Anfang jedes Jahres ab dem zweiten.
    regeln=False: fester Betrag, einmal im Jahr voll mit den Preisen angepasst.
    Gibt Monat des Aufbrauchens (-1 = nie), Endwert in Kaufkraft, kleinstes Jahreseinkommen in Kaufkraft im Verhältnis zum ersten Jahr,
    den tiefsten Depotstand am Monatsende in den ersten `fenster` Monaten und auf Wunsch das Einkommen je Jahr zurück.
    monate: früher aufhören, etwa für die ersten fünf Jahre einer Krise. Die Restjahre für den Kapitalschutz zählen weiter von `jahre`."""
    k = len(starts)
    V, W = np.full(k, 100.0), np.full(k, 100.0 * satz)
    preis, preis_jahr, rend12 = np.ones(k), np.ones(k), np.ones(k)
    weg, tief, tiefstand = np.full(k, -1), np.ones(k), np.full(k, 100.0)
    aktiv = np.ones(k, dtype=bool)
    einkommen = [np.ones(k)]
    W0 = 100.0 * satz
    for t in range(jahre * 12 if monate is None else monate):
        if t and t % 12 == 0:
            infl = preis / preis_jahr - 1
            if regeln:
                infl = np.minimum(infl, 0.06)
                kand = W * (1 + infl)
                kand = np.where((rend12 < 1) & (kand / V > satz), W, kand)
                rest = jahre - t // 12
                schutz = (rest > 15) & (kand / V > 1.2 * satz)
                wohl = ~schutz & (kand / V < 0.8 * satz)
                W = np.where(aktiv, np.where(schutz, W * 0.9, np.where(wohl, kand * 1.1, kand)), W)
            else:
                W = np.where(aktiv, W * (1 + infl), W)
            preis_jahr, rend12 = preis.copy(), np.ones(k)
            real = np.where(aktiv, W / preis / W0, 0.0)
            tief = np.minimum(tief, real)
            if pfad:
                einkommen.append(real)
        a = W / 12
        neu_weg = aktiv & (V < a - 1e-9)
        weg = np.where(neu_weg, t, weg)
        tief = np.where(neu_weg, 0.0, tief)
        aktiv &= ~neu_weg
        r = m[starts + t]
        V = np.where(aktiv, (V - a) * (1 + r) * (1 - kosten / 12), 0.0)
        rend12 *= 1 + r
        preis *= 1 + p[starts + t]
        if t < fenster:
            tiefstand = np.minimum(tiefstand, V)
    aus = {"weg": weg, "ende": np.where(aktiv, V / preis, 0.0), "tief": tief, "tiefstand": tiefstand}
    if pfad:
        aus["einkommen"] = np.array(einkommen)
    return aus


def nr(ym: str) -> int:
    return int(ym[:4]) * 12 + int(ym[5:7]) - 1


def monat(start: str, i: int) -> str:
    t = nr(start) + i
    return f"{t // 12}-{t % 12 + 1:02d}"


def urteilen(reicht: float, kuerzung: float) -> str:
    if reicht >= 0.99:
        return "haelt" if kuerzung <= 0.10 else "teils"
    return "teils" if reicht >= 0.95 else "kippt"


def hoechster(m: np.ndarray, p: np.ndarray, starts: np.ndarray, quote: float) -> float:
    """Größter Anfangssatz von 1 bis 10 % in Schritten von 0,1 Prozentpunkten, bei dem das Geld mit Regeln in mindestens `quote` der Starts reicht."""
    best = 0.0
    for z in range(10, 101):
        x = lauf(m, p, starts, JAHRE, z / 1000)
        if (x["weg"] < 0).mean() >= quote:
            best = z / 1000
    return best


def familie(r: dict, d: dict) -> dict:
    f, p, n0 = FAMILIE, np.asarray(r["preise"], dtype=float), nr(d["start"])
    starts = np.arange(len(p) - f["jahre"] * 12 + 1)
    aus = []
    for name, mix in KANDIDATEN:
        m = mischen(r, mix)
        x = lauf(m, p, starts, f["jahre"], f["satz"], f["kosten"])
        kr = {}
        for k, ym in d["krisen"].items():
            i0 = nr(ym) - n0 + 1
            fenster = min(f["fenster"], len(p) - i0)
            y = lauf(m, p, np.array([i0]), f["jahre"], f["satz"], f["kosten"], fenster=fenster, monate=fenster)
            kr[k] = float(y["tiefstand"][0])
        schlimm = min(kr, key=kr.get)
        reicht, tief, erhalten = float((x["weg"] < 0).mean()), float(x["tief"].min()), float((x["ende"] >= 100).mean())
        aus.append({"name": name, "mix": mix, "reicht": reicht, "tief": tief, "erhalten": erhalten, "krisen": kr, "schlimmste_krise": schlimm, "krisentief": kr[schlimm],
                    "ziel1": reicht == 1.0, "ziel2": all(v >= f["grenze"] for v in kr.values()), "ziel4": tief >= f["boden"]})
    welche = [x["name"] for x in aus if x["ziel1"] and x["ziel2"] and x["ziel4"]]
    return {**f, "kandidaten": aus, "antwort": bool(welche), "welche": welche}


def rechnen() -> dict:
    d = laden()
    r = d["renditen"]
    p, m = np.asarray(r["preise"], dtype=float), mischen(r, MIX_PAPER)
    starts = np.arange(len(p) - JAHRE * 12 + 1)
    gk = lauf(m, p, starts, JAHRE, SATZ, pfad=True)
    fest = lauf(m, p, starts, JAHRE, SATZ, regeln=False)
    reicht, kuerzung = float((gk["weg"] < 0).mean()), float((gk["tief"] < 0.75).mean())
    schlimm = int(np.argmin(gk["tief"]))
    jan = lambda j: (j - int(d["start"][:4])) * 12  # noqa: E731
    pfade = {str(j): [round(float(v), 4) for v in gk["einkommen"][:, jan(j)]] for j in (1929, 1937, 1966, 1973) if jan(j) < len(starts)}
    kennzahlen = {
        "starts": len(starts), "satz": SATZ, "jahre": JAHRE, "mix": MIX_PAPER,
        "reicht": reicht, "reicht_fest": float((fest["weg"] < 0).mean()), "kuerzung25": kuerzung,
        "kuerzung40": float((gk["tief"] < 0.60).mean()), "tief_min": float(gk["tief"].min()), "tief_min_start": monat(d["start"], schlimm),
        "tief_median": float(np.median(gk["tief"])), "erhalten": float((gk["ende"] >= 100).mean()), "erhalten_fest": float((fest["ende"] >= 100).mean()),
        "hoechster99": hoechster(m, p, starts, 0.99), "hoechster95": hoechster(m, p, starts, 0.95),
        "erster_start": monat(d["start"], 0), "letzter_start": monat(d["start"], len(starts) - 1),
    }
    return {
        "urteil": urteilen(reicht, kuerzung), "von": kennzahlen["erster_start"], "bis": kennzahlen["letzter_start"],
        "kriterien": [
            {"text": "Geld reicht mit 5,2 % 40 Jahre in mindestens 99 % der Starts", "wert": reicht, "grenze": 0.99, "erfuellt": reicht >= 0.99},
            {"text": "Einkommen fällt in höchstens 10 % der Starts mehr als 25 %", "wert": kuerzung, "grenze": 0.10, "erfuellt": kuerzung <= 0.10},
        ],
        "kennzahlen": kennzahlen,
        "bild": {"tief_je_start": [round(float(v), 3) for v in gk["tief"]], "start": d["start"], "pfade": pfade},
        "familie": familie(r, d),
    }
