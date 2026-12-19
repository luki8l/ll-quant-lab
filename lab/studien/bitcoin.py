"""Studie 5, Bitcoin: Macht eine Prise Bitcoin das 60/40-Depot besser? Regeln: REGELN.md."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .depotkurven import datencheck, kurve, kurz, monate, signale
from .werkzeug import BP, depot, geldmarkt, kennzahlen, yahoo

BASIS, KOSTEN = np.array([.6, .4, 0.0]), np.array([10, 10, 25]) * BP  # SPY, IEF, Bitcoin
PRISE, START, HAELFTE = .03, "2016-01-01", "2021-01-01"
ANTEILE = (0, .01, .02, .03, .05, .075, .10, .15, .20)


def auf_kalender(btc: pd.Series, idx: pd.DatetimeIndex) -> pd.Series:
    """Letzter bekannter Bitcoin-Kurs am selben Tag, nie ein späterer."""
    return btc.reindex(idx.union(btc.index)).ffill().reindex(idx)


def laden() -> tuple[pd.DataFrame, pd.Series, list[str]]:
    spy, ief, btc = (yahoo(t)["Close"] for t in ("SPY", "IEF", "BTC-USD"))
    tage = pd.date_range(btc.index[0], btc.index[-1], freq="D")
    datencheck("SPY", spy["2015-01-01":], spy.index)
    datencheck("IEF", ief["2015-01-01":], spy.index)
    fehlt = datencheck("BTC-USD", btc, tage)["fehlt"]
    ende = min(spy.index[-1], ief.index[-1], btc.index[-1])
    idx = spy.index[(spy.index >= btc.index[0]) & (spy.index <= ende)]
    ohne = int((~idx.isin(btc.index)).sum())
    px = pd.DataFrame({"SPY": spy.reindex(idx), "IEF": ief.reindex(idx).ffill(), "BTC": auf_kalender(btc, idx)})
    hinweise = [f"Bitcoin: {fehlt} Kalendertage ohne Kurs bei Yahoo, davon {ohne} an US-Handelstagen. Dort gilt der letzte Kurs davor."] if fehlt else []
    return px.pct_change(fill_method=None).fillna(0), geldmarkt(idx), hinweise


def mischung(w: float) -> np.ndarray:
    return (1 - w) * BASIS + np.array([0, 0, w])


def sharpe(m: np.ndarray, c: np.ndarray) -> float:
    ex = m - c
    return float(ex.mean() / ex.std(ddof=1) * 12**.5)


def dreijahre(m: pd.Series, b: pd.Series, c: pd.Series, letzter: pd.Timestamp, n: int = 36) -> dict:
    """Anteil der Fenster aus 36 ganzen Monaten, in denen die Mischung die höhere Sharpe Ratio hat."""
    if pd.offsets.BMonthEnd().rollforward(letzter) != letzter:  # angefangener letzter Monat zählt nicht
        m, b, c = m[:-1], b[:-1], c[:-1]
    x = [sharpe(m.to_numpy()[i:i + n], c.to_numpy()[i:i + n]) > sharpe(b.to_numpy()[i:i + n], c.to_numpy()[i:i + n]) for i in range(len(m) - n + 1)]
    return {"anteil": float(np.mean(x)), "fenster": len(x), "erster_start": str(m.index[0]), "letzter_start": str(m.index[len(x) - 1])}


def urteil(alles: dict, spaet: dict) -> tuple[str, list[dict]]:
    """alles und spaet enthalten je die Kennzahlen von basis und mit3."""
    k = [{"text": "Höhere Sharpe Ratio mit 3 % Bitcoin seit 2016", "wert": alles["mit3"]["sharpe"], "grenze": alles["basis"]["sharpe"]},
         {"text": "Höhere Sharpe Ratio mit 3 % Bitcoin seit 2021", "wert": spaet["mit3"]["sharpe"], "grenze": spaet["basis"]["sharpe"]},
         {"text": "Größter Verlust höchstens 1 Prozentpunkt tiefer", "wert": alles["mit3"]["maxdd"], "grenze": alles["basis"]["maxdd"] - .01}]
    for x, f in zip(k, (np.greater, np.greater, np.greater_equal)):
        x["erfuellt"] = bool(f(x["wert"], x["grenze"]))
    return "haelt" if all(x["erfuellt"] for x in k) else "teils" if k[0]["erfuellt"] else "kippt", k


def auswerten(r: pd.DataFrame, cash: pd.Series) -> dict:
    sig = signale(r.index, START)
    d = {w: depot(r, cash, {i: mischung(w) for i in sig}, KOSTEN)["netto"] for w in ANTEILE}
    basis, mit3 = d[0], d[PRISE]
    btc = r["BTC"].reindex(basis.index).copy()
    btc.iloc[0] = 0.0  # gekauft wird erst zum Schluss des ersten Tages
    cash = cash.reindex(basis.index)
    fenster = {"alles": slice(None), "ab2021": slice(HAELFTE, None)}

    def zeile(w: float, f: slice) -> dict:
        m, b = monate(d[w][f]), monate(btc[f])
        return {"anteil": w} | kurz(kennzahlen(d[w][f], cash)) | {"risikoanteil": float(w * np.cov(b, m)[0, 1] / m.var(ddof=1))}

    zahlen = {n: {"basis": kennzahlen(basis[f], cash), "mit3": kennzahlen(mit3[f], cash), "bitcoin": kennzahlen(btc[f], cash)} for n, f in fenster.items()}
    u, kriterien = urteil(zahlen["alles"], zahlen["ab2021"])
    mb, mx, mc = monate(basis), monate(btc), monate(cash)
    korr = {"vor2021": float(mb[:"2020-12"].corr(mx[:"2020-12"])), "ab2021": float(mb["2021-01":].corr(mx["2021-01":])), "alles": float(mb.corr(mx))}
    c, s, v = float(mc["2021-01":].mean() * 12), zahlen["ab2021"]["basis"]["sharpe"], zahlen["ab2021"]["bitcoin"]["vola"]
    mindest = {"rendite": c + korr["ab2021"] * s * v, "cash": c, "korrelation": korr["ab2021"], "sharpe_basis": s, "schwankung_bitcoin": v, "bitcoin_mittel_ab2021": float(mx["2021-01":].mean() * 12)}
    return {"urteil": u, "von": zahlen["alles"]["mit3"]["von"], "bis": zahlen["alles"]["mit3"]["bis"], "kriterien": kriterien, "kennzahlen": zahlen,
            "bild": {"kurve": kurve({"basis": basis, "mit3": mit3}), "regler": {n: [zeile(w, f) for w in ANTEILE] for n, f in fenster.items()}, "korrelation": korr, "mindest": mindest,
                     "dreijahre": dreijahre(monate(mit3), mb, mc, basis.index[-1])}}


def rechnen() -> dict:
    r, cash, hinweise = laden()
    return auswerten(r, cash) | {"hinweise": hinweise + ["Yahoo schließt den Bitcoin-Tag um Mitternacht UTC, also einige Stunden nach der US-Börse am selben Tag.", "Die nötige Jahresrendite ist der Mittelwert der Monate mal zwölf, kein Zinseszins. Vergleichen darf man sie nur mit dem Mittelwert von Bitcoin daneben.", "Die Originalzeit 2010 bis 2013 lässt sich nicht nachrechnen. Yahoo hat Bitcoin erst ab September 2014."]}
