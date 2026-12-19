"""Studie 6, Vorlauf: Kann man den Umschichtungen der großen Fonds vorauslaufen? Regeln: REGELN.md."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from .depotkurven import abstand, datencheck, kurve
from .werkzeug import BP, depot, kennzahlen, yahoo

QUOTE, STUFEN, TEILER, KOSTEN = .6, np.arange(26) / 1000, .015, 10 * BP
FENSTER = {"nachbau": ("2002-09-01", "2023-03-17"), "neben": ("2023-03-20", None), "test": ("2025-04-01", None)}
AUSFUEHRUNG = {"a": 0, "b": 1}  # Handelstage zwischen Signal und Handel


def drift(w, rs: float, rb: float):
    """Gewicht der Aktien nach einem Tag ohne Handel."""
    return w * (1 + rs) / (w * (1 + rs) + (1 - w) * (1 + rb))


def kalender(idx: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    """Je Tag: Handelstage bis zum letzten des Monats (0 = letzter) und ob es der erste ist. Der Börsenkalender ist vorab bekannt, deshalb wird der angefangene Monat ergänzt."""
    mehr = pd.bdate_range(idx[-1] + pd.Timedelta(days=1), idx[-1] + pd.offsets.MonthEnd(0))
    voll = idx.append(mehr[~((mehr.month == 12) & (mehr.day == 25))])
    m = pd.Series(voll.to_period("M"))
    g = m.groupby(m)
    return g.cumcount(ascending=False).to_numpy()[:len(idx)], (g.cumcount() == 0).to_numpy()[:len(idx)]


def signal_schwelle(rs: np.ndarray, rb: np.ndarray) -> np.ndarray:
    """Mittlere Abweichung von 60 % über 26 Depots mit Schwellen von 0 bis 2,5 %."""
    w, out = np.full(len(STUFEN), QUOTE), np.zeros(len(rs))
    for t in range(1, len(rs)):
        w = drift(np.where(np.abs(w - QUOTE) >= STUFEN, QUOTE, w), rs[t], rb[t])
        out[t] = w.mean() - QUOTE
    return out


def signal_kalender(rs: np.ndarray, rb: np.ndarray, bis_ende: np.ndarray) -> np.ndarray:
    """Abweichung von 60 %, zurückgesetzt nur nach dem letzten Handelstag des Monats."""
    w, out = QUOTE, np.zeros(len(rs))
    for t in range(1, len(rs)):
        w = drift(QUOTE if bis_ende[t - 1] == 0 else w, rs[t], rb[t])
        out[t] = w - QUOTE
    return out


def position(r: pd.DataFrame) -> pd.DataFrame:
    """Position zum Schluss jedes Tages, nur aus Daten bis zu diesem Tag. Plus heißt Aktien kaufen, Anleihen verkaufen."""
    rs, rb = r.iloc[:, 0].to_numpy(), r.iloc[:, 1].to_numpy()
    bis_ende, erster = kalender(r.index)
    s, c = signal_schwelle(rs, rb), signal_kalender(rs, rb, bis_ende)
    bein2 = np.where(bis_ende <= 4, -np.sign(c), 0.0)
    for t in np.flatnonzero(erster):
        bein2[t] = np.sign(c[t - 5]) if t >= 5 else 0.0
    bein1 = -s / TEILER
    return pd.DataFrame({"schwelle": s, "kalender": c, "bein1": bein1, "bein2": bein2, "position": (bein1 + bein2) / 2}, r.index)


def lauf(r: pd.DataFrame, p: pd.Series, verzug: int) -> pd.DataFrame:
    """Gewinn über Cash: p in Aktien, -p in Anleihen, bezahlt mit 10 bp je Seite auf beiden Beinen."""
    x = p.to_numpy()
    return depot(r, pd.Series(0.0, r.index), {i: np.array([v, -v]) for i, v in enumerate(x)}, KOSTEN, verzug=verzug, kredit=0)


def grenzkosten(d: pd.DataFrame) -> float:
    """Kosten je Seite in Basispunkten, bei denen am Ende genau nichts übrig bleibt. Null, wenn schon vor Kosten nichts da ist."""
    f = lambda k: float(np.log1p(d["brutto"]).sum() + np.log1p(-k * d["umsatz"]).sum())
    return 0.0 if f(0) <= 0 else float(brentq(f, 0, .5 / max(1.0, d["umsatz"].max())) / BP)


def urteil(test: dict) -> tuple[str, list[dict]]:
    k = [{"text": "Sharpe Ratio vor Kosten über 0,5", "wert": test["sharpe_vor"], "grenze": .5}, {"text": "Rendite nach Kosten über null", "wert": test["rendite_nach"], "grenze": 0.0}]
    for x in k:
        x["erfuellt"] = bool(x["wert"] > x["grenze"])
    return "haelt" if all(x["erfuellt"] for x in k) else "teils" if test["sharpe_vor"] > 0 else "kippt", k


def nachbau(d: pd.DataFrame, p: pd.DataFrame) -> dict:
    """Vergleichszahlen zum Paper (1997 bis 2023 mit Futures): 10,2 % Rendite, 9,2 % Schwankung, Sharpe Ratio 1,11, ohne Krisen 0,90."""
    von, bis = FENSTER["nachbau"]
    x, q = d["brutto"][von:bis], p[von:bis]
    m = (1 + x).groupby(x.index.to_period("M")).prod() - 1
    krise = lambda i: ((i >= "2008-09") & (i <= "2009-03")) | (i == "2020-03")
    ruhig, ruhig_tag = m[~krise(m.index)], x[~krise(x.index.to_period("M"))]
    sr = lambda y, n: float(y.mean() / y.std(ddof=1) * n**.5)
    sig = {k: {"ar1": float(q[k].autocorr(1)), "streuung_jahr": float(q[k].std() * 252**.5), "schiefe": float(q[k].skew()), "kurtosis": float(q[k].kurt())} for k in ("schwelle", "kalender")}
    return {"mittel_tag": float(x.mean() * 252), "vola_tag": float(x.std(ddof=1) * 252**.5), "sharpe_tag": sr(x, 252), "mittel_monat": float(m.mean() * 12), "vola_monat": float(m.std(ddof=1) * 12**.5), "sharpe_monat": sr(m, 12),
            "sharpe_ohne_krisen": sr(ruhig, 12), "sharpe_tag_ohne_krisen": sr(ruhig_tag, 252), "schiefe_tag": float(x.skew()), "schiefe_monat": float(m.skew()), "signal": sig, "paper": {"mittel": .102, "vola": .0917, "sharpe": 1.11, "sharpe_ohne_krisen": .90, "schiefe": 5.23}}


def auswerten(r: pd.DataFrame) -> dict:
    null, p = pd.Series(0.0, r.index), position(r)
    d = {k: lauf(r, p["position"], v) for k, v in AUSFUEHRUNG.items()}
    balken, umsatz = [], {}
    for f, (von, bis) in FENSTER.items():
        umsatz[f] = float(d["a"]["umsatz"][von:bis].mean())
        for a, x in d.items():
            vor, nach = (kennzahlen(x[s][von:bis], null) for s in ("brutto", "netto"))
            tag = x["brutto"][von:bis]
            balken.append({"fenster": f, "ausfuehrung": a, "von": vor["von"], "bis": vor["bis"], "rendite_vor": vor["rendite"], "sharpe_vor": vor["sharpe"], "rendite_nach": nach["rendite"], "sharpe_nach": nach["sharpe"],
                           "vola_vor": vor["vola"], "maxdd_vor": vor["maxdd"], "maxdd_nach": nach["maxdd"], "t_vor": vor["sharpe"] * (len(tag) / 252) ** .5, "sharpe_vor_tag": float(tag.mean() / tag.std(ddof=1) * 252**.5)})
    test = next(b for b in balken if b["fenster"] == "test" and b["ausfuehrung"] == "a")
    u, kriterien = urteil(test)
    ganz = d["a"][FENSTER["nachbau"][0]:]
    q = p["position"][FENSTER["nachbau"][0]:].abs()
    return {"urteil": u, "von": test["von"], "bis": test["bis"], "kriterien": kriterien,
            "kennzahlen": {"nachbau": nachbau(d["a"], p), "position_mittel_betrag": float(q.mean()), "position_hoechstens": float(q.max())},
            "bild": {"balken": balken, "kurve": kurve({"vor_kosten": ganz["brutto"], "nach_kosten": ganz["netto"]}), "umsatz": umsatz, "grenzkosten": grenzkosten(d["a"][FENSTER["neben"][0]:])}}


def rechnen() -> dict:
    spy, ief = (yahoo(t)["Close"] for t in ("SPY", "IEF"))
    start, ende = ief.index[0], min(spy.index[-1], ief.index[-1])
    fehlt = [datencheck(n, s[start:], spy.index)["fehlt"] for n, s in (("SPY", spy), ("IEF", ief))][1]
    abstand("IEF gegen VFITX", ief, yahoo("VFITX")["Close"])
    px = pd.DataFrame({"SPY": spy, "IEF": ief.reindex(spy.index).ffill()})[start:ende]
    r = px.pct_change(fill_method=None).fillna(0)
    hinweise = [f"IEF: {fehlt} Handelstage ohne Kurs, dort gilt der Kurs vom Vortag."] if fehlt else []
    return auswerten(r) | {"hinweise": hinweise + ["Schwankung und Sharpe Ratio kommen wie überall im Lab aus Monatsrenditen. Die Zahlen im Paper passen besser zu Tagesrenditen, deshalb stehen beide da.", "ETFs statt Futures. Die Leihgebühr für den Leerverkauf ist nicht abgezogen.", "Das Testfenster ist kurz. Ein echter Effekt könnte darin untergehen, und ein Zufall könnte wie einer aussehen."]}
