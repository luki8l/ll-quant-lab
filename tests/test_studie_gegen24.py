"""Gegenrechnung zu Nr. 24 und 25, offline mit erfundenen Daten: Formeln, Gamma von Hand, kein Blick nach vorn, Handel, Urteil."""
import numpy as np
import pandas as pd
import pytest
from scipy.special import ndtr

from lab.studien import gegen24 as g


def bs(S, K, T, s, r, call):
    F, df, v = S * np.exp(r * T), np.exp(-r * T), s * np.sqrt(T)
    d1 = np.log(F / K) / v + v / 2
    return df * np.where(call, F * ndtr(d1) - K * ndtr(d1 - v), K * ndtr(v - d1) - F * ndtr(-d1))


def test_vola_und_gamma():
    x, v = np.array([-.2, -.05, 0, .03, .3]), np.array([.05, .2, .1, .02, .5])
    for call in (True, False):
        c = g.norm_preis(v, x, np.full(5, call))
        assert g.gesamtvola(c, x, np.full(5, call)) == pytest.approx(v, rel=1e-6)
    assert np.isnan(g.gesamtvola(np.array([0.0]), np.array([.1]), np.array([True]))[0])
    # Gamma gegen zweite Ableitung des Preises
    S, K, T, s, r, h = 100.0, 103.0, .1, .25, .03, .01
    num = (bs(S + h, K, T, s, r, True) - 2 * bs(S, K, T, s, r, True) + bs(S - h, K, T, s, r, True)) / h**2
    assert float(g.gamma(S, np.array([K]), np.array([0.0]), r, np.array([T]), np.array([s * T**.5]))[0]) == pytest.approx(float(num), rel=1e-4)


def test_kalender():
    t = pd.to_datetime(["2019-07-03", "2019-07-05", "2020-11-27", "2024-12-24", "2024-12-23", "2018-11-23", "2025-07-03"])
    assert g.verkuerzt(pd.DatetimeIndex(t)).tolist() == [True, False, True, True, False, True, True]
    frei = g.feiertage(range(2026, 2027))
    assert pd.Timestamp("2026-04-03") in frei and pd.Timestamp("2026-07-03") in frei and pd.Timestamp("2026-06-19") in frei
    cal = g.kalender(pd.bdate_range("2025-12-01", "2025-12-12"))
    tage = pd.to_datetime(cal, unit="D")
    assert pd.Timestamp("2025-12-25") not in tage and pd.Timestamp("2026-01-19") not in tage and pd.Timestamp("2026-01-20") in tage


def kette(S, tag, verfall, r, s, oi=None):
    """Zeilen einer Tageskette mit fairen Preisen, Geld gleich Brief."""
    zeilen = []
    for e in verfall:
        T = (e - tag).days / 365
        K = np.arange(70.0, 131.0, 1.0)
        for c in (True, False):
            p = bs(S, K, T, s, r, c) if T > 0 else np.maximum(S - K, 0) if c else np.maximum(K - S, 0)
            zeilen.append(pd.DataFrame({"date": tag.strftime("%Y-%m-%d"), "expiration": e.strftime("%Y-%m-%d"), "strike": K, "type": "call" if c else "put", "bid": p, "ask": p,
                                        "open_interest": 0 if oi is None else oi(e, K, c), "gamma": .01}))
    return pd.concat(zeilen, ignore_index=True)


def arrays(d):
    t = pd.to_datetime(d["date"]).to_numpy("datetime64[D]").astype(np.int64)
    e = pd.to_datetime(d["expiration"]).to_numpy("datetime64[D]").astype(np.int64)
    o = np.lexsort((d["strike"].to_numpy(), e, t))
    return {"t": t[o], "e": e[o], "K": d["strike"].to_numpy(float)[o], "call": (d["type"] == "call").to_numpy()[o], "bid": d["bid"].to_numpy(float)[o], "ask": d["ask"].to_numpy(float)[o],
            "oi": d["open_interest"].to_numpy(float)[o]}


