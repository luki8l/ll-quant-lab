"""Studie 11 mit erfundenen Kursen."""
import numpy as np
import pandas as pd

from lab.studien import dip
from lab.studien import werkzeug as w


def reihe(r: np.ndarray, start: str = "2000-01-03") -> pd.Series:
    return pd.Series(100 * np.cumprod(1 + r), pd.bdate_range(start, periods=len(r), name="Date"))


def test_lage_und_rendite_von_hand():
    n = dip.START + 12
    r, c = np.zeros(n), np.full(n, .001)
    r[dip.START + 2] = -.06  # Signal an Tag +2, Kauf am Schluss von +3, also Rendite ab +4
    r[dip.START + 3], r[dip.START + 4], r[dip.START + 5], r[dip.START + 6] = .5, .10, .20, .30
    s = dip.signale(np.cumprod(1 + r), .05, 5)
    assert np.flatnonzero(s).tolist() == [dip.START + 2]
    drin = dip.lage(s, 2)
    assert np.flatnonzero(drin).tolist() == [dip.START + 3, dip.START + 4]
    x = dip.warten(drin, r, c)  # x[0] ist Tag +1
    assert np.allclose(x[:7], [.001, .001, 1.001 * .999 - 1, .10, 1.2 * .999 - 1, .001, .001])
    s[dip.START + 4] = True  # neues Signal: die Uhr beginnt neu, ohne Verkauf dazwischen
    assert np.flatnonzero(dip.lage(s, 2)).tolist() == [dip.START + 3, dip.START + 4, dip.START + 5, dip.START + 6]


def test_kein_blick_nach_vorn():
    r = np.random.default_rng(1).normal(0, .03, 900)
    a, b = np.cumprod(1 + r), np.cumprod(1 + np.r_[r[:700], -r[700:]])
    assert (dip.lage(dip.signale(a, .1, 21), 63)[:701] == dip.lage(dip.signale(b, .1, 21), 63)[:701]).all()
    assert not dip.signale(a, .05, 5)[:dip.START].any()


def test_sharpe_wie_im_werkzeug():
    k = reihe(np.random.default_rng(2).normal(.0004, .012, 2500))
    c = pd.Series(.0001, k.index)
    m = dip.markt(k, c)
    r = k.pct_change().iloc[dip.START + 1:].copy()
    r.iloc[0] = (1 + r.iloc[0]) * (1 - dip.KOSTEN) - 1
    assert np.isclose(m["halten"], w.kennzahlen(r, c)["sharpe"])
    assert np.isclose(np.prod(1 + dip.halten(k.pct_change().fillna(0).to_numpy())), k.iloc[-1] / k.iloc[dip.START] * .999)
    s = dip.lage(dip.signale(k.to_numpy(), .10, 63), 126)
    x = pd.Series(dip.warten(s, k.pct_change().fillna(0).to_numpy(), c.to_numpy()), r.index)
    assert np.isclose(m["diff"][1, 4, 3] + m["halten"], w.kennzahlen(x, c)["sharpe"])


def test_zufall_und_eingebauter_effekt():
    rng, zufall, effekt = np.random.default_rng(4), [], []
    for _ in range(12):
        r = rng.normal(.0004, .012, 6000)
        a = dip.kurz(dip.markt(k := reihe(r), pd.Series(.00005, k.index)))
        zufall.append(a["median"] - a["zufall"])
        x, e = np.zeros(6000), rng.normal(0, .02, 6000)  # Kurs pendelt um einen festen Wert: nach einem Rücksetzer geht es im Mittel hoch
        for t in range(1, 6000):
            x[t] = .985 * x[t - 1] + e[t]
        r = np.r_[0, np.expm1(np.diff(x))]
        effekt.append(dip.kurz(dip.markt(k := reihe(r), pd.Series(.00005, k.index)))["median"])
    assert abs(np.mean(zufall)) < .06 and np.mean(effekt) > .05
    assert [dip.urteil(n) for n in (17, 12, 11, 9, 8)] == ["haelt", "haelt", "teils", "teils", "kippt"]


def test_ganzer_lauf(monkeypatch):
    rng, kurse = np.random.default_rng(6), {}
    i = pd.bdate_range("1993-01-29", "2026-12-18", name="Date")
    for t in dip.COUNTRIES + ["SPY"]:
        kurse[t] = pd.DataFrame({"Close": reihe(rng.normal(.0004, .012, len(i)), "1993-01-29")})
    zins = pd.DataFrame({"Close": 2.0}, i)
    monkeypatch.setattr(w, "yahoo", lambda t, b=True: kurse.get(t, zins))
    monkeypatch.setattr(dip, "yahoo", lambda t, b=True: kurse.get(t, zins))
    e = dip.rechnen()
    assert e["urteil"] == "haelt" and len(e["bild"]["laender"]) == 17 and np.shape(e["bild"]["gitter"]["werte"]) == (4, 7)
    b = e["bild"]["beispiel"]
    assert b["von"].startswith("1994-01") and 0 < b["zeit_im_markt"] < 1 and b["halten"] > 0
