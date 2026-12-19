"""Fonds 3.0 aus REGELN.md: halb Markt, halb vier kleine unabhängige Motoren, auf eine feste Schwankung gebracht."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .data import SECTORS, TEN, coin_prices, panel, raw
from .sim import Result, month_ends, simulate, sundays
from .v1 import FROM

SPEC = {"preserve": ({"SPY": .25, "IEF": .75}, .04, .05, .10, FROM), "core": ({"SPY": .60, "IEF": .40}, .08, .10, .20, FROM), "equity": ({"ACWI": 1.0}, .12, .18, .35, pd.Timestamp("2008-04-30"))}
ENGINES = ("Trend", "Defensiv", "Zinskurve", "Gold")
MONTHS = 6  # so viele Monatssignale fließen ein, jedes ältere zählt halb so viel
STOCKS = ("SPY", "EFA", "VWO", "VNQ")


@dataclass
class House:
    id: str
    px: pd.DataFrame  # fehlende Anlagen sind leer, CASH zuletzt
    slope: np.ndarray  # zehnjähriger minus dreimonatiger Zins
    signals: list[int]
    beta: np.ndarray
    target: float
    max_vol: float
    max_dd: float
    need: int = 200  # so viele Tage Historie braucht eine Anlage
    cost: float = .0010
    gross: float = 3.0
    version: str = "3.0"
    engines: tuple = ("Markt", *ENGINES)
    _cache: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        cols = list(self.px.columns[:-1])
        self.p = self.px.to_numpy()[:, :-1]
        self.cash = self.px["CASH"].to_numpy()
        c = self.px["CASH"].pct_change(fill_method=None).fillna(0).to_numpy()[:, None]
        self.ex = np.nan_to_num(self.px.pct_change(fill_method=None).to_numpy()[:, :-1] - c)
        self.first = np.array([int(np.argmax(~np.isnan(self.p[:, k]))) if (~np.isnan(self.p[:, k])).any() else 10**9 for k in range(self.p.shape[1])])
        self.at = {t: k for k, t in enumerate(cols)}
        self.me = month_ends(self.px.index)

    # --- Hilfen -----------------------------------------------------------------------------------------------------
    def ready(self, tickers, i: int) -> np.ndarray:
        return np.array([self.at[t] for t in tickers if i - self.first[self.at[t]] >= self.need], int)

    def window(self, cols: np.ndarray, i: int) -> np.ndarray:
        return self.ex[max(1, i - 251): i + 1][:, cols]

    def vol(self, w: np.ndarray, i: int) -> float:
        """Wurzel aus dem Mittel der Varianzen über 252 und 20 Tage."""
        k = np.flatnonzero(np.abs(w) > 1e-12)
        if not len(k):
            return 0.0
        x = self.window(k, i)[max(0, int(self.first[k].max()) - max(1, i - 251)):] @ w[k]
        return float(np.sqrt((x.var() + x[-20:].var()) / 2 * 252))

    def unit(self, w: np.ndarray, i: int) -> np.ndarray:
        v = self.vol(w, i)
        return w / v if v > 0 else w * 0

    def put(self, cols, x) -> np.ndarray:
        w = np.zeros(self.p.shape[1])
        w[cols] = x
        return w

    # --- Motoren ----------------------------------------------------------------------------------------------------
    def trend(self, i: int) -> np.ndarray | None:
        k = self.ready(TEN, i)
        if len(k) < 4:
            return None
        sd = np.array([self.ex[max(1, i - 251, self.first[j] + 1): i + 1, j].std() for j in k]) * 252**.5
        sig = np.zeros(len(k))
        for h in (63, 126, 252):
            j = np.maximum(i - h, self.first[k])
            sig += np.clip((self.p[i, k] / self.p[j, k] - self.cash[i] / self.cash[j]) / (sd * (h / 252) ** .5), -1, 1) / 3
        w = self.put(k, sig / sd)
        eq = [self.at[t] for t in STOCKS if t in self.at]
        w[eq] = np.minimum(w[eq], 0)  # Aktien hält schon der Markt-Teil
        return self.unit(w, i)

    def defensive(self, i: int) -> np.ndarray | None:
        k = self.ready(SECTORS, i)
        if len(k) < 9:
            return None
        x = self.window(k, i)
        m = x.mean(axis=1)
        b = x.T @ m / (m @ m)
        z = np.argsort(np.argsort(-b, kind="stable"), kind="stable") - (len(k) - 1) / 2  # niedrige Beta vorn
        w = z / x.std(axis=0)
        long, short = (w * b)[w > 0].sum(), -(w * b)[w < 0].sum()
        return self.unit(self.put(k, np.where(w > 0, w / long, w / short)), i)  # Beta beider Seiten gleich groß

    def curve(self, i: int) -> np.ndarray | None:
        k = self.ready(("IEF", "TLT"), i)
        if len(k) < 2 or np.isnan(self.slope[i]):
            return None
        return self.unit(self.put(k, np.sign(self.slope[i]) * np.array([1.0, .5])), i)

    def gold(self, i: int) -> np.ndarray | None:
        k = self.ready(("GLD",), i)
        return self.unit(self.put(k, [1.0]), i) if len(k) else None

    def raw_engines(self, i: int) -> list:
        if i not in self._cache:
            self._cache[i] = [self.trend(i), self.defensive(i), self.curve(i), self.gold(i)]
        return self._cache[i]

    def decide(self, i: int) -> np.ndarray:
        """Zeilen: Markt und vier Motoren. Spalten: Anlagen. Ohne Bremse."""
        past = [i] + [j for j in self.me if j < i][::-1][: MONTHS - 1]
        now = self.raw_engines(i)
        rows = np.zeros((4, self.p.shape[1]))
        for n, j in enumerate(past):
            for e, w in enumerate(self.raw_engines(j)):
                if now[e] is not None and w is not None:
                    rows[e] += .5 ** (n + 1) * w
        alpha, beta = self.vol(rows.sum(axis=0), i), self.beta_at(i)
        m = np.vstack([.5 * beta / self.vol(beta, i), .5 * rows / alpha if alpha > 0 else rows * 0])
        total = m.sum(axis=0)
        return m * min(self.target / self.vol(total, i), self.gross / np.abs(total).sum())

    def beta_at(self, i: int) -> np.ndarray:
        return self.beta

    def weights_at(self, i: int) -> np.ndarray:
        return self.decide(i).sum(axis=0)

    def run_bench(self) -> Result:
        """Nur der Markt, monatlich auf die Quoten zurückgesetzt."""
        return simulate(self.px, self.signals, lambda i: self.beta_at(i), self.cost)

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


def make(fid: str) -> House:
    beta, target, cap, limit, start = SPEC[fid]
    px = panel([t for t in beta if t not in TEN] + TEN + SECTORS)
    slope = (raw("^TNX").reindex(px.index).ffill() - raw("^IRX").reindex(px.index).ffill()).to_numpy()
    sig = [i for i in month_ends(px.index) if px.index[i] >= start]
    return House(fid, px, slope, sig, np.array([beta.get(c, 0.0) for c in px.columns[:-1]]), target, cap, limit)


SPEEDS = (14, 28, 56, 112)
COIN_VOL = .40


def coin_weight(p: np.ndarray, i: int) -> float:
    """Anteil für einen Coin: mittlere Trendstärke über vier Tempi, mal Größe nach Schwankung."""
    sd = np.nanstd(p[max(1, i - 59): i + 1] / p[max(1, i - 59) - 1: i] - 1, ddof=1) * 365**.5
    s = [np.clip((p[i] / p[i - h] - 1) / (sd * (h / 365) ** .5), 0, 1) if i >= h and not np.isnan(p[i - h]) else 0.0 for h in SPEEDS]
    return float(np.mean(s) * min(1.0, COIN_VOL / sd))


@dataclass
class Coins:
    px: pd.DataFrame
    signals: list[int]
    id: str = "digital"
    max_vol: float = .30
    max_dd: float = .40
    cost: float = .0025
    gross: float = 1.0
    version: str = "3.0"
    engines: tuple = ("Bitcoin", "Ether")

    def decide(self, i: int) -> np.ndarray:
        c = self.px[["BTC-USD", "ETH-USD"]].to_numpy()
        eth = np.count_nonzero(~np.isnan(c[: i + 1, 1])) >= 120
        share = (.75, .25) if eth else (1.0, 0.0)
        return np.diag([share[k] * coin_weight(c[:, k], i) if share[k] else 0.0 for k in (0, 1)])

    weights_at = House.weights_at
    run = House.run

    def run_bench(self) -> Result:
        return simulate(self.px, self.signals[:1], lambda i: np.array([1.0, 0.0]), self.cost)


def digital() -> Coins:
    px = coin_prices()
    return Coins(px, [i for i in sundays(px.index) if i >= 60 and px.index[i] >= pd.Timestamp("2014-12-28")])
