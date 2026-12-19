"""Studie 10 mit erfundenen Daten: PBO, Hürde, Regeln und das Gitter der 45 Varianten."""
from itertools import combinations

import numpy as np
import pandas as pd
import pytest

from lab import v3
from lab.data import SECTORS, TEN
from lab.sim import month_ends
from lab.studien import glueck as g


def kurs(r, start="2004-01-02"):
    return pd.Series(100 * np.cumprod(1 + np.asarray(r)), pd.bdate_range(start, periods=len(r)))


def test_pbo_wie_von_hand_gezaehlt():
    """Dasselbe umständlich gerechnet: jede Aufteilung einzeln, Rest am Anfang fällt weg."""
    for n in (4, 5):
        m = np.random.default_rng(n).normal(0, .01, (83, n))
        teile, schlecht = np.split(m[3:], 4), 0
        for a in combinations(range(4), 2):
            sr = lambda ks: (lambda x: x.mean(0) / x.std(0))(np.vstack([teile[k] for k in ks]))
            raus = sr([k for k in range(4) if k not in a])
            rang = sorted(raus).index(raus[sr(a).argmax()]) + 1
            o = rang / (n + 1)
            schlecht += np.log(o / (1 - o)) < 0
        assert g.pbo(m, 4) == pytest.approx(schlecht / 6)


def test_pbo_bei_zufall_um_die_haelfte():
    """Erwartet sind 28 von 57. Ein einzelner PBO streut stark (rund 17 Punkte), deshalb viele Durchläufe mit 8 Blöcken."""
    z = np.random.default_rng(1)
    p = [g.pbo(z.normal(0, .01, (800, 57)), 8) for _ in range(1500)]
    assert abs(np.mean(p) - 28 / 57) < 4 * np.std(p) / 1500**.5 < .02


def test_pbo_klein_bei_echter_strategie():
    z = np.random.default_rng(2)
    out = {}
    for echt in (1.0, 2.0):  # wahre Sharpe Ratio der einen guten Variante
        p = []
        for _ in range(20):
            m = z.normal(0, .01, (4940, 45))
            m[:, 7] += echt * .01 / 252**.5
            p.append(g.pbo(m))
        out[echt] = np.mean(p)
    assert out[1.0] < .25 and out[2.0] < .01


def test_huerde_trifft_die_simulation():
    z = np.random.default_rng(3)
    for n in (45, 118):
        assert g.huerde(.2, n) == pytest.approx(.2 * z.normal(size=(20000, n)).max(axis=1).mean(), rel=.02)
    assert g.huerde(1, 118) == pytest.approx(2.59, abs=.01)


def test_signale_von_hand():
    p = kurs([0, .01, .01, 0, -.02, .05] + [0.0] * 50)
    s = g.signale(p)
    assert list(s["Umkehr 1"][:7]) == [0, -1, -1, -1, 1, -1, -1]  # unverändert heißt: Position behalten
    assert s.shape[1] == 36
    q = kurs([.001] * 60 + [-.1] + [.001] * 3)
    b = g.signale(q)
    assert b["Ausbruch 20"].iloc[19] == 0 and b["Ausbruch 20"].iloc[20] == 1 and (b["Ausbruch 20"].iloc[60:] == -1).all()
    assert b["Momentum 21"].iloc[20] == 0 and b["Momentum 21"].iloc[21] == 1 and b["Momentum 21"].iloc[60] == -1
    assert b["Schnitt 1/50"].iloc[49] == 1 and b["Schnitt 1/50"].iloc[60] == -1


def test_renditen_von_hand():
    """Signal an Tag t, Handel am Schluss von t+1, Ertrag ab t+2. Drehen kostet 20 bp, der Kalender zweimal 10 bp."""
    r = np.random.default_rng(4).normal(0, .01, 600)
    p = kurs(r)
    x, s = g.renditen(p), g.signale(p)
    assert x.shape == (600 - 254, 57)
    for t in (300, 301, 302, 455, 599):
        a, b = s["Umkehr 1"].iloc[t - 2], s["Umkehr 1"].iloc[t - 1]
        assert x["Umkehr 1"].loc[p.index[t]] == pytest.approx((1 + a * r[t]) * (1 - .001 * abs(b - a)) - 1)
    mai = x.loc["2005-05", "Handelstag 3"]
    echt = p.pct_change()["2005-05"]
    assert mai.iloc[1] == pytest.approx(-.001) and mai.iloc[2] == pytest.approx((1 + echt.iloc[2]) * .999 - 1)
    assert (mai.drop(mai.index[[1, 2]]) == 0).all()


