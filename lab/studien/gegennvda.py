"""Datenprüfung zu Studie 14: Sind die Kurssprünge von NVDA im November 2026 echt? Und gibt es bei den anderen Aktien der Duelle einzelne unplausible Tage?"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

ZWANZIG = "LLY ATRC IBM RGTI PLTR SOUN LMT VVX AAPL ATEN NVDA POWI CRWD RPD GEV PLPC ROK KAI COST COCO".split()
VERGLEICH = "SPY QQQ SMH SOXX XLK AMD AVGO TSM MU MSFT NVDL NVDU NVDX NVDD NVDQ NVD.DE NVDA.TO NVDA.NE NVDA.MX".split()
VON, BIS = "2026-11-12", "2026-12-02"


def lade(t: str, **k) -> pd.DataFrame:
    import yfinance as yf

    for warten in (0, 6, 20):
        time.sleep(warten)
        try:
            d = yf.Ticker(t).history(**k)
        except Exception as e:  # noqa: BLE001
            print(t, str(e)[:100])
            continue
        if len(d):
            return d
    return pd.DataFrame()


def tageskurse(t: str, bereinigt: bool) -> pd.DataFrame:
    d = lade(t, start="2025-10-01", auto_adjust=bereinigt, actions=True)
    if len(d):
        d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
    return d


def stunden(t: str) -> pd.DataFrame:
    """Tageskerzen aus Stundenkerzen gebaut, eine zweite Sicht auf denselben Handel."""
    d = lade(t, period="720d", interval="1h", auto_adjust=False, prepost=False)
    if not len(d):
        return d
    g = d.groupby(pd.DatetimeIndex(d.index.tz_convert("America/New_York").tz_localize(None)).normalize())
    return pd.DataFrame({"Open": g.Open.first(), "High": g.High.max(), "Low": g.Low.min(), "Close": g.Close.last(), "Volume": g.Volume.sum(), "n": g.size()})


pro = lambda x: None if not np.isfinite(x) else round(float(x) * 100, 2)


def rechnen() -> dict:
    aus: dict = {"urteil": "datenpruefung", "vergleich": {}, "nvda": {}, "andere": {}}
    for t in VERGLEICH:
        d = tageskurse(t, False)
        if len(d):
            r = np.log(d.Close).diff().loc[VON:BIS]
            aus["vergleich"][t] = {str(i.date())[5:]: pro(x) for i, x in r.items()}
    for t in ZWANZIG:
        b, r, st = tageskurse(t, True), tageskurse(t, False), stunden(t)
        if not len(b) or not len(r):
            aus["andere"][t] = "keine Daten"
            continue
        rb, rr = np.log(b.Close).diff(), np.log(r.Close).diff()
        splits = {str(i.date()): float(x) for i, x in r["Stock Splits"].items() if x} if "Stock Splits" in r else {}
        divid = {str(i.date()): round(float(x / r.Close[i] * 100), 3) for i, x in r["Dividends"].items() if x} if "Dividends" in r else {}
        ab = r.index[-250]
        auff = {}
        if len(st):
            g = st.reindex(r.index)
            for k in ("Open", "High", "Low", "Close"):
                q = np.log(r[k] / g[k]).loc[ab:]
                weg = q[q.abs() > .015]
                if len(weg):
                    auff[k] = {str(i.date()): pro(x) for i, x in weg.items()}
        um = r.Volume / r.Volume.rolling(20).median().shift()
        sd = rr.rolling(60).std().shift()
        gross = rr.loc[ab:].abs().sort_values(ascending=False).index[:6]
        zurueck = [str(i.date()) for k, i in enumerate(r.index[:-1]) if i >= ab and abs(rr.iloc[k]) > 4 * sd.iloc[k] and abs(rr.iloc[k + 1]) > 3 * sd.iloc[k] and rr.iloc[k] * rr.iloc[k + 1] < 0]
        kerze = (r.High < r[["Open", "Close"]].max(axis=1) * .999) | (r.Low > r[["Open", "Close"]].min(axis=1) * 1.001) | (r[["Open", "High", "Low", "Close"]] <= 0).any(axis=1)
        sprung = (rb - rr).loc[ab:]
        aus["andere" if t != "NVDA" else "nvda"][t] = {
            "splits": splits, "dividenden_prozent": divid, "kaputte_kerzen": [str(i.date()) for i in r.index[kerze & (r.index >= ab)]],
            "groesste_tage": {str(i.date()): {"r": pro(rr[i]), "x_schwankung": round(float(abs(rr[i]) / sd[i]), 1), "umsatz_x": round(float(um[i]), 2), "spanne": pro(np.log(r.High[i] / r.Low[i])), "nacht": pro(np.log(r.Open[i] / r.Close.shift()[i]))} for i in gross},
            "hin_und_zurueck": zurueck, "tag_gegen_stunden": auff, "bereinigt_minus_roh": {str(i.date()): pro(x) for i, x in sprung[sprung.abs() > .002].items()}, "stundentage": int(len(st)), "fehlende_tage": int(len(st.loc[ab:].index.difference(r.index))) if len(st) else None}
        if t == "NVDA":
            f = r.loc[VON:BIS]
            vor = r.Close.shift()
            aus["nvda"]["tage"] = {str(i.date())[5:]: {"roh": pro(rr[i]), "ber": pro(rb[i]), "nacht": pro(np.log(r.Open[i] / vor[i])), "hoch_zu_vortag": pro(np.log(r.High[i] / vor[i])), "tief_zu_vortag": pro(np.log(r.Low[i] / vor[i])), "umsatz_x": round(float(um[i]), 2),
                                                  **({"stunden_o_h_l_c": [pro(np.log(st[k][i] / r[k][i])) for k in ("Open", "High", "Low", "Close")], "stunden_r": pro(np.log(st.Close[i] / st.Close.shift()[i])), "kerzen": int(st.n[i])} if len(st) and i in st.index else {})} for i in f.index}
            m5 = lade("NVDA", start="2026-11-18", end="2026-11-26", interval="5m", auto_adjust=False, prepost=True)
            if len(m5):
                z = m5.index.tz_convert("America/New_York")
                basis = float(r.Close.loc["2026-11-18"])
                h = m5.Close.groupby([z.strftime("%m-%d"), z.hour]).last()
                aus["nvda"]["verlauf_5min_gegen_18_11"] = {f"{a} {b:02d}h": pro(np.log(x / basis)) for (a, b), x in h.items()}
    return aus
