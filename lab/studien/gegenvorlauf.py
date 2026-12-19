"""Gegenprüfung Nr. 6: Umschichtungen vorauslaufen mit SPY und IEF."""
import numpy as np
import pandas as pd

from .gegenhilfe import daten, kenn, kurse, nw_t
from .werkzeug import geldmarkt


def signale(p: pd.DataFrame) -> pd.DataFrame:
    """Tag für Tag nach REGELN.md. Monatsende kommt aus dem Kalender der Daten, der angefangene letzte Monat hat keins."""
    rs, rb = p.pct_change().iloc[:, 0], p.pct_change().iloc[:, 1]
    tage = p.index
    per = tage.to_period("M")
    delta = [k / 1000 for k in range(26)]
    w = {d: .6 for d in delta}
    cal = .6
    S, C = [np.nan], [np.nan]
    letzter = [i + 1 < len(tage) and per[i + 1] != per[i] for i in range(len(tage))]
    for i in range(1, len(tage)):
        a, b = 1 + rs.iloc[i], 1 + rb.iloc[i]
        for d in delta:
            basis = .6 if abs(w[d] - .6) >= d - 1e-15 else w[d]
            w[d] = basis * a / (basis * a + (1 - basis) * b)
        S.append(np.mean(list(w.values())) - .6)
        basis = .6 if letzter[i - 1] else cal
        cal = basis * a / (basis * a + (1 - basis) * b)
        C.append(cal - .6)
    d = pd.DataFrame({"S": S, "C": C}, tage)
    d["bein1"] = -d["S"] / .015
    bein2 = pd.Series(0., tage)
    ende = [i for i, x in enumerate(letzter) if x]
    for T in ende:
        for k in range(5):
            if T - k >= 1:
                bein2.iloc[T - k] = -np.sign(C[T - k])
        if T - 4 >= 1:
            bein2.iloc[T + 1] = np.sign(C[T - 4])
    d["bein2"] = bein2
    d["pos"] = (d["bein1"] + d["bein2"]) / 2
    d["spread"] = rs - rb
    return d


def ertrag(d: pd.DataFrame, pos: str, verzug: int, von: str, bis: str | None, cash: pd.Series, bps: float = 10) -> dict:
    h = d[pos].shift(1 + verzug).fillna(0)  # Position, die am Tag t den Ertrag bringt
    brutto = h * d["spread"]
    handel = h.shift(-1).sub(h).abs()  # gehandelt zum Schluss von t
    kosten = handel.fillna(0) * 2 * bps * 1e-4
    netto = brutto - kosten
    b, n, k, u = brutto[von:bis], netto[von:bis], kosten[von:bis], handel[von:bis]
    m = lambda x: x.groupby(x.index.to_period("M")).sum()
    w = (1 + n).cumprod()
    return {"n": len(b), "von": str(b.index[0].date()), "bis": str(b.index[-1].date()), "brutto_pa": b.mean() * 252, "vola_pa": b.std() * 252**.5, "sharpe_t": b.mean() / b.std() * 252**.5, "sharpe_m": m(b).mean() / m(b).std() * 12**.5,
            "netto_pa": n.mean() * 252, "netto_pa_zinseszins": w.iloc[-1] ** (252 / len(n)) - 1, "netto_sharpe_t": n.mean() / n.std() * 252**.5, "kosten_pa": k.mean() * 252, "umschlag_je_tag": u.mean(), "schiefe": b.skew(), "t": nw_t(b), "t_einfach": b.mean() / b.std() * len(b) ** .5,
            "noetige_kosten_bp": b.mean() / (2 * u.mean()) * 1e4}


def rechnen() -> dict:
    out: dict = {"daten": daten(["SPY", "IEF", "VFINX", "VFITX"])}
    fen = {"test": ("2025-04-01", None), "neben": ("2023-03-20", None), "paperzeit": ("1997-09-10", "2023-03-17"), "seit_beginn": ("1997-09-10", None), "zwischen": ("2023-03-20", "2025-03-31")}
    for paar in (("SPY", "IEF"), ("VFINX", "VFITX")):
        p = kurse(list(paar))
        if paar[0] == "VFINX":
            p = p["1996-06-01":]
        c = geldmarkt(p.index)
        d = signale(p)
        o = {}
        for f, (v, b) in fen.items():
            o[f] = {f"{pos}_{'a' if z == 0 else 'b'}": ertrag(d, pos, z, v, b, c) for z in (0, 1) for pos in (("pos", "bein1", "bein2") if z == 0 else ("pos",))}
        sp = d["S"]["1997-09-10":"2023-03-17"], d["C"]["1997-09-10":"2023-03-17"]
        o["signale_paperzeit"] = {n: {"ar1": x.autocorr(), "sd_wie_position": x.std() / .015 if n == "S" else x.std(), "schiefe": x.skew(), "kurtosis": x.kurt()} for n, x in zip("SC", sp)}
        mon = d["spread"].mul(d["pos"].shift(1))["2025-04-01":]
        o["beste_tage"] = {"summe": mon.sum(), "ohne_beste_3": mon.sort_values().iloc[:-3].sum(), "ohne_beste_5": mon.sort_values().iloc[:-5].sum(), "top": {str(k.date()): v for k, v in mon.nlargest(5).items()}, "flop": {str(k.date()): v for k, v in mon.nsmallest(5).items()}}
        o["ohne_april_2025"] = ertrag(d, "pos", 0, "2025-05-01", None, c)
        o["letzte_bein2"] = {str(k.date()): v for k, v in d["bein2"].tail(16).items()}
        out["/".join(paar)] = o
    t = out["SPY/IEF"]["test"]["pos_a"]
    v = t["sharpe_t"]
    out["urteil"] = "kippt" if t["brutto_pa"] <= 0 else "haelt" if v > .5 and t["netto_pa"] > 0 else "teils"
    return out
