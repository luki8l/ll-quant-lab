"""Nr. 35 Komplexität mit erfundenen Daten."""
import numpy as np

from lab.studien.komplex import GAMMA, T, Z, gewichte, hac, momentum, standardisieren, tabelle, zufall


def test_tabelle_liest_tausenderzeichen():
    roh = b'"yyyymm","Index","D12"\n"192601","1,234.5","0.5"\n"192602","NaN","0.6"\n'
    d = tabelle(roh)
    assert d.loc[192601, "index"] == 1234.5 and np.isnan(d.loc[192602, "index"])


def test_dual_gleich_primal():
    # Die duale Form muss dieselbe Vorhersage liefern wie die übliche Ridge-Formel (zI + S'S/T)^-1 S'y/T
    g = np.random.default_rng(1)
    G, y = g.normal(size=(40, 3)), g.normal(size=40)
    t, p = 30, 40
    a = gewichte(G, np.array([t]), np.random.default_rng(5), 1, p)
    W = np.random.default_rng(5).standard_normal((p // 2, 3))
    A = GAMMA * G @ W.T
    F = np.hstack([np.sin(A), np.cos(A)])
    S, sd = F[t - T : t], F[t - T : t].std(axis=0)
    S, s = S / sd, F[t] / sd
    ytr = y[t - T + 1 : t + 1]
    for i, z in enumerate(Z.values()):
        beta = np.linalg.solve(z * np.eye(p) + S.T @ S / T, S.T @ ytr / T)
        assert abs(beta @ s - a[i, 0] @ ytr) < 1e-8


def test_momentum_von_hand():
    G = np.zeros((20, 2))
    G[:, 0] = np.arange(20) % 2  # Varianz im Fenster bekannt
    y = np.arange(20, dtype=float)
    t = 15
    var = np.mean([G[t - T : t, 0].var(ddof=1), 0.0])
    erwartet = sum((12 - k) / 78 * y[t - k] for k in range(12)) / var
    assert abs(momentum(G, y, np.array([t]))[0] - erwartet) < 1e-12


def test_hac_wie_kleinste_quadrate():
    g = np.random.default_rng(2)
    x = g.normal(size=200)
    y = 0.3 + 2 * x + g.normal(size=200)
    b, t, e = hac(y, x)
    assert np.allclose(b, np.linalg.lstsq(np.column_stack([np.ones(200), x]), y, rcond=None)[0]) and t[1] > 10


def test_standardisieren():
    g = np.abs(np.random.default_rng(3).normal(size=(60, 2))) + 1
    r = np.full(60, 0.02)
    gs, rs = standardisieren(g, r)
    assert np.isnan(gs[34]).all() and np.isfinite(gs[35]).all() and abs(rs[20] - 1) < 1e-12 and np.isnan(rs[11])


def test_zufall_ist_traege():
    g = np.random.default_rng(4)
    x = np.zeros((3000, 1))
    for t in range(1, 3000):
        x[t] = 0.9 * x[t - 1] + g.normal()
    z = zufall(x, np.random.default_rng(6))
    assert abs(np.corrcoef(z[1:, 0], z[:-1, 0])[0, 1] - 0.9) < 0.03


def test_findet_eingebautes_momentum():
    # Renditen mit positiver Autokorrelation und träge Prädiktoren: die Strategie verdient im Schnitt
    g = np.random.default_rng(8)
    n = 400
    y = np.zeros(n)
    for t in range(1, n):
        y[t] = 0.3 * y[t - 1] + g.normal()
    G = np.cumsum(g.normal(size=(n, 3)), axis=0) * 0.1
    starts = np.arange(T + 1, n - 1)
    a = gewichte(G, starts, np.random.default_rng(9), 3, 400)
    train = np.stack([y[t - T + 1 : t + 1] for t in starts])
    strat = (a[0] * train).sum(axis=1) * y[starts + 1]
    assert strat.mean() > 0
