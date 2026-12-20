"""Studie 28: Zahlt die Zinsdifferenz bei Währungen noch? Regeln: REGELN.md, Nr. 28."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w
from lab.studien.rueckprall import nw

WAEHRUNGEN = ["EUR", "JPY", "GBP", "CHF", "AUD", "NZD", "CAD", "NOK", "SEK"]
BIS_CODE = {"USD": "US", "EUR": "XM", "JPY": "JP", "GBP": "GB", "CHF": "CH", "AUD": "AU", "NZD": "NZ", "CAD": "CA", "NOK": "NO", "SEK": "SE"}
OECD_CODE = {"USD": "USA", "EUR": "EA20", "JPY": "JPN", "GBP": "GBR", "CHF": "CHE", "AUD": "AUS", "NZD": "NZL", "CAD": "CAN", "NOK": "NOR", "SEK": "SWE"}
VON, HALB, BIS, PAPER_BIS = "2013-09-01", "2020-05-01", "2026-11-30", "2013-08-31"
HANDEL, ROLLE = 3e-4, 1e-4
SCHLIMM = ["2008-10", "2015-01", "2020-03", "2024-07", "2024-08"]
EZB = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD+JPY+GBP+CHF+AUD+NZD+CAD+NOK+SEK.EUR.SP00.A?format=csvdata"
BISZ = "https://stats.bis.org/api/v1/data/WS_CBPOL/D." + "+".join(BIS_CODE.values()) + "/all?startPeriod=1998-01-01&format=csv"
OECD = "https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/" + "+".join(OECD_CODE.values()) + ".M.IR3TIB......?startPeriod=1998-01&format=csvfile"


def kurse() -> pd.DataFrame:
    """Dollar je Einheit der Währung, je EZB-Fixing. USD selbst ist 1."""
    d = pd.read_csv(io.BytesIO(w.holen(EZB, "ezb_wechselkurse.csv", tage=2)), usecols=["CURRENCY", "TIME_PERIOD", "OBS_VALUE"])
    x = d.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE").astype(float)
    x.index = pd.to_datetime(x.index)
    aus = pd.DataFrame({c: x["USD"] / x[c] for c in WAEHRUNGEN if c != "EUR"}, x.index)
    aus["EUR"], aus["USD"] = x["USD"], 1.0
    return aus.dropna()


def leitzinsen() -> pd.DataFrame:
    d = pd.read_csv(io.BytesIO(w.holen(BISZ, "bis_leitzinsen.csv", tage=2)), usecols=["REF_AREA", "TIME_PERIOD", "OBS_VALUE"])
    x = d.pivot(index="TIME_PERIOD", columns="REF_AREA", values="OBS_VALUE").astype(float)
    x.index = pd.to_datetime(x.index)
    return x.rename(columns={v: k for k, v in BIS_CODE.items()}).sort_index().ffill() / 100


def geldmarkt3m() -> pd.DataFrame:
    """Monatsmittel der Dreimonatszinsen (OECD), in Anteilen."""
    d = pd.read_csv(io.BytesIO(w.holen(OECD, "oecd_3m.csv", tage=7)), usecols=["REF_AREA", "TIME_PERIOD", "OBS_VALUE"])
    x = d.pivot(index="TIME_PERIOD", columns="REF_AREA", values="OBS_VALUE").astype(float)
    x.index = pd.PeriodIndex(x.index, freq="M")
    return x.rename(columns={v: k for k, v in OECD_CODE.items()}) / 100


def stichtage(tage: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(pd.Series(tage, tage).groupby(tage.to_period("M")).max().to_numpy())


def gewichte(z: pd.Series, art: str = "eq") -> pd.Series:
    """z: Zinsen der zehn Währungen an einem Stichtag. eq: gegen den Dollar je 1/9. ohne_dollar: vier höchste gegen vier tiefste ohne Dollar. drei: drei gegen drei aus allen zehn."""
    z = z.dropna()
    w_ = pd.Series(0.0, index=WAEHRUNGEN + ["USD"])
    if art == "eq":
        for c in WAEHRUNGEN:
            if c in z and "USD" in z:
                w_[c] = np.sign(round(z[c] - z["USD"], 8)) / 9
        return w_
    r = z.drop("USD") if art == "ohne_dollar" else z
    k = 4 if art == "ohne_dollar" else 3
    o = sorted(r.index, key=lambda c: (-r[c], c))
    w_[o[:k]] += 1 / (2 * k)
    w_[o[-k:]] -= 1 / (2 * k)
    return w_


def monate(S: pd.DataFrame, Z: pd.DataFrame, art: str = "eq", handel: float = HANDEL, rolle: float = ROLLE) -> pd.DataFrame:
    """Je Monat: Gewinn vor und nach Kosten. Zins vom Vortag des Stichtags, Termingeschäft hält die Zinsdifferenz fest."""
    t = stichtage(S.index)
    zv = Z.reindex(S.index.union(Z.index)).ffill().shift(1).reindex(S.index)
    zeilen, alt = [], pd.Series(0.0, index=WAEHRUNGEN + ["USD"])
    for a, b in zip(t[:-1], t[1:]):
        z = zv.loc[a]
        if z.isna().any():
            continue
        g = gewichte(z, art)
        tage = (b - a).days
        ex = S.loc[b] / S.loc[a] - 1 + (z - z["USD"]) * tage / 365
        brutto = float((g * ex).sum())
        kosten = float((g - alt).abs().sum() * handel + g.abs().sum() * rolle)
        zeilen.append((b, brutto, brutto - kosten, float((g < 0).sum()), float((g > 0).sum())))
        alt = g
    return pd.DataFrame(zeilen, columns=["monat", "brutto", "netto", "kurz", "lang"]).set_index("monat")


def kenn(g: pd.Series) -> dict:
    b, t = nw(g.to_numpy(), lags=3)
    k = (1 + g).cumprod()
    return {"pro_jahr": float(g.mean() * 12), "schwankung": float(g.std() * 12**.5), "sharpe": float(g.mean() / g.std() * 12**.5) if g.std() > 0 else float("nan"), "t": float(t[0]), "verlust": float((k / k.cummax() - 1).min()), "monate": int(len(g))}


def auswerten(S: pd.DataFrame, Z: pd.DataFrame, spy: pd.Series | None = None, mix: pd.DataFrame | None = None, Z3: pd.DataFrame | None = None) -> dict:
    m = monate(S, Z)
    p = m.loc[VON:BIS, "netto"]
    h = kenn(p)
    haelften = [float(p.loc[:HALB].iloc[:-1].mean() * 12), float(p.loc[HALB:].mean() * 12)]
    if spy is not None:
        x = spy.reindex(p.index)
        b, t = nw(p.to_numpy(), x.to_numpy(), lags=3)
        alpha, t_alpha, beta = float(b[0] * 12), float(t[0]), float(b[1])
    else:
        alpha, t_alpha, beta = float(p.mean() * 12), h["t"], 0.0
    kriterien = [
        {"text": "Monatsgewinn nach Kosten, t-Wert", "wert": h["t"], "grenze": 3, "erfuellt": bool(h["pro_jahr"] > 0 and h["t"] >= 3)},
        {"text": "Plus in beiden Hälften, schwächere Hälfte pro Jahr", "wert": min(haelften), "grenze": 0, "erfuellt": bool(min(haelften) > 0)},
        {"text": "Alpha gegen den S&P 500 pro Jahr", "wert": alpha, "grenze": 0, "erfuellt": bool(alpha > 0)},
    ]
    urteil = "haelt" if all(k["erfuellt"] for k in kriterien) else "teils" if h["pro_jahr"] > 0 and h["t"] >= 2 else "kippt"
    var = {a: monate(S, Z, a) for a in ("ohne_dollar", "drei")}
    k = {"haupt": h, "haelften": haelften, "alpha": alpha, "t_alpha": t_alpha, "beta": beta, "vor_kosten": kenn(m.loc[VON:BIS, "brutto"]),
         "paperzeit": kenn(m.loc[:PAPER_BIS, "brutto"]), "paperzeit_netto": kenn(m.loc[:PAPER_BIS, "netto"]), "doppelte_kosten": kenn(monate(S, Z, handel=2 * HANDEL, rolle=2 * ROLLE).loc[VON:BIS, "netto"]),
         "varianten": {a: {"pruefung": kenn(x.loc[VON:BIS, "netto"]), "paperzeit": kenn(x.loc[:PAPER_BIS, "brutto"])} for a, x in var.items()},
         "jahre": {str(j): float((1 + x).prod() - 1) for j, x in m["netto"].groupby(m.index.year)},
         "schlimm": {s: float(m.loc[s, "netto"].iloc[0]) for s in SCHLIMM if s in m.index.strftime("%Y-%m")},
         "dollar_oben": float((m.loc[VON:BIS, "kurz"] >= 7).mean()), "kurz_schnitt": float(m.loc[VON:BIS, "kurz"].mean()), "start": str(m.index[0].date())}
    if Z3 is not None:
        z3 = Z3.copy()
        z3.index = (z3.index + 1).to_timestamp(how="start")  # Monatsmittel erst ab dem Folgemonat bekannt
        z3 = z3.reindex(Z.index, method="ffill", limit=40).reindex(columns=Z.columns).combine_first(Z)
        k["geldmarkt"] = kenn(monate(S, z3).loc[VON:BIS, "netto"])
    if mix is not None:
        x = mix.reindex(p.index).dropna()
        base = .6 * x["SPY"] + .4 * x["IEF"]
        q = p.reindex(x.index)
        k["depot"] = {"ohne": kenn(base), "mit": kenn(base + .1 * q), "korrelation": float(q.corr(base))}
    kurve = (1 + m["netto"]).cumprod() * 100
    return {"urteil": urteil, "von": VON, "bis": BIS, "kriterien": kriterien, "kennzahlen": k,
            "bild": {"start": m.index[0].strftime("%Y-%m"), "kurve": [round(float(v), 2) for v in kurve], "ohne_dollar": [round(float(v), 2) for v in (1 + var["ohne_dollar"]["netto"]).cumprod() * 100], "kurz": m["kurz"].astype(int).tolist()}}


def rechnen() -> dict:
    S, Z = kurse(), leitzinsen()
    print("Kurse", S.index[0].date(), S.index[-1].date(), "Zinsen", Z.index[0].date(), Z.index[-1].date(), Z.iloc[-1].round(4).to_dict(), flush=True)
    r = w.yahoo("SPY")["Close"]
    t = stichtage(S.index)
    monat = lambda s: s.reindex(s.index.union(t)).ffill().reindex(t).pct_change()
    c = w.geldmarkt(r.index).cumsum()
    rf = c.reindex(c.index.union(t)).ffill().reindex(t).diff()
    spy = monat(r) - rf
    mix = pd.DataFrame({"SPY": monat(r) - rf, "IEF": monat(w.yahoo("IEF")["Close"]) - rf})
    try:
        Z3 = geldmarkt3m()
    except Exception as e:  # noqa: BLE001
        print("OECD fehlt:", str(e)[:200])
        Z3 = None
    return auswerten(S, Z, spy, mix, Z3)
