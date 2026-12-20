"""Gegenrechnung zu Studie 17, offline: von Hand nachgerechnete Fälle, Zufallswelt, eingebauter Effekt."""
import numpy as np
import pandas as pd
import pytest

from lab import zone as z
from lab.studien import gegentechnik as g


def linie(*x):
    """Kurs ohne Spanne durch die Eckpunkte, ein Schritt je 0,5."""
    aus = [float(x[0])]
    for a, b in zip(x, x[1:]):
        n = int(round(abs(b - a) / .5))
        aus += [a + (b - a) * (i + 1) / n for i in range(n)]
    return np.array(aus)


def test_zigzag_von_hand():
    p = linie(0, 5, 3, 8, 7, 9)
    w = g.wenden(p.tolist(), p.tolist(), 2.0)
    assert [(x[1], x[2]) for x in w] == [(0, -1), (5, 1), (3, -1)]           # 8 auf 7 reicht nicht, 9 ist offen
    H, L = [10, 12, 11, 10.5], [9, 5, 10.5, 9.9]                             # Tag 1: neues Hoch und neues Tief, keine Prüfung. Tag 2: Tief + 2 erreicht, Hoch - 2 nicht
    assert g.wenden(H, L, 2.0)[0] == (1, 5, -1)
    H, L = [10, 12, 13, 12.5], [9.5, 11.5, 10, 11.2]                          # Aufwärts bestätigt am Tag 1, Tag 2 macht neues Hoch und fällt um 3: zählt erst später
    assert g.wenden(H, L, 2.0) == [(0, 9.5, -1)]
    assert g.wenden(H, L, 1.5) == [(0, 9.5, -1), (2, 13, 1)]


def test_zigzag_gegen_langsame_fassung():
    """Zweite Bauart: je Bein den ersten Tag suchen, der vom bisherigen Extrem um die Schwelle zurück ist und selbst kein neues Extrem macht."""
    def langsam(H, L, s):
        n, aus = len(H), []
        def ende(ab, r):
            X, Y = (H, L) if r > 0 else (-L, -H)
            for j in range(ab + 1, n):
                m = X[ab:j].max()
                if X[j] <= m and Y[j] <= m - s:
                    return ab + int(X[ab:j].argmax()), j
            return None
        a, b = ende(0, 1), ende(0, -1)
        if not a and not b:
            return []
        r = 1 if b is None or (a and a[1] < b[1]) else -1
        assert not (a and b and a[1] == b[1])
        e = a if r > 0 else b
        while e:
            aus.append((e[0], (H if r > 0 else L)[e[0]], r))
            r = -r
            e = ende(e[1], r)
        return aus
    rng = np.random.default_rng(1)
    for _ in range(60):
        c = rng.normal(0, 1, 500).cumsum()
        H, L = c + rng.exponential(.5, 500), c - rng.exponential(.5, 500)
        for s in (3., 5., 9.):
            assert g.wenden(H.tolist(), L.tolist(), s) == langsam(H, L, s)


def test_zaehlung_von_hand():
    assert g.zaehlung([0, 10], 5) == pytest.approx({"kauf": 4.41, "verkauf": 20.59})
    assert g.zaehlung([0, 10], 0) == {}
    assert g.zaehlung([0, 10, 4], 9) == pytest.approx({"verkauf": 20.18})
    assert g.zaehlung([0, 10, 4, 24], 20) == pytest.approx({"kauf": 24 - 7.64, "verkauf": 34 - 7.64})
    assert g.zaehlung([0, 10, 4, 24], 10) == {}                              # Welle 4 war schon in Welle 1
    assert g.zaehlung([0, 10, 4, 12], 11) == {}                              # Kaufzone 8,94 läge unter P1
    assert g.zaehlung([0, 10, 4, 24, 15], 20) == {"verkauf": 25}
    assert g.zaehlung([0, 10, 9, 18, 12], 20) == {"verkauf": 21}             # höchstens Welle 3
    assert g.zaehlung([0, 10, 9, 18, 12], 21.5) == {}                        # Welle 3 wäre die kürzeste
    assert g.zaehlung([0, 10, 4, 24, 15, 26], 20) == {"kauf": 15}
    assert g.zaehlung([0, 10, 9, 18, 12, 22], 20) == {}


def test_elliott_seiten_und_spiegel():
    d = 2.0                                                                  # Schwellen 4, 2,8 und 2
    p = linie(3, 0, 10, 5.5)                                                 # Welle 2 läuft (4,5 unter dem Hoch)
    a = g.elliott(p, p, 5.5, d)
    assert a["kauf"][1] == 2 and a["kauf"][0] == pytest.approx((5.5 - 4.41 - .3) / 2)
    assert "verkauf" not in a or a["verkauf"][0] <= 3                        # 20,59 ist zu weit weg
    b = g.elliott(-p, -p, -5.5, d)
    assert b["verkauf"][:2] == (pytest.approx(a["kauf"][0]), -2) and "kauf" not in b
    q = linie(3, 0, 10, 4.5, 6)                                              # naher Rand 4,71 schon berührt
    assert "kauf" not in g.elliott(q, q, 6, d) or g.elliott(q, q, 6, d)["kauf"][2] < 2


def test_halte_von_hand():
    d = 2.0                                                                  # Schwelle 2, Sammelabstand 0,3
    p = linie(5, 0, 6, .0, 6, 3)
    p[p == 0] = [0, .2]
    a = g.halte(p, p, 3., d)
    assert a["kauf"] == (pytest.approx((3 - .1 - .3) / 2), 2) and a["verkauf"] == (pytest.approx((6 - 3 - .3) / 2), 2)


