"""Nr. 45 mit erfundenen Daten."""
import json

import numpy as np
import pandas as pd

from lab.studien import steuerfonds as s


def kurs(r, start="1998-01-02", umsatz=1e6):
    i = pd.bdate_range(start, periods=len(r))
    k = 10 * np.cumprod(1 + np.asarray(r))
    return pd.DataFrame({"Close": k, "Adj Close": k, "Volume": umsatz / k}, index=i)


def test_termin_weihnachten_und_januar():
    kal = pd.bdate_range("2025-01-01", "2026-03-31").drop([pd.Timestamp("2025-12-25"), pd.Timestamp("2026-01-01")])
    k, v = s.termin(kal, 2026)
    assert str(kal[k].date()) == "2025-12-24" and str(kal[v].date()) == "2026-01-30"
    k, v = s.termin(kal, 2025, monat=6)
    assert str(kal[k].date()) == "2025-05-26" and str(kal[v].date()) == "2025-06-30"


def test_putzen_nur_wenn_es_zurueckgeht():
    r = pd.Series([0, .5, -1 / 3, .3, 0])
    assert np.allclose(s.putzen(r), [0, 0, 0, .3, 0])


def test_januar_sprung_wird_gefunden_und_sonst_nichts():
    kal = pd.bdate_range("1998-01-02", "2010-12-31")
    g = np.random.default_rng(1)
    f = {}
    for n in range(12):
        r = g.normal(0, .002, len(kal))
        for j in range(1999, 2011):
            k, v = s.termin(kal, j)
            r[k + 1] += .03 if n < 6 else 0
        f[str(n)] = s.fonds(kurs(r), kal)
    eins = pd.Series(1.0, kal)
    h = s.lauf(f, kal, eins, eins, range(2000, 2011))
    assert abs(h["brutto"].mean() - .015) < .003 and abs(h["mehr"].mean() - .012) < .003 and (h["fonds"] == 12).all()
    juni = s.lauf(f, kal, eins, eins, range(2000, 2011), monat=6)
    assert abs(juni["brutto"].mean()) < .003


def test_verlierer_drittel_und_kein_blick_nach_vorn():
    kal = pd.bdate_range("1998-01-02", "2002-12-31")
    f = {}
    k, v = s.termin(kal, 2001)
    for n in range(9):
        r = np.zeros(len(kal))
        r[k - 50] = -.01 * n
        r[k] = .2 if n == 8 else 0  # Sprung am Kauftag selbst zählt weder als Signal noch als Rendite
        r[k + 5] = .01 * n
        f[str(n)] = s.fonds(kurs(r), kal)
    x = s.korb(f, kal, k, v)
    assert abs(x.loc["8", "rendite"] - .08) < 1e-9 and abs(x.loc["8", "jahr"] + .08) < 1e-9
    assert np.allclose(s.drittel(x), (.07, .01))


def test_umsatz_und_alter_filtern():
    kal = pd.bdate_range("1998-01-02", "2002-12-31")
    k, v = s.termin(kal, 2001)
    f = {"klein": s.fonds(kurs(np.zeros(len(kal)), umsatz=5e4), kal), "jung": s.fonds(kurs(np.zeros(600), "2000-06-01"), kal), "gut": s.fonds(kurs(np.zeros(len(kal))), kal)}
    assert list(s.korb(f, kal, k, v).index) == ["gut"]


def test_ganzer_lauf(monkeypatch):
    def erfunden(t):
        g = np.random.default_rng(sum(map(ord, t)))
        n = len(pd.bdate_range("1995-01-02", "2026-12-23"))
        return kurs(g.normal(.0001, .003, n), "1995-01-02")
    monkeypatch.setattr(s, "kurse", lambda t: erfunden(t) if t != "^IRX" else erfunden(t).assign(Close=3.0))
    monkeypatch.setattr(s, "MUNI", [f"M{i}" for i in range(12)])
    monkeypatch.setattr(s, "REST", [f"R{i}" for i in range(8)])
    a = s.rechnen()
    assert a["kennzahlen"]["haupt"]["n"] == 26 and a["kennzahlen"]["frisch"]["n"] == 7 and abs(a["kennzahlen"]["haupt"]["t"]) < 4
    json.dumps(a, allow_nan=False)
    w = {z["tag"]: z for z in a["bild"]["weg"]}
    assert w[0]["alle"] == 0 and min(w) == -60 and max(w) == 45 and w[-60]["jetzt"] is not None and w[45]["jetzt"] is None


def test_weg_misst_preis_gegen_vermoegen():
    kal = pd.bdate_range("1998-01-02", "2003-12-31")
    f, nav = {}, {}
    for n in range(7):
        r = np.zeros(len(kal))
        for j in (2001, 2002):
            k, v = s.termin(kal, j)
            r[k - 10], r[k + 3] = -.02, .02
        f[str(n)], nav[str(n)] = s.fonds(kurs(r), kal), s.fonds(kurs(np.zeros(len(kal))), kal)
    x = s.weg(f, nav, kal, (2001, 2002))[2002]
    assert abs(x[-11] - 1 / .98 + 1) < 1e-9 and x[0] == 0 and abs(x[3] - .02) < 1e-9
