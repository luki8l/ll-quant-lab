"""Hilfslauf zur Gegenrechnung von Nr. 53: beide Rechnungen Aktie für Aktie nebeneinander, und was die gefundenen Fehler in der anderen Rechnung ausmachen. Ins Ergebnis kommen nur Renditen, Verhältnisse und Namen."""
import inspect
import json
from collections import defaultdict

import numpy as np
import pandas as pd

from . import gegen53 as g
from . import gegen53_fremd as fr
from . import gegen53_fremd_daten as fd
from . import minifonds_daten as md
from . import werkzeug as w


def vereint():
    """Beide Rechnungen fragen leicht verschiedene Firmen und Kürzel an. Zusammen gefragt lädt nichts doppelt."""
    ciks = set(map(int, json.loads((w.ORT / "mf_sic.json").read_text()))) | {1339947, 813828, 12208}
    yk = set(json.loads((w.ORT / "mf_yahoo.json").read_text()))
    for m in (md, fd):
        a, b = m.fakten, m.yahoo

        def fakten(c, a=a):
            ciks.update(c)
            f, s = a(sorted(ciks))
            return f, s

        def yahoo(k, b=b):
            yk.update(k)
            return b(sorted(yk))
        m.fakten, m.yahoo = fakten, yahoo


def zahlen(D: dict, voll: bool = False, hell: bool = False) -> dict:
    W = fr.welt(D, fr.AB, fr.ENDE.to_period("M"))
    offen = W.monate <= fr.OFFEN_BIS
    v = fr.laufen(W, fr.gleich(W))["netto"]
    k = lambda x: {n: {a: b for a, b in fr.kenn(x[m], v[m], W.cash[m]).items() if a in ("pro_jahr", "vorsprung", "t")} for n, m in (("alles", offen | True), ("offen", offen), ("zu", ~offen))}
    aus = {"original": k(fr.laufen(W, fr.ziele(W, fr.FONDS[fr.ORIGINAL]))["netto"]), "vergleich": k(v)}
    if voll:
        X = np.array([fr.laufen(W, fr.ziele(W, f))["netto"] for f in fr.FONDS]) - v
        a, b = X[:, offen].mean(1) * 12, X[:, ~offen].mean(1) * 12
        s = np.argsort(-a)[:5]
        aus["beste_offen"] = [[fr._fonds(int(i)), float(a[i]), float(b[i]), int((b > b[i]).sum()) + 1] for i in s]
    if hell:
        H = fr.welt(D, fr.AB, fr.ENDE.to_period("M"), hellsehen=True)
        aus["hellsehen"] = k(fr.laufen(H, fr.ziele(H, fr.FONDS[fr.ORIGINAL]))["netto"])
    return aus


def bauen(probe: bool = False, nummern: bool = False, fox: bool = False, hell: bool = False, tage: bool = False) -> dict:
    alt_st, alt_stk = fd.staende, fd.stuecke
    try:
        if probe:
            q = inspect.getsource(alt_st)
            a = "abs(je[k]) >= .05]"
            assert a in q
            raum = dict(vars(fd))
            exec(q.replace(a, "abs(je[k]) >= .05 and k[1] >= max(z[1] for z in ak) - 7]"), raum)
            fd.staende = fr.staende = raum["staende"]
        if nummern or fox:
            def stuecke(*x):
                st = alt_stk(*x)
                for s in st:
                    if nummern and s["cik"] is None and s["kuerzel"] in ("CBS", "VIAC", "VIAB", "VIA.B"):
                        s["cik"] = 813828 if s["kuerzel"] in ("CBS", "VIAC") else 1339947
                    if fox and s["kuerzel"] in ("FOX", "FOXA"):
                        s["vorher"] = None
                return st
            fd.stuecke = stuecke
        D = fd.laden()
        fr.staende_ordnen(D)
        F = pd.read_parquet(w.ORT / "mf_fakten.parquet")
        for c, v in {(x["cik"], x["vorher"]) for x in D["stuecke"] if x["vorher"] and x["cik"]}:
            z = fd.staende(F[F["cik"].isin([c, v])])
            if z:
                D["stand_echt"][c, v] = ([q["eingereicht"] for q in z], z)
        if hell:
            D["stand_hell"] = {c: ([t - pd.Timedelta(days=1) for t in a], b) for c, (a, b) in D["stand_hell"].items()}
        if tage:
            K = D["kurse"]
            for k, t in list(g.KLEIN_ROH.items()) + list(g.FALSCH_YAHOO.items()):
                t = pd.Timestamp(t)
                for n in {x["name"] for x in D["stuecke"] if x["kuerzel"] == k and x["name"]}:
                    i = K.kal.get_loc(t)
                    f = K.c[n][i] / K.c[n][i - 1]
                    if np.isfinite(f):
                        K.o[n], K.c[n] = K.o[n].copy(), K.c[n].copy()
                        K.o[n][:i] *= f
                        K.c[n][:i] *= f
        return D
    finally:
        fd.staende = fr.staende = alt_st
        fd.stuecke = alt_stk


