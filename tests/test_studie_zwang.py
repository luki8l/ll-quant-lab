"""Studie 23, offline mit erfundenen Coins: Ereignis, Kaufpreis, Kosten, Sperre, Plätze, Ende eines Coins."""
import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from lab.studien import zwang as z

N = 24 * 60


def markt(aendern=None, coins=("BTCUSDT", "AUSDT", "BUSDT", "CUSDT"), zins=0.0):
    t = pd.date_range("2023-01-01", periods=N, freq="h")
    d = {"schluss": pd.DataFrame(100.0, t, coins), "mittel": pd.DataFrame(100.0, t, coins), "umsatz": pd.DataFrame(1e6, t, coins), "f": pd.DataFrame(0.0, t, coins)}
    if aendern:
        aendern(d, t)
    return z.Markt(d, pd.Series(zins, pd.date_range("2023-01-01", periods=60)))


E = 24 * 40  # Stunde des Absturzes


def sturz(d, t, c="AUSDT", e=E, tief=80.0, ein=84.0, danach=90.0):
    d["schluss"].loc[t[e], c] = tief
    d["schluss"].loc[t[e + 1]:, c] = danach
    d["mittel"].loc[t[e + 1], c] = ein
    d["mittel"].loc[t[e + 2]:, c] = danach


def test_kauf_zum_stundenmittel_mit_kosten():
    m = markt(lambda d, t: sturz(d, t))
    g, k = m.depot((.10, 0, 4, False))
    assert len(k) == 1 and k["t"][0] == E
    soll = 90 / 84 - 1 - .0015 * (1 + 90 / 84)
    assert k["g"][0] == pytest.approx(soll) and g.sum() == pytest.approx(soll / 20)
    assert g.iloc[:E + 1].abs().sum() == 0 and g.iloc[E + 1] == pytest.approx((90 / 84 - 1 - .0015) / 20)


def test_funding_zins_und_absicherung():
    def a(d, t):
        sturz(d, t)
        d["f"].loc[t[E + 3], "AUSDT"] = .01      # wer gekauft hat, zahlt
        d["f"].loc[t[E + 1], "AUSDT"] = .5       # vor dem Kauf fällig, zählt nicht
        d["schluss"].loc[t[E + 1]:, "BTCUSDT"] = 110.0
        d["mittel"].loc[t[E + 2]:, "BTCUSDT"] = 110.0
    ohne = markt(a, zins=.0024).depot((.10, 0, 4, False))[1]["g"][0]
    assert ohne == pytest.approx(90 / 84 - 1 - .0015 * (1 + 90 / 84) - .01 * 90 / 84 - 5 * .0001)
    mit = markt(a, zins=.0024).depot((.10, 0, 4, True))[1]["g"][0]
    assert mit - ohne == pytest.approx(-.10 - .0006 * 2.1)


def test_schwelle_umsatz_und_sperre():
    def a(d, t):
        sturz(d, t)
        sturz(d, t, e=E + 10, tief=70.0, ein=72.0, danach=75.0)
        sturz(d, t, e=E + 200, tief=60.0, ein=61.0, danach=62.0)
        d["umsatz"].loc[t[E + 200], "AUSDT"] = 9e6
    m = markt(a)
    assert m.depot((.10, 0, 4, False))[1]["t"].tolist() == [E, E + 200]  # der zweite Sturz liegt in der Sperre
    assert m.depot((.10, 5, 4, False))[1]["t"].tolist() == [E + 200]
    assert len(m.depot((.15, 0, 4, False))[1]) >= 1 and len(markt().depot((.05, 0, 4, False))[1]) == 0


def test_plaetze_nehmen_den_groessten_sturz():
    def a(d, t):
        sturz(d, t, "AUSDT", tief=85.0)
        sturz(d, t, "BUSDT", tief=70.0)
        sturz(d, t, "CUSDT", tief=80.0)
    m = markt(a)
    g, k = m.depot((.10, 0, 24, False), plaetze=2)
    assert [m.coins[c] for c in k["c"]] == ["BUSDT", "CUSDT"]


def test_coin_stirbt_waehrend_wir_halten():
    def a(d, t):
        sturz(d, t)
        d["schluss"].loc[t[E + 5], "AUSDT"] = 5.0
        for x in ("schluss", "mittel"):
            d[x].loc[t[E + 6]:, "AUSDT"] = np.nan
    k = markt(a).depot((.10, 0, 24, False))[1]
    assert k["g"][0] == pytest.approx(5 / 84 - 1 - .0015 * (1 + 5 / 84))


def test_lesen():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as x:
        x.writestr("a.csv", "open_time,open,high,low,close,volume,close_time,quote_volume\n1709251200000,1,3,1,2,10,0,18\n1709254800000,1,3,1,2,0,0,0\n")
    k = z.kerzen(b.getvalue())
    assert k["mittel"].iloc[0] == pytest.approx(1.8) and np.isnan(k["mittel"].iloc[1]) and str(k.index[1]) == "2024-03-01 01:00:00"
