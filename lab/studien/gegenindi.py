"""Gegenrechnung Nr. 47 (Indikatoren), nur nach REGELN.md. Eigene Lehrbuch-Indikatoren aus gegenkern.py.

Lesarten, festgelegt vor dem ersten Lauf:
- Zeile = Signaltag t. Gehalten wird von der Eröffnung t+1 bis zur Eröffnung t+2. Der Tag t+1 entscheidet über Suche oder Prüfung.
- Können je ETF und Tag: (Quote - Mittel der Quote im Zeitraum) mal (Rendite - Geldmarkt) - Kosten. Jeden Tag Mittel über alle ETFs, die zählen.
- Ichimoku kauft über der Wolke (Oberkante). TRIX kauft über null. MACD kauft über der Signallinie. DMI: +DI über -DI. Stochastik: über drei Tage geglättetes %K.
- Donchian: Schluss über dem Hoch der 20 Tage davor, raus unter dem Tief der 10 Tage davor.
- Pendel sind Zustände: rein, sobald der Wert in der Zone liegt, raus, sobald er in der anderen liegt.
- Frage 1: Ränge je ETF innerhalb der Prüfzeit. Frage 3: Ränge und Schwellen nur aus den letzten 250 Tagen, heute eingeschlossen.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from . import gegenkern as g
from . import werkzeug as w

MARKT = {
    "USA": "SPY QQQ IWM DIA MDY".split(),
    "Sektoren": "XLK XLF XLE XLV XLI XLP XLU XLY XLB".split(),
    "Länder": "EWJ EWH EWU EWG EWQ EWA EWC EWZ EWY EWT EWW EWS EWP EWI EWL EWD EEM EFA FXI".split(),
    "Anleihen": "TLT IEF LQD HYG".split(),
    "Rohstoffe": "GLD SLV USO DBC".split(),
    "Immobilien": ["IYR"],
}
TREND = "sma200 golden ema macd supertrend sar ichimoku dmi aroon donchian roc trix obv cmf heikin".split()
PENDEL = "rsi14 stoch williams cci boll mfi stochrsi ultimate rsi2".split()
ALLE = TREND + PENDEL
VORLAUF, FENSTER, KOSTEN, NW = 260, 250, 5e-4, 10


def zustand(rein: pd.Series, raus: pd.Series) -> pd.Series:
    """1 ab rein, 0 ab raus, dazwischen wie gestern, am Anfang 0."""
    return pd.Series(np.where(rein, 1.0, np.where(raus, 0.0, np.nan)), rein.index).ffill().fillna(0.0)


def messen(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Messwerte (hoch heißt stark) und Quoten nach Lehrbuch, je Signaltag."""
    c, m, q = d.c, {}, {}
    m["sma200"] = c / g.sma(c, 200) - 1
    m["golden"] = g.sma(c, 50) / g.sma(c, 200) - 1
    m["ema"] = g.ema(c, 9) / g.ema(c, 21) - 1
    x, s = g.macd(c)
    m["macd"] = (x - s) / c
    r, linie = g.supertrend(d)
    m["supertrend"] = c / linie - 1
    sar, sr = g.parabolic(d)
    m["sar"] = c / sar - 1
    wo = g.ichimoku(d)
    oben, unten = np.maximum(wo["a"], wo["b"]), np.minimum(wo["a"], wo["b"])
    m["ichimoku"] = c / ((oben + unten) / 2) - 1
    p, mi, _ = g.dmi(d)
    m["dmi"] = p - mi
    auf, ab = g.aroon(d)
    m["aroon"] = auf - ab
    h20, l20 = d.h.rolling(20).max(), d.l.rolling(20).min()
    m["donchian"] = (c - l20) / (h20 - l20).where(h20 > l20)
    m["roc"] = c / c.shift(12) - 1
    m["trix"] = g.trix(c)
    o = g.obv(d)
    m["obv"] = (o - g.sma(o, 20)) / d.v.rolling(20).mean().replace(0, np.nan)
    m["cmf"] = g.cmf(d)
    ho, hc = g.heikin(d)
    m["heikin"] = (hc - ho) / c
    for n in ("sma200", "golden", "ema", "macd", "dmi", "aroon", "roc", "trix", "obv", "cmf", "heikin"):
        q[n] = (m[n] > 0).astype(float)
    q["supertrend"], q["sar"], q["ichimoku"] = (r > 0).astype(float), (sr > 0).astype(float), (c > oben).astype(float)
    q["donchian"] = zustand(c > d.h.rolling(20).max().shift(), c < d.l.rolling(10).min().shift())
    m["rsi14"], m["rsi2"], m["stochrsi"] = g.rsi(c, 14), g.rsi(c, 2), g.stochrsi(c)
    m["stoch"], m["williams"], m["cci"], m["mfi"], m["ultimate"] = g.stochastik(d)[0], g.williams(d), g.cci(d), g.mfi(d), g.ultimate(d)
    u, _, ob = g.bollinger(c)
    m["boll"] = (c - u) / (ob - u).where(ob > u)
    for n, (lo, hi) in {"rsi14": (30, 70), "stoch": (20, 80), "williams": (-80, -20), "cci": (-100, 100), "boll": (0, 1), "mfi": (20, 80), "stochrsi": (20, 80), "ultimate": (30, 70), "rsi2": (10, 90)}.items():
        q[n] = zustand(m[n] < lo, m[n] > hi)
    return pd.DataFrame(m)[ALLE], pd.DataFrame(q)[ALLE]


