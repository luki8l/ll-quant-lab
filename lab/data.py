"""Kurse laden und auf saubere Kalender bringen. Quelle: Yahoo Finance (dividendenbereinigt)."""
from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
ETFS = ["SPY", "EFA", "VWO", "VNQ", "DBC", "GLD", "IEF", "TLT", "LQD", "TIP", "BIL", "SHY"]
SECTORS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
COUNTRIES = ["EWA", "EWC", "EWG", "EWH", "EWI", "EWJ", "EWK", "EWL", "EWN", "EWP", "EWQ", "EWS", "EWT", "EWU", "EWW", "EWY", "EWZ"]
COINS = ["BTC-USD", "ETH-USD"]
YIELDS = ["^TNX", "^IRX"]  # zehnjährige und dreimonatige US-Zinsen
TEN = ["SPY", "EFA", "VWO", "VNQ", "DBC", "GLD", "IEF", "TLT", "LQD", "TIP"]
NAMES = {"SPY": "US-Aktien", "EFA": "Industrieländer", "VWO": "Schwellenländer", "VNQ": "Immobilien", "DBC": "Rohstoffe", "GLD": "Gold", "IEF": "US-Staatsanleihen", "TLT": "Lange US-Staatsanleihen",
         "LQD": "Firmenanleihen", "TIP": "Inflationsanleihen", "BTC-USD": "Bitcoin", "ETH-USD": "Ether", "CASH": "Cash", "ACWI": "Weltaktien",
         "XLB": "Rohstofffirmen", "XLE": "Energie", "XLF": "Finanz", "XLI": "Industrie", "XLK": "Technologie", "XLP": "Basiskonsum", "XLU": "Versorger", "XLV": "Gesundheit", "XLY": "Konsum",
         "EWA": "Australien", "EWC": "Kanada", "EWG": "Deutschland", "EWH": "Hongkong", "EWI": "Italien", "EWJ": "Japan", "EWK": "Belgien", "EWL": "Schweiz", "EWN": "Niederlande", "EWP": "Spanien", "EWQ": "Frankreich", "EWS": "Singapur", "EWT": "Taiwan", "EWU": "Großbritannien", "EWW": "Mexiko", "EWY": "Südkorea", "EWZ": "Brasilien"}


def download(tickers: list[str] | None = None) -> None:
    """Lädt alles neu. Bricht ab, wenn etwas fehlt oder veraltet ist: lieber kein Lauf als ein falscher."""
    import yfinance as yf

    CACHE.mkdir(parents=True, exist_ok=True)
    today = pd.Timestamp(datetime.now(timezone.utc).date())
    for t in tickers or ETFS + ["ACWI"] + SECTORS + COUNTRIES + COINS + YIELDS:
        for wait in (0, 10, 30):  # Yahoo drosselt Server manchmal
            time.sleep(wait)
            try:
                df = yf.Ticker(t).history(start="1993-01-01", auto_adjust=True)
            except Exception as e:  # noqa: BLE001
                print(f"{t}: {e}")
                continue
            if len(df):
                break
        else:
            raise RuntimeError(f"{t}: Yahoo liefert keine Daten")
        s = df["Close"].dropna()
        s.index = pd.DatetimeIndex(s.index.tz_localize(None)).normalize()
        s = s[~s.index.duplicated(keep="last")]
        s = s[s.index < today]  # angefangene Tageskerze nie verwenden
        if len(s) < 1000 or (today - s.index[-1]).days > 6:
            raise RuntimeError(f"{t}: Daten unvollständig ({len(s)} Kurse, zuletzt {s.index[-1] if len(s) else 'nie'})")
        s.rename("Close").rename_axis("Date").to_csv(CACHE / f"{t.replace('^', '_')}.csv")


def _read(t: str) -> pd.Series:
    return pd.read_csv(CACHE / f"{t}.csv", parse_dates=["Date"], index_col="Date")["Close"].rename(t)


def cash_index(idx: pd.DatetimeIndex) -> pd.Series:
    bil, shy = _read("BIL").reindex(idx).ffill().pct_change(), _read("SHY").reindex(idx).ffill().pct_change()
    return (1 + bil.fillna(shy).fillna(0)).cumprod().rename("CASH")


def etf_prices(tickers: list[str]) -> pd.DataFrame:
    """Handelstage der US-Börse, ab dem Tag, an dem alle Ticker Kurse haben."""
    idx = _read("SPY").index
    px = pd.concat([_read(t).reindex(idx).ffill() for t in tickers], axis=1).dropna()
    return px.join(cash_index(idx))


def coin_prices() -> pd.DataFrame:
    """Sieben-Tage-Kalender. ETH ist vor seinem ersten Kurs leer."""
    btc = _read("BTC-USD")
    idx = pd.date_range(btc.index[0], btc.index[-1], freq="D")
    px = pd.concat([btc.reindex(idx).ffill(), _read("ETH-USD").reindex(idx).ffill()], axis=1)
    return px.join(cash_index(idx))


def raw(t: str) -> pd.Series:
    """Eine einzelne Reihe ohne Auffüllen, auch Zinsen."""
    return _read(t.replace("^", "_")).rename(t)


def panel(tickers: list[str], start: str = "2004-01-01") -> pd.DataFrame:
    """Wie etf_prices, aber Anlagen dürfen später dazukommen und sind vorher leer."""
    idx = _read("SPY").index
    px = pd.concat([_read(t).reindex(idx).ffill() for t in tickers], axis=1)
    return px.join(cash_index(idx))[start:]
