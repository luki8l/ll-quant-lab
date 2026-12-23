"""Hilfslauf zu Nr. 44: Verlauf je Jahr und Land, jeder Wechsel einzeln, Dividenden beider Klassen."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import zwillinge as z


def rechnen() -> dict:
    aus = {"jahre": {}, "wechsel": {}, "dividenden": {}, "luecken": {}}
    teile = {}
    for land, a, b in z.paare():
        if land in z.KONTROLLE:
            continue
        x, y = z.kurse(a), z.kurse(b)
        if x is None or y is None:
            continue
        d = z.vorbereiten(x, y, z.EURO[land])
        if len(d) < 300:
            continue
        f = z.firma(d, 1e-3)
        if not len(f):
            continue
        n = f"{a}/{b}"
        teile[n] = (land, f)
        dev = z.abweichung(d, 250)
        aus["luecken"][n] = {str(j): round(float(np.nanmean(np.abs(dev[d.index.year == j]))), 5) for j in range(2000, 2027) if (d.index.year == j).any() and np.isfinite(dev[d.index.year == j]).any()}
        if land in ("CH", "DK", "SE", "DE"):
            m = d.index.to_period("M")
            hb = pd.Series(m, d.index).isin(f.index).to_numpy()
            g = z.gewichte(dev, d["voll"].to_numpy(), hb, .02, 1)
            s = [t for t in range(1, len(g)) if abs(g[t] - g[t - 1]) > .4 and hb[t]]
            aus["wechsel"][n] = [{"tag": str(d.index[t].date()), "in": a if g[t] == 1 else (b if g[t] == 0 else "halb"), "signal": round(float(dev[t - 1]), 4), "bis": str(d.index[s[i + 1]].date()) if i + 1 < len(s) else None,
                                  "gewinn": round(float(((g[t] - .5) * d["diff"].iloc[t + 1:(s[i + 1] + 1 if i + 1 < len(s) else None)]).sum()), 4)} for i, t in enumerate(s) if d.index[t].year >= 2011]
        if land == "CH":
            for t, k in ((a, x), (b, y)):
                r = (k["Adj Close"].pct_change() - k["Close"].pct_change())
                aus["dividenden"][t] = {str(j): round(float(v), 4) for j, v in r[r > .002].groupby(r[r > .002].index.year).sum().items() if j >= 2008}
    for name, wer in {"CH": ("CH",), "SE_DK": ("SE", "DK"), "DE": ("DE",), "US": ("US",), "alle": None}.items():
        t = {n: f for n, (land, f) in teile.items() if wer is None or land in wer}
        y = z.gemeinsam(t, "1998-01", "2026-11")
        aus["jahre"][name] = {str(j): [round(float(v), 4) for v in (g["brutto"].sum(), g["netto"].sum(), g["menge"].sum(), g["n"].mean())] for j, g in y.groupby(y.index.year)}
    return aus
