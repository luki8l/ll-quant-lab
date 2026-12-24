"""Gegenrechnung Nr. 47 und 48, gemeinsamer Kern: eigene Lader mit Umsatz und Lehrbuch-Indikatoren. Ohne Blick in den Code der Studien geschrieben."""
from __future__ import annotations

import io
import re

import numpy as np
import pandas as pd

from . import werkzeug as w
from .schlussdruck import MINUTEN


# --- Laden ------------------------------------------------------------------------------------------------------------

def tageskurse(sym: str) -> pd.DataFrame:
    """Bereinigte Tageskurse mit Umsatz, Spalten o h l c v. Der laufende Tag fehlt."""
    p = w.ORT / f"gegen47_{re.sub('[^A-Za-z0-9-]', '_', sym)}.csv"
    if not w.frisch(p, .75):
        import time

        import yfinance as yf

        d = pd.DataFrame()
        for warten in (0, 8, 30):
            time.sleep(warten)
            try:
                d = yf.Ticker(sym).history(start="1980-01-01", auto_adjust=True)
            except Exception as e:  # noqa: BLE001
                print(sym, str(e)[:100])
            if len(d):
                break
        if not len(d):
            raise RuntimeError(f"{sym}: Yahoo liefert nichts")
        d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
        d = d[~d.index.duplicated(keep="last")][["Open", "High", "Low", "Close", "Volume"]].dropna()
        d.columns = list("ohlcv")
        d = d[d.index < pd.Timestamp.now("UTC").tz_localize(None).normalize()]
        p.parent.mkdir(parents=True, exist_ok=True)
        d.rename_axis("tag").to_csv(p)
    return pd.read_csv(p, parse_dates=["tag"], index_col="tag")


def minutenkurse(sym: str) -> pd.DataFrame:
    """Minutenkerzen 9:30 bis 15:59 New Yorker Zeit mit Umsatz. Spalten tag, m, o, h, l, c, v."""
    roh = w.holen(f"{MINUTEN}/{sym[0]}/{sym}.parquet", f"minuten_{sym}.parquet", tage=60)
    d = pd.read_parquet(io.BytesIO(roh), columns=["ts", "open", "high", "low", "close", "volume"])
    t = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
    d["tag"], d["m"] = t.dt.tz_localize(None).dt.normalize(), t.dt.hour * 60 + t.dt.minute
    d = d.rename(columns={"open": "o", "high": "h", "low": "l", "close": "c", "volume": "v"}).drop(columns="ts")
    return d.sort_values(["tag", "m"]).reset_index(drop=True)


# --- Glättungen -------------------------------------------------------------------------------------------------------

def sma(x: pd.Series, n: int) -> pd.Series:
    return x.rolling(n, min_periods=n).mean()


def ema(x: pd.Series, n: int) -> pd.Series:
    """Exponentielles Mittel, Faktor 2/(n+1), Start mit dem einfachen Mittel der ersten n Werte."""
    return _rekursiv(x, n, 2 / (n + 1))


def wilder(x: pd.Series, n: int) -> pd.Series:
    """Wilder-Glättung, Faktor 1/n, Start mit dem einfachen Mittel der ersten n Werte."""
    return _rekursiv(x, n, 1 / n)


def _rekursiv(x: pd.Series, n: int, a: float) -> pd.Series:
    z, aus = x.to_numpy(float), np.full(len(x), np.nan)
    gut = np.flatnonzero(~np.isnan(z))
    if len(gut) < n:
        return pd.Series(aus, x.index)
    s = gut[0] + n - 1
    aus[s] = z[gut[0]:s + 1].mean()
    for i in range(s + 1, len(z)):
        aus[i] = aus[i - 1] + a * (z[i] - aus[i - 1])
    return pd.Series(aus, x.index)


# --- Indikatoren ------------------------------------------------------------------------------------------------------

def spanne(d: pd.DataFrame) -> pd.Series:
    """True Range, am ersten Tag leer."""
    v = d.c.shift()
    return pd.concat([d.h - d.l, (d.h - v).abs(), (d.l - v).abs()], axis=1).max(axis=1).where(v.notna())


def atr(d: pd.DataFrame, n: int = 14) -> pd.Series:
    return wilder(spanne(d), n)


def rsi(c: pd.Series, n: int = 14) -> pd.Series:
    x = c.diff()
    auf, ab = wilder(x.clip(lower=0), n), wilder((-x).clip(lower=0), n)
    return (100 * auf / (auf + ab)).where(auf + ab > 0, 50.0).where(auf.notna())


