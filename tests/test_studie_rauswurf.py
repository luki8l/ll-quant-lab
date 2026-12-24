"""Nr. 52 mit erfundenen Kursen."""
import json

import numpy as np
import pandas as pd

from lab.studien import rauswurf as r
from lab.studien.werkzeug import rund

KAL = pd.bdate_range("2001-01-01", "2026-03-31")
T = pd.Timestamp


def aktie(ab, bis, faktor=None, umsatz=None, p=20.0):
    i = KAL[(KAL >= ab) & (KAL <= bis)]
    c, d = pd.Series(p, i) * np.exp(np.cumsum(np.random.default_rng(1).normal(0, .01, len(i)))), pd.Series(1e8, i)
    for t, f in (faktor or {}).items():
        c[c.index >= t] *= f
    for t, u in (umsatz or {}).items():
        d[T(t)] = u
    return pd.DataFrame({"close": c, "dollar": d})


def zeile(sym, tag, action="remove", reason="market cap"):
    return {"date": T(tag), "action": action, "ticker": sym, "company": sym, "reason": reason}


def test_liste():
    l = r.liste()
    raus = l[l["action"] == "remove"]
    assert len(raus) == 274 and set(raus["reason"]) == set(r.RAUS) and raus["date"].min() >= T("2001-01-01")
    assert {"SIVB", "FRC", "LEH", "MOS", "ARE"} <= set(raus["ticker"]) and not raus["ticker"].isin(["TWX", ""]).any()


def test_split_wird_erkannt_absturz_nicht():
    c = aktie("2010-01-01", "2011-06-30", {"2010-06-01": 10, "2010-09-01": .5})
    p, f = r.entsplitten(c)
    assert f == [("2010-06-01", 10.0)] and np.isclose(p.pct_change().min(), -.5, atol=.03)  # halbiert ist erst einmal ein echter Verlust
    assert r.entsplitten(c, {"2010-09-01": 0.0})[0].pct_change().abs().max() < .1
    assert r.entsplitten(c, {"2010-09-01": .5})[1] == [("2010-06-01", 10.0), ("2010-09-01", .5)]


def test_zusammenlegung_mit_viel_umsatz_und_kuerzel_mit_d():
    c = aktie("2010-01-01", "2011-06-30", {"2010-06-01": 9.2}, {"2010-06-01": 6e8})
    assert r.entsplitten(c)[1] == [("2010-06-01", 9.0)]
    assert r.ist_split(2.0, 1) is None and r.ist_split(.33, 1) is None and r.ist_split(3.1, 40) is None and r.ist_split(11.2, 1) == 11
    tag = T("2012-03-19")
    c = aktie("2010-01-01", "2018-12-31", {"2012-07-02": 20})
    c = c.drop(c.index[(c.index >= "2012-07-02") & (c.index < "2012-07-31")])  # 20 Handelstage lang PALMD statt PALM
    v, _ = r.verlauf(tag, c, None, KAL)
    assert not v["weg"] and np.nanmax(np.abs(v["p"][r.VOR + 1: r.VOR + 253] / v["p"][r.VOR: r.VOR + 252] - 1)) < .2


