"""Zwillingsaktien mit erfundenen Kursen."""
import json

import numpy as np
import pandas as pd

from lab.studien import zwillinge as z

I = pd.bdate_range("2009-01-01", periods=1500)


def kurs(c, v=1e6):
    c = pd.Series(c, index=I[:len(c)], dtype=float)
    return pd.DataFrame({"Close": c, "Adj Close": c, "Volume": v})


def test_liste_ist_sauber():
    p = z.paare()
    assert len({(a, b) for _, a, b in p}) == len(p) and all(a != b and land in z.EURO for land, a, b in p)


def test_gleiche_kurse_bringen_nichts():
    c = 100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, .01, 1500)))
    f = z.firma(z.vorbereiten(kurs(c), kurs(c * 2), 1), 1e-3)
    assert len(f) > 40 and f["netto"].abs().max() < 1e-12 and f["menge"].sum() == 0


def test_von_hand_ein_wechsel():
    a, b = np.full(400, 100.0), np.full(400, 100.0)
    a[300:310] = 105.0  # A ist zehn Tage zu teuer
    d = z.vorbereiten(kurs(a), kurs(b), 1)
    x = z.abweichung(d, 250)
    g = z.gewichte(x, d["voll"].to_numpy(), np.ones(400, bool), .02, 1)
    assert g[300] == .5 and g[301] == 0 and g[399] == 0  # Signal am Tag 300, Handel am Schluss von Tag 301, danach kein Gegensignal
    f = z.firma(d, 1e-3)
    assert abs(f["brutto"].sum() - (-.5) * (100 / 105 - 1)) < 1e-12 and abs(f["menge"].sum() - 1) < 1e-12
    assert abs(f["netto"].sum() - (f["brutto"].sum() - 1e-3)) < 1e-12


def test_kein_blick_in_die_zukunft():
    g = np.random.default_rng(2)
    a = 100 * np.exp(np.cumsum(g.normal(0, .01, 1500)))
    b = a * np.exp(g.normal(0, .02, 1500))
    lang = z.firma(z.vorbereiten(kurs(a), kurs(b), 1), 1e-3)
    kurz = z.firma(z.vorbereiten(kurs(a[:1000]), kurs(b[:1000]), 1), 1e-3)
    n = len(kurz) - 1
    assert np.allclose(lang["netto"].iloc[:n], kurz["netto"].iloc[:n])


def test_rauschen_nur_am_selben_tag_ein_gewinn():
    """Reines Hin und Her von Tag zu Tag darf mit einem Tag Wartezeit nichts bringen."""
    a, r = np.full(1500, 100.0), {0: [], 1: []}
    for s in range(12):
        d = z.vorbereiten(kurs(a), kurs(100 * np.exp(np.random.default_rng(s).normal(0, .02, 1500))), 1)
        for k in r:
            r[k].append(z.firma(d, 0, warten=k)["brutto"].mean())
    assert np.mean(r[0]) > .05 and abs(np.mean(r[1])) < .005


def test_langsame_luecke_wird_gefunden():
    g = np.random.default_rng(4)
    e, s = g.normal(0, .006, 1500), np.zeros(1500)
    for t in range(1, 1500):
        s[t] = .95 * s[t - 1] + e[t]
    f = z.firma(z.vorbereiten(kurs(np.full(1500, 100.0)), kurs(100 * np.exp(s)), 1), 1e-3)
    assert f["netto"].mean() > .001


def test_datenfehler_und_bruch():
    q = np.zeros(50)
    q[10:12] = .5
    fehler, leer, bruch = z.putzen(q)
    assert fehler[10:12].all() and fehler.sum() == 2 and leer[10:13].all() and leer.sum() == 3 and not bruch.any()
    q = np.zeros(50)
    q[20:] = .4
    fehler, leer, bruch = z.putzen(q)
    assert bruch[20] and leer[20] and bruch.sum() == 1 and not fehler.any()


def test_umsatz_und_nullumsatz():
    c = np.full(1500, 100.0)
    assert len(z.firma(z.vorbereiten(kurs(c), kurs(c, 100), 1), 1e-3)) == 0
    voll = np.ones(5, bool)
    voll[2] = False
    g = z.gewichte(np.array([0, .05, .05, 0, 0]), voll, np.ones(5, bool), .02, 1)
    assert list(g) == [.5, .5, .5, .5, .5]  # Tag 2 ohne Umsatz: weder Handel noch Signal