def test_blasen_raster_gegen_einzelrechnung():
    rng = np.random.default_rng(3)
    n = 150
    r = g.Raster(n)
    assert len(r.f) == 1080
    t = np.arange(n)
    grund = -.03 * (n - 1 + .08 * n - t) ** .5
    treffer = []
    for y in [4 + rng.normal(0, .02, n).cumsum(), 4 + grund + rng.normal(0, .002, n), 4 - grund + rng.normal(0, .004, n)] + [k * grund + rng.normal(0, .006, n).cumsum() for k in (1, 2, -2, -3, 4)]:
        bester = (np.inf, None)
        for f in g.F_RASTER:
            for m in g.M_RASTER:
                for w in g.W_RASTER:
                    x = n - 1 + f * n - t
                    X = np.stack([x ** 0, x ** m, x ** m * np.cos(w * np.log(x)), x ** m * np.sin(w * np.log(x))], 1)
                    b = np.linalg.lstsq(X, y, rcond=None)[0]
                    e = y - X @ b
                    if m * abs(b[1]) / (w * np.hypot(b[2], b[3])) >= 1 and e @ e < bester[0]:
                        bester = (e @ e, (f, m, w, b[1], e, w / np.pi * np.log(x[0] / x[-1])))
        if bester[1] is None:
            assert r.schlagen_an(y[None])[0] == 0
            continue
        f, m, w, B, e, s = bester[1]
        dy = np.diff(e)
        rho = (e[:-1] @ dy) / (e[:-1] @ e[:-1])
        u = dy - rho * e[:-1]
        tw = rho / np.sqrt(u @ u / (n - 2) / (e[:-1] @ e[:-1]))
        soll = 0 if f > .2 or w > 25 or s < 2.5 or tw > -1.62 or np.abs(np.exp(-e) - 1).max() > .15 else (1 if B < 0 else -1)
        treffer.append(soll)
        assert r.schlagen_an(y[None])[0] == soll
    assert {1, -1} <= set(treffer) and len(treffer) >= 5


def test_blase_wird_erkannt():
    rng = np.random.default_rng(4)
    n = 800
    x = n - 1 + 20 - np.arange(n)
    y = 5 - .02 * x ** .5 * (1 + .04 * np.cos(9 * np.log(x))) + rng.normal(0, .003, n)
    hoch, runter, lauf = g.blasen([y, -y, rng.normal(0, .02, n).cumsum()], [np.array([n - 1])] * 3)
    assert hoch[0, 0] == 26 and hoch[0, 1] > 10 and hoch[0, 2] == 0 and runter[0, 2] == hoch[0, 1]
    kurz = g.blasen([y], [np.array([348, 349])])[0]
    assert kurz[:, 0].tolist() == [9, 10]


def test_ausgang_von_hand():
    C = np.zeros((6, 126)); L = C - .1; H = C + .1
    L[0, 5] = -1; C[0, 10] = .01                                             # berührt Tag 5, dreht Tag 10 nicht ganz? naher Rand -1, Ziel 0
    C[1] = 5; L[1] = 5                                                       # nie
    L[2, 62] = -1; C[2, 62:] = -1.5; C[2, 80] = -2.1                         # berührt am letzten Tag, bricht
    L[3, 0] = -2; C[3, :62] = -1.2; C[3, 62:] = -.9                          # weder noch, letzter Schluss (63. Tag) knapp darüber
    L[4, 0] = -2; C[4, :63] = -1.2; C[4, 63:] = -.9                          # dasselbe einen Tag zu spät
    L[5, 63] = -1                                                            # einen Tag zu spät berührt
    tag, dreh = g.ausgang(H, L, C, np.ones(6))
    assert tag.tolist() == [5, -1, 62, 0, 0, -1]
    assert dreh[[0, 2, 3, 4]].tolist() == [1, 0, 1, 0] and np.isnan(dreh[[1, 5]]).all()


def welt(seed, T=1900, N=16, test=12, halt=False):
    rng = np.random.default_rng(seed)
    r = rng.normal(0, .02, (T, N, 13))/13**.5
    weg = r.reshape(T * 13, N).cumsum(0) if False else np.cumsum(r.transpose(0, 2, 1).reshape(T * 13, N), 0)
    if halt:                                                                 # Spiegelwände bei ±0,25: dort dreht der Kurs wirklich
        weg = np.abs((weg + .25) % 1.0 - .5) - .25
    x = np.exp(weg.reshape(T, 13, N) + 4)
    o, h, l, c = x[:, 0], x.max(1), x.min(1), x[:, -1]
    f = np.linspace(.8, 1, T)[:, None]
    tage = pd.bdate_range("2014-01-01", periods=T)
    return z.Daten(tage, [f"A{i}" for i in range(N)], test, o * f, h * f, l * f, c * f, c, np.zeros((T, N), bool))


def test_welten():
    zufall = g.auswerten(welt(1), z.wochenschluesse, [("A13", "2019-10-18")], perm=10, zuege=500, mit_blasen=False)
    for v in g.VERFAHREN:
        x = zufall["kennzahlen"]["vorsprung"][v]
        assert x["intervall"][0] < .03 and abs(x["wert"]) < .06
    wand = g.auswerten(welt(2, halt=True), z.wochenschluesse, [], perm=10, zuege=500, mit_blasen=False)
    assert wand["kennzahlen"]["vorsprung"]["halte"]["wert"] > .05
