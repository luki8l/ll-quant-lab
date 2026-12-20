"""Studie 25: Wird man bezahlt, wenn man nach dem Druck kauft? Regeln: REGELN.md, Nr. 25."""
from __future__ import annotations

from itertools import product

import numpy as np
import pandas as pd

from lab.studien import gamma as G
from lab.studien.flaeche import zinsen

SUCHE_BIS, PRUEF_AB, ENDE = "2016-12-31", "2017-01-03", "2025-12-12"
VARIANTEN = list(product(("minus", "tief"), ("egal", "negativ", "stark"), (1, 3), ("kauf", "beide")))
KOSTEN = 1e-4
name = lambda v: f"{v[0]}_{v[1]}_{v[2]}_{v[3]}"


def tafel(sym: str, bis: int = 2025) -> pd.DataFrame:
    """Je Tag: Rendite, Zins, Signale. Alles am Schluss des Tages bekannt."""
    u, z = G.kurse(sym), zinsen()
    gex = {d: b.gex(float(u["close"][d]), 0.0) for d, b in G.alle_buecher(sym, G.ETFS[sym], bis, u, z)}
    return signale(u, pd.Series(gex, dtype=float), z).loc[: f"{bis}-12-31"]


def signale(u: pd.DataFrame, gex: pd.Series, z: pd.Series) -> pd.DataFrame:
    d = pd.DataFrame(index=u.index)
    d["r"] = (u["close"] + u["dividend_amount"]) / u["close"].shift(1) - 1
    tage = d.index.to_series().diff().dt.days.fillna(0)
    d["zins"] = (z.reindex(d.index.to_period("M")).ffill().to_numpy() * tage / 365)
    d["ueber"] = d["r"] - d["zins"]
    d["schwankung"] = d["r"].rolling(21).std().shift(1)
    d["lage"] = (u["close"] - u["low"]) / (u["high"] - u["low"]).where(u["high"] > u["low"])
    d["gex"] = gex.reindex(d.index)
    d["druck"] = d["gex"] / (u["close"] * u["volume"]).rolling(21).mean()
    d["rang"] = d["druck"].rolling(253, min_periods=200).rank(pct=True)
    d["bereit"] = d["rang"].notna() & d["schwankung"].notna()
    return d


def richtung(d: pd.DataFrame, v) -> pd.Series:
    """+1 kaufen, -1 leer verkaufen, 0 nichts. Zum Schluss des Tages."""
    art, gam, _, seite = v
    runter = d["r"] <= -d["schwankung"] if art == "minus" else d["lage"] <= .2
    hoch = d["r"] >= d["schwankung"] if art == "minus" else d["lage"] >= .8
    s = runter.astype(float) - (hoch.astype(float) if seite == "beide" else 0)
    filt = {"egal": True, "negativ": d["gex"] < 0, "stark": d["rang"] <= 1 / 3}[gam]
    return (s * filt).where(d["bereit"], 0.0)


def gewinn(d: pd.DataFrame, s: pd.Series, halten: int, kosten: float = KOSTEN) -> pd.Series:
    pos = s.rolling(halten, min_periods=1).sum() / halten
    return pos.shift(1).fillna(0) * d["ueber"].fillna(0) - (pos - pos.shift(1).fillna(0)).abs() * kosten


def korb(tafeln: dict[str, pd.DataFrame], v, kosten: float = KOSTEN) -> pd.Series:
    return pd.concat([gewinn(d, richtung(d, v), v[2], kosten) for d in tafeln.values()], axis=1).fillna(0).sum(axis=1) / 3


def halten(tafeln) -> pd.Series:
    return pd.concat([d["ueber"].where(d["bereit"], 0) for d in tafeln.values()], axis=1).fillna(0).sum(axis=1) / 3


def sharpe(x) -> float:
    x = np.asarray(x, float)
    return float(x.mean() / x.std(ddof=1) * 252**.5) if len(x) > 2 and x.std() > 0 else np.nan


def nw(y, X=None, lags: int = 10):
    """Koeffizienten und t-Werte nach Newey-West. X ohne Konstante."""
    y = np.asarray(y, float)
    X = np.ones((len(y), 1)) if X is None else np.c_[np.ones(len(y)), np.asarray(X, float)]
    inv = np.linalg.inv(X.T @ X)
    b = inv @ X.T @ y
    u = X * (y - X @ b)[:, None]
    m = u.T @ u
    for l in range(1, lags + 1):
        g = u[l:].T @ u[:-l]
        m += (1 - l / (lags + 1)) * (g + g.T)
    return b, b / np.sqrt(np.diag(inv @ m @ inv))


