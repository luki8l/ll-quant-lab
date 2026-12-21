"""Nr. 34 Ratsche mit erfundenen Daten."""
import numpy as np

from lab.studien.ratsche import R, R_STERN, jahre, klassisch, ratsche


def test_kuerzt_nie():
    g = np.random.default_rng(7)
    a, s, p = g.normal(0.006, 0.05, 600), g.normal(0.001, 0.004, 600), g.normal(0.003, 0.004, 600)
    e = ratsche(a, s, p, np.arange(120), 480, 0.025)
    for k in range(120):
        lebt = e["real"][:, k] > 0
        assert np.all(np.diff(e["real"][lebt, k]) >= -1e-12)


def test_ratsche_greift():
    # Im ersten Monat verfünffachen sich die Aktien: danach ist die Ausgabe r* mal Depot
    a, s, p = np.array([4.0] + [0.0] * 23), np.zeros(24), np.zeros(24)
    e = ratsche(a, s, p, np.array([0]), 24, 0.025)
    w1 = e["depot"][0, 0]
    assert w1 * R_STERN > 2.5 and abs(e["real"][1, 0] * 12 - R_STERN * w1) < 1e-9


def test_ohne_kissen_alles_sicher():
    # Start bei r: der geschützte Teil ist das ganze Depot, ein Aktiencrash ändert nichts
    a, s, p = np.array([-0.5] * 12), np.zeros(12), np.zeros(12)
    e = ratsche(a, s, p, np.array([0]), 12, R)
    assert e["anteil"][0] == 0 and abs(e["depot"][-1, 0] - (100 - 12 * 100 * R / 12)) < 1e-9


def test_klassisch_von_hand():
    m, p = np.zeros(24), np.zeros(24)
    e = klassisch(m, p, np.array([0]), 24)
    assert np.allclose(e["real"][:12, 0], 4.5 / 12)
    mittel = np.mean([100 - 0.375 * j for j in range(13)])
    assert abs(e["real"][12, 0] - 0.045 * mittel / 12) < 1e-12
    assert jahre(e["real"]).shape == (2, 1)
