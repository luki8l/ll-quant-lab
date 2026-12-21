"""Familien-Fallstudie mit erfundenen Daten."""
from lab.fallstudie import krise, waehlen


def test_krise_ohne_rendite_zieht_nur_entnahmen_ab():
    x = krise([0.0] * 24, [0.0] * 24, 0, 12, 0.12, 0.0)
    assert abs(x["tief"] - 88.0) < 1e-9 and x["wann"] == 12 and x["monate"] == 12


def test_krise_zaehlt_nur_vorhandene_monate():
    x = krise([0.0] * 10, [0.0] * 10, 4, 60, 0.0, 0.0)
    assert x["monate"] == 6 and x["tief"] == 100.0


def k(name, aktien, z1, z2, erhalten, reicht=1.0, tief=80.0):
    return {"name": name, "mix": [aktien, 100 - aktien, 0, 0, 0], "ziel1": z1, "ziel2": z2, "erhalten": erhalten, "reicht": reicht, "krisentief": tief}


def test_regel_bei_gleichstand_weniger_aktien():
    assert waehlen([k("A", 80, True, True, 0.70), k("B", 60, True, True, 0.695), k("C", 100, True, False, 0.9)]) == ("B", "beide")


def test_regel_ohne_beide_ziele():
    assert waehlen([k("A", 80, False, True, 0.5, reicht=0.97), k("B", 60, False, True, 0.6, reicht=0.99)]) == ("B", "nur_ziel2")
    assert waehlen([k("A", 80, False, False, 0.5, tief=50), k("B", 60, False, False, 0.6, tief=60)]) == ("B", "keiner")
