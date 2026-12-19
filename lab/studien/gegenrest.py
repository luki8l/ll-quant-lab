"""Gegenprüfung, dritter Lauf: die übrigen Zahlen, die in den Blogbildern stehen."""
import numpy as np
import pandas as pd

from .gegenhilfe import geldmarkt, kenn, konto, kurse
from .gegenhebel import PAARE
from .gegenvorlauf import signale
from .werkzeug import yahoo

KRISEN = {"2000": ("2000-03-31", "2002-10-31"), "2007": ("2007-10-31", "2009-03-31"), "2020": ("2020-01-31", "2020-04-30"), "2022": ("2021-12-31", "2022-10-31")}
AKTIEN = ["LLY", "ATRC", "IBM", "RGTI", "PLTR", "SOUN", "LMT", "VVX", "AAPL", "ATEN", "NVDA", "POWI", "CRWD", "RPD", "GEV", "PLPC", "ROK", "KAI", "COST", "COCO"]


def rechnen() -> dict:
    out: dict = {}
    p = kurse(["VFINX", "VFITX"])
    c = geldmarkt(p.index)
    bp = {"VFINX": 10, "VFITX": 10}
    w = {"kredit": konto(p, c, {"VFINX": .93, "VFITX": .62}, "1997-01-02", bp), "aktien": konto(p, c, {"VFINX": 1, "VFITX": 0}, "1997-01-02", bp)}
    out["krisen"] = {k: {n: float((x[a:b] / x[a:b].cummax() - 1).min()) for n, x in w.items()} for k, (a, b) in KRISEN.items()}

    akt = {}
    for t in AKTIEN:
        y = yahoo(t)
        n, g = np.log(y["Open"] / y["Close"].shift()), np.log(y["Close"] / y["Open"])
        ab = "2024-04-03" if t == "GEV" else "2022-07-01"
        n, g = n[ab:], g[ab:]
        j = ((n.index[-1] - n.index[0]).days + 1) / 365.25
        akt[t] = [float(np.expm1(n.sum() / j)), float(np.expm1(g.sum() / j)), float(np.expm1((n + g).sum() / j))]
    out["aktien"] = akt

    heb = {}
    for h, e in PAARE.items():
        q = kurse([h, e])
        z = geldmarkt(q.index)
        a, b = (kenn(q[x]["2009-06-30":] / q[x]["2009-06-30"], z) for x in (e, h))
        m = pd.Series(q.index, q.index).groupby(q.index.to_period("M")).last()
        f = []
        l1, l2, zz = np.log(q[e]), np.log(q[h]), z.cumsum()
        v = np.log(q[e]).diff().pow(2).cumsum()
        for per, s in m["2009-06":].items():
            if per + 60 in m.index and per + 60 < pd.Period("2026-12", "M"):
                t = m[per + 60]
                T = (t - s).days / 365.25
                soll = 2 * (l1[t] - l1[s]) - (v[t] - v[s]) - (zz[t] - zz[s]) - .009 * T
                f.append((np.exp(soll / T) - np.exp((l2[t] - l2[s]) / T)) * 100)
        heb[h] = {"sharpe_m": [a["sharpe_m"], b["sharpe_m"]], "sharpe_t": [a["sharpe_t"], b["sharpe_t"]], "verlust": [a["verlust"], b["verlust"]], "formelfehler_punkte_pa": [float(np.mean(f)), float(np.min(f)), float(np.max(f))]}
    out["hebel"] = heb

    d = signale(kurse(["SPY", "IEF"]))
    h = d["pos"].shift(1).fillna(0)
    brutto, um = h * d["spread"], h.shift(-1).sub(h).abs().fillna(0) * 2
    out["vorlauf_netto_pa_je_kosten"] = {n: {str(k): float(np.expm1(np.log1p(brutto - um * k * 1e-4)[v:b].mean() * 252)) for k in (0, 1, 2, 3, 5, 10)} for n, (v, b) in {"nachbau": ("2002-09-01", "2023-03-17"), "neben": ("2023-03-20", None), "test": ("2025-04-01", None)}.items()}
    return out
