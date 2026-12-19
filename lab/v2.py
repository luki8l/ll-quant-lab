"""Fonds 2.0 aus REGELN.md: Motoren, gemeinsame Technik, zwölf Varianten."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import COUNTRIES, SECTORS, TEN, coin_prices, etf_prices
from .sim import Result, month_ends, simulate, sundays, week_ends
from .v1 import FROM

COL = {t: k for k, t in enumerate(TEN)}
EQUITY = {"SPY": .55, "EFA": .35, "VWO": .10}


def glass(dd: float, limit: float) -> float:
    """Je leerer das Glas, desto weniger Risiko."""
    return float(np.clip(2 * (1 + dd / limit), .25, 1.0))


@dataclass
class FundV2:
    id: str
    variant: str
    px: pd.DataFrame
    signals: list[int]
    rule_factory: object
    cost: float
    max_vol: float
    max_dd: float
    gross: float
    engines: list[str]
    version: str = "2.0"

    def run(self) -> Result:
        res = simulate(self.px, self.signals, self.rule_factory(), self.cost, gross=self.gross, aware=True)
        res.parts.columns = self.engines + ["Cash", "Kosten"]
        return res


# --- Motoren -------------------------------------------------------------------------------------------------------

def vec(d: dict[str, float]) -> np.ndarray:
    w = np.zeros(len(TEN))
    for t, x in d.items():
        w[COL[t]] = x
    return w


def unit(w: np.ndarray, cov: np.ndarray) -> np.ndarray:
    v = float(np.sqrt(w @ cov @ w))
    return w / v if v > 1e-9 else w * 0


def all_weather(cov: np.ndarray) -> np.ndarray:
    eq, sd = vec(EQUITY), np.sqrt(np.diag(cov))
    single = lambda t: vec({t: 1.0})
    boxes = [[eq, single("DBC"), single("LQD")], [single("IEF"), single("TLT"), single("TIP")], [single("TIP"), single("DBC"), single("GLD")], [eq, single("IEF"), single("TLT")]]
    return sum(unit(sum(unit(a, cov) for a in box), cov) for box in boxes) if sd.min() > 0 else eq * 0


def trend(p: np.ndarray, cash: np.ndarray, i: int, cov: np.ndarray) -> np.ndarray:
    sig = np.mean([np.sign(p[i] / p[i - min(h, i)] - cash[i] / cash[i - min(h, i)]) for h in (21, 63, 252)], axis=0)
    return sig / np.sqrt(np.diag(cov))


MIXES = {"P1": {"Allwetter": 1.0}, "P2": {"Allwetter": .7, "Trend": .3}, "P3": {"Allwetter": .5, "Trend": .5},
         "K1": {"Allwetter": 1.0}, "K2": {"Aktien": .4, "Allwetter": .3, "Trend": .3}, "K3": {"Aktien": .5, "Allwetter": .25, "Trend": .25}, "K4": {"60/40": 1.0, "Trend": .05}}


def multi_asset(variant: str) -> FundV2:
    preserve = variant.startswith("P")
    target, limit = (.045, .10) if preserve else (.095, .20)
    px = etf_prices(TEN)
    p, cash = px.to_numpy()[:, :-1], px["CASH"].to_numpy()
    r, mix = px.pct_change().to_numpy()[:, :-1], MIXES[variant]
    months = set(month_ends(px.index))

    def factory():
        state = {"u": None, "size": None}

        def rule(i: int, dd: float):
            x = r[max(1, i - 251): i + 1]
            cov = np.cov(x, rowvar=False) * 252
            fresh = i in months or state["u"] is None
            if fresh:  # Motoren nur am Monatsende neu rechnen
                rows = []
                for name, share in mix.items():
                    e = {"Aktien": lambda: vec(EQUITY), "Allwetter": lambda: all_weather(cov), "Trend": lambda: trend(p, cash, i, cov), "60/40": lambda: vec({"SPY": .6, "IEF": .4})}[name]()
                    rows.append(e * share if name == "60/40" else unit(e, cov) * share)
                state["u"] = np.array(rows)
            w = state["u"].sum(axis=0)
            short = np.cov(r[i - 19: i + 1], rowvar=False) * 252
            vol = float(np.sqrt((w @ cov @ w + w @ short @ w) / 2))
            size = target / vol * glass(dd, limit) if vol > 0 else 0.0
            size = min(size, 2.0 / np.abs(w).sum())
            if not fresh and state["size"] and abs(size / state["size"] - 1) <= .15:
                return None
            state["size"] = size
            return state["u"] * size

        return rule

    sig = [i for i in sorted(months | set(week_ends(px.index))) if i >= 200 and px.index[i] >= FROM]
    return FundV2("preserve" if preserve else "core", variant, px, sig, factory, .0010, .05 if preserve else .10, limit, 2.0, list(mix))


def equity(variant: str) -> FundV2:
    u = SECTORS + COUNTRIES
    px = etf_prices(u)
    p, cash = px.to_numpy()[:, :-1], px["CASH"].to_numpy()
    r, k = px.pct_change().to_numpy()[:, :-1], len(SECTORS)
    months, limit = set(month_ends(px.index)), .35

    def pick(i: int) -> np.ndarray:
        mom = p[i - 21] / p[i - 252] - 1
        sd = r[i - 251: i + 1].std(axis=0, ddof=1)
        out = np.zeros((2, len(u)))
        for row, (lo, hi, n, share) in enumerate([(0, k, 3, .6), (k, len(u), 5, .4)]):
            best = lo + np.argsort(-mom[lo:hi], kind="stable")[:n]
            w = 1 / sd[best] if variant == "Q2" else np.ones(n)
            w = share * w / w.sum()
            if variant == "Q3":
                w = np.where(p[i, best] / p[i - 252, best] > cash[i] / cash[i - 252], w, 0.0)
            out[row, best] = w
        return out

    def factory():
        state = {"u": None, "size": None}

        def rule(i: int, dd: float):
            fresh = i in months or state["u"] is None
            if fresh:
                state["u"] = pick(i)
            w = state["u"].sum(axis=0)
            vol = float(np.sqrt((w @ np.cov(r[i - 251: i + 1], rowvar=False) @ w + w @ np.cov(r[i - 19: i + 1], rowvar=False) @ w) / 2 * 252))
            size = (min(1.0, .18 / vol) if vol > 0 else 1.0) * glass(dd, limit)
            if not fresh and state["size"] and abs(size / state["size"] - 1) <= .15:
                return None
            state["size"] = size
            return state["u"] * size

        return rule

    sig = [i for i in sorted(months | set(week_ends(px.index))) if i >= 252 and px.index[i] >= pd.Timestamp("2008-03-31")]
    return FundV2("equity", variant, px, sig, factory, .0010, .18, limit, 1.0, ["Sektoren", "Länder"])


LOOKBACKS = (5, 10, 20, 30, 60, 90, 150, 250, 360)


def ensemble(close: np.ndarray) -> np.ndarray:
    """Anteil aktiver Ausbruchsmodelle je Tag (nur Modelle mit genug Historie)."""
    n, valid = len(close), ~np.isnan(close)
    first = int(np.argmax(valid))
    on, seen = np.zeros(n), np.zeros(n)
    for L in LOOKBACKS:
        held, stop = False, -np.inf
        for t in range(first + L - 1, n):
            win = close[t - L + 1: t + 1]
            hi, lo = win.max(), win.min()
            if held:
                stop = max(stop, (hi + lo) / 2)
                if close[t] < stop:
                    held = False
            elif close[t] >= hi:
                held, stop = True, (hi + lo) / 2
            on[t] += held
            seen[t] += 1
    return np.divide(on, seen, out=np.zeros(n), where=seen > 0)


def digital(variant: str) -> FundV2:
    px, limit = coin_prices(), .40
    c = px[["BTC-USD", "ETH-USD"]].to_numpy()
    r = px[["BTC-USD", "ETH-USD"]].pct_change(fill_method=None).to_numpy()
    sig_on = np.column_stack([ensemble(c[:, 0]), ensemble(c[:, 1])])
    eth_ok = (~np.isnan(c[:, 1])).cumsum() >= 91
    idx = px.index

    def factory():
        state = {"last": None}

        def rule(i: int, dd: float):
            share = np.array([.75, .25]) if variant == "D2" and eth_ok[i] else np.array([1.0, 0.0])
            w = np.zeros(2)
            for k in (0, 1):
                if share[k]:
                    vol = np.nanstd(r[max(1, i - 89): i + 1, k], ddof=1) * 365**.5
                    w[k] = share[k] * sig_on[i, k] * min(1.0, .25 / vol)
            w *= glass(dd, limit)
            old = state["last"]
            month = (idx[i] + pd.Timedelta(days=7)).month != idx[i].month  # letzter Sonntag im Monat
            if old is not None and not month and np.abs(w - old).sum() <= .15 * max(old.sum(), 1e-9):
                return None
            state["last"] = w
            return np.diag(w)

        return rule

    sig = [i for i in sundays(idx) if i >= 60 and idx[i] >= pd.Timestamp("2014-12-28")]
    return FundV2("digital", variant, px, sig, factory, .0025, .30, limit, 1.0, ["Bitcoin", "Ether"])


VARIANTS = {"preserve": ["P1", "P2", "P3"], "core": ["K1", "K2", "K3", "K4"], "equity": ["Q1", "Q2", "Q3"], "digital": ["D1", "D2"]}


def make(variant: str) -> FundV2:
    return {"P": multi_asset, "K": multi_asset, "Q": equity, "D": digital}[variant[0]](variant)
