"""Schreibt app/public/live.json: alles, was die App über die Fonds wissen muss."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from . import journal
from .data import NAMES, ROOT, download
from .funds import FUNDS, MAIN
from .sim import Result, same_risk, stats


def weekly(nav: pd.Series, weeks: pd.DatetimeIndex) -> tuple[list, list]:
    """Wochenstand und schlechtester Drawdown der Woche."""
    dd = nav / nav.cummax() - 1
    v = nav.reindex(nav.index.union(weeks)).ffill().reindex(weeks)
    worst = dd.groupby(weeks.searchsorted(dd.index)).min().reindex(range(len(weeks))).ffill()
    clean = lambda x, n: [None if pd.isna(q) else round(float(q), n) for q in x]
    return clean(v * 100, 2), clean(worst, 4)


def sources(r: Result) -> list[dict]:
    """Rendite pro Jahr zerlegt nach Quelle. Nach Carino verkettet, damit die Teile genau die Rendite ergeben."""
    if r.parts.empty:
        return []
    parts = r.parts.iloc[1:]  # Tag 0 ist nur der Einstieg, die Rendite zählt ab da
    day = parts.sum(axis=1)
    k = np.where(day.abs() < 1e-12, 1.0, np.log1p(day) / day.where(day.abs() >= 1e-12, 1.0))
    logs = parts.mul(k, axis=0).sum()
    years = (r.nav.index[-1] - r.nav.index[0]).days / 365.25
    total = logs.sum() / years
    return [{"name": n, "beitrag": round(float(x / years * np.expm1(total) / total), 5)} for n, x in logs.items()]


def fund(f, weeks: pd.DatetimeIndex) -> dict:
    a, b, cash = f.run(), f.run_bench(), f.px["CASH"]
    nav, dd = weekly(a.nav, weeks)
    bnav, bdd = weekly(b.nav, weeks)
    equal = same_risk(b.nav, cash, stats(a.nav, cash)["vola"])
    hold = [[int(weeks.searchsorted(d + pd.Timedelta(days=1))), [round(float(x), 3) for x in w]] for d, w in zip(a.weights.index, a.weights.to_numpy())]
    fw, js, z = journal.forward(f), journal.entries(f.id, f.version), stats(a.nav, cash)
    return {"version": f.version, "maxVola": f.max_vol, "maxDd": f.max_dd, "anlagen": [NAMES[c] for c in f.px.columns], "nav": nav, "dd": dd, "vergleichNav": bnav, "vergleichDd": bdd, "gleichNav": weekly(equal, weeks)[0], "gewichte": hold,
            "zahlen": z, "vergleich": stats(b.nav, cash), "gleichesRisiko": stats(equal, cash), "umschlag": round(a.turnover, 2), "quellen": sources(a),
            "live": {"eintraege": len(js), "seit": js[0]["geschrieben"][:10] if js else None, "gewichte": [js[-1]["gewichte"][c] for c in f.px.columns] if js else None, "signal": js[-1]["signal"] if js else None,
                     "tage": [str(d.date()) for d in fw.index] if fw is not None else [], "nav": [round(float(x) * 100, 3) for x in fw] if fw is not None else []}}


def build() -> dict:
    funds = {k: {v: make() for v, make in versions.items()} for k, versions in FUNDS.items()}
    end = max(f.px.index[-1] for versions in funds.values() for f in versions.values())
    weeks = pd.date_range("2007-01-05", end + pd.Timedelta(days=6), freq="W-FRI")
    out = {k: {v: fund(f, weeks) for v, f in versions.items()} for k, versions in funds.items()}
    return {"stand": str(end.date()), "wochen": [str(d.date()) for d in weeks], "haupt": MAIN, "fonds": out}


def main() -> None:
    if "--laden" in sys.argv:
        download()
    if "--journal" in sys.argv:
        print("Journal:", journal.write() or "heute kein Signaltag")
    d = build()
    p = ROOT / "app/public/live.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, separators=(",", ":")))
    for k, versions in d["fonds"].items():
        for v, f in versions.items():
            z, g = f["zahlen"], f["gleichesRisiko"]
            print(f"{k:9s}{v}  Rendite {z['rendite']:.2%}  Vola {z['vola']:.2%}  Sharpe {z['sharpe']:.3f}  Drawdown {z['maxdd']:.2%} (max {f['maxDd']:.0%})  | Vergleich {f['vergleich']['rendite']:.2%}, bei gleichem Risiko {g['rendite']:.2%}  | Journal {f['live']['eintraege']}  {[(q['name'], round(100 * q['beitrag'], 2)) for q in f['quellen']]}")


if __name__ == "__main__":
    main()
