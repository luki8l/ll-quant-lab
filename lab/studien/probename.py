"""Hilfslauf: Wem gehört der Ticker heute? Nur Namen. Wird vor main entfernt."""
from concurrent.futures import ThreadPoolExecutor

import yfinance as yf

from . import steuerfonds as s


def name(t):
    try:
        k = yf.Ticker(t)
        k.history(period="5d")
        m = k.history_metadata
        return t, [m.get("longName") or m.get("shortName"), m.get("instrumentType"), str(m.get("firstTradeDate"))]
    except Exception as e:  # noqa: BLE001
        return t, None


def rechnen() -> dict:
    da = [t for t in s.MUNI + s.REST if (s.w.ORT / f"cef_{t}.csv").exists()]
    return {"urteil": "kippt", "namen": dict(ThreadPoolExecutor(6).map(name, da))}