def aufbereiten(daten: dict[str, pd.DataFrame], zins: pd.Series) -> dict:
    """Alles auf einen Kalender. Renditen liegen auf dem Signaltag t."""
    kal = pd.DatetimeIndex(sorted(set().union(*[set(d.index) for d in daten.values()])))
    m, q, r, rc, zahl = {}, {}, {}, {}, {}
    z = zins.reindex(kal.union(zins.index)).ffill().reindex(kal) / 100
    tage = pd.Series(kal, kal).diff().dt.days
    geld = (z.shift(1) * tage / 365).fillna(0.0)  # Zins vom Vortag bis heute
    for e, d in daten.items():
        a, b = messen(d)
        gut = np.arange(len(d)) >= VORLAUF
        m[e], q[e] = a.reindex(kal), b.reindex(kal)
        oo = d.o / d.o.shift() - 1
        r[e] = (oo.shift(-2)).where(gut).reindex(kal)
        rc[e] = (d.c.shift(-1) / d.c - 1).where(gut).reindex(kal)
        zahl[e] = pd.Series(gut, d.index).reindex(kal, fill_value=False)
    n = pd.DataFrame(zahl).sum(axis=1)
    start = n.index[n >= 10][0]
    return {"kal": kal, "m": m, "q": q, "r": pd.DataFrame(r), "rc": pd.DataFrame(rc), "geld2": geld.shift(-2), "geld1": geld.shift(-1),
            "handel": pd.Series(kal, kal).shift(-1), "start": start, "dabei": pd.DataFrame(zahl)}


def tafel(t: dict, n: str) -> pd.DataFrame:
    return pd.DataFrame({e: x[n] for e, x in t["q"].items()})


def maske(t: dict, von, bis) -> np.ndarray:
    h = t["handel"]
    return ((h >= pd.Timestamp(von)) & (h <= pd.Timestamp(bis)) & (t["kal"] >= t["start"])).to_numpy()


def koennen(q: pd.DataFrame, r: pd.DataFrame, geld: pd.Series, ok: np.ndarray, kosten: float = KOSTEN, mittel: str = "zeitraum", vorher: np.ndarray | None = None) -> pd.DataFrame:
    """Können je Tag und ETF (noch nicht gemittelt). Kosten auf jede Änderung der Quote, auch am ersten Tag gegen den Vortag."""
    ex = r.sub(geld, axis=0).where(q.notna())
    wechsel = q.fillna(0).diff().abs().fillna(0)
    qo, exo = q[ok], ex[ok]
    da = exo.notna()
    if mittel == "zeitraum":
        mq = qo.where(da).mean()
    elif mittel == "vorher":
        mq = q[vorher].where(ex[vorher].notna()).mean()
    else:  # nur Vergangenheit
        mq = q.where(ex.notna()).expanding(60).mean().shift(1)[ok]
    return ((qo - mq) * exo - kosten * wechsel[ok]).where(da)


def zeile(x: pd.DataFrame) -> dict:
    s = x.mean(axis=1).dropna()
    m, t = g.nw(s, NW)
    return {"jahr": m * 252, "t": t, "tage": len(s)}


def bh(p: np.ndarray, a: float = .10) -> int:
    s = np.sort(p)
    k = np.flatnonzero(s <= a * np.arange(1, len(s) + 1) / len(s))
    return int(k[-1] + 1) if len(k) else 0