def test_kauf_verkauf_und_verschwinden():
    tag = T("2012-03-19")
    c = aktie("2010-01-01", "2020-12-31")
    v, _ = r.verlauf(tag, c, None, KAL)
    e = pd.DataFrame([{"sym": "A", "firma": "A", "tag": tag, "grund": "market cap", **v}])
    m, n, j = r.depot(e, KAL, kosten=0)
    i = KAL.get_loc(tag)
    assert np.isclose(j["rendite"].iloc[0], c["close"][KAL[i + 252]] / c["close"][tag] - 1) and np.isclose((1 + m).prod() - 1, j["rendite"].iloc[0])
    assert np.isclose(r.depot(e, KAL)[2]["rendite"].iloc[0], (1 + j["rendite"].iloc[0]) * .998**2 - 1)
    assert m.index[0] == pd.Period("2012-03") and n.max() == 1
    # Pleite: letzter Kurs unter zwei Dollar heißt Totalverlust, sonst zählt der letzte Kurs
    for p, soll in ((20.0, None), (1.0, -1.0)):
        c = aktie("2010-01-01", "2012-08-31", p=p)
        c["close"] = c["close"].clip(upper=1.5) if p == 1 else c["close"]
        v, _ = r.verlauf(tag, c, None, KAL)
        x = pd.DataFrame([{"sym": "A", "firma": "A", "tag": tag, "grund": "market cap", **v}])
        g = r.depot(x, KAL, kosten=0)[2]["rendite"].iloc[0]
        assert np.isclose(g, c["close"].iloc[-1] / c["close"][tag] - 1 if soll is None else soll)
    # Am Kauftag zum letzten Mal gehandelt
    for p, soll in ((1.0, -1.0), (20.0, 0.0)):
        v, _ = r.verlauf(tag, aktie("2010-01-01", "2012-03-19", p=p), None, KAL)
        x = pd.DataFrame([{"sym": "A", "firma": "A", "tag": tag, "grund": "bankruptcy", **v}])
        assert np.isclose(r.depot(x, KAL, kosten=0)[2]["rendite"].iloc[0], soll)
    assert r.verlauf(tag, aktie("2010-01-01", "2012-03-16"), None, KAL)[1] == "am ersten Tag kein Börsenkurs mehr"
    # Kürzel gehört später einer anderen Firma
    c = pd.concat([aktie("2010-01-01", "2012-06-29"), aktie("2013-01-01", "2016-12-30", p=500)])
    v, _ = r.verlauf(tag, c, None, KAL)
    assert v["weg"] and np.nanmax(v["p"]) < 100


def test_yahoo_nur_wenn_es_dieselbe_aktie_ist():
    tag, c = T("2012-03-19"), aktie("2010-01-01", "2020-12-31")
    div = c["close"] * np.exp(np.arange(len(c)) * .03 / 252)
    v, _ = r.verlauf(tag, c, div, KAL)
    assert v["quelle"] == "yahoo" and np.isclose(v["p"][r.VOR + 252] / v["p"][r.VOR], div[KAL[KAL.get_loc(tag) + 252]] / div[tag])
    fremd = pd.Series(np.exp(np.cumsum(np.random.default_rng(9).normal(0, .02, len(KAL)))), KAL)
    assert r.verlauf(tag, c, fremd, KAL)[0]["quelle"] == "roh"


def welt(vorteil: float):
    rng = np.random.default_rng(4)
    mon = pd.period_range("2001-01", "2026-03", freq="M")
    mkt = pd.Series(rng.normal(.0003, .01, len(KAL)), KAL)
    k, l = {"SPY": pd.DataFrame({"close": 100 * (1 + mkt).cumprod(), "dollar": 1e10})}, []
    for n, i in enumerate(range(80, len(KAL) - 30, 24)):
        s = f"S{n}"
        t = KAL[i - 70: i + 1300]
        k[s] = pd.DataFrame({"close": 30 * np.exp(np.cumsum(1.2 * mkt[t] + rng.normal(0, .02, len(t)) + np.where(np.arange(len(t)) > 70, vorteil / 252, 0))), "dollar": 1e8}, index=t)
        l.append(zeile(s, KAL[i]) if n % 2 else zeile(s, KAL[i], "add", "replacement"))
    f = pd.DataFrame({"mkt": (1 + mkt).groupby(KAL.to_period("M")).prod() - 1, "smb": rng.normal(0, .03, len(mon)), "hml": rng.normal(0, .03, len(mon)), "mom": rng.normal(0, .04, len(mon)), "rf": 0.0}, index=mon)
    f["iwn"] = f["spy"] = f["mkt"]
    v = {"iwn": k["SPY"]["close"], "spy": k["SPY"]["close"]}
    l = pd.DataFrame(l)
    e, a = (r.sammeln(l[l["action"] == x], k, {}, KAL)[0] for x in ("remove", "add"))
    return r.auswerten(e, a, KAL, f, v)


def test_ohne_vorteil_null_mit_vorteil_gefunden():
    a, b = welt(0.0), welt(.25)
    assert abs(a["alle"]["t"]) < 3 and a["urteil"] != "haelt" and np.isclose(a["alle"]["beta"]["mkt"], 1.2, atol=.15)
    assert b["alle"]["t"] > 3 and .15 < b["alle"]["alpha"] < .35 and b["urteil"] == "haelt"
    assert np.isclose(b["pfad"]["alle"][r.VOR], 0) and len(b["pfad"]["tage"]) == len(b["pfad"]["alle"])
    json.dumps(rund(b))
