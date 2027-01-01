"""Papierdepot, Teil 4, mit erfundenen Zahlen."""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab import mini
from lab.studien import werkzeug as w

T = pd.Timestamp


def eintrag(monat, original, forum, sieger=None):
    return {"monat": monat, "kauf": f"{monat}-04", "fonds": {"original": {"gewichte": original}, "sieger": {"gewichte": sieger or original}, "forum": {"liste": forum}}}


def test_umbauen_kostet_und_trifft_das_ziel():
    pos, bar = mini.umbauen({}, 100.0, eintrag("2027-01", {"A": .3, "B": .15}, []), "original")
    assert sum(pos.values()) + bar == pytest.approx(100 - .1 * .45)
    assert pos["A"] / (sum(pos.values()) + bar) == pytest.approx(.3)
    pos, bar = mini.umbauen({"A": 30.0, "B": 15.0}, 55.0, eintrag("2027-02", {"B": .15}, []), "original")
    assert set(pos) == {"B"} and sum(pos.values()) + bar == pytest.approx(100 - .1 * .3)


def test_forum_kuerzt_gewinner_nicht():
    e = eintrag("2027-01", {}, ["A", "B", "C", "D", "E"])
    pos, bar = mini.umbauen({}, 100.0, e, "forum")
    assert all(x == pytest.approx(20 * .999) for x in pos.values()) and bar == pytest.approx(0)
    pos["A"] = 60.0
    neu, bar = mini.umbauen(pos, 0.0, eintrag("2027-02", {}, ["A", "B", "C", "D", "F"]), "forum")
    assert neu["A"] == 60 and "E" not in neu and neu["F"] == pytest.approx(20 * .999**3) and bar == pytest.approx(0)


def test_verlauf_mit_verschwundener_aktie():
    e = [eintrag("2027-01", {"A": .3, "B": .3}, ["A"]), eintrag("2027-02", {"B": .3}, ["B"])]
    a = {"2027-01": {"renditen": {"A": .1, "B": -.1, "SPY": .02, "RSP": .01}, "weg": ["A"], "zins": .003}}
    v = mini.verlauf(e, a, {"B": .5, "SPY": .1, "RSP": 0.0}, 0.0)
    nach = (100 - .06) * (1 + .3 * .1 - .3 * .1 + .4 * .003)
    assert v["original"]["monate"][0]["rendite"] == pytest.approx(nach / 100 - 1)
    # A ist weg und liegt in Cash, nur B wird gehandelt
    b = .3 * (100 - .06) * .9
    assert v["original"]["wert"] == pytest.approx((nach - .001 * abs(.3 * nach - b)) * (1 + .3 * .5))
    assert v["spy"]["wert"] == pytest.approx(100 * 1.02 * 1.1) and v["gleich"]["wert"] == pytest.approx(100 * (1 + .009 + .0003))


def test_ein_umbautag_wie_in_der_studie(monkeypatch):
    rng = np.random.default_rng(4)
    tag = T("2026-12-31")
    tage = pd.bdate_range("2025-08-01", tag)
    monkeypatch.setattr(w, "geldmarkt", lambda i: pd.Series(.0001, i))
    kuerzel = [f"S{i}" for i in range(30)] + ["BRK.B"]
    k = {}
    for s in ["SPY", *kuerzel]:
        c = pd.Series(50 * np.exp(np.cumsum(rng.normal(.0005, .02, len(tage)))), tage)
        k[s.replace(".", "-")] = pd.DataFrame({"o": c * 1.001, "c": c, "a": c, "split": 0.0})
    cik = {s: i + 1 for i, s in enumerate(kuerzel)}
    f = []
    for s, c in cik.items():
        g = 1e8 * (1 + c % 7)
        for p, a, wert in (("NetIncomeLoss", "2025-10-01", g), ("GrossProfit", "2025-10-01", 3 * g), ("Assets", None, 1e10), ("WeightedAverageNumberOfDilutedSharesOutstanding", "2025-10-01", 1e8)):
            f.append({"cik": c, "posten": p, "start": pd.NaT if a is None else T(a), "ende": T("2026-09-30"), "eingereicht": T("2026-11-05"), "wert": wert})
    W, D = mini.aufbauen(kuerzel, k, tag, cik, pd.DataFrame(f), {c: [100, 2500, 3000, 1300, 2800, 3570, 4800, 4900, 5000, 3840][c % 10] for c in cik.values()})  # verschiedene Branchen, sonst lässt der Branchen-Deckel nur eine Aktie zu
    assert W.drin[0].all() and len(W.namen) == 31 and (W.r[0] == 0).all()
    x = mini.eintrag(W, D, tag, None)
    assert x["kauf"] == "2027-01-04" and x["monat"] == "2027-01"
    mom = {s: k[s]["c"][T("2026-11-30")] / k[s]["c"][T("2025-12-31")] - 1 for s in k if s != "SPY"}
    assert [s for s, _ in x["listen"]["momentum"][:2]] == sorted(mom, key=lambda s: -mom[s])[:2]
    val = {s: 1e8 * (1 + cik[s] % 7) / (1e8 * k[s]["c"].iloc[-1]) for s in kuerzel if s != "BRK.B"}
    assert x["listen"]["value"][0][1] == pytest.approx(max(val.values()), abs=1e-3) or x["listen"]["value"][0][0] == "BRK-B"
    ma = {s: k[s]["c"].tail(21).mean() / k[s]["c"].tail(200).mean() for s in k if s != "SPY"}
    assert x["fonds"]["forum"]["liste"] == sorted(ma, key=lambda s: -ma[s])[:5]
    assert sum(x["fonds"]["original"]["gewichte"].values()) <= .9 + 1e-9 and len(x["fonds"]["sieger"]["halten"]) == 2
    # Der Sieger hält, was noch unter den besten vier ist
    rang = [s for s, _ in x["listen"]["momentum"]]
    y = mini.eintrag(W, D, tag, {"fonds": {n: {"halten": [[rang[3], rang[2]], ["S1"], ["S2"]]} for n in ("original", "sieger")}})
    assert set(y["fonds"]["sieger"]["halten"][0]) == {rang[2], rang[3]} and set(y["fonds"]["original"]["halten"][0]) == set(rang[:2])


