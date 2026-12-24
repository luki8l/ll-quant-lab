import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab import spruenge as s

T = pd.Timestamp
TAGE = s.boersentage(T("2026-11-02"), T("2027-03-31"))


def kurse(anfang=10.0, faktor=None, tage=TAGE):
    c = pd.Series(anfang, tage)
    for t, f in (faktor or {}).items():
        c[c.index >= T(t)] *= f
    return pd.DataFrame({"open": c, "close": c, "offen": c, "roh": c, "volume": 1e6, "split": 0.0})


LEIHE = pd.DataFrame({"gebuehr": [1.0, 36.0, 80.0, 2.0], "frei": [5e5, 2000, 9000, 100]}, index=["AAA", "BBB", "CCC", "DDD"])
fund = lambda x, u=5.0: {"sym": x, "luecke": .2, "umsatz": u, "wert": 3e8}


def test_leihliste_lesen():
    kopf = "#BOF|2027.01.04|22:00:01\n#SYM|CUR|NAME|CON|ISIN|REBATERATE|FEERATE|AVAILABLE|FIGI|\n"
    z = "".join(f"X{i}|USD|N|1|I|3.8|0.25|>10000000|F|\n" for i in range(6000)) + "BRK B|USD|N|1|I|3.8|0.5|900|F|\nEUR|EUR|N|1|I|3.8|9|900|F|\n"
    d, st = s.liste_lesen(kopf + z + "#EOF|6002")
    assert d.at["X1", "frei"] == 1e7 and d.at["BRK-B", "gebuehr"] == .5 and "EUR" not in d.index and st == "2027.01.04 22:00:01"
    with pytest.raises(RuntimeError):
        s.liste_lesen(kopf + z)  # Ende fehlt, also abgebrochen übertragen


def test_signal_nur_aus_der_vergangenheit():
    x = kurse()
    t = TAGE[30]
    x.loc[t, "offen"], x.loc[t, "volume"] = 10.6, 4e6
    m = s.merkmale(x)
    assert s.signal(m).sum() == 1 and s.signal(m)[t] and np.isclose(m.at[t, "umsatz"], 4) and np.isclose(m.at[t, "luecke"], .06)
    y = x.copy()
    y.loc[y.index > t, ["offen", "roh", "volume"]] *= 7
    assert s.merkmale(y).loc[:t].equals(m.loc[:t])
    x.loc[TAGE[25], "split"] = 10
    assert not s.signal(s.merkmale(x)).any()


def test_eintrag_sortiert_und_lehnt_ab():
    e = s.eintrag(T("2027-01-04"), [fund("AAA", 3.1), fund("BBB", 9), fund("CCC"), fund("DDD"), fund("EEE")], LEIHE, "x", [])
    assert [n["sym"] for n in e["neu"]] == ["BBB", "AAA"]
    assert {n["sym"]: n["grund"] for n in e["nicht"]} == {"CCC": "zu teuer", "DDD": "nicht zu leihen", "EEE": "nicht zu leihen"}
    f = s.eintrag(T("2027-01-05"), [fund("AAA")], LEIHE, "x", [e])
    assert f["nicht"][0]["grund"] == "läuft schon" and f["offen"]["BBB"] == {"seit": "2027-01-04", "gebuehr": 36.0}


def test_platz_und_laufzeit(monkeypatch):
    monkeypatch.setattr(s, "PLAETZE", 1)
    e = s.eintrag(T("2027-01-04"), [fund("AAA", 9), fund("BBB")], LEIHE, "x", [])
    assert e["nicht"][0] | {"grund": "kein Platz"} == e["nicht"][0]
    ende = s.letzter_tag(T("2027-01-04"))
    assert len(s.boersentage(T("2027-01-05"), ende)) == 20 and ende == T("2027-02-02")  # Martin Luther King ist frei
    assert s.offen_nach([e], T("2027-02-01")) == {"AAA": "2027-01-04"} and s.offen_nach([e], ende) == {}


def test_trade_kurs_gebuehr_kosten():
    x, i = kurse(faktor={"2027-01-07": .9}), kurse(200, {"2027-01-07": 1.01})
    v = s.verlauf(x, i, T("2027-01-04"), T("2027-01-11"))
    assert len(v) == 5 and np.isclose(v["aktie"].iloc[-1], .9)
    t = s.trade(v, {}, 36.0, True)
    assert np.isclose(t["kurs"].sum(), .1 + .01 - .0025 * 1.9 - .0001 * 2.01)
    # 5. Januar bis 11. Januar: sechs Kalendertage, zwei davon zum Einstiegskurs, vier zu 0,9
    assert np.isclose(t["leihe"].sum(), .36 / 360 * 1.02 * (2 + 4 * .9))
    assert np.isclose(t["leihe"].iloc[-1], .36 / 360 * 1.02 * 3 * .9)  # über das Wochenende drei Tage
    # Ab dem 6. Januar kostet das Leihen doppelt so viel
    u = s.trade(v, {"2027-01-06": 72.0}, 36.0, True)
    assert np.isclose(u["leihe"].sum(), .36 / 360 * 1.02 * (1 + 2 * (1 + 4 * .9)))


