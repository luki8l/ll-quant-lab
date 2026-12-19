"""Studie Verwässerung mit erfundenen Portfolios, ohne Netz."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import verwaesserung as v
from lab.studien.werkzeug import t_wert

SPALTEN = [f"{g} {n}" for g in ("SMALL", "ME2", "ME3", "ME4", "BIG") for n in ("NegNI", "ZeroNI", "LoNI", "HiNI")]


def daten(effekt=0.0, seed=1, gross=None, klein=None, beta=0.0):
    """Monatsrenditen: Markt plus Rauschen, NI < 0 bekommt den Effekt."""
    i = pd.date_range("1963-07-31", "2026-10-31", freq="ME")
    rng = np.random.default_rng(seed)
    f = pd.DataFrame({"Mkt-RF": rng.normal(.006, .045, len(i)), "RF": .002}, i)
    rausch = lambda sp: pd.DataFrame(rng.normal(0, .01, (len(i), len(sp))), i, sp).add(f.sum(axis=1), axis=0)
    e, g = rausch(list(v.GRUPPEN)), rausch(SPALTEN)
    e["< 0"] += effekt + beta * f["Mkt-RF"]
    for n, x in {"BIG": gross, "ME2": klein, "ME3": klein}.items():
        g[f"{n} NegNI"] += effekt if x is None else x
    return e, g, f


def test_differenzen_von_hand():
    e = pd.DataFrame({"< 0": [.03], "Hi 20": [.01]})
    g = pd.DataFrame({"BIG NegNI": [.02], "BIG HiNI": [.05], "ME2 NegNI": [.04], "ME2 HiNI": [.01], "ME3 NegNI": [.02], "ME3 HiNI": [.01]})
    assert v.differenzen(e, g).iloc[0].tolist() == pytest.approx([.02, -.03, .02])


def test_regression_passt_zu_t_wert_und_findet_alpha():
    rng = np.random.default_rng(3)
    y = rng.normal(.1, 1, 300)
    b, t = v.regression(y, np.empty((300, 0)))
    assert b[0] == pytest.approx(y.mean()) and t[0] == pytest.approx(t_wert(y, 6))
    x = rng.normal(0, 1, 5000)
    b, t = v.regression(.2 - .5 * x + rng.normal(0, .5, 5000), x[:, None])
    assert b == pytest.approx([.2, -.5], abs=.03) and t[0] > 10


def test_urteilsregel():
    assert v.urteil(.003, 2.5, .001, .002) == "haelt"
    assert v.urteil(.003, 2.5, -.001, .002) == v.urteil(.003, 2.5, .001, -.002) == v.urteil(.002, 1.5, .1, .1) == "teils"
    assert v.urteil(.001, .9, .1, .1) == v.urteil(-.001, -3, .1, .1) == v.urteil(0, 0, 0, 0) == "kippt"


def test_eingebauter_effekt_wird_gefunden():
    a = v.auswerten(*daten(.004))
    assert a["urteil"] == "haelt" and a["kennzahlen"]["test"]["monate"] == 220 and a["kennzahlen"]["original"]["monate"] == 402
    assert a["von"] == "2008-07-01" and a["bis"] == "2026-10-31"
    assert a["bild"]["differenz"]["test"]["monat"] == pytest.approx(.004, abs=.0025)
    assert v.auswerten(*daten(.004, gross=-.01))["urteil"] == "teils"


def test_mehr_marktrisiko_ist_kein_alpha():
    a = v.auswerten(*daten(0, beta=.5))["bild"]["alpha"]["test"]
    assert a["beta"] == pytest.approx(.5, abs=.05) and abs(a["monat"]) < .003


def test_reiner_zufall_wird_nicht_gefunden():
    assert sum(v.auswerten(*daten(0, seed=s))["urteil"] == "haelt" for s in range(40)) <= 3


def test_fehlender_monat_bricht_ab():
    e, g, f = daten()
    with pytest.raises(RuntimeError):
        v.auswerten(e.drop(e.index[-5]), g, f)


def test_aufbau_rechnet_prozent_in_anteile_um():
    jahre, monate = [str(j) for j in range(2006, 2027)], pd.date_range("2008-01-31", "2026-10-31", freq="ME")
    ni = pd.DataFrame({s: [99.0, 99.0] + [2.0 * k] * 19 for k, s in enumerate(v.GRUPPEN)}, jahre)
    a = v.aufbau({"Value-Weighted Average of NI": ni, "Number of Firms in Portfolios": pd.DataFrame({s: 50.0 for s in v.GRUPPEN}, monate)})
    assert a["aktienwachstum"]["Fünftel 5"] == pytest.approx(.12) and a["firmen"]["NI < 0"] == 50
