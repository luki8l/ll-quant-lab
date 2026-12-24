import numpy as np
import pandas as pd

from lab.studien import gegenspruenge as g


def welt(T=60, S=3, seed=0, vol=0.0, start="2022-01-03"):
    """Ruhige Aktien zu 10 Dollar, 1 Mio. Umsatz, 500 Mio. Börsenwert."""
    r = np.random.default_rng(seed)
    c = 10 * np.exp(np.cumsum(r.normal(0, vol, (T, S)), axis=0)) if vol else np.full((T, S), 10.0)
    o = np.vstack([c[:1], c[:-1]])
    tage = pd.bdate_range(start, periods=T)
    m = {"tage": tage, "syms": np.array([f"A{i}" for i in range(S)]), "iwm_o": np.full(T, 100.0), "iwm_c": np.full(T, 100.0), "o": o, "c": c, "v": np.full((T, S), 1e6), "m0": np.full((T, S), 570.0), "roh": c.copy(), "wert": np.full((T, S), 5e8)}
    m["v_alle"] = m["v"]
    return m


def fertig(m):
    m["lr"], m["split"], m["fehler"] = g.renditen(m["c"], m["roh"])
    return m


def sprung(m, t, j, hoch=1.10, umsatz=5e6):
    m["o"][t, j] = m["c"][t - 1, j] * hoch
    m["c"][t:, j] *= hoch
    m["o"][t + 1:, j] *= hoch
    m["roh"][t:, j] *= hoch
    m["v"][t, j] = umsatz


def test_ein_trade_von_hand():
    m = welt()
    sprung(m, 20, 0)
    m["c"][30:, 0] *= .8
    m["o"][31:, 0] *= .8
    m["roh"] = m["c"].copy()
    m["iwm_c"][40:] = 105
    m["iwm_o"][41:] = 105
    s = g.signale(fertig(m))
    assert list(s["t"]) == [20] and list(s["j"]) == [0] and abs(s["rel"][0] - 5) < 1e-9 and abs(s["luecke"][0] - .1) < 1e-9
    tag, tr, _ = g.depot(s, m)
    soll = .2 + .05 - .0025 * 1.8 - .0001 * 2.05
    assert tr["bis"][0] == 40 and abs(tr["ergebnis"][0] - soll) < 1e-12
    tag, tr, _ = g.depot(s, m, wachsen=False)
    assert abs(tag.sum() - soll / 40) < 1e-12 and abs(tag[30] - .2 / 40) < 1e-12 and tag[41:].sum() == 0


def test_kein_signal_wenn_eine_bedingung_fehlt():
    for was in ("umsatz", "luecke", "wert", "preis", "split"):
        m = welt()
        sprung(m, 20, 0, 1.04 if was == "luecke" else 1.10, 2.9e6 if was == "umsatz" else 5e6)
        if was == "wert":
            m["wert"][20] = 1.1e9
        if was == "preis":
            m["roh"][:, 0] *= .4
        if was == "split":
            m["roh"][:10, 0] *= 2
        assert len(g.signale(fertig(m))) == 0, was


def test_bremse_zur_naechsten_eroeffnung():
    m = welt()
    sprung(m, 20, 0)
    m["c"][25:, 0] *= 2.5
    m["o"][26:, 0] *= 2.4
    m["roh"] = m["c"].copy()
    fertig(m)
    s = g.signale(m)
    s = s[s["t"] == 20]
    _, tr, _ = g.depot(s, m)
    assert tr["grund"][0] == "bremse" and tr["bis"][0] == 26 and abs(tr["aktie"][0] - 1.4) < 1e-9
    _, tr, _ = g.depot(s, m, bremse=False)
    assert tr["grund"][0] == "zeit" and abs(tr["aktie"][0] - 1.5) < 1e-9


def test_split_im_trade_aendert_nichts():
    m = welt()
    sprung(m, 20, 0)
    m["roh"][30:, 0] /= 10
    _, tr, _ = g.depot(g.signale(fertig(m)), m)
    assert m["split"][30, 0] and not m["fehler"].any() and abs(tr["aktie"][0]) < 1e-12
    m = welt()
    sprung(m, 20, 0)
    m["c"][30:, 0] *= 3  # Kursniveau gemischt, unbereinigt ruhig
    m["o"][31:, 0] *= 3
    m["o"][30, 0] *= 3
    _, tr, _ = g.depot(g.signale(fertig(m)), m)
    assert m["fehler"][30, 0] and abs(tr["aktie"][0]) < 1e-12


def test_plaetze_und_reihenfolge():
    m = welt(S=30)
    for j in range(30):
        sprung(m, 20, j, umsatz=4e6 + j * 1e5)
    sprung(m, 38, 29, umsatz=2e7)
    _, tr, z = g.depot(g.signale(fertig(m)), m)
    assert len(tr) == 20 and set(tr["j"]) == set(range(10, 30)) and z["kein_platz"] == 10 and z["laeuft_schon"] == 1


def test_tageswerte_und_zufall():
    z = []
    for t in ("2024-03-08", "2024-03-11", "2024-07-03"):  # Umstellung auf Sommerzeit, halber Tag
        u = pd.date_range(f"{t} 04:00", f"{t} 19:59", freq="min", tz="America/New_York")
        z.append(pd.DataFrame({"ts": u.tz_convert("UTC"), "open": np.arange(len(u)) + 1.0, "close": np.arange(len(u)) + 1.5, "volume": 1.0}))
    x = g.tageswerte(pd.concat(z))
    assert list(x["m0"]) == [570] * 3 and list(x["m1"]) == [959, 959, 779] and list(x["v"]) == [390, 390, 210] and list(x["v_alle"]) == [960] * 3 and list(x["o"]) == [331] * 3
    m = welt(T=900, S=60, seed=4, vol=.03, start="2020-06-01")
    r = np.random.default_rng(5)
    for t in range(20, 870, 3):
        j = r.integers(60)
        sprung(m, t, j)
    m["o"][1:] = np.where(np.isclose(m["o"][1:] / m["c"][:-1], 1.10), m["o"][1:], m["c"][:-1])
    m["roh"], m["wert"][:] = m["c"] * 100, 5e8
    a = g.auswerten(m)
    k = a["lesarten"]["haupt"]["seit2022"]
    assert k["trades"] > 100 and abs(k["t"]) < 3.5 and "wald" in a and a["lesarten"]["gebuehr_40"]["seit2022"]["je_trade"] < k["je_trade"]


def test_wald():
    x = g.wald(.05, 1.0, laeufe=3000)
    assert abs(x["formel_jahre"] - .8 * np.log(9) / (.05**2 / 2) / 252) < 1e-9 and .87 < x["echt"]["belegt"] < .95 and x["nichts"]["belegt"] < .12
    assert abs(x["echt"]["mittel_jahre"] / x["formel_jahre"] - 1) < .15
