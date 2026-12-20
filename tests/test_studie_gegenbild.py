"""Gegenrechnung 18: Fälle, Bild, Depots und Umschlag von Hand nachgerechnet, dazu ein kleiner Durchlauf mit und ohne eingebautes Muster."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import gegenbild as g


def kalender(n: int = 700, start: str = "2016-01-04") -> pd.DatetimeIndex:
    return pd.bdate_range(start, periods=n)


def tafel(tage: pd.DatetimeIndex, c: np.ndarray, rng=None) -> pd.DataFrame:
    rng = rng or np.random.default_rng(0)
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, .003, len(c)))
    h, l = np.maximum(o, c) * (1 + rng.random(len(c)) * .01), np.minimum(o, c) * (1 - rng.random(len(c)) * .01)
    return pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": rng.integers(1, 1000, len(c)).astype(float)}, tage)


def welt(n_aktien: int, tage: pd.DatetimeIndex, seed: int, umkehr: float) -> dict[str, pd.DataFrame]:
    """Zufallskurse. umkehr: so viel der Wochenrendite kommt in der nächsten Woche zurück."""
    rng = np.random.default_rng(seed)
    woche = np.r_[0, np.cumsum(np.diff(tage.weekday) < 0)]
    out = {}
    for a in range(n_aktien):
        r, letzte = np.empty(len(tage)), 0.0
        for k in range(woche[-1] + 1):
            i = np.flatnonzero(woche == k)
            r[i] = rng.normal(0, .015, len(i)) - umkehr * letzte / len(i)
            letzte = r[i].sum()
        out[f"A{a}"] = tafel(tage, 50 * np.exp(np.cumsum(r)), rng)
    return out


def test_faelle_von_hand():
    tage = kalender(400)
    c = np.arange(100., 500.)
    d = tafel(tage, c)
    ganz, kurz, loch = d, d.iloc[:322], d.drop(tage[[309, 314, 311]])  # kurz endet an einem Dienstag, loch fehlt an zwei Freitagen und einem Dienstag
    f = g.faelle(tage, {"ganz": ganz, "kurz": kurz, "loch": loch})
    assert (tage[f.enden].weekday == 4).all() and f.enden[0] == 4
    i = np.flatnonzero((f.aktie == 0) & (f.enden[f.woche] == 304))[0]
    assert f.r[i] == pytest.approx(c[309] / c[304] - 1) and f.r_spaet[i] == pytest.approx(c[310] / c[305] - 1)
    assert f.signale["momentum"][i] == pytest.approx(c[283] / c[52] - 1)
    assert f.signale["monatsumkehr"][i] == pytest.approx(-(c[304] / c[283] - 1))
    assert f.signale["wochenumkehr"][i] == pytest.approx(-(c[304] / c[299] - 1))
    # erster Fall: zehn Tage Historie am zweiten Freitag
    assert f.enden[f.woche[f.aktie == 0]].min() == 9
    # letzte Woche: spätes Ergebnis fehlt, wenn der Kalender endet
    assert np.isnan(f.r_spaet[(f.aktie == 0) & (f.enden[f.woche] == 394)]).all() and np.isfinite(f.r[(f.aktie == 0) & (f.enden[f.woche] == 394)]).all()
    # Handel endet am Dienstag: letzter Schluss zählt, danach kein Fall
    k = f.aktie == 1
    assert f.enden[f.woche[k]].max() == 319
    j = np.flatnonzero(k & (f.enden[f.woche] == 319))[0]
    assert f.r[j] == pytest.approx(c[321] / c[319] - 1) and f.r_spaet[j] == pytest.approx(c[321] / c[320] - 1)
    # Lücken: ohne Kerze am Freitag kein Fall, der Fall davor rechnet mit dem Donnerstag
    k = f.aktie == 2
    assert not np.isin(f.enden[f.woche[k]], [309, 314]).any()
    j = np.flatnonzero(k & (f.enden[f.woche] == 304))[0]
    assert f.r[j] == pytest.approx(c[308] / c[304] - 1)
    j = np.flatnonzero(k & (f.enden[f.woche] == 319))[0]
    assert f.signale["wochenumkehr"][j] == pytest.approx(-(c[319] / c[313] - 1))


def test_keine_zukunft():
    tage = kalender(400)
    c = np.exp(np.cumsum(np.random.default_rng(1).normal(0, .02, 400))) * 20
    a = tafel(tage, c)
    b = a.copy()
    b.iloc[305:] *= 1.7
    x, y = g.faelle(tage, {"a": a}), g.faelle(tage, {"a": b})
    vor = x.enden[x.woche] <= 304
    assert (x.kerzen[vor] == y.kerzen[vor]).all()
    for s in g.REGELN:
        np.testing.assert_array_equal(x.signale[s][vor], y.signale[s][vor])


def test_bild_von_hand():
    x = np.zeros((1, 5, 6), np.float32)
    x[0, :, 0], x[0, :, 1], x[0, :, 2], x[0, :, 3], x[0, :, 4] = .5, 1, 0, .25, [1.2, .9, .6, .3, 0]
    x[0, :, 5] = [1, .5, 0, .25, .05]
    b = g.malen(x)[0]
    assert b.shape == (32, 15)
    assert b[12, 0] == 1 and b[18, 2] == 1 and b[:25, 1].all() and b[25].sum() == 0
    assert b[26:, 1].sum() == 6 and b[26:, 4].tolist() == [0, 0, 0, 1, 1, 1] and b[26:, 7].sum() == 0 and b[26:, 10].sum() == 2 and b[26:, 13].sum() == 0
    # Linie: 1,2 / 1,1 / 1,0 / 0,9 ... fällt um 0,1 je Spalte, über 1 wird nicht gemalt
    nur = [np.flatnonzero(b[:25, s]).tolist() for s in (2, 3, 5, 6)]
    assert nur == [[18], [0, 12], [5, 18], [7, 12]]
    assert b[26:, [0, 2, 3, 5]].sum() == 0


def test_gewichte():
    assert sum(p.numel() for p in g.netz(1).parameters()) == 155_138


def test_flaeche():
    assert g.flaeche(np.array([1., 2, 3, 4]), np.array([False, False, True, True])) == 1
    assert g.flaeche(np.array([1., 2, 2, 4]), np.array([False, True, False, True])) == pytest.approx((1 + .5 + 1 + 1) / 4)


def test_depots_umschlag():
    # 20 Aktien, je Bein zwei. Woche 0 und 1 gleiche Auswahl, Woche 2 umgedreht
    s = np.concatenate([np.arange(20.), np.arange(20.), -np.arange(20.)])
    woche, aktie = np.repeat([0, 1, 2], 20), np.tile(np.arange(20), 3)
    r = np.zeros(60)
    r[[19, 18, 0, 1]] = .1, 0, -.2, 0
    nr, gut, schlecht, um = g.depots(s, woche, aktie, r)
    assert nr.tolist() == [0, 1, 2] and gut[0] == pytest.approx(.05) and schlecht[0] == pytest.approx(-.1)
    assert um[0] == pytest.approx(2) and um[1] == pytest.approx(.05 + .1) and um[2] == pytest.approx(4)
    assert [g.anzahl(n) for n in (94, 95, 100)] == [9, 10, 10]


def test_gerade_findet_gewichte():
    rng = np.random.default_rng(3)
    x = rng.normal(size=(40000, 3))
    auf = rng.random(40000) < 1 / (1 + np.exp(-(.3 + x @ [1, -.5, 0])))
    np.testing.assert_allclose(g.gerade(x, auf), [.3, 1, -.5, 0], atol=.05)


@pytest.mark.parametrize("umkehr,hoch", [(.6, True), (0., False)])
def test_durchlauf(umkehr, hoch, tmp_path):
    tage = kalender(1000, "2015-06-01")
    tafeln = welt(60, tage, 5, umkehr)
    p = g.Plan(runde=6000, runden=3, lernrate=1e-3, netze=(1, 2), zuege=500)
    ab = tmp_path / "netze.npz"
    e = g.studie(tage, tafeln, {t: "gross" if i % 2 else "klein" for i, t in enumerate(tafeln)}, p, ab)
    z = e["kennzahlen"]["zahl"]
    assert z["lernen"]["von_bis"][1] < "2018-05-25" and z["test"]["von_bis"][0] == "2018-06-01" and ab.exists()
    s = e["kennzahlen"]["signale"]
    assert (s["wochenumkehr"]["flaeche"] > .6) == hoch and (s["ki"]["flaeche"] > .56) == hoch
    if hoch:
        assert e["kriterien"][0]["erfuellt"] and s["ki"]["rendite"] > 0 and s["gerade"]["flaeche"] > .56
    else:
        assert e["urteil"] == "kippt" and abs(s["ki"]["flaeche"] - .5) < .03
    # zweiter Aufruf aus der Ablage gibt dasselbe
    e2 = g.studie(tage, tafeln, {t: "gross" if i % 2 else "klein" for i, t in enumerate(tafeln)}, p, ab)
    assert e2["kennzahlen"]["signale"]["ki"] == s["ki"]
