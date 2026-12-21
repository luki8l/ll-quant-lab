"""Gegenrechnung Sektor-Zyklus (Nr. 37), offline mit erfundenen Daten."""
import json

import numpy as np
import pandas as pd

from lab.studien import gegensektorzyklus as g

TAGE = pd.bdate_range("2019-01-01", "2021-12-31")


def renditen(seed: int = 1, n: int = 9, tage: pd.DatetimeIndex = TAGE, drift: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    x = rng.normal(0, .01, (len(tage), n))
    if drift:
        x += np.linspace(-.002, .002, n)
    r = pd.DataFrame(x, tage, [f"A{i}" for i in range(n)])
    r[g.MARKT] = rng.normal(0, .01, len(tage))
    r.iloc[0] = np.nan
    return r


def test_monatsenden_ohne_laufenden_monat():
    i = pd.bdate_range("2021-01-01", "2021-03-10")
    pos = g.monatsende_pos(i)
    assert [str(i[p].date()) for p in pos] == ["2021-01-29", "2021-02-26"]


def test_tage_der_beine_von_hand():
    r = renditen()
    p = {str(TAGE[q["d"]].date()): q for q in g.plan(TAGE, g.momentum(r.drop(columns=g.MARKT)))}
    q = p["2021-01-29"]
    tag = lambda b: [str(TAGE[t].date()) for t in q["tage"][b]]  # noqa: E731
    assert tag("bein1") == ["2021-02-01"]
    assert tag("bein2") == ["2021-02-02", "2021-02-03"]
    assert tag("bein3") == ["2021-02-15", "2021-02-16", "2021-02-17", "2021-02-18", "2021-02-19"]  # Schluss 12.02. (D'-10) bis 19.02. (D'-5)
    assert min(p) == "2019-12-31" and TAGE[p["2019-12-31"]["d"]] == TAGE[260]  # erste Position mit 252 Renditen ist 252, erstes Monatsende danach 260


def test_momentum_wie_kurse():
    r = renditen()
    px = (1 + r.fillna(0)).cumprod()
    m = g.momentum(r.drop(columns=g.MARKT))
    e = 400
    assert abs(m.iloc[e, 3] - (px.iloc[e, 3] / px.iloc[e - 252, 3] - 1)) < 1e-12
    assert m.iloc[251].isna().all() and m.iloc[252].notna().all()


def test_rangliste_und_kosten_von_hand():
    """Konstante Renditen: Gewinner +10 Bp jeden Tag, Verlierer 0. Dann ist alles nachrechenbar."""
    r = pd.DataFrame(0.0, TAGE, [f"A{i}" for i in range(9)] + [g.MARKT])
    r[["A0", "A1", "A2"]] = .001
    r.iloc[0] = np.nan
    s = g.strategie(r)
    assert all(set(q["gewinner"]) == {"A0", "A1", "A2"} for q in s["plan"])
    x, um, akt = s["wl_z"]
    d = g.bericht(x, um, akt, s["start"], TAGE[-1])
    voll = [q for q in s["plan"] if "bein3" in q["tage"]]
    tage = d["tage"]
    # je voller Durchgang: Bein 1 +10, Bein 2 gedreht 2 x -10, Bein 3 5 x +10 = +40 Bp; Umschlag 3 Beine x 4 = 12
    letzt = s["plan"][-1]
    brutto = (40 * len(voll) + 10 * len(letzt["tage"]["bein1"]) - 10 * len(letzt["tage"]["bein2"])) / tage
    assert abs(d["bp_0"] - brutto) < 1e-9
    assert abs(d["bp_0"] - d["bp_2"] - 2 * 12 * len(voll) / tage - 2 * 8 / tage) < 1e-9  # letzter Durchgang: Bein 1 und 2 ganz, ohne Bein 3
    assert abs(d["null_bei_bp"] * (d["bp_0"] - d["bp_2"]) / 2 - d["bp_0"]) < 1e-9
    assert abs(d["investiert"] - (8 * len(voll) + 3) / tage) < 1e-12
    # zweite Form: Gewinner gegen Markt (0) gleich, Bein 2 ungedreht +20 je Durchgang
    b = g.bericht(*s["wm"]["bein2_ungedreht"], s["start"], TAGE[-1])
    assert abs(b["bp_0"] - 20 * len(s["plan"]) / tage) < 1e-9


def test_eingebauter_effekt_wird_gefunden():
    """Gewinner bekommen am ersten Tag des Monats 1 % extra: Bein 1 stark, Bein 3 nicht."""
    tage = pd.bdate_range("2000-01-01", "2015-12-31")
    r = renditen(3, tage=tage)
    s = g.strategie(r)
    for q in s["plan"]:
        for t in q["tage"]["bein1"]:
            r.iloc[t, [r.columns.get_loc(c) for c in q["gewinner"]]] += .01
    s = g.strategie(r)
    b1 = g.bericht(*s["wl"]["bein1"], s["start"], tage[-1])
    assert b1["t_0"] > 5
    assert 3 < b1["bp_0"] < 6  # rund 100 Bp an einem von gut 21 Tagen, etwas weniger, weil der Zuschlag die Rangliste mit verschiebt
    assert abs(g.bericht(*s["wl"]["bein3"], s["start"], tage[-1])["t_0"]) < 3  # dort nur Zufall


def test_reiner_zufall_wird_nicht_gefunden():
    tage = pd.bdate_range("2000-01-01", "2015-12-31")
    t = []
    for seed in range(8):
        s = g.strategie(renditen(seed + 10, tage=tage))
        t.append(g.bericht(*s["wl_z"], s["start"], tage[-1])["t_0"])
    assert max(abs(v) for v in t) < 3.2 and np.std(t) < 1.6


def test_nw_t():
    rng = np.random.default_rng(5)
    t = [g.nw_t(pd.Series(rng.normal(0, 1, 500))) for _ in range(300)]
    assert .85 < np.std(t) < 1.2
    x = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0])
    e = x - x.mean()
    v = (e @ e) / 10 + 2 * sum((1 - k / 7) * (e[k:].to_numpy() @ e[:-k].to_numpy()) / 10 for k in range(1, 7))
    assert abs(g.nw_t(x) - x.mean() / np.sqrt(v / 10)) < 1e-12


