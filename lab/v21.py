"""Fonds 2.1 aus REGELN.md: Markt voll halten (Beta), 12-Monats-Trend obendrauf (Alpha), Risiko 70 zu 30."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import TEN, etf_prices
from .sim import Result, month_ends, simulate
from .v1 import FROM

ALPHA = 30 / 70
SPEC = {"preserve": ({"SPY": .25, "IEF": .75}, .05, .10, FROM), "core": ({"SPY": .60, "IEF": .40}, .10, .20, FROM), "equity": ({"ACWI": 1.0}, .18, .35, pd.Timestamp("2008-04-30"))}


@dataclass
class Stack:
    id: str
    px: pd.DataFrame
    signals: list[int]
    beta: np.ndarray
    max_vol: float
    max_dd: float
    cost: float = .0010
    gross: float = 3.0
    version: str = "2.1"
    engines: tuple = ("Markt", "Trend")

    def __post_init__(self) -> None:
        self.p = self.px.to_numpy()[:, :-1]
        self.cash = self.px["CASH"].to_numpy()
        self.r = self.px.pct_change(fill_method=None).to_numpy()[:, :-1]

    def vol(self, w: np.ndarray, i: int) -> float:
        """Wurzel aus dem Mittel der Varianzen über 252 und 20 Tage, nur mit Anlagen, die gehalten werden."""
        k = np.abs(w) > 0
        x = self.r[max(1, i - 251): i + 1][:, k] @ w[k]
        x = x[~np.isnan(x)]
        return float(np.sqrt((x.var(ddof=1) + x[-20:].var(ddof=1)) / 2 * 252))

    def decide(self, i: int) -> np.ndarray:
        """Zeilen: Markt und Trend. Spalten: Anlagen. Ohne Bremse."""
        ten = np.arange(self.p.shape[1] - len(TEN), self.p.shape[1])
        x = self.r[max(1, i - 251): i + 1][:, ten]
        cov = np.cov(x, rowvar=False) * 252
        h = min(252, i)
        sig = np.sign(self.p[i, ten] / self.p[i - h, ten] - self.cash[i] / self.cash[i - h]) / np.sqrt(np.diag(cov))
        t = np.zeros(self.p.shape[1])
        t[ten] = sig / np.sqrt(sig @ cov @ sig) * self.vol(self.beta, i) * ALPHA
        m = np.array([self.beta, t])
        m = m * min(1.0, self.max_vol / self.vol(m.sum(axis=0), i))
        return m * min(1.0, self.gross / np.abs(m.sum(axis=0)).sum())

    def weights_at(self, i: int) -> np.ndarray:
        return self.decide(i).sum(axis=0)

    def run_bench(self) -> Result:
        """Nur der Markt, monatlich auf die Quoten zurückgesetzt."""
        return simulate(self.px, self.signals, lambda i: self.beta, self.cost)

    def run(self) -> Result:
        state = {"brake": False, "days": 0}

        def rule(i: int, dd: float) -> np.ndarray:
            state["brake"] = dd <= -self.max_dd or (state["brake"] and dd < -self.max_dd / 2)
            state["days"] += state["brake"]
            return self.decide(i) * (.5 if state["brake"] else 1.0)

        res = simulate(self.px, self.signals, rule, self.cost, gross=self.gross, aware=True)
        res.brake_days = state["days"]
        res.parts.columns = [*self.engines, "Cash", "Kosten"]
        return res


def make(fid: str) -> Stack:
    beta, cap, limit, start = SPEC[fid]
    px = etf_prices(TEN)
    if "ACWI" in beta:
        px.insert(0, "ACWI", etf_prices(["ACWI"])["ACWI"].reindex(px.index))
    sig = [i for i in month_ends(px.index) if i >= 200 and px.index[i] >= start]
    return Stack(fid, px, sig, np.array([beta.get(c, 0.0) for c in px.columns[:-1]]), cap, limit)
