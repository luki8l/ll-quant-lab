import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab import journal, v1, v2, v21
from lab.build import sources
from lab.data import ROOT, coin_prices, etf_prices
from lab.funds import FUNDS, MAIN
from lab.sim import FEE, month_ends, same_risk, simulate, stats
from lab.weights import equal, hrp, inverse_variance, min_variance

rng = np.random.default_rng(0)


@pytest.fixture(scope="module")
def funds():
    return {(k, v): make() for k, versions in FUNDS.items() for v, make in versions.items()}


def test_gewichte_gueltig(funds):
    for f in funds.values():
        w = f.run().weights.to_numpy()
        assert np.allclose(w.sum(1), 1) and np.abs(w[:, :-1]).sum(1).max() <= f.gross + 1e-9
        if f.version == "1.0":
            assert w.min() >= -1e-9


RULES = [(v1, v1.preserve), (v1, v1.core), (v1, v1.digital), *[(v21, lambda k=k: v21.make(k)) for k in v21.SPEC], *[(v2, lambda v=v: v2.make(v)) for v in ("P1", "K4", "Q3", "D2")]]


@pytest.mark.parametrize("module,make", RULES)
def test_kein_blick_in_die_zukunft(module, make, monkeypatch):
    """Zukünftige Kurse verfälschen: Entscheidungen davor dürfen sich nicht ändern."""
    f = make()
    cut = f.px.index[f.signals[len(f.signals) // 2]]
    a = f.run().weights

    def spoil(real):
        def fake(*args):
            px = real(*args).copy()
            fut = px.index > cut
            px.loc[fut] = px.loc[fut] * np.exp(rng.normal(0, .05, (fut.sum(), px.shape[1])).cumsum(0))
            return px
        return fake

    for name, real in (("etf_prices", etf_prices), ("coin_prices", coin_prices)):
        if hasattr(module, name):
            monkeypatch.setattr(module, name, spoil(real))
    b = make().run().weights
    pd.testing.assert_frame_equal(a.loc[:cut], b.loc[:cut])
    assert not a.loc[a.index > cut].equals(b.loc[b.index > cut])


def test_kredit_und_leerverkauf_von_hand():
    """150 % long, 20 % short, also 30 % Kredit. Aufschlag auf Kredit und Leerverkauf."""
    idx = pd.bdate_range("2024-01-30", periods=4)
    px = pd.DataFrame({"A": [100, 100, 110, 110.0], "B": [100, 100, 90, 90.0], "CASH": [1, 1, 1.01, 1.01]}, idx)
    r = simulate(px, [0], lambda i: np.array([1.5, -.2]), 0, gross=2)
    assert r.nav.iloc[1] == pytest.approx(1 + 1.5 * .1 + .2 * .1 - .3 * .01 - FEE / 252 * (.3 + .2))


def test_quellen_ergeben_die_rendite(funds):
    for f in funds.values():
        if f.version == "2.1":
            r = f.run()
            assert sum(q["beitrag"] for q in sources(r)) == pytest.approx(stats(r.nav, f.px["CASH"])["rendite"], abs=5e-5)


def test_gleiches_risiko(funds):
    f = funds["core", "2.1"]
    b, cash = f.run_bench().nav, f.px["CASH"]
    assert stats(same_risk(b, cash, .08), cash)["vola"] == pytest.approx(.08, abs=.002)


def test_hauptversion_folgt_dem_urteil():
    v = json.loads((ROOT / "app/src/data/varianten.json").read_text())
    for k, main in MAIN.items():
        won = v["runde1"][k]["ersetzt"] or v["runde2"].get(k, {}).get("ersetzt", False)
        assert won == (main not in ("1.0", None))


def test_simulator_von_hand():
    idx = pd.bdate_range("2024-01-29", periods=6)  # Monatsletzter 31.01. ist Position 2
    px = pd.DataFrame({"A": [100, 100, 100, 100, 110, 121.0], "CASH": 1.0}, idx)
    r = simulate(px, month_ends(idx), lambda i: np.array([.5]), .01)
    assert str(r.nav.index[0].date()) == "2024-02-01"
    assert r.nav.iloc[0] == pytest.approx(1 - .01 * .5)
    assert r.nav.iloc[-1] == pytest.approx(.995 * (.5 * 1.21 + .5))


def test_bremse_halbiert():
    idx = pd.bdate_range("2024-01-01", periods=130)
    px = pd.DataFrame({"A": np.r_[np.full(30, 100.0), np.linspace(100, 60, 100)], "CASH": 1.0}, idx)
    r = simulate(px, month_ends(idx), lambda i: np.ones(1), 0, limit=.10)
    assert r.weights["A"].iloc[0] == 1 and r.weights["A"].iloc[-1] == .5 and r.brake_days > 0


def test_minvar_ist_minimal_und_hrp_gueltig():
    for _ in range(20):
        c = np.cov(rng.normal(size=(300, 10)) @ rng.normal(size=(10, 10)), rowvar=False)
        v = min_variance(c) @ c @ min_variance(c)
        for f in (hrp, inverse_variance, equal):
            w = f(c)
            assert w.min() > 0 and w.sum() == pytest.approx(1) and v <= w @ c @ w + 1e-12


def test_journal_ueberschreibt_nie(tmp_path, monkeypatch, funds):
    monkeypatch.setattr(journal, "DIR", tmp_path)
    now = datetime.combine(funds["core", "1.0"].px.index[-1] + pd.Timedelta(days=1), datetime.min.time(), timezone.utc)
    name = journal.write(now)
    before = (tmp_path / name).read_text()
    assert {(e["fonds"], e["version"]) for e in json.loads(before)["fonds"]} == set(funds)
    assert journal.write(now) is None
    (tmp_path / name).write_text(json.dumps({"fonds": [e for e in json.loads(before)["fonds"] if e["version"] == "1.0"]}))
    half = (tmp_path / name).read_text()
    second = journal.write(now)  # eine neue Version startet am selben Tag: eigene Datei, alte bleibt
    assert second != name and (tmp_path / name).read_text() == half


def test_vorwaerts_kurve_kommt_nur_aus_dem_journal(tmp_path, monkeypatch, funds):
    monkeypatch.setattr(journal, "DIR", tmp_path)
    f = funds["core", "1.0"]
    d = f.px.index[-40]
    g = {c: 0.0 for c in f.px.columns} | {"SPY": 1.0}
    (tmp_path / "a.json").write_text(json.dumps({"fonds": [{"fonds": "core", "version": "1.0", "signal": "x", "geschrieben": f"{d.date()}T01:30:00+00:00", "bremse": False, "gewichte": g}]}))
    nav = journal.forward(f)
    assert nav.index[0] == d
    assert nav.iloc[-1] == pytest.approx((1 - f.cost) * f.px["SPY"].iloc[-1] / f.px["SPY"].loc[d])


def test_signaltage():
    t = pd.Timestamp
    assert journal.is_signal_day("core", t("2027-01-29")) and not journal.is_signal_day("core", t("2027-01-28"))
    assert journal.is_signal_day("core", t("2026-12-31")) and journal.is_signal_day("digital", t("2026-12-20"))


def test_kennzahlen():
    idx = pd.bdate_range("2020-01-01", "2023-12-29")
    nav = pd.Series(np.linspace(1, 2, len(idx)), idx)
    s = stats(nav, pd.Series(1.0, idx))
    assert s["maxdd"] == 0 and s["rendite"] == pytest.approx(2 ** (1 / ((idx[-1] - idx[0]).days / 365.25)) - 1)