def dmi(d: pd.DataFrame, n: int = 14) -> tuple[pd.Series, pd.Series, pd.Series]:
    """+DI, -DI und ADX nach Wilder."""
    hoch, tief = d.h.diff(), -d.l.diff()
    p = hoch.where((hoch > tief) & (hoch > 0), 0.0).where(hoch.notna())
    m = tief.where((tief > hoch) & (tief > 0), 0.0).where(tief.notna())
    a = atr(d, n)
    pi, mi = 100 * wilder(p, n) / a, 100 * wilder(m, n) / a
    return pi, mi, wilder(100 * (pi - mi).abs() / (pi + mi), n)


def macd(c: pd.Series, kurz: int = 12, lang: int = 26, signal: int = 9) -> tuple[pd.Series, pd.Series]:
    x = ema(c, kurz) - ema(c, lang)
    return x, ema(x, signal)


def bollinger(c: pd.Series, n: int = 20, k: float = 2) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Unteres Band, Mitte, oberes Band, Standardabweichung der Grundgesamtheit wie bei Bollinger."""
    m, s = sma(c, n), c.rolling(n, min_periods=n).std(ddof=0)
    return m - k * s, m, m + k * s


def stochastik(d: pd.DataFrame, n: int = 14, glatt: int = 3, signal: int = 3) -> tuple[pd.Series, pd.Series]:
    """Langsame Stochastik: %K geglättet und %D."""
    lo, hi = d.l.rolling(n).min(), d.h.rolling(n).max()
    k = sma(100 * (d.c - lo) / (hi - lo).where(hi > lo), glatt)
    return k, sma(k, signal)


def williams(d: pd.DataFrame, n: int = 14) -> pd.Series:
    lo, hi = d.l.rolling(n).min(), d.h.rolling(n).max()
    return -100 * (hi - d.c) / (hi - lo).where(hi > lo)


def cci(d: pd.DataFrame, n: int = 20) -> pd.Series:
    x = (d.h + d.l + d.c) / 3
    mad = x.rolling(n).apply(lambda z: np.abs(z - z.mean()).mean(), raw=True)
    return (x - sma(x, n)) / (.015 * mad.where(mad > 0))


def mfi(d: pd.DataFrame, n: int = 14) -> pd.Series:
    x = (d.h + d.l + d.c) / 3
    f, r = x * d.v, x.diff()
    auf, ab = f.where(r > 0, 0.0).where(r.notna()).rolling(n).sum(), f.where(r < 0, 0.0).where(r.notna()).rolling(n).sum()
    return (100 * auf / (auf + ab)).where(auf + ab > 0)


def cmf(d: pd.DataFrame, n: int = 20) -> pd.Series:
    lage = ((2 * d.c - d.h - d.l) / (d.h - d.l).where(d.h > d.l)).fillna(0.0)
    return (lage * d.v).rolling(n).sum() / d.v.rolling(n).sum().replace(0, np.nan)


def obv(d: pd.DataFrame) -> pd.Series:
    return (np.sign(d.c.diff()).fillna(0) * d.v).cumsum()


def aroon(d: pd.DataFrame, n: int = 25) -> tuple[pd.Series, pd.Series]:
    """Aroon auf und ab. Bei Gleichstand zählt der jüngste Tag."""
    auf = d.h.rolling(n + 1).apply(lambda z: 100 * (n - z[::-1].argmax()) / n, raw=True)
    ab = d.l.rolling(n + 1).apply(lambda z: 100 * (n - z[::-1].argmin()) / n, raw=True)
    return auf, ab


def ichimoku(d: pd.DataFrame, a: int = 9, b: int = 26, c: int = 52, versatz: int = 26) -> dict[str, pd.Series]:
    """Tenkan, Kijun und die Wolke, die heute gilt: vor `versatz` Tagen gerechnet und nach vorn geschoben."""
    mitte = lambda n: (d.h.rolling(n).max() + d.l.rolling(n).min()) / 2
    t, k = mitte(a), mitte(b)
    return {"tenkan": t, "kijun": k, "a": ((t + k) / 2).shift(versatz), "b": mitte(c).shift(versatz)}


def supertrend(d: pd.DataFrame, n: int = 10, k: float = 3) -> tuple[pd.Series, pd.Series]:
    """Richtung (+1 auf, -1 ab) und die gerade gültige Linie, Bänder nachgezogen."""
    a, mitte = atr(d, n).to_numpy(), ((d.h + d.l) / 2).to_numpy()
    c, aus, linie = d.c.to_numpy(), np.full(len(d), np.nan), np.full(len(d), np.nan)
    start = np.flatnonzero(~np.isnan(a))
    if len(start):
        s = start[0]
        oben, unten, r = mitte[s] + k * a[s], mitte[s] - k * a[s], 1.0 if c[s] > mitte[s] else -1.0
        aus[s], linie[s] = r, unten if r > 0 else oben
        for i in range(s + 1, len(c)):
            o, u = mitte[i] + k * a[i], mitte[i] - k * a[i]
            oben, unten = o if o < oben or c[i - 1] > oben else oben, u if u > unten or c[i - 1] < unten else unten
            r = (-1.0 if c[i] < unten else 1.0) if r > 0 else (1.0 if c[i] > oben else -1.0)
            aus[i], linie[i] = r, unten if r > 0 else oben
    return pd.Series(aus, d.index), pd.Series(linie, d.index)


def parabolic(d: pd.DataFrame, schritt: float = .02, grenze: float = .2) -> tuple[pd.Series, pd.Series]:
    """Parabolic SAR nach Wilder: Stoppkurs des Tages und Richtung am Tagesende (+1 long, -1 short)."""
    h, l, n = d.h.to_numpy(), d.l.to_numpy(), len(d)
    stopp, r = np.full(n, np.nan), np.full(n, np.nan)
    if n < 3:
        return pd.Series(stopp, d.index), pd.Series(r, d.index)
    lang = d.c.iloc[1] >= d.c.iloc[0]
    ep, sar, af = (max(h[0], h[1]), min(l[0], l[1]), schritt) if lang else (min(l[0], l[1]), max(h[0], h[1]), schritt)
    stopp[1], r[1] = sar, 1 if lang else -1
    for i in range(2, n):
        sar += af * (ep - sar)
        sar = min(sar, l[i - 1], l[i - 2]) if lang else max(sar, h[i - 1], h[i - 2])
        if (lang and l[i] < sar) or (not lang and h[i] > sar):
            lang, af = not lang, schritt
            sar, ep = (min(ep, l[i]), h[i]) if lang else (max(ep, h[i]), l[i])  # Umkehr: bisheriges Extrem samt heute
        elif lang and h[i] > ep:
            ep, af = h[i], min(af + schritt, grenze)
        elif not lang and l[i] < ep:
            ep, af = l[i], min(af + schritt, grenze)
        stopp[i], r[i] = sar, 1 if lang else -1
    return pd.Series(stopp, d.index), pd.Series(r, d.index)


def heikin(d: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Heikin-Ashi: Eröffnung und Schluss der geglätteten Kerze."""
    hc = ((d.o + d.h + d.l + d.c) / 4).to_numpy()
    ho = np.empty(len(d))
    ho[0] = (d.o.iloc[0] + d.c.iloc[0]) / 2
    for i in range(1, len(d)):
        ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    return pd.Series(ho, d.index), pd.Series(hc, d.index)


