"""Nr. 53 mit erfundenen Kursen und Bilanzen."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import minifonds as m
from lab.studien import minifonds_daten as d
from lab.studien import werkzeug as w

T = pd.Timestamp


def zeile(posten, start, ende, eingereicht, wert, cik=1):
    return {"cik": cik, "posten": posten, "start": pd.NaT if start is None else T(start), "ende": T(ende), "eingereicht": T(eingereicht), "wert": wert}


def test_zwoelf_monate():
    tag = lambda s: (T(s) - T("1970-01-01")).days
    k = lambda a, b: (tag(a), tag(b))
    jahr = {k("2019-01-01", "2019-12-31"): 100.0}
    assert d.zwoelf(jahr) == (100.0, tag("2019-12-31"))
    lauf = jahr | {k("2020-01-01", "2020-06-30"): 70.0, k("2020-04-01", "2020-06-30"): 30.0, k("2019-01-01", "2019-06-30"): 40.0, k("2019-04-01", "2019-06-30"): 22.0}
    assert d.zwoelf(lauf) == (130.0, tag("2020-06-30"))
    vier = {k("2019-07-01", "2019-09-30"): 1.0, k("2019-10-01", "2019-12-31"): 2.0, k("2020-01-01", "2020-03-31"): 3.0, k("2020-04-01", "2020-06-30"): 4.0}
    assert d.zwoelf(vier) == (10.0, tag("2020-06-30"))
    assert d.zwoelf({k("2020-01-01", "2020-03-31"): 3.0}) is None


def test_bilanz_gilt_erst_ab_einreichung():
    f = pd.DataFrame([zeile("NetIncomeLoss", "2019-01-01", "2019-12-31", "2020-02-20", 100.0), zeile("WeightedAverageNumberOfDilutedSharesOutstanding", "2019-01-01", "2019-12-31", "2020-02-20", 50.0), zeile("EarningsPerShareDiluted", "2019-01-01", "2019-12-31", "2020-02-20", 2.0),
                      zeile("Assets", None, "2019-12-31", "2020-02-20", 1000.0), zeile("Revenues", "2019-01-01", "2019-12-31", "2020-02-20", 500.0), zeile("CostOfRevenue", "2019-01-01", "2019-12-31", "2020-02-20", 300.0),
                      zeile("NetIncomeLoss", "2020-01-01", "2020-03-31", "2020-05-05", 10.0), zeile("NetIncomeLoss", "2019-01-01", "2019-03-31", "2020-05-05", 30.0)])
    s = d.staende(f)
    assert [x["gewinn"] for x in s] == [100.0, 80.0]
    assert s[0]["roh"] == 200.0 and s[0]["vermoegen"] == 1000.0 and s[0]["passt"]
    D = {"stand": {1: s}}
    m.staende_ordnen(D)
    assert m._stand(D["stand_echt"], 1, T("2020-02-20")) is None
    assert m._stand(D["stand_echt"], 1, T("2020-02-21"))["gewinn"] == 100.0
    assert m._stand(D["stand_hell"], 1, T("2020-01-15"))["gewinn"] == 100.0
    assert m._stand(D["stand_hell"], 1, T("2019-12-31"))["gewinn"] == 100.0 and m._stand(D["stand_hell"], 1, T("2019-12-30")) is None


def test_gewinn_je_aktie_passt_nicht():
    f = pd.DataFrame([zeile("NetIncomeLoss", "2019-01-01", "2019-12-31", "2020-02-20", 100.0), zeile("WeightedAverageNumberOfDilutedSharesOutstanding", "2019-01-01", "2019-12-31", "2020-02-20", .05), zeile("EarningsPerShareDiluted", "2019-01-01", "2019-12-31", "2020-02-20", 2.0)])
    assert not d.staende(f)[0]["passt"]


def test_stueckzahl_nach_split():
    kal = pd.bdate_range("2020-01-01", "2020-12-31")
    K = d.Kurse(kal)
    c = pd.Series(1.0, kal)
    K.dazu("A", c, c, c, [(T("2020-06-01"), 4.0, True), (T("2020-09-01"), 1.281, False)], "yahoo")
    assert K.stueckzahl("A", T("2020-05-01"), T("2020-05-15")) == pytest.approx(4 * 1.281)
    assert K.stueckzahl("A", T("2020-05-01"), T("2020-10-01")) == 4.0  # die Abspaltung ändert die Aktienzahl nicht
    assert K.stueckzahl("A", T("2020-10-02"), T("2020-10-05")) == 1.0


def test_split_in_rohkursen():
    kal = pd.bdate_range("2020-01-01", periods=60)
    c = pd.Series(np.r_[np.full(30, 100.0), np.full(30, 50.0)], kal)
    st = [{"eingereicht": T("2019-11-01"), "aktien": 10.0}, {"eingereicht": T("2020-05-01"), "aktien": 20.0}]
    f, funde, offen = d.splits_roh(c, st, {})
    assert funde == [(str(kal[30].date()), .5, "Split")] and not offen
    f, funde, offen = d.splits_roh(c, [st[0], st[1] | {"aktien": 10.0}], {})
    assert not funde and offen == [(str(kal[30].date()), -.5)]
    c = pd.Series(np.r_[np.full(30, 100.0), np.full(30, 90.0)], kal)
    f, funde, _ = d.splits_roh(c, st, {str(kal[30].date()): 0, "1999-01-01": 0})
    assert funde == [(str(kal[30].date()), .9, "Hand")]  # auch unter 20 Prozent, wenn der Tag von Hand geprüft ist


def test_yahoo_tag_auf_null():
    kal = pd.bdate_range("2020-01-01", periods=6)
    y = d.null_am(pd.DataFrame({"a": [10.0, 11.0, 12.0, 18.0, 19.8, 19.8]}, kal), kal[3])["a"]
    assert y.pct_change().iloc[3] == pytest.approx(0) and y.pct_change().iloc[2] == pytest.approx(12 / 11 - 1) and y.iloc[4] == 19.8


def test_zeitraeume_und_stuecke():
    l = {"start": ["A", "B"], "wechsel": [["2015-01-10", ["C"], ["B"]], ["2016-01-10", ["B"], ["A"]]]}
    z = d.zeitraeume(l)
    assert ("B", T("2009-12-31"), T("2015-01-10")) in z and ("B", T("2016-01-10"), T("2100-01-01")) in z and len(z) == 4
    s = pd.DataFrame([("A", 7, 3, f"{j}q{q}") for j in range(2010, 2013) for q in range(1, 5)] + [("A", 8, 3, f"{j}q{q}") for j in range(2013, 2016) for q in range(1, 5)] + [("A", 9, 50, "2011q2")], columns=["kuerzel", "cik", "n", "quartal"])
    st = d.stuecke([z[0]], s, {})
    assert [(x["cik"], x["vorher"]) for x in st] == [(7, None), (8, 7)] and st[0]["bis"] == st[1]["von"] == T("2013-01-01")


def test_waehlen():
    f, bra = np.array([4, 2, 7, 1, 3, 0]), np.array(["x", "x", "x", "y", "x", "y", "y", "x"])
    assert m.waehlen(f, 2, set(), False, False, bra) == [4, 2]
    assert m.waehlen(f, 2, {1, 7}, True, False, bra) == [7, 1]  # unter den besten vier bleiben sie
    assert m.waehlen(f, 2, {3}, True, False, bra) == [4, 2]
    assert m.waehlen(f, 2, set(), False, True, bra) == [4, 3]  # höchstens eine je Branche


@pytest.fixture
def D(monkeypatch):
    rng = np.random.default_rng(1)
    monkeypatch.setattr(m, "AB", pd.Period("2017-07"))
    monkeypatch.setattr(m, "ENDE", T("2020-11-30"))
    monkeypatch.setattr(m, "OFFEN_BIS", pd.Period("2018-12"))
    monkeypatch.setattr(m, "AFFEN", 200)
    kal = pd.bdate_range("2016-01-01", "2021-01-29")
    monkeypatch.setattr(w, "geldmarkt", lambda idx: pd.Series(.00005, idx))
    K, st, stand = d.Kurse(kal), [], {}
    for i in range(60):
        c = pd.Series(50 * np.exp(np.cumsum(rng.normal(.0003 + .00001 * i, .015, len(kal)))), kal)
        if i == 5:
            c[kal > T("2019-05-14")] = np.nan
        o = c.shift(1).fillna(50) * 1.001
        K.dazu(f"S{i}", o.where(c.notna()), c, c, [], "yahoo" if i % 7 else "minuten")
        st.append({"kuerzel": f"S{i}", "cik": i + 1, "von": T("2009-12-31"), "bis": T("2100-01-01") if i != 5 else T("2019-05-16"), "vorher": None, "name": f"S{i}"})
        tage = lambda s: (T(s) - T("1970-01-01")).days
        stand[i + 1] = [{"eingereicht": T(f"{j}-{ein}"), "gewinn": 1e8 * (1 + i % 9), "stichtag": tage(st_), "roh": 1e8 * (1 + i % 11), "stichtag_roh": tage(st_), "vermoegen": 1e9, "stichtag_verm": 1, "aktien": 1e8, "dividende": 0.0, "passt": True, "selbst": True}
                        for j in range(2016, 2021) for ein, st_ in (("02-15", f"{j - 1}-12-31"), ("05-05", f"{j}-03-31"), ("08-05", f"{j}-06-30"), ("11-05", f"{j}-09-30"))]
    spy = pd.Series(100 * np.exp(np.cumsum(rng.normal(.0003, .01, len(kal)))), kal)
    K.dazu("SPY", spy.shift(1).fillna(100), spy, spy, [], "yahoo")
    return {"liste": {"pleite": []}, "zeit": [], "stuecke": st, "kurse": K, "stand": stand, "sic": {i + 1: 3000 + 40 * i for i in range(60)}, "kal": kal, "bericht": {"minuten": []}}


def test_welt_ohne_blick_nach_vorn(D):
    m.staende_ordnen(D)
    W = m.welt(D, pd.Period("2017-07"), pd.Period("2020-11"))
    kal, K = D["kal"], D["kurse"]
    j = 10  # Mai 2018
    h = int(np.flatnonzero(kal.to_period("M") == W.monate[j])[0])
    h2 = int(np.flatnonzero(kal.to_period("M") == W.monate[j] + 1)[0])
    i = W.namen.index("S3")
    assert W.r[j, i] == pytest.approx(K.o["S3"][h2] / K.o["S3"][h] - 1)
    enden = [int(np.flatnonzero(kal.to_period("M") == W.monate[j] - k)[-1]) for k in (2, 13)]
    assert W.werte[0, j, i] == pytest.approx(K.c["S3"][enden[0]] / K.c["S3"][enden[1]] - 1)
    assert W.werte[1, j, i] == pytest.approx(4e8 / (1e8 * K.rk["S3"][h - 1]))
    # Verschwindet eine Aktie, zählt ihr letzter Kurs
    j, i = list(W.monate).index(pd.Period("2019-05")), W.namen.index("S5")
    h = int(np.flatnonzero(kal.to_period("M") == W.monate[j])[0])
    assert W.tot[j, i] and W.r[j, i] == pytest.approx(K.c["S5"][K.ende["S5"]] / K.o["S5"][h] - 1)
    assert not W.drin[j + 1, i]


def test_depot_rechnet_kosten_und_deckel(D):
    m.staende_ordnen(D)
    W = m.welt(D, pd.Period("2017-07"), pd.Period("2020-11"))
    Z = m.ziele(W, m.FONDS[m.ORIGINAL])
    assert Z.max() <= .3 + 1e-12 and (Z.sum(1) <= .9 + 1e-12).all()
    x = m.laufen(W, Z)
    assert x["netto"][0] == pytest.approx((1 - .001 * Z[0].sum()) * (1 + x["brutto"][0]) - 1)
    assert m.laufen(W, Z, 0)["netto"] == pytest.approx(x["brutto"])
    einzeln = m.ziele(W, ((0,), 2, 0, (0, 0, 0, 0)))
    assert einzeln.sum(1) == pytest.approx(.6)  # zwei Aktien, je höchstens 30 %
    y = m.forum(W, W.werte[0])
    assert np.isfinite(y).all() and abs(y).max() < .6


def test_alles_zusammen(D, monkeypatch, tmp_path):
    monkeypatch.setattr(m, "laden", lambda: D)
    monkeypatch.setattr(w, "ORT", tmp_path)
    monkeypatch.setattr(w, "ROOT", tmp_path)
    (tmp_path / "app/src/data/studien").mkdir(parents=True)
    pd.DataFrame(columns=["cik"]).to_parquet(tmp_path / "mf_fakten.parquet")
    monkeypatch.setattr(m, "FORUM_AB", pd.Period("2017-07"))
    a = m.rechnen()
    assert a["urteil"] in ("haelt", "teils", "kippt") and a["alle"]["n"] == 880
    assert len(a["kalender"]) == 20 and a["tricks"]["bremse"]["n"] == 440 and a["tricks"]["gesamtnote"]["n"] == 320
    import base64
    import json
    alle = json.loads((tmp_path / "app/src/data/studien/minifonds_alle.json").read_text())
    x = np.frombuffer(base64.b64decode(alle["netto"]), "<i2").reshape(880, -1) / 1e4
    assert x.shape[1] == len(alle["monate"])
    v = np.frombuffer(base64.b64decode(alle["vergleich"]), "<i2") / 1e4
    assert (x[m.ORIGINAL] - v).mean() * 12 == pytest.approx(a["original"]["alles"]["vorsprung"], abs=2e-3)


def test_laden_ohne_netz(monkeypatch, tmp_path):
    """Eine lebende Firma, eine umbenannte, eine übernommene, ein wiederverwendetes Kürzel und eine ohne jeden Kurs."""
    kal = pd.bdate_range("2008-10-01", "2026-12-29")
    rng = np.random.default_rng(3)
    weg = lambda: pd.Series(40 * np.exp(np.cumsum(rng.normal(0, .015, len(kal)))), kal)
    a, b, tot, neu, spy = weg(), weg(), weg(), weg(), weg()
    l = {"start": ["AAA", "ALT", "TOT", "NIX"], "wechsel": [["2015-06-01", ["NEU"], ["ALT"]], ["2016-03-10", ["ZZZ"], ["TOT"]], ["2017-01-10", [], ["NIX"]]], "umbenannt": [["2015-06-01", "ALT", "NEU"]], "pleite": []}
    (tmp_path / "l.json").write_text(__import__("json").dumps(l))
    monkeypatch.setattr(d, "LISTE", tmp_path / "l.json")
    q = [f"{j}q{k}" for j in range(2009, 2027) for k in range(1, 5)]
    monkeypatch.setattr(d, "symbole", lambda: pd.DataFrame([("AAA", 1, 2, x) for x in q] + [("ALT", 2, 2, x) for x in q if x < "2015q3"] + [("NEU", 2, 2, x) for x in q if x > "2015q2"] + [("TOT", 3, 2, x) for x in q if x < "2016q2"] + [("ZZZ", 4, 2, x) for x in q], columns=["kuerzel", "cik", "n", "quartal"]))
    monkeypatch.setattr(d, "heute_kuerzel", lambda: {1: ["AAA"], 2: ["NEU"], 4: ["ZZZ"], 9: ["TOT"]})
    akt = [zeile("WeightedAverageNumberOfDilutedSharesOutstanding", f"{j}-01-01", f"{j}-12-31", f"{j + 1}-02-20", 1e8 * (2 if j > 2012 else 1), 3) for j in range(2008, 2016)] + [zeile("PaymentsOfDividends", f"{j}-01-01", f"{j}-12-31", f"{j + 1}-02-20", 1e8, 3) for j in range(2008, 2016)]
    monkeypatch.setattr(d, "fakten", lambda c: (pd.DataFrame(akt + [zeile("NetIncomeLoss", "2015-01-01", "2015-12-31", "2016-02-20", 5.0, x) for x in (1, 2, 4)]), {x: 3000 for x in c}))
    roh = lambda c: pd.DataFrame({"o": c * 1.001, "c": c, "dollar": 1e7})
    split = tot.copy()
    split[split.index < "2013-03-01"] *= 2
    nachher = split[split.index < "2016-03-10"]
    monkeypatch.setattr(d, "rohkurse", lambda z: {"AAA": roh(a[a.index < "2026-04-01"]), "ALT": roh(b[b.index < "2015-06-01"]), "NEU": roh(b[(b.index >= "2015-06-01") & (b.index < "2026-04-01")]), "TOT": pd.concat([roh(nachher), roh(neu[neu.index > "2017-06-01"])]), "ZZZ": roh(a)})
    y = lambda n, c: pd.DataFrame({"tag": c.index, "symbol": n, "o": c.to_numpy() * 1.001, "c": c.to_numpy(), "a": c.to_numpy(), "split": 0.0})
    monkeypatch.setattr(d, "yahoo", lambda s: pd.concat([y("AAA", a), y("NEU", b), y("SPY", spy), y("ZZZ", a), y("TOT", neu)]))
    D = d.laden()
    name = {(x["kuerzel"], str(x["von"].date())): x["name"] for x in D["stuecke"]}
    assert name["AAA", "2009-12-31"] == "AAA" and name["ALT", "2009-12-31"] == name["NEU", "2015-06-01"] == "NEU"
    assert name["TOT", "2009-12-31"] == "~TOT" and name["NIX", "2009-12-31"] is None and D["bericht"]["ohne_kurs"] == ["NIX"]
    K = D["kurse"]
    assert "SPY" in K.c
    assert K.kal[K.ende["~TOT"]] == kal[kal < "2016-03-10"][-1]
    assert D["bericht"]["splits"] == {"~TOT": [("2013-03-01", .5, "Split")]}
    i, j = kal.get_loc(T("2013-02-28")), kal.get_loc(T("2013-03-01"))
    assert K.rk["~TOT"][j] / K.rk["~TOT"][i] == pytest.approx(tot.iloc[j] / tot.iloc[i], rel=1e-6)
    jahr = (K.c["~TOT"][j] / K.rk["~TOT"][j]) / (K.c["~TOT"][j - 252] / K.rk["~TOT"][j - 252]) - 1
    assert .005 < jahr < .06  # rund ein Dollar Dividende auf 20 bis 60 Dollar Kurs
    assert K.stueckzahl("~TOT", T("2012-06-01"), T("2012-07-01")) == 2 and K.stueckzahl("~TOT", T("2013-04-01"), T("2013-05-01")) == 1
