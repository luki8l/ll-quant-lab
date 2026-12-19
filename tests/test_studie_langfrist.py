"""Eichtest der Langfrist-Zone mit erfundenen Firmen, ohne Netz."""
import numpy as np
import pandas as pd
import pytest

from lab import langfrist as l
from lab.aktien import ausklingen
from lab.studien import langfrist as f

JAHRE = range(2007, 2026)


def welt(art: str, n: int = 400) -> pd.DataFrame:
    """Firmen, deren Zukunft ab 2015 entweder aus der Methode kommt oder dem eigenen Wachstum folgt. 2010 bis 2020 gilt dasselbe für eine zweite Hälfte."""
    rng, zeilen = np.random.default_rng(7), []
    for i in range(2 * n):
        s = 2010 if i < n else 2015
        u0, w, m, klein = 10 ** rng.uniform(8.1, 11), rng.normal(.08, .12), rng.uniform(.03, .25), None
        klein = u0 < l.GROSS_AB
        if art == "methode":
            g_t = l.jahre(l.wachstum(u0, w, rng.standard_normal(1), preise=f.PREISE[s]))[0]
        else:
            g_t = np.array(ausklingen(float(np.clip(w, 0, .4)))) + rng.normal(0, .01)
        m_t = l.margen(m * .79, l.KLEIN_NORMAL if klein else l.NORMAL["Industrie"], not klein, rng.laplace(size=1))[0] / .79
        for j in JAHRE:
            if s - 3 <= j <= s:
                u, marge = u0 * (1 + w) ** (j - s), m
            elif s < j <= s + 10:
                u, marge = u0 * np.prod(1 + g_t[: j - s]), m_t[j - s - 1]
            else:
                continue
            zeilen.append((i, 3560, j, u, u * marge, False))
    return pd.DataFrame(zeilen, columns=["cik", "sic", "jahr", "umsatz", "op", "sprung"])


def test_welt_aus_der_methode_haelt():
    r = f.auswerten(welt("methode"))
    assert r["urteil"] == "haelt" and all(k["erfuellt"] for k in r["kriterien"])
    for s in f.STARTS:
        for k in ("umsatz", "marge"):
            t = r["bild"]["treffer"][s][k]
            assert t["im_band"] == pytest.approx(.8, abs=.05) and t["im_band"] + t["unten"] + t["oben"] == pytest.approx(1)
            assert max(r["bild"]["pit"][k][s]) < .16 and sum(r["bild"]["pit"][k][s]) == pytest.approx(1)
    assert r["kennzahlen"]["crps_minus_a_spanne"][1] < 0 and [z["gruppe"] for z in r["bild"]["gruppen"][2015]] == [1, 2, 3, 4, 5]


def test_welt_mit_ausdauer_kippt():
    r = f.auswerten(welt("ausdauer"))
    assert r["urteil"] == "kippt" and r["kennzahlen"]["crps_minus_a_spanne"][0] > 0
    oben = r["bild"]["gruppen"][2015][-1]
    assert oben["a"] == pytest.approx(oben["echt"], abs=.02) and oben["methode"] < oben["echt"]


def test_auswahl_der_firmen():
    def zeile(cik, werte, op=.1, sic=3560, sprung=None):
        return [(cik, sic, j, u, u * op, j == sprung) for j, u in werte.items()]
    voll = {j: 2e8 * 1.1 ** (j - 2015) for j in range(2012, 2026)}
    d = pd.DataFrame([*zeile(1, voll), *zeile(2, {2014: 1e8, 2015: 1.2e8}), *zeile(3, {2015: 3e8, 2025: 3e8}), *zeile(4, voll, op=-.1), *zeile(5, voll, sic=6020), *zeile(6, voll, sprung=2020), *zeile(7, voll, op=np.nan), *zeile(8, voll | {2015: 9e7})],
                     columns=["cik", "sic", "jahr", "umsatz", "op", "sprung"])
    x, zahl = f.firmen(d, 2015)
    assert list(x.index) == [1, 2] and x.w3.tolist() == pytest.approx([.1, .2]) and x.g10[1] == pytest.approx(.1) and np.isnan(x.g10[2]) and x.m0[1] == pytest.approx(.079)
    assert zahl == {"ab_100_mio": 6, "ohne_operatives_ergebnis": 1, "marge_nicht_positiv": 1, "ohne_vorjahr": 1, "umsatzsprung": 1, "im_test": 2, "drei_jahre_historie": .5}
    spaeter = d.assign(umsatz=d.umsatz.where(d.jahr <= 2015, d.umsatz * 3), op=d.op.where(d.jahr <= 2015, -d.op))  # die Vorhersage darf die Zukunft nicht kennen
    y = f.firmen(spaeter, 2015)[0]
    assert y[["umsatz", "w3", "m0", "branche"]].equals(x[["umsatz", "w3", "m0", "branche"]]) and y.g10[1] > x.g10[1]


def test_crps_gegen_formel_der_normalverteilung():
    x = np.sort(np.random.default_rng(1).standard_normal(200_000))
    assert f.crps(x, .0) == pytest.approx((np.sqrt(2) - 1) / np.sqrt(np.pi), abs=3e-3) and f.crps(np.full(10, 2.0), 5.0) == 3
    assert f.crps(x, 1.0) > f.crps(x, 0.0)


def test_branchen():
    soll = {3571: "IT", 7372: "IT", 2834: "Gesundheit", 5331: "Zyklischer Konsum", 2080: "Basiskonsum", 3711: "Zyklischer Konsum", 3721: "Industrie", 1311: "Energie", 2911: "Energie", 4813: "Telekom", 4841: "Zyklischer Konsum", 3312: "Material", 2821: "Material", 9997: "Industrie", 4011: "Industrie"}
    assert {k: f.branche(k) for k in soll} == soll and {n for n, _ in f.SIC} == set(l.NORMAL)
