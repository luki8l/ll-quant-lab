"""Nr. 34 Ratsche: Dybvig (1999) auf echten Verläufen seit 1926. Regeln in REGELN.md, Nr. 34.

Liest die Monatsrenditen aus app/src/data/studien/krisen.json (frei nutzbare Reihen, siehe Krisen-Simulator).
Alle Starts werden zugleich gerechnet, ein Start je Spalte."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from lab.fallstudie import FAMILIE, nr

ROOT = Path(__file__).resolve().parents[2]
R, R_STERN, K = 0.035, 0.015, 1.0
JAHRE, SATZ, VERGLEICH = 40, 0.025, (0.015, 0.035)
KLASSIK = {"satz": 0.045, "monate": 60, "mix": (0.5, 0.5)}
SAETZE = [x / 1000 for x in range(10, 36)]  # 1,0 bis 3,5 % für die Familie
TEIL4 = 0.019


def monat(start: str, i: int) -> str:
    t = nr(start) + i
    return f"{t // 12}-{t % 12 + 1:02d}"


def ratsche(a: np.ndarray, s: np.ndarray, p: np.ndarray, starts: np.ndarray, monate: int, satz: float, kosten: float = 0.0) -> dict:
    """Dybvigs Regel für alle Starts zugleich. a: Aktien, s: sicherer Teil, p: Preise (Monatsrenditen).

    Jeden Monat: Ausgabe mit den Preisen, Ratsche auf r* mal Depot, ein Zwölftel entnehmen, geschützt ist Jahresausgabe durch r,
    das Kissen liegt mal K in Aktien, dann Renditen und Kosten. Gekürzt wird nie.
    Gibt Monat des Aufbrauchens (-1 = nie), Ausgaben in Kaufkraft je Monat, Depot je Monatsende, Monate unter dem Schutz,
    mittleren Aktienanteil und Endwert in Kaufkraft zurück."""
    n, k = monate, len(starts)
    w, preis, S = np.full(k, 100.0), np.ones(k), np.full(k, 100.0 * satz)  # S: Jahresausgabe in Kaufkraft vom Start
    ok, weg = np.ones(k, bool), np.full(k, -1)
    real, depot, unter, anteil, leben = np.zeros((n, k)), np.zeros((n, k)), np.zeros(k), np.zeros(k), np.zeros(k)
    for t in range(n):
        i = starts + t
        S = np.where(ok & (S * preis < R_STERN * w), R_STERN * w / preis, S)
        jahr = S * preis
        neu = ok & (w < jahr / 12 - 1e-9)
        weg[neu], ok = t, ok & ~neu
        rest = np.where(ok, w - jahr / 12, 0.0)
        geschuetzt = jahr / R
        aktien = np.minimum(K * np.maximum(rest - geschuetzt, 0.0), np.maximum(rest, 0.0))
        leben += ok
        unter += ok & (rest < geschuetzt)
        anteil += np.where(ok & (rest > 0), aktien / np.where(rest > 0, rest, 1.0), 0.0)
        w = np.where(ok, (aktien * (1 + a[i]) + (rest - aktien) * (1 + s[i])) * (1 - kosten / 12), 0.0)
        real[t] = np.where(ok, S / 12, 0.0)
        depot[t] = w
        preis = preis * (1 + p[i])
    return {"weg": weg, "real": real, "depot": depot, "unter": unter, "anteil": anteil, "leben": leben, "ende": w / preis}


def gepoolt(e: dict, name: str) -> float:
    """Über alle Starts und alle Monate, in denen noch Geld da ist."""
    return float(e[name].sum() / e["leben"].sum())


def klassisch(m: np.ndarray, p: np.ndarray, starts: np.ndarray, monate: int) -> dict:
    """Klassische Regel aus dem Paper: 4,5 % vom Mittel der letzten 60 Monatsendstände, alle zwölf Monate neu gesetzt."""
    n, k, satz, fenster = monate, len(starts), KLASSIK["satz"], KLASSIK["monate"]
    w, preis, jahr = np.full(k, 100.0), np.ones(k), np.full(k, 100.0 * satz)
    stand = [np.full(k, 100.0)]  # Startwert zählt am Anfang mit
    real = np.zeros((n, k))
    for t in range(n):
        if t and t % 12 == 0:
            jahr = satz * np.mean(np.array(stand[-fenster:]), axis=0)
        w = np.maximum(w - jahr / 12, 0.0) * (1 + m[starts + t])
        real[t] = jahr / 12 / preis
        preis = preis * (1 + p[starts + t])
        stand.append(w)
    return {"real": real, "ende": w / preis}


def jahre(real: np.ndarray) -> np.ndarray:
    """Ausgaben in Kaufkraft je Jahr (Summe der zwölf Monate), Jahre x Starts."""
    return real.reshape(-1, 12, real.shape[1]).sum(axis=1)


def krisen(a: np.ndarray, s: np.ndarray, p: np.ndarray, d: dict, satz: float, kosten: float) -> dict[str, float]:
    """Tiefster Depotauszug in den ersten fünf Jahren jeder Krise, 100 am Start und mitgezählt, wie in der Fallstudie."""
    aus, start = {}, nr(d["start"])
    for name, ym in d["krisen"].items():
        i0 = nr(ym) - start + 1
        n = min(FAMILIE["krisenmonate"], len(p) - i0)
        e = ratsche(a, s, p, np.array([i0]), n, satz, kosten)
        aus[name] = float(min(100.0, e["depot"][:, 0].min()))
    return aus


def familie(r: dict, d: dict) -> dict:
    a, p = np.asarray(r["aktien"], float), np.asarray(r["preise"], float)
    f, aus = FAMILIE, {}
    starts = np.arange(len(p) - f["jahre"] * 12 + 1)
    for name in ("cash", "staat"):
        s = np.asarray(r[name], float)
        zeilen = []
        for satz in SAETZE:
            e = ratsche(a, s, p, starts, f["jahre"] * 12, satz, f["kosten"])
            kr = krisen(a, s, p, d, satz, f["kosten"])
            tief = min(kr.values())
            zeilen.append({"satz": satz, "reicht": float((e["weg"] < 0).mean()), "erhalten": float((e["ende"] >= 100).mean()), "krisen": {k: round(v, 2) for k, v in kr.items()},
                           "krisentief": tief, "ziel1": bool((e["weg"] < 0).all()), "ziel2": bool(tief >= f["grenze"] * 100),
                           "anteil": gepoolt(e, "anteil"), "ausgabe_ende": float(np.mean(jahre(e["real"])[-1] / jahre(e["real"])[0]))})
        beide = [z for z in zeilen if z["ziel1"] and z["ziel2"]]
        aus[name] = {"saetze": zeilen, "hoechster": max(z["satz"] for z in beide) if beide else None,
                     "bei_3": next(z for z in zeilen if abs(z["satz"] - f["satz"]) < 1e-9)}
    h = aus["cash"]["hoechster"]
    return {**aus, "teil4": TEIL4, "antwort": bool(h is not None and h > TEIL4 + 1e-9)}


def rechnen() -> dict:
    d = json.loads((ROOT / "app/src/data/studien/krisen.json").read_text())
    r = d["renditen"]
    a, c, st, p = (np.asarray(r[x], float) for x in ("aktien", "cash", "staat", "preise"))
    n = JAHRE * 12
    starts = np.arange(len(p) - n + 1)
    haupt = ratsche(a, c, p, starts, n, SATZ)
    klass = klassisch(KLASSIK["mix"][0] * a + KLASSIK["mix"][1] * st, p, starts, n)
    jr, jk = jahre(haupt["real"]), jahre(klass["real"])
    reicht = float((haupt["weg"] < 0).mean())
    weniger = float((jr.sum(axis=0) < jk.sum(axis=0)).mean())
    fall = jk.min(axis=0) / jk[0]
    vergleich = {}
    for name, satz, sicher in [("start_1_5", VERGLEICH[0], c), ("start_3_5", VERGLEICH[1], c), ("staat", SATZ, st)]:
        e = ratsche(a, sicher, p, starts, n, satz)
        je = jahre(e["real"])
        vergleich[name] = {"satz": satz, "reicht": float((e["weg"] < 0).mean()), "weniger": float((je.sum(axis=0) < jk.sum(axis=0)).mean()),
                           "ausgabe_ende": float(np.mean(je[-1] / je[0])), "unter": gepoolt(e, "unter"), "anteil": gepoolt(e, "anteil")}
    # Nachtrag: Starts im Jahr 1950, 40 Jahre bis 1990, etwa der Zeitraum der Bilder im Paper. Ändert kein Urteil.
    o = (int(d["start"][:4]), 1950)
    i50 = (o[1] - o[0]) * 12
    sel = slice(i50, i50 + 12)
    original = {"starts": "1950", "reicht": float((haupt["weg"][sel] < 0).mean()), "unter": float(haupt["unter"][sel].sum() / haupt["leben"][sel].sum()),
                "ausgabe_ende_min": float((jr[-1, sel] / jr[0, sel]).min()), "ausgabe_ende_max": float((jr[-1, sel] / jr[0, sel]).max()),
                "klassisch_tief": float((jk[:, sel].min(axis=0) / jk[0, sel]).max()), "summe_verhaeltnis": float(np.median(jr[:, sel].sum(axis=0) / jk[:, sel].sum(axis=0)))}
    real = lambda x, i, j: float(np.prod(1 + x[i:j]) ** (12 / (j - i)) / np.prod(1 + p[i:j]) ** (12 / (j - i)) - 1)  # noqa: E731
    cash_real = {"alles": real(c, 0, len(p)), "1950_1989": real(c, i50, i50 + 480), "1940_1951": real(c, 168, 312)}
    schlimm = int(np.argmin(np.where(haupt["weg"] < 0, n, haupt["weg"])))
    kennzahlen = {
        "starts": len(starts), "jahre": JAHRE, "satz": SATZ, "r": R, "r_stern": R_STERN, "k": K,
        "reicht": reicht, "weniger": weniger, "aufgebraucht": int((haupt["weg"] >= 0).sum()),
        "frueheste_pleite": int(haupt["weg"][schlimm]) if haupt["weg"][schlimm] >= 0 else None, "frueheste_pleite_start": monat(d["start"], schlimm) if haupt["weg"][schlimm] >= 0 else None,
        "ausgabe_ende_ratsche": float(np.mean(jr[-1] / jr[0])), "ausgabe_ende_klassisch": float(np.mean(jk[-1] / jk[0])),
        "ausgabe_ende_ueberlebende": float(np.mean((jr[-1] / jr[0])[haupt["weg"] < 0])), "summe_verhaeltnis": float(np.median(jr.sum(axis=0) / jk.sum(axis=0))),
        "summe_ratsche": float(np.median(jr.sum(axis=0))), "summe_klassisch": float(np.median(jk.sum(axis=0))),
        "klassisch_minus10": float((fall < 0.90).mean()), "klassisch_minus25": float((fall < 0.75).mean()), "klassisch_tief": float(fall.min()),
        "unter": gepoolt(haupt, "unter"), "unter_je": float((haupt["unter"] > 0).mean()), "anteil": gepoolt(haupt, "anteil"),
        "erhalten_ratsche": float((haupt["ende"] >= 100).mean()), "erhalten_klassisch": float((klass["ende"] >= 100).mean()),
        "vergleich": vergleich, "original": original, "cash_real": cash_real, "erster_start": monat(d["start"], 0), "letzter_start": monat(d["start"], len(starts) - 1),
    }
    urteil = ("haelt" if weniger <= 0.5 else "teils") if reicht >= 0.99 else ("teils" if reicht >= 0.95 else "kippt")
    jan = lambda j: (j - int(d["start"][:4])) * 12  # noqa: E731
    pfade = {str(j): {"ratsche": [round(float(x), 3) for x in jr[:, jan(j)]], "klassisch": [round(float(x), 3) for x in jk[:, jan(j)]]}
             for j in (1929, 1937, 1966, 1973) if jan(j) < len(starts)}
    return {
        "urteil": urteil, "von": kennzahlen["erster_start"], "bis": kennzahlen["letzter_start"],
        "kriterien": [
            {"text": "Geld reicht mit Ratsche und 2,5 % Anfang 40 Jahre in mindestens 99 % der Starts", "wert": reicht, "grenze": 0.99, "erfuellt": reicht >= 0.99},
            {"text": "Ratsche gibt in höchstens der Hälfte der Starts insgesamt weniger aus als die klassische Regel", "wert": weniger, "grenze": 0.5, "erfuellt": weniger <= 0.5},
        ],
        "kennzahlen": kennzahlen,
        "bild": {"start": d["start"], "pfade": pfade, "summe_ratsche": [round(float(x), 1) for x in jr.sum(axis=0)], "summe_klassisch": [round(float(x), 1) for x in jk.sum(axis=0)]},
        "familie": familie(r, d),
        "hinweise": ["Cash bringt in den Daten vor 1934 keine Zinsen.", "Der sichere Teil ist nicht real sicher: Cash und Staatsanleihen verlieren bei Inflation."],
    }
