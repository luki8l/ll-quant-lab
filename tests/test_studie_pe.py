"""Studie 16 mit erfundenen Renditen, ohne Netz."""
import json

import numpy as np
import pandas as pd
import pytest

from lab.studien import pe
from lab.studien.werkzeug import rund

M = pd.period_range("1982-03", "2025-12", freq="M")
NULL = pd.Series(0.0, M)


def von_hand(r, zins, L, c, auf, n=48):
    """Dieselbe Rechnung mit einer Liste von Tranchen statt einem Ring. Vor dem Kauf gemessen, nach Kosten des Kaufs gebucht."""
    tranchen, cash, aus = [], 1.0, []
    for t, (x, z) in enumerate(zip(r, zins)):
        tranchen = [(alt + 1, v * (1 + x), k) for alt, v, k in tranchen]
        cash *= 1 + z + (auf / 12 if cash < 0 else 0)
        for alt, v, _ in tranchen:
            if alt == n:
                cash += v * (1 - c)
        tranchen = [y for y in tranchen if y[0] < n]
        ek = cash + sum(v for _, v, _ in tranchen)
        tranchen.append((0, ek * L / n, ek * L / n))
        cash -= ek * L / n * (1 + c)
        aus.append((cash + sum(v for _, v, _ in tranchen), cash + sum(k for _, _, k in tranchen)))
    return np.array(aus)


def test_depot_stimmt_mit_handrechnung():
    g = np.random.default_rng(3)
    r, z = pd.Series(g.normal(.01, .05, len(M)), M), pd.Series(g.uniform(0, .004, len(M)), M)
    d = pe.depot(r, z, 2.0, .005, .005, "1982-03")
    hand = von_hand([0, *r.iloc[1:]], [0, *z.iloc[1:]], 2.0, .005, .005)
    assert len(d) == len(hand) and np.allclose(d[["markt", "buch"]].to_numpy(), hand, rtol=1e-10)


def test_ohne_bewegung_bleibt_alles_gleich_und_voll_investiert():
    d = pe.depot(NULL, NULL, 2.0, 0, 0, "1982-03")
    assert np.allclose(d["markt"], 1) and np.allclose(d["buch"], 1) and d["hebel"].iloc[60] == pytest.approx(2 * 47 / 48)


def test_buchung_aendert_nur_das_bild_nicht_das_geld():
    """Nach Anstieg und langem Stillstand sind alle Gewinne verkauft, beide Buchungen treffen sich."""
    r = NULL.copy()
    r.iloc[60] = .30
    d = pe.depot(r, NULL, 1.5, 0, 0, "1982-03")
    assert d["markt"].iloc[60] > 1.4 and d["buch"].iloc[60] < 1.02 and d["buch"].iloc[130] == pytest.approx(d["markt"].iloc[130])


def test_pleite_beendet_das_depot():
    r = NULL.copy()
    r.iloc[100] = -.6
    d = pe.depot(r, NULL, 2.5, 0, 0, "1982-03")
    assert len(d) == 101 and d["markt"].iloc[-1] == 0
    x = pe.mass(d["markt"], "1986-04", "2015-06", NULL, NULL)
    assert x["rendite"] == -1 and x["pleite"] == str(M[100])


def test_urteil_und_bootstrap():
    assert [pe.urteil(a, b, .1) for a, b in ((.1, .1), (.2, .05), (.05, .2), (.05, .05))] == ["haelt", "teils", "teils", "kippt"]
    g = np.random.default_rng(1)
    sp = pd.Series(g.normal(.01, .04, 120))
    assert pe.geschafft(sp + .005, sp, .001, 500) == 1 and pe.geschafft(sp, sp, .001, 500) == 0


def dateien(schub: float, seed: int = 0):
    """Zehntel 10 ist das billigste und bringt schub Prozent pro Monat mehr als Zehntel 1."""
    g, n = np.random.default_rng(seed), len(M)
    basis, tage = g.normal(1, 4, n), M.to_timestamp(how="end").date
    return pd.concat([pd.DataFrame({"signalname": "EntMult", "port": f"{i:02d}", "date": tage, "ret": basis + schub * (i - 1) / 9 + g.normal(0, 1, n), "signallag": float(i - 25), "Nlong": 100}) for i in range(1, 11)])


DOC = pd.DataFrame({"Acronym": ["EntMult"], "Sign": [-1.0]})


def lauf(schub, b_schub):
    d = dateien(schub)
    basis = d[d["port"] == "01"].set_index(M)["ret"] / 100
    fakt = pd.DataFrame({"Mkt-RF": basis - .002, "RF": .002})
    kurs = 100 * (1 + basis + b_schub).cumprod().set_axis(M.to_timestamp(how="end").normalize())
    return pe.auswerten(d, d, DOC, basis + b_schub, basis, fakt, kurs, basis + b_schub)


def test_ganze_studie_mit_erfundenen_zahlen():
    gut, halb = lauf(1.5, .01), lauf(1.5, -.01)
    assert gut["urteil"] == "haelt" and halb["urteil"] == "teils" and [k["erfuellt"] for k in halb["kriterien"]] == [True, False]
    k = gut["kennzahlen"]
    assert k["latte"] == pytest.approx(k["sp500"]["rendite"] + .001) and len(k["regler"]["A"]) == 6 and k["geschafft"]["A"] > .9
    assert k["depots"]["A"]["buch"]["vola"] < k["depots"]["A"]["markt"]["vola"] / 2 and abs(k["depots"]["A"]["buch"]["beta"]) < .2
    assert len(gut["bild"]["kurven"]["A"]["markt"]) == 121 and gut["bild"]["kurven"]["A"]["markt"][0] == 100
    json.dumps(rund(gut), allow_nan=False)


def test_verdrehte_zehntel_fallen_auf():
    d = dateien(1.0)
    d["signallag"] *= -1
    with pytest.raises(RuntimeError, match="billigste"):
        pe.korb(d, -1.0)


def test_nachgestellter_einsatz_von_hand():
    r, z = NULL.copy(), NULL + .002
    r.iloc[1], r.iloc[2] = .1, -.5
    n = pe.nachgestellt(r, z, 2.0, .01, 0.0, "1982-03")
    erst = .2 - .002
    assert n.iloc[1] == pytest.approx(1 + erst - .01 * abs(2 - 2.2 / (1 + erst))) and n.iloc[2] == 0 and n.iloc[-1] == 0


def test_tagesverlust_von_hand():
    """Wert 2, Schulden 1. Fällt der Kurs im Monat um 30 %, bleiben 0,4 übrig: 60 % weniger, Einsatz 3,5. Am Monatsende ist alles wieder da."""
    tage = pd.to_datetime(["2015-12-31", "2016-01-15", "2016-01-29"])
    d = pd.DataFrame({"wert": 2.0, "schulden": 1.0, "markt": 1.0}, pd.period_range("2015-12", "2016-01", freq="M"))
    x = pe.taeglich(d, pd.Series([100.0, 70.0, 100.0], tage), "2016-01", "2016-01")
    assert x["maxdd"] == pytest.approx(-.6) and x["tief"] == "2016-01-15" and x["einsatz_max"] == pytest.approx(3.5) and x["tage_ueber_4"] == 0
