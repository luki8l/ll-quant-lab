"""Gegenprüfung Nr. 5: 3 % Bitcoin im 60/40-Depot."""
import numpy as np
import pandas as pd

from .gegenhilfe import daten, geldmarkt, kenn, konto, kurse


def rechnen() -> dict:
    p = kurse(["SPY", "IEF", "BTC-USD"])
    c = geldmarkt(p.index)
    bp = {"SPY": 10, "IEF": 10, "BTC-USD": 25}
    out: dict = {"daten": daten(["SPY", "IEF", "BTC-USD"])}
    reihen = {}
    for a in (0, .01, .03, .05, .10):
        w = konto(p, c, {"SPY": .6 * (1 - a), "IEF": .4 * (1 - a), "BTC-USD": a}, "2016-01-04", bp)
        reihen[a] = w
        out[f"{a:.0%}"] = {"alles": kenn(w, c), "ab_2021": kenn(w, c, "2021-01-01"), "bis_2020": kenn(w[:"2020-12-31"], c), "neu_ab_2021": kenn(konto(p, c, {"SPY": .6 * (1 - a), "IEF": .4 * (1 - a), "BTC-USD": a}, "2020-12-31", bp), c)}
    v = konto(p, c, {"SPY": .582, "IEF": .388, "BTC-USD": .03}, "2016-01-04", bp, verzug=0)
    out["3% ohne Verzug"] = kenn(v, c)
    b, m = out["0%"], out["3%"]
    k1, k2 = m["alles"]["sharpe_m"] > b["alles"]["sharpe_m"], m["ab_2021"]["sharpe_m"] > b["ab_2021"]["sharpe_m"]
    k3 = m["alles"]["verlust"] >= b["alles"]["verlust"] - .01
    out["urteil"] = "kippt" if not k1 else "haelt" if k2 and k3 else "teils"
    out["kriterien"] = [k1, k2, k3, m["alles"]["verlust"] - b["alles"]["verlust"]]
    # Monatsrenditen für Korrelation, Risikoanteil, Mindestrendite
    mp = p.groupby(p.index.to_period("M")).last()
    r = mp.pct_change()["2016-02":]
    cm = (1 + c).groupby(c.index.to_period("M")).prod().reindex(r.index) - 1
    basis = .6 * r["SPY"] + .4 * r["IEF"]
    for name, s in (("alles", slice(None)), ("ab_2021", slice("2021-01", None))):
        x, y, z = basis[s], r["BTC-USD"][s], cm[s]
        ant = {}
        for a in (.01, .03, .05, .1):
            g = (1 - a) * x + a * y
            ant[f"{a:.0%}"] = float(a * y.cov(g) / g.var())
        eb, ey = x - z, y - z
        sr = eb.mean() / eb.std()
        # Überrendite von Bitcoin, bei der 3 % die Sharpe Ratio gerade nicht ändern
        g = .97 * eb + .03 * (ey - ey.mean())
        noetig = (sr * g.std() - .97 * eb.mean()) / .03
        out[f"neben_{name}"] = {"korrelation_m": float(x.corr(y)), "korrelation_t": float((.6 * p["SPY"].pct_change() + .4 * p["IEF"].pct_change())["2021-01-01" if name == "ab_2021" else "2016-01-05":].corr(p["BTC-USD"].pct_change()["2021-01-01" if name == "ab_2021" else "2016-01-05":])),
                                "risikoanteil": ant, "btc_pa": float((1 + y).prod() ** (12 / len(y)) - 1), "btc_vola": float(y.std() * 12**.5), "mindest_ueberrendite_pa": float(noetig * 12), "mindest_rendite_pa": float((noetig + z.mean()) * 12), "btc_ueberrendite_pa": float(ey.mean() * 12)}
    # Drei-Jahres-Fenster auf Monatsenden
    lr = {a: np.log(w).groupby(w.index.to_period("M")).last() for a, w in reihen.items()}
    for a in (.01, .03, .05, .1):
        g0, g1 = (lr[0].shift(-36) - lr[0]).dropna(), (lr[a].shift(-36) - lr[a]).dropna()
        voll = g0.index[g0.index + 36 < pd.Period("2026-12", "M")]
        mr = {k: np.expm1(lr[k].diff()) - cm.reindex(lr[k].index) for k in (0, a)}
        ss = {k: (mr[k].rolling(36).mean() / mr[k].rolling(36).std()).dropna() for k in (0, a)}
        out[f"drei_jahre_{a:.0%}"] = {"n": len(voll), "rendite_besser": float((g1[voll] > g0[voll]).mean()), "n_sharpe": len(ss[0]), "sharpe_besser": float((ss[a] > ss[0]).mean())}
    return out
