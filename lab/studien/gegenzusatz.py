"""Gegenprüfung: einzelne Sätze der Beiträge zu Nr. 7 und 8 nachgerechnet."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .gegenhelfer import einfach_t, groesster_verlust, hac_t, pro_jahr
from .gegenversicherung import quote_depot
from .werkzeug import cboe, french, geldmarkt, yahoo


def alpha(y: pd.Series, x: pd.Series, lags: int = 6) -> dict:
    """Alpha mit Newey-West, gerechnet über das Residuum der Konstante (Frisch, Waugh, Lovell)."""
    y, x = y.align(x, join="inner")
    b = np.cov(y, x)[0, 1] / x.var()
    e = y - y.mean() - b * (x - x.mean())
    w = 1 - x.mean() * (x - x.mean()) / ((x - x.mean())**2).mean()  # Einfluss jedes Monats auf das Alpha
    u = (w * e).to_numpy()
    s = u @ u + 2 * sum((1 - k / (lags + 1)) * (u[k:] @ u[:-k]) for k in range(1, lags + 1))
    a = float(y.mean() - b * x.mean())
    return {"alpha": a, "t": float(a * len(y) / s**.5), "beta": float(b)}


def rechnen() -> dict:
    aus: dict = {"urteil": "-"}
    t = french("Portfolios_Formed_on_NI_CSV.zip")["Value Weighted Returns -- Monthly"]
    f = next(iter(french("F-F_Research_Data_Factors_CSV.zip").values()))
    v = slice("2008-07", "2026-10")
    t, f = t[v], f[v]
    m = f["Mkt-RF"] + f["RF"]
    g = ["< 0", "ZERO", "Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"]
    aus["gegen_markt"] = {s: {"pro_jahr": float((t[s] - m).mean() * 12), "t": hac_t(t[s] - m)} | {f"capm_{k}": z for k, z in alpha(t[s] - f["RF"], f["Mkt-RF"]).items()} for s in g}
    aus["gegen_hoechstes_fuenftel"] = {s: {"pro_monat": float((t[s] - t["Hi 20"]).mean()), "t": hac_t(t[s] - t["Hi 20"])} for s in g[:-1]}
    aus["wenig_gegen_rueckkauf"] = {"pro_jahr": float((t["Lo 20"] - t["< 0"]).mean() * 12), "t": hac_t(t["Lo 20"] - t["< 0"])}
    aus["alpha_differenz"] = alpha(t["< 0"] - t["Hi 20"], f["Mkt-RF"])

    p, s = cboe("PPUT"), yahoo("^SP500TR", False)["Close"]
    x = pd.concat({"p": p, "s": s}, axis=1)["1989-12-29":].dropna()
    c = (1 + geldmarkt(x.index)).cumprod()
    w = .7166
    lauf = lambda von, bis: (x["p"][von:bis], quote_depot(x["s"][:bis], c[:bis], w, pd.Timestamp(von)), x["s"][von:bis])
    for name, (von, bis) in {"ab_2018-12-31": ("2018-12-31", "2026-12-18"), "ab_2019-01-02": ("2019-01-02", "2026-12-18"), "ab_2020-05": ("2020-04-30", "2026-12-18"), "bis_2020-02-19": ("2018-12-31", "2020-02-19"), "1990_2018": ("1989-12-29", "2018-12-31")}.items():
        q = dict(zip(("put", "weniger", "voll"), lauf(von, bis)))
        e = {k: {"rendite": pro_jahr(z), "verlust": groesster_verlust(z)} for k, z in q.items()}
        mo = {k: z.groupby(z.index.to_period("M")).last().pct_change().dropna() for k, z in q.items()}
        cm = c.groupby(c.index.to_period("M")).last().pct_change()
        for k in q:
            r = mo[k] - cm.reindex(mo[k].index)
            e[k]["sharpe"] = float(r.mean() / r.std() * 12**.5)
        r = q["put"].pct_change().dropna(), q["voll"].pct_change().dropna()
        e["beta_put"] = float(np.polyfit(r[1], r[0], 1)[0])
        d = mo["weniger"] - mo["put"]
        e["t_differenz"] = hac_t(d)
        aus[name] = e
        # Kalendermonate statt gleitender Fenster: kleinerer größter Verlust innerhalb des Monats
        vm = pd.DataFrame({k: z.groupby(z.index.to_period("M")).apply(lambda y: (y / y.cummax() - 1).min()) for k, z in q.items()})
        aus[name]["kalendermonate_weniger_besser"] = float((vm["weniger"] > vm["put"]).mean())
        gefallen = mo["voll"] < 0
        aus[name]["minusmonate_weniger_besser"] = float((mo["weniger"] > mo["put"])[gefallen].mean())
    return aus