def rechnen() -> dict:
    vereint()
    d = g.bauen()
    g.auswerten(d, g.verbinden(d), "verd", True)
    M = d["welt"]
    D = bauen()
    W = fr.welt(D, fr.AB, fr.ENDE.to_period("M"))
    # Aktie für Aktie: Schlüssel ist das damalige Kürzel
    fehlt, ren, wert = {"nur_gegen": defaultdict(list), "nur_unser": defaultdict(list)}, [], {s: defaultdict(list) for s in "MVQ"}
    for j, p in enumerate(W.monate):
        a = {M["k"][i]: i for i in np.flatnonzero(M["m"][j]["mitglied"])}
        b = {W.kuerzel[j, i]: i for i in np.flatnonzero(W.drin[j])}
        for k in a.keys() - b.keys():
            fehlt["nur_gegen"][k].append(str(p))
        for k in b.keys() - a.keys():
            fehlt["nur_unser"][k].append(str(p))
        for k in a.keys() & b.keys():
            x, y = M["r"][j][0][a[k]], W.r[j, b[k]]
            if abs(x - y) > .004:
                ren.append([k, str(p), round(float(x), 4), round(float(y), 4), M["q"][a[k]], W.namen[b[k]]])
            for s, c in enumerate("MVQ"):
                x, y = M["m"][j][c][a[k]], W.werte[s, j, b[k]]
                x, y = float(x) if np.isfinite(x) else None, float(y) if np.isfinite(y) else None
                if (x is None) != (y is None) or (x is not None and abs(x - y) > max(.02 if c == "M" else .003, .1 * abs(y))):
                    wert[c][k].append([str(p), None if x is None else round(x, 4), None if y is None else round(y, 4)])
    kurz = lambda q: {k: [len(v), v[0], v[len(v) // 2], v[-1]] for k, v in sorted(q.items(), key=lambda t: -len(t[1]))}
    aus = {"fehlt": {k: {a: [len(b), b[0], b[-1]] for a, b in v.items()} for k, v in fehlt.items()}, "rendite": ren, "werte": {c: kurz(q) for c, q in wert.items()},
           "hoch": {c: [[k, *z] for k, v in q.items() for z in v if max(z[1] or 0, z[2] or 0) > {"M": .8, "V": .13, "Q": .75}[c]] for c, q in wert.items()}}
    aus["wie_eures"] = zahlen(D, True, True)
    for n, k in (("probe", {"probe": True}), ("nummern", {"nummern": True}), ("fox", {"fox": True}), ("tage", {"tage": True}), ("alles", {"probe": True, "nummern": True, "fox": True, "hell": True, "tage": True})):
        aus["mit_" + n] = zahlen(bauen(**k), n == "alles", n in ("alles",))
        print(n, aus["mit_" + n]["original"]["alles"], flush=True)
    H = bauen(hell=True)
    aus["mit_hell"] = zahlen(H, False, True)
    return aus