def test_gleiches_gewicht_und_kennzahlen():
    m = pd.period_range("2011-01", periods=36, freq="M")
    t = lambda x: pd.DataFrame({"brutto": x, "menge": .1, "netto": x - 1e-4, "aktiv": 1, "wechsel": 0, "tage": 1}, index=m)
    y = z.gemeinsam({"a": t(.01), "b": t(.03).iloc[:12]}, "2011-01", "2013-12")
    assert abs(y["brutto"].iloc[0] - .02) < 1e-12 and abs(y["brutto"].iloc[20] - .01) < 1e-12 and list(y["n"].iloc[[0, 20]]) == [2, 1]
    k = z.kenn(y)
    assert k["monate"] == 36 and abs(k["grenze"] - k["brutto"] / k["menge"]) < 1e-12


def test_wechsel_vermoegen_und_zufall():
    g = np.random.default_rng(5)
    s = np.zeros(1500)
    for t in range(1, 1500):
        s[t] = .97 * s[t - 1] + g.normal(0, .006)
    m = np.exp(np.cumsum(g.normal(.0003, .01, 1500)))
    a, b = kurs(100 * m), kurs(100 * m * np.exp(s))
    d = z.vorbereiten(a, b, 1)
    e = z.einzeln(d, 1e-3)
    w = z.wechsel(d, e, "2009-01-01", "A", "B")
    f = z.firma(d, 1e-3)
    assert len(w) == f["wechsel"].sum() and abs(sum(v["mehr"] for v in w) - f["brutto"].sum()) < 1e-9
    v = z.vermoegen(a, b, d, e, 1e-3, "2009-01", "2014-12")
    assert v["regel"] > v["halb"] > 0 and abs(v["nur_a"] - a["Close"].iloc[-1] / a["Close"].iloc[0]) < 1e-9
    u = z.zufall({"A/B": ("CH", d, e)}, ["A/B"], 1e-3, "2009-01-01", f["netto"].mean() * 12, 200)
    assert u["anteil_besser"] < .02 and u["mittel"] < u["p95"]


def test_ganzer_lauf_mit_erfundenen_kursen(monkeypatch):
    def erfunden(name):
        g = np.random.default_rng(sum(map(ord, name)))
        return kurs(100 * np.exp(np.cumsum(g.normal(.0002, .004, 1500))))
    monkeypatch.setattr(z, "paare", lambda: [("CH", "A.SW", "B.SW"), ("DE", "C.DE", "D.DE"), ("BR", "E.SA", "F.SA")])
    monkeypatch.setattr(z, "kurse", erfunden)
    monkeypatch.setattr(z, "AB", "2010-06")
    r = z.rechnen()
    assert r["bild"]["beispiele"]["A.SW/B.SW"]["halb"] > 0 and r["kennzahlen"]["wechsel_haupt"]["zahl"] > 0 and r["kennzahlen"]["zufall"]["zuege"] == 500
    json.dumps(r)
    d = z.vorbereiten(erfunden("A.SW"), erfunden("B.SW"), 1)
    a = z.aufschlag(d, z.einzeln(d, 1e-3), 1, "2010-06")
    assert len(a) > 200 and abs(a[-1][1] - (np.exp(d["q"].iloc[-1]) - 1)) < 1e-4


def test_zwei_paare_einer_firma_zaehlen_einfach():
    m = pd.period_range("2011-01", periods=2, freq="M", name="monat")
    x = lambda v: pd.DataFrame({"brutto": v, "menge": 0.0, "netto": v, "aktiv": True, "wechsel": 0, "tage": 1}, index=m)
    y = z.gemeinsam({"H/P1": x(.02), "H/P2": x(.04), "S/P": x(.0)}, "2011-01", "2011-02")
    assert np.allclose(y["netto"], .015) and (y["n"] == 2).all()


def test_wechsel_endet_wenn_nicht_handelbar():
    i = pd.bdate_range("2011-01-03", periods=6)
    d = pd.DataFrame({"diff": [0, .01, .01, .01, .01, .01]}, index=i)
    e = {"g": np.array([.5, 1, 1, .5, .5, .5]), "hb": np.array([True, True, True, False, False, False]), "x": np.full(6, -.03)}
    w = z.wechsel(d, e, "2011-01", "A", "B")
    assert len(w) == 1 and abs(w[0]["mehr"] - .01) < 1e-12 and not w[0]["offen"]