def test_kein_blick_in_die_zukunft():
    r = np.random.default_rng(5).normal(0, .01, 900)
    q = r.copy()
    q[700:] = np.random.default_rng(6).normal(0, .03, 200)
    a, b = g.renditen(kurs(r)), g.renditen(kurs(q))
    tag = kurs(r).index[699]
    pd.testing.assert_frame_equal(a[:tag], b[:tag])
    assert not a.equals(b)


def test_eingebauter_effekt_wird_gefunden():
    """Markt mit Gewinn am 5. Handelstag: Sieger stimmt, PBO klein, Rang im Test hoch."""
    n = 5700
    p = kurs(np.zeros(n))
    tag = pd.Series(1, p.index).groupby(p.index.to_period("M")).cumsum().to_numpy()
    m = g.markt(kurs(np.random.default_rng(7).normal(0, .008, n) + .012 * (tag == 5)))
    assert m["sieger"] == "Handelstag 5" and m["pbo"] < .02 and m["rang"] == 1.0


def test_urteil():
    zeile = lambda p, s, r: {"pbo": p, "sharpe_rueck": s, "rang": r}
    z = np.linspace(0, 1, 36)
    wirr = np.random.default_rng(8).permutation(z)
    assert g.vergleichen({str(k): zeile(1 - a, b, a) for k, (a, b) in enumerate(zip(z, wirr))})["urteil"] == "haelt"
    assert g.vergleichen({str(k): zeile(1 - a, a, a) for k, a in enumerate(z)})["urteil"] == "teils"  # beide gleich gut
    assert g.vergleichen({str(k): zeile(a, b, a) for k, (a, b) in enumerate(zip(z, wirr))})["urteil"] == "teils"  # falsches Vorzeichen, nur der Betrag ist größer
    assert g.vergleichen({str(k): zeile(b, a, a) for k, (a, b) in enumerate(zip(z, wirr))})["urteil"] == "kippt"


@pytest.fixture(scope="module")
def haus():
    """Equity Alpha 3.0 auf erfundenen Kursen: gemeinsamer Markt plus Eigenleben."""
    z, idx = np.random.default_rng(9), pd.bdate_range("2006-01-02", "2012-12-31")
    cols = ["ACWI", *TEN, *SECTORS]
    r = .007 * z.normal(size=(len(idx), 1)) * z.uniform(.2, 1.3, len(cols)) + .006 * z.normal(size=(len(idx), len(cols))) + .0002
    px = pd.DataFrame(100 * np.cumprod(1 + r, axis=0), idx, cols).assign(CASH=1.00005 ** np.arange(len(idx)))
    sig = [i for i in month_ends(idx) if idx[i] >= pd.Timestamp("2007-04-30")]
    beta, target, cap, limit, _ = v3.SPEC["equity"]
    return lambda: v3.House("equity", px, np.sin(np.arange(len(idx)) / 200), sig, np.array([beta.get(c, 0.0) for c in cols]), target, cap, limit)


def test_gitter_enthaelt_die_endversion(haus, monkeypatch):
    navs = g.gitter(haus())
    for k in ((2,), (3,)):  # nur Zinskurve, nur Gold: Gedächtnis ist egal
        assert np.allclose(navs[k, 1], navs[k, 3], rtol=1e-12) and np.allclose(navs[k, 1], navs[k, 6], rtol=1e-12)
    for monate in (1, 3, 6):
        monkeypatch.setattr(v3, "MONTHS", monate)
        assert navs[(0, 1, 2, 3), monate].equals(haus().run().nav)
    monkeypatch.setattr(v3.House, "defensive", lambda self, i: None)
    assert navs[(0, 2, 3), 6].equals(haus().run().nav)


def test_lab_ausgabe(haus):
    d = g.labor(haus())
    assert d["varianten"] == len(d["verteilung"]) == 45 and d["verschieden"] == 41 and 0 <= d["pbo"] <= 1 and d["ampel"] in ("unauffaellig", "unklar", "warnlampe")
    assert d["verteilung"][-1] == {"motoren": list(v3.ENGINES), "monate": 6, "sharpe": d["sharpe_end"]}


def test_volle_variante_ist_die_echte_endversion():
    """Mit den Kursen des Labs, nur für die schon bekannte Endversion."""
    h = v3.make("equity")
    voll = g.Variante(h.id, h.px, h.slope, h.signals, h.beta, h.target, h.max_vol, h.max_dd)
    assert voll.run().nav.equals(v3.make("equity").run().nav)


def test_eichung_auf_zufallskursen():
    d = g.eichung(12)
    assert d["maerkte"] == 12 and .05 < d["pbo"] < .5 and d["sharpe_test"] < d["sharpe_rueck"]
