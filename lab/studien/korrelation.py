"""Nr. 38 Korrelation: Warnt es, wenn alle Sektoren plötzlich gleich laufen? Regeln in REGELN.md, Nr. 38.

Mesicek (2026, Quantpedia), Gegenstimme Pollet und Wilson (2010). Daten: bereinigte Tageskurse von Yahoo für die neun
Sektor-ETFs und SPY, davor die zwölf Branchen von Ken French. Im Ergebnis nur Kennzahlen."""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

from .werkzeug import french, t_wert, yahoo

ETFS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
MARKT = "MARKT"
ALLE_X = tuple(round(1 + i / 100, 2) for i in range(26))
BEREICH = tuple(x for x in ALLE_X if x >= 1.12)
KOSTEN = 0.0002  # pro Weg
ETF_START = pd.Timestamp("1998-12-22")
FRAGE1_ENDE = pd.Timestamp("1998-11-30")
VEROEFFENTLICHT = pd.Timestamp("2026-11-06")
FENSTER = {"20_60": (20, 60), "10_60": (10, 60), "60_252": (60, 252)}


def mittlere_korrelation(R: pd.DataFrame, n: int) -> pd.Series:
    """Mittel der paarweisen Pearson-Korrelationen über die letzten n Tage, Tag t eingeschlossen."""
    anl = [c for c in R.columns if c != MARKT]
    paare = [R[a].rolling(n, min_periods=n).corr(R[b]) for a, b in combinations(anl, 2)]
    return pd.concat(paare, axis=1).mean(axis=1, skipna=False)


def anteil(kurz: pd.Series, lang: pd.Series, xs: tuple[float, ...]) -> pd.Series:
    """Abgesicherter Anteil für Tag t+1 (steht schon bei t+1): Anteil der Werte X, deren Signal beim Schluss von t gilt."""
    ok = kurz.notna() & lang.notna()
    s = pd.concat([(kurz > x * lang) & ok for x in xs], axis=1).mean(axis=1)
    return s.where(ok).shift(1)


def depot(m: pd.Series, h: pd.Series, kosten: float) -> pd.Series:
    """Tagesrendite: Markt mal (1 - abgesicherter Anteil), Kosten auf jede Änderung des Anteils."""
    h = h.dropna()
    m = m.reindex(h.index)
    wechsel = h.diff().abs().fillna(h.abs())
    return m * (1 - h) - kosten * wechsel


def alpha(p: pd.Series, m: pd.Series) -> dict:
    p, m = p.align(m, join="inner")
    beta = float(np.cov(p, m, ddof=1)[0, 1] / m.var(ddof=1))
    a = p - beta * m
    return {"beta": beta, "alpha_jahr": float(a.mean() * 252), "t": t_wert(a.to_numpy())}


def werte(r: pd.Series) -> dict:
    r = r.dropna()
    if len(r) < 20:
        return {"tage": int(len(r))}
    wert = (1 + r).cumprod()
    s = r.std(ddof=1)
    return {"tage": int(len(r)), "rendite": float(wert.iloc[-1] ** (252 / len(r)) - 1), "schwankung": float(s * np.sqrt(252)),
            "sharpe": float(r.mean() / s * np.sqrt(252)) if s > 0 else 0.0, "max_verlust": float((wert / wert.cummax() - 1).min())}


def welch(a: pd.Series, b: pd.Series) -> float:
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))) if len(a) > 1 and len(b) > 1 else float("nan")


def auswerten(R: pd.DataFrame, ab=None, bis=None) -> dict:
    """Alle Kennzahlen eines Datensatzes für einen Zeitraum. Die Signale brauchen nur die Vergangenheit, deshalb wird erst danach geschnitten."""
    m = R[MARKT]
    k = {f: (mittlere_korrelation(R, a), mittlere_korrelation(R, b)) for f, (a, b) in FENSTER.items()}

    def schnitt(x: pd.Series) -> pd.Series:
        x = x.dropna()
        if ab is not None:
            x = x[x.index >= ab]
        if bis is not None:
            x = x[x.index <= bis]
        return x

    kurz, lang = k["20_60"]
    h = schnitt(anteil(kurz, lang, BEREICH))
    if len(h) < 20:
        return {"tage": int(len(h))}
    mm = m.reindex(h.index)
    out = {"von": str(h.index[0].date()), "bis": str(h.index[-1].date()), "markt": werte(mm), "abgesichert_anteil": float(h.mean()),
           "tage_mit_signal": float((h > 0).mean())}
    for kn, kk in (("k0", 0.0), ("k2", KOSTEN), ("k5", 0.0005)):
        p = depot(mm, h, kk)
        out[f"bereich_{kn}"] = {**werte(p), **alpha(p, mm)}
        out[f"nur_absicherung_{kn}"] = werte(-mm * h - kk * h.diff().abs().fillna(h))
    an, aus_ = mm[h > 0], mm[h == 0]
    out["markt_nach_signal"] = {"mit_bp": float(an.mean() * 1e4), "ohne_bp": float(aus_.mean() * 1e4), "t_unterschied": welch(an, aus_),
                                "schwankung_mit": float(an.std(ddof=1) * np.sqrt(252)) if len(an) > 1 else float("nan"),
                                "schwankung_ohne": float(aus_.std(ddof=1) * np.sqrt(252))}
    je_x = {}
    for x in ALLE_X:
        hx = schnitt(anteil(kurz, lang, (x,))).reindex(h.index)
        p = depot(mm, hx, 0.0)
        je_x[f"{x:.2f}"] = {"sharpe": werte(p)["sharpe"], "max_verlust": werte(p)["max_verlust"], "abgesichert": float(hx.mean()), **alpha(p, mm)}
    out["je_x"] = je_x
    for f in ("10_60", "60_252"):
        hf = schnitt(anteil(*k[f], BEREICH))
        p = depot(m.reindex(hf.index), hf, 0.0)
        out[f"fenster_{f}"] = {**werte(p), **alpha(p, m.reindex(hf.index)), "markt_sharpe": werte(m.reindex(hf.index))["sharpe"], "abgesichert": float(hf.mean())}
    out["_h"] = h
    return out


