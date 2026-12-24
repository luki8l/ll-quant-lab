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
    v, fertig = s.verlauf(x, i, T("2027-01-04"), T("2027-01-11"), False, T("2027-01-29"))
    assert fertig and len(v) == 5 and np.isclose(v["aktie"].iloc[-1], .9)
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
    b = s.eintrag(T("2027-01-07"), [], LEIHE, "x", [a], lage={"raus": ["AAA", "FREMD"]})
    assert b["raus"] == ["AAA"] and s.offen_nach([a, b], T("2027-01-08")) == {}
    bis, morgens = s.ende([a, b], "AAA", "2027-01-04")
    assert bis == T("2027-01-08") and morgens
    x.loc["2027-01-08", "open"] = 28
    v = s.verlauf(x, i, T("2027-01-04"), bis, True, T("2027-01-29"))
    r, trades = s.depot([a, b], {("2027-01-04", "AAA"): v}, T("2027-01-29"))
    assert trades[0]["stand"] == "fertig" and trades[0]["bremse"] and np.isclose(trades[0]["kurs"], -1.8 - .0025 * 3.8 - .0002)
    assert np.isclose(r["kurs"].sum(), trades[0]["kurs"] / 40) and len(r) == len(s.boersentage(T("2027-01-05"), T("2027-01-29")))


def test_ausgesetzt_am_ende_zaehlt_der_erste_kurs_danach():
    x = kurse(faktor={"2027-01-20": 3})
    lueckig = x.drop([T("2027-01-14"), T("2027-01-15"), T("2027-01-19")])
    v, fertig = s.verlauf(lueckig, kurse(200), T("2027-01-04"), T("2027-01-14"), False, T("2027-01-19"))
    assert not fertig and np.isclose(v["aktie"].iloc[-1], 1)
    v, fertig = s.verlauf(lueckig, kurse(200), T("2027-01-04"), T("2027-01-14"), False, T("2027-01-29"))
    assert fertig and np.isclose(v["aktie"].iloc[-1], 3) and v.index[-1] == T("2027-01-20")
    weg = x[x.index <= T("2027-01-08")]  # kommt nie wieder: nach 20 Handelstagen Wartezeit gilt der letzte Kurs
    v, fertig = s.verlauf(weg, kurse(200), T("2027-01-04"), T("2027-01-14"), False, T("2027-02-10"))
    assert not fertig
    v, fertig = s.verlauf(weg, kurse(200), T("2027-01-04"), T("2027-01-14"), False, T("2027-03-10"))
    assert fertig and np.isclose(v["aktie"].iloc[-1], 1)
    assert s.verlauf(x[x.index < T("2027-01-05")], kurse(200), T("2027-01-04"), T("2027-01-15"), False, T("2027-01-29")) == (None, False)


def test_schreiben_nie_doppelt_und_erst_ab_start(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "ORT", tmp_path)
    abend = lambda t: datetime(2027, 1, t, 22, 30, tzinfo=timezone.utc)
    rufe = dict(suche=lambda t: ([fund("AAA")], 50, 50), leihe=lambda: (LEIHE, "x"), pruefe=lambda l, t: {})
    assert s.aufschreiben(datetime(2026, 12, 30, 22, 30, tzinfo=timezone.utc), False, **rufe) is None
    assert s.aufschreiben(abend(4), False, **rufe) == "2027-01-04.json"
    assert s.aufschreiben(abend(4), True, **rufe) is None
    assert s.aufschreiben(datetime(2027, 1, 5, 15, 0, tzinfo=timezone.utc), True, **rufe) is None  # Börse offen
    with pytest.raises(RuntimeError):
        s.aufschreiben(abend(5), False, **(rufe | {"suche": lambda t: ([], 30, 60)}))
    assert s.aufschreiben(abend(5), True, **(rufe | {"suche": lambda t: ([], 30, 60)})) == "2027-01-05.json"
    e = s.eintraege()
    assert "Keine Signale" in e[1]["hinweis"] and list(e[1]["offen"]) == ["AAA"]


