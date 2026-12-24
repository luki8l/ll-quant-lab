"""Gegenrechnung Nr. 48 (VWAP), nur nach REGELN.md.

Lesarten, festgelegt vor dem ersten Lauf:
- Eine Minute zählt mit ihrem Beginn (9:30 bis 15:59). Das Signal der Minute m entsteht aus Kursen und Umsatz bis zu ihrem Ende, gehandelt wird zur Eröffnung der nächsten vorhandenen Minute.
- Schluss genau auf der Linie: Position bleibt. Vor dem ersten Signal keine Position. Ausstieg zum Schluss der letzten Minute vor 16 Uhr.
- Voller Einsatz je Trade, Gewinne laufen von Trade zu Trade weiter. Kosten je Weg: (0,005 + 0,0005) Dollar geteilt durch den Kurs beim Handel.
- Tag zählt ab 300 Minuten, halbe Handelstage fallen weg. t-Wert: Newey-West mit zehn Tagen, daneben der einfache.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import gegenkern as g
from . import werkzeug as w
from .schlussdruck import KURZ

ANDERE = "SPY IWM DIA EEM GLD TLT".split()
SPANNE, GEBUEHR = .005, .0005
HALB = set(KURZ) | {pd.Timestamp("2026-11-27"), pd.Timestamp("2026-12-24")}
VON, BIS = pd.Timestamp("2016-01-01"), pd.Timestamp("2026-10-31")
PAPER = (pd.Timestamp("2018-01-01"), pd.Timestamp("2023-09-30"))


def tage(d: pd.DataFrame) -> pd.DataFrame:
    """Nur Handelszeit, nur ganze Tage mit mindestens 300 Minuten."""
    d = d[(d.m >= 570) & (d.m < 960) & (d.tag >= VON) & (d.tag <= BIS)]
    n = d.groupby("tag").m.transform("size")
    return d[(n >= 300) & ~d.tag.isin(list(HALB))].reset_index(drop=True)


def linie(d: pd.DataFrame, art: str = "vwap") -> pd.Series:
    x = (d.h + d.l + d.c) / 3
    k = d.tag
    if art == "eroeffnung":
        return d.o.groupby(k).transform("first")
    if art == "einfach":
        return x.groupby(k).cumsum() / (d.groupby("tag").cumcount() + 1)
    v = d.v.groupby(k).cumsum()
    return (x * d.v).groupby(k).cumsum() / v.where(v > 0)


def positionen(d: pd.DataFrame, li: pd.Series, verzug: int = 1, seite: str = "beide") -> np.ndarray:
    """Position, die ab der Eröffnung der Minute gehalten wird."""
    s = pd.Series(np.sign(d.c - li), d.index).replace(0, np.nan)
    p = s.groupby(d.tag).ffill().groupby(d.tag).shift(verzug).fillna(0.0)
    if seite == "long":
        p = p.clip(lower=0)
    if seite == "short":
        p = p.clip(upper=0)
    return p.to_numpy()


def trades(d: pd.DataFrame, p: np.ndarray, preis: np.ndarray | None = None) -> pd.DataFrame:
    """Zusammenhängende Strecken gleicher Position je Tag: Einstieg, Ausstieg, Seite. preis: Handelskurs je Minute, sonst die Eröffnung."""
    px = d.o.to_numpy() if preis is None else preis
    tag = d.tag.to_numpy()
    neu = np.r_[True, (tag[1:] != tag[:-1]) | (p[1:] != p[:-1])]
    a = np.flatnonzero(neu)
    e = np.r_[a[1:], len(d)]
    tagende = np.r_[tag[1:] != tag[:-1], True]
    letzter = tagende[e - 1]
    aus = np.where(letzter, d.c.to_numpy()[e - 1], px[np.minimum(e, len(d) - 1)])
    x = pd.DataFrame({"tag": tag[a], "seite": p[a], "ein": px[a], "aus": aus, "m": d.m.to_numpy()[a], "schluss": letzter})
    return x[x.seite != 0].reset_index(drop=True)


def tagesrendite(x: pd.DataFrame, alle: pd.DatetimeIndex, je_aktie: float) -> pd.Series:
    # 1/ein Aktien je Dollar Einsatz, hin und zurück dieselbe Stückzahl
    r = x.seite * (x.aus / x.ein - 1) - 2 * je_aktie / x.ein
    return np.expm1(np.log1p(r).groupby(x.tag).sum()).reindex(alle).fillna(0.0)


def zahl(r: pd.Series) -> dict:
    r = r.dropna()
    m, t = g.nw(r, 10)
    nav = (1 + r).cumprod()
    return {"bp_tag": m * 1e4, "t": t, "t_einfach": float(r.mean() / r.std(ddof=1) * len(r)**.5), "tage": len(r), "sharpe": float(r.mean() / r.std(ddof=1) * 252**.5),
            "endwert": float(nav.iloc[-1]), "maxdd": float((nav / nav.cummax().clip(lower=1) - 1).min()), "jahr": float(nav.iloc[-1] ** (252 / len(r)) - 1)}


def pruefen(sym: str, roh: pd.DataFrame, d: pd.DataFrame) -> dict:
    """Stimmen Zeitzone, Umsatz und Kurse? Vergleich mit Yahoo, nur Kennzahlen."""
    y = w.yahoo(sym, False)
    yv = g.tageskurse(sym).v
    x = roh[(roh.m >= 570) & (roh.m < 960)]
    gt = d.groupby("tag")
    k = pd.DataFrame({"c": gt.c.last(), "o": gt.o.first(), "h": gt.h.max(), "l": gt.l.min(), "v": gt.v.sum(), "erste": gt.m.first(), "letzte": gt.m.last()}).join(y, how="left").join(yv.rename("yv"))
    prof = x.groupby("m").v.sum() / x.v.sum()
    sommer, winter = x[x.tag.dt.month.isin([6, 7, 8])], x[x.tag.dt.month.isin([12, 1, 2])]
    spitze = lambda z: [int(i) for i in z.groupby("m").v.mean().sort_values(ascending=False).index[:3]]
    jahr = k.index.year
    return {"von": str(k.index[0].date()), "bis": str(k.index[-1].date()), "tage": len(k), "minuten_mittel": float(gt.size().mean()), "erste_minute_570": float((k.erste == 570).mean()), "letzte_minute_959": float((k.letzte == 959).mean()),
            "kerzen_ausserhalb": float(1 - len(x) / len(roh)), "umsatz_anteil_570": float(prof.get(570, 0)), "umsatz_anteil_959": float(prof.get(959, 0)), "spitze_sommer": spitze(sommer), "spitze_winter": spitze(winter),
            "umsatz_null_minuten": float((d.v <= 0).mean()), "umsatz_gegen_yahoo": {str(j): float((k.v / k.yv)[jahr == j].median()) for j in sorted(set(jahr))},
            "schluss_gegen_yahoo_bp": {str(j): float(((k.c / k.Close - 1).abs() * 1e4)[jahr == j].median()) for j in sorted(set(jahr))}, "eroeffnung_gegen_yahoo_bp": float(((k.o / k.Open - 1).abs() * 1e4).median()),
            "hoch_gegen_yahoo_bp": float(((k.h / k.High - 1).abs() * 1e4).median()), "yahoo_tage_ohne_minuten": int(((y.index >= k.index[0]) & (y.index <= k.index[-1]) & ~y.index.isin(k.index)).sum())}


def handelbar(d: pd.DataFrame, x: pd.DataFrame, p: np.ndarray) -> dict:
    """Wie weit liegt die Eröffnung der nächsten Minute vom Schluss der Signalminute weg, in Handelsrichtung? Positiv heißt teurer."""
    vor = d.c.shift(1).to_numpy()
    tag = d.tag.to_numpy()
    wechsel = np.r_[False, (p[1:] != p[:-1]) & (tag[1:] == tag[:-1])] & (p != 0)
    ri = p[wechsel]
    o, c, vc = d.o.to_numpy()[wechsel], d.c.to_numpy()[wechsel], vor[wechsel]
    return {"wechsel": int(wechsel.sum()), "sprung_cent": float((ri * (o - vc)).mean() * 100), "sprung_betrag_cent": float(np.abs(o - vc).mean() * 100), "in_der_minute_cent": float((ri * (c - o)).mean() * 100),
            "gleicher_kurs": float((np.abs(o - vc) < 1e-9).mean()), "halbe_spanne_minute_cent": float(((d.h - d.l).to_numpy()[wechsel]).mean() * 50)}


def lauf(d: pd.DataFrame, art="vwap", verzug=1, seite="beide", je_aktie=SPANNE + GEBUEHR, preis=None) -> pd.Series:
    x = trades(d, positionen(d, linie(d, art), verzug, seite), preis)
    return tagesrendite(x, pd.DatetimeIndex(d.tag.unique()), je_aktie)


def bericht(d: pd.DataFrame) -> dict:
    alle = pd.DatetimeIndex(d.tag.unique())
    frisch = (alle < PAPER[0]) | (alle > PAPER[1])
    p = positionen(d, linie(d))
    x = trades(d, p)
    r = tagesrendite(x, alle, SPANNE + GEBUEHR)
    r0 = tagesrendite(x, alle, 0.0)
    teil = {"ganz": np.ones(len(alle), bool), "frisch": frisch, "vor_paper": alle < PAPER[0], "nach_paper": alle > PAPER[1], "paper": ~frisch}
    aus = {"netto": {k: zahl(r[m]) for k, m in teil.items() if m.sum() > 30}, "brutto": {k: zahl(r0[m]) for k, m in teil.items() if m.sum() > 30}}
    kosten = {"0.05": .0005, "0.55": .0055, "0.30": .003, "1.05": .0105, "1.55": .0155}
    aus["kosten_cent"] = {k: {a: zahl(tagesrendite(x, alle, v)[teil[a]]) for a in ("ganz", "frisch", "paper")} for k, v in kosten.items()}
    # Kostengrenze: Cent je Aktie und Weg, bei dem das Mittel null wird
    grenze = {}
    for a in ("ganz", "frisch", "paper", "vor_paper", "nach_paper"):
        lo, hi = 0.0, .05
        if tagesrendite(x, alle, 0)[teil[a]].mean() <= 0:
            grenze[a] = 0.0
            continue
        for _ in range(30):
            mi = (lo + hi) / 2
            lo, hi = (mi, hi) if tagesrendite(x, alle, mi)[teil[a]].mean() > 0 else (lo, mi)
        grenze[a] = lo * 100
    aus["kostengrenze_cent"] = grenze
    aus["trades_tag"] = float(len(x) / len(alle))
    aus["brutto_bp_je_runde"] = float((x.seite * (x.aus / x.ein - 1)).mean() * 1e4)
    aus["treffer"] = float((x.seite * (x.aus / x.ein - 1) > 0).mean())
    aus["jahre"] = {str(j): {"netto": float((1 + r[alle.year == j]).prod() - 1), "brutto": float((1 + r0[alle.year == j]).prod() - 1), "netto_bp": float(r[alle.year == j].mean() * 1e4), "trades": float((x.tag.dt.year == j).sum() / max((alle.year == j).sum(), 1))} for j in sorted(set(alle.year))}
    sr = lambda z: z.sort_values(ascending=False)
    aus["ohne_beste"] = {f"{n}_{a}": zahl(r[teil[a]].drop(sr(r[teil[a]]).index[:n])) for n in (5, 10, 20) for a in ("frisch", "paper", "ganz") if teil[a].sum() > 100}
    aus["ohne_jahr"] = {str(j): zahl(r[frisch & (alle.year != j)]) for j in sorted(set(alle[frisch].year))}
    aus["handelbar"] = {"ganz": handelbar(d, x, p)}
    dn = d[(d.tag < PAPER[0]) | (d.tag > PAPER[1])].reset_index(drop=True)
    aus["handelbar"]["frisch"] = handelbar(dn, None, positionen(dn, linie(dn)))
    mitte = ((d.h + d.l + d.c) / 3).to_numpy()
    var = {"eine_minute_spaeter": dict(verzug=2), "zum_schluss_der_naechsten_minute": dict(preis=d.c.to_numpy()), "zum_mittel_der_naechsten_minute": dict(preis=mitte), "nur_long": dict(seite="long"), "nur_short": dict(seite="short"), "einfach": dict(art="einfach"), "eroeffnung": dict(art="eroeffnung")}
    # Zum Vergleich, nicht handelbar: Fill zum Schluss der Signalminute
    vor = d.c.groupby(d.tag).shift(1).fillna(d.o).to_numpy()
    var["zum_schluss_der_signalminute"] = dict(preis=vor)
    aus["varianten"] = {}
    for k, kw in var.items():
        a, b = lauf(d, **kw), lauf(d, je_aktie=0.0, **kw)
        aus["varianten"][k] = {"netto": {q: zahl(a[teil[q]]) for q in ("ganz", "frisch", "paper")}, "brutto": {q: zahl(b[teil[q]]) for q in ("ganz", "frisch", "paper")}}
    return aus, r, r0


def rechnen() -> dict:
    roh = {}
    for e in ["QQQ", *ANDERE]:
        roh[e] = g.minutenkurse(e)
        print(e, len(roh[e]), roh[e].tag.min().date(), roh[e].tag.max().date(), flush=True)
    return auswerten(roh, True)


def auswerten(roh: dict, yahoo: bool) -> dict:
    d = {e: tage(x) for e, x in roh.items()}
    aus, netto, brutto = {}, {}, {}
    for e in d:
        aus[e], netto[e], brutto[e] = bericht(d[e])
        if yahoo:
            aus[e]["daten"] = pruefen(e, roh[e], d[e])
        print(e, w.rund(aus[e]["netto"]["ganz"]), flush=True)
    korb, korb0 = pd.DataFrame({e: netto[e] for e in ANDERE}), pd.DataFrame({e: brutto[e] for e in ANDERE})
    a, b = korb.mean(axis=1), korb0.mean(axis=1)
    q1, q2 = aus["QQQ"]["netto"]["frisch"], zahl(a)
    f1, f2 = q1["bp_tag"] > 0 and q1["t"] >= 2, q2["bp_tag"] > 0 and q2["t"] >= 2
    return {"urteil": "haelt" if f1 and f2 else ("teils" if f1 or f2 else "kippt"), "von": str(a.index[0].date()), "bis": str(a.index[-1].date()),
            "frage1": {"ja": bool(f1), **q1}, "frage2": {"ja": bool(f2), **q2, "ohne_kosten": zahl(b), "alle_sechs_tage": int(korb.notna().all(axis=1).sum()),
                                                      "jahre": {str(j): float(v * 1e4) for j, v in a.groupby(a.index.year).mean().items()}, "ohne_etf": {e: zahl(korb.drop(columns=e).mean(axis=1)) for e in ANDERE}, "ohne_jahr": {str(j): zahl(a[a.index.year != j]) for j in sorted(set(a.index.year))}},
            "etfs": aus}
