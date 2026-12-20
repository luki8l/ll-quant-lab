"""Vergleich der Gegenrechnung mit dem Lab-Code zu Studie 17 auf denselben Kursen. Erst nach der eigenen Rechnung geschrieben.

Der Lab-Code kommt unverändert aus dem Zweig studie/technik (zwei feste Stände) und liegt deshalb nicht noch einmal auf diesem Zweig.
"""
from __future__ import annotations

import inspect
import subprocess
import sys
import types

import numpy as np

import lab
import lab.studien
from lab import zone as z
from . import gegentechnik as g

ERSTER, LETZTER = "4cbf69d", "57304da"


def lab_code(stand: str):
    for pfad, name, eltern in (("lab/technik.py", "lab.technik", lab), ("lab/studien/technik.py", "lab.studien.technik", lab.studien)):
        m = types.ModuleType(name)
        sys.modules[name] = m
        exec(compile(subprocess.check_output(["git", "show", f"{stand}:{pfad}"], text=True), pfad, "exec"), m.__dict__)
        eltern.technik = m
    return sys.modules["lab.technik"], sys.modules["lab.studien.technik"]


def feste_bloecke(W: int, start: int, zuege: int = 10_000) -> np.ndarray:
    rng = np.random.default_rng(start)
    return ((rng.integers(0, W, (zuege, -(-W // 26), 1)) + np.arange(26)).reshape(zuege, -1)[:, :W]) % W


def zielwelle(seite: int, trend: int, n: int) -> str:
    haupt = (seite < 0) == (trend > 0)
    return {2: ("W2", "W3"), 3: ("", "W3"), 4: ("W4", "W5"), 5: ("", "W5"), 6: ("N5", "")}[n][0 if haupt else 1]


def gleichstaende(k, r: list[dict], akt: list[dict], f, faelle: list[tuple[int, int]]) -> dict:
    """Dieselben Fälle noch einmal, Log-Kurse in beiden Fassungen auf neun Stellen gerundet: Gleiche Kurse sind dann wirklich gleich."""
    quelle = inspect.getsource(g.wenden).replace("oben >= 0 and oben >= unten", "oben >= 0 and unten < 0")
    raum: dict = {}
    exec("from __future__ import annotations\n" + quelle, raum)
    alt, aus = g.wenden, {"faelle": len(faelle)}
    for name, stellen, fn in (("roh", 15, alt), ("gerundet", 9, alt), ("gerundet_tief_zuerst", 9, raum["wenden"])):
        g.wenden, n = fn, 0
        x = [{q: np.round(y[q], stellen) if q in "hlc" else y[q] for q in y} for y in r]
        a = [{q: np.round(y[q], stellen) if q in "HLC" else y[q] for q in y} for y in akt]
        for i, e in faelle:
            m, l = g.zonen(a[i], e), k.zonen(x[i]["h"], x[i]["l"], x[i]["c"], e)
            for v, w in (("elliott", "elliott"), ("halte", "halt")):
                for q, sn in ((-1, "kauf"), (1, "verkauf")):
                    A, B = m[v].get(sn), l[w].get(q)
                    n += (A is None) != (B is None) or (A is not None and abs(A[0] - B.abstand(l["c"])) > 1e-6)
        aus[name] = int(n)
    g.wenden = alt
    return aus


def vergleichen(d: z.Daten, seite: list[str]) -> dict:
    K = d.n_test
    k, s = lab_code(LETZTER)
    r, t = s.reihen(d), s.wochen(d.tage, s.STICHTAG)
    S, W = s.sammeln(r, t), len(t)
    f, zo = S["faelle"], S["zonen"]
    akt = [g.aktie(d, i) for i in range(len(d.namen))]
    aus: dict = {}

    # A. Zonen Zelle für Zelle
    vom_lab = {(v, q, int(i)): a for v, q, i, a in zip(zo.verfahren, zo.seite, zo.fall, zo.abstand)}
    anders, zahl, stellen = [], 0, set()
    for fall, (i, j, e) in enumerate(zip(f.aktie, f.woche, f.tag)):
        m = g.zonen(akt[i], int(e))
        for v, name in (("elliott", "elliott"), ("halte", "halt")):
            for q, sn in ((-1, "kauf"), (1, "verkauf")):
                a, b = m[v].get(sn), vom_lab.get((name, q, fall))
                zahl += a is not None or b is not None
                if (a is None) != (b is None) or (a is not None and abs(a[0] - b) > 1e-6):
                    stellen.add(fall)
                    anders.append(f"{d.namen[i]} {d.tage[t[j]].date()} {name} {sn}: eigene {None if a is None else round(a[0], 3)} Lab {None if b is None else round(b, 3)}")
    aus["zonen_gesamt"], aus["zonen_anders"], aus["beispiele"] = zahl, len(anders), anders[:25]
    aus["gleichstaende"] = gleichstaende(k, r, akt, f, sorted({(int(x.aktie), int(x.tag)) for x in f.sample(4000, random_state=1).itertuples()} | {(int(f.aktie[i]), int(f.tag[i])) for i in stellen}))
    test = zo[f.aktie.to_numpy()[zo.fall] < K]
    aus["lab_zonen"] = {f"{v}_{q}": int(((test.verfahren == v) & (test.seite == q)).sum()) for v in ("elliott", "halt") for q in (-1, 1)}

    # B. Ausgang nach der Berührung, Zielwellen
    rng = np.random.default_rng(1)
    teile, ungleich = {}, 0
    for v in ("elliott", "halt"):
        for q in (-1, 1):
            wahl = test[(test.verfahren == v) & (test.seite == q)].reset_index(drop=True)
            teile[v, q] = s.vergleich(S, wahl, W, rng) | {"wahl": wahl}
            weg = S["weg"][wahl.fall.to_numpy()].astype(float)
            HLC = g.seite_drehen({"H": weg[:, 0], "L": weg[:, 1], "C": weg[:, 2]}, "kauf" if q < 0 else "verkauf")
            tag, dreh = g.ausgang(*HLC, wahl.abstand.to_numpy())
            ungleich += int((tag != teile[v, q]["tag"]).sum() + ((dreh == 1) != teile[v, q]["dreh"]).sum())
            teile[v, q] |= {"eigen_tag": tag, "eigen_dreh": dreh}
    aus["ausgang_anders"] = ungleich
    wellen = {}
    for a in ("W2", "W3", "W4", "W5", "N5"):
        x = [(int((m := np.array([a == y for y in teile["elliott", q]["wahl"].art])).sum()), int((teile["elliott", q]["eigen_tag"][m] >= 0).sum()), float(np.nanmean(teile["elliott", q]["eigen_dreh"][m]))) for q in (-1, 1) if (teile["elliott", q]["wahl"].art == a).any()]
        wellen[a] = {"zonen": sum(y[0] for y in x), "beruehrt": sum(y[1] for y in x), "quote_mittel_der_seiten": float(np.mean([y[2] for y in x]))}
    aus["zielwellen"] = wellen

    # C. Blockart und Losziehen beim Intervall
    grenzen = {}
    for v in ("elliott", "halt"):
        paar = [teile[v, -1], teile[v, 1]]
        grenzen[v] = {"im_mittel_26": [[round(x["von"], 5), round(x["bis"], 5)] for x in (s.vorsprung(paar, s.w.bloecke(W, 26, 10_000, n)) for n in range(5))],
                      "fest_26": [[round(x["von"], 5), round(x["bis"], 5)] for x in (s.vorsprung(paar, feste_bloecke(W, n)) for n in range(5))]}
    aus["intervalle"] = grenzen

    # D. Blasen-Formel: Lab-Fassung und Drehung wirklich ab dem Schlusskurs
    vor, zug = s.wochen(d.tage, s.VORHER, "2018-05-31"), s.w.bloecke(W, 26, 10_000)
    alt_wert, alt_ausgang, merken = k.blasenwert, k.ausgang, []

    def gemerkt(faelle):
        for n, x in merken:
            if n == len(faelle):
                return x
        merken.append((len(faelle), alt_wert(faelle)))
        return merken[-1][1]

    def ab_schluss(w, abstand, seite, grenze=1.0):
        HLC = g.seite_drehen({"H": w[:, 0], "L": w[:, 1], "C": w[:, 2]}, "kauf" if seite < 0 else "verkauf")
        tag, dreh = g.ausgang(*HLC, np.zeros(len(w)), grenze, sofort=True)
        return tag, dreh > 0

    k.blasenwert = gemerkt
    blase = {}
    for name, fn in (("lab", alt_ausgang), ("ab_schlusskurs", ab_schluss)):
        k.ausgang = fn
        b, mit, roh = s.blasen(r, S, vor, W, K)
        blase[name] = {x["seite"]: {a: v for a, v in s.vorsprung([x], zug).items() if a != "besteht"} for x in mit} | {"beide": s.vorsprung(mit, zug)}
    k.ausgang = alt_ausgang
    nn = np.zeros(len(f))
    alarm = roh["alarm"] & (f.aktie.to_numpy() < K)[:, None]
    for a, q in ((0, 1), (1, -1)):
        tag, _ = alt_ausgang(S["weg"], nn, q)
        blase["oben" if a == 0 else "unten"] = {"alarm_nie_zurueck_am_schluss": float((tag[alarm[:, a]] < 0).mean()), "alarm_spaeter_gestartet": float((tag[alarm[:, a]] > 0).mean()), "alle_nie": float((tag < 0).mean()), "alle_spaeter": float((tag > 0).mean())}
    aus["blase"] = blase

    # E. Eichtest Drehen: Wochen der ersten Hälfte richtig ziehen
    grenze = int(np.searchsorted(d.tage[t], np.datetime64("2021-12-31"), side="right"))
    eich = {"grenze_wochen": grenze, "wochen": W}
    vor_lab = zug % grenze
    haeufig = np.bincount(vor_lab.ravel(), minlength=grenze) / vor_lab.size * grenze
    eich["gewicht_der_wochen_lab"] = [float(haeufig[:W % grenze].mean()), float(haeufig[W % grenze:].mean())]
    richtig = s.w.bloecke(grenze, 26, 10_000)
    for stand, name in ((LETZTER, "letzter"), (ERSTER, "erster")):
        k2, s2 = lab_code(stand)
        x = {}
        for art, zz in (("lab", zug), ("richtig", richtig)):
            werte = []
            for n in range(20):
                s2.SAAT = 20261220 + n
                y = s2.eichtest(S, teile, W, K, zz, grenze)
                werte.append(y["drehen"])
            x[art] = {"erster_start": werte[0], "mittel": float(np.mean(werte)), "von": float(min(werte)), "bis": float(max(werte)), "faelle": y["drehen_faelle"], "anteil_im_band": float(np.mean([.7 <= v <= .9 for v in werte]))}
        eich[name] = x
    for q in (("elliott", -1), ("elliott", 1), ("halt", -1), ("halt", 1)):
        e = teile[q]["echt"][:, :grenze]
        a, b = s.quoten(e, vor_lab), s.quoten(e, richtig)
        eich[f"streuung_{q[0]}_{q[1]}"] = {"lab": float(a.std()), "richtig": float(b.std()), "verschiebung_lab": float(a.mean() - s.quoten(e, None)), "verschiebung_richtig": float(b.mean() - s.quoten(e, None))}
    aus["eichtest"] = eich
    return aus


def rechnen() -> dict:
    from .zone import laden
    d, info = laden()
    return {"urteil": "kippt", "von": "", "bis": "", "kriterien": [], "kennzahlen": vergleichen(d, info["seite"]), "bild": {}, "hinweise": []}
