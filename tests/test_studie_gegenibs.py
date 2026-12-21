"""Gegenrechnung Nr. 36 (IBS) mit erfundenen Kursen, ohne Netz."""
import math

import numpy as np
import pandas as pd
import pytest

from lab.studien import gegenibs as G

BP = 1e-4


def kerzen(tage, schluss, wert, eroeffnung=None, spanne=.02):
    c = pd.Series(schluss, index=pd.DatetimeIndex(tage), dtype=float)
    lo = c - np.asarray(wert) * spanne * c
    hi = lo + spanne * c
    o = c.shift(1).fillna(c.iloc[0]) if eroeffnung is None else pd.Series(eroeffnung, index=c.index, dtype=float)
    return pd.DataFrame({"Open": o, "High": hi, "Low": lo, "Close": c})


TAGE = pd.bdate_range("2020-01-06", periods=5)


def klein():
    a = kerzen(TAGE, [100, 101, 99, 100, 102], [.5, .05, .05, .5, .5], eroeffnung=[100, 100.5, 100, 99.5, 101])
    b = kerzen(TAGE[2:], [50, 51, 52], [.5, .05, .5], eroeffnung=[50, 50.5, 51.5])
    return {"A": a, "B": b}


def bausteine(kurse):
    t = G.tafeln(kurse)
    w = G.ibs(t)
    s, tag = G.renditen(t)
    return t, w, s, tag


def test_ibs_von_hand_und_hoch_gleich_tief():
    k = klein()
    k["C"] = pd.DataFrame({"Open": [10.0] * 5, "High": [10.0, 11, 11, 11, 11], "Low": [10.0, 9, 9, 9, 9], "Close": [10.0, 9.2, 10, 10, 10]}, index=TAGE)
    t, w, _, _ = bausteine(k)
    assert w.loc[TAGE[1], "A"] == pytest.approx(.05) and math.isnan(w.loc[TAGE[0], "C"]) and w.loc[TAGE[1], "C"] == pytest.approx(.1)
    assert math.isnan(w.loc[TAGE[0], "B"])  # B gibt es noch nicht


def test_depot_schluss_zu_schluss_von_hand():
    t, w, s, _ = bausteine(klein())
    x = G.depot(w.notna(), w < .1, s, 1, 5.0, True)
    assert list(x.index) == list(TAGE[1:])
    rA2, rA3, rB4 = 99 / 101 - 1, 100 / 99 - 1, 52 / 51 - 1
    assert x["brutto"].tolist() == pytest.approx([0, rA2, .5 * rA3, .5 * rB4])
    assert x["kosten"].tolist() == pytest.approx([0, 5 * BP, .5 * 5 * BP, .5 * 10 * BP])  # Einstieg, kein Handel dazwischen, Ausstieg
    assert x["n"].tolist() == [1, 1, 2, 2]
    bh = [.01, rA2, .5 * (rA3 + 51 / 50 - 1), .5 * (.02 + rB4)]
    assert x["kaufenhalten"].tolist() == pytest.approx(bh)
    v = G.depot(w.notna(), w > .9, s, -1, 5.0, True)
    assert v["brutto"].abs().sum() == 0 and v["kosten"].sum() == 0


def test_depot_eroeffnung_von_hand():
    t, w, _, tag = bausteine(klein())
    x = G.depot(w.notna(), w < .1, tag, 1, 5.0, False)
    assert x["brutto"].tolist() == pytest.approx([0, 99 / 100 - 1, .5 * (100 / 99.5 - 1), .5 * (52 / 51.5 - 1)])
    assert x["kosten"].tolist() == pytest.approx([0, 10 * BP, 5 * BP, 5 * BP])


def test_trades_verketten():
    t, w, s, _ = bausteine(klein())
    tr = G.trades(w.notna(), w < .1, s, 1)
    a = tr[tr["etf"] == "A"].iloc[0]
    assert a["tage"] == 2 and a["rendite"] == pytest.approx(100 / 101 - 1) and a["tag"] == TAGE[2]
    assert len(tr) == 2


def test_nw_t():
    x = pd.Series(np.random.default_rng(1).normal(.1, 1, 500))
    assert G.nw_t(x, 0) == pytest.approx(x.mean() / (x.std(ddof=0) / math.sqrt(len(x))))
    t = [G.nw_t(pd.Series(np.random.default_rng(i).normal(0, 1, 400))) for i in range(300)]
    assert .85 < np.std(t) < 1.2
    # positiv verkettete Reihe: Newey-West macht den t-Wert kleiner
    e = np.random.default_rng(3).normal(0, 1, 3000)
    ar = pd.Series(e).ewm(alpha=.3).mean() + .02
    assert G.nw_t(ar, 6) < G.nw_t(ar, 0)