def test_gamma_von_hand():
    """Ein Call und ein Put mit offenen Kontrakten: GEX wie von Hand, Restvarianz nach Handelstagen, heute verfallende nur um 15:29."""
    r, s = .02, .2
    tage = pd.bdate_range("2021-03-01", "2021-03-31")
    kurs = pd.DataFrame({"close": 100.0, "div": 0.0}, tage)
    cal = g.kalender(tage)
    p, t = tage[3], tage[4]  # Donnerstag, Freitag
    e1, e2 = t, tage[14]
    G = g.Gamma(kurs, pd.Series(r, pd.period_range("2021-01", "2021-12", freq="M")), cal)
    a = arrays(kette(100.0, p, [e1, e2], r, s))
    z = lambda d: int(np.datetime64(d.date(), "D").astype(np.int64))
    G.kurven, G.p = G.kurven_bauen(z(p), a["e"], a["K"], a["call"], a["bid"], a["ask"], r), z(p)
    assert set(G.kurven) == {z(e1), z(e2)}
    k, v = G.kurven[z(e2)]
    assert v == pytest.approx(np.full(len(v), s * ((e2 - p).days / 365) ** .5), rel=1e-5)
    rows = {"e": np.array([z(e2), z(e2), z(e1)]), "K": np.array([100.0, 95.0, 101.0]), "call": np.array([True, False, True]), "oi": np.array([1000.0, 400.0, 300.0])}
    S = 101.0
    out = G.tag(z(t), rows, {"a": (S, 1 / 13, False), "b": (S, 0.0, True)}, r)
    n_p, n_t = 11, 11  # Handelstage nach p bis e2, ab t bis e2
    vg = s * ((e2 - p).days / 365) ** .5
    T2 = (e2 - t).days / 365

    def gx(K, oi, v_rest, T, vz):
        F = S * np.exp(r * T)
        d1 = np.log(F / K) / v_rest + v_rest / 2
        return vz * np.exp(-d1**2 / 2) / np.sqrt(2 * np.pi) / (S * v_rest) * oi * 100 * S * S * .01

    erw_b = gx(100, 1000, vg * np.sqrt((n_t - 1) / n_p), T2, 1) + gx(95, 400, vg * np.sqrt((n_t - 1) / n_p), T2, -1)
    v1 = s * ((e1 - p).days / 365) ** .5 * np.sqrt((1 / 13) / 1)
    erw_a = gx(100, 1000, vg * np.sqrt((n_t - 1 + 1 / 13) / n_p), T2, 1) + gx(95, 400, vg * np.sqrt((n_t - 1 + 1 / 13) / n_p), T2, -1) + gx(101, 300, v1, 0, 1)
    assert out["b"] == pytest.approx(erw_b, rel=1e-5)
    assert out["a"] == pytest.approx(erw_a, rel=1e-5)
    # Strike weiter als 50 % vom Kurs zählt nicht, ohne Vortag gibt es nichts
    assert G.tag(z(t), {"e": np.array([z(e2)]), "K": np.array([160.0]), "call": np.array([True]), "oi": np.array([1e6])}, {"a": (S, 0, True)}, r)["a"] == 0
    G.kurven = None
    assert np.isnan(G.tag(z(t), rows, {"a": (S, 0, True)}, r)["a"])


def dateien(tmp_path, kurse, monkeypatch, aendern=None):
    """Ein Jahr Optionen für einen ETF als Dateien wie im Datensatz."""
    tage = kurse.index
    rng = np.random.default_rng(3)
    teile = []
    for i, d in enumerate(tage):
        verf = [x for x in tage[::5] if x >= d][:4] + [d + pd.Timedelta(days=200)]
        k = kette(float(kurse["close"].iloc[i]), d, verf, .02, .18 + .05 * np.sin(i / 7), oi=lambda e, K, c: np.round(rng.uniform(0, 2000, len(K))))
        if aendern:
            k = aendern(d, k)
        teile.append(k)
    o = tmp_path / "spy"
    o.mkdir(exist_ok=True)
    pd.concat(teile).to_parquet(o / "options_2021.parquet")
    u = pd.DataFrame({"date": tage.strftime("%Y-%m-%d"), "open": kurse["close"], "high": kurse["close"] * 1.01, "low": kurse["close"] * .99, "close": kurse["close"], "volume": 1e6, "dividend_amount": 0.0})
    u.to_parquet(o / "underlying_prices.parquet")
    monkeypatch.setenv("OPTIONEN_ORT", str(tmp_path))
    monkeypatch.setattr(g, "START", {"spy": 2021})
    monkeypatch.setattr(g, "ENDE_JAHR", 2021)


