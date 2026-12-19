import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab import journal
from lab.data import coin_prices, etf_prices
from lab.funds import FUNDS
from lab.sim import month_ends, simulate, stats
from lab.weights import equal, hrp, inverse_variance, min_variance

rng = np.random.default_rng(0)


@pytest.fixture(scope="module")
def funds():
    return {k: f() for k, f in FUNDS.items()}


def test_gewichte_gueltig(funds):
    for f in funds.values():
        w = f.run().weights.to_numpy()
        assert w.min() >= -1e-9 and np.allclose(w.sum(1), 1)


def test_kein_blick_in_die_zukunft(funds, monkeypatch):
    """Zukünftige Kurse verfälschen: Entscheidungen davor dürfen sich nicht ändern."""
    for k, f in funds.items():
        cut = f.px.index[f.signals[len(f.signals) // 2]]
        a = f.run().weights.loc[:cut]
        import lab.funds as m
        make = coin_prices if k == "digital" else etf_prices
        def fake(*args):
            px = make(*args).copy()
            fut = px.index > cut
            px.loc[fut] = px.loc[fut] * np.exp(rng.normal(0, .05, (fut.sum(), px.shape[1])).cumsum(0))
            return px
        monkeypatch.setattr(m, "coin_prices" if k == "digital" else "etf_prices", fake)
        g = FUNDS[k]()
        monkeypatch.undo()
        res = g.run().weights
        pd.testing.assert_frame_equal(a, res.loc[:cut])
        assert not np.allclose(res.iloc[-1], f.run().weights.iloc[-1]) or not np.allclose(res.loc[cut:], f.run().weights.loc[cut:])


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
    now = datetime.combine(funds["core"].px.index[-1] + pd.Timedelta(days=1), datetime.min.time(), timezone.utc)
    name = journal.write(now)
    before = (tmp_path / name).read_text()
    assert {e["fonds"] for e in json.loads(before)["fonds"]} == set(FUNDS)
    journal_second = None
    try:
        journal_second = journal.write(now)
    except RuntimeError:
        pass
    assert journal_second in (None,) and (tmp_path / name).read_text() == before


def test_vorwaerts_kurve_kommt_nur_aus_dem_journal(tmp_path, monkeypatch, funds):
    monkeypatch.setattr(journal, "DIR", tmp_path)
    f = funds["core"]
    d = f.px.index[-40]
    g = {c: 0.0 for c in f.px.columns} | {"SPY": 1.0}
    (tmp_path / "a.json").write_text(json.dumps({"fonds": [{"fonds": "core", "signal": "x", "geschrieben": f"{d.date()}T01:30:00+00:00", "bremse": False, "gewichte": g}]}))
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