@pytest.fixture
def welt(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "ORT", tmp_path)
    monkeypatch.setattr(s, "APP", tmp_path / "app.json")
    q = {"AAA": kurse(), "IWM": kurse(200)}
    monkeypatch.setattr(s, "tageskurse", lambda sym, ab: {k: v for k, v in q.items() if k in sym})
    return q


def abend(liste, tag, basis=None):
    """Ein Lauf --rechnen am Abend von `tag`, wie in main()."""
    x, trades = s.depot(liste, s.wege_laden(liste, T(tag)), T(tag))
    b = s.bericht(liste, x, trades, basis or {"mu": 3e-4, "sigma": .006}, datetime.now(timezone.utc))
    s.APP.write_text(json.dumps(b))
    return b


A = s.eintrag(T("2027-01-04"), [fund("AAA")], LEIHE, "x", [])  # letzter Tag: 2. Februar


def test_archiv_und_bericht(welt):
    welt |= {"AAA": kurse(faktor={"2027-01-12": .8}), "BBB": kurse(faktor={"2027-01-12": 1.1})}
    a = s.eintrag(T("2027-01-04"), [fund("AAA"), fund("BBB")], LEIHE, "x", [])
    b = abend([a], "2027-01-04")
    assert b["trades"][0]["stand"] == "wartet" and b["beweis"]["fuellung"] == .5 and b["tage"] == []
    b = abend([a], "2027-01-20")
    assert {t["stand"] for t in b["trades"]} == {"läuft"} and not (s.ORT / "ende").exists()
    del welt["BBB"]  # verschwindet bei Yahoo: der gespeicherte Weg gilt weiter, abgerechnet wird nach der Wartezeit
    b = abend([a], "2027-02-03")
    assert {t["sym"]: t["stand"] for t in b["trades"]} == {"AAA": "fertig", "BBB": "läuft"} and not (s.ORT / "ende").exists()
    b = abend([a], "2027-02-05")
    assert [p.name for p in (s.ORT / "ende").glob("*")] == ["2027-01-04-AAA.json"]
    del welt["AAA"]
    b = abend([a], "2027-03-10")
    assert b["fertig"]["n"] == 2 and b["fertig"]["gewonnen"] == 1 and len(list((s.ORT / "ende").glob("*"))) == 2
    x, tr = s.depot([a], s.wege_laden([a], T("2027-03-10")), T("2027-03-10"))
    assert np.isclose(x["netto"].sum(), sum(t["netto"] for t in tr) / 40)


# Die Fallen aus der Gegenprüfung vom 24.12.2026

def test_archiv_wartet_auf_den_letzten_kurs(welt):
    echt = kurse(faktor={"2027-02-02": 1.5})
    welt["AAA"] = echt.drop(T("2027-02-02"))  # Yahoo ist spät dran
    assert abend([A], "2027-02-02")["trades"][0]["stand"] == "läuft"
    welt["AAA"] = echt
    t = abend([A], "2027-02-03")["trades"][0]
    assert t["kurs"] < -.45 and t["stand"] == "fertig" and t["bis"] == "2027-02-02"


def test_zusammenlegung_loest_keine_bremse_aus(welt):
    welt["AAA"] = kurse(faktor={"2027-01-14": 10})  # 1 zu 10, ältere Kurse noch nicht umgerechnet
    for zweite in (lambda x: .01, lambda x: None):
        lage = s.pruefen([A], T("2027-01-14"), zweite)
        assert lage["unklar"] == ["AAA"] and lage["raus"] == []
    b = s.eintrag(T("2027-01-14"), [], LEIHE, "x", [A], lage=lage)
    assert b["unklar"] == ["AAA"] and s.offen_nach([A, b], T("2027-01-15")) == {"AAA": "2027-01-04"}
    assert s.pruefen([A], T("2027-01-14"), lambda x: 8.7)["raus"] == ["AAA"]  # von Yahoo bestätigt: echte Verzehnfachung