def trix(c: pd.Series, n: int = 15) -> pd.Series:
    return 100 * ema(ema(ema(c, n), n), n).pct_change(fill_method=None)


def ultimate(d: pd.DataFrame, a: int = 7, b: int = 14, c: int = 28) -> pd.Series:
    v = d.c.shift()
    tief, hoch = np.minimum(d.l, v), np.maximum(d.h, v)
    bp, tr = d.c - tief, hoch - tief
    x = [bp.rolling(n).sum() / tr.rolling(n).sum().replace(0, np.nan) for n in (a, b, c)]
    return 100 * (4 * x[0] + 2 * x[1] + x[2]) / 7


def stochrsi(c: pd.Series, n: int = 14) -> pd.Series:
    r = rsi(c, n)
    lo, hi = r.rolling(n).min(), r.rolling(n).max()
    return 100 * (r - lo) / (hi - lo).where(hi > lo)


# --- Statistik --------------------------------------------------------------------------------------------------------

def nw(x, lags: int) -> tuple[float, float]:
    """Mittel und t-Wert mit Newey-West-Fehler (Bartlett-Gewichte)."""
    x = pd.Series(np.asarray(x, float)).dropna().to_numpy()
    n = len(x)
    if n < 20 or x.std() == 0:
        return (float(x.mean()) if n else float("nan")), float("nan")
    e = x - x.mean()
    s = (e**2).sum()
    for j in range(1, min(lags, n - 1) + 1):
        s += 2 * (1 - j / (lags + 1)) * (e[j:] * e[:-j]).sum()
    return float(x.mean()), float(x.mean() * n / np.sqrt(s)) if s > 0 else float("nan")
