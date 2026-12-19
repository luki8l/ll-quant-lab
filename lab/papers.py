"""Die vier Paper-Tests aus REGELN.md. Aufruf: python -m lab.papers (schreibt app/src/data/papers.json)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .data import NAMES, ROOT, etf_prices
from .funds import FROM
from .sim import month_ends, simulate, stats
from .weights import equal, hrp, inverse_variance, min_variance

TEN = ["SPY", "EFA", "VWO", "VNQ", "DBC", "GLD", "IEF", "TLT", "LQD", "TIP"]
COST = .0010


def verdict(a: dict, b: dict) -> str:
    n = (a["sharpe"] > b["sharpe"]) + (a["maxdd"] > b["maxdd"])
    return ["kippt", "teils", "haelt"][n]


def pack(a: pd.Series, b: pd.Series, cash: pd.Series, since: str) -> dict:
    """Beide Kurven auf 100 zum Veröffentlichungstermin; Kennzahlen nur danach."""
    x, y = a.loc[since:], b.loc[since:]
    sa, sb = stats(x, cash), stats(y, cash)
    m = pd.concat([a, b], axis=1).resample("ME").last().dropna()
    base = np.array([x.iloc[0], y.iloc[0]])
    v = (m.to_numpy() / base * 100).round(1)
    return {"urteil": verdict(sa, sb), "regel": sa, "halten": sb,
            "kurve": {"start": str(m.index[0])[:7], "schnitt": since[:7], "regel": v[:, 0].tolist(), "halten": v[:, 1].tolist()}}


def faber() -> dict:
    u = ["SPY", "EFA", "IEF", "VNQ", "DBC"]
    px = etf_prices(u)
    p, me = px.to_numpy()[:, :-1], month_ends(px.index)
    k = {i: n for n, i in enumerate(me)}
    sig = [i for i in me if k[i] >= 9 and px.index[i] >= FROM]
    rule = lambda i: np.where(p[i] > p[me[k[i] - 9: k[i] + 1]].mean(axis=0), .2, 0.0)
    a, b = simulate(px, sig, rule, COST).nav, simulate(px, sig, lambda i: np.full(5, .2), COST).nav
    return pack(a, b, px["CASH"], str(a.index[0].date()))


def tsmom() -> dict:
    px = etf_prices(TEN)
    p = px.to_numpy()
    sig = [i for i in month_ends(px.index) if i >= 252]

    def rule(i):
        m = p[i] / p[i - 252] - 1
        return np.where(m[:-1] > m[-1], .1, 0.0)

    a, b = simulate(px, sig, rule, COST).nav, simulate(px, sig, lambda i: np.full(10, .1), COST).nav
    return pack(a, b, px["CASH"], "2012-06-01")


def volmanaged() -> dict:
    px = etf_prices(["SPY"])
    r = px["SPY"].pct_change()
    inv = 1 / r.groupby(px.index.to_period("M")).var()
    period = px.index.to_period("M")
    sig = [i for i in month_ends(px.index) if period[i] >= period[0] + 12]
    mean = inv.expanding().mean()
    rule = lambda i: np.array([min(1.0, inv[period[i]] / mean[period[i]])])
    a, b = simulate(px, sig, rule, COST).nav, simulate(px, sig[:1], lambda i: np.ones(1), COST).nav
    return pack(a, b, px["CASH"], "2017-09-01")


def hrp_test() -> dict:
    px = etf_prices(TEN)
    r = px.pct_change().to_numpy()[:, :-1]
    sig = [i for i in month_ends(px.index) if i >= 252]
    out, since = {}, "2016-07-01"
    for n, f in {"hrp": hrp, "ivp": inverse_variance, "minvar": min_variance, "gleich": equal}.items():
        res = simulate(px, sig, lambda i: np.clip(f(np.cov(r[i - 251: i + 1], rowvar=False)), 0, None) * (1 - 1e-12), COST)
        nav = res.nav.loc[since:]
        out[n] = stats(nav, px["CASH"]) | {"varianz": float(nav.pct_change().var(ddof=1) * 252), "gewichte": [round(float(x), 4) for x in res.weights.loc[since:, TEN].mean()]}
    sim = json.loads((ROOT / "research/hrp_simulation/mc.json").read_text())["varianz"]
    return {"urteil": "haelt" if out["hrp"]["varianz"] < out["ivp"]["varianz"] else "kippt", "methoden": out, "anlagen": [NAMES[t] for t in TEN],
            "simulation": {"gegen_ivp": sim["hrp"] / sim["ivp"] - 1, "gegen_minvar": sim["hrp"] / sim["minvar"] - 1},
            "echt": {"gegen_ivp": out["hrp"]["varianz"] / out["ivp"]["varianz"] - 1, "gegen_minvar": out["hrp"]["varianz"] / out["minvar"]["varianz"] - 1}}


def main() -> None:
    res = {"faber": faber(), "tsmom": tsmom(), "volmanaged": volmanaged(), "hrp": hrp_test()}
    path = ROOT / "app/src/data/papers.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(res, separators=(",", ":")))
    for k, v in res.items():
        print(k, v["urteil"], {a: {q: round(v[a][q], 3) for q in ("rendite", "vola", "sharpe", "maxdd")} for a in ("regel", "halten")} if "regel" in v else (v["echt"], {m: {q: round(x[q], 4) for q in ("rendite", "vola", "sharpe", "maxdd", "varianz")} for m, x in v["methoden"].items()}))


if __name__ == "__main__":
    main()
