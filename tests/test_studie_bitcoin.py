"""Studie bitcoin, nur mit erfundenen Kursen."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import bitcoin as b
from lab.studien import werkzeug as w


def markt(btc: float, korrelation: float = 0.0, seed: int = 2, bis: str = "2026-12-18") -> pd.DataFrame:
    idx = pd.bdate_range("2014-09-17", bis)
    z = np.random.default_rng(seed).normal(0, 1, (len(idx), 3))
    z[:, 2] = korrelation * z[:, 0] + (1 - korrelation**2) ** .5 * z[:, 2]
    z = (z - z.mean(axis=0)) / z.std(axis=0)
    return pd.DataFrame(z * [.011, .004, .04] + np.array([.09, .03, btc]) / 252, idx, ["SPY", "IEF", "BTC"])


def test_mischung_und_kosten_von_hand():
    assert b.mischung(.03) == pytest.approx([.582, .388, .03]) and b.mischung(0) == pytest.approx([.6, .4, 0])
    idx = pd.bdate_range("2015-12-30", "2016-01-06")
    r = pd.DataFrame({"SPY": [0, 0, 0, .01, 0, 0], "IEF": 0.0, "BTC": [0, 0, 0, .5, 0, 0]}, idx)
    i = b.signale(idx, b.START)
    x = w.depot(r, pd.Series(0.0, idx), {j: b.mischung(.03) for j in i}, b.KOSTEN)["netto"]
    assert x.iloc[0] == pytest.approx(-(.97 * .001 + .03 * .0025)) and x.iloc[1] == pytest.approx(.00582 + .015)


def test_kein_blick_nach_vorn_beim_kalender():
    btc = pd.Series([1.0, 2, 3, 5], pd.to_datetime(["2024-01-05", "2024-01-06", "2024-01-07", "2024-01-09"]))
    assert b.auf_kalender(btc, pd.to_datetime(["2024-01-05", "2024-01-08", "2024-01-09"])).tolist() == [1, 3, 5]


def test_urteil_folgt_der_regel():
    z = lambda s3, s0, d3, d0: {"mit3": {"sharpe": s3, "maxdd": d3}, "basis": {"sharpe": s0, "maxdd": d0}}
    assert b.urteil(z(.9, .8, -.21, -.205), z(.5, .4, 0, 0))[0] == "haelt"
    assert b.urteil(z(.9, .8, -.22, -.205), z(.5, .4, 0, 0))[0] == "teils"
    assert b.urteil(z(.9, .8, -.2, -.2), z(.4, .5, 0, 0))[0] == "teils"
    assert b.urteil(z(.8, .9, -.2, -.2), z(.5, .4, 0, 0))[0] == "kippt"


def test_guter_bitcoin_haelt_wertloser_kippt():
    cash = pd.Series(.02 / 252, markt(0).index)
    gut, schlecht = b.auswerten(markt(.9), cash), b.auswerten(markt(-.2, .5), cash)
    assert gut["urteil"] == "haelt" and gut["bild"]["dreijahre"]["anteil"] > .8
    assert schlecht["urteil"] == "kippt" and schlecht["bild"]["dreijahre"]["anteil"] < .3
    assert gut["von"] == "2016-01-01" and gut["bild"]["kurve"]["start"] == "2015-12" and len(gut["bild"]["kurve"]["reihen"]["mit3"]) == 133
    assert gut["bild"]["dreijahre"]["fenster"] == 131 - 36 + 1  # Januar 2016 bis November 2026, der angefangene Dezember fehlt
    assert schlecht["bild"]["korrelation"]["ab2021"] == pytest.approx(.5, abs=.25)
    z = gut["bild"]["regler"]["alles"]
    assert z[0]["risikoanteil"] == 0 and 0 < z[3]["risikoanteil"] < z[-1]["risikoanteil"] < 1


def test_mindestrendite_trennt_besser_und_schlechter():
    """An der Schwelle der Formel ändert eine winzige Beimischung die Sharpe Ratio kaum, darüber steigt sie."""
    r = markt(.5, .4)
    cash = pd.Series(.02 / 252, r.index)
    m = b.auswerten(r, cash)["bild"]["mindest"]
    roh = r["2021-01-01":]
    basis = .6 * roh["SPY"] + .4 * roh["IEF"]
    schwelle = .02 + float(np.corrcoef(basis, roh["BTC"])[0, 1]) * ((basis.mean() * 252 - .02) / (basis.std() * 252**.5)) * float(roh["BTC"].std() * 252**.5)
    sr = lambda x: (x.mean() * 252 - .02) / x.std()
    for plus, besser in ((.05, True), (-.05, False)):
        btc = roh["BTC"] - roh["BTC"].mean() + (schwelle + plus) / 252
        assert (sr(.999 * basis + .001 * btc) > sr(basis)) == besser
    assert m["rendite"] == pytest.approx(schwelle, abs=.12)


def test_rechnen_mit_erfundenem_yahoo(monkeypatch):
    r = markt(.4)
    px = (1 + r).cumprod()
    tage = pd.date_range(r.index[0], r.index[-1])
    reihen = {"SPY": px["SPY"], "IEF": px["IEF"], "BTC-USD": px["BTC"].reindex(tage).ffill().drop(pd.Timestamp("2020-04-17")), "^IRX": pd.Series(4.0, r.index)}
    f = lambda t, bereinigt=True: pd.DataFrame({"Close": reihen[t]})
    monkeypatch.setattr(b, "yahoo", f)
    monkeypatch.setattr(w, "yahoo", f)
    d = b.rechnen()
    assert d["bis"] == "2026-12-18" and d["hinweise"][0].startswith("Bitcoin: 1 Kalendertage")
