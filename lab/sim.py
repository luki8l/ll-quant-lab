"""Ein einziger Simulator für Fonds, Papers und Vorwärts-Test. Kann Kredit und Leerverkauf."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

FEE = .005  # Aufschlag pro Jahr auf Kredit und Leerverkauf


@dataclass
class Result:
    nav: pd.Series
    weights: pd.DataFrame  # Index: Signaltag, Spalten wie Kurse (CASH zuletzt, negativ = Kredit)
    turnover: float
    brake_days: int
    parts: pd.DataFrame = field(default_factory=pd.DataFrame)  # Tagesbeiträge je Motor, dazu Cash und Kosten


def month_ends(idx: pd.DatetimeIndex) -> list[int]:
    m = idx.to_period("M")
    return [i for i in range(len(idx) - 1) if m[i] != m[i + 1]]


def week_ends(idx: pd.DatetimeIndex) -> list[int]:
    w = idx.to_period("W-SUN")
    return [i for i in range(len(idx) - 1) if w[i] != w[i + 1]]


def sundays(idx: pd.DatetimeIndex) -> list[int]:
    return [i for i, d in enumerate(idx) if d.weekday() == 6]


def simulate(px: pd.DataFrame, signals: list[int], rule: Callable, cost: float, limit: float | None = None, gross: float = 1.0, aware: bool = False) -> Result:
    """rule(i) sieht nur Daten bis einschließlich i und liefert Gewichte der Risikoanlagen, der Rest ist CASH.

    aware=True: rule(i, drawdown) -> None (nicht handeln) oder Matrix Motoren x Anlagen, deren Summe gehalten wird.
    """
    r = np.nan_to_num(px.pct_change(fill_method=None).to_numpy())
    n, due = px.shape[1], {i + 1: i for i in signals if i + 1 < len(px)}
    start = min(due)
    w, nav, peak, brake = np.zeros(n), 1.0, 1.0, False
    w[-1] = 1.0
    navs, targets, traded, braked, dd_at = [], {}, 0.0, 0, {}
    book, parts, names = None, [], None  # book: Gewicht je Motor und Anlage, driftet mit
    for t in range(start, len(px)):
        fee, tot, day = 0.0, 1.0, None
        if t > start:
            fee = FEE / 252 * (max(0.0, -w[-1]) + np.maximum(0, -w[:-1]).sum())
            g = w * (1 + r[t])
            tot = g.sum() - fee
            if book is not None:
                ex = r[t, :-1] - r[t, -1]
                day = np.append((book * ex).sum(axis=1), [r[t, -1], -fee])
                book = book * (1 + r[t, :-1]) / tot
            nav *= tot
            w = g / tot
            w[-1] = 1 - w[:-1].sum()
        paid = 0.0
        if t in due:
            i = due[t]
            dd = dd_at.get(i, 0.0)
            out = rule(i, dd) if aware else rule(i)
            if out is not None:
                m = np.atleast_2d(np.asarray(out, float))
                risky = m.sum(axis=0)
                assert np.abs(risky).sum() <= gross + 1e-9, (px.index[i], np.abs(risky).sum())
                if limit is not None:  # Bremse aus Version 1.0
                    brake = dd <= -limit or (brake and dd < -limit / 2)
                    risky = risky * (0.5 if brake else 1.0)
                    braked += brake
                target = np.append(risky, 1 - risky.sum())
                vol = float(np.abs(target[:-1] - w[:-1]).sum())
                paid = cost * vol
                nav *= 1 - paid
                traded += vol / 2
                w = target
                if aware:
                    book = m
                targets[px.index[i]] = target
        if aware:
            if day is None:
                day = np.zeros(len(book) + 2)
            day[-1] -= paid * tot  # Handel kostet auf das Kapital nach der Tagesbewegung
            parts.append(day)
        peak = max(peak, nav)
        dd_at[t] = nav / peak - 1
        navs.append(nav)
    s = pd.Series(navs, px.index[start:])
    years = max((s.index[-1] - s.index[0]).days / 365.25, 1e-9)
    return Result(s, pd.DataFrame(targets, index=px.columns).T, traded / years, braked, pd.DataFrame(parts, s.index) if aware else pd.DataFrame())


def stats(nav: pd.Series, cash: pd.Series) -> dict:
    """Rendite und Drawdown aus Tageswerten, Schwankung und Sharpe Ratio aus Monatsrenditen."""
    m = nav.resample("ME").last().pct_change().dropna()
    c = cash.reindex(nav.index).resample("ME").last().pct_change().reindex(m.index).fillna(0)
    ex, dd = m - c, nav / nav.cummax() - 1
    y = (nav.index[-1] - nav.index[0]).days / 365.25
    return {"von": str(nav.index[0].date()), "bis": str(nav.index[-1].date()), "rendite": float((nav.iloc[-1] / nav.iloc[0]) ** (1 / y) - 1),
            "vola": float(m.std(ddof=1) * 12**.5), "sharpe": float(ex.mean() / ex.std(ddof=1) * 12**.5), "maxdd": float(dd.min()), "tief": str(dd.idxmin().date())}


def same_risk(nav: pd.Series, cash: pd.Series, vola: float) -> pd.Series:
    """Vergleich mit Cash mischen oder mit Kredit vergrößern, bis er so stark schwankt wie der Fonds."""
    k = vola / stats(nav, cash)["vola"]
    r, c = nav.pct_change().fillna(0), cash.reindex(nav.index).pct_change().fillna(0)
    return (1 + c + k * (r - c) - max(0.0, k - 1) * FEE / 252).cumprod()
