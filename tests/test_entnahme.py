"""Entnahme-Rechner mit erfundenen Daten."""
from lab.entnahme import auswerten, lauf


def reihen(n: int, aktien: float, preise: float = 0.0) -> dict:
    return {"aktien": [aktien] * n, "staat": [0.0] * n, "gold": [0.0] * n, "rohstoffe": [0.0] * n, "cash": [0.0] * n, "preise": [preise] * n}


def test_ohne_rendite_reicht_genau():
    # 10 % im Jahr ohne Rendite reicht genau zehn Jahre
    r = reihen(120, 0.0)
    assert lauf(r["aktien"], r["preise"], 0, 120, 0.10, 0.0, "betrag")["weg"] is None
    assert lauf(r["aktien"], r["preise"], 0, 121, 0.10, 0.0, "betrag") == {"weg": 120, "ende": 0.0, "tief": 1.0}


def test_inflation_frisst_schneller():
    r = reihen(120, 0.0, preise=0.002)
    assert lauf(r["aktien"], r["preise"], 0, 120, 0.10, 0.0, "betrag")["weg"] is not None


def test_anteil_geht_nie_aus_und_zeigt_tiefstes_einkommen():
    r = reihen(240, -0.01)
    x = lauf(r["aktien"], r["preise"], 0, 240, 0.06, 0.0, "anteil")
    assert x["weg"] is None and 0 < x["ende"] < 100 and x["tief"] < 0.2


def test_sicherer_satz_bei_fester_rendite():
    # 0 % Rendite, 20 Jahre: genau 5 % reicht, 5,1 % nicht
    r = reihen(300, 0.0)
    e = auswerten(r, [100, 0, 0, 0, 0], 0.04, 20, 0.0)
    assert e["sicher"] == 0.05 and e["sicher90"] == 0.05 and e["reicht"] == 1.0 and e["starts"] == 61


def test_kosten_senken_den_satz():
    r = reihen(400, 0.004)
    assert auswerten(r, [1, 0, 0, 0, 0], 0.04, 30, 0.01)["sicher"] < auswerten(r, [1, 0, 0, 0, 0], 0.04, 30, 0.0)["sicher"]
