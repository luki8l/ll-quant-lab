"""Ein einziger Simulator für Fonds, Papers und Vorwärts-Test."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd


@dataclass
class Result:
    nav: pd.Series
    weights: pd.DataFrame  # Index: Signaltag, Spalten wie Kurse (CASH zuletzt)
    turnover: float
    brake_days: int


def month_ends(idx: pd.DatetimeIndex) -> list[int]:
    m = idx.to_period("M")
    return [i for i in range(len(idx) - 1) if m[i] != m[i + 1]]


def sundays(idx: pd.DatetimeIndex) -> list[int]:
    return [i for i, d in enumerate(idx) if d.weekday() == 6]


def simulate(px: pd.DataFrame, signals: list[int], rule: Callable[[int], np.ndarray], cost: float, limit: float | None = None) -> Result:
    """rule(i) sieht nur Daten bis einschließlich i und liefert Gewichte der Risikoanlagen; der Rest ist CASH."""
    r = np.nan_to_num(px.pct_change(fill_method=None).to_numpy())
    n, due = px.shape[1], {i + 1: i for i in signals if i + 1 < len(px)}
    start = min(due)
    w, nav, peak, brake = np.zeros(n), 1.0, 1.0, False
    w[-1] = 1.0
    navs, targets, traded, braked = [], {}, 0.0, 0
    dd_at = {}
    for t in range(start, len(px)):
        if t > start:
            g = w * (1 + r[t])
            nav *= g.sum()
            w = g / g.sum()
        if t in due:
            i = due[t]
            risky = np.asarray(rule(i), float)
            assert risky.min() >= -1e-12 and risky.sum() <= 1 + 1e-9, (px.index[i], risky)
            if limit is not None:  # Bremse nach Stand am Signaltag
                dd = dd_at.get(i, 0.0)
                brake = dd <= -limit or (brake and dd < -limit / 2)
                risky = risky * (0.5 if brake else 1.0)
                braked += brake
            target = np.append(risky, 1 - risky.sum())
            vol = float(np.abs(target[:-1] - w[:-1]).sum())
            nav *= 1 - cost * vol
            traded += vol / 2
            w = target
            targets[px.index[i]] = target
        peak = max(peak, nav)
        dd_at[t] = nav / peak - 1
        navs.append(nav)
    s = pd.Series(navs, px.index[start:])
    years = max((s.index[-1] - s.index[0]).days / 365.25, 1e-9)
    return Result(s, pd.DataFrame(targets, index=px.columns).T, traded / years, braked)


def stats(nav: pd.Series, cash: pd.Series) -> dict:
    """Rendite und Drawdown aus Tageswerten, Schwankung und Sharpe Ratio aus Monatsrenditen."""
    m = nav.resample("ME").last().pct_change().dropna()
    c = cash.reindex(nav.index).resample("ME").last().pct_change().reindex(m.index).fillna(0)
    ex, dd = m - c, nav / nav.cummax() - 1
    y = (nav.index[-1] - nav.index[0]).days / 365.25
    return {"von": str(nav.index[0].date()), "bis": str(nav.index[-1].date()), "rendite": float((nav.iloc[-1] / nav.iloc[0]) ** (1 / y) - 1),
            "vola": float(m.std(ddof=1) * 12**.5), "sharpe": float(ex.mean() / ex.std(ddof=1) * 12**.5), "maxdd": float(dd.min()), "tief": str(dd.idxmin().date())}
