"""Datenprobe zu Nr. 53, ohne eine einzige Rendite: Abdeckung, Quellen, Splits, auffällige Werte."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import minifonds as m
from . import werkzeug as w
from .minifonds_daten import ENDE, laden, staende


def rechnen() -> dict:
    D = laden()
    m.staende_ordnen(D)
    F = pd.read_parquet(w.ORT / "mf_fakten.parquet")
    for c, v in {(x["cik"], x["vorher"]) for x in D["stuecke"] if x["vorher"] and x["cik"]}:
        z = staende(F[F["cik"].isin([c, v])])
        if z:
            D["stand_echt"][c, v] = ([q["eingereicht"] for q in z], z)
    W = m.welt(D, m.AB, ENDE.to_period("M"))
    je = {}
    for j in range(0, len(W.monate), 6):
        t = (W.monate[j] - 1).end_time
        soll = [x for x in D["stuecke"] if x["von"] <= t < x["bis"]]
        je[str(W.monate[j])] = {"mitglieder": len(soll), "kurs": int(W.drin[j].sum()), "raenge": [len(W.folge[s][j]) for s in range(3)], "ohne_kurs": sorted(x["kuerzel"] for x in soll if x["name"] is None or not W.drin[j, W.namen.index(x["name"])])[:25],
                              "ohne_value": sorted(W.kuerzel[j, i] for i in np.flatnonzero(W.drin[j] & ~np.isfinite(W.werte[1, j])))[:40]}
    spitze = {}
    for s, n in enumerate(m.SORTEN):
        z: dict = {}
        for j in range(len(W.monate)):
            for i in W.folge[s][j][:4]:
                z.setdefault(W.namen[i], []).append((str(W.monate[j]), round(float(W.werte[s, j, i]), 3)))
        spitze[n] = {k: [len(v), v[0], v[-1], max(x[1] for x in v)] for k, v in sorted(z.items(), key=lambda x: -len(x[1]))}
    fuss = {}
    for j in range(len(W.monate)):
        for i in W.folge[1][j][-3:]:
            fuss.setdefault(W.namen[i], []).append((str(W.monate[j]), round(float(W.werte[1, j, i]), 3)))
    quali = {}
    for j in (6, 60, 120, 180):
        z: dict = {}
        for i in np.flatnonzero(W.drin[j]):
            z.setdefault(W.bra[i], [0, 0, []])
            z[W.bra[i]][0] += 1
            z[W.bra[i]][1] += bool(np.isfinite(W.werte[2, j, i]))
            if not np.isfinite(W.werte[2, j, i]) and W.bra[i] != "Finanzen":
                z[W.bra[i]][2].append(W.kuerzel[j, i])
        quali[str(W.monate[j])] = z
    # auffällige Tagessprünge bei Yahoo-Kursen, nur Zahl der Aktien
    vor = {x["name"]: x for x in D["stuecke"] if x["name"]}
    ohne = sorted({(x["kuerzel"], x["cik"], str(x["von"].date()), str(x["bis"].date())) for x in D["stuecke"] if x["name"] is None})
    zuordnung = sorted({(x["kuerzel"], x["cik"], x["name"], str(x["von"].date()), str(x["bis"].date()), x["vorher"]) for x in D["stuecke"] if x["name"] and (x["name"].startswith("~") or x["vorher"] or x["name"] != x["kuerzel"].replace(".", "-"))})
    return {"bericht": D["bericht"], "je_halbjahr": je, "spitze": spitze, "value_ganz_unten": {k: v[:2] + v[-1:] for k, v in fuss.items()}, "stuecke_ohne_kurs": ohne, "zuordnung": zuordnung, "aktien": len(vor), "quality_branchen": quali}
