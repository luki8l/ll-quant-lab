"""Studie 30: Sagt der tägliche Anteil der Leerverkäufe noch etwas voraus? Regeln: REGELN.md, Nr. 30."""
from __future__ import annotations

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w
from lab.studien.eindeckung import KUERZEL, tagesrenditen, teile
from lab.studien.rueckprall import nw

VON, HALB, BIS = "2018-10-01", "2023-01-01", "2026-10-21"
HANDEL, LEIHE = 1e-3, .03


def anteil(sv: pd.DataFrame) -> pd.DataFrame:
    """Mittel des Leerverkaufsanteils über fünf Tage, mindestens vier Tage mit Umsatz. sv: Tage mal Kürzel, Spalten-MultiIndex (short, total)."""
    s, t = sv["short"], sv["total"]
    q = (s / t.where(t > 0)).clip(0, 1)
    return q.rolling(5, min_periods=4).mean()


def tranchen(sig: pd.DataFrame, ok: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    """Gewichte je Bildungstag: tiefste Gruppe +1 (gleich), höchste −1."""
    x = sig.where(ok)
    rang = x.rank(axis=1, pct=True, method="first")
    lang, kurz = rang <= 1 / n, rang > 1 - 1 / n
    wl = lang.div(lang.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    wk = kurz.div(kurz.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    gut = (x.notna().sum(axis=1) >= 50).to_numpy()[:, None]
    return (wl - wk) * gut


def depot(tr: pd.DataFrame, r: pd.DataFrame, skip: int = 1, halten: int = 20, handel: float = HANDEL, leihe: float = LEIHE, gross: pd.DataFrame | None = None) -> pd.DataFrame:
    """Je Tag: Gewinn vor und nach Kosten. Tranche von Tag t hält die Renditen der Tage t+skip+1 bis t+skip+halten."""
    W = tr.shift(skip + 1).fillna(0).rolling(halten, min_periods=1).sum() / halten
    R = r.reindex(columns=W.columns).fillna(0)
    brutto = (W * R).sum(axis=1)
    dreh = W.diff().abs().sum(axis=1).fillna(0)
    kurz = (-W.clip(upper=0)).sum(axis=1)
    netto = brutto - dreh * handel - kurz * leihe / 252
    lang_r = (W.clip(lower=0) * R).sum(axis=1)
    kurz_r = (-W.clip(upper=0) * R).sum(axis=1)
    return pd.DataFrame({"brutto": brutto, "netto": netto, "dreh": dreh, "lang": lang_r, "kurz": kurz_r, "aktiv": kurz > .5})


def kenn(g: pd.Series) -> dict:
    b, t = nw(g.to_numpy(), lags=20)
    k = (1 + g).cumprod()
    return {"pro_tag_bp": float(g.mean() * 1e4), "pro_jahr": float(g.mean() * 252), "sharpe": float(g.mean() / g.std() * 252**.5) if g.std() > 0 else float("nan"), "t": float(t[0]), "verlust": float((k / k.cummax() - 1).min()), "tage": int(len(g))}


def faktoren() -> pd.DataFrame | None:
    try:
        f = next(iter(w.french("F-F_Research_Data_5_Factors_2x3_daily_CSV.zip").values()))
        m = next(iter(w.french("F-F_Momentum_Factor_daily_CSV.zip").values()))
        return f.join(m, how="inner") / 100
    except Exception as e:  # noqa: BLE001
        print("French fehlt:", str(e)[:200])
        return None


def auswerten(tr: pd.DataFrame, r: pd.DataFrame, fak: pd.DataFrame | None, extra: dict | None = None) -> dict:
    d = depot(tr, r)
    p = d.loc[VON:BIS]
    p = p[p["aktiv"]]
    g = p["netto"]
    h = kenn(g)
    haelften = [float(g.loc[:HALB].mean() * 252), float(g.loc[HALB:].mean() * 252)]
    alpha, t_alpha = float("nan"), float("nan")
    if fak is not None:
        f = fak.reindex(g.index)
        ok = f.notna().all(axis=1).to_numpy()
        b, t = nw(g.to_numpy()[ok], f.drop(columns=["RF"], errors="ignore").to_numpy()[ok], lags=20)
        alpha, t_alpha = float(b[0] * 252), float(t[0])
    kriterien = [
        {"text": "Tagesgewinn nach Kosten, t-Wert", "wert": h["t"], "grenze": 3, "erfuellt": bool(h["pro_jahr"] > 0 and h["t"] >= 3)},
        {"text": "Plus in beiden Hälften, schwächere Hälfte pro Jahr", "wert": min(haelften), "grenze": 0, "erfuellt": bool(min(haelften) > 0)},
        {"text": "Alpha gegen sechs Faktoren pro Jahr", "wert": alpha, "grenze": 0, "erfuellt": bool(alpha > 0)},
    ]
    urteil = "haelt" if all(k["erfuellt"] for k in kriterien) else "teils" if h["pro_jahr"] > 0 and h["t"] >= 2 else "kippt"
    z = lambda x: x.loc[VON:BIS][x.loc[VON:BIS]["aktiv"]]
    k = {"haupt": h, "haelften": haelften, "alpha": alpha, "t_alpha": t_alpha, "vor_kosten": kenn(p["brutto"]), "kauf": kenn(p["lang"]), "verkauf": kenn(p["kurz"]),
         "dreh_je_tag": float(p["dreh"].mean()), "ohne_sprung": kenn(z(depot(tr, r, skip=0))["netto"]), "fuenf_tage": kenn(z(depot(tr, r, halten=5))["netto"]),
         "jahre": {str(j): float((1 + x).prod() - 1) for j, x in g.groupby(g.index.year)}}
    for name, t2 in (extra or {}).items():
        k[name] = kenn(z(depot(t2, r))["netto"])
    monat = g.resample("ME").apply(lambda x: (1 + x).prod() - 1)
    return {"urteil": urteil, "von": str(g.index[0].date()), "bis": str(g.index[-1].date()), "kriterien": kriterien, "kennzahlen": k,
            "bild": {"start": monat.index[0].strftime("%Y-%m"), "netto": [round(float(v), 2) for v in (1 + monat).cumprod() * 100],
                     "brutto": [round(float(v), 2) for v in (1 + p["brutto"].resample("ME").apply(lambda x: (1 + x).prod() - 1)).cumprod() * 100]}}


def rechnen() -> dict:
    sv = teile("short_volume", 16, ["date", "short_volume", "total_volume", "symbol"])
    sv["date"] = pd.to_datetime(sv["date"])
    sv = sv[sv["symbol"].str.match(KUERZEL)].drop_duplicates(["date", "symbol"], keep="last")
    mc = teile("market_cap", 4, ["date", "close", "shares", "market_cap", "symbol"])
    mc["date"] = pd.to_datetime(mc["date"])
    mc = mc[mc["symbol"].str.match(KUERZEL)].drop_duplicates(["date", "symbol"], keep="last")
    close = mc.pivot(index="date", columns="symbol", values="close").sort_index()
    shares = mc.pivot(index="date", columns="symbol", values="shares").reindex_like(close).ffill()
    cap = mc.pivot(index="date", columns="symbol", values="market_cap").reindex_like(close)
    del mc
    r, n_split = tagesrenditen(close, shares)
    s = sv.pivot(index="date", columns="symbol", values="short_volume")
    t = sv.pivot(index="date", columns="symbol", values="total_volume")
    del sv
    spalten = close.columns.intersection(s.columns)
    tage = close.index.intersection(s.index)
    sig = anteil(pd.concat({"short": s.reindex(index=tage, columns=spalten), "total": t.reindex(index=tage, columns=spalten)}, axis=1))
    p, c = close.reindex(index=tage, columns=spalten), cap.reindex(index=tage, columns=spalten)
    print("Leerverkauf", s.shape, "gemeinsam", sig.shape, "Splits", n_split, "Anteil Median", float(np.nanmedian(sig.to_numpy())), flush=True)
    rr = r.reindex(index=tage, columns=spalten)
    tr = tranchen(sig, (p >= 5) & (c >= 5e8))
    gross = tranchen(sig, (p >= 5) & (c >= 2e9))
    aus = auswerten(tr, rr, faktoren(), {"ab_2_mrd": gross})
    aus["kennzahlen"]["aktien_je_gruppe"] = float((tr > 0).sum(axis=1).loc[VON:BIS].mean())
    aus["kennzahlen"]["anteil_median"] = float(np.nanmedian(sig.loc[VON:BIS].to_numpy()))
    return aus
