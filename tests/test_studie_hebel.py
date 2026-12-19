"""Studie 4 mit erfundenen Kursen."""
import numpy as np
import pandas as pd

from lab.studien import hebel as h
from lab.studien import werkzeug as w


def test_formel_von_hand():
    # +10 %, dann -10 %: Mittel 0, V = 0,02, ohne Zins und Gebühr. Echt: 1,2 * 0,8 = 0,96, Formel: 0,99² * exp(-0,02)
    s = np.array([100, 110, 99.0])
    assert np.isclose(h.formel(s, np.zeros(2), 1, 2, 0), .99**2 * np.exp(-.02)) and abs(h.formel(s, np.zeros(2), 1, 2, 0) - .96) < .001
    assert np.isclose(h.formel(s, np.array([.01, .02]), 2, 3, .01), .99**3 * np.exp(-2 * .03 - .02 - 3 * .02))
    # Tabelle aus der Vorarbeit: Zins 3,5 %, Schwankung 16 % und 50 %
    assert round(np.expm1(h.huerde(.035, .16)), 3) == .072 and round(np.expm1(h.huerde(.035, .5, 3)), 3) == .514


def test_formel_trifft_nachbau():
    i = pd.bdate_range("2010-01-01", periods=1260)
    m, rf = pd.Series(np.random.default_rng(0).normal(.0004, .011, 1260), i), pd.Series(.03 / 252, i)
    x = h.nachbau(m, rf, 2, .009, 0)
    s = np.cumprod(np.r_[1, 1 + m.to_numpy()])
    echt, soll = float((1 + x).prod()), h.formel(s, rf.to_numpy(), (i[-1] - i[0]).days / 365, 2)
    assert abs(np.log(echt / soll)) < .01
    a = h.aufschlag(h.nachbau(m, rf, 2, .009, .004), m, rf)
    assert abs(a["aufschlag"] - .004) < 1e-9


def test_fenster_und_urteil():
    i = pd.bdate_range("2009-01-01", "2016-08-17")
    f = h.fenster(i)
    assert str(i[f[0][0]].date()) == "2009-06-30" and str(i[f[0][1]].date()) == "2014-06-30" and str(i[f[-1][1]].date()) == "2016-07-29" and len(f) == 26
    assert [h.urteil(a) for a in (.5, .499, .25, .249)] == ["haelt", "teils", "teils", "kippt"]


def lauf(monkeypatch, mittel: float, vola: float) -> dict:
    rng, i = np.random.default_rng(5), pd.bdate_range("2006-01-02", "2026-12-18", name="Date")
    zins, kurs = pd.DataFrame({"Close": 2.0}, i), {"^IRX": pd.DataFrame({"Close": 2.0}, i)}
    cash = pd.Series(.02, i) * pd.Series(i, i).diff().dt.days.fillna(1) / 365
    for paare, b in ((h.PAARE, 2), (h.DREI, 3)):
        for g, e in paare.items():
            if e not in kurs:
                kurs[e] = pd.DataFrame({"Close": 100 * (1 + pd.Series(rng.normal(mittel, vola, len(i)), i)).cumprod()})
            kurs[g] = pd.DataFrame({"Close": 50 * (1 + h.nachbau(kurs[e]["Close"].pct_change().fillna(0), cash, b)).cumprod()})
    kurs["SSO"] = kurs["SSO"].drop(pd.Timestamp("2015-03-04"))
    m = pd.Series(rng.normal(.04, 1, len(j := pd.bdate_range("1926-07-01", "2026-10-30"))), j)
    monkeypatch.setattr(w, "yahoo", lambda t, b=True: kurs.get(t, zins))
    monkeypatch.setattr(h, "yahoo", lambda t, b=True: kurs.get(t, zins))
    monkeypatch.setattr(h, "french", lambda n: {"x": pd.DataFrame({"Mkt-RF": m, "RF": .01})})
    return h.rechnen()


def test_ganzer_lauf(monkeypatch):
    gut, schlecht = lauf(monkeypatch, .0008, .008), lauf(monkeypatch, .0001, .02)
    assert gut["urteil"] == "kippt" and schlecht["urteil"] == "haelt"
    p = gut["bild"]["paare"]["SSO"]
    assert p["fenster"] == 150 == len(gut["bild"]["fenster"]["SSO"]) and p["fehlende_tage"] == 1 and p["von"] == "2009-06-30" and p["bis"] == "2026-11-30"
    assert 0 < schlecht["bild"]["formelfehler"]["QLD"]["mittel"] < .7  # der eingebaute Kreditaufschlag von 0,5 %, den die Formel nicht kennt
    assert abs(gut["bild"]["finanzierung"]["aufschlag"] - .005) < .0005 and gut["kennzahlen"]["huerde"]["trifft"]["QLD"] > .9
    s = gut["bild"]["seit1926"]
    assert sum(z["fenster"] for z in s["jahrzehnte"].values()) == s["fenster"] and s["maxdd"]["zweifach"] < s["maxdd"]["einfach"] < 0
