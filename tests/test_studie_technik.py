"""Studie 17, offline: Wendepunkte, Zählung und Ausgang von Hand nachgerechnet, kein Blick in die Zukunft, erfundene Welten."""
import numpy as np
import pandas as pd
import pytest

from lab import technik as k
from lab.studien import technik as s
from test_studie_zone import welt


def linie(*ecken, schritt=.1):
    """Gerade Strecken zwischen den Ecken, Hoch = Tief = Schluss."""
    x = [float(ecken[0])]
    for a, b in zip(ecken, ecken[1:]):
        n = max(1, round(abs(b - a) / schritt))
        x += [a + (b - a) * i / n for i in range(1, n + 1)]
    return x


def test_zickzack_von_hand():
    x = linie(0, 3, 1, 5, 4.5)
    p, lauf = k.zickzack(x, x, 1.0)
    assert [(round(a, 6), b) for _, a, b in p] == [(0, -1), (3, 1), (1, -1)] and lauf[1] == pytest.approx(5)
    p, lauf = k.zickzack(x, x, .4)
    assert [round(a, 6) for _, a, _ in p] == [0, 3, 1, 5] and lauf[1] == pytest.approx(4.5)


def test_neues_hoch_und_umkehr_am_selben_tag():
    h, l = [0, 1, 2, 3, 2.2], [0, 1, 2, 1.5, 2.1]
    p, lauf = k.zickzack(h, l, 1.0)  # Tag 3 macht das Hoch, sein eigenes Tief zählt nicht als Umkehr
    assert len(p) == 1 and lauf == (3, 3)


def punkte(*werte, art=-1):
    return [(i, float(x), art * (-1) ** i) for i, x in enumerate(werte)]


def test_welle_2_und_gegenzaehlung():
    z = k.zaehlungen(punkte(0, 10), 8)
    assert z == [(1, 2, [(-1, pytest.approx(10 - 5.59), "W2"), (1, pytest.approx(10 - 5.59 + 16.18), "W3")])]
    assert k.zaehlungen(punkte(0, 10), -1) == []  # Welle 2 unter dem Start


def test_welle_4_regeln():
    z = k.zaehlungen(punkte(0, 10, 5, 25), 20)
    assert z[0] == (1, 4, [(-1, pytest.approx(25 - .382 * 20), "W4"), (1, pytest.approx(25 - .382 * 20 + 10), "W5")])
    assert k.zaehlungen(punkte(0, 10, 5, 25), 9)[0][1] == 2  # Überlappung mit Welle 1: Die Viererzählung fällt weg
    assert k.zaehlungen(punkte(0, 10, 5, 12), 11)[0][1] == 2  # 38,2 % lägen unter dem Hoch von Welle 1


def test_welle_5_und_danach():
    z = k.zaehlungen(punkte(0, 10, 5, 12, 11), 11.5)
    assert z[0] == (1, 5, [(1, pytest.approx(18), "W5")])  # Welle 3 ist kürzer als Welle 1, dann begrenzt sie Welle 5
    assert k.zaehlungen(punkte(0, 10, 5, 25, 18, 30), 28)[0] == (1, 6, [(-1, 18, "N5")])
    assert k.zaehlungen(punkte(0, 10, 5, 12, 11, 30), 28)[0][1] != 6  # Welle 3 am kürzesten


def test_abwaerts_ist_gespiegelt():
    auf, ab = k.zaehlungen(punkte(0, 10, 5, 25), 20)[0], k.zaehlungen(punkte(0, -10, -5, -25, art=1), -20)[0]
    assert ab[0] == -1 and [(-a, pytest.approx(-m), n) for a, m, n in ab[2]] == auf[2]


def test_haltezone_meiste_punkte_dann_naehe():
    g = k.gruppen(punkte(1.00, 2, 1.05, 2.02, 1.10, 3), 1.0)
    assert max(n for n, _ in g) == 3
    z = k.haltezonen(g, 1.6, 1.0)
    assert z[-1].mitte == pytest.approx(1.05) and z[-1].punkte == 3 and z[1].mitte == pytest.approx(2.01)
    assert z[-1].nah == pytest.approx(1.20) and z[1].nah == pytest.approx(1.86) and z[1].fern == pytest.approx(2.16)


def weg(schluss):
    c = np.r_[0, schluss, np.full(126 - len(schluss), schluss[-1])].astype(float)
    return k.wege(c, c, c, 0, 1.0)[None]


def test_ausgang_von_hand():
    a = np.array([1.0])
    for pfad, seite, soll in ((([-.5, -1.2, -.5, .1]), -1, (1, True)), ([-.5, -1.2, -2.1, 3], -1, (1, False)), ([.5, 1, .5, -.1], 1, (1, True)), ([.5, .9], 1, (-1, False)), ([-1.5, -1.4], -1, (0, False)), ([-1.1, -.9], -1, (0, True))):
        tag, dreh = k.ausgang(weg(pfad), a, seite)
        assert (tag[0], bool(dreh[0])) == soll


def test_abstand_null_zaehlt_ab_dem_schlusskurs():
    tag, dreh = k.ausgang(weg([-.5, -1.2, -2]), np.array([0.0]), 1)  # nach einem Blasenalarm fällt der Kurs sofort
    assert (tag[0], bool(dreh[0])) == (0, True)


def test_lange_geschichten_zaehlen_nur_63_tage():
    tag, dreh = k.ausgang(weg([-1.1] * 63 + [5]), np.array([1.0]), -1)
    assert (tag[0], bool(dreh[0])) == (0, False)
    assert k.ausgang(weg([0] * 63 + [-2]), np.array([1.0]), -1)[0][0] == -1


