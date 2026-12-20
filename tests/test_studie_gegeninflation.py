"""Gegenrechnung inflation, nur mit erfundenen Daten und von Hand gerechneten Fällen."""
import json

import numpy as np
import pandas as pd
import pytest

from lab.studien import gegeninflation as g

P = g.P


def index_aus_raten(raten: list[float], start: str = "2005-01") -> pd.Series:
    """Preisindex, dessen Jahresrate genau den Vorgaben folgt. Das erste Jahr steht auf 100."""
    x = [100.0] * 12
    for q in raten:
        x.append(x[-12] * (1 + q))
    return pd.Series(x, pd.period_range(start, periods=len(x), freq="M"))


def test_phase_beginnt_ueber_2_und_endet_am_hoechsten():
    v = index_aus_raten([.01, .03, .04, .02, .025, .03, .05, .07, .06, .03, .019, .03])
    assert g.phasen(v) == [(P("2006-05"), P("2006-08"))]  # genau 2 % unterbricht, der erste Anlauf erreicht 5 % nie
    assert g.phasen(index_aus_raten([.01, .03, .049, .01])) == []


def test_bls_luecke_und_auffuellen():
    t = json.dumps({"status": "REQUEST_SUCCEEDED", "Results": {"series": [{"data": [
        {"year": "2025", "period": "M11", "value": "103"}, {"year": "2025", "period": "M10", "value": "-"}, {"year": "2025", "period": "M09", "value": "101"}, {"year": "2025", "period": "M13", "value": "9"}]}]}}).encode()
    s, l = g.fuellen(g.bls_lesen([t]))
    assert list(s) == [101, 102, 103] and l == ["2025-10"]
    with pytest.raises(ValueError):
        g.bls_lesen([b'{"status": "REQUEST_NOT_PROCESSED", "message": ["zu viel"]}'])


def test_real_vom_ende_des_vormonats():
    v = pd.Series([100, 101, 102, 110.0], pd.period_range("2021-01", periods=4, freq="M"))
    r = pd.Series([.5, .10, .10, .5], v.index)
    assert g.real(r, v, P("2021-02"), P("2021-03")) == pytest.approx(1.21 / 1.02 - 1)
    assert np.isnan(g.real(r.where(r.index != P("2021-03")), v, P("2021-02"), P("2021-03")))


def test_monatsschluss_nur_aus_der_letzten_woche():
    k = pd.Series([1, 2, 3, 4.0], pd.to_datetime(["2021-01-29", "2021-02-10", "2021-03-30", "2021-03-31"]))
    s = g.monatsschluss(k)
    assert s[P("2021-01")] == 1 and np.isnan(s[P("2021-02")]) and s[P("2021-03")] == 4


def test_korb_nimmt_nur_vorhandene_und_treffer_zaehlen():
    assert list(g.korb(pd.DataFrame({"a": [.1, .1], "b": [np.nan, .3]}))) == pytest.approx([.1, .2])
    x = {s: -.1 for s in g.PAPIER}
    assert g.treffer(x) == 5 and g.treffer(x | {"gold": .1, "aktien": .01}) == 5 and g.treffer(x | {s: .1 for s in g.GEWINNER}) == 10
    assert g.rangkorr({s: float(v) for s, v in g.PAPIER.items()}) == pytest.approx(1) and g.rangkorr({s: -float(v) for s, v in g.PAPIER.items()}) == pytest.approx(-1)


def test_urteil():
    assert [g.urteil(*p) for p in [(1, 1, 1), (0, 1, 1), (1, 0, 0), (1, 1, 0), (1, 0, 1)]] == ["haelt", "kippt", "kippt", "teils", "teils"]


def welt(echt: bool, seed: int = 1) -> tuple[pd.DataFrame, pd.Series]:
    idx = pd.period_range("2004-12", "2026-11", freq="M")
    inf = pd.Series(.0012, idx)
    inf[P("2007-09"):P("2008-07")] = .0070
    inf[P("2021-03"):P("2022-06")] = .0080
    rng = np.random.default_rng(seed)
    r = pd.DataFrame(rng.normal(.005, .02, (len(idx), 18)), idx, g.EINZELN + g.ROHSTOFF + g.TREND + ["BTC-USD"])
    if echt:
        hoch = (inf > .005).to_numpy()
        for s in r:
            r.loc[hoch, s] += .03 if s in g.ROHSTOFF + g.TREND + ["XLE", "GLD", "TIP"] else -.03
    r.loc[:P("2010-06"), [s for s in g.TREND if s != "RYMFX"]] = np.nan
    return r, (1 + inf).cumprod() * 100


def test_eingebauter_effekt_haelt_und_fensterzahl():
    r, v = welt(True)
    d = g.auswerten(r, v, P("2026-11"))
    k = d["kennzahlen"]
    assert d["urteil"] == "haelt" and k["phase"]["treffer"] == 10
    n = k["phase"]["monate"]
    vor, nach = len(pd.period_range("2007-05", P(d["von"]) - 1, freq="M")), len(pd.period_range(P(d["bis"]) + 1, "2026-11", freq="M"))
    assert k["fenster"]["zahl"] == vor - n + 1 + nach - n + 1 and k["fenster"]["leer"] == 0
    assert sum(k["fenster"]["verteilung"].values()) == k["fenster"]["zahl"] and len(k["schutz"]) == 9


def test_reiner_zufall_haelt_nicht():
    assert sum(g.auswerten(*welt(False, s), P("2026-11"))["urteil"] == "haelt" for s in range(8)) <= 1


def test_schutz_von_hand():
    idx = pd.period_range("2021-01", periods=3, freq="M")
    t = pd.DataFrame({"6040": [0, .10, -.10], "rohstoffe": [0, .20, 0], "trend": [0, .40, .20]}, idx)
    v = pd.Series([100, 102, 102.0], idx)
    z = {q["x"]: q for q in g.schutz(t, v, P("2021-02"), P("2021-03"), [(P("2021-02"), P("2021-02"))])}
    assert z[0]["phase1"] == pytest.approx(1.1 / 1.02 - 1) and z[20]["phase1"] == pytest.approx((1 + .8 * .1 + .2 * .3) / 1.02 - 1)
    assert z[20]["ruhig_pa"] == pytest.approx((1 - .08 + .02) ** 12 - 1) and z[0]["verlust"] == pytest.approx(-.10)


def test_freitag_und_fonds():
    w = pd.DatetimeIndex(["2021-02-26", "2022-06-24", "2022-07-01"])
    assert g.freitag(w, P("2022-06")) == 2 and g.freitag(w, P("2022-06"), False) == 1
    live = {"wochen": [str(x.date()) for x in w], "haupt": {"core": "1"}, "fonds": {"core": {"1": {"nav": [100, 99, 110]}}}}
    v = pd.Series([100.0, 110.0], pd.PeriodIndex(["2021-02", "2022-06"], freq="M"))
    assert g.unsere(live, v, P("2021-03"), P("2022-06"))["core"]["real"] == pytest.approx(0)


def test_original_zusammen_und_je_phase():
    idx = pd.period_range("1950-01", periods=5, freq="M")
    v = pd.Series([100, 101, 102.01, 102.01, 102.01], idx)
    o = g.original(pd.DataFrame({"a": [np.nan, .02, .02, .01, .01]}, idx), v, [(P("1950-02"), P("1950-03"))], P("1950-05"))["a"]
    assert o["phasen_pa"] == pytest.approx((1.02 / 1.01) ** 12 - 1) and o["sonst_pa"] == pytest.approx(1.01**12 - 1) and o["monate"] == 2
