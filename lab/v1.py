"""Fondsregeln Version 1.0 aus REGELN.md. Laufen als Vergleich weiter."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import coin_prices, etf_prices
from .sim import Result, month_ends, simulate, sundays

FROM = pd.Timestamp("2006-12-29")  # erster Monatsletzter, an dem Core zehn Monatskurse für alle Anlagen hat


@dataclass
class Fund:
    id: str
    version: str
    px: pd.DataFrame
    signals: list[int]
    rule: object
    cost: float
    max_vol: float
    max_dd: float
    bench_px: pd.DataFrame
    bench: list[float]
    gross: float = 1.0

    def weights_at(self, i: int) -> np.ndarray:
        return np.asarray(self.rule(i), float)

    def run(self) -> Result:
        return simulate(self.px, self.signals, self.rule, self.cost, self.max_dd)

    def run_bench(self) -> Result:
        hold = self.id == "digital"
        sig = [i for i in (month_ends(self.bench_px.index)) if self.bench_px.index[i] >= self.px.index[self.signals[0]]]
        if hold:  # kaufen und halten
            sig = [self.signals[0]]
        else:
            sig = [self.signals[0] if self.bench_px.index.equals(self.px.index) else self.bench_px.index.get_loc(self.px.index[self.signals[0]])] + sig[1:]
        return simulate(self.bench_px, sig, lambda i: np.array(self.bench), self.cost)


def preserve() -> Fund:
    u = ["SPY", "EFA", "IEF", "TIP", "LQD", "GLD"]
    px = etf_prices(u)
    p, r = px.to_numpy(), px.pct_change().to_numpy()[:, :-1]

    def rule(i: int) -> np.ndarray:
        x = r[i - 251: i + 1]
        iv = 1 / x.std(axis=0, ddof=1)
        w = iv / iv.sum()
        mom = p[i] / p[i - 252] - 1
        w = np.where(mom[:-1] > mom[-1], w, 0.0)
        vol = float(np.sqrt(w @ np.cov(x, rowvar=False) @ w * 252))
        return w * min(1.0, .05 / vol) if vol > 0 else w

    sig = [i for i in month_ends(px.index) if i >= 252 and px.index[i] >= FROM]
    return Fund("preserve", "1.0", px, sig, rule, .0010, .05, .10, etf_prices(["SPY", "IEF"]), [.25, .75])


def core() -> Fund:
    q = {"SPY": .35, "EFA": .15, "VWO": .10, "IEF": .20, "GLD": .10, "VNQ": .05, "DBC": .05}
    px = etf_prices(list(q))
    p, me = px.to_numpy()[:, :-1], month_ends(px.index)
    pos = {i: k for k, i in enumerate(me)}
    base = np.array(list(q.values()))

    def rule(i: int) -> np.ndarray:
        # Am laufenden Monatsende zählt der Kurs des Signaltags als jüngster Monatskurs.
        k = pos.get(i, len([j for j in me if j < i]))
        last = [j for j in me[:k] if j < i][-9:] + [i]
        return np.where(p[i] > p[last].mean(axis=0), base, 0.0)

    sig = [i for k, i in enumerate(me) if k >= 9 and px.index[i] >= FROM]
    return Fund("core", "1.0", px, sig, rule, .0010, .10, .20, etf_prices(["SPY", "IEF"]), [.60, .40])


def digital() -> Fund:
    px = coin_prices()
    eth_ok = px["ETH-USD"].notna().cumsum().to_numpy() >= 90
    r = px[["BTC-USD", "ETH-USD"]].pct_change(fill_method=None).fillna(0).to_numpy()
    mix = np.where(eth_ok[:, None], [.75, .25], [1.0, 0.0])
    basket = (r * mix).sum(axis=1)

    def rule(i: int) -> np.ndarray:
        if np.prod(1 + basket[i - 27: i + 1]) - 1 <= 0:
            return np.zeros(2)
        vol = basket[i - 59: i + 1].std(ddof=1) * 365**.5
        return mix[i] * min(1.0, .30 / vol)

    sig = [i for i in sundays(px.index) if i >= 60 and px.index[i] >= pd.Timestamp("2014-12-28")]
    return Fund("digital", "1.0", px, sig, rule, .0025, .30, .40, px[["BTC-USD", "CASH"]], [1.0])

