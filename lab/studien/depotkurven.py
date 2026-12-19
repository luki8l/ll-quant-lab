"""Kleine Helfer für die Depot-Studien kredit, bitcoin und vorlauf."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import monatsenden


def signale(idx: pd.DatetimeIndex, ab: str) -> list[int]:
    """Monatsenden, deren nächster Handelstag im Fenster liegt. So wird am ersten Tag des Fensters gekauft."""
    return [int(i) for i in monatsenden(idx) if idx[i + 1] >= pd.Timestamp(ab)]


def monate(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def kurve(reihen: dict[str, pd.Series]) -> dict:
    """Monatskurven aus Tagesrenditen. Der erste Wert ist 100 am Ende des Monats vor dem Start."""
    m = {k: monate(r) for k, r in reihen.items()}
    start = next(iter(m.values())).index[0] - 1
    return {"start": str(start), "reihen": {k: [100.0] + (100 * (1 + x).cumprod()).round(1).tolist() for k, x in m.items()}}


def verlust(r: pd.Series, von: str, bis: str) -> float:
    """Größter Verlust zwischen zwei Schlusstagen, gerechnet vom höchsten Stand innerhalb der Spanne."""
    nav = (1 + r).cumprod()[von:bis]
    return float((nav / nav.cummax() - 1).min())


def kurz(k: dict) -> dict:
    return {a: k[a] for a in ("rendite", "vola", "sharpe", "maxdd")}


def datencheck(name: str, s: pd.Series, kalender: pd.DatetimeIndex) -> dict:
    """Erster und letzter Tag, fehlende Handelstage, Stillstand und größte Tagesbewegung. Nur fürs Protokoll."""
    k = kalender[(kalender >= s.index[0]) & (kalender <= s.index[-1])]
    r, still = s.pct_change(), s.diff().eq(0)
    d = {"erster": str(s.index[0].date()), "letzter": str(s.index[-1].date()), "tage": len(s), "doppelt": int(s.index.duplicated().sum()), "fehlt": int((~k.isin(s.index)).sum()),
         "extra": int((~s.index.isin(kalender)).sum()), "laengste_luecke": int(np.diff(s.index.to_numpy()).max() / np.timedelta64(1, "D")), "gleicher_kurs_in_folge": int(still.groupby((~still).cumsum()).sum().max()),
         "groesster_tag": f"{r.abs().idxmax().date()} {r[r.abs().idxmax()]:+.2%}"}
    print(f"Daten {name}: {d}")
    return d


def abstand(name: str, a: pd.Series, b: pd.Series) -> None:
    """Zwei Reihen, die fast gleich laufen sollten: größte Monatsabstände, um fehlende Ausschüttungen zu finden."""
    x = pd.concat([a, b], axis=1, sort=True).dropna()
    m = monate(x.iloc[:, 0].pct_change().fillna(0)) - monate(x.iloc[:, 1].pct_change().fillna(0))
    print(f"Vergleich {name}: Mittel {m.mean() * 12:+.2%} pro Jahr, Streuung je Monat {m.std():.2%}, größte Abstände " + ", ".join(f"{i} {m[i]:+.2%}" for i in m.abs().nlargest(4).index))


def ausschuettungen(name: str, bereinigt: pd.Series, roh: pd.Series) -> None:
    """Ausschüttungen aus dem Verhältnis beider Kursreihen, je Jahr Anzahl und Summe. Lücken fallen so auf."""
    f = (bereinigt / roh).dropna().pct_change()
    f = f[f > 2e-4]
    print(f"Ausschüttungen {name}: " + ", ".join(f"{j}: {len(x)}x {x.sum():.1%}" for j, x in f.groupby(f.index.year)))
