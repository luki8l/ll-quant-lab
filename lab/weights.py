"""Gewichtungen aus einer Kovarianzmatrix: gleich, inverse Varianz, Minimum-Varianz, Hierarchical Risk Parity."""
from __future__ import annotations

import warnings

import numpy as np
from scipy.cluster.hierarchy import ClusterWarning, linkage
from scipy.optimize import nnls

warnings.filterwarnings("ignore", category=ClusterWarning)  # quadratische Distanzmatrix ist Absicht, siehe hrp()


def equal(cov):
    return np.full(len(cov), 1 / len(cov))


def inverse_variance(cov):
    w = 1 / np.diag(cov)
    return w / w.sum()


def min_variance(cov):
    """Exakt, long-only: min x'Sx - 2*1'x mit x >= 0, danach normiert."""
    L = np.linalg.cholesky(cov)
    x, _ = nnls(L.T, np.linalg.solve(L, np.ones(len(cov))))
    return x / x.sum()


def hrp(cov):
    """López de Prado (2016): Clustering, Umsortieren, rekursiv halbieren."""
    n, s = len(cov), np.sqrt(np.diag(cov))
    dist = np.sqrt((1 - np.clip(cov / np.outer(s, s), -1, 1)) / 2)
    link = linkage(dist, "single")  # wie im Original: Abstand zwischen den Distanz-Spalten

    def leaves(i):
        return [i] if i < n else leaves(int(link[i - n, 0])) + leaves(int(link[i - n, 1]))

    def var(ix):
        c = cov[np.ix_(ix, ix)]
        v = inverse_variance(c)
        return float(v @ c @ v)

    w, stack = np.ones(n), [leaves(2 * n - 2)]
    while stack:
        c = stack.pop()
        if len(c) > 1:
            a, b = c[: len(c) // 2], c[len(c) // 2:]
            share = 1 - var(a) / (var(a) + var(b))
            w[a] *= share
            w[b] *= 1 - share
            stack += [a, b]
    return w / w.sum()
