"""Gegenrechnung Nr. 41 mit erfundenen Kerzen, ohne Netz."""
import io

import numpy as np
import pandas as pd
import pytest

from lab.studien import gegenibsschluss as g


def kerzen(tag: str, kurse: dict[int, float], n0: float = 100.0) -> pd.DataFrame:
    """Eine Kerze je Minute von 9:30 bis 15:59 New York, kurse setzt einzelne Minuten."""
    ts = pd.date_range(f"{tag} 09:30", f"{tag} 15:59", freq="min", tz="America/New_York")
    c = np.full(len(ts), n0)
    for m, x in kurse.items():
        c[m - 570] = x
    return pd.DataFrame({"ts": ts.tz_convert("UTC"), "open": c, "high": c, "low": c, "close": c})


def bytes_(d: pd.DataFrame) -> bytes:
    b = io.BytesIO()
    d.to_parquet(b)
    return b.getvalue()


def test_kalender():
    h = g.halbe_tage(2016, 2026)
    for d in ("2016-11-25", "2017-07-03", "2018-12-24", "2019-07-03", "2024-11-29", "2025-12-24", "2026-11-27"):
        assert pd.Timestamp(d) in h
    for d in ("2020-07-03", "2021-12-24", "2026-07-03", "2016-07-01"):
        assert pd.Timestamp(d) not in h


def test_stand_sommer_winter_und_kein_blick_nach_vorn():
    for tag in ("2024-01-16", "2024-07-16", "2024-03-12"):
        a = g.minuten(bytes_(kerzen(tag, {600: 110, 700: 90, 949: 91, 950: 50, 959: 200})))
        s = g.stand(a, 950).iloc[0]
        assert (s["n"], s["hoch"], s["tief"], s["kurs"], s["zuletzt"]) == (380, 110, 90, 91, 949)
        assert s["ibs"] == pytest.approx(.05) and s["ok"]
        assert g.stand(a, 951)["kurs"].iloc[0] == 50


def test_alte_oder_wenige_kerzen_fallen_weg():
    a = g.minuten(bytes_(kerzen("2024-01-16", {600: 110, 700: 90})))
    assert g.stand(a[a["min"] <= 940], 950)["ok"].iloc[0]
    assert not g.stand(a[a["min"] <= 939], 950)["ok"].iloc[0]
    assert not g.stand(a[a["min"] >= 851], 950)["ok"].iloc[0]
    assert not g.stand(g.minuten(bytes_(kerzen("2024-01-16", {}))), 950)["ok"].iloc[0]


def test_depot_von_hand():
    i = pd.date_range("2024-01-01", periods=5)
    ok = pd.DataFrame({"a": [1, 1, 1, 0, 1], "b": [1, 1, 1, 0, 0]}, i).astype(bool)
    sig = pd.DataFrame({"a": [1, 1, 0, 1, 1], "b": [0, 1, 0, 0, 1]}, i).astype(bool)
    r = pd.DataFrame({"a": [.02, -.01, .05, .5, .03], "b": [.07, .04, .05, .5, np.nan]}, i)
    d = g.reihe(ok, sig, r, 10)
    assert list(d.index) == [i[0], i[1], i[2], i[4]]
    assert d["umsatz"].tolist() == [.5, 1.5, 0, 2]
    assert d["r"].tolist() == pytest.approx([.01 - .0005, .015 - .0015, 0, .03 - .002])
    s = g.reihe(ok, sig, r, 10, spaeter=True)
    assert s["umsatz"].tolist() == [.5, .5, 1, 1]
    n = g.reihe(ok, sig, r, 0, r_neu=r + 1)
    assert n["r"].tolist() == pytest.approx([.51, (-.01 + 1.04) / 2, 0, 1.03])


