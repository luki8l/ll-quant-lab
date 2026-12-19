"""Auswahl und Prüfung der Fonds 2.0 und 2.1 nach REGELN.md. Ergebnis: app/src/data/varianten.json."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import v1, v21
from .data import ROOT
from .sim import stats
from .v2 import VARIANTS, make

SPLIT = {"preserve": "2016-12-31", "core": "2016-12-31", "equity": "2016-12-31", "digital": "2020-12-31"}


def bench_nav(fid: str) -> pd.Series:
    return (v21.make("equity") if fid == "equity" else getattr(v1, fid)()).run_bench().nav


def three(nav: pd.Series, cash: pd.Series, split: str) -> dict:
    s = pd.Timestamp(split)
    return {"alt": stats(nav[:s], cash), "neu": stats(nav[s:], cash), "ganz": stats(nav, cash)}


def choose(rows: dict[str, dict], limit: float) -> str:
    ok = [v for v, r in rows.items() if r["alt"]["maxdd"] >= -limit]
    return max(ok, key=lambda v: rows[v]["alt"]["sharpe"]) if ok else max(rows, key=lambda v: rows[v]["alt"]["maxdd"])


def edge(a: pd.Series, b: pd.Series, cash: pd.Series, draws: int = 10_000, block: int = 12) -> dict:
    """Stationärer Bootstrap über gemeinsame Monatsrenditen: wie sicher ist der Vorsprung in der Sharpe Ratio?"""
    m = pd.concat([a, b, cash], axis=1, keys=["a", "b", "c"], sort=True).dropna().resample("ME").last().pct_change().dropna()
    x, n, g = np.column_stack([m["a"] - m["c"], m["b"] - m["c"]]), len(m), np.random.default_rng(1)
    idx = np.empty((draws, n), int)
    idx[:, 0] = g.integers(n, size=draws)
    for t in range(1, n):
        idx[:, t] = np.where(g.random(draws) < 1 / block, g.integers(n, size=draws), (idx[:, t - 1] + 1) % n)
    s = x[idx]
    sr = s.mean(axis=1) / s.std(axis=1, ddof=1) * 12**.5
    d = sr[:, 0] - sr[:, 1]
    return {"vorne": float((d > 0).mean()), "von": float(np.quantile(d, .05)), "bis": float(np.quantile(d, .95))}


def round_one() -> dict:
    out = {}
    for fid, variants in VARIANTS.items():
        funds = {v: make(v) for v in variants}
        runs = {v: f.run() for v, f in funds.items()}
        f0, split = funds[variants[0]], SPLIT[fid]
        cash = f0.px["CASH"]
        rows = {v: three(r.nav, cash, split) | {"umschlag": r.turnover} for v, r in runs.items()}
        pick = choose(rows, f0.max_dd)
        start = runs[pick].nav.index[0]
        bench = three(bench_nav(fid)[start:], cash, split)
        old = None if fid == "equity" else three(getattr(v1, fid)().run().nav[start:], cash, split)
        better = rows[pick]["neu"]["sharpe"] >= bench["neu"]["sharpe"] if old is None else rows[pick]["neu"]["sharpe"] > old["neu"]["sharpe"]
        holds = rows[pick]["ganz"]["maxdd"] >= -f0.max_dd
        out[fid] = {"split": split, "grenze": f0.max_dd, "varianten": rows, "wahl": pick, "vergleich": bench, "v1": old, "sharpe_ok": bool(better), "verlust_ok": bool(holds), "ersetzt": bool(better and holds)}
    return out


def round_two() -> dict:
    out = {}
    for fid in ("preserve", "core", "equity"):
        f = v21.make(fid)
        r, b, cash, split = f.run(), f.run_bench().nav, f.px["CASH"], SPLIT[fid]
        new, bench = three(r.nav, cash, split), three(b, cash, split)
        old = None if fid == "equity" else stats(getattr(v1, fid)().run().nav[r.nav.index[0]:], cash)["sharpe"]
        better = new["ganz"]["sharpe"] > max(bench["ganz"]["sharpe"], -np.inf if old is None else old)
        holds = new["ganz"]["maxdd"] >= -f.max_dd
        out[fid] = {"grenze": f.max_dd, "v21": new, "vergleich": bench, "vorsprung": edge(r.nav, b, cash), "sharpe_ok": bool(better), "verlust_ok": bool(holds), "ersetzt": bool(better and holds)}
    return out


def main() -> dict:
    out = {"runde1": round_one(), "runde2": round_two()}
    (ROOT / "app/src/data/varianten.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    return out


if __name__ == "__main__":
    for name, part in main().items():
        for fid, o in part.items():
            print(name, fid, o.get("wahl", "2.1"), "Sharpe ok", o["sharpe_ok"], "Verlust ok", o["verlust_ok"], "ersetzt", o["ersetzt"], {k: round(v, 3) for k, v in o.get("vorsprung", {}).items()})
