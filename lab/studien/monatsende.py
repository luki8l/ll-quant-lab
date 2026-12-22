"""Nr. 42 Monatsende: Wird man bezahlt, wenn man Staatsanleihen vor den Index-Käufern hält? Regeln in REGELN.md, Nr. 42, mit Nachtrag 1.

Hartley und Schwarz (2019). Daten: Nullkuponrenditen von Gürkaynak, Sack und Wright (Fed), Zins von Ken French, IEF und TLT von Yahoo.
Im Ergebnis nur Kennzahlen."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from . import werkzeug as w

GSW = "https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv"
F1 = ("1971-08-01", "1989-12-31")
NACHBAU = ("1990-01-01", "2018-12-31")
F2_AB = "2019-12-01"
KOSTEN = 1e-4  # pro Weg


def gsw() -> pd.DataFrame:
    """Nullkuponrenditen für 1 bis 10 Jahre, stetig, als Dezimalzahl."""
    t = w.holen(GSW, "gsw.csv").decode("latin-1")
    kopf = next(i for i, z in enumerate(t.splitlines()) if z.startswith("Date,"))
    d = pd.read_csv(io.StringIO(t), skiprows=kopf, index_col=0, parse_dates=True, na_values=["NA", "-999.99"])
    return d[[f"SVENY{j:02d}" for j in range(1, 11)]].apply(pd.to_numeric, errors="coerce").sort_index() / 100


def nullkupon(y: pd.DataFrame, jahre: int) -> pd.Series:
    """Tägliche Rendite einer Nullkuponanleihe mit fester Laufzeit am Vortag, stetig gerechnet."""
    lang, kurz = f"SVENY{jahre:02d}", f"SVENY{jahre - 1:02d}"
    d = y[[kurz, lang]].dropna()
    h = d.index.to_series().diff().dt.days / 365
    heute = d[lang] - h * (d[lang] - d[kurz])
    return (jahre * d[lang].shift(1) - (jahre - h) * heute).dropna()


def zins() -> pd.Series:
    f = next(iter(w.french("F-F_Research_Data_Factors_daily_CSV.zip").values()))
    return f["RF"].dropna() / 100


def ueber_zins(r: pd.Series, rf: pd.Series) -> pd.Series:
    """Minus Zins aller Tage seit dem letzten Handelstag (Nachtrag 1: an reinen Anleihe-Feiertagen sind das zwei). Nach dem Ende der
    French-Daten gilt der letzte Zins weiter."""
    voll = rf.reindex(rf.index.union(r.index[r.index > rf.index[-1]])).ffill()
    summe = voll.cumsum().reindex(voll.index.union(r.index)).ffill().reindex(r.index)
    z = summe.diff()
    z.iloc[0] = voll.reindex([r.index[0]]).ffill().iloc[0] if r.index[0] in voll.index else voll.asof(r.index[0])
    return (r - z).dropna()


def stellen(idx: pd.DatetimeIndex) -> pd.DataFrame:
    """Stelle im Monat: vorn 1, 2, 3 ... und hinten 1 (letzter Handelstag), 2, 3 ... Der letzte, angefangene Monat zählt hinten nicht."""
    m = pd.Series(idx.to_period("M"), index=idx)
    vorn = m.groupby(m.to_numpy()).cumcount() + 1
    hinten = m.groupby(m.to_numpy()).cumcount(ascending=False) + 1
    letzter = idx[-1]
    if letzter < letzter + pd.offsets.BMonthEnd(0):
        hinten[m == m.iloc[-1]] = 99
    return pd.DataFrame({"monat": m, "vorn": vorn, "hinten": hinten}, index=idx)


def fenster(x: pd.Series, n: int = 3, kosten: float = 0.0) -> pd.Series:
    """Summe der Renditen über dem Zins in den letzten n Handelstagen, je Monat, minus Kauf und Verkauf."""
    s = stellen(x.index)
    k = x[s["hinten"] <= n].groupby(s["monat"][s["hinten"] <= n]).agg(["sum", "size"])
    return k["sum"][k["size"] == n] - 2 * kosten


def rest(x: pd.Series, n: int = 3) -> pd.Series:
    s = stellen(x.index)
    ok = (s["hinten"] > n) & (s["hinten"] < 99)
    return x[ok].groupby(s["monat"][ok]).sum()


def kenn(m: pd.Series) -> dict:
    if len(m) < 6:
        return {"monate": int(len(m))}
    return {"monate": int(len(m)), "mittel_bp": float(m.mean() * 1e4), "t": w.t_wert(m.to_numpy()), "sharpe": float(m.mean() / m.std(ddof=1) * np.sqrt(12)),
            "pro_jahr": float(m.mean() * 12), "treffer": float((m > 0).mean())}


def bericht(x: pd.Series, von, bis, kosten: float = 0.0) -> dict:
    y = x.loc[von:bis]
    s = stellen(x.index).loc[von:bis]
    tage = {f"-{j}": kenn_tag(y[s["hinten"] == j]) for j in (5, 4, 3, 2, 1)} | {f"+{j}": kenn_tag(y[s["vorn"] == j]) for j in (1, 2, 3)}
    schnitt = lambda m: m[(m.index >= pd.Period(von, "M")) & (m.index <= pd.Period(bis, "M"))]
    return {**{f"n{n}": kenn(schnitt(fenster(x, n, kosten))) for n in (3, 4, 5)}, "rest": kenn(schnitt(rest(x))), "tage": tage}


def kenn_tag(x: pd.Series) -> dict:
    return {"bp": float(x.mean() * 1e4), "t": w.t_wert(x.to_numpy())} if len(x) > 12 else {}


def rechnen() -> dict:
    y, rf = gsw(), zins()
    z = {j: ueber_zins(nullkupon(y, j), rf) for j in (2, 5, 10)}
    etf = {e: ueber_zins(w.yahoo(e)["Close"].pct_change().dropna(), rf) for e in ("IEF", "TLT")}
    voll = lambda x: str(stellen(x.index).query("hinten == 1").index[-1].date())  # letzter volle Monat
    ende = voll(etf["IEF"])
    f1 = kenn(fenster(z[10]).loc[pd.Period(F1[0], "M"):pd.Period(F1[1], "M")])
    m2 = fenster(etf["IEF"], 3, KOSTEN).loc[pd.Period(F2_AB, "M"):]
    f2 = kenn(m2)
    j1, j2 = bool(f1["mittel_bp"] > 0 and f1["t"] >= 2), bool(f2["mittel_bp"] > 0 and f2["t"] >= 2)
    urteil = "haelt" if j1 and j2 else ("teils" if j1 or j2 else "kippt")
    k = {
        "alt": {str(j): bericht(z[j], *F1) for j in z}, "nachbau": {str(j): bericht(z[j], *NACHBAU) for j in z},
        "neu": {"nullkupon10": bericht(z[10], F2_AB, voll(z[10])), **{e: bericht(x, F2_AB, voll(x)) for e, x in etf.items()}},
        "neu_kosten": {e: {"k1": kenn(fenster(x, 3, 1e-4).loc[pd.Period(F2_AB, "M"):]), "k2": kenn(fenster(x, 3, 2e-4).loc[pd.Period(F2_AB, "M"):])} for e, x in etf.items()},
        "etf_vor_paper": {e: kenn(fenster(x, 3, KOSTEN).loc[:pd.Period("2019-11", "M")]) for e, x in etf.items()},
        "beginn": str(z[10].index[0].date()), "zins_bis": str(rf.index[-1].date()), "gsw_bis": str(y.dropna().index[-1].date()),
        "paper": {"mittel_10": .25, "sharpe_10": .88, "sharpe_rest": .11, "mittel_5": .15, "mittel_2": .06},
    }
    brutto = kenn(fenster(etf["IEF"], 3).loc[pd.Period(F2_AB, "M"):])
    k["zusatz"] = {"t2_bis_bp": (brutto["mittel_bp"] - 2 * brutto["mittel_bp"] / brutto["t"]) / 2, "bester_monat": str(m2.idxmax()), "ohne_besten": kenn(m2.drop(m2.idxmax()))}  # Hinweise der Nachrechnung
    jahr = m2.groupby(m2.index.year)
    alles = fenster(z[10])
    fuenf = (alles.index.year // 5) * 5
    return {
        "urteil": urteil, "von": k["beginn"], "bis": ende,
        "kriterien": [
            {"text": "Zehnjährige Nullkuponanleihe, August 1971 bis Dezember 1989: Mittel über null, t ≥ 2", "wert": f1["t"], "grenze": 2.0, "erfuellt": j1},
            {"text": "IEF seit Dezember 2019, 1 Basispunkt pro Weg: Mittel über null, t ≥ 2", "wert": f2["t"], "grenze": 2.0, "erfuellt": j2},
        ],
        "kennzahlen": {"frage1": f1, "frage2": f2, **k},
        "bild": {"jahre": {str(a): {"summe": float(b.sum()), "monate": int(len(b))} for a, b in jahr},
                 "fuenf_jahre": {f"{a}": {"mittel_bp": float(b.mean() * 1e4), "t": w.t_wert(b.to_numpy()), "monate": int(len(b))} for a, b in alles.groupby(fuenf) if len(b) >= 12}},
        "hinweise": ["Nur Kennzahlen, keine Kurse oder Reihen.", "Die Nullkuponanleihe ist gerechnet, man konnte sie so nicht kaufen. Frage 1 prüft, ob es das Muster gab."],
    }
