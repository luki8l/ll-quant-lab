"""Probe zu Nr. 53 und Papierdepot, Teil 4: Wo weichen Value und Quality zwischen Studie und täglichem Rechenkern ab? Keine Renditen."""
import numpy as np
import pandas as pd

from .. import mini
from . import minifonds as m
from . import minifonds_daten as d


def rechnen() -> dict:
    D = d.laden()
    m.staende_ordnen(D)
    p = pd.Period("2026-11")
    W = m.welt(D, p, p)
    tag = pd.Timestamp("2026-10-30")
    kuerzel = mini.mitglieder(tag)
    heute = {d.glatt(t): c for c, ts in d.heute_kuerzel().items() for t in ts}
    cik = {s: heute[d.glatt(s)] for s in kuerzel if d.glatt(s) in heute}
    k = mini.kurse(["SPY", *[s.replace(".", "-") for s in kuerzel]], tag - pd.Timedelta(days=480), tag)
    F = pd.read_parquet(d.w.ORT / "mf_fakten.parquet")
    import json
    sic = {int(a): b for a, b in json.loads((d.w.ORT / "mf_sic.json").read_text()).items()}
    V, E = mini.aufbauen(kuerzel, k, tag, cik, F, sic)
    a = {W.kuerzel[0, i]: (W.werte[1, 0, i], W.werte[2, 0, i], int(W.firma[0, i])) for i in np.flatnonzero(W.drin[0])}
    b = {V.kuerzel[0, i]: (V.werte[1, 0, i], V.werte[2, 0, i], int(V.firma[0, i])) for i in np.flatnonzero(V.drin[0])}
    anders = {}
    for s in sorted({*a, *b}):
        x, y = a.get(s), b.get(s)
        if x is None or y is None or x[2] != y[2] or any((np.isfinite(x[i]) != np.isfinite(y[i])) or (np.isfinite(x[i]) and abs(x[i] - y[i]) > 1e-3 + .01 * abs(x[i])) for i in (0, 1)):
            anders[s] = [x, y]
    st = [{q: str(v) for q, v in x.items()} for x in D["stuecke"] if x["kuerzel"] in ("SNDK", "PLTR", "HOOD")]
    s = {c: [{q: str(v) for q, v in z.items()} for z in D["stand"].get(c, [])[-3:]] for c in {cik.get("SNDK")}}
    return {"anders": anders, "stuecke": st, "stand": {str(c): v for c, v in s.items()}, "splits": [(str(t), v, e) for t, v, e in E["kurse"].sp.get("SNDK", [])], "splits_studie": [(str(t), v, e) for t, v, e in D["kurse"].sp.get("SNDK", [])]}
