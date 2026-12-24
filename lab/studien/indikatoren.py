"""Nr. 47, Indikatoren-Röntgen: 24 bekannte Indikatoren auf 42 ETFs. Sind sie alle dasselbe, und verdient einer Geld? Regeln in REGELN.md, Nr. 47."""
from __future__ import annotations

import math
import re
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import werkzeug as w

MARKT = {
    "USA": "SPY QQQ IWM DIA MDY".split(),
    "Sektoren": "XLK XLF XLE XLV XLI XLP XLU XLY XLB".split(),
    "Länder": "EWJ EWH EWU EWG EWQ EWA EWC EWZ EWY EWT EWW EWS EWP EWI EWL EWD EEM EFA FXI".split(),
    "Anleihen": "TLT IEF LQD HYG".split(),
    "Rohstoffe": "GLD SLV USO DBC".split(),
    "Immobilien": ["IYR"],
}
ETFS = [t for l in MARKT.values() for t in l]
TREND = {"sma200": "200-Tage-Linie", "golden": "Golden Cross", "ema": "EMA 9/21", "macd": "MACD", "supertrend": "Supertrend", "sar": "Parabolic SAR", "ichimoku": "Ichimoku", "dmi": "DMI", "aroon": "Aroon", "donchian": "Donchian", "roc": "ROC 12", "trix": "TRIX", "obv": "OBV", "cmf": "CMF", "heikin": "Heikin-Ashi"}
PENDEL = {"rsi": "RSI 14", "stoch": "Stochastik", "williams": "Williams %R", "cci": "CCI", "bollinger": "Bollinger", "mfi": "MFI", "stochrsi": "Stoch-RSI", "ultimate": "Ultimate", "rsi2": "RSI 2"}
NAMEN = TREND | PENDEL
KOSTEN, VORLAUF, SCHNITT = 5e-4, 260, pd.Timestamp("2013-01-01")


def kurse(t: str) -> pd.DataFrame:
    """Bereinigte Eröffnung, Hoch, Tief, Schluss und Stückzahl von Yahoo, ohne den laufenden Tag."""
    p = w.ORT / f"ohlcv_{re.sub('[^A-Za-z0-9-]', '_', t)}.csv"
    if not w.frisch(p, .75):
        import yfinance as yf

        for warten in (0, 5, 20):
            time.sleep(warten)
            try:
                d = yf.Ticker(t).history(start="1990-01-01", auto_adjust=True)
            except Exception as e:  # noqa: BLE001
                print(t, str(e)[:80], flush=True)
                continue
            if len(d):
                break
        else:
            raise RuntimeError(f"{t}: Yahoo liefert nichts")
        d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
        d = d[~d.index.duplicated(keep="last")][["Open", "High", "Low", "Close", "Volume"]].dropna()
        d = d[(d.index < pd.Timestamp.now("UTC").tz_localize(None).normalize()) & (d["Open"] > 0)]
        p.parent.mkdir(parents=True, exist_ok=True)
        d.rename_axis("Date").to_csv(p)
    d = pd.read_csv(p, parse_dates=["Date"], index_col="Date")
    d["High"], d["Low"] = d[["Open", "High", "Close"]].max(axis=1), d[["Open", "Low", "Close"]].min(axis=1)
    return d


# --- Bausteine -----------------------------------------------------------------------------------------------------------

ema = lambda x, n: x.ewm(span=n, adjust=False, min_periods=n).mean()
wilder = lambda x, n: x.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def spanne(h, l, c):
    v = c.shift(1)
    return pd.concat([h - l, (h - v).abs(), (l - v).abs()], axis=1).max(axis=1)


def rsi(c, n):
    d = c.diff()
    auf, ab = wilder(d.clip(lower=0), n), wilder((-d).clip(lower=0), n)
    return (100 * auf / (auf + ab)).where(auf + ab > 0, 50.0).where(auf.notna())