def test_kein_blick_in_die_zukunft():
    rng = np.random.default_rng(4)
    c = np.cumsum(rng.standard_normal(900) * .02)
    h, l = c + .01, c - .01
    a = k.zonen(h, l, c, 700)
    c2, h2, l2 = (np.r_[x[:701], x[701:] + 5] for x in (c, h, l))
    b = k.zonen(h2, l2, c2, 700)
    assert a["elliott"] == b["elliott"] and a["halt"] == b["halt"] and k.blasenwert([(c, 700)]).tolist() == k.blasenwert([(c2, 700)]).tolist()


def test_zonen_halten_abstand_und_seite():
    rng = np.random.default_rng(5)
    c = np.cumsum(rng.standard_normal(1500) * .02)
    n = 0
    for t in range(300, 1500, 20):
        a = k.zonen(c + .008, c - .008, c, t)
        for name in ("elliott", "halt"):
            for seite, z in a[name].items():
                n += 1
                assert .25 <= z.abstand(c[t]) <= 3 and (z.nah < c[t]) == (seite < 0) and abs(z.nah - z.fern) == pytest.approx(.3 * a["d"])
    assert n > 100


def test_blase_erkennt_kuenstliche_blase():
    dt, rng = 375, np.random.default_rng(6)
    x = dt - 1 + .08 * dt - np.arange(dt)
    y = 5 - .12 * x**.5 + .004 * x**.5 * np.cos(8 * np.log(x)) + rng.standard_normal(dt) * .01
    assert k.anschlag(np.column_stack([y, -y, np.linspace(0, 1, dt) + rng.standard_normal(dt) * .4])).tolist() == [1, -1, 0]


def test_staerke():
    rng = np.random.default_rng(7)
    n = np.full(300, 40.0)
    assert s.staerke(n, rng.binomial(40, .5, 300) / 40, .5) > 150
    assert 12 < s.staerke(n, rng.binomial(40, rng.beta(10, 10, 300)) / 40, .5) < 30


def test_beruehrungen_im_selben_fenster_zaehlen_einmal():
    faelle = pd.DataFrame({"aktie": [0, 0, 0, 0, 1], "tag": [10, 10, 40, 90, 40], "woche": [0, 1, 2, 3, 2]})
    wahl = pd.DataFrame({"fall": [0, 1, 2, 3, 4]})
    b = s.beruehrungen({"faelle": faelle}, wahl, np.array([0, 0, 5, 3, -1]), np.array([1, 0, 1, 0, 1], bool))  # Tage 11, 11, 46, 94
    assert b.beginn.tolist() == [11, 11, 11, 94]
    assert s.je_aktie(b).reset_index().values.tolist() == [[0, 2, .5]]


def test_urteil():
    assert [s.urteilen(dict(zip(("elliott", "halt", "blase"), x))) for x in ((1, 1, 0), (1, 0, 0), (0, 0, 1), (0, 0, 0))] == ["haelt", "teils", "teils", "kippt"]


@pytest.fixture(scope="module")
def ergebnis():
    d = welt(3, T=4500, N=14, test=12)
    return s.auswerten(d, ["gross"] * 6 + ["klein"] * 6 + ["zwanzig"] * 2)


def test_zufallswelt_besteht_nicht(ergebnis):
    v = ergebnis["bild"]["verfahren"]
    assert all(abs(v[a]["vorsprung"]) < .08 and .35 < v[a]["zufall"] < .65 for a in ("elliott", "halt"))


def test_zahlen_fuer_die_app(ergebnis):
    e = ergebnis["app"]["erreichen"]["kauf"]
    assert [x["abstand"] for x in e] == [.25 * i for i in range(1, 13)] and all(a["p"] > b["p"] for a, b in zip(e, e[1:]))
    m = ergebnis["app"]["drehen"]["schwankung"]["kauf"]["ohne_geschichte"]
    assert .3 < m["spanne90"][0] < m["p"] < m["spanne90"][1] < .7
    for x in (ergebnis["app"]["drehen"][a] for a in ("elliott", "halt")):
        for y in x.values():
            assert set(y["aktien"]) == {"A12", "A13"} and all(v["spanne90"][0] < v["p"] < v["spanne90"][1] for v in y["aktien"].values())


def test_echte_haltezonen_werden_gefunden():
    """Welt, in der der Kurs an festen Linien abprallt: Die Haltezonen müssen deutlich besser sein als vertauschte Linien."""
    rng, T, N = np.random.default_rng(8), 4500, 10
    lc = np.zeros((T, N))
    for i in range(N):
        x, unten, oben = 0.0, -.12, .12
        for t in range(T):
            schritt = rng.standard_normal() * .018
            if x < unten and schritt < 0 or x > oben and schritt > 0:
                schritt *= -.9 if rng.random() < .8 else 1
            if not unten - .06 < x < oben + .06:  # gebrochen: neuer Kanal
                unten, oben = x - .12, x + .12
            x += schritt
            lc[t, i] = x
    d = welt(1, T=T, N=N, test=N)
    c = np.exp(lc + 4)
    d.c, d.kurs, d.h, d.l, d.o = c, c.copy(), c * 1.002, c * .998, c.copy()
    r = s.reihen(d)
    t = s.wochen(d.tage, "2010-01-01")
    e = s.sammeln(r, t)
    zug = s.w.bloecke(len(t), 26, 500)
    x = s.vorsprung([s.vergleich(e, e["zonen"][(e["zonen"].verfahren == "halt") & (e["zonen"].seite == q)], len(t), np.random.default_rng(1)) for q in (-1, 1)], zug)
    assert x["besteht"] and x["vorsprung"] > .04
