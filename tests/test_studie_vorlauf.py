"""Studie vorlauf, nur mit erfundenen Kursen."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import vorlauf as v


def markt(druck: float, seed: int = 5, start: str = "2002-07-30", bis: str = "2026-12-18") -> pd.DataFrame:
    """Zufallskurse. druck: Teil der Bewegung eines Tages, der am nächsten Tag zurückkommt."""
    idx = pd.bdate_range(start, bis)
    z = np.random.default_rng(seed).normal(0, 1, (len(idx), 2)) * [.012, .004]
    z[0] = 0
    for t in range(1, len(z)):
        z[t, 0] -= druck * (z[t - 1, 0] - z[t - 1, 1])
    return pd.DataFrame(z, idx, ["SPY", "IEF"])


def test_drift_und_schwelle_von_hand():
    assert v.drift(.6, .1, 0) == pytest.approx(.66 / 1.06)
    rs, rb = np.array([0, .10, 0.0]), np.zeros(3)
    w1 = .66 / 1.06  # Abweichung 2,26 Punkte: Schwellen bis 2,2 % setzen zurück, 2,3 bis 2,5 % nicht
    s = v.signal_schwelle(rs, rb)
    assert s[0] == 0 and s[1] == pytest.approx(w1 - .6) and s[2] == pytest.approx(3 / 26 * (w1 - .6))


def test_kalender_signal_setzt_erst_nach_dem_monatsende_zurueck():
    rs, rb = np.array([0, .10, 0, 0, .05]), np.zeros(5)
    c = v.signal_kalender(rs, rb, np.array([2, 1, 0, 5, 4]))
    w1 = .66 / 1.06 - .6
    assert c[:4] == pytest.approx([0, w1, w1, 0]) and c[4] == pytest.approx(.63 / 1.03 - .6)


def test_kalender_zaehlt_handelstage_auch_im_angefangenen_monat():
    idx = pd.bdate_range("2026-10-01", "2026-12-18")
    bis_ende, erster = v.kalender(idx)
    tag = lambda d: idx.get_loc(pd.Timestamp(d))
    assert bis_ende[tag("2026-10-30")] == 0 and bis_ende[tag("2026-10-26")] == 4 and erster[tag("2026-11-02")]
    assert bis_ende[-1] == 8  # 21., 22., 23., 24., 28., 29., 30. und 31. Dezember


def test_position_folgt_der_regel():
    r = markt(0, bis="2003-12-31")
    p, (bis_ende, erster) = v.position(r), v.kalender(r.index)
    assert (p["bein2"][(bis_ende > 4) & ~erster] == 0).all()
    t = int(np.flatnonzero(erster)[3])
    assert (p["bein2"].iloc[t - 5:t] == -np.sign(p["kalender"].iloc[t - 5:t])).all() and p["bein2"].iloc[t] == np.sign(p["kalender"].iloc[t - 5]) != 0 and p["bein2"].iloc[t + 1] == 0
    assert p["position"].iloc[50] == pytest.approx((-p["schwelle"].iloc[50] / .015 + p["bein2"].iloc[50]) / 2)


def test_position_sieht_nichts_aus_der_zukunft():
    r = markt(0, bis="2004-06-30")
    s = r.copy()
    s.iloc[300:] = markt(.5, 9, bis="2004-06-30").iloc[300:]
    assert (v.position(r).iloc[:300] == v.position(s).iloc[:300]).all().all()
    for schnitt in (295, 300, 310):  # dieselbe Position, wenn die Daten an diesem Tag enden
        assert v.position(r.iloc[:schnitt]).iloc[-1].tolist() == v.position(r).iloc[schnitt - 1].tolist()


def test_gewinn_und_kosten_von_hand():
    idx = pd.bdate_range("2024-01-01", periods=4)
    r = pd.DataFrame({"SPY": [0, .02, .01, 0], "IEF": [0, -.01, 0, .01]}, idx)
    p = pd.Series([.5, -.5, 0, 0], idx)
    a, b = v.lauf(r, p, 0), v.lauf(r, p, 1)
    assert a["netto"].iloc[0] == pytest.approx(-.001) and a["brutto"].iloc[1] == pytest.approx(.5 * .03) and a["brutto"].iloc[2] == pytest.approx(-.5 * .01)
    um = (.51 / 1.015 + .5) + (.495 / 1.015 + .5)  # Position von plus auf minus, vorher mit dem Markt gedriftet
    assert a["umsatz"].iloc[1] == pytest.approx(um) and a["netto"].iloc[1] == pytest.approx(1.015 * (1 - .001 * um) - 1)
    assert b.index[0] == idx[1] and b["brutto"].iloc[1] == pytest.approx(.5 * .01) and b["brutto"].iloc[2] == pytest.approx(.5 * .01)


def test_effekt_wird_gefunden_zufall_nicht():
    echt = v.auswerten(markt(.35))
    n = {(x["fenster"], x["ausfuehrung"]): x for x in echt["bild"]["balken"]}
    assert n["nachbau", "a"]["sharpe_vor"] > 1.5 > abs(n["nachbau", "b"]["sharpe_vor"]) and echt["bild"]["grenzkosten"] > 0
    zufall = [next(x["sharpe_vor"] for x in v.auswerten(markt(0, s))["bild"]["balken"] if x["fenster"] == "nachbau" and x["ausfuehrung"] == "a") for s in range(8)]
    assert abs(np.mean(zufall)) < .25 and np.std(zufall) < .5


def test_grenzkosten_lassen_nichts_uebrig():
    r = markt(.35, bis="2012-12-31")
    d = v.lauf(r, v.position(r)["position"], 0)
    k = v.grenzkosten(d) / 1e4
    assert float(((1 + d["brutto"]) * (1 - k * d["umsatz"])).prod()) == pytest.approx(1)
    assert v.grenzkosten(pd.DataFrame({"brutto": [-.01], "umsatz": [1.0]})) == 0


def test_urteil_folgt_der_regel():
    u = lambda s, r: v.urteil({"sharpe_vor": s, "rendite_nach": r})[0]
    assert [u(.6, .01), u(.6, -.01), u(.4, .01), u(0, .01), u(-.1, -.1)] == ["haelt", "teils", "teils", "kippt", "kippt"]


def test_rechnen_mit_erfundenem_yahoo(monkeypatch):
    px = (1 + markt(0)).cumprod()
    reihen = {"SPY": px["SPY"], "IEF": px["IEF"].drop(pd.Timestamp("2010-05-04")), "VFITX": px["IEF"]}
    monkeypatch.setattr(v, "yahoo", lambda t: pd.DataFrame({"Close": reihen[t]}))
    d = v.rechnen()
    assert d["von"] == "2025-04-01" and d["bis"] == "2026-12-18" and d["hinweise"][0].startswith("IEF: 1 ")
    assert d["kennzahlen"]["nachbau"]["sharpe_tag"] == pytest.approx(d["bild"]["balken"][0]["sharpe_vor_tag"]) and np.isfinite(d["kennzahlen"]["nachbau"]["sharpe_tag_ohne_krisen"])
    assert len(d["bild"]["balken"]) == 6 and d["bild"]["kurve"]["start"] == "2002-08" and d["bild"]["kurve"]["reihen"]["vor_kosten"][0] == 100