SIEGER = ("tief", "negativ", 3, "kauf")
ANDERE = {"DIA": "Dow Jones", "MDY": "mittelgroße US-Firmen", "XLK": "Technik", "XLF": "Banken", "XLE": "Energie", "XLV": "Gesundheit", "XLI": "Industrie", "XLY": "Konsum", "XLP": "Alltag", "XLU": "Versorger", "EFA": "Industrieländer", "EEM": "Schwellenländer"}


def verlust(g: pd.Series) -> float:
    k = (1 + g).cumprod()
    return float((k / k.cummax() - 1).min())


def kenn(g: pd.Series, h: pd.Series) -> dict:
    b, t = nw(g, h)
    return {"sharpe": sharpe(g), "pro_jahr": float(g.mean() * 252), "alpha": float(b[0] * 252), "t": float(t[0]), "beta": float(b[1]), "verlust": verlust(g)}


def je_kauf(d: pd.DataFrame, s: pd.Series, n: int) -> pd.Series:
    """Gewinn über dem Zins in den n Tagen nach jedem Signal, vor Kosten."""
    vor = sum(d["ueber"].shift(-i) for i in range(1, n + 1))
    return vor[s > 0].dropna()


def morgen(d: pd.DataFrame, s: pd.Series, n: int) -> pd.Series:
    """Wie gewinn(), aber gekauft wird erst zur Eröffnung am nächsten Tag."""
    g = s.shift(1).fillna(0) * d["tagsueber"]
    for i in range(1, n):
        g = g + s.shift(i + 1).fillna(0) * d["ueber"].fillna(0)
    pos = s.rolling(n, min_periods=1).sum() / n
    return g / n - (pos - pos.shift(1).fillna(0)).abs() * KOSTEN


def auswerten(tafeln: dict[str, pd.DataFrame]) -> dict:
    ab = min(d.index[d["bereit"]][0] for d in tafeln.values())
    zeit = {"suche": slice(ab, SUCHE_BIS), "pruefung": slice(PRUEF_AB, ENDE)}
    h = halten(tafeln)
    reihen = {v: korb(tafeln, v) for v in VARIANTEN}
    alle = {name(v): {z: kenn(g.loc[x], h.loc[x]) for z, x in zeit.items()} for v, g in reihen.items()}
    g, hp = reihen[SIEGER].loc[zeit["pruefung"]], h.loc[zeit["pruefung"]]
    p = alle[name(SIEGER)]["pruefung"]
    haelften = [float(g.loc[:"2021-06-30"].mean() * 252), float(g.loc["2021-07-01":].mean() * 252)]
    tief = {s: richtung(d, ("tief", "egal", 3, "kauf")).loc[zeit["pruefung"]] for s, d in tafeln.items()}
    kaeufe = pd.concat([pd.DataFrame({"g": je_kauf(d.loc[zeit["pruefung"]], tief[s], 3)}).assign(neg=lambda x, d=d: d["gex"].reindex(x.index) < 0, etf=s) for s, d in tafeln.items()])
    mit, ohne = kaeufe.loc[kaeufe["neg"], "g"], kaeufe.loc[~kaeufe["neg"], "g"]
    unterschied = float(mit.mean() - ohne.mean()) if len(ohne) else float("nan")
    kriterien = [
        {"text": "Alpha gegen Halten nach Kosten, t-Wert", "wert": p["t"], "grenze": 3, "erfuellt": bool(p["alpha"] > 0 and p["t"] >= 3)},
        {"text": "Plus über dem Zins in beiden Hälften, schwächere Hälfte pro Jahr", "wert": min(haelften), "grenze": 0, "erfuellt": bool(min(haelften) > 0)},
        {"text": "Mehr Gewinn je Kauf bei negativem GEX", "wert": unterschied, "grenze": 0, "erfuellt": bool(unterschied > 0)},
    ]
    urteil = "haelt" if all(k["erfuellt"] for k in kriterien) else "teils" if p["alpha"] > 0 and p["t"] >= 2 else "kippt"
    rang = lambda z: pd.Series({n: e[z]["sharpe"] for n, e in alle.items()})
    teil = lambda y: {"anzahl": int(len(y)), "im_schnitt": float(y.mean()), "treffer": float((y > 0).mean()), "schlechtester": float(y.min())} if len(y) else None
    monat = lambda y: [round(float(z), 5) for z in y.resample("ME").sum()]
    return {"urteil": urteil, "kriterien": kriterien, "kennzahlen": {
        "sieger": name(SIEGER), "suche_ab": str(ab.date()), "sieger_der_suche_mit_dividenden": max(alle, key=lambda n: alle[n]["suche"]["sharpe"]), "varianten": alle, "rangkorrelation": float(rang("suche").corr(rang("pruefung"), method="spearman")),
        "halten": {z: {"sharpe": sharpe(h.loc[y]), "pro_jahr": float(h.loc[y].mean() * 252), "verlust": verlust(h.loc[y])} for z, y in zeit.items()},
        "haelften": haelften, "jahre": {str(j): [float(y.sum()), float(hp.loc[y.index].sum())] for j, y in g.groupby(g.index.year)},
        "etf": {s: kenn(gewinn(d, richtung(d, SIEGER), 3).loc[zeit["pruefung"]], d["ueber"].loc[zeit["pruefung"]]) | {"kaeufe": teil(kaeufe.loc[kaeufe["neg"] & (kaeufe["etf"] == s), "g"])} for s, d in tafeln.items()},
        "je_kauf": {"negativ": teil(mit), "positiv": teil(ohne), "jeder_tag": float(pd.concat([sum(d["ueber"].shift(-i) for i in (1, 2, 3)).loc[zeit["pruefung"]] for d in tafeln.values()]).mean())},
        "im_markt": float(np.mean([richtung(d, SIEGER).rolling(3).mean().loc[zeit["pruefung"]].mean() for d in tafeln.values()])),
        "doppelte_kosten": kenn(korb(tafeln, SIEGER, 2 * KOSTEN).loc[zeit["pruefung"]], hp),
        "kauf_am_morgen": kenn((pd.concat([morgen(d, richtung(d, SIEGER), 3) for d in tafeln.values()], axis=1).fillna(0).sum(axis=1) / 3).loc[zeit["pruefung"]], hp),
        "schlechteste_tage": {str(t.date()): float(y) for t, y in g.nsmallest(5).items()}},
        "bild": {"datum": [str(t.date()) for t in g.resample("ME").sum().index], "regel": monat(g), "halten": monat(hp), "ohne_gamma": monat(reihen[("tief", "egal", 3, "kauf")].loc[zeit["pruefung"]])}}


