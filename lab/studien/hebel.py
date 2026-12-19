"""Studie 4: Bringt ein 2x-ETF über fünf Jahre meist weniger als der einfache? Avellaneda, Zhang (2009)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import KREDIT, french, geldmarkt, kennzahlen, monatsenden, schluss, yahoo

PAARE = {"SSO": "SPY", "QLD": "QQQ", "DDM": "DIA", "MVV": "MDY", "UWM": "IWM"}
DREI = {"UPRO": "SPY", "TQQQ": "QQQ"}
AB, MONATE, GEBUEHR = "2009-06-01", 60, .009
FRENCH_TAG = "F-F_Research_Data_Factors_daily_CSV.zip"


def fenster(idx: pd.DatetimeIndex, ab: str = AB) -> list[tuple[int, int]]:
    """Alle Fünf-Jahres-Fenster von Monatsende zu Monatsende, Start frühestens ab."""
    e = [int(i) for i in monatsenden(idx) if idx[i] >= pd.Timestamp(ab)]
    out = list(zip(e, e[MONATE:]))
    m = idx.to_period("M")
    assert all((m[j] - m[i]).n == MONATE for i, j in out)
    return out


def formel(s: np.ndarray, cash: np.ndarray, jahre: float, hebel: float, gebuehr: float = GEBUEHR) -> float:
    """Gleichung 10: (S_T/S_0)^b * exp(((1-b)r - f)T + (b - b²)/2 * V), V = Summe der quadrierten Abweichungen der Tagesrenditen vom Mittel.

    s: Kurse von Start bis Ende, cash: Zins je Tag nach dem Start.
    """
    r = s[1:] / s[:-1] - 1
    v = float(((r - r.mean()) ** 2).sum())
    return float((s[-1] / s[0]) ** hebel * np.exp((1 - hebel) * cash.sum() - gebuehr * jahre + (hebel - hebel**2) / 2 * v))


def huerde(zins: float, vola: float, hebel: float = 2, gebuehr: float = GEBUEHR) -> float:
    """Log-Rendite pro Jahr, ab der sich der gehebelte ETF lohnt."""
    return zins + gebuehr / (hebel - 1) + hebel / 2 * vola**2


def nachbau(markt: pd.Series, rf: pd.Series, hebel: float = 2, gebuehr: float = GEBUEHR, kredit: float = KREDIT) -> pd.Series:
    """Tagesrendite eines gehebelten Fonds: Hebel mal Markt, minus Zins und Aufschlag auf den Kredit, minus Gebühr. Jahresbeträge nach Kalendertagen."""
    tage = pd.Series(markt.index, markt.index).diff().dt.days.fillna(1) / 365
    return hebel * markt - (hebel - 1) * (rf + kredit * tage) - gebuehr * tage


def aufschlag(gehebelt: pd.Series, einfach: pd.Series, cash: pd.Series, hebel: float = 2, gebuehr: float = GEBUEHR) -> dict:
    """Was je Jahr und geliehenem Dollar fehlt gegen Hebel mal Tagesrendite minus Zins minus Gebühr."""
    tage = pd.Series(einfach.index, einfach.index).diff().dt.days.fillna(1) / 365
    d = (hebel * einfach - (hebel - 1) * cash - gebuehr * tage - gehebelt) / (hebel - 1)
    return {"aufschlag": float(d.sum() / tage.sum()), "fehler": float(d.std(ddof=1) * len(d) ** .5 / tage.sum())}


def urteil(anteil: float) -> str:
    return "haelt" if anteil >= .5 else "teils" if anteil >= .25 else "kippt"


def verlust(r: pd.Series) -> float:
    nav = (1 + r).cumprod()
    return float((nav / np.maximum(nav.cummax(), 1) - 1).min())


def paar(gehebelt: str, einfach: str, hebel: float) -> dict:
    """Fenster, Kennzahlen seit Juni 2009 und Trefferfehler der Formel."""
    roh = schluss([einfach, gehebelt])
    fehlt = int((~roh.index.isin(yahoo(gehebelt).index) & roh[gehebelt].notna()).sum())
    k = roh.dropna()
    cash = geldmarkt(k.index)
    f, s, c = fenster(k.index), k[einfach].to_numpy(), cash.to_numpy()
    ein, mehr = (np.array([k[t].iloc[j] / k[t].iloc[i] - 1 for i, j in f]) for t in (einfach, gehebelt))
    jahre = np.array([(k.index[j] - k.index[i]).days / 365.25 for i, j in f])
    soll = np.array([formel(s[i:j + 1], c[i + 1:j + 1], t, hebel) for (i, j), t in zip(f, jahre)])
    fehler = (soll ** (1 / jahre) - (1 + mehr) ** (1 / jahre)) * 100
    r = k.pct_change().iloc[f[0][0] + 1:]
    vola = np.array([np.diff(np.log(s[i:j + 1])).std(ddof=1) * 252**.5 for i, j in f])
    g, zins = np.log1p(ein) / jahre, np.array([c[i + 1:j + 1].sum() for i, j in f]) / jahre
    return {"schlechter": float((mehr < ein).mean()), "fenster": len(f), "von": str(k.index[f[0][0]].date()), "bis": str(k.index[f[-1][1]].date()), "erster_kurs": str(k.index[0].date()), "letzter_kurs": str(k.index[-1].date()),
            "einfach": kennzahlen(r[einfach], cash), "gehebelt": kennzahlen(r[gehebelt], cash), "fehlende_tage": fehlt,
            "formel": {"mittel": float(fehler.mean()), "betrag": float(np.abs(fehler).mean()), "groesster": float(np.abs(fehler).max())},
            "huerde_trifft": float(((g > huerde(zins, vola, hebel)) == (mehr > ein)).mean()), "median_vorsprung_pa": float(np.median((1 + mehr) ** (1 / jahre) - (1 + ein) ** (1 / jahre))),
            "liste": [[round(float(a), 3), round(float(b), 3)] for a, b in zip(ein, mehr)], "kurse": k, "cash": cash}


def original(p: dict, gehebelt: str, einfach: str) -> dict:
    """Wie Tabelle 3 im Paper: mittlerer Abstand zwischen echtem Fonds und Formel, 02.01.2008 bis 20.03.2009, in Prozentpunkten von L/L0."""
    k = p["kurse"]["2008-01-02":"2009-03-20"]
    s, c = k[einfach].to_numpy(), p["cash"].reindex(k.index).to_numpy()
    d = [k[gehebelt].iloc[j] / k[gehebelt].iloc[0] - formel(s[:j + 1], c[1:j + 1], (k.index[j] - k.index[0]).days / 365.25, 2) for j in range(2, len(k))]
    return {"mittel": float(np.mean(d) * 100), "streuung": float(np.std(d, ddof=1) * 100), "tage": len(k)}


def lange(d: pd.DataFrame) -> dict:
    """Seit 1926 aus dem US-Markt von Ken French nachgebaut. Nur Kennzahlen, keine Reihen."""
    rf, markt = d["RF"] / 100, (d["Mkt-RF"] + d["RF"]) / 100
    x = pd.DataFrame({"einfach": markt, "zweifach": nachbau(markt, rf)}).dropna()
    nav, f = (1 + x).cumprod(), fenster(x.index, "1926-01-01")
    a, b = np.array([i for i, _ in f]), np.array([j for _, j in f])
    schlechter = pd.Series([bool(nav["zweifach"].iloc[j] / nav["zweifach"].iloc[i] < nav["einfach"].iloc[j] / nav["einfach"].iloc[i]) for i, j in f], x.index[a].year // 10 * 10)
    je = schlechter.groupby(level=0)
    jahre = ((x.index[-1] - x.index[0]).days + 1) / 365.25
    return {"von": str(x.index[0].date()), "bis": str(x.index[-1].date()), "letztes_fenster_bis": str(x.index[b[-1]].date()), "schlechter": float(schlechter.mean()), "fenster": len(f),
            "jahrzehnte": {str(z): {"schlechter": float(v.mean()), "fenster": len(v)} for z, v in je}, "maxdd": {n: verlust(x[n]) for n in x}, "rendite": {n: float(nav[n].iloc[-1] ** (1 / jahre) - 1) for n in x}}


def rechnen() -> dict:
    zwei = {g: paar(g, e, 2) for g, e in PAARE.items()}
    drei = {g: paar(g, e, 3) for g, e in DREI.items()}
    anteile = {g: p["schlechter"] for g, p in zwei.items()}
    median = float(np.median(list(anteile.values())))
    sso = zwei["SSO"]
    r = sso["kurse"].pct_change()[sso["von"]:].iloc[1:]
    finanz = aufschlag(r["SSO"], r["SPY"], sso["cash"].reindex(r.index))
    seit = lange(next(iter(french(FRENCH_TAG).values())))
    zins = float(yahoo("^IRX", False)["Close"].iloc[-1] / 100)
    weg = {"liste", "kurse", "cash", "formel"}
    schmal = lambda p: {k: v for k, v in p.items() if k not in weg}
    hinweise = [f"{g}: an {p['fehlende_tage']} Tagen fehlt ein Kurs, der Vortag gilt weiter." for g, p in (zwei | drei).items() if p["fehlende_tage"]]
    hinweise += ["Alle Paare überlappen stark: Seit 2009 gibt es nur gut drei unabhängige Fünf-Jahres-Blöcke, fast alle in steigenden Märkten.",
                 "Gebühr überall 0,9 %. Die echten Gebühren liegen etwas darüber oder darunter, der Unterschied steckt im geschätzten Kreditaufschlag.",
                 "SPY zieht selbst rund 0,09 % Gebühr ab. Gegen den Index gerechnet wäre der Kreditaufschlag von SSO etwa 0,2 Prozentpunkte höher.",
                 "Der Nachbau seit 1926 ist ein gedachter Fonds: ohne Handelskosten, der einfache Markt ohne Gebühr."]
    return {
        "urteil": urteil(median), "von": sso["von"], "bis": sso["bis"],
        "kriterien": [{"text": "Median der fünf Paare: Anteil der Fünf-Jahres-Fenster, in denen der 2x-ETF weniger brachte. Hält ab 50 %", "wert": median, "grenze": .5, "erfuellt": median >= .5},
                      {"text": "Derselbe Anteil. Teils ab 25 %", "wert": median, "grenze": .25, "erfuellt": median >= .25}],
        "kennzahlen": {"median": median, "anteile": anteile, "huerde": {"zins": zins, "gebuehr": GEBUEHR, "trifft": {g: p["huerde_trifft"] for g, p in (zwei | drei).items()}},
                       "paper": {"von": "2008-01-02", "bis": "2009-03-20", "abstand": {g: original(p, g, PAARE[g]) for g, p in zwei.items()}}},
        "bild": {"paare": {g: {"basis": (PAARE | DREI)[g]} | schmal(p) for g, p in zwei.items()}, "fenster": {g: p["liste"] for g, p in zwei.items()}, "formelfehler": {g: p["formel"] for g, p in zwei.items()},
                 "seit1926": seit, "finanzierung": finanz, "drei": {g: {"basis": DREI[g]} | schmal(p) for g, p in drei.items()}},
        "hinweise": hinweise,
    }
