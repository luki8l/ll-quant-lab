"""Nr. 46 mit erfundenen Daten und der Struktur echter Turniere."""
import numpy as np
import pandas as pd

from lab.studien import wmtrade as m


def turnier():
    z = [("2012-06-08", "Germany", "France", 1, 0), ("2012-06-09", "Spain", "Italy", 1, 1)]
    z += [(f"2012-06-{20 + i}", "Germany", "France", 2, 0) for i in range(6)] + [("2012-07-01", "Spain", "Italy", 1, 1)]
    return pd.DataFrame(z, columns=["date", "home_team", "away_team", "home_score", "away_score"]).assign(tournament="UEFA Euro")


def test_ko_und_elfmeter():
    e = pd.DataFrame([("2012-07-01", "Spain", "Italy", "Italy")], columns=["date", "home_team", "away_team", "winner"])
    s = m.spiele(turnier(), e)
    assert s["ko"].sum() == 7 and s.iloc[-1]["verlierer"] == "Spain" and s.iloc[-1]["elfmeter"] and pd.isna(s.iloc[1]["verlierer"])


def test_platz_drei_faellt_weg():
    z = pd.DataFrame([(f"2010-07-{1 + i:02d}", "Germany", "France", 1, 0) for i in range(16)], columns=["date", "home_team", "away_team", "home_score", "away_score"]).assign(tournament="FIFA World Cup")
    s = m.spiele(z, pd.DataFrame(columns=["date", "home_team", "away_team", "winner"]))
    assert len(s) == 15 and pd.Timestamp("2010-07-15") not in set(s["tag"])


def test_rendite_am_naechsten_handelstag_gegen_unbeteiligte():
    i = pd.bdate_range("2012-06-01", "2012-07-10")
    r = {"Europa": {n: pd.Series(.01, i) for n in ("Germany", "France", "Spain", "Italy", "Austria")}}
    r["Europa"]["France"].loc["2012-06-25"] = -.02
    t, x = m.abnormal(r, "France", pd.Timestamp("2012-06-23"), "Germany")  # Samstag, also Montag
    assert t == pd.Timestamp("2012-06-25") and abs(x + .03) < 1e-12


def test_beide_wetten_und_buendeln():
    i = pd.bdate_range("2012-06-01", "2012-07-10")
    r = {"Europa": {n: pd.Series(0.0, i) for n in ("Germany", "France", "Spain", "Italy", "Austria")}}
    for t in i:
        r["Europa"]["France"].loc[t] = -.004
    a = m.auswerten(m.spiele(turnier(), pd.DataFrame([("2012-07-01", "Spain", "Italy", "Italy")], columns=["date", "home_team", "away_team", "winner"])), r)
    b = a["beide"]
    assert len(b) == 7 and abs(b.iloc[0]["wert"] - (.002 - m.KOSTEN)) < 1e-9
    k = m.kenn(pd.DataFrame({"wert": [-.01, -.01, -.02, 0], "handelstag": [1, 1, 2, 3]}))
    assert k["n"] == 4 and k["tage"] == 3 and k["t"] < 0