def test_notbremse():
    x, i = kurse(faktor={"2027-01-07": 2.5, "2027-01-08": 1.2}), kurse(200)
    a = s.eintrag(T("2027-01-04"), [fund("AAA")], LEIHE, "x", [])
    b = s.eintrag(T("2027-01-07"), [], LEIHE, "x", [a], raus=["AAA", "FREMD"])
    assert b["raus"] == ["AAA"] and s.offen_nach([a, b], T("2027-01-08")) == {}
    bis, morgens = s.ende([a, b], "AAA", "2027-01-04")
    assert bis == T("2027-01-08") and morgens
    x.loc["2027-01-08", "open"] = 28
    v = s.verlauf(x, i, T("2027-01-04"), bis, True)
    r, trades = s.depot([a, b], {("2027-01-04", "AAA"): v}, T("2027-01-29"))
    assert trades[0]["stand"] == "fertig" and trades[0]["bremse"] and np.isclose(trades[0]["kurs"], -1.8 - .0025 * 3.8 - .0002)
    assert np.isclose(r["kurs"].sum(), trades[0]["kurs"] / 40) and len(r) == len(s.boersentage(T("2027-01-05"), T("2027-01-29")))


def test_verschwundene_aktie_behaelt_letzten_kurs():
    x = kurse()
    x = x[x.index <= T("2027-01-08")]
    v = s.verlauf(x, kurse(200), T("2027-01-04"), T("2027-01-15"))
    assert len(v) == 9 and np.isclose(v["aktie"].iloc[-1], 1)
    assert s.verlauf(x[x.index < T("2027-01-05")], kurse(200), T("2027-01-04"), T("2027-01-15")) is None


def test_schreiben_nie_doppelt_und_erst_ab_start(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "ORT", tmp_path)
    abend = lambda t: datetime(2027, 1, t, 22, 30, tzinfo=timezone.utc)
    rufe = dict(suche=lambda t: ([fund("AAA")], 50), leihe=lambda: (LEIHE, "x"), pruefe=lambda l, t: [])
    assert s.aufschreiben(datetime(2026, 12, 30, 22, 30, tzinfo=timezone.utc), False, **rufe) is None
    assert s.aufschreiben(abend(4), False, **rufe) == "2027-01-04.json"
    assert s.aufschreiben(abend(4), True, **rufe) is None
    assert s.aufschreiben(datetime(2027, 1, 5, 15, 0, tzinfo=timezone.utc), True, **rufe) is None  # Börse offen
    with pytest.raises(RuntimeError):
        s.aufschreiben(abend(5), False, **(rufe | {"suche": lambda t: ([], 3)}))
    assert s.aufschreiben(abend(5), True, **(rufe | {"suche": lambda t: ([], 3)})) == "2027-01-05.json"
    e = s.eintraege()
    assert "Keine Signale" in e[1]["hinweis"] and list(e[1]["offen"]) == ["AAA"]


def test_archiv_und_bericht(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "ORT", tmp_path)
    monkeypatch.setattr(s, "APP", tmp_path / "app.json")
    q = {"AAA": kurse(faktor={"2027-01-12": .8}), "BBB": kurse(faktor={"2027-01-12": 1.1}), "IWM": kurse(200)}
    monkeypatch.setattr(s, "tageskurse", lambda sym, ab: {k: v for k, v in q.items() if k in sym})
    a = s.eintrag(T("2027-01-04"), [fund("AAA"), fund("BBB")], LEIHE, "x", [])
    basis = {"mu": 3e-4, "sigma": .006}
    x, tr = s.depot([a], s.wege_laden([a], T("2027-01-04")), T("2027-01-04"))
    b = s.bericht([a], x, tr, basis, datetime.now(timezone.utc))
    assert b["trades"][0]["stand"] == "wartet" and b["beweis"]["fuellung"] == .5 and b["tage"] == []
    x, tr = s.depot([a], s.wege_laden([a], T("2027-01-20")), T("2027-01-20"))
    s.APP.write_text(json.dumps(s.bericht([a], x, tr, basis, datetime.now(timezone.utc))))
    assert {t["stand"] for t in tr} == {"läuft"} and not (tmp_path / "ende").exists()
    del q["BBB"]  # verschwindet bei Yahoo: der gespeicherte Weg gilt weiter
    w = s.wege_laden([a], T("2027-02-03"))
    assert np.isclose(w["2027-01-04", "BBB"]["aktie"].iloc[-1], 1.1) and len(w["2027-01-04", "BBB"]) == 20
    assert len(list((tmp_path / "ende").glob("*.json"))) == 2
    del q["AAA"]
    x, tr = s.depot([a], s.wege_laden([a], T("2027-02-10")), T("2027-02-10"))
    b = s.bericht([a], x, tr, basis, datetime.now(timezone.utc))
    assert b["fertig"]["n"] == 2 and b["fertig"]["gewonnen"] == 1 and np.isclose(x["netto"].sum(), sum(t["netto"] for t in tr) / 40)
    json.dumps(b)
