"""Nr. 42 Monatsende mit erfundenen Renditen."""
import numpy as np
import pandas as pd

from lab.studien import monatsende as s


def test_nullkupon_rollt_und_reagiert():
    i = pd.DatetimeIndex(["2024-01-05", "2024-01-08"])  # drei Tage
    y = pd.DataFrame({"SVENY09": [.03, .03], "SVENY10": [.04, .04]}, index=i)
    h = 3 / 365
    assert abs(s.nullkupon(y, 10).iloc[0] - (.4 - (10 - h) * (.04 - h * .01))) < 1e-12
    vorher = s.nullkupon(y, 10).iloc[0]
    y.iloc[1] += .001  # Rendite steigt um 10 Basispunkte: rund 1 % weniger
    assert abs(s.nullkupon(y, 10).iloc[0] - vorher + (10 - h) * .001) < 1e-12


def test_zins_an_anleihe_feiertagen():
    i = pd.bdate_range("2024-10-10", "2024-10-16")
    rf = pd.Series(.0002, index=i)
    r = pd.Series(.001, index=i.drop(pd.Timestamp("2024-10-14")))  # Anleihemarkt zu, Börse offen
    x = s.ueber_zins(r, rf)
    assert abs(x["2024-10-15"] - (.001 - .0004)) < 1e-12 and abs(x["2024-10-11"] - .0008) < 1e-12 and abs(x.iloc[0] - .0008) < 1e-12
    y = s.ueber_zins(pd.Series(.001, index=pd.bdate_range("2024-10-15", "2024-10-18")), rf)
    assert abs(y["2024-10-18"] - .0008) < 1e-12  # nach dem Ende der Zinsdaten


def test_stellen_und_fenster():
    i = pd.bdate_range("2024-01-01", "2024-03-15")
    x = pd.Series(0.0, index=i)
    x["2024-01-29":"2024-01-31"] = [.01, .02, .03]
    x["2024-01-26"] = 9.0
    f = s.fenster(x, 3, .001)
    assert abs(f[pd.Period("2024-01")] - (.06 - .002)) < 1e-12 and pd.Period("2024-03") not in f.index  # angefangener Monat fehlt
    assert abs(s.rest(x)[pd.Period("2024-01")] - 9.0) < 1e-12


def test_ganzer_ablauf(monkeypatch):
    g = np.random.default_rng(5)
    i = pd.bdate_range("1971-08-16", "2026-12-18")
    hint = s.stellen(i)["hinten"]
    dy = g.normal(0, .0006, len(i)) - np.where(hint <= 3, .0003, 0)
    y10 = .06 + pd.Series(dy, index=i).cumsum()
    y = pd.DataFrame({f"SVENY{j:02d}": y10 for j in range(1, 11)})
    monkeypatch.setattr(s, "gsw", lambda: y)
    monkeypatch.setattr(s, "zins", lambda: pd.Series(.0001, index=i[i <= "2026-10-30"]))
    e = pd.bdate_range("2002-07-30", "2026-12-18")
    he = s.stellen(e)["hinten"]
    monkeypatch.setattr(s.w, "yahoo", lambda t, *a, **k: pd.DataFrame({"Close": 100 * np.exp(np.cumsum(g.normal(0, .004, len(e)) + np.where(he <= 3, .002, 0)))}, index=e))
    d = s.rechnen()
    k = d["kennzahlen"]
    assert d["urteil"] == "haelt" and d["bis"] == "2026-11-30"
    assert k["frage1"]["monate"] == 221 and k["frage2"]["monate"] == 84
    assert 60 < k["nachbau"]["10"]["n3"]["mittel_bp"] < 130 and k["neu_kosten"]["IEF"]["k2"]["mittel_bp"] < k["frage2"]["mittel_bp"]
    assert set(d["bild"]["jahre"]) == {str(j) for j in range(2019, 2027)}
