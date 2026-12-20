"""Studie 22, offline mit erfundenen Coins: Gewinn, Kosten, Zwangsschließung, Auswahl von Hand."""
import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from lab.studien import carry as c


def markt(n=220, coins=("BTCUSDT", "ETHUSDT", "AUSDT", "BUSDT"), f=(.0003, .0003, .001, 0.0), zins=0.0):
    t = pd.date_range("2020-01-01", periods=n)
    eins = pd.DataFrame(100.0, t, coins)
    d = {"perp": eins.copy(), "hoch": eins.copy(), "spot": eins.copy(), "f": eins * 0 + np.array(f), "u_perp": eins * 1e7, "u_spot": eins * 1e7}
    return d, pd.Series(zins, t)


def test_funding_und_kosten():
    d, z = markt()
    r, i = c.lauf(c.Markt.aus(d, z), ("btceth", None, 2, None))
    v = (1 + r).prod() - 1
    tage = len(r.loc["2020-06-30":])
    assert r.loc["2020-06-29"] == pytest.approx(-.0025 / 1.5) and r.loc["2020-06-30"] == pytest.approx(.0003 / 1.5, rel=.01)
    assert v == pytest.approx(tage * .0003 / 1.5 - .0025 / 1.5, abs=1e-4) and i["liq"] == 0


def test_kurse_heben_sich_auf_und_nachschuss():
    d, z = markt(f=(0, 0, 0, 0))
    for k in ("perp", "spot", "hoch"):
        d[k].loc["2020-07-01":] *= 1.25  # beide steigen gleich: kein Gewinn, aber Nachschuss
    r, i = c.lauf(c.Markt.aus(d, z), ("btceth", None, 2, None))
    assert i["nachschuss"] == 2 and r.loc["2020-07-01"] == pytest.approx(-.25 * .0025 / 1.5 / 1.25 * 1.25 * .8 / .8, rel=.3)
    assert abs(r.loc["2020-07-01"]) < 1e-3


def test_zwangsschliessung():
    d, z = markt(f=(0, 0, 0, 0))
    d["hoch"].loc["2020-07-02", "BTCUSDT"] = 150.0
    r, i = c.lauf(c.Markt.aus(d, z), ("btceth", None, 2, None))
    assert i["liq"] == 1
    assert r.loc["2020-07-02"] == pytest.approx(-(.45 + .0145 + .0015) / 1.5 / 2, rel=.01)


def test_auswahl_und_schwelle():
    d, z = markt()
    m = c.Markt.aus(d, z)
    k = {x: i for i, x in enumerate(m.coins)}
    assert c.auswahl(m, 150, ("korb", 7, 5, .20), set()) == [k["AUSDT"]]
    assert c.auswahl(m, 150, ("korb", 7, 5, .10), set())[0] == k["AUSDT"] and len(c.auswahl(m, 150, ("korb", 7, 5, .10), set())) == 3
    assert k["BTCUSDT"] in c.auswahl(m, 150, ("korb", 7, 5, .20), {k["BTCUSDT"]})  # wer drin ist, bleibt über 5 %
    d["u_perp"]["AUSDT"] = 1e5
    assert c.auswahl(c.Markt.aus(d, z), 150, ("korb", 7, 5, .20), set()) == []


def test_ende_eines_coins_und_zins():
    d, z = markt(zins=.0001)
    d["perp"].loc["2020-07-10":, "AUSDT"] = np.nan
    r, i = c.lauf(c.Markt.aus(d, z), ("korb", 7, 1, .20))
    assert r.loc["2020-07-10"] == pytest.approx(-.0025 / 1.5, rel=.02) and r.loc["2020-07-11"] == pytest.approx(.0001)
    assert r.loc["2020-07-05"] == pytest.approx(.001 / 1.5, rel=.02)  # voll gebunden, kein Zins


def test_lesen():
    def z(text):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as x:
            x.writestr("a.csv", text)
        return b.getvalue()
    k = c.kerzen(z("open_time,open,high,low,close,volume,close_time,quote_volume,count\n1709251200000,1,3,1,2,5,0,77,1\n"))
    assert str(k.index[0].date()) == "2024-03-01" and k.iloc[0].tolist() == [3, 2, 77]
    assert str(c.kerzen(z("1793491200000000,1,3,1,2,5,0,77,1\n")).index[0].date()) == "2026-11-01"
    f = c.funding(z("calc_time,funding_interval_hours,last_funding_rate\n1709251200003,8,0.1\n1709280000000,8,0.2\n1709337600000,8,0.4\n"))
    assert f["f"].round(6).tolist() == [.1, .6] and str(f.index[0].date()) == "2024-02-29"
    assert c.spotname("1000SHIBUSDT", {"SHIBUSDT"}) == "SHIBUSDT" and c.spotname("USDCUSDT", {"USDCUSDT"}) is None and c.spotname("AAPLUSDT", set()) is None