def supertrend(h, l, c, n=10, m=3.0):
    """Linie des Supertrends. Der Kurs liegt darüber: Trend nach oben."""
    a, mitte = wilder(spanne(h, l, c), n).to_numpy(), ((h + l) / 2).to_numpy()
    k, linie, rauf = c.to_numpy(), np.full(len(c), np.nan), True
    ob, un = np.nan, np.nan
    for i in range(len(k)):
        if not np.isfinite(a[i]):
            continue
        o, u = mitte[i] + m * a[i], mitte[i] - m * a[i]
        ob = o if not np.isfinite(ob) or o < ob or k[i - 1] > ob else ob
        un = u if not np.isfinite(un) or u > un or k[i - 1] < un else un
        rauf = (k[i] >= un) if rauf else (k[i] > ob)
        linie[i] = un if rauf else ob
    return pd.Series(linie, c.index)


def sar(h, l, schritt=.02, hoechst=.2):
    """Parabolic SAR nach Wilder."""
    H, L = h.to_numpy(), l.to_numpy()
    aus, rauf, f, ep, s = np.full(len(H), np.nan), True, schritt, H[0], L[0]
    for i in range(1, len(H)):
        s = s + f * (ep - s)
        if rauf:
            s = min(s, L[i - 1], L[i - 2] if i > 1 else L[i - 1])
            if L[i] < s:
                rauf, s, ep, f = False, ep, L[i], schritt
            elif H[i] > ep:
                ep, f = H[i], min(f + schritt, hoechst)
        else:
            s = max(s, H[i - 1], H[i - 2] if i > 1 else H[i - 1])
            if H[i] > s:
                rauf, s, ep, f = True, ep, H[i], schritt
            elif L[i] < ep:
                ep, f = L[i], min(f + schritt, hoechst)
        aus[i] = s
    return pd.Series(aus, h.index)


def halten(ein: pd.Series, raus: pd.Series) -> pd.Series:
    """1 ab dem Kaufsignal bis zum Verkaufssignal. Beide zugleich: raus."""
    z = pd.Series(np.where(raus, 0.0, np.where(ein, 1.0, np.nan)), ein.index)
    return z.ffill().fillna(0.0)