def test_lauf_schreibt_nur_was_faellig_ist(monkeypatch, tmp_path):
    monkeypatch.setattr(mini, "ORT", tmp_path)
    rufe = []
    monkeypatch.setattr(mini, "signal", lambda tag, vorher: rufe.append(tag) or eintrag("x", {"A": .3}, ["A"]) | {"monat": str(mini.naechster(tag).to_period("M")), "kauf": str(mini.naechster(tag).date())})
    monkeypatch.setattr(mini, "renditen", lambda e, bis, auf: ({"A": .1, "SPY": 0.0, "RSP": 0.0}, [], .003))
    ny = lambda s: datetime.fromisoformat(s).replace(tzinfo=mini_ny())
    mini.main(ny("2026-12-30T18:00"))
    assert not rufe
    mini.main(ny("2026-12-31T17:30"))
    mini.main(ny("2027-01-01T05:00"))
    assert rufe == [T("2026-12-31")] and [p.name for p in tmp_path.glob("*.json")] == ["2027-01.json"]
    mini.main(ny("2027-01-29T17:30"))
    mini.main(ny("2027-02-01T12:00"))  # Börse offen
    assert not list((tmp_path / "ende").glob("*"))
    mini.main(ny("2027-02-01T17:30"))
    assert [p.stem for p in (tmp_path / "ende").glob("*")] == ["2027-01"] and len(list(tmp_path.glob("2027-02.json"))) == 1
    assert json.loads((tmp_path / "ende/2027-01.json").read_text())["bis"] == "2027-02-01"


def mini_ny():
    from lab.papier import NY

    return NY


def test_live_laeuft_der_sieger_der_studie():
    f = json.loads((mini.ROOT / "app/src/data/studien/minifonds.json").read_text())["sieger"]["fonds"]
    m_, n, note, tricks = mini.FONDS["sieger"]
    assert [mini.m.SORTEN[s] for s in m_] == f["mischung"] and n == f["plaetze"] and bool(note) == f["gesamtnote"]
    assert [x for x, a in zip(mini.m.TRICKS, tricks) if a] == f["tricks"]


def test_vor_dem_kauf_kostet_die_auswahl_nichts():
    f = lambda *a: {"gewichte": {x: .45 for x in a}, "halten": [list(a)]}
    e = lambda monat, kauf, *a: {"monat": monat, "kauf": kauf, "fonds": {"original": f(*a), "sieger": f(*a), "forum": {"liste": list(a) + ["X", "Y", "Z"]}}}
    eins, zwei = e("2027-01", "2027-01-04", "A", "B"), e("2027-02", "2027-02-01", "B", "C")
    v = mini.zwischenstand([eins], {}, pd.Timestamp("2026-12-31"), None)
    assert v["original"]["wert"] == 100 and v["forum"]["wert"] == 100 and {p["aktie"] for p in v["original"]["positionen"]} == {"A", "B"}
    r = {"A": .2, "B": 0.0, "SPY": .1, "RSP": .1}
    v = mini.zwischenstand([eins, zwei], {}, pd.Timestamp("2027-01-29"), lambda x: (r, [], 0.0))
    alt = mini.zwischenstand([eins], {}, pd.Timestamp("2027-01-29"), lambda x: (r, [], 0.0))
    assert v["original"]["wert"] == alt["original"]["wert"] > 108 and v["spy"]["wert"] == pytest.approx(110)
    assert {p["aktie"] for p in v["original"]["positionen"]} == {"B", "C"} and {p["aktie"] for p in alt["original"]["positionen"]} == {"A", "B"}
