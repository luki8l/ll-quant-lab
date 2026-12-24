"""Fallen im Abendlauf von Teil 3. Jeder Test beschreibt das richtige Verhalten. Mit dem Stand vom 24.12.2026 schlagen sie fehl (xfail)."""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab import spruenge as s

T = pd.Timestamp
TAGE = s.boersentage(T("2026-11-02"), T("2027-03-31"))
LEIHE = pd.DataFrame({"gebuehr": [1.0], "frei": [5e5]}, index=["AAA"])
fund = lambda x: {"sym": x, "luecke": .2, "umsatz": 5.0, "wert": 3e8}
falle = lambda grund: pytest.mark.xfail(strict=True, reason=grund)


def kurse(anfang=10.0, faktor=None, tage=TAGE):
    c = pd.Series(anfang, tage)
    for t, f in (faktor or {}).items():
        c[c.index >= T(t)] *= f
    return pd.DataFrame({"open": c, "close": c, "offen": c, "roh": c, "volume": 1e6, "split": 0.0})


@pytest.fixture
def welt(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "ORT", tmp_path)
    monkeypatch.setattr(s, "APP", tmp_path / "app.json")
    q = {"AAA": kurse(), "IWM": kurse(200)}
    monkeypatch.setattr(s, "tageskurse", lambda sym, ab: {k: v for k, v in q.items() if k in sym})
    return q


def abend(liste, tag):
    """Ein Lauf --rechnen am Abend von `tag`, wie in main()."""
    x, trades = s.depot(liste, s.wege_laden(liste, T(tag)), T(tag))
    b = s.bericht(liste, x, trades, {"mu": 2.6e-4, "sigma": .0055}, datetime.now(timezone.utc))
    s.APP.write_text(json.dumps(b))
    return b


A = s.eintrag(T("2027-01-04"), [fund("AAA")], LEIHE, "x", [])  # letzter Tag: 2. Februar


@falle("Fehlt am letzten Abend die Tageskerze, wird der Kurs vom Vortag für immer archiviert")
def test_archiv_wartet_auf_den_letzten_kurs(welt):
    echt = kurse(faktor={"2027-02-02": 1.5})
    welt["AAA"] = echt.drop(T("2027-02-02"))  # Yahoo ist spät dran
    abend([A], "2027-02-02")
    welt["AAA"] = echt  # am nächsten Abend ist die Kerze da
    b = abend([A], "2027-02-03")
    assert b["trades"][0]["kurs"] < -.45  # der Kurs stieg am letzten Tag um 50 %


@falle("Eine Zusammenlegung, die Yahoo erst einen Tag später einrechnet, sieht aus wie eine Verzehnfachung")
def test_zusammenlegung_loest_keine_bremse_aus(welt):
    welt["AAA"] = kurse(faktor={"2027-01-14": 10})  # 1 zu 10, ältere Kurse noch nicht umgerechnet
    raus = s.verdoppelt([A], T("2027-01-14"))
    b = s.eintrag(T("2027-01-14"), [], LEIHE, "x", [A], raus=raus)
    welt["AAA"] = kurse()  # am nächsten Tag stimmt die Reihe wieder
    assert s.offen_nach([A, b], T("2027-01-15")) == {"AAA": "2027-01-04"}


@falle("Fehlende Kurse laufender Aktien und halb geladene Listen stehen in keinem Eintrag")
def test_luecken_stehen_im_eintrag(welt):
    del welt["AAA"]  # Yahoo liefert für die laufende Aktie heute nichts, die Notbremse ist blind
    (s.ORT / "2027-01-04.json").write_text(json.dumps(A))
    jetzt = datetime(2027, 1, 14, 22, 30, tzinfo=timezone.utc)
    s.aufschreiben(jetzt, False, suche=lambda t: ([], 21), leihe=lambda: (LEIHE, "x"))  # 21 Aktien mit Kursen reichen, egal wie viele gesucht waren
    e = json.loads((s.ORT / "2027-01-14.json").read_text())
    assert "AAA" in json.dumps({k: v for k, v in e.items() if k != "offen"}) or "21" in json.dumps(e)


@falle("Eröffnet die Aktie am Einstiegstag nicht, gibt es keinen Trade, aber der Platz bleibt 20 Tage belegt und der Stand heißt ewig wartet")
def test_ohne_eroeffnung_kein_platz(welt):
    welt["AAA"] = kurse().drop(T("2027-01-05"))
    b = abend([A], "2027-01-08")
    assert b["trades"][0]["stand"] != "wartet"


@falle("Schließt die Börse außerplanmäßig am letzten Tag, wird der Trade nie fertig")
def test_staatstrauer_am_letzten_tag(welt):
    welt["AAA"], welt["IWM"] = (x.drop(T("2027-02-02")) for x in (welt["AAA"], welt["IWM"]))
    b = abend([A], "2027-02-10")
    assert b["trades"][0]["stand"] == "fertig"


@falle("Das Urteil des Beweisglases wird jede Nacht neu gerechnet und kann nach einer Kurskorrektur wieder aufgehen")
def test_urteil_steht_fest(welt):
    welt["AAA"] = kurse(faktor={"2027-01-07": .3})
    vorher = abend([A], "2027-01-08")
    welt["AAA"] = kurse()  # Yahoo korrigiert den alten Kurs
    nachher = abend([A], "2027-01-11")
    assert vorher["beweis"]["stand"] == "belegt" and nachher["beweis"]["stand"] == "belegt"


@falle("Nach der Notbremse am nächsten Morgen ausgesetzt: abgerechnet wird zum letzten Schluss statt zur nächsten Eröffnung")
def test_bremse_bei_ausgesetzter_aktie(welt):
    x = kurse(faktor={"2027-01-14": 2.5, "2027-01-20": 2})
    welt["AAA"] = x.drop([T("2027-01-15"), T("2027-01-19")])  # zwei Handelstage ausgesetzt, eröffnet beim Fünffachen
    b = s.eintrag(T("2027-01-14"), [], LEIHE, "x", [A], raus=["AAA"])
    for tag in ("2027-01-15", "2027-01-19", "2027-01-20"):
        r = abend([A, b], tag)
    assert np.isclose(r["trades"][0]["weg"][-1], 5)


def test_ersatzlauf_ohne_leihliste_schreibt_nichts(welt):
    """Kein Fehler im engen Sinn, aber in den Regeln steht nicht, was ein Tag ohne Eintrag bedeutet."""
    def kaputt():
        raise RuntimeError("Leihliste nicht erreichbar")
    with pytest.raises(RuntimeError):
        s.aufschreiben(datetime(2027, 1, 5, 4, 0, tzinfo=timezone.utc), True, suche=lambda t: ([], 50), leihe=kaputt)
    assert not list(s.ORT.glob("20*.json"))


def test_dividende_und_split_aendern_alte_werte_nicht(welt):
    """Gegenprobe: Rückwirkend bereinigte Kurse sind unschädlich, weil Einstieg und Kurs aus derselben Abfrage kommen."""
    welt["AAA"] = kurse(faktor={"2027-01-12": .9})
    a = abend([A], "2027-01-13")
    welt["AAA"][["open", "close"]] *= .97 / 10
    b = abend([A], "2027-01-13")
    assert np.allclose(a["nav_netto"], b["nav_netto"])