def test_kennzahlen_von_hand():
    r = pd.Series([.1, -.5, .2, .0])
    k = G.kennz(r)
    assert k["maxdd"] == pytest.approx(-.5) and k["rendite"] == pytest.approx((1.1 * .5 * 1.2) ** (252 / 4) - 1)
    assert G.kennz(pd.Series([.01, .02, .01]))["maxdd"] == 0


def zufall(seed, effekt, nur_nach=True, n_etf=4, von="2009-01-02", tage=2600):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(von, periods=tage)
    k = {}
    for j in range(n_etf):
        wert = rng.uniform(0, 1, tage)
        r = rng.normal(.0002, .01, tage)
        an = (wert[:-1] < .1) & ((idx[1:] > G.GRENZE) if nur_nach else True)
        r[1:] += np.where(an, effekt, 0)
        c = 100 * np.cumprod(1 + r)
        k[f"E{j}"] = kerzen(idx, c, wert)
    return k


def test_eingebauter_effekt_wird_gefunden():
    e = zufall(5, .004)
    x = G.rechnen_aus(e)
    nach = x["kennzahlen"]["laeufe"]["kauf_10_schluss"]["nach"]
    assert nach["ohne"]["t"] > 4 and x["urteil"] == "haelt"
    vor = x["kennzahlen"]["laeufe"]["kauf_10_schluss"]["vor"]
    assert abs(vor["ohne"]["t"]) < 3
    assert x["kennzahlen"]["pro_trade"]["kauf_10"]["nach"]["mittel_bp"] > 30
    # Eröffnung: Open = Vortagesschluss, also dieselbe Rendite, aber 10 bp je Signaltag
    o = x["kennzahlen"]["laeufe"]["kauf_10_eroeffnung"]["nach"]
    assert o["ohne"]["mittel_bp"] == pytest.approx(nach["ohne"]["mittel_bp"], rel=1e-9)
    assert o["mit"]["mittel_bp"] <= nach["mit"]["mittel_bp"] + 1e-9


def test_kleiner_effekt_frisst_die_kosten():
    x = G.rechnen_aus(zufall(6, .0008, n_etf=15, tage=3200))
    assert x["kennzahlen"]["frage1"] and not x["kennzahlen"]["frage2"] and x["urteil"] == "teils"


def test_reiner_zufall_wird_nicht_gefunden():
    treffer = 0
    for s in range(12):
        k = zufall(100 + s, 0.0, n_etf=3, tage=1500)
        t, w, r, _ = bausteine(k)
        x = G.depot(w.notna(), w < .1, r, 1, 0.0, True)
        treffer += abs(G.nw_t(x["brutto"])) >= 2
    assert treffer <= 3
    x = G.rechnen_aus(zufall(7, 0.0))
    assert x["urteil"] == "kippt"


def test_spaeter_start_gewichte():
    k = zufall(8, 0.0, n_etf=2, tage=300)
    k["E1"] = k["E1"].iloc[150:]
    t, w, r, _ = bausteine(k)
    x = G.depot(w.notna(), w < 2, r, 1, 0.0, True)  # immer im Signal = Kaufen und Halten
    assert x["brutto"].tolist() == pytest.approx(x["kaufenhalten"].tolist())
    assert (x["n"].iloc[:149] == 1).all() and (x["n"].iloc[151:] == 2).all()
    assert x["investiert"].max() == pytest.approx(1)


def test_kontrolle_lab_lesart_zaehlt_hoch_gleich_tief_mit():
    k = zufall(9, .003, n_etf=3, tage=900, von="2012-06-01")
    flach = k["E2"].index[:300]
    k["E2"].loc[flach, ["High", "Low", "Close"]] = k["E2"].loc[flach, "Close"].to_numpy()[:, None]
    x = G.kontrolle(k)
    eigen = G.rechnen_aus(k)["kennzahlen"]["laeufe"]["kauf_10_schluss"]["vor"]["ohne"]["mittel_bp"]
    lab = x["lab_lesart"]["vor"]["ohne"]["mittel_bp"]
    assert 0 < lab < eigen  # mehr ETFs im Nenner, kleinere Anteile
    z = x["zerlegung_bp_je_etf_tag"]["kauf"]
    assert z["schluss"]["nach"] == pytest.approx(z["nacht"]["nach"] + z["tag"]["nach"], abs=2)