def test_notbremse_auch_am_vorletzten_tag(welt):
    welt["AAA"] = kurse(faktor={"2027-01-28": 1.45, "2027-01-29": 1.4})
    assert s.pruefen([A], T("2027-01-28"))["raus"] == [] and s.pruefen([A], T("2027-01-29"))["raus"] == ["AAA"]
    assert s.pruefen([A], T("2027-02-01"))["raus"] == ["AAA"]  # vorletzter Tag
    b = s.eintrag(T("2027-02-01"), [], LEIHE, "x", [A], lage={"raus": ["AAA"]})
    assert s.ende([A, b], "AAA", "2027-01-04") == (T("2027-02-02"), True)


def test_luecken_stehen_im_eintrag(welt):
    del welt["AAA"]
    (s.ORT / "2027-01-04.json").write_text(json.dumps(A))
    jetzt = datetime(2027, 1, 14, 22, 30, tzinfo=timezone.utc)
    s.aufschreiben(jetzt, False, suche=lambda t: ([], 50, 60), leihe=lambda: (LEIHE, "x"))
    assert json.loads((s.ORT / "2027-01-14.json").read_text())["ohne_kurs"] == ["AAA"]
    with pytest.raises(RuntimeError):
        s.aufschreiben(datetime(2027, 1, 15, 22, 30, tzinfo=timezone.utc), False, suche=lambda t: ([], 21, 60), leihe=lambda: (LEIHE, "x"))


def test_ohne_eroeffnung_faellt_der_trade_aus(welt):
    welt["AAA"] = kurse().drop(T("2027-01-05"))
    assert s.pruefen([A], T("2027-01-05"))["ohne_kurs"] == ["AAA"]
    lage = s.pruefen([A], T("2027-01-06"))
    assert lage["ausgefallen"] == ["AAA"]
    b = s.eintrag(T("2027-01-06"), [], LEIHE, "x", [A], lage=lage)
    r = abend([A, b], "2027-01-08")
    assert r["trades"][0]["stand"] == "ausgefallen" and s.offen_nach([A, b], T("2027-01-07")) == {} and r["nav_netto"][-1] == 100


def test_staatstrauer_am_letzten_tag(welt):
    welt["AAA"], welt["IWM"] = (x.drop(T("2027-02-02")) for x in (welt["AAA"], welt["IWM"]))
    t = abend([A], "2027-02-10")["trades"][0]
    assert t["stand"] == "fertig" and t["bis"] == "2027-02-03"


def test_urteil_steht_fest(welt):
    welt["AAA"] = kurse()
    welt["AAA"].loc[T("2027-01-05"):, "close"] *= .3
    basis = {"mu": .0175, "sigma": .005}
    vorher = abend([A], "2027-01-08", basis)
    welt["AAA"] = kurse()  # Yahoo korrigiert den alten Kurs
    nachher = abend([A], "2027-01-11", basis)
    assert vorher["beweis"] == nachher["beweis"] and vorher["beweis"]["stand"] == "belegt" and vorher["beweis"]["am"] == "2027-01-05"


def test_bremse_bei_ausgesetzter_aktie(welt):
    x = kurse(faktor={"2027-01-14": 2.5, "2027-01-20": 2})
    welt["AAA"] = x.drop([T("2027-01-15"), T("2027-01-19")])  # zwei Handelstage ausgesetzt, eröffnet beim Fünffachen
    b = s.eintrag(T("2027-01-14"), [], LEIHE, "x", [A], lage={"raus": ["AAA"]})
    for tag in ("2027-01-15", "2027-01-19", "2027-01-20"):
        r = abend([A, b], tag)
    assert np.isclose(r["trades"][0]["weg"][-1], 5) and r["trades"][0]["stand"] == "fertig"


def test_dividende_und_split_aendern_alte_werte_nicht(welt):
    welt["AAA"] = kurse(faktor={"2027-01-12": .9})
    a = abend([A], "2027-01-13")
    welt["AAA"][["open", "close"]] *= .97 / 10
    assert np.allclose(a["nav_netto"], abend([A], "2027-01-13")["nav_netto"])
