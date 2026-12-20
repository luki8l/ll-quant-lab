"""Studien 12 und 13 mit erfundenen Firmen: Zufall, eingebauter Effekt, Handrechnung."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import ausdauer as a
from lab.studien import margen as m

JAHRE = range(2010, 2026)


@pytest.fixture(autouse=True)
def wenige_zuege(monkeypatch):
    monkeypatch.setattr(a, "ZUEGE", 50)
    monkeypatch.setattr(m, "ZUEGE", 20)


def tabelle(umsatz, op):
    """Umsatz und Ergebnis als Felder Firmen x Jahre ab 2010."""
    n, t = umsatz.shape
    return pd.DataFrame({"cik": np.repeat(np.arange(n), t), "jahr": np.tile(list(JAHRE)[:t], n), "umsatz": umsatz.ravel(), "op": op.ravel(), "sic": 3500.0, "sprung": False})


def firmen(n, treue, rho=0.0, seed=1):
    """treue: Anteil dauerhafter Wachstumsunterschiede. rho: jährliche Beharrung der Marge."""
    r = np.random.default_rng(seed)
    w = .05 + .1 * (treue**.5 * r.normal(size=(n, 1)) + (1 - treue)**.5 * r.normal(size=(n, 15)))
    u = 1e9 * np.exp(np.cumsum(np.hstack([np.zeros((n, 1)), w]), axis=1))
    x = [r.normal(size=n)]
    for _ in range(15):
        x.append(rho * x[-1] + (1 - rho**2)**.5 * r.normal(size=n))
    return u, u * (.3 + .05 * np.array(x).T)


def test_ausdauer_zufall_und_effekt():
    u, _ = firmen(3000, 0.0)
    z = a.auswerten(tabelle(u, u * .1))
    assert z["urteil"] == "haelt" and all(abs(f["korrelation"]) < .06 and f["firmen"] == 3000 for f in z["bild"]["fenster"])
    assert np.allclose(z["bild"]["laeufe"]["op"], [.5**n for n in range(1, 6)], atol=.006)
    u, _ = firmen(3000, .3)
    z = a.auswerten(tabelle(u, u * .1))
    assert z["urteil"] == "kippt" and all(f["korrelation"] > .5 for f in z["bild"]["fenster"]) and z["kennzahlen"]["fuenferlauf_op"] > .08


def test_laeufe_von_hand():
    """Vier Firmen. Wachstum je Jahr: 40, 30, 10, 0 %. Median 20 %. Firma 0 verschwindet nach 2013, Firma 1 macht 2012 Verlust."""
    u = 2e8 * np.cumprod(np.hstack([np.ones((4, 1)), np.tile([[1.4], [1.3], [1.1], [1.0]], 15)]), axis=1)
    op = u * .1
    op[1, 2] = -1.0
    u[0, 4:], op[0, 4:] = np.nan, np.nan
    d = tabelle(u, op)
    o = a.ueber_median(d, a.breit(d, "op"))
    assert o.loc[0, [2011, 2012, 2013]].tolist() == [1, 1, 1] and o.loc[0].iloc[3:].isna().all()
    assert o.loc[1, [2011, 2012, 2013, 2014]].tolist() == [1, 0, 0, 1]  # 2012 gefallen, 2013 war das Vorjahr negativ
    assert o.loc[3].eq(0).all()
    z = a.auswerten(d)["bild"]["verschwunden"]
    assert z[0] == {"start": 2010, "firmen": 4, "ohne_zahlen": .25, "davon_nur_umsatz_fehlt": 1.0}


def test_margen_zufall_und_beharrung():
    # Mittel des besten Fünftels einer Normalverteilung 1,400, Median 1,282: Das Maß liegt deshalb rund 9 % über rho hoch 5.
    for rho, urteil, soll in ((0.0, "haelt", 0), (.85, "teils", .85**5 * 1.400 / 1.282), (1.0, "kippt", 1)):
        z = m.auswerten(tabelle(*firmen(3000, 0.0, rho)))
        assert z["urteil"] == urteil and abs(z["kennzahlen"]["rest5"] - soll) < .06
        assert abs(z["bild"]["korrelation"]["nach"][5]["mittel"] - rho**5) < .06


def test_margen_von_hand():
    """Zehn Firmen mit Marge 1 bis 10 %, die beste Gruppe sinkt auf 7,5 %: Vorsprung 4 Punkte, danach 2."""
    u = np.full((10, 16), 2e8)
    marge = np.tile(np.arange(1, 11)[:, None] / 100, 16)
    marge[8:, 1:] = .075
    d = tabelle(u, u * marge)
    x = m.jahrgang(d, m.breit(d, "op") / m.breit(d, "umsatz"), 2010, m.breit(d, "umsatz"))
    v = m.vorsprung(x)
    assert x.gruppe.tolist() == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4] and abs(v[0] - .04) < 1e-3 and abs(v[5] - .02) < 1e-3


def test_fairer_zufall_von_hand():
    """Zwei Startjahre: einmal immer die Hälfte, einmal alle. Gewichtet nach Firmen."""
    import pandas as pd

    from lab.studien.ausdauer import fair

    j = pd.DataFrame([{"start": 2010} | {f"j{k}": float(i % 2) for k in range(1, 6)} for i in range(6)] + [{"start": 2011} | {f"j{k}": 1.0 for k in range(1, 6)} for _ in range(2)])
    assert abs(fair(j) - (6 * .5**5 + 2) / 8) < 1e-12


def test_raus_aus_dem_obersten_fuenftel():
    import pandas as pd

    from lab.studien.margen import raus

    x = pd.DataFrame({0: range(10), 5: [9, 1, 2, 3, 4, 5, 6, 7, 8, 0]}, dtype=float).assign(gruppe=[0, 0, 1, 1, 2, 2, 3, 3, 4, 4])
    assert raus(x) == .5  # von den zwei Besten ist nur die 8 noch oben
