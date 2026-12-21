"""Familien-Fallstudie Teil 3 mit erfundenen Daten."""
import numpy as np

from lab.entnahme import lauf as einzeln
from lab.preis import lauf, mixe


def test_alle_mixe():
    m = mixe()
    assert len(m) == 1001 and len(set(m)) == 1001 and all(sum(x) == 100 for x in m)


def test_gleich_wie_einzelrechnung():
    # Zufällige Renditen: die Rechnung für alle Varianten zugleich muss der Einzelrechnung aus lab/entnahme.py entsprechen
    g = np.random.default_rng(3)
    M, p = g.normal(0.004, 0.03, (3, 240)), g.normal(0.002, 0.003, 240)
    ok, ende = lauf(M, p, np.array([0.03, 0.05, 0.08]), 10, 0.006)
    for i, satz in enumerate([0.03, 0.05, 0.08]):
        l = [einzeln(list(M[i]), list(p), s, 120, satz, 0.006, "betrag") for s in range(121)]
        assert list(ok[i]) == [x["weg"] is None for x in l]
        assert np.allclose(ende[i], [x["ende"] for x in l], atol=1e-9)
