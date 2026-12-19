"""Gegenrechnung zu Nr. 7 (Versicherung), nur nach REGELN.md."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .gegenhelfer import groesster_verlust, pro_jahr
from .werkzeug import cboe, geldmarkt, yahoo


def quote_depot(s: pd.Series, c: pd.Series, w: float, start: pd.Timestamp, kosten: float = .001, anfang: bool = True) -> pd.Series:
    """Feste Quote als Stückzahlen: Aktien und Cash laufen frei, am ersten Handelstag jedes Monats (Schluss) zurück auf Quote."""
    s, c = s[start:], c[start:]
    erste = pd.Series(s.index, s.index).groupby(s.index.to_period("M")).first()
    wann = [s.index[0]] + [d for d in erste if d > s.index[0]]
    nav, teile, aktien = 1.0, [], 0.0
    for a, b in zip(wann, wann[1:] + [s.index[-1]]):
        ziel = nav * w
        handel = abs(ziel - aktien) if (a != s.index[0] or anfang) else 0
        nav -= kosten * handel
        stueck, bar = nav * w / s[a], nav * (1 - w) / c[a]
        lauf = stueck * s[a:b] + bar * c[a:b]
        teile.append(lauf if b == s.index[-1] and a != b else lauf.iloc[:-1])
        nav, aktien = float(lauf.iloc[-1]), float(stueck * s[b])
    aus = pd.concat(teile)
    aus.iloc[0] = 1.0  # Anfangskosten treffen den ersten Tag
    return aus


def rechnen() -> dict:
    p, s, spy = cboe("PPUT"), yahoo("^SP500TR", False)["Close"], yahoo("SPY")["Close"]
    p = p[~p.index.duplicated()].sort_index()
    print("PPUT", p.index[0].date(), p.index[-1].date(), len(p), "doppelt", int(p.index.duplicated().sum()))
    alle = s["2015-12-31":]
    print("Tage in SP500TR ohne PPUT:", [str(d.date()) for d in alle.index.difference(p.index)][:20], "umgekehrt:", [str(d.date()) for d in p["2015-12-31":].index.difference(s.index)][:20])
    x = pd.concat({"p": p, "s": s, "spy": spy}, axis=1)["2015-12-31":].dropna()
    r = x.pct_change().dropna()
    e = r["2016":"2018"]
    beta = float(np.polyfit(e["s"], e["p"], 1)[0])
    c = (1 + geldmarkt(x.index)).cumprod()
    aus = {"urteil": "-", "beta": beta, "beta_tage": len(e), "beta_spy": float(np.polyfit(e["spy"], e["p"], 1)[0]), "letzter": str(x.index[-1].date())}
    start = x["2018-12":"2018-12"].index[-1]
    put = x["p"][start:] / x["p"][start]
    reihen = {"pput": put, "quote": quote_depot(x["s"], c, beta, start), "quote_ohne_anfangskosten": quote_depot(x["s"], c, beta, start, anfang=False),
              "quote_spy": quote_depot(x["spy"], c, aus["beta_spy"], start), "markt": x["s"][start:] / x["s"][start], "cash": c[start:] / c[start]}
    aus["start"] = str(start.date())
    for k, v in reihen.items():
        t = v.pct_change().dropna()
        aus[k] = {"rendite": pro_jahr(v), "verlust": groesster_verlust(v), "tief": str((v / v.cummax()).idxmin().date()), "vola_tag": float(t.std() * 252**.5), "ende": float(v.iloc[-1])}
    q = reihen["quote"]
    for n in (21, 63, 126, 252):
        a = np.array([[groesster_verlust(v.iloc[i:i + n + 1]) for v in (q, put)] for i in range(len(q) - n)])
        aus[f"fenster_{n}"] = {"anteil_quote_kleiner": float((a[:, 0] > a[:, 1]).mean()), "fenster": len(a)}
    for j in ("2020", "2022"):
        aus[f"jahr_{j}"] = {k: {"verlust": groesster_verlust(v[j]), "rendite": float(v[j].iloc[-1] / v[:str(int(j) - 1)].iloc[-1] - 1)} for k, v in (("pput", put), ("quote", q), ("markt", reihen["markt"]))}
    crash = slice("2020-02-19", "2020-03-23")
    aus["crash_2020"] = {k: float(v[crash].iloc[-1] / v[crash].iloc[0] - 1) for k, v in (("pput", put), ("quote", q), ("markt", reihen["markt"]))}
    baer = slice("2022-01-03", "2022-10-12")
    aus["baer_2022"] = {k: float(v[baer].iloc[-1] / v[baer].iloc[0] - 1) for k, v in (("pput", put), ("quote", q), ("markt", reihen["markt"]))}
    t = e.join(c.pct_change().rename("c"))
    aus["beta_ueber_cash"] = float(np.polyfit(t["s"] - t["c"], t["p"] - t["c"], 1)[0])
    a, b = aus["quote"]["rendite"] > aus["pput"]["rendite"], aus["quote"]["verlust"] > aus["pput"]["verlust"]
    aus["urteil"] = ["kippt", "teils", "haelt"][a + b]
    return aus
