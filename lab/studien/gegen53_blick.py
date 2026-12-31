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


def sieger(D: dict) -> list:
    W = fr.welt(D, fr.AB, fr.ENDE.to_period("M"))
    offen = W.monate <= fr.OFFEN_BIS
    v = fr.laufen(W, fr.gleich(W))["netto"]
    f = [i for i, x in enumerate(fr.FONDS) if x[1] == 2 and x[0] in ((0, 1), (0, 2), (0, 1, 2)) and not x[2]]
    X = {i: fr.laufen(W, fr.ziele(W, fr.FONDS[i]))["netto"] - v for i in f}
    return [["".join("MVQ"[q] for q in fr.FONDS[i][0]) + "-" + "".join(map(str, fr.FONDS[i][3])), round(float(X[i][offen].mean() * 12), 5), round(float(X[i][~offen].mean() * 12), 5)] for i in sorted(f, key=lambda i: -X[i][offen].mean())[:6]]


def tage_null(D: dict, was: dict) -> None:
    K = D["kurse"]
    for k, t in was.items():
        t = pd.Timestamp(t)
        for n in {x["name"] for x in D["stuecke"] if x["kuerzel"] == k and x["name"]}:
            i = K.kal.get_loc(t)
            f = K.c[n][i] / K.c[n][i - 1]
            if np.isfinite(f):
                K.o[n], K.c[n] = K.o[n].copy(), K.c[n].copy()
                K.o[n][:i] *= f
                K.c[n][:i] *= f


def rechnen() -> dict:
    vereint()
    aus: dict = {"sieger": {}}
    D = bauen()
    aus["sieger"]["unveraendert"] = sieger(D)
    W = fr.welt(D, fr.AB, fr.ENDE.to_period("M"))
    # geschätzte Dividenden: Firmen, bei denen die Schätzung an der Grenze von zwölf Prozent klebt
    K = D["kurse"]
    deckel = {}
    for n, q in K.quelle.items():
        if q != "minuten":
            continue
        with np.errstate(all="ignore"):
            z = pd.Series(np.log(K.c[n] / K.rk[n]), K.kal).dropna()
        for j, y in z.groupby(z.index.year):
            if len(y) > 100 and (y.iloc[-1] - y.iloc[0]) / len(y) * 252 > .07:
                deckel.setdefault(n, []).append([int(j), round(float((y.iloc[-1] - y.iloc[0]) / len(y) * 252), 3)])
    aus["dividende_ueber_7"] = deckel
    # wem fehlt der Rang bei Value, obwohl Gewinn und Aktienzahl da sind
    P = bauen(probe=True)
    WP = fr.welt(P, fr.AB, fr.ENDE.to_period("M"))
    a, b = np.isfinite(W.werte[1]), np.isfinite(WP.werte[1])
    aus["probe"] = {"raenge_vorher": int(a.sum()), "raenge_nachher": int(b.sum()), "neu": {W.namen[i]: [int((b & ~a)[:, i].sum()), str(W.monate[(b & ~a)[:, i].argmax()]), round(float(np.nanmax(np.where((b & ~a)[:, i], WP.werte[1][:, i], np.nan))), 3)] for i in np.flatnonzero((b & ~a).any(0))}, "weg": int((a & ~b).sum())}
    aus["sieger"]["probe"] = sieger(P)
    for k, t in list(g.FALSCH_YAHOO.items()) + [("BEAM", "2011-10-04"), ("CTXS", "2017-02-01"), ("SWY", "2014-04-15")]:
        D = bauen()
        tage_null(D, {k: t})
        aus["sieger"][k] = sieger(D)
    aus["hand_ohne_wirkung"] = {}
    for k, v in fd.HAND.items():
        for t in v:
            f = [y for x in D["bericht"]["splits"].values() for y in x if y[0] == t and y[2] == "Hand"]
            if not f:
                aus["hand_ohne_wirkung"][k] = t
    # Forum: die fünf Aktien je Monat in beiden Rechnungen
    D = bauen()
    d = g.bauen()
    g.auswerten(d, g.verbinden(d), "verd", True)
    G = fr.welt(D, fr.FORUM_AB, fr.ENDE.to_period("M"), nur_kurse=True)
    C = pd.DataFrame(np.array([D["kurse"].c[n] for n in G.namen]).T).ffill(limit=5)
    ma = (C.rolling(21).mean() / C.rolling(200, min_periods=190).mean()).to_numpy()
    rt, _ = fr.umbautage(D["kal"], fr.FORUM_AB, fr.ENDE.to_period("M"))
    note = ma[rt[:-1]]
    aus["forum"] = {}
    for j, p in enumerate(G.monate):
        k = np.flatnonzero(G.drin[j] & np.isfinite(note[j]))
        k = k[np.argsort(-note[j, k])][:5]
        aus["forum"][str(p)] = [[str(G.kuerzel[j, i]), round(float(note[j, i] - 1), 4), round(float(G.r[j, i]), 4)] for i in k]
    lebt = np.array([D["kurse"].quelle[n] == "yahoo" for n in G.namen])
    top = [[int(i) for i in (lambda k: k[np.argsort(-note[j, k])][:5])(np.flatnonzero(G.drin[j] & np.isfinite(note[j])))] for j in range(len(G.monate))]
    x = g.forum_laufen(top, [(G.r[j], G.tot[j]) for j in range(len(G.monate))])
    aus["forum_mechanik"] = float(np.prod(1 + x) ** (12 / len(x)) - 1)
    return aus