def test_kein_blick_nach_vorn(tmp_path, monkeypatch):
    """GEX am Tag t hängt nur an den Kursen des Vortags und den offenen Kontrakten aus der Zeile von t."""
    tage = pd.bdate_range("2021-02-01", periods=30)
    kurse = pd.DataFrame({"close": 100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, .01, 30)))}, tage)
    zins = pd.Series(.02, pd.period_range("2020-01", "2022-12", freq="M"))
    cal = g.kalender(tage)

    def lauf(aendern=None):
        dateien(tmp_path, kurse, monkeypatch, aendern)
        k = g.tageskurse("spy")
        return g.gex_reihe("spy", k, None, zins, cal)

    a = lauf()
    assert a["gex25"].iloc[1:].notna().all() and np.isnan(a["gex25"].iloc[0])
    t = tage[15]
    b = lauf(lambda d, k: k.assign(bid=k["bid"] * 1.3, ask=k["ask"] * 1.3) if d == t else k)  # Kurse am Tag t ändern: GEX an t gleich, erst t+1 anders
    assert b.loc[:t, "gex25"].equals(a.loc[:t, "gex25"]) and b.loc[tage[16], "gex25"] != a.loc[tage[16], "gex25"]
    c = lauf(lambda d, k: k.assign(open_interest=k["open_interest"] * 2) if d == tage[16] else k)  # Kontrakte von t+1 ändern: bis t gleich
    assert c.loc[:t, "gex25"].equals(a.loc[:t, "gex25"]) and c.loc[tage[16], "gex25"] == pytest.approx(2 * a.loc[tage[16], "gex25"])


