"""Schreibt app/public/live.json: alles, was die App über die Fonds wissen muss."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from . import journal
from .data import NAMES, ROOT, download
from .funds import FUNDS
from .sim import stats


def weekly(nav: pd.Series, weeks: pd.DatetimeIndex) -> tuple[list, list]:
    """Wochenstand und schlechtester Drawdown der Woche."""
    dd = nav / nav.cummax() - 1
    v = nav.reindex(nav.index.union(weeks)).ffill().reindex(weeks)
    worst = dd.groupby(weeks.searchsorted(dd.index)).min().reindex(range(len(weeks))).ffill()
    clean = lambda x, n: [None if pd.isna(q) else round(float(q), n) for q in x]
    return clean(v * 100, 2), clean(worst, 4)


def build() -> dict:
    out, funds = {}, {k: f() for k, f in FUNDS.items()}
    end = max(f.px.index[-1] for f in funds.values())
    weeks = pd.date_range("2007-01-05", end + pd.Timedelta(days=6), freq="W-FRI")
    for k, f in funds.items():
        a, b = f.run(), f.run_bench()
        nav, dd = weekly(a.nav, weeks)
        bnav, bdd = weekly(b.nav, weeks)
        hold = [[int(weeks.searchsorted(d + pd.Timedelta(days=1))), [round(float(x), 3) for x in w]] for d, w in zip(a.weights.index, a.weights.to_numpy())]
        fw, js = journal.forward(f), journal.entries(k)
        out[k] = {"version": f.version, "maxVola": f.max_vol, "maxDd": f.max_dd, "anlagen": [NAMES[c] for c in f.px.columns], "nav": nav, "dd": dd, "vergleichNav": bnav, "vergleichDd": bdd, "gewichte": hold,
                  "zahlen": stats(a.nav, f.px["CASH"]), "vergleich": stats(b.nav, f.bench_px["CASH"]), "umschlag": round(a.turnover, 2),
                  "live": {"eintraege": len(js), "seit": js[0]["geschrieben"][:10] if js else None, "gewichte": [js[-1]["gewichte"][c] for c in f.px.columns] if js else None, "signal": js[-1]["signal"] if js else None,
                           "tage": [str(d.date()) for d in fw.index] if fw is not None else [], "nav": [round(float(x) * 100, 3) for x in fw] if fw is not None else []}}
    return {"stand": str(end.date()), "wochen": [str(d.date()) for d in weeks], "fonds": out}


def main() -> None:
    if "--laden" in sys.argv:
        download()
    if "--journal" in sys.argv:
        print("Journal:", journal.write() or "heute kein Signaltag")
    d = build()
    p = ROOT / "app/public/live.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, separators=(",", ":")))
    for k, f in d["fonds"].items():
        z = f["zahlen"]
        print(f"{k:9s} Rendite {z['rendite']:.2%}  Vola {z['vola']:.2%} (max {f['maxVola']:.0%})  Drawdown {z['maxdd']:.2%} (max {f['maxDd']:.0%})  Journal {f['live']['eintraege']}")


if __name__ == "__main__":
    main()