def test_rechnen_offline(monkeypatch):
    rng = np.random.default_rng(7)
    tage = pd.bdate_range("1998-12-22", "2026-12-18")
    kurse = {t: pd.DataFrame({"Close": 50 * np.exp(np.cumsum(rng.normal(0, .01, len(tage))))}, tage) for t in g.SEKTOREN + [g.SPY]}
    monkeypatch.setattr(g, "yahoo", lambda t, *a, **k: kurse[t])
    ft = pd.bdate_range("1926-07-01", "2026-10-30")
    spalten = ["NoDur", "Durbl", "Manuf", "Enrgy", "Chems", "BusEq", "Telcm", "Utils", "Shops", "Hlth", "Money", "Other"]
    ind = pd.DataFrame(rng.normal(.03, 1, (len(ft), 12)), ft, spalten)
    fak = pd.DataFrame({"Mkt-RF": rng.normal(.03, 1, len(ft)), "SMB": 0.0, "HML": 0.0, "RF": .01}, ft)

    def french(name):
        if name.startswith("12_"):
            return {"Average Value Weighted Returns -- Daily": ind, "Average Equal Weighted Returns -- Daily": ind * 0}
        return {"Haupttabelle": fak}

    monkeypatch.setattr(g, "french", french)
    d = g.rechnen()
    assert d["urteil"] in ("haelt", "teils", "kippt")
    k = d["kennzahlen"]
    assert k["frage1"]["bis"] == "1998-11-30" and k["frage1"]["von"].startswith("1927")
    assert k["frage2"]["von"] == "2000-01-03" and k["frage2"]["bis"] == "2026-12-18"
    assert k["etf_bis_juni_2026"]["gegen_verlierer"]["bis"] == "2026-06-30"
    assert k["french_ab_1998"]["gegen_verlierer"]["von"] == "1998-12-01"
    assert .3 < k["frage2"]["investiert"] < .45
    assert len(json.dumps(d)) < 60000
