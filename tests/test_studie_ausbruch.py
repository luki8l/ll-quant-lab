import numpy as np
import pandas as pd

from lab.studien import ausbruch as a


def minuten(tage=30, seed=0, vol=.001, start="2020-01-02"):
    g, z, p = np.random.default_rng(seed), [], 50.0
    for t in pd.bdate_range(start, periods=tage):
        c = p * np.exp(np.cumsum(g.normal(0, vol, 390)))
        o = np.r_[p * np.exp(g.normal(0, vol * 5)), c[:-1]]
        h, l = np.maximum(o, c) * (1 + vol / 3), np.minimum(o, c) * (1 - vol / 3)
        z.append(pd.DataFrame({"tag": t, "m": np.arange(570, 960), "open": o, "high": h, "low": l, "close": c, "volume": g.integers(5000, 9000, 390).astype(float)}))
        p = c[-1]
    return pd.concat(z, ignore_index=True)


F = lambda *x: np.array(x, float)


def test_handel_kauf_mit_stopp_spaeter():
    # Marke 100, Stopp 1 darunter. Einstieg in Minute 1, Stopp in Minute 3
    e, s, g, i, e2, s2 = a.handel(F(99, 99.5, 100.2, 99.8), F(99.6, 100.3, 100.5, 99.9), F(98.9, 99.4, 99.7, 98.8), F(99.5, 100.2, 99.8, 98.9), 1, 100, 10)
    assert (e, s, g, i) == (100, 99, 99, 1)
    assert (e2, s2) == (100.2, 99.2)


def test_handel_unklare_minute():
    # Einstiegsminute: Tief 98,9 unter dem Stopp, Schluss 100,5 darüber. Streng raus, gnädig bis zum Schluss
    e, s, g, *_ = a.handel(F(99.5, 100.5), F(100.6, 102), F(98.9, 100.4), F(100.5, 101.5), 1, 100, 10)
    assert (e, s, g) == (100, 99, 101.5)
    # Schließt die Minute unter dem Stopp, ist auch die gnädige Fassung draußen
    e, s, g, *_ = a.handel(F(99.5, 98), F(100.6, 98), F(98.5, 97), F(98.7, 97), 1, 100, 10)
    assert (e, s, g) == (100, 99, 99)


def test_handel_luecke_und_leerverkauf():
    # Eröffnung über der Marke: Einstieg zur Eröffnung, dann ist die Minute nicht unklar
    e, s, g, *_ = a.handel(F(101, 100.5), F(101.2, 100.6), F(99.8, 100), F(100.5, 100.2), 1, 100, 10)
    assert (e, s, g) == (101, 100, 100)
    # Leerverkauf, Lücke durch den Stopp: Ausstieg zur schlechteren Eröffnung
    e, s, g, *_ = a.handel(F(100.5, 103), F(100.6, 104), F(99.8, 102), F(99.9, 103), -1, 100, 10)
    assert (e, s, g) == (100, 103, 103)
    assert a.handel(F(99, 99), F(99.5, 99.5), F(98, 98), F(99, 99), 1, 100, 10) is None


def test_je_tag_ohne_blick_nach_vorn():
    d = minuten()
    t = a.je_tag(d, None)
    d2 = d.copy()
    letzter = d["tag"].max()
    d2.loc[(d2["tag"] == letzter) & (d2["m"] >= 575), ["open", "high", "low", "close"]] *= 1.5
    t2 = a.je_tag(d2, None)
    for k in ("rel", "atr", "kerze", "luecke", "zugelassen", "h5"):
        assert t[k].iloc[-1] == t2[k].iloc[-1]
    assert t["zugelassen"].iloc[:14].sum() == 0 and t["zugelassen"].iloc[14:].all()
    j = 20
    tag = t.index[j]
    x = d[d["tag"] == tag].set_index("m")
    assert np.isclose(t["ein"].iloc[j], x["open"][576]) and np.isclose(t["schluss"].iloc[j], x["close"][959] / x["open"][576] - 1)
    assert np.isclose(t["m600"].iloc[j], x["close"][599] / x["open"][576] - 1)
    n = d[d["tag"] == t.index[j + 5]].set_index("m")
    assert np.isclose(t["tag5"].iloc[j], n["close"][959] / x["open"][576] - 1)
    v5 = d[d["m"] < 575].groupby("tag")["volume"].sum()
    assert np.isclose(t["rel"].iloc[j], v5.iloc[j] / v5.iloc[j - 14:j].mean())


def test_split_sperrt_vierzehn_tage():
    d = minuten(60)
    tage = d["tag"].unique()
    roh = d.groupby("tag")["close"].last()
    roh[roh.index < tage[25]] *= 10  # Split 10 zu 1: vorher war der echte Kurs zehnmal so hoch
    t, ohne = a.je_tag(d, roh), a.je_tag(d, None)
    assert not t["zugelassen"].iloc[25:40].any() and t["zugelassen"].iloc[40:].all()
    assert t["zugelassen"].iloc[14:25].all() and np.allclose(t["f"].iloc[:25], 10)
    assert np.allclose(t["rel"].dropna(), ohne["rel"].dropna())