def test_newey_west_und_verlust():
    x = np.random.default_rng(1).normal(.001, .01, 400)
    e = x - x.mean()
    s = sum((1 - abs(k) / 7) * sum(e[t] * e[t - k] for t in range(400) if 0 <= t - k < 400) for k in range(-6, 7)) / 400
    assert g.nw_t(x) == pytest.approx(x.mean() / np.sqrt(s / 400))
    z = g.zahlen(pd.Series([-.1, .5, -.2] + [0.0] * 9))
    assert z["maxverlust"] == pytest.approx(-.2)
    assert z["rendite"] == pytest.approx((.9 * 1.5 * .8) ** 21 - 1)


@pytest.mark.parametrize("effekt", [0.0, .004])
def test_ganzer_lauf(monkeypatch, effekt):
    """Eingebauter Effekt nach ehrlichem Signal wird gefunden, ohne Effekt nicht. Split und halber Tag inklusive."""
    rng = np.random.default_rng(7)
    tage = pd.bdate_range("2015-12-15", "2016-12-30")
    y, mi = {}, {}
    for e in g.ETFS[:4]:
        c, plus, zeilen, k = 100.0, 0.0, [], []
        for d in tage:
            c0 = c * (1 + plus + rng.normal(0, .003))
            p = c0 * np.exp(np.cumsum(rng.normal(0, .0005, 390)))
            t = pd.date_range(f"{d.date()} 09:30", periods=390, freq="min", tz="America/New_York").tz_convert("UTC")
            f = 2 if d < pd.Timestamp("2016-06-01") else 1
            k.append(pd.DataFrame({"ts": t, "open": p * f, "high": p * f, "low": p * f, "close": p * f}))
            v = p[:380]
            plus = effekt if (v[-1] - v.min()) / (v.max() - v.min()) < .1 else 0.0
            c = p[-1]
            zeilen.append((p[0], p.max(), p.min(), c))
        y[e], mi[e] = pd.DataFrame(zeilen, tage, ["Open", "High", "Low", "Close"]), bytes_(pd.concat(k))
    monkeypatch.setattr(g, "ETFS", g.ETFS[:4])
    monkeypatch.setattr(g, "MIND", 3)
    monkeypatch.setattr(g, "yahoo", lambda t, bereinigt=True: y[t].copy())
    monkeypatch.setattr(g, "holen", lambda url, name, tage=7: mi[name[8:-8]])
    d = g.rechnen()
    assert d["von"] == "2016-01-01" and d["bis"] == "2016-12-30"
    assert (d["ehrlich"]["0"]["t"] > 4) == (effekt > 0)
    assert d["ehrlich"]["5"]["mittel_bp"] == pytest.approx(d["ehrlich"]["0"]["mittel_bp"] - 5 * d["umsatz_pro_tag"])
    assert d["verkaufskosten_einen_tag_spaeter"]["5"]["mittel_bp"] == pytest.approx(d["ehrlich"]["5"]["mittel_bp"], abs=.05)
    p = d["daten"]["pruefung"]["QQQ"]
    assert set(p["skalen"]) == {"1.0", "2.0"} and p["hoch"]["median_bp"] < 1e-6 and p["auf"]["9:30"]["winter"] < 1e-6
    assert d["daten"]["halbe"] == 1 and d["signale"]["minuten_bis_1600_gegen_yahoo"]["beide_von_einem"] == 1
    a = d["abgleich"]
    assert a["halten_alle_etfs"]["mittel_bp"] == pytest.approx(d["halten"]["mittel_bp"]) and a["duenne_tage"] == {}
    assert a["ohne_duenne_tage_5"]["sharpe"] == pytest.approx(d["ehrlich"]["5"]["sharpe"])


def test_verlorene_verkaufskosten():
    ok = np.array([[1, 1], [0, 1], [1, 1]], bool)
    s = np.array([[1, 0], [0, 1], [0, 0]], bool)
    x, n = g.kosten_verloren(ok, s, np.zeros((3, 2)), 10)
    assert n == 1 and x.tolist() == pytest.approx([-.0005, -.001, -.0005])
