"""Werkzeug der Paper-Studien, ohne Netz."""
import io
import zipfile

import numpy as np
import pandas as pd

from lab.data import etf_prices
from lab.sim import month_ends, simulate
from lab.studien import werkzeug as w


def test_depot_rechnet_wie_der_simulator():
    px = etf_prices(["SPY", "IEF"])
    r, sig, ziel = px.pct_change().fillna(0), month_ends(px.index), np.array([.93, .62])
    a = simulate(px, sig, lambda i: ziel, .001, gross=2).nav
    b = (1 + w.depot(r[["SPY", "IEF"]], r["CASH"], {i: ziel for i in sig}, .001).netto).cumprod()
    assert float((a / b - 1).abs().max()) < 1e-10


def test_french_tabellen(tmp_path, monkeypatch):
    text = "Kopf\n\n  Value Weight Returns -- Monthly\n,A,B\n202001, 1.00,-99.99\n202002, 2.00, 3.00\n\n  Annual\n,A,B\n2020, 3.00, 3.00\n\nCopyright\n"
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("x.csv", text)
    monkeypatch.setattr(w, "holen", lambda *a, **k: z.getvalue())
    d = w.french("x")["Value Weight Returns -- Monthly"]
    assert d.loc["2020-02-29", "B"] == 3 and np.isnan(d.loc["2020-01-31", "B"])


def test_bloecke_und_t_wert():
    x = w.bloecke(120, 12, 2000)
    assert x.min() == 0 and x.max() == 119 and abs(np.mean(np.diff(x, axis=1) == 1) - 11 / 12) < .01
    t = [w.t_wert(np.random.default_rng(i).normal(0, 1, 400)) for i in range(200)]
    assert .85 < np.std(t) < 1.25
    assert w.kennzahlen(pd.Series([.01, -.02], pd.to_datetime(["2024-01-30", "2024-02-01"])), pd.Series(0.0, pd.to_datetime(["2024-01-30", "2024-02-01"])))["maxdd"] < -.019
