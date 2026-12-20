"""Studie 19, offline: Phasen, reale Renditen und Zufallsfenster von Hand nachgerechnet."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import inflation as s


def index(raten, start="2000-01-31"):
    """Preisindex aus Monatsraten."""
    return pd.Series(np.cumprod(1 + np.array(raten)), pd.date_range(start, periods=len(raten), freq="ME"))


def test_phase_beginnt_ueber_zwei_und_endet_am_hoechsten_punkt():
    cpi = index([.001] * 36 + [.006] * 14 + [.001] * 30)
    (von, bis), = s.phasen(cpi)
    j = cpi / cpi.shift(12) - 1
    assert j[von] > .02 >= j[von - pd.offsets.MonthEnd(1)] and bis == j.idxmax() and j[bis] >= .05
    assert s.phasen(index([.001] * 36 + [.003] * 14 + [.001] * 30)) == []  # 3,7 % reichen nicht


def test_laufende_phase_zaehlt_bis_zum_bisherigen_hoechststand():
    assert len(s.phasen(index([.001] * 36 + [.006] * 13))) == 1


def test_real_von_hand():
    t = pd.date_range("2020-01-31", periods=4, freq="ME")
    cpi, r = pd.Series([100, 101, 102, 110.0], t), pd.Series([.5, .1, .1, 0], t)
    assert s.real(r, cpi, t[1], t[3]) == pytest.approx(1.21 / 1.1 - 1)  # der Januar zählt nicht mit
    r.iloc[2] = np.nan
    assert np.isnan(s.real(r, cpi, t[1], t[3]))
    assert s.je_jahr(.21, 24) == pytest.approx(.1)


def test_treffer_und_rang():
    x = pd.Series(s.PAPER)
    assert s.treffer(x) == 10 and s.rang(x) == pytest.approx(1)
    assert s.treffer(-x) == 0 and s.rang(-x) == pytest.approx(-1)
    assert s.treffer(x.where(~x.index.isin(["gold", "tips"]), -.1)) == 8


def test_urteil():
    assert [s.urteilen(*x) for x in ((1, 1, 1), (1, 1, 0), (1, 0, 1), (1, 0, 0), (0, 1, 1))] == ["haelt", "teils", "teils", "kippt", "kippt"]


def welt():
    rng = np.random.default_rng(1)
    t = pd.date_range("2007-05-31", "2026-11-30", freq="ME")
    cpi = pd.Series(1.0, pd.date_range("2005-01-31", "2026-11-30", freq="ME"))
    rate = pd.Series(.0015, cpi.index)
    rate["2007-09":"2008-07"], rate["2021-03":"2022-06"] = .0055, .0058
    cpi = (1 + rate).cumprod()
    r = pd.DataFrame(rng.standard_normal((len(t), 12)) * .03, t, [*s.EINZELN, "immobilien", "bitcoin", "rohstoffe", "trend", "depot"])
    for k, v in s.PAPER.items():
        r.loc["2021-03":"2022-06", k] = v / 8 + .004
    koerbe = {"rohstoffe": pd.DataFrame({x: r["rohstoffe"] for x in ("GSG", "DBC", "DJP")}), "trend": pd.DataFrame({x: r["trend"] for x in ("A", "B", "C")})}
    return r, cpi, {"koerbe": koerbe, "fehlt": []}


def test_fenster_beruehren_die_phase_nicht():
    r, cpi, _ = welt()
    von, bis = pd.Timestamp("2021-03-31"), pd.Timestamp("2022-06-30")
    f = s.fenster(r, cpi, 16, (von, bis))
    assert all(v + pd.offsets.MonthEnd(15) < von or v > bis for v in f.von) and len(f) == len(r) - 15 - 31


def test_auswerten(monkeypatch):
    monkeypatch.setattr(s, "original", lambda cpi: {})
    r, cpi, info = welt()
    a = s.auswerten(r, cpi, info)
    assert a["von"] == "2021-03" and a["kennzahlen"]["alt"]["von"] == "2007-09" and a["kennzahlen"]["monate"] >= 12
    assert a["kriterien"][0]["erfuellt"] and a["bild"]["anlagen"]["trend"]["real"] > 0 > a["bild"]["anlagen"]["aktien"]["real"]
    assert a["kennzahlen"]["fenster_ohne_alt"] < a["kennzahlen"]["fenster"] and a["kennzahlen"]["so_gut_ohne_alt"] <= a["kennzahlen"]["fenster"]
    v = a["bild"]["versicherung"]
    assert [x["anteil"] for x in v] == [x / 100 for x in range(0, 41, 5)] and v[-1]["neu"] > v[0]["neu"]
    assert v[0]["neu"] == pytest.approx(a["bild"]["anlagen"]["depot"]["real"]) and set(a["bild"]["fonds"]) == {"preserve", "core", "equity", "digital"}
