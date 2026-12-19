"""Eigene Rechenhelfer der Gegenprüfung, absichtlich anders gebaut als werkzeug.py."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.linalg import toeplitz


def hac_t(x: pd.Series, lags: int = 6) -> float:
    """t-Wert nach Newey-West, als quadratische Form mit Bartlett-Gewichten."""
    x = pd.Series(x).dropna().to_numpy(float)
    n, e = len(x), x - x.mean()
    g = np.maximum(0, 1 - np.arange(n) / (lags + 1))
    return float(x.sum() / np.sqrt(e @ toeplitz(g) @ e))


def einfach_t(x: pd.Series) -> float:
    x = pd.Series(x).dropna()
    return float(x.mean() / x.sem())


def zieh_zaehler(n: int, im_mittel: float, zuege: int, seed: int) -> np.ndarray:
    """Stationärer Bootstrap als Zählmatrix (zuege x n): wie oft kommt jede Zeile vor. Ring, geometrische Blöcke."""
    rng, out = np.random.default_rng(seed), np.zeros((zuege, n))
    for z in range(zuege):
        offen = n
        while offen > 0:
            l = min(int(rng.geometric(1 / im_mittel)), offen)
            a = int(rng.integers(n))
            voll, rest = divmod(l, n)
            out[z] += voll
            e = a + rest
            out[z, a:min(e, n)] += 1
            if e > n:
                out[z, :e - n] += 1
            offen -= l
    return out


def groesster_verlust(nav: pd.Series) -> float:
    return float((nav / nav.cummax() - 1).min())


def pro_jahr(nav: pd.Series) -> float:
    tage = (nav.index[-1] - nav.index[0]).days
    return float((nav.iloc[-1] / nav.iloc[0]) ** (365.25 / tage) - 1)