def test_datenfehler_fliegen_raus():
    d = minuten(60)
    tage = d["tag"].unique()
    roh = d.groupby("tag")["close"].last()
    e = d.copy()
    e.loc[e["tag"] == tage[30], ["open", "high", "low", "close"]] /= 4  # ein Tag auf falschem Kursniveau, der echte Kurs springt nicht
    t = a.je_tag(e, roh)
    assert not t["zugelassen"].iloc[30:45].any() and t["zugelassen"].iloc[46:].all()
    assert np.isnan(t["tag5"].iloc[27]) and np.isfinite(t["tag1"].iloc[27])
    e = d.copy()
    e.loc[(e["tag"] == tage[30]) & (e["m"] >= 700), ["open", "high", "low", "close"]] /= 4  # Niveau kippt mitten am Tag
    assert not a.je_tag(e, None)["zugelassen"].iloc[30]
    lueckig = roh.copy()
    lueckig.iloc[20:40] = np.nan  # ohne unbereinigten Kurs nach fünf Tagen nicht mehr zugelassen, nie mit späteren Kursen gefüllt
    t = a.je_tag(d, lueckig)
    assert t["f"].iloc[26:40].isna().all() and not t["zugelassen"].iloc[26:40].any()


def test_kosten_und_groesse():
    x = pd.DataFrame({"tag": pd.to_datetime(["2020-01-02"]), "e": [100.0], "atr": [10.0], "kerze": [1.0], "aus_streng": [101.0], "aus_gnaedig": [101.0], "e2": [100.0], "aus_sauber": [101.0], "schluss_kurs": [101.0], "f": [1.0], "rel": [5.0]})
    t = a.trades(x, "streng", 5e-4)
    assert np.isclose(t["rendite"][0], .009) and np.isclose(t["R"][0], .9) and np.isclose(t["anteil"][0], .05)
    assert np.isclose(a.depot(t, pd.DatetimeIndex(["2020-01-02", "2020-01-03"])).iloc[0], .00045)
    assert np.isclose(a.trades(x, "streng", 0, .0035)["rendite"][0], .01 - .00007)


def test_ganzer_lauf_mit_zufall(monkeypatch):
    teile, su, zz = [], None, None
    for k in range(25):
        x = a.je_tag(minuten(60, k + 1, start="2021-11-15"), None, k)
        ren = a.HALTEN + [f"m{z}" for z in a.MARKEN]
        y = x[x["zugelassen"] & (x["rel"] >= 1)][a.SPALTEN + ren].copy()
        y.insert(0, "sym", str(k))
        teile.append(y)
        alle = x.loc[x["zugelassen"], ren]
        su = alle.fillna(0) if su is None else su.add(alle.fillna(0), fill_value=0)
        zz = alle.notna().astype(int) if zz is None else zz.add(alle.notna().astype(int), fill_value=0)
    z = pd.concat(teile).rename_axis("tag").reset_index()
    monkeypatch.setattr(a, "tafel", lambda: (z, su / zz, zz, (su / zz)[a.HALTEN], {}))
    monkeypatch.setattr(a, "PAPER_BIS", pd.Timestamp("2021-12-31"))
    d = a.rechnen()
    assert d["urteil"] in ("haelt", "teils", "kippt") and len(d["kennzahlen"]["varianten"]) == 40
    o = d["kennzahlen"]["original"]
    assert o["streng"]["ohne"]["danach"]["R"] <= o["gnaedig"]["ohne"]["danach"]["R"]
    import json
    json.dumps(d)


def test_eichung_wahr_ist_null():
    e = a.eichung(2, tage=1500, fein=30)
    assert abs(e["wahr"]["R"]) < 4 * e["wahr"]["fehler"]
    assert abs(e["sauber"]["R"]) < 4 * e["sauber"]["fehler"]
    assert e["streng"]["R"] < e["gnaedig"]["R"]


def test_sauber_steigt_eine_minute_spaeter_ein():
    # Ausbruch in Minute 0, Einstieg 101 zur Eröffnung von Minute 1, Stopp 100, berührt in Minute 1 selbst
    x = a.handel(F(99.5, 101, 102), F(100.6, 101.5, 103), F(99.4, 99.9, 101), F(100.5, 101.2, 102.5), 1, 100, 10)
    assert x[4:] == (101, 100)
    # Lücke durch den Stopp in einer späteren Minute: Ausstieg zur Eröffnung
    x = a.handel(F(99.5, 101, 98), F(100.6, 101.5, 98.5), F(99.4, 100.9, 97), F(100.5, 101.2, 98), 1, 100, 10)
    assert x[4:] == (101, 98)
    # Leerverkauf, kein Stopp: Ausstieg zum Schluss
    x = a.handel(F(100.5, 99.5, 99), F(100.6, 99.8, 99.2), F(99.8, 99, 98), F(99.9, 99.1, 98.5), -1, 100, 10)
    assert x[4:] == (99.5, 98.5)


def test_zufallstag_hat_echte_schwankung_und_keinen_vorteil():
    d = minuten(1, 3)
    h, l = d["high"].to_numpy()[5:], d["low"].to_numpy()[5:]
    g, weit, ende = np.random.default_rng(0), [], []
    for _ in range(400):
        p, (o, H, L, c) = a.zufallstag(h, l, 100.0, g)
        assert (H >= np.maximum(o, c)).all() and (L <= np.minimum(o, c)).all() and p.shape == (385, 60)
        weit.append(np.mean(np.log(H / L) ** 2)), ende.append(p[-1, -1])
    assert abs(np.mean(weit) / np.mean(np.log(h / l) ** 2) - 1) < .03
    assert abs(np.mean(ende) - 100) < 4 * np.std(ende) / 20


def test_wahrheit_nimmt_den_echten_kurs():
    p = np.array([[99.0, 99.5, 100.2], [100.5, 99.1, 98.0]])
    assert a.wahrheit(p, 1, 100, 10) == (100.2, 99.1)
    e, r = a.wahrheit(p, 1, 200, 10)
    assert e != e and r != r
    assert a.wahrheit(p, -1, 99.2, 10) == (99.0, 100.2)
