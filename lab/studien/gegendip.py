"""Gegenprüfung Nr. 11: auf Rücksetzer warten, 196 Varianten, 17 Länder-ETFs."""
import itertools

import numpy as np
import pandas as pd

from .gegenhilfe import daten
from .werkzeug import geldmarkt, yahoo

LAENDER = ["EWA", "EWC", "EWG", "EWH", "EWI", "EWJ", "EWK", "EWL", "EWN", "EWP", "EWQ", "EWS", "EWT", "EWU", "EWW", "EWY", "EWZ"]
TIEF, RUECK, HALT = (.05, .10, .15, .20), (5, 10, 15, 21, 63, 126, 252), (21, 42, 63, 126, 252, 756, 1260)


def sharpen(r: pd.DataFrame, c: pd.Series) -> dict[str, pd.Series]:
    g = r.index.to_period("M")
    m = np.exp(np.log1p(r).groupby(g).sum()).sub(np.exp(np.log1p(c).groupby(g).sum()), axis=0)
    e = r.sub(c, axis=0)
    return {"m": m.mean() / m.std() * 12**.5, "t": e.mean() / e.std() * 252**.5}


def land(p: pd.Series, c: pd.Series, bps: float = 10, frueh: bool = True) -> dict:
    """frueh: Signale vor dem 253. Tag dürfen schon in die Auswertung hineinreichen."""
    r = p.pct_change()
    inv, anz = {}, {}
    for x, L in itertools.product(TIEF, RUECK):
        sig = (p / p.shift(L) - 1 <= -x)
        if not frueh:
            sig = sig & (np.arange(len(p)) >= 252)
        for H in HALT:
            inv[x, L, H] = sig.astype(float).shift(2, fill_value=0.).rolling(H, min_periods=1).max()  # Kauf zum Schluss von Signaltag + 1
            anz[x, L, H] = int(sig.iloc[252:].sum())
    inv = pd.DataFrame(inv)
    kosten = inv.shift(-1).sub(inv).abs().fillna(0) * bps * 1e-4  # gehandelt zum Schluss
    rr = (inv.mul(r, axis=0) + (1 - inv).mul(c, axis=0)) - kosten
    rr, hold, cc = rr.iloc[253:], r.iloc[253:], c.iloc[253:]  # Kauf am Schluss des 253. Tags
    aktiv = inv.iloc[253:].max() > 0
    s, h = sharpen(rr, cc), sharpen(hold.to_frame("h"), cc)
    out = {"von": str(p.index[252].date()), "bis": str(p.index[-1].date()), "varianten": int(aktiv.sum()), "investiert": float(inv.iloc[253:].loc[:, aktiv].mean().median())}
    for k in ("m", "t"):
        d = (s[k] - h[k]["h"])[aktiv]
        out[f"halten_{k}"], out[f"median_{k}"], out[f"mittel_{k}"], out[f"schlechter_{k}"] = float(h[k]["h"]), float(d.median()), float(d.mean()), float((d < 0).mean())
    d = (s["m"] - h["m"]["h"])[aktiv]
    out["_d"] = d
    lr = np.log1p(rr.loc[:, aktiv]).sum() / (len(rr) / 252) - np.log1p(hold).sum() / (len(rr) / 252)
    out["rendite_diff_median"] = float(lr.median())
    return out


def zufall(n: int, seed: int, mu: float, vola: float, rf: float, tage: int) -> dict:
    g = np.random.default_rng(seed)
    idx = pd.bdate_range("1996-03-18", periods=tage)
    erg = []
    for _ in range(n):
        x = g.standard_t(5, tage) / (5 / 3) ** .5 * vola / 252**.5 + mu / 252
        e = land(pd.Series(np.cumprod(1 + x), idx), pd.Series(rf / 252, idx))
        erg.append((e["median_m"], e["median_t"]))
    a = np.array(erg)
    return {"unter_null_m": float((a[:, 0] < 0).mean()), "unter_null_t": float((a[:, 1] < 0).mean()), "median_m": float(np.median(a[:, 0]))}


def rechnen() -> dict:
    e, alle = {}, {}
    for t in LAENDER + ["SPY"]:
        p = yahoo(t)["Close"]["1996-01-01":]
        c = geldmarkt(p.index)
        x = land(p, c)
        alle[t] = x.pop("_d")
        y = land(p, c, frueh=False)
        x["median_m_nur_spaete_signale"] = y["median_m"]
        x["median_m_ohne_kosten"] = land(p, c, bps=0)["median_m"]
        e[t] = x
    n = {k: sum(e[t][k] < 0 for t in LAENDER) for k in ("median_m", "median_t", "median_m_nur_spaete_signale", "median_m_ohne_kosten")}
    a = pd.DataFrame({t: alle[t] for t in LAENDER})
    je = {f"{i}": {str(k): float(v) for k, v in a.groupby(level=i).apply(lambda z: np.nanmedian(z.to_numpy())).items()} for i in range(3)}
    k = n["median_m"]
    return {"urteil": "haelt" if k >= 12 else "teils" if k >= 9 else "kippt", "laender_unter_null": n, "laender": e, "daten": daten(LAENDER + ["SPY"]), "median_nach_tiefe_rueck_halt": je,
            "schlechter_insgesamt": float((a.stack() < 0).mean()), "paare": int(a.notna().sum().sum()), "je_variante_beste": {str(k_): float(v) for k_, v in a.median(axis=1).nlargest(5).items()},
            "zufall": {f"mu{mu}_vola{v}": zufall(60, 3, mu, v, .025, 7000) for mu, v in ((.08, .22), (.07, .24), (.06, .20))}}