def test_minuten():
    tag = pd.Timestamp("2021-03-02", tz="America/New_York")
    mins = list(range(9 * 60, 16 * 60 + 30))
    z = pd.DatetimeIndex([tag + pd.Timedelta(minutes=m) for m in mins]).tz_convert("UTC")
    px = np.array([100 + m / 1000 for m in mins])
    roh = pd.DataFrame({"ts": z, "symbol": "SPY", "open": px - .001, "high": px + .01, "low": px - .01, "close": px, "volume": 1.0})
    t, diag = g.minuten_tage(roh, "spy")
    x = t.iloc[0]
    assert x["p1529"] == pytest.approx(100 + 929 / 1000) and x["o1531"] == pytest.approx(100 + 931 / 1000 - .001)
    assert x["o1530"] == pytest.approx(100 + 930 / 1000 - .001) and x["raus"] == pytest.approx(100 + 959 / 1000) and x["ende"] == 959
    assert x["l1549"] == pytest.approx(100 + 570 / 1000 - .01) and x["h1549"] == pytest.approx(100 + 949 / 1000 + .01)
    # Beginn der Kerze erkannt, Ende der Kerze auch
    kurs = pd.DataFrame({"open": [100 + 570 / 1000 - .001]}, t.index)
    assert g.versatz_finden(t, kurs)[0] == 0
    assert g.versatz_finden(t, kurs.assign(open=100 + 571 / 1000 - .001))[0] == -1
    t3, _ = g.minuten_tage(roh, "spy", -1)
    assert t3.iloc[0]["p1529"] == pytest.approx(100 + 930 / 1000)
    # Zeitstempel als Zahl in Millisekunden
    t2, _ = g.minuten_tage(roh.assign(ts=z.asi8 // 10**6), "spy")
    assert t2.iloc[0]["p1529"] == x["p1529"]


def tafeln24(effekt, n=2500, seed=0):
    rng = np.random.default_rng(seed)
    tage = pd.bdate_range("2016-01-04", periods=n)
    out = {}
    for j, sym in enumerate(g.ETFS):
        r = rng.normal(0, .01, n)
        C = 100 * np.exp(np.cumsum(r))
        kurs = pd.DataFrame({"close": C, "div": 0.0, "open": C, "high": C, "low": C, "volume": 1.0}, tage)
        vor = np.r_[C[0], C[:-1]]
        r15 = rng.normal(0, .008, n)
        neg = rng.random(n) < .3
        rest = rng.normal(0, .002, n) + np.where(neg, effekt, 0) * np.sign(r15)
        o = vor * (1 + r15)
        mi = pd.DataFrame({"p1529": o, "o1531": o, "o1530": o, "raus": o * (1 + rest), "ende": 959, "schluss_min": C, "p1549": o}, tage)
        gex = pd.DataFrame({"gex24": np.where(neg, -1.0, 1.0)}, tage)
        out[sym] = g.tafel24(kurs, mi, gex, False).loc["2016-01-05":]
    return out


def test_schlussdruck_findet_eingebauten_effekt():
    u = g.urteil24(tafeln24(.0008))
    assert u["urteil"] == "haelt" and u["t"] > 3 and u["diff_t"] > 2
    assert u["je_handel_neg"] == pytest.approx(.0008 - 2e-4, abs=2e-4) and u["je_handel_pos"] == pytest.approx(-2e-4, abs=2e-4)


def test_schlussdruck_zufall_haelt_nicht():
    urteile = [g.urteil24(tafeln24(0.0, seed=s))["urteil"] for s in range(5)]
    assert "haelt" not in urteile and urteile.count("kippt") >= 3


def test_schlussdruck_von_hand():
    """Zwei Tage: Plus bis 15:29 bei negativem GEX heißt kaufen, Minus heißt leer verkaufen, positiver GEX kein Handel, verkürzter Tag zählt nicht."""
    tage = pd.to_datetime(["2019-07-01", "2019-07-02", "2019-07-03", "2019-07-05", "2019-07-08"])
    C = np.array([100.0, 101, 102, 103, 104])
    kurs = pd.DataFrame({"close": C, "div": [0, 0, 0, .5, 0]}, tage)
    mi = pd.DataFrame({"p1529": [100, 102, 103, 102, 105.0], "o1531": [100, 102, 103, 102.5, 105], "o1530": [100, 102, 103, 102.4, 105], "raus": [100, 103, 104, 102, 104], "ende": 959}, tage)
    gex = pd.DataFrame({"gex24": [-1, -1, -1, -1, 1.0]}, tage)
    t = g.tafel24(kurs, mi, gex, False).loc["2019-07-02":]
    # 2.7.: +1 % bis 15:29, Kauf 102 -> 103. 5.7.: (102 + 0,5) / 102 - 1 > 0, Kauf 102,5 -> 102. 8.7.: positiver GEX
    assert t.loc["2019-07-02", "roh"] == pytest.approx(103 / 102 - 1) and t.loc["2019-07-05", "roh"] == pytest.approx(102 / 102.5 - 1)
    x = g.tagesreihe({"spy": t, "qqq": t, "iwm": t})
    assert list(x.index.strftime("%m-%d")) == ["07-02", "07-05", "07-08"]
    assert x.tolist() == pytest.approx([103 / 102 - 1 - 2e-4, 102 / 102.5 - 1 - 2e-4, 0])
    mi2 = mi.assign(p1529=[100, 100.5, 103, 101, 105.0])
    assert g.tafel24(kurs, mi2, gex, False).loc["2019-07-05", "richtung"] == -1  # (101 + 0,5) / 102 < 1


def tafeln25(n=600, seed=1, effekt=0.0):
    rng = np.random.default_rng(seed)
    tage = pd.bdate_range("2016-06-01", periods=n)
    out = {}
    for sym in g.ETFS:
        x = rng.normal(.0003, .01, n)
        tief = rng.random(n) < .1
        neg = rng.random(n) < .5
        x[1:] += effekt * (tief & neg)[:-1]
        out[sym] = pd.DataFrame({"r": x, "rf": 0.0, "x": x, "minus": False, "plus": False, "tief": tief, "hoch": False, "g": np.where(neg, -1.0, 1.0), "negativ": neg, "rang": False,
                                 "gok": True, "x_morgen": x}, tage)
    return out


def test_rueckprall_von_hand():
    tage = pd.bdate_range("2017-01-02", periods=10)
    x = np.array([0, .01, .02, -.01, .03, .005, 0, 0, 0, 0])
    t = pd.DataFrame({"r": x, "rf": 0.0, "x": x, "minus": False, "plus": False, "tief": False, "hoch": False, "g": -1.0, "negativ": True, "rang": False, "gok": True, "x_morgen": x / 2}, tage)
    t.loc[tage[1], "tief"] = True
    leer = t.assign(tief=False)
    v = g.variante({"spy": t, "qqq": leer, "iwm": leer}, "tief_negativ_3_kauf", "2017-01-02", "2017-01-13")
    erw = np.zeros(10)
    erw[2:5] = x[2:5] / 9
    erw[1] -= 1e-4 / 9
    erw[4] -= 1e-4 / 9
    assert v["netto"].to_numpy() == pytest.approx(erw)
    assert v["kaeufe"]["x"].tolist() == pytest.approx([x[2:5].sum() - 2e-4])
    assert v["halten"].to_numpy() == pytest.approx(x)  # alle drei ETFs mit derselben Rendite
    # ein Tag Haltezeit: ganzes Drittel; Kauf am Morgen: erster Tag mit anderer Rendite
    v1 = g.variante({"spy": t, "qqq": leer, "iwm": leer}, "tief_negativ_1_kauf", "2017-01-02", "2017-01-13")
    assert v1["netto"].iloc[2] == pytest.approx(x[2] / 3 - 1e-4 / 3) and v1["netto"].iloc[1] == pytest.approx(-1e-4 / 3)
    vm = g.variante({"spy": t, "qqq": leer, "iwm": leer}, "tief_negativ_3_kauf", "2017-01-02", "2017-01-13", erster="x_morgen")
    assert vm["netto"].iloc[2] == pytest.approx(x[2] / 2 / 9) and vm["netto"].iloc[3] == pytest.approx(x[3] / 9)
    # Signal zu spät im Fenster: Haltezeit endet nicht mehr im Fenster, kein Kauf
    t2 = t.assign(tief=False)
    t2.loc[tage[8], "tief"] = True
    assert len(g.variante({"spy": t2, "qqq": leer, "iwm": leer}, "tief_negativ_3_kauf", "2017-01-02", "2017-01-13")["kaeufe"]) == 0
    # spiegelbildlich: nach Hoch leer verkaufen
    t3 = t.assign(tief=False, hoch=False)
    t3.loc[tage[1], "hoch"] = True
    v3 = g.variante({"spy": t3, "qqq": leer, "iwm": leer}, "tief_egal_3_beide", "2017-01-02", "2017-01-13")
    assert v3["netto"].iloc[2] == pytest.approx(-x[2] / 9)


def test_rueckprall_effekt_und_zufall():
    a = g.auswerten25(g.variante(tafeln25(2500, effekt=.006), "tief_negativ_3_kauf", "2016-06-01", "2030-01-01"))
    assert a["t"] > 3 and a["alpha"] > 0
    ts = [g.auswerten25(g.variante(tafeln25(2500, seed=s), "tief_negativ_3_kauf", "2016-06-01", "2030-01-01"))["t"] for s in range(6)]
    assert max(np.abs(ts)) < 3


def test_hac():
    rng = np.random.default_rng(5)
    t = [g.t_mittel(rng.normal(0, 1, 500)) for _ in range(300)]
    assert .85 < np.std(t) < 1.2 and abs(np.mean(t)) < .2
    x = rng.normal(0, 1, 800)
    y = .5 + 2 * x + rng.normal(0, 1, 800)
    b, s = g.hac(y, np.c_[np.ones(800), x], 5)
    assert b == pytest.approx([.5, 2], abs=.15) and s[1] == pytest.approx(1 / np.sqrt(800), rel=.25)
    # Driscoll-Kraay: zwei gleiche Beobachtungen je Tag geben denselben Standardfehler wie eine
    zeit = np.repeat(np.arange(400), 2)
    yy = np.repeat(rng.normal(0, 1, 400), 2)
    _, s2 = g.hac(yy, np.ones((800, 1)), 3, zeit=zeit)
    _, s1 = g.hac(yy[::2], np.ones((400, 1)), 3)
    assert s2[0] == pytest.approx(s1[0], rel=1e-9)


def test_yahoo_dividenden(monkeypatch):
    tage = pd.bdate_range("2020-01-01", periods=6)
    u = pd.Series([100, 101, 100, 100.5, 101, 102.0], tage)
    f = pd.Series([1 - .8 / 101, 1 - .8 / 101, 1, 1, 1, 1], tage)  # Ex-Tag am dritten Tag, 0,80 Dividende
    monkeypatch.setattr(g.w, "yahoo", lambda s, b: pd.DataFrame({"Close": u * f if b else u}))
    d = g.yahoo_dividenden("iwm")
    assert d.iloc[2] == pytest.approx(.8) and (d.drop(tage[2]) == 0).all()


def test_ganzer_lauf_mit_erfundenen_daten(tmp_path, monkeypatch):
    """rechnen() von vorn bis hinten: drei ETFs, ein Jahr Optionen, Minutenkerzen erfunden. Prüft nur, dass alles zusammenpasst."""
    tage = pd.bdate_range("2021-01-04", "2021-12-31")
    tage = tage[~tage.isin(pd.to_datetime(["2021-01-18", "2021-02-15", "2021-04-02", "2021-05-31", "2021-07-05", "2021-09-06", "2021-11-25", "2021-12-24"]))]
    rng = np.random.default_rng(7)
    minuten = {}
    for sym in g.ETFS:
        C = 100 * np.exp(np.cumsum(rng.normal(0, .01, len(tage))))
        kurse = pd.DataFrame({"close": C}, tage)
        teile = []
        for i, d in enumerate(tage[:60]):  # Optionen nur am Anfang, danach fehlt die Kette
            verf = [x for x in tage[::5] if x >= d][:3] + [d + pd.Timedelta(days=100)]
            teile.append(kette(float(C[i]), d, verf, .02, .2, oi=lambda e, K, c, f=rng.uniform(.3, 3): np.full(len(K), 500.0 * (f if c else 1))))
        o = tmp_path / sym
        o.mkdir()
        pd.concat(teile).to_parquet(o / "options_2021.parquet")
        pd.DataFrame({"date": tage.strftime("%Y-%m-%d"), "open": C, "high": C * 1.01, "low": C * .99, "close": C, "volume": 1e6, "dividend_amount": None if sym == "iwm" else 0.0}).to_parquet(o / "underlying_prices.parquet")
        z, px = [], []
        for i, d in enumerate(tage):
            m = np.arange(570, 960 if d != pd.Timestamp("2021-11-26") else 780)
            z.append(pd.Timestamp(d, tz="America/New_York") + pd.to_timedelta(m, "min"))
            px.append(C[i] * (1 + rng.normal(0, .0005, len(m))))
        z = pd.DatetimeIndex(np.concatenate(z)).tz_convert("UTC")
        p = np.concatenate(px)
        minuten[sym] = pd.DataFrame({"ts": z, "symbol": sym.upper(), "open": p, "high": p * 1.0002, "low": p * .9998, "close": p, "volume": 10.0})
    monkeypatch.setenv("OPTIONEN_ORT", str(tmp_path))
    monkeypatch.setattr(g, "START", {s: 2021 for s in g.ETFS})
    monkeypatch.setattr(g, "ENDE_JAHR", 2021)
    monkeypatch.setattr(g, "SUCHE", ("2021-01-04", "2021-05-31"))
    monkeypatch.setattr(g, "PRUEF", ("2021-06-01", "2021-12-30"))
    monkeypatch.setattr(g, "HAELFTE", "2021-09-15")
    monkeypatch.setattr(g, "NACH_PAPER", "2021-02-01")
    monkeypatch.setattr(g, "minuten_roh", lambda s: minuten[s])
    monkeypatch.setattr(g, "yahoo_dividenden", lambda s: pd.Series(0.0, tage))
    x = g.rechnen(mit_minuten=True)
    import json
    from lab.studien.werkzeug import rund
    text = json.dumps(rund(x), ensure_ascii=False)
    assert len(text) < 60000
    assert x["urteil"] in ("haelt", "teils", "kippt") and x["rueckprall"]["urteil"] in ("haelt", "teils", "kippt")
    assert len(x["kriterien"]) == 3 and len(x["rueckprall"]["kriterien"]) == 3 and len(x["rueckprall"]["alle"]) == 24
    assert x["plausi"]["spy"]["angepasst"] is False and "2021-11-26" in x["plausi"]["spy"]["kurz_laut_daten"]
    assert any("Optionskette" in h for h in x["hinweise"])
