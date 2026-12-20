"""Nur Daten für die Gegenrechnung von Studie 18: Tageskerzen mit Umsatz für alle Mitglieder von S&P 500 und S&P 600 von Mitte 2018."""
from __future__ import annotations

import numpy as np
import pandas as pd

from lab import zone as z
from lab.studien import werkzeug as w
from lab.studien.zone import STICHTAG, firma, liste_gross, liste_klein, sec

AB = "2004-12-01"


# --- Kurse --------------------------------------------------------------------------------------------------------------

def kurse(ticker: str) -> pd.DataFrame:
    """Bereinigte Tageskerzen mit Umsatz. Der laufende Tag fehlt. Bleibt im Zwischenspeicher, kommt nie ins Repo."""
    p = w.ORT / f"chart_{ticker}.parquet"
    if not w.frisch(p, 6):
        import time

        import yfinance as yf

        for warten in (0, 10, 45):
            time.sleep(warten)
            try:
                d = yf.Ticker(ticker).history(start=AB, auto_adjust=True)
            except Exception as e:  # noqa: BLE001
                print(f"{ticker}: {str(e)[:100]}")
                continue
            if len(d):
                break
        else:
            d = pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"], index=pd.DatetimeIndex([], tz="UTC"), dtype=float)
        d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
        d = d[~d.index.duplicated(keep="last")][["Open", "High", "Low", "Close", "Volume"]]
        p.parent.mkdir(parents=True, exist_ok=True)
        d[d.index < pd.Timestamp.now("UTC").tz_localize(None).normalize()].to_parquet(p)
    return pd.read_parquet(p)


def laden() -> tuple[pd.DatetimeIndex, dict[str, pd.DataFrame], dict[str, str], dict]:
    """Alle Mitglieder von S&P 500 und S&P 600 von Mitte 2018, die Yahoo noch kennt."""
    boerse = {v["ticker"]: v for v in reversed(list(sec("https://www.sec.gov/files/company_tickers.json", "sec_company_tickers.json").values()))}
    (gross, g_info), (klein, k_info) = liste_gross(), liste_klein()
    kalender = w.yahoo("SPY").loc[AB:].index
    tafeln, seite, fehlt = {}, {}, {"gross": 0, "klein": 0}
    for gruppe, liste in (("gross", gross), ("klein", klein)):
        for t, (name, cik) in sorted(liste.items()):
            f = firma(t, name, cik, boerse)
            d = pd.DataFrame() if f["art"].startswith(("Ticker gehört", "nicht mehr", "ohne CIK")) else kurse(f["ticker"])
            if len(d):
                d = d[d.index.isin(kalender)]
                d = d[z.saeubern(*(d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close")))]
            if not len(d) or not d.index[0] < pd.Timestamp(STICHTAG) <= d.index[-1] or f["ticker"] in tafeln:
                fehlt[gruppe] += 1
                continue
            tafeln[f["ticker"]], seite[f["ticker"]] = d, gruppe
    return kalender, tafeln, seite, {"listen": {"gross": g_info, "klein": k_info}, "gelistet": {"gross": len(gross), "klein": len(klein)}, "fehlt": fehlt}
