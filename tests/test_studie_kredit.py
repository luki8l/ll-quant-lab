"""Studie kredit, nur mit erfundenen Kursen."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import kredit as k
from lab.studien import werkzeug as w
from lab.studien.depotkurven import kurve, monate, signale, verlust


def markt(aktien: float, anleihen: float, seed: int = 1, bis: str = "2026-12-18", streuung: float = 1.0) -> pd.DataFrame:
    idx = pd.bdate_range("1993-01-04", bis)
    z = np.random.default_rng(seed).normal(0, 1, (len(idx), 2)) * [.011, .003] * streuung
    return pd.DataFrame(z - z.mean(axis=0) + [aktien / 252, anleihen / 252], idx, ["aktien", "anleihen"])


def test_quote_kredit_und_kosten_von_hand():
    idx = pd.bdate_range("1996-12-30", "1997-01-06")
    r = pd.DataFrame({"aktien": [0, 0, .5, .10, 0, 0], "anleihen": [0, 0, .5, -.05, 0, 0]}, idx)
    cash = pd.Series(.001, idx)
    x = k.lauf(r, cash, k.EINSATZ * k.MIX)
    assert str(x.index[0].date()) == "1997-01-01" and x.iloc[0] == pytest.approx(-.00155)  # Kauf zum Schluss, der Sprung davor zählt nicht
    assert x.iloc[1] == pytest.approx(.93 * .10 - .62 * .05 - .55 * .001 - .55 * .005 / 252)
    assert k.lauf(r, cash, np.array([1.0, 0.0])).iloc[1] == pytest.approx(.10)


def test_urteil_folgt_der_regel():
    z = lambda a, b, c, d: {"kredit": {"rendite": a, "maxdd": b}, "aktien": {"rendite": c, "maxdd": d}}
    assert k.urteil(z(.11, -.4, .10, -.5), z(.11, 0, .10, 0))[0] == "haelt"
    assert k.urteil(z(.11, -.6, .10, -.5), z(.11, 0, .10, 0))[0] == "teils"
    assert k.urteil(z(.11, -.4, .10, -.5), z(.09, 0, .10, 0))[0] == "teils"
    assert k.urteil(z(.09, -.4, .10, -.5), z(.11, 0, .10, 0))[0] == "kippt"


def test_starke_anleihen_halten_schwache_kippen():
    cash = pd.Series(.02 / 252, markt(0, 0).index)
    gut, schlecht = k.auswerten(markt(.09, .07), cash), k.auswerten(markt(.09, .01), cash)
    assert gut["urteil"] == "haelt" and gut["kennzahlen"]["bootstrap_mehr_rendite"] > .9
    assert schlecht["urteil"] == "kippt" and schlecht["kennzahlen"]["bootstrap_mehr_rendite"] < .5
    b = gut["bild"]
    assert [round(x["rendite"], 9) for x in b["regler"]] == sorted((round(x["rendite"], 9) for x in b["regler"]), reverse=True)
    assert b["regler"][1]["rendite"] == b["einsatz"][2]["rendite"] == gut["kennzahlen"]["haupt"]["kredit"]["rendite"]
    assert b["einsatz"][0]["rendite"] == pytest.approx(gut["kennzahlen"]["haupt"]["gemischt"]["rendite"])
    assert b["kurve"]["start"] == "1996-12" and all(len(v) == 361 and v[0] == 100 for v in b["kurve"]["reihen"].values())


def test_bootstrap_bei_gleichem_depot_ist_unentschieden():
    r, rng = markt(.08, .04), np.random.default_rng(3)
    a = r["aktien"] + rng.normal(0, .002, len(r))
    b = r["aktien"] + rng.normal(0, .002, len(r))
    assert abs(k.vorne(a - a.mean(), b - b.mean()) - .5) < .06


def test_ende_ohne_aufgefuellte_kurse(monkeypatch):
    r = markt(.08, .04)
    px = (1 + r).cumprod()
    reihen = {"VFINX": px["aktien"][:"2026-11-27"], "VFITX": px["anleihen"], "SPY": px["aktien"], "IEF": px["anleihen"], "^IRX": pd.Series(4.0, r.index)}
    f = lambda t, bereinigt=True: pd.DataFrame({"Close": reihen[t]})
    monkeypatch.setattr(k, "yahoo", f)
    monkeypatch.setattr(w, "yahoo", f)
    d = k.rechnen()
    assert d["bis"] == "2026-11-27" and "27.11.2026" in d["hinweise"][0]


def test_helfer():
    idx = pd.to_datetime(["2024-01-30", "2024-01-31", "2024-02-01", "2024-02-29", "2024-03-01"])
    r = pd.Series([.1, -.5, .2, 0, 0], idx)
    assert signale(idx, "2024-02-01") == [1, 3]
    assert monate(r).round(6).tolist() == [-.45, .2, 0]
    assert kurve({"x": r}) == {"start": "2023-12", "reihen": {"x": [100.0, 55.0, 66.0, 66.0]}}
    assert verlust(r, "2024-01-30", "2024-02-01") == pytest.approx(-.5) and verlust(r, "2024-01-31", "2024-03-01") == 0