def frueher(tafeln: dict[str, pd.DataFrame]) -> dict:
    """Signal schon um 15:50 Uhr aus Minutenkursen, Kauf zum Schluss."""
    from lab.studien import schlussdruck as S

    neu, gleich = {}, []
    for s, d in tafeln.items():
        a = S.tafel(s, False)[0]
        lage = (a["vor950"] - a["tief"]) / (a["hoch"] - a["tief"])
        x = d.copy()
        x["lage"], x["gex"] = lage.reindex(d.index), a["gex_tief"].reindex(d.index)
        alt, jetzt = richtung(d, SIEGER).reindex(a.index), richtung(x, SIEGER).reindex(a.index)
        gleich.append(float((alt[alt > 0] == jetzt[alt > 0]).mean()))
        neu[s] = x
    z = slice(PRUEF_AB, ENDE)
    return kenn(korb(neu, SIEGER).loc[z], halten(tafeln).loc[z]) | {"gleiches_signal": float(np.mean(gleich))}


def woanders(gex: pd.Series) -> dict:
    """Dieselbe Regel bei anderen ETFs, Gamma von SPY."""
    from lab.studien import werkzeug as w

    aus = {}
    for t, wort in ANDERE.items():
        u = w.yahoo(t).rename(columns=str.lower).loc["2007":]
        d = signale(u.assign(volume=1.0, dividend_amount=0.0), gex, zinsen())
        d["bereit"] = d["gex"].notna() & d["schwankung"].notna()
        z = slice(PRUEF_AB, ENDE)
        aus[t] = kenn(gewinn(d, richtung(d, SIEGER), 3).loc[z], d["ueber"].loc[z]) | {"name": wort, "halten": sharpe(d["ueber"].loc[z])}
    return aus


def rechnen() -> dict:
    tafeln = {}
    for s in G.ETFS:
        d, u = tafel(s), G.kurse(s)
        d["tagsueber"] = u["close"] / u["open"] - 1
        tafeln[s] = d.loc[:ENDE]
        print(s, len(d), "Tage, davon mit GEX", int(d["gex"].notna().sum()), flush=True)
    aus = auswerten(tafeln)
    aus["kennzahlen"]["um_1550"] = frueher(tafeln)
    aus["kennzahlen"]["woanders"] = woanders(tafeln["spy"]["gex"])
    return {"urteil": aus.pop("urteil"), "von": PRUEF_AB, "bis": ENDE} | aus
