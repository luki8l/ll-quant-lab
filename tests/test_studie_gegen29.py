"""Gegenrechnung 29 und 30 mit erfundenen Daten, ohne Netz."""
import datetime as dt
import io
import json
import string

import numpy as np
import pandas as pd
import pytest

from lab.studien import gegen29 as g
from lab.studien import werkzeug as w

TAGE = pd.bdate_range("2016-01-04", "2026-10-21")


def kuerzel(n: int) -> np.ndarray:
    b = string.ascii_uppercase
    return np.array([b[i // 26 % 26] + b[i % 26] + "X" for i in range(n)])


def stichtage() -> pd.DatetimeIndex:
    m = pd.date_range("2017-12-01", "2026-09-30", freq="MS")
    return pd.DatetimeIndex(sorted([*(m + pd.Timedelta(days=14)), *(m + pd.offsets.MonthEnd(0))]))


def erfunden(effekt: float, n: int = 60, seed: int = 1) -> g.Daten:
    """Aktie j hat feste Eindeckungstage und festen Leerverkaufsanteil, beide steigen mit j. effekt: Tagesrendite der niedrigen minus der hohen."""
    rng = np.random.default_rng(seed)
    T = len(TAGE)
    mu = effekt * (.5 - np.arange(n) / (n - 1))
    r = mu + rng.normal(0, .015, (T, n)) + rng.normal(0, .008, (T, 1))
    kurs = 500 * np.exp(np.cumsum(np.log1p(r), axis=0))
    aktien = np.full((T, n), 2e7)
    wert = np.full((T, n), 1e10)
    st = stichtage()
    dtc = np.tile(1 + np.arange(n) / 6.0, (len(st), 1)) + rng.normal(0, .01, (len(st), n))
    leer = dtc * 1e5
    ab = TAGE >= "2018-08-01"
    tv = np.where(ab[:, None], 1e6, np.nan) * np.ones((1, n))
    sv = tv * (.3 + .4 * np.arange(n) / (n - 1) + rng.normal(0, .01, (T, n)))
    return g.Daten(TAGE, kuerzel(n), kurs, aktien, wert, st, dtc, leer, sv, tv)


def faktoren_erfunden(seed: int = 2) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    f = pd.DataFrame(rng.normal(0, .005, (len(TAGE), 6)), TAGE, g.FAKTOREN)
    m = (1 + f).groupby(f.index.to_period("M")).prod() - 1
    m.index = m.index.to_timestamp(how="end").normalize()
    return f, m


def test_stammaktie_und_datum():
    assert all(map(g.stammaktie, ["A", "AAPL", "GOOGL", "XYZW", "ABCDY"]))
    assert not any(map(g.stammaktie, ["ABCDW", "ABCDR", "ABCDU", "BRK.B", "BRK-B", "abc", "ABCDEF", "", None, "XYZ-P"]))
    erwartet = np.array(["2017-12-15", "2018-01-02"], "datetime64[ns]")
    for s in (pd.Series(["2017-12-15", "2018-01-02"]), pd.Series(["20171215", "20180102"]), pd.Series([dt.date(2017, 12, 15), dt.date(2018, 1, 2)]),
              pd.Series(pd.to_datetime(["2017-12-15", "2018-01-02"]).tz_localize("UTC"))):
        assert (g.datum(s) == erwartet).all()


def test_splits_werden_erkannt_und_nur_echte():
    T, n = 300, 5
    kurs = np.full((T, n), 100.0)
    aktien = np.full((T, n), 1e6)
    kurs[100:, 0] = 50.0            # 2:1, Aktienzahl verdoppelt sich 10 Tage später
    aktien[110:, 0] = 2.02e6
    kurs[100:, 1] = 50.0            # Absturz ohne neue Aktien
    kurs[100:, 2] = 1000.0          # 1:10 umgekehrt
    aktien[103:, 2] = 1e5
    kurs[100:, 3] = 135.0           # +35 %, kein übliches Verhältnis
    kurs[100:, 4] = 67.2            # 3:2
    aktien[150:, 4] = 1.5e6
    d = g.Daten(pd.bdate_range("2020-01-01", periods=T), kuerzel(n), kurs, aktien, aktien * kurs, pd.DatetimeIndex([]), np.zeros((0, n)), np.zeros((0, n)),
                np.full((T, n), np.nan), np.full((T, n), np.nan))
    r, info = g.renditen(d)
    assert abs(r[100, 0]) < 1e-12 and abs(r[100, 1] + .5) < 1e-12 and abs(r[100, 2]) < 1e-12 and abs(r[100, 3] - .35) < 1e-12 and abs(r[100, 4] - (67.2 * 1.5 / 100 - 1)) < 1e-12
    assert info["splits"] == 3 and info["vorwaerts"] == 2 and info["rueckwaerts"] == 1 and info["passt_ohne_aktien"] == 1 and info["spruenge"] == 5
    roh, _ = g.renditen(d, False)
    assert abs(roh[100, 0] + .5) < 1e-12 and np.isnan(roh[0]).all()


def test_nr29_von_hand():
    n = 20
    T = len(TAGE)
    kurs = np.full((T, n), 100.0)
    i10, i15 = TAGE.get_loc(pd.Timestamp("2018-01-10")), TAGE.get_loc(pd.Timestamp("2018-01-15"))
    kurs[i10:, 0] = 110.0
    kurs[i15:, 18] = 95.0
    st = stichtage()
    dtc = np.tile(np.arange(n, dtype=float), (len(st), 1))
    d = g.Daten(TAGE, kuerzel(n), kurs, np.full((T, n), 1e7), np.full((T, n), 1e9), st, dtc, dtc * 1e4, np.full((T, n), np.nan), np.full((T, n), np.nan))
    h = g.hilf(d)
    r, _ = g.renditen(d)
    df = g.monate29(d, h, np.cumsum(np.log1p(np.nan_to_num(r)), axis=0))
    jan = df.loc[pd.Period("2018-01", "M")]
    assert jan["stich"] == "2017-12-15" and jan["n_lang"] == 2 and jan["n_kurz"] == 2 and jan["n"] == 20
    assert abs(jan["brutto"] - .075) < 1e-12
    assert abs(jan["netto"] - (1.075 * .998 - 1 - .0025)) < 1e-12
    um = abs(.5 - .55 / 1.075) + abs(.5 - .5 / 1.075) + abs(.5 - .475 / 1.075) + abs(.5 - .5 / 1.075)
    assert abs(df.loc[pd.Period("2018-02", "M"), "umsatz"] - um) < 1e-12
    assert str(df.index[0]) == "2018-01" and str(df.index[-1]) == "2026-09" and len(df) == 105
    # Signal am 31.1.2018, Stichtag höchstens 17.1.: der 15.1.
    assert df.loc[pd.Period("2018-02", "M"), "stich"] == "2018-01-15"
    # Monatsgrenzen: Handel am ersten Handelstag nach dem Signal
    assert TAGE[int(jan["s"])] == pd.Timestamp("2018-01-01") and TAGE[int(jan["e"])] == pd.Timestamp("2018-02-01")


def test_halten_und_gang():
    T = 40
    Wt = np.zeros((T, 3))
    Wt[2, 0] = 1
    W = g.halten(Wt)
    assert W[2, 0] == 0 and W[3, 0] == 1 and W[22, 0] == 1 and W[23, 0] == 0
    r0 = np.zeros((T, 3))
    r0[3:25, 0] = .01
    x = g.gang(W, r0)
    assert x[3] == 0 and abs(x[4] - .01) < 1e-15 and abs(x[23] - .01) < 1e-15 and x[24] == 0 and abs(x.sum() - .2) < 1e-12
    voll = np.zeros((T, 3))
    voll[:, 1] = 1
    voll[::2, 1], voll[::2, 2] = 0, 1      # jeden zweiten Tag eine andere Aktie
    V = g.halten(voll)
    assert np.allclose(V[25:].sum(1), 1) and np.allclose(V[25:, 1], .5)
    u = g.umsatz(V)
    assert u[30] < 1e-12  # 10 und 10 Tranchen, gleich bleibend
    dep = g.depot30(V, np.zeros_like(V), r0)
    assert dep["kurz"].abs().max() == 0


@pytest.mark.parametrize("effekt", [.0015, 0.0])
def test_effekt_wird_gefunden_zufall_nicht(effekt):
    d = erfunden(effekt)
    ff_t, ff_m = faktoren_erfunden()
    e = g.auswerten(d, ff_t, ff_m)
    k29, k30 = e["kennzahlen"], e["leerfluss"]["kennzahlen"]
    if effekt:
        assert e["urteil"] == "haelt" and e["leerfluss"]["urteil"] == "haelt"
        assert k29["netto"]["t"] > 3 and k30["netto"]["t"] > 3
        z = k29["zehntel_pro_monat"]
        assert z[0] > z[4] > z[9] and k30["fuenftel_bp_tag"][0] > k30["fuenftel_bp_tag"][4]
        # Einbau: rund 0,9 · effekt · 21 im Monat vor Kosten
        assert abs(k29["vor_kosten"]["pro_monat"] - .0015 * 54 / 59 * 21) < .01
    else:
        assert e["urteil"] != "haelt" and e["leerfluss"]["urteil"] != "haelt"
        assert abs(k29["vor_kosten"]["t"]) < 3 and abs(k30["vor_kosten"]["t"]) < 3
    assert e["von"] == "2018-01" and e["bis"] == "2026-09" and e["leerfluss"]["von"] == "2018-10-01" and e["leerfluss"]["bis"] == "2026-10-21"
    assert k29["splits_in_den_depots"] == 0 and k29["aktien_je_monat"]["mittel"] == 60
    assert all("fehler" not in v for v in k29["ansicht"].values() if isinstance(v, dict)) and all("fehler" not in v for v in k30["ansicht"].values() if isinstance(v, dict))
    # Gebühr: 3 % im Jahr auf 100 % leer verkauft
    assert abs(k29["gebuehr_pro_monat"] - .0025) < 1e-12 and abs(k30["gebuehr_bp_tag"] - 3 / 2.52) < .01
    text = json.dumps(w.rund(e), ensure_ascii=False)
    assert len(text) < 60000


def parquet(df: pd.DataFrame) -> bytes:
    b = io.BytesIO()
    df.to_parquet(b, index=False)
    return b.getvalue()


def test_laden_aus_parquet(monkeypatch):
    d = erfunden(.0015, n=30)
    T, n = d.kurs.shape
    lang = pd.DataFrame({"date": np.repeat(TAGE.date, n), "close": d.kurs.ravel(), "shares": d.aktien.ravel(), "market_cap": d.wert.ravel(),
                         "shares_as_of": np.repeat(TAGE.date, n), "symbol": np.tile(d.sym, T)})
    muell = pd.DataFrame({"date": TAGE.date[:50].repeat(3), "close": 10.0, "shares": 1e9, "market_cap": 1e10, "shares_as_of": TAGE.date[:50].repeat(3),
                          "symbol": np.tile(["ABCDW", "BRK.B", "XYZ-P"], 50)})
    mc = pd.concat([lang, muell, lang.iloc[:5]])  # fünf doppelte Zeilen
    K = len(d.stich)
    si = pd.DataFrame({"settlement": np.repeat(d.stich.strftime("%Y-%m-%d"), n), "short_shares": d.leer.ravel(), "avg_daily_volume": 1e5,
                       "days_to_cover": d.dtc.ravel(), "symbol": np.tile(d.sym, K)})
    si = pd.concat([si, si.assign(symbol="OTCQX")])
    ok = np.isfinite(d.tv)
    t_, j_ = np.nonzero(ok)
    sv = pd.DataFrame({"date": TAGE[t_].strftime("%Y%m%d"), "short_volume": d.sv[t_, j_] / 2, "short_exempt_volume": 0.0, "total_volume": d.tv[t_, j_] / 2, "symbol": d.sym[j_]})
    sv = pd.concat([sv, sv])  # zwei Zeilen je Tag, werden addiert
    teile = {}
    for name, x in (("market_cap", mc), ("short_interest", si), ("short_volume", sv)):
        h = len(x) // 2
        teile[f"syncster_{name}_0000.parquet"], teile[f"syncster_{name}_0001.parquet"] = parquet(x.iloc[:h]), parquet(x.iloc[h:])
    monkeypatch.setattr(g, "TEILE", {"short_interest": 2, "market_cap": 2, "short_volume": 2})
    monkeypatch.setattr(w, "holen", lambda url, name, *a, **k: teile[name])
    neu, pr = g.laden()
    assert list(neu.sym) == list(d.sym) and len(neu.tage) == T and (neu.tage == TAGE).all()
    assert np.allclose(neu.kurs, d.kurs) and np.allclose(neu.wert, d.wert) and (neu.stich == d.stich).all()
    assert np.allclose(neu.dtc, d.dtc) and np.allclose(neu.sv[ok], d.sv[ok]) and np.isnan(neu.sv[~ok]).all()
    assert pr["kurse"]["doppelt"] == 5 and pr["kurse"]["stammaktien"] == n and pr["leerfluss_daten"]["doppelt"] == ok.sum()
    assert abs(pr["leerbestand"]["dtc_durch_leer_je_umsatz_median"] - 1) < 1e-9

    def french(name):
        f, m = faktoren_erfunden()
        x = f if "daily" in name else m
        x = x[["Mom"]] if "Momentum" in name else x.drop(columns="Mom").assign(RF=0.0)
        return {"Haupttabelle": x * 100, "Annual": pd.DataFrame({"a": [1.0]}, index=["2020"])}

    monkeypatch.setattr(w, "french", french)
    e = g.rechnen()
    assert e["urteil"] in ("haelt", "teils", "kippt") and e["leerfluss"]["urteil"] in ("haelt", "teils", "kippt")
    assert len(json.dumps(w.rund(e), ensure_ascii=False)) < 60000


def test_eintagesspitze_wird_gezaehlt_nicht_bereinigt():
    T = 10
    kurs = np.full((T, 2), 100.0)
    kurs[5, 0] = 1000.0
    d = g.Daten(pd.bdate_range("2020-01-01", periods=T), kuerzel(2), kurs, np.full((T, 2), 1e6), np.full((T, 2), 1e9), pd.DatetimeIndex([]), np.zeros((0, 2)), np.zeros((0, 2)),
                np.full((T, 2), np.nan), np.full((T, 2), np.nan))
    r, info = g.renditen(d)
    assert info["eintagesspitzen"] == 1 and abs(r[5, 0] - 9) < 1e-12 and abs(r[6, 0] + .9) < 1e-12 and info["splits"] == 0
