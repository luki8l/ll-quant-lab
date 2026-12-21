"""Familien-Fallstudie Teil 4: Suchraum."""
from lab.kaufbar import auswahl


def test_suchraum():
    haupt, streng = auswahl(("rohstoffe",)), auswahl(("rohstoffe", "gold"))
    assert len(haupt) == 286 and len(streng) == 66
    assert all(m[3] == 0 for m in haupt) and all(m[2] == 0 and m[3] == 0 for m in streng)
    assert set(streng) <= set(haupt) and len(set(haupt)) == 286
