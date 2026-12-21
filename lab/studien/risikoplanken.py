"""Nr. 33 Risiko-Leitplanken: Leitplanken nach der Erfolgswahrscheinlichkeit des Plans. Regeln in REGELN.md, Nr. 33.

Erfolgswahrscheinlichkeit P(w, h): 10.000 Verläufe aus numpy.random.default_rng(33), eine Matrix (10.000 x 50) aus
Standardnormalzahlen, Jahresrendite in Kaufkraft = exp(mu + sigma * z). Dieselbe Matrix für alle Mixe. Eine Entnahme w
reicht h Jahre, wenn das Depot vor jeder der h Entnahmen mindestens w ist (Depot 1 am Start).
Der heutige Satz liegt meist zwischen zwei Gitterpunkten. Wir nehmen den nächsthöheren Gitterpunkt, also die vorsichtigere Wahrscheinlichkeit."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

np.seterr(divide="ignore", invalid="ignore")  # ein aufgebrauchtes Depot steht auf null

ROOT = Path(__file__).resolve().parents[2]
ANLAGEN = ("aktien", "staat", "gold", "rohstoffe", "cash")
GITTER = np.round(np.arange(0, 0.20001, 0.0005), 6)
MIX_PAPER, JAHRE = [65, 35, 0, 0, 0], 40
FAMILIE = {"satz": 0.03, "kosten": 0.006, "jahre": 50, "grenze": 70.0, "boden": 0.75, "fenster": 60}
KANDIDATEN = [("Nur Aktien", [100, 0, 0, 0, 0]), ("80/20", [80, 20, 0, 0, 0]), ("60/40", [60, 40, 0, 0, 0]),
              ("40/60", [40, 60, 0, 0, 0]), ("Vier Viertel", [25, 25, 25, 0, 25]), ("Familienmix", [50, 30, 10, 0, 10])]
_Z = np.random.default_rng(33).standard_normal((10_000, 50))


def mischen(r: dict, mix: list[float]) -> np.ndarray:
    s = sum(mix) or 1.0
    return sum(np.asarray(r[a], dtype=float) * (w / s) for a, w in zip(ANLAGEN, mix))


def kennzahlen(m: np.ndarray, p: np.ndarray, kosten: float = 0.0, weniger: float = 0.0) -> tuple[float, float]:
    """Mittel und Schwankung der logarithmierten Jahresrendite in Kaufkraft, aus allen Monaten, Kosten und Abschlag abgezogen."""
    x = np.log((1 + m) / (1 + p))
    return float(12 * x.mean() + np.log(1 - kosten) - weniger), float(np.sqrt(12) * x.std(ddof=1))


def tabelle(mu: float, sigma: float, jahre: int = 50, z: np.ndarray | None = None) -> np.ndarray:
    """P[i, h]: Anteil der Verläufe, in denen GITTER[i] h Jahre reicht."""
    z = _Z if z is None else z
    wachs = np.exp(mu + sigma * z[:, :jahre])
    w = GITTER[:, None]
    V = np.ones((len(GITTER), z.shape[0]))
    erster = np.full(V.shape, jahre)
    for t in range(jahre):
        neu = (V < w - 1e-12) & (erster == jahre)
        erster = np.where(neu, t, erster)
        V = np.maximum(V - w, 0) * wachs[:, t]
    return np.stack([(erster >= h).mean(axis=1) for h in range(jahre + 1)], axis=1)


def satz_fuer(P: np.ndarray, h: int, ziel: float) -> float:
    ok = np.nonzero(P[:, h] >= ziel - 1e-12)[0]
    return float(GITTER[ok.max()]) if len(ok) else 0.0


def p_wert(P: np.ndarray, w: np.ndarray, h: int) -> np.ndarray:
    i = np.minimum(np.searchsorted(GITTER, w - 1e-12), len(GITTER) - 1)
    return np.where(w > GITTER[-1], 0.0, P[i, h])


def lauf(m: np.ndarray, p: np.ndarray, P: np.ndarray, starts: np.ndarray, jahre: int, satz: float, kosten: float = 0.0, fenster: int = 0, monate: int | None = None, pfad: bool = False) -> dict:
    """Alle Starts zugleich, 100 am Start, Jahresbetrag satz*100, monatlich ein Zwölftel am Monatsanfang."""
    k = len(starts)
    V, W = np.full(k, 100.0), np.full(k, 100.0 * satz)
    preis, preis_jahr = np.ones(k), np.ones(k)
    weg, tief, tiefstand = np.full(k, -1), np.ones(k), np.full(k, 100.0)
    hoch_n, kurz_n = np.zeros(k, dtype=int), np.zeros(k, dtype=int)
    aktiv, W0 = np.ones(k, dtype=bool), 100.0 * satz
    einkommen = [np.ones(k)]
    s80 = {h: satz_fuer(P, h, 0.80) for h in range(1, jahre + 1)}
    s45 = {h: satz_fuer(P, h, 0.45) for h in range(1, jahre + 1)}
    for t in range(jahre * 12 if monate is None else monate):
        if t and t % 12 == 0:
            W = np.where(aktiv, W * preis / preis_jahr, W)
            h = jahre - t // 12
            pw = p_wert(P, W / V, h)
            hoch, kurz = aktiv & (pw >= 1.0 - 1e-12), aktiv & (pw <= 0.25 + 1e-12)
            W = np.where(hoch, s80[h] * V, np.where(kurz, s45[h] * V, W))
            hoch_n += hoch
            kurz_n += kurz
            preis_jahr = preis.copy()
            real = np.where(aktiv, W / preis / W0, 0.0)
            tief = np.minimum(tief, real)
            if pfad:
                einkommen.append(real)
        a = W / 12
        neu = aktiv & (V < a - 1e-9)
        weg, tief = np.where(neu, t, weg), np.where(neu, 0.0, tief)
        aktiv &= ~neu
        V = np.where(aktiv, (V - a) * (1 + m[starts + t]) * (1 - kosten / 12), 0.0)
        preis *= 1 + p[starts + t]
        if t < fenster:
            tiefstand = np.minimum(tiefstand, V)
    aus = {"weg": weg, "ende": np.where(aktiv, V / preis, 0.0), "tief": tief, "tiefstand": tiefstand, "hoch": hoch_n, "kurz": kurz_n}
    if pfad:
        aus["einkommen"] = np.array(einkommen)
    return aus


def nr(ym: str) -> int:
    return int(ym[:4]) * 12 + int(ym[5:7]) - 1


def monat(start: str, i: int) -> str:
    t = nr(start) + i
    return f"{t // 12}-{t % 12 + 1:02d}"


def urteilen(reicht: float, kuerzung: float, kuerzung_gk: float) -> str:
    if reicht >= 0.99 and kuerzung <= 0.10:
        return "haelt"
    return "teils" if reicht >= 0.99 and kuerzung < kuerzung_gk else "kippt"


def paper(r: dict, d: dict, weniger: float) -> dict:
    p, m = np.asarray(r["preise"], dtype=float), mischen(r, MIX_PAPER)
    mu, sigma = kennzahlen(m, p, 0.0, weniger)
    P = tabelle(mu, sigma, JAHRE)
    satz = satz_fuer(P, JAHRE, 0.80)
    starts = np.arange(len(p) - JAHRE * 12 + 1)
    x = lauf(m, p, P, starts, JAHRE, satz, pfad=True)
    schlimm = int(np.argmin(x["tief"]))
    return {"mu": mu, "sigma": sigma, "satz": satz, "starts": len(starts), "reicht": float((x["weg"] < 0).mean()), "kuerzung25": float((x["tief"] < 0.75).mean()),
            "kuerzung40": float((x["tief"] < 0.60).mean()), "tief_min": float(x["tief"].min()), "tief_min_start": monat(d["start"], schlimm), "tief_median": float(np.median(x["tief"])),
            "erhalten": float((x["ende"] >= 100).mean()), "erhoehungen": float(x["hoch"].mean()), "kuerzungen": float(x["kurz"].mean()),
            "mit_kuerzung": float((x["kurz"] > 0).mean()), "kuerzung25_ohne_ende": float((x["einkommen"][: JAHRE - 3].min(axis=0) < 0.75).mean()), "_x": x}


def familie(r: dict, d: dict, weniger: float) -> dict:
    f, p, n0 = FAMILIE, np.asarray(r["preise"], dtype=float), nr(d["start"])
    starts = np.arange(len(p) - f["jahre"] * 12 + 1)
    aus = []
    for name, mix in KANDIDATEN:
        m = mischen(r, mix)
        P = tabelle(*kennzahlen(m, p, f["kosten"], weniger), f["jahre"])
        x = lauf(m, p, P, starts, f["jahre"], f["satz"], f["kosten"])
        kr = {}
        for k, ym in d["krisen"].items():
            i0 = nr(ym) - n0 + 1
            fenster = min(f["fenster"], len(p) - i0)
            kr[k] = float(lauf(m, p, P, np.array([i0]), f["jahre"], f["satz"], f["kosten"], fenster=fenster, monate=fenster)["tiefstand"][0])
        schlimm = min(kr, key=kr.get)
        reicht, tief, erhalten = float((x["weg"] < 0).mean()), float(x["tief"].min()), float((x["ende"] >= 100).mean())
        aus.append({"name": name, "mix": mix, "p_start": float(p_wert(P, np.array([f["satz"]]), f["jahre"])[0]), "reicht": reicht, "tief": tief, "erhalten": erhalten,
                    "krisen": kr, "schlimmste_krise": schlimm, "krisentief": kr[schlimm], "ziel1": reicht == 1.0, "ziel2": all(v >= f["grenze"] for v in kr.values()), "ziel4": tief >= f["boden"]})
    welche = [x["name"] for x in aus if x["ziel1"] and x["ziel2"] and x["ziel4"]]
    return {**f, "kandidaten": aus, "antwort": bool(welche), "welche": welche}


def rechnen() -> dict:
    d = json.loads((ROOT / "app/src/data/studien/krisen.json").read_text())
    r = d["renditen"]
    gk = json.loads((ROOT / "app/src/data/studien/leitplanken.json").read_text())["kennzahlen"]
    haupt, probe = paper(r, d, 0.0), paper(r, d, 0.01)
    x = haupt.pop("_x")
    probe.pop("_x")
    jan = lambda j: (j - int(d["start"][:4])) * 12  # noqa: E731
    pfade = {str(j): [round(float(v), 4) for v in x["einkommen"][:, jan(j)]] for j in (1929, 1937, 1966, 1973) if jan(j) < haupt["starts"]}
    k = {**haupt, "mix": MIX_PAPER, "jahre": JAHRE, "erster_start": monat(d["start"], 0), "letzter_start": monat(d["start"], haupt["starts"] - 1),
         "gegenprobe": probe, "gk": {s: gk[s] for s in ("reicht", "kuerzung25", "kuerzung40", "tief_min", "tief_min_start", "tief_median", "erhalten", "satz")}}
    return {
        "urteil": urteilen(k["reicht"], k["kuerzung25"], gk["kuerzung25"]), "von": k["erster_start"], "bis": k["letzter_start"],
        "kriterien": [
            {"text": "Geld reicht 40 Jahre in mindestens 99 % der Starts", "wert": k["reicht"], "grenze": 0.99, "erfuellt": k["reicht"] >= 0.99},
            {"text": "Einkommen fällt in höchstens 10 % der Starts mehr als 25 %", "wert": k["kuerzung25"], "grenze": 0.10, "erfuellt": k["kuerzung25"] <= 0.10},
            {"text": "Seltener mehr als 25 % gekürzt als mit Guyton und Klinger", "wert": k["kuerzung25"], "grenze": gk["kuerzung25"], "erfuellt": k["kuerzung25"] < gk["kuerzung25"]},
        ],
        "kennzahlen": k,
        "bild": {"tief_je_start": [round(float(v), 3) for v in x["tief"]], "start": d["start"], "pfade": pfade},
        "familie": familie(r, d, 0.0), "familie_gegenprobe": {"welche": familie(r, d, 0.01)["welche"]},
    }