def richtung(t: dict, ok: np.ndarray, etfs: list[str]) -> pd.Series:
    """Mittlere Rangkorrelation Messwert gegen die nächste Rendite von Eröffnung zu Eröffnung."""
    return pd.DataFrame({e: t["m"][e][ok].corrwith(t["r"][e][ok], method="spearman") for e in etfs}).mean(axis=1)


def rang250(x: pd.DataFrame) -> pd.DataFrame:
    return x.rolling(FENSTER, min_periods=FENSTER).rank(pct=True)


def gesamt(t: dict, ric: pd.Series, raenge: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Quote der Regel aus Frage 3 und der Gesamtwert, je ETF auf dessen eigenen Handelstagen."""
    q, wert = {}, {}
    vz = np.sign(ric)
    for e, r in raenge.items():
        x = ((r - .5) * vz).mean(axis=1).where(r.notna().all(axis=1)).dropna()
        hi, mi = x.rolling(FENSTER, min_periods=FENSTER).quantile(.8), x.rolling(FENSTER, min_periods=FENSTER).median()
        k = zustand((x >= hi) & hi.notna(), x < mi).where(hi.notna())
        q[e], wert[e] = k.reindex(t["kal"]), x.reindex(t["kal"])
    return pd.DataFrame(q), pd.DataFrame(wert)


def verschieben(q: pd.DataFrame, r: pd.DataFrame, geld: pd.Series, ok: np.ndarray, zuege: int = 1000, seed: int = 7) -> np.ndarray:
    """Zufallsprobe: Quoten aller ETFs gemeinsam im Kreis verschoben. Gemeinsame Bewegung und Quote bleiben, das Timing geht verloren. Vor Kosten, pro Jahr."""
    ex = r.sub(geld, axis=0).where(q.notna())[ok]
    da = ex.notna()
    a = (q[ok] - q[ok].where(da).mean()).where(da).fillna(0).to_numpy()
    b, n = ex.fillna(0).to_numpy(), da.sum(axis=1).to_numpy()
    a, b = a[n > 0], (b[n > 0] / n[n > 0][:, None])  # die letzten Tage haben noch keine Rendite
    s = np.random.default_rng(seed).integers(60, len(a) - 60, zuege)
    return np.array([(np.roll(a, k, axis=0) * b).sum() for k in s]) / len(a) * 252


def frage3(t: dict, raenge: dict, such, pruef, etfs: list[str], r=None, geld=None, kosten=KOSTEN, verzug=0, mittel="zeitraum") -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.Series]:
    ric = richtung(t, such, etfs)
    q, _ = gesamt(t, ric, {e: raenge[e] for e in etfs})
    r = (t["r"] if r is None else r)[etfs]
    x = koennen(q.shift(verzug), r, t["geld2"] if geld is None else geld, pruef, kosten, mittel, such)
    return zeile(x), x, q, ric


def rechnen() -> dict:
    etfs = [e for v in MARKT.values() for e in v]
    daten = {e: g.tageskurse(e) for e in etfs}
    zins = w.yahoo("^IRX", False)["Close"]
    return auswerten(daten, zins)


def auswerten(daten: dict, zins: pd.Series) -> dict:
    etfs = list(daten)
    gruppe = {e: k for k, v in MARKT.items() for e in v}
    t = aufbereiten(daten, zins)
    ende = t["kal"][-1]
    such, pruef = maske(t, "1980", "2012-12-31"), maske(t, "2013-01-01", ende)
    print("Start", t["start"].date(), "Ende", ende.date(), "Suchtage", such.sum(), "Prüftage", pruef.sum(), flush=True)
    # Frage 1
    zr = pd.concat([t["m"][e][pruef].rank(pct=True) for e in etfs]).dropna()
    k = zr.corr()
    ew = np.sort(np.linalg.eigvalsh(k))[::-1]
    raenge = {e: rang250(t["m"][e].dropna(how="all")) for e in etfs}
    k250 = pd.concat([raenge[e].reindex(t["kal"])[pruef] for e in etfs]).dropna().corr()
    ew250 = np.sort(np.linalg.eigvalsh(k250))[::-1]
    # Frage 2
    tab, q_alle, null_max = {}, {}, None
    for n in ALLE:
        q = q_alle[n] = tafel(t, n)
        x = koennen(q, t["r"], t["geld2"], pruef)
        s = x.mean(axis=1)
        z = {"such": zeile(koennen(q, t["r"], t["geld2"], such)), "pruef": zeile(x), "ohne_kosten": zeile(koennen(q, t["r"], t["geld2"], pruef, 0.0)),
             "schluss": zeile(koennen(q, t["rc"], t["geld1"], pruef)), "schluss_ohne": zeile(koennen(q, t["rc"], t["geld1"], pruef, 0.0)),
             "quote": float(q[pruef].where(t["r"][pruef].notna()).stack().mean()), "wechsel_jahr": float(q[pruef].diff().abs().mean(axis=1).mean() * 252),
             "jahre": {str(j): float(v) for j, v in s.groupby(t["handel"][s.index].dt.year.astype(int)).sum().items()},
             "gruppen": {a: zeile(x[b]) for a, b in MARKT.items()},
             "quote_vorher": zeile(koennen(q, t["r"], t["geld2"], pruef, mittel="vorher", vorher=such)), "quote_laufend": zeile(koennen(q, t["r"], t["geld2"], pruef, mittel="laufend"))}
        z["p"] = float(1 - norm.cdf(z["pruef"]["t"]))
        nul = verschieben(q, t["r"], t["geld2"], pruef)
        z["zufall_p"] = float((nul >= z["ohne_kosten"]["jahr"]).mean())
        st = nul / nul.std()
        null_max = st if null_max is None else np.maximum(null_max, st)
        z["zufall_z"] = float(z["ohne_kosten"]["jahr"] / nul.std())
        tab[n] = z
        print(n, {a: round(z[a]["t"], 2) for a in ("such", "pruef", "ohne_kosten")}, flush=True)
    p = np.array([tab[n]["p"] for n in ALLE])
    treffer = bh(p)
    # Frage 3
    haupt, x3, q3, ric = frage3(t, raenge, such, pruef, etfs)
    nul3 = verschieben(q3, t["r"], t["geld2"], pruef)
    s3 = x3.mean(axis=1).dropna()
    jahr3 = t["handel"][s3.index].dt.year.astype(int)
    q3n = q3[pruef]
    o3 = lambda **kw: frage3(t, raenge, such, pruef, etfs, **kw)[0]
    us, uss = MARKT["USA"], MARKT["USA"] + MARKT["Sektoren"]
    gegen = {"ohne_kosten": o3(kosten=0.0), "kosten_10bp": o3(kosten=1e-3), "eine_eroeffnung_spaeter": o3(verzug=1), "spaeter_ohne_kosten": o3(verzug=1, kosten=0.0), "selber_schluss": o3(r=t["rc"], geld=t["geld1"]),
             "nur_usa5": frage3(t, raenge, such, pruef, us)[0], "nur_usa14": frage3(t, raenge, such, pruef, uss)[0], "usa14_ohne_kosten": frage3(t, raenge, such, pruef, uss, kosten=0.0)[0],
             "usa14_richtung_alle": zeile(x3[uss]), "quote_vorher": o3(mittel="vorher"), "quote_laufend": o3(mittel="laufend")}
    for j in (2010, 2015):
        a, b = maske(t, "1980", f"{j}-12-31"), maske(t, f"{j + 1}-01-01", ende)
        gegen[f"trennung_{j}"] = frage3(t, raenge, a, b, etfs)[0]
        gegen[f"trennung_{j}_richtung"] = {n: float(np.sign(v)) for n, v in frage3(t, raenge, a, b, etfs)[3].items()}
    gegen["trennung_2010_bis_2012"] = zeile(frage3(t, raenge, maske(t, "1980", "2010-12-31"), maske(t, "2011-01-01", "2012-12-31"), etfs)[1])
    gegen["ohne_jahr"] = {str(j): dict(zip(("jahr", "t"), (lambda a: (a[0] * 252, a[1]))(g.nw(s3[jahr3 != j], NW)))) for j in sorted(set(jahr3))}
    gegen["ohne_gruppe"] = {a: zeile(x3[[e for e in x3 if gruppe[e] != a]]) for a in MARKT}
    gegen["gruppen"] = {a: zeile(x3[b]) for a, b in MARKT.items()}
    top = s3.abs().sort_values(ascending=False).index
    gegen["ohne_10_staerkste_tage"] = dict(zip(("tag", "t"), g.nw(s3.drop(s3.sort_values(ascending=False).index[:10]), NW)))
    gegen["ohne_20_groesste_tage"] = dict(zip(("tag", "t"), g.nw(s3.drop(top[:20]), NW)))
    # gemeinsame Bewegung: falscher t-Wert, wenn man alle ETF-Tage als unabhängig zählt
    alle = x3.stack().dropna()
    gegen["t_alle_unabhaengig"] = float(alle.mean() / alle.std(ddof=1) * np.sqrt(len(alle)))
    gegen["t_einfach_tagesmittel"] = float(s3.mean() / s3.std(ddof=1) * np.sqrt(len(s3)))
    gegen["t_nw_lags"] = {str(l): g.nw(s3, l)[1] for l in (0, 5, 10, 20, 40, 60)}
    mon = s3.groupby(t["handel"][s3.index].dt.to_period("M")).sum()
    gegen["t_monate"] = float(mon.mean() / mon.std(ddof=1) * np.sqrt(len(mon)))
    kreuz = x3.corr(min_periods=500).to_numpy()
    gegen["mittlere_korrelation_etfs"] = float(kreuz[np.triu_indices_from(kreuz, 1)].mean())
    gegen["zufall_p"], gegen["zufall_z"] = float((nul3 >= gegen["ohne_kosten"]["jahr"]).mean()), float(gegen["ohne_kosten"]["jahr"] / nul3.std())
    # Alpha gegen dasselbe Körbchen ohne Timing
    ex = t["r"].sub(t["geld2"], axis=0)[pruef]
    dep = (q3n * ex).where(ex.notna() & q3n.notna()).mean(axis=1) - KOSTEN * q3.fillna(0).diff().abs()[pruef].where(ex.notna()).mean(axis=1)
    mk = ex.where(q3n.notna()).mean(axis=1)
    y, xx = dep.dropna(), mk[dep.dropna().index]
    beta = float(np.cov(y, xx)[0, 1] / xx.var())
    am, at = g.nw(y - beta * xx, NW)
    gegen["alpha"] = {"beta": beta, "jahr": am * 252, "t": at, "depot_jahr": float(y.mean() * 252), "korb_jahr": float(xx.mean() * 252), "sharpe_depot": float(y.mean() / y.std() * 252**.5), "sharpe_korb": float(xx.mean() / xx.std() * 252**.5)}
    gegen["quote"], gegen["wechsel_jahr"] = float(q3n.stack().mean()), float(q3n.diff().abs().mean(axis=1).mean() * 252)
    # Fünftel nach Messwert: Ränge aus der ganzen Prüfzeit gegen Ränge aus den letzten 250 Tagen
    fuenf = {}
    for n in ALLE:
        rr = ex
        a = pd.DataFrame({e: t["m"][e][n][pruef].rank(pct=True) for e in etfs})
        b = pd.DataFrame({e: raenge[e][n].reindex(t["kal"])[pruef] for e in etfs})
        fuenf[n] = {k_: [float(rr.where((v > i / 5) & (v <= (i + 1) / 5)).stack().mean() * 1e4) for i in range(5)] for k_, v in (("ganz", a), ("250", b))}
    f1, f2, f3 = float(ew[:2].sum() / ew.sum()) >= 2 / 3, treffer > 0 and any(tab[n]["pruef"]["jahr"] > 0 for n in ALLE), haupt["jahr"] > 0 and haupt["t"] >= 2
    return {
        "urteil": "haelt" if f1 and f2 and f3 else ("kippt" if not f2 and not f3 else "teils"), "von": "2013-01-01", "bis": str(ende.date()), "start": str(t["start"].date()),
        "frage1": {"ja": f1, "anteil2": float(ew[:2].sum() / ew.sum()), "anteile": (ew / ew.sum())[:6].tolist(), "anteil2_rang250": float(ew250[:2].sum() / ew250.sum()), "macd_rsi": float(k.loc["macd", "rsi14"]), "mittel": float(k.to_numpy()[np.triu_indices(24, 1)].mean())},
        "frage2": {"ja": f2, "bh_treffer": treffer, "kleinstes_p": float(p.min()), "bestes_t": max((tab[n]["pruef"]["t"], n) for n in ALLE), "zufall_max95": float(np.quantile(null_max, .95)), "zufall_max90": float(np.quantile(null_max, .9))},
        "frage3": {"ja": f3, **haupt, "jahre": {str(a): float(b) for a, b in s3.groupby(jahr3).sum().items()}, "richtung": ric.to_dict()},
        "gegenproben": gegen, "tabelle": tab, "fuenftel": fuenf,
        "etf_ab": {e: str(d.index[0].date()) for e, d in daten.items()},
        "null_umsatz": {e: int((d.v <= 0).sum()) for e, d in daten.items() if (d.v <= 0).any()},
        "eroeffnung_auffaellig": {e: int(((d.o == d.c.shift()) & (d.index >= "2003")).sum()) for e, d in daten.items()},
    }
