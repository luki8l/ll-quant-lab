"""Vorwärts-Test: Entscheidungen einfrieren, bevor das Ergebnis bekannt ist."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .data import ROOT
from .funds import FUNDS
from .sim import simulate

DIR = ROOT / "journal"


def entries(fund: str, version: str) -> list[dict]:
    """Jede Version hat ihre eigene Reihe, nach Zeitpunkt sortiert."""
    found = [e for f in DIR.glob("*.json") for e in json.loads(f.read_text())["fonds"] if e["fonds"] == fund and e["version"] == version]
    return sorted(found, key=lambda e: e["geschrieben"])


def is_signal_day(fund: str, d: pd.Timestamp) -> bool:
    """Ist der letzte Kurstag ein Signaltag? Monatsende zählt, sobald der nächste Werktag im neuen Monat liegt."""
    if fund == "digital":
        return d.weekday() == 6
    n = d + pd.offsets.BDay(1)
    if n.month == 1 and n.day == 1:
        n += pd.offsets.BDay(1)
    return n.month != d.month


def forward(f) -> pd.Series | None:
    """Kurve nur aus dem Journal. Ausführung: erster Schlusskurs ab dem Tag des Eintrags."""
    plan = {}
    for e in entries(f.id, f.version):
        k = int(f.px.index.searchsorted(pd.Timestamp(e["geschrieben"][:10])))
        if 0 < k < len(f.px):
            plan[k - 1] = np.array([e["gewichte"][c] for c in f.px.columns[:-1]])
    return simulate(f.px, sorted(plan), lambda i: plan[i], f.cost, gross=f.gross + 1e-4).nav if plan else None


def write(now: datetime | None = None) -> str | None:
    now = now or datetime.now(timezone.utc)
    out = []
    for k, make in [(k, m) for k, versions in FUNDS.items() for m in versions.values()]:
        f = make()
        old = entries(k, f.version)
        last, i = f.px.index[-1], len(f.px) - 1
        if (pd.Timestamp(now.date()) - last).days > 6:
            raise RuntimeError(f"{k}: letzter Kurs {last.date()} ist zu alt für eine Entscheidung")
        if old and (not is_signal_day(k, last) or old[-1]["signal"] >= str(last.date())):
            continue
        nav = forward(f)
        dd = float(nav.iloc[-1] / nav.max() - 1) if nav is not None else 0.0
        brake = dd <= -f.max_dd or bool(old and old[-1]["bremse"] and dd < -f.max_dd / 2)
        w = f.weights_at(i) * (.5 if brake else 1.0)
        g = {c: round(float(x), 6) for c, x in zip(f.px.columns[:-1], w)}
        out.append({"fonds": k, "version": f.version, "signal": str(last.date()), "geschrieben": now.isoformat(timespec="seconds"), "start": not old, "bremse": brake, "gewichte": g | {"CASH": round(1 - sum(g.values()), 6)}})
    if not out:
        return None
    DIR.mkdir(exist_ok=True)
    path, n = DIR / f"{now:%Y-%m-%d}.json", 2
    while path.exists():  # Einträge werden nie überschrieben
        path, n = DIR / f"{now:%Y-%m-%d}_{n}.json", n + 1
    path.write_text(json.dumps({"fonds": out}, indent=1, ensure_ascii=False) + "\n")
    return path.name