def etf_daten() -> pd.DataFrame:
    c = pd.DataFrame({e: yahoo(e)["Close"] for e in ETFS + ["SPY"]}).sort_index()
    c = c[c.index >= ETF_START].dropna()
    return c.pct_change().iloc[1:].rename(columns={"SPY": MARKT})


def french_daten() -> pd.DataFrame:
    ind = french("12_Industry_Portfolios_daily_CSV.zip")
    vw = next(v for k, v in ind.items() if "Value Weighted" in k) / 100
    f = next(iter(french("F-F_Research_Data_Factors_daily_CSV.zip").values())) / 100
    R = vw.copy()
    R[MARKT] = (f["Mkt-RF"] + f["RF"]).reindex(R.index)
    return R.dropna()


def ohne_reihen(d: dict) -> dict:
    return {k: v for k, v in d.items() if not k.startswith("_")}


def rechnen() -> dict:
    E, F = etf_daten(), french_daten()
    f_vor, e_alles = auswerten(F, bis=FRAGE1_ENDE), auswerten(E)
    f_etf, e_nach = auswerten(F, ab=ETF_START), auswerten(E, ab=VEROEFFENTLICHT + pd.Timedelta(days=1))
    a1, a2 = f_vor["bereich_k0"], e_alles["bereich_k2"]
    f1 = bool(a1["alpha_jahr"] > 0 and a1["t"] >= 2)
    f2 = bool(a2["alpha_jahr"] > 0 and a2["t"] >= 2)
    urteil = "haelt" if f1 and f2 else ("teils" if f1 or f2 else "kippt")
    he, hf = e_alles["_h"].align(f_etf["_h"], join="inner")
    gleich = float(np.corrcoef(he, hf)[0, 1]) if len(he) > 2 else float("nan")
    return {
        "urteil": urteil, "von": f_vor["von"], "bis": e_alles["bis"],
        "kriterien": [
            {"text": "Branchen von French bis 1998, ohne Kosten: Alpha über null, t ≥ 2", "wert": a1["t"], "grenze": 2.0, "erfuellt": f1},
            {"text": "Sektor-ETFs bis heute, 2 Basispunkte pro Weg: Alpha über null, t ≥ 2", "wert": a2["t"], "grenze": 2.0, "erfuellt": f2},
        ],
        "kennzahlen": {"french_vor_etf": ohne_reihen(f_vor), "etf_alles": ohne_reihen(e_alles), "french_etf_zeit": ohne_reihen(f_etf),
                       "etf_nach_veroeffentlichung": ohne_reihen(e_nach), "korrelation_anteil_etf_french": gleich, "kosten_bp": KOSTEN * 1e4,
                       "bereich": [BEREICH[0], BEREICH[-1]], "french_bis": str(F.index[-1].date()),
                       "paper": {"spy_sharpe": .52, "bereich_sharpe": [.52, .60], "bester_x": 1.17, "bester_sharpe": .60}},
        "bild": {"je_x_etf": {x: v["sharpe"] for x, v in e_alles["je_x"].items()}, "je_x_french": {x: v["sharpe"] for x, v in f_vor["je_x"].items()},
                 "markt_sharpe_etf": e_alles["markt"]["sharpe"], "markt_sharpe_french": f_vor["markt"]["sharpe"]},
        "hinweise": ["Nur Kennzahlen, keine Kurse oder Reihen.", "Die Branchen von French konnte man vor 1993 nicht als Fonds kaufen. Frage 1 prüft, ob es das Muster gab.",
                     "Bei French zwölf Branchen mit 66 Paaren statt neun Sektoren mit 36 Paaren."],
    }