def messen(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Messwert (hoch heißt: Kurs zuletzt stark) und Quote nach Lehrbuch, je Tag und Indikator."""
    o, h, l, c, v = (d[x].astype(float) for x in ("Open", "High", "Low", "Close", "Volume"))
    m, q = {}, {}
    s200, s50 = c.rolling(200).mean(), c.rolling(50).mean()
    m["sma200"], q["sma200"] = c / s200 - 1, c > s200
    m["golden"], q["golden"] = s50 / s200 - 1, s50 > s200
    a, b = ema(c, 9), ema(c, 21)
    m["ema"], q["ema"] = a / b - 1, a > b
    mc = ema(c, 12) - ema(c, 26)
    sig = mc.ewm(span=9, adjust=False, min_periods=34).mean()
    m["macd"], q["macd"] = (mc - sig) / c, mc > sig
    st = supertrend(h, l, c)
    m["supertrend"], q["supertrend"] = c / st - 1, c > st
    ps = sar(h, l)
    m["sar"], q["sar"] = c / ps - 1, c > ps
    mitte = lambda n: (h.rolling(n).max() + l.rolling(n).min()) / 2
    w1, w2 = ((mitte(9) + mitte(26)) / 2).shift(26), mitte(52).shift(26)
    m["ichimoku"], q["ichimoku"] = c / ((w1 + w2) / 2) - 1, c > np.maximum(w1, w2)
    auf, ab = h.diff(), -l.diff()
    tr = wilder(spanne(h, l, c), 14)
    dp, dm = 100 * wilder(auf.where((auf > ab) & (auf > 0), 0.0), 14) / tr, 100 * wilder(ab.where((ab > auf) & (ab > 0), 0.0), 14) / tr
    m["dmi"], q["dmi"] = dp - dm, dp > dm
    ar = lambda x, f: x.rolling(26).apply(f, raw=True) / 25 * 100
    osz = ar(h, lambda z: 25 - np.argmax(z[::-1])) - ar(l, lambda z: 25 - np.argmin(z[::-1]))
    m["aroon"], q["aroon"] = osz, osz > 0
    h20, l20, l10 = h.rolling(20).max(), l.rolling(20).min(), l.rolling(10).min()
    m["donchian"], q["donchian"] = (c - l20) / (h20 - l20), halten(c > h.shift(1).rolling(20).max(), c < l.shift(1).rolling(10).min())
    m["roc"], q["roc"] = c / c.shift(12) - 1, c > c.shift(12)
    e3 = ema(ema(ema(c, 15), 15), 15)
    m["trix"], q["trix"] = e3.pct_change(), e3.diff() > 0
    ov = (np.sign(c.diff()).fillna(0) * v).cumsum()
    m["obv"], q["obv"] = (ov - ov.rolling(20).mean()) / v.rolling(20).sum(), ov > ov.rolling(20).mean()
    r = h - l
    cm = (((2 * c - h - l) / r.where(r > 0)).fillna(0) * v).rolling(20).sum() / v.rolling(20).sum()
    m["cmf"], q["cmf"] = cm, cm > 0
    hc, ho = ((o + h + l + c) / 4).to_numpy(), np.empty(len(c))
    ho[0] = (o.iloc[0] + c.iloc[0]) / 2
    for i in range(1, len(ho)):
        ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    m["heikin"], q["heikin"] = pd.Series(hc / ho - 1, c.index), pd.Series(hc > ho, c.index)

    def pendel(name, x, tief, hoch):
        m[name], q[name] = x, halten(x < tief, x > hoch)

    r14 = rsi(c, 14)
    h14, l14 = h.rolling(14).max(), l.rolling(14).min()
    roh = 100 * (c - l14) / (h14 - l14).where(h14 > l14)
    tp = (h + l + c) / 3
    geld = tp * v
    plus, minus = geld.where(tp.diff() > 0, 0.0).rolling(14).sum(), geld.where(tp.diff() < 0, 0.0).rolling(14).sum()
    ab_ = tp.rolling(20).apply(lambda z: np.abs(z - z.mean()).mean(), raw=True)
    bp, tr1 = c - np.minimum(l, c.shift(1)), spanne(h, l, c)
    u = lambda n: bp.rolling(n).sum() / tr1.rolling(n).sum()
    s20, sd = c.rolling(20).mean(), c.rolling(20).std(ddof=0)
    pendel("rsi", r14, 30, 70)
    pendel("stoch", roh.rolling(3).mean(), 20, 80)
    pendel("williams", roh - 100, -80, -20)
    pendel("cci", (tp - tp.rolling(20).mean()) / (.015 * ab_.where(ab_ > 0)), -100, 100)
    pendel("bollinger", (c - s20 + 2 * sd) / (4 * sd.where(sd > 0)), 0, 1)
    pendel("mfi", (100 * plus / (plus + minus)).where(plus + minus > 0), 20, 80)
    rl, rh = r14.rolling(14).min(), r14.rolling(14).max()
    pendel("stochrsi", 100 * (r14 - rl) / (rh - rl).where(rh > rl), 20, 80)
    pendel("ultimate", 100 * (4 * u(7) + 2 * u(14) + u(28)) / 7, 30, 70)
    pendel("rsi2", rsi(c, 2), 10, 90)
    M = pd.DataFrame(m)[list(NAMEN)].replace([np.inf, -np.inf], np.nan)
    Q = pd.DataFrame(q)[list(NAMEN)].astype(float)
    ok = np.arange(len(d)) >= VORLAUF
    return M[ok], Q[ok]


# --- Rechnen -------------------------------------------------------------------------------------------------------------

def newey(x: pd.Series, tage: int = 10) -> tuple[float, float]:
    """Mittel und t-Wert nach Newey und West."""
    y = x.dropna().to_numpy()
    n, e = len(y), y - y.mean()
    s = e @ e / n + 2 * sum((1 - k / (tage + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, tage + 1))
    return float(y.mean()), float(y.mean() / math.sqrt(s / n)) if s > 0 else float("nan")


def koennen(q: pd.DataFrame, r: pd.DataFrame, kosten: float) -> pd.DataFrame:
    """q: Quote je Tag und ETF, r: Überrendite des ETFs, die zu dieser Quote gehört. Tägliches Können des Depots und seine Bestandteile.
    Jeder ETF zählt gleich, verglichen mit seiner eigenen Durchschnittsquote im Zeitraum."""
    da = q.notna() & r.notna()
    q, r = q.where(da), r.where(da)
    n = da.sum(axis=1)
    wechsel = (q - q.shift(1).fillna(0.0)).abs()
    roh = ((q - q.mean()) * r).sum(axis=1) / n
    k = wechsel.sum(axis=1) / n * kosten
    return pd.DataFrame({"brutto": roh, "netto": roh - k, "quote": q.sum(axis=1) / n, "ertrag": (q * r).sum(axis=1) / n - k, "wechsel": wechsel.sum(axis=1) / n})[n >= 10]


def kenn(x: pd.DataFrame) -> dict:
    m, t = newey(x["netto"])
    mb, tb = newey(x["brutto"])
    e = x["ertrag"]
    return {"koennen": m * 252, "t": t, "brutto": mb * 252, "t_brutto": tb, "quote": float(x["quote"].mean()), "ertrag": float(e.mean() * 252), "sharpe": float(e.mean() / e.std() * 252 ** .5), "handel_pro_jahr": float(x["wechsel"].mean() * 252)}


def gleiches_risiko(q: pd.DataFrame, r: pd.DataFrame, kosten: float) -> dict:
    """Vergleich mit einem Mix aus allen ETFs und Geldmarkt, der gleich stark mit dem Markt schwankt. Nach der Nachrechnung ergänzt."""
    da = q.notna() & r.notna()
    e, markt = koennen(q, r, kosten)["ertrag"], r.where(da).mean(axis=1)
    x = pd.concat([e, markt], axis=1, keys=["e", "m"]).dropna()
    beta = float(x["e"].cov(x["m"]) / x["m"].var())
    m, t = newey(x["e"] - beta * x["m"])
    return {"beta": beta, "jahr": m * 252, "t": t}


def benjamini(t: dict[str, float], alpha: float = .10) -> list[str]:
    """Welche einseitigen Tests überstehen die Korrektur für viele Versuche?"""
    p = sorted((.5 * math.erfc(z / 2 ** .5), n) for n, z in t.items())
    k = max((i for i, (x, _) in enumerate(p, 1) if x <= alpha * i / len(p)), default=0)
    return [n for _, n in p[:k]]


def raenge(M: pd.DataFrame) -> pd.DataFrame:
    return M.rank(pct=True) - .5


def fuenftel(m: pd.Series, r: pd.Series) -> pd.Series:
    x = pd.concat([m, r], axis=1).dropna()
    return x.iloc[:, 1].groupby(np.minimum((x.iloc[:, 0].rank(pct=True) * 5).astype(int), 4)).mean()


def gewuerfelt(reihen: int = 20, tage: int = 3500) -> float:
    """Anteil der ersten zwei Hauptkomponenten auf ausgewürfelten Kursen ohne jedes Muster. Zeigt, was allein an den Formeln liegt."""
    g, x = np.random.default_rng(47), []
    for _ in range(reihen):
        c = 100 * np.exp(np.cumsum(g.normal(.0003, .012, tage)))
        o = np.r_[c[0], c[:-1]] * np.exp(g.normal(0, .004, tage))
        h, l = np.maximum(o, c) * np.exp(np.abs(g.normal(0, .004, tage))), np.minimum(o, c) * np.exp(-np.abs(g.normal(0, .004, tage)))
        d = pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c, "Volume": g.lognormal(14, .4, tage)}, index=pd.bdate_range("2010-01-01", periods=tage))
        x.append(raenge(messen(d)[0]).dropna())
    e = np.linalg.eigvalsh(pd.concat(x).corr().to_numpy())[::-1]
    return float(e[:2].sum() / e.sum())


def rechnen() -> dict:
    with ThreadPoolExecutor(6) as p:
        d = dict(zip(ETFS, p.map(kurse, ETFS)))
    cash = kurse_irx()
    teile = {t: messen(x) for t, x in d.items()}
    # Rendite, die zu einem Signal am Schluss des Tages t gehört: Eröffnung t+1 bis Eröffnung t+2, minus Geldmarkt.
    ueber = lambda x, s, tage=1: (x[s].shift(-1 - tage) / x[s].shift(-1) - 1) - cash.reindex(x.index).ffill() * tage
    R = pd.DataFrame({t: ueber(x, "Open") for t, x in d.items()})
    RS = pd.DataFrame({t: x["Close"].shift(-1) / x["Close"] - 1 - cash.reindex(x.index).ffill() for t, x in d.items()})
    R20 = pd.DataFrame({t: ueber(x, "Open", 20) for t, x in d.items()})
    Q = {i: pd.DataFrame({t: teile[t][1][i] for t in ETFS}).reindex(R.index) for i in NAMEN}
    zahl = pd.DataFrame({t: teile[t][0]["sma200"] for t in ETFS}).reindex(R.index).notna().sum(axis=1)
    start = zahl.index[zahl >= 10][0]
    zeiten = {"suche": (start, SCHNITT - pd.Timedelta(days=1)), "pruefung": (SCHNITT, R.index[-1])}
    print("Start", start.date(), "Ende", R.index[-1].date(), flush=True)

    tab = {}
    for i in NAMEN:
        z = {}
        for n, (a, b) in zeiten.items():
            q, r = Q[i].loc[a:b], R.loc[a:b]
            z[n] = kenn(koennen(q, r, KOSTEN))
            z[n]["andersherum"] = kenn(koennen(1 - q, r, KOSTEN))["koennen"]
            z[n]["schluss"] = kenn(koennen(q, RS.loc[a:b], KOSTEN))["koennen"]
        z["gleiches_risiko"] = gleiches_risiko(Q[i].loc[SCHNITT:], R.loc[SCHNITT:], KOSTEN)
        z["gruppen"] = {g: newey(koennen_klein(Q[i][l].loc[SCHNITT:], R[l].loc[SCHNITT:]))[0] * 252 for g, l in MARKT.items()}
        tab[i] = z
        print(f"{NAMEN[i]:15s} Suche {z['suche']['koennen']*100:6.2f} % t {z['suche']['t']:5.2f}   Prüfung {z['pruefung']['koennen']*100:6.2f} % t {z['pruefung']['t']:5.2f}   ohne Kosten {z['pruefung']['brutto']*100:6.2f} % t {z['pruefung']['t_brutto']:5.2f}", flush=True)
    durch = benjamini({i: tab[i]["pruefung"]["t"] for i in NAMEN})
    durch_brutto = benjamini({i: tab[i]["pruefung"]["t_brutto"] for i in NAMEN})
    durch_anders = benjamini({i: kenn(koennen(1 - Q[i].loc[SCHNITT:], R.loc[SCHNITT:], KOSTEN))["t"] for i in NAMEN})

    # Ist alles dasselbe? Ränge je ETF in der Prüfzeit, dann alle ETFs untereinander.
    X = pd.concat([raenge(teile[t][0].loc[SCHNITT:]).dropna() for t in ETFS])
    C = X.corr()
    ew, ev = np.linalg.eigh(C.to_numpy())
    ew, ev = ew[::-1], ev[:, ::-1]
    ladung = ev[:, :2] * np.sqrt(ew[:2])
    ladung *= np.sign(ladung.sum(axis=0))
    anteil = (ew / ew.sum()).tolist()
    zufall = gewuerfelt()
    wirksam = float(ew.sum() ** 2 / (ew ** 2).sum())

    # Richtung aus der Suchzeit, dann gemeinsam in der Prüfzeit
    ic = {}
    for i in NAMEN:
        k = [pd.concat([teile[t][0][i], R[t]], axis=1).loc[start:SCHNITT - pd.Timedelta(days=1)].dropna() for t in ETFS]
        ic[i] = float(np.mean([x.iloc[:, 0].corr(x.iloc[:, 1], method="spearman") for x in k if len(x) > 500]))
    ric = {i: float(np.mean([pd.concat([teile[t][0][i], R[t]], axis=1).loc[SCHNITT:].dropna().corr(method="spearman").iloc[0, 1] for t in ETFS])) for i in NAMEN}
    vz = {i: 1.0 if ic[i] > 0 else -1.0 for i in NAMEN}
    G = {}
    for t in ETFS:
        m = teile[t][0]
        rang = m.rolling(250, min_periods=250).rank(pct=True) - .5  # nur mit den letzten 250 Tagen, kein Blick nach vorn
        g = sum(rang[i] * vz[i] for i in NAMEN) / len(NAMEN)
        gr = g.rolling(250, min_periods=250).rank(pct=True)
        G[t] = halten(gr > .8, gr < .5).where(gr.notna())
    G = pd.DataFrame(G).reindex(R.index)
    zus = {n: kenn(koennen(G.loc[a:b], R.loc[a:b], KOSTEN)) for n, (a, b) in zeiten.items()}
    zus["pruefung_schluss"] = kenn(koennen(G.loc[SCHNITT:], RS.loc[SCHNITT:], KOSTEN))
    zus["gruppen"] = {g: newey(koennen_klein(G[l].loc[SCHNITT:], R[l].loc[SCHNITT:]))[0] * 252 for g, l in MARKT.items()}
    halte = koennen(G.loc[SCHNITT:], R.loc[SCHNITT:], KOSTEN)
    zus["gleiches_risiko"] = gleiches_risiko(G.loc[SCHNITT:], R.loc[SCHNITT:], KOSTEN)
    ohne = halte["netto"][halte.index.year != 2020]
    zus["ohne_2020"] = dict(zip(("koennen", "t"), (newey(ohne)[0] * 252, newey(ohne)[1])))
    zus["jahr_2020"] = float(halte["netto"][halte.index.year == 2020].sum())

    # Beschreibung: Fünftel je Messwert, Stimmen, Widerspruch von MACD und RSI
    def tief(i):
        aus = {}
        for name, r in (("tag", R), ("monat", R20)):
            f = pd.concat([fuenftel(teile[t][0][i].loc[SCHNITT:], r[t].loc[SCHNITT:]) for t in ETFS], axis=1).mean(axis=1)
            aus[name] = [float(x) * (252 if name == "tag" else 252 / 20) for x in f]
        # Ohne Blick nach vorn: Rang nur gegen die letzten 250 Tage desselben ETFs. Nach der Nachrechnung ergänzt.
        f = []
        for t in ETFS:
            x = pd.concat([teile[t][0][i].rolling(250, min_periods=250).rank(pct=True).loc[SCHNITT:], R20[t].loc[SCHNITT:]], axis=1).dropna()
            f.append(x.iloc[:, 1].groupby(np.minimum((x.iloc[:, 0] * 5).astype(int), 4)).mean())
        aus["monat_ehrlich"] = [float(x) * 252 / 20 for x in pd.concat(f, axis=1).mean(axis=1)]
        return aus
    stimmen = sum(Q[i] for i in NAMEN).loc[SCHNITT:].where(zahl.loc[SCHNITT:] >= 0)
    st, rr, r2 = stimmen.stack(), R.loc[SCHNITT:].stack(), R20.loc[SCHNITT:].stack()
    y = pd.concat([st, rr, r2], axis=1, keys=["s", "tag", "monat"]).dropna()
    klasse = pd.cut(y["s"], [-1, 5, 9, 14, 18, 24], labels=["0–5", "6–9", "10–14", "15–18", "19–24"])
    votum = [{"stimmen": str(k), "anteil": float(len(g) / len(y)), "tag": float(g["tag"].mean() * 252), "monat": float(g["monat"].mean() * 252 / 20)} for k, g in y.groupby(klasse, observed=True)]
    beide = pd.concat([X["macd"], X["rsi"]], axis=1)
    macd_q, rsi_w = Q["macd"].loc[SCHNITT:], pd.DataFrame({t: teile[t][0]["rsi"] for t in ETFS}).loc[SCHNITT:]
    ueber70 = rsi_w > 70
    widerspruch = {"rang_macd_rsi": float(C.loc["macd", "rsi"]), "rang_trend_pendel": float(C.loc[list(TREND), list(PENDEL)].to_numpy().mean()), "kleinste": float(C.to_numpy().min()), "macd_kauft_wenn_rsi_ueberkauft": float(macd_q.where(ueber70).stack().mean()), "trend_kauft_wenn_rsi_ueberkauft": float(np.mean([Q[i].loc[SCHNITT:].where(ueber70).stack().mean() for i in TREND])), "tage_ueberkauft": float(ueber70.where(rsi_w.notna()).stack().mean())}
    fragen = [("gleich", sum(anteil[:2]), 2 / 3, sum(anteil[:2]) >= 2 / 3), ("einer", len(durch), 1, len(durch) >= 1), ("gemeinsam", zus["pruefung"]["t"], 2, zus["pruefung"]["koennen"] > 0 and zus["pruefung"]["t"] >= 2)]
    ja = [bool(f[3]) for f in fragen]
    print("Hauptkomponenten", [round(a, 3) for a in anteil[:6]], "wirksam", wirksam, "gewürfelt", zufall, "\nbestanden", durch, "ohne Kosten", durch_brutto, "andersherum", durch_anders, "\nRichtung", {i: round(x, 4) for i, x in ic.items()}, "\ngemeinsam", zus, "\n", widerspruch, votum, flush=True)
    monat = halte["netto"].groupby(halte.index.to_period("M")).sum().cumsum()
    return {
        "urteil": "haelt" if all(ja) else "kippt" if not ja[1] and not ja[2] else "teils",
        "kriterien": [{"text": a, "wert": float(b), "grenze": float(c), "erfuellt": bool(e)} for a, b, c, e in fragen],
        "zeit": {"start": str(start.date()), "ende": str(R.index[-1].date()), "etfs": len(ETFS), "tage_pruefung": int((R.index >= SCHNITT).sum())},
        "namen": NAMEN, "trend": list(TREND),
        "kennzahlen": {"tabelle": tab, "bestanden": durch, "bestanden_ohne_kosten": durch_brutto, "bestanden_andersherum": durch_anders, "anteil": anteil, "wirksam": wirksam, "anteil_gewuerfelt": zufall, "gemeinsam": zus, "richtung_suche": ic, "richtung_pruefung": ric, "widerspruch": widerspruch, "stimmen": votum},
        "bild": {"korrelation": [[round(float(x), 3) for x in z] for z in C.to_numpy()], "ladung": {i: [float(ladung[k, 0]), float(ladung[k, 1])] for k, i in enumerate(NAMEN)}, "fuenftel": {i: tief(i) for i in NAMEN}, "gemeinsam_ab": str(monat.index[0]), "gemeinsam": [float(x) for x in monat]},
    }


def koennen_klein(q: pd.DataFrame, r: pd.DataFrame, kosten: float = KOSTEN) -> pd.Series:
    """Wie koennen, aber ohne Mindestzahl an ETFs, für die Marktgruppen."""
    da = q.notna() & r.notna()
    q, r = q.where(da), r.where(da)
    n = da.sum(axis=1).replace(0, np.nan)
    return (((q - q.mean()) * r).sum(axis=1) - (q - q.shift(1).fillna(0.0)).abs().sum(axis=1) * kosten) / n


def kurse_irx() -> pd.Series:
    """Geldmarkt je Tag aus dem 13-Wochen-Zins."""
    return (w.yahoo("^IRX", False)["Close"] / 100 / 252).rename("cash")
