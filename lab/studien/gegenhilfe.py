"""Eigene Rechenwege für die Gegenprüfung. Nutzt aus werkzeug nur die Lader."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import geldmarkt, yahoo


def kurse(tickers: list[str], bereinigt: bool = True) -> pd.DataFrame:
    """Nur Tage, an denen alle einen Kurs haben. Kein Auffüllen."""
    return pd.concat({t: yahoo(t, bereinigt)["Close"] for t in tickers}, axis=1, join="inner").dropna()


def daten(tickers: list[str]) -> dict:
    out = {}
    for t in tickers:
        d = yahoo(t)
        r = d["Close"].pct_change()
        tage = d.index.to_series().diff().dt.days
        out[t] = {"von": str(d.index[0].date()), "bis": str(d.index[-1].date()), "n": len(d), "doppelt": int(d.index.duplicated().sum()),
                  "groesste_luecke": int(tage.max()), "luecke_am": str(tage.idxmax().date()), "max": float(r.max()), "max_am": str(r.idxmax().date()),
                  "min": float(r.min()), "min_am": str(r.idxmin().date()), "gleich_vortag": int((r == 0).sum())}
    return out


def konto(p: pd.DataFrame, cash: pd.Series, quote: dict[str, float], start: str, bps: dict[str, float], aufschlag: float = .005,
          verzug: int = 1, erstkosten: bool = True) -> pd.Series:
    """Buchhaltung in Dollar: Bestände je Papier plus Konto. Umgeschichtet wird verzug Tage nach dem letzten Handelstag des Monats.

    Kauf zum Schluss des ersten Tags ab start. Minus auf dem Konto kostet T-Bills plus aufschlag. Gibt den Wert je Tag zurück.
    """
    p = p[p.index >= pd.Timestamp(start)]
    tage = p.index
    m = tage.to_period("M")
    letzter = pd.Series(tage, tage).groupby(m).transform("max") == tage  # letzter Datentag je Monat
    handel = letzter.shift(verzug, fill_value=False) if verzug else letzter
    namen = list(p.columns)
    q = pd.Series(quote)[namen]
    k = pd.Series(bps)[namen] * 1e-4
    wert = 1.0
    bestand = q * wert
    konto_ = wert - bestand.sum() - ((bestand.abs() * k).sum() if erstkosten else 0.0)
    werte = [bestand.sum() + konto_]
    vor = p.iloc[0]
    for i in range(1, len(tage)):
        t = tage[i]
        bestand = bestand * (p.iloc[i] / vor)
        vor = p.iloc[i]
        zins = cash.loc[t]
        if konto_ < 0:
            zins += aufschlag * (t - tage[i - 1]).days / 365
        konto_ *= 1 + zins
        wert = bestand.sum() + konto_
        if handel.iloc[i]:
            neu = q * wert
            konto_ = wert - neu.sum() - ((neu - bestand).abs() * k).sum()
            bestand = neu
            wert = bestand.sum() + konto_
        werte.append(wert)
    return pd.Series(werte, tage)


def kenn(w: pd.Series, cash: pd.Series, von: str | None = None) -> dict:
    """Aus einer Wertreihe: Rendite p. a., größter Verlust, Sharpe Ratio aus Monats- und aus Tagesrenditen über T-Bills."""
    if von:
        vor = w[w.index < pd.Timestamp(von)]
        w = pd.concat([vor.iloc[-1:], w[w.index >= pd.Timestamp(von)]])
    r = w.pct_change().dropna()
    c = cash.reindex(r.index)
    jahre = (w.index[-1] - w.index[0]).days / 365.25
    mr = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    mc = (1 + c).groupby(c.index.to_period("M")).prod() - 1
    e, ed = mr - mc, r - c
    dd = w / w.cummax() - 1
    return {"von": str(w.index[0].date()), "bis": str(w.index[-1].date()), "rendite": (w.iloc[-1] / w.iloc[0]) ** (1 / jahre) - 1, "endwert": w.iloc[-1] / w.iloc[0],
            "vola_m": mr.std() * 12**.5, "vola_t": r.std() * 252**.5, "sharpe_m": e.mean() / e.std() * 12**.5, "sharpe_t": ed.mean() / ed.std() * 252**.5,
            "verlust": dd.min(), "tief": str(dd.idxmin().date())}


def boot_index(n: int, block: int, zuege: int, seed: int) -> np.ndarray:
    """Kreisförmige feste Blöcke (bewusst anders als der stationäre Bootstrap im Lab)."""
    g = np.random.default_rng(seed)
    starts = g.integers(0, n, (zuege, int(np.ceil(n / block))))
    return ((starts[:, :, None] + np.arange(block)) % n).reshape(zuege, -1)[:, :n]


def nw_t(x, lags: int = 6) -> float:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    u = x - x.mean()
    s = u @ u + 2 * sum((1 - j / (lags + 1)) * (u[j:] @ u[:-j]) for j in range(1, lags + 1))
    return float(x.mean() / (s**.5 / len(x)))
