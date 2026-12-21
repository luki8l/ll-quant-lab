"""Gegenrechnung zu Studie 36 (IBS): Kaufen, wenn der Tag ganz unten schließt? Nur nach REGELN.md Nr. 36, eigener Code.

Pagonidis (2013) gegen Kinlay (2019). Tageskurse von Yahoo, im Ergebnis nur Kennzahlen.

Lesarten, festgelegt vor dem ersten Lauf mit echten Daten:
- Kalender: alle Tage, an denen mindestens ein ETF eine Zeile hat. Eine Rendite gibt es nur von einem Kalendertag zum nächsten,
  fehlt bei einem ETF eine Zeile, hat er dort keine Rendite und kein Signal.
- IBS = (Schluss - Tief) / (Hoch - Tief), nur wenn Hoch > Tief. Nicht abgeschnitten (für die Schwellen egal), Werte außerhalb 0..1 gezählt.
- Signaltag t, Renditetag t+1. Fenster nach dem Renditetag: vor bis 12.05.2013, nach ab 13.05.2013.
- Depot: an Tag t zählen die ETFs mit IBS an t und Rendite an t+1 (bei der Eröffnungsvariante: Rendite Eröffnung bis Schluss an t+1).
  Jeder bekommt 1/N, ohne Signal liegt sein Teil in Cash ohne Zins.
- Kosten Schluss zu Schluss: 5 bp auf den Anteil beim Einstieg (kein Signal am Vortag) und beim Ausstieg (kein Signal am Folgetag),
  beide im Renditetag gebucht. Durchgehend im Signal: kein Handel, auch wenn sich 1/N ändert.
- Eröffnungsvariante: Einstieg zur Eröffnung von t+1, Ausstieg zum Schluss von t+1, also 10 bp je Signaltag.
- Verkaufsseite: dieselbe Rechnung mit umgekehrtem Vorzeichen.
- Kaufen und Halten: dieselben ETFs wie im Depot an t (jeder 1/N, voll investiert), ohne Kosten. Frage 2 vergleicht damit.
- Rendite p. a. geometrisch mit 252 Tagen, Sharpe = Mittel / Std (ddof 1) mal Wurzel 252, t nach Newey-West (Bartlett, 6 Lags, Nenner n),
  größter Verlust auf der Wertkurve ab Startwert 1.
- t-Grenze 2 wie in Nr. 36 festgeschrieben (nicht die 3 aus dem Kopf der vierten Runde).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .werkzeug import yahoo

ETFS = ["QQQ", "IWM", "EWJ", "EWH", "FXI", "EWU", "EWG", "EWQ", "EWP", "EWA", "EPI", "EWD", "EWS", "EWI", "EWY"]
BP = 1e-4
KOSTEN = 5.0  # bp pro Weg
GRENZE = pd.Timestamp("2013-05-12")  # vor: Renditetag bis hier, nach: ab dem 13.05.2013
QP_BIS = pd.Timestamp("2026-10-16")  # letzter Tag bei Quantpedia
SCHWELLEN = {"10": (.10, .90), "20": (.20, .80)}


# --- Bausteine ----------------------------------------------------------------------------------------------------------

def tafeln(kurse: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Open, High, Low, Close je ETF nebeneinander auf dem gemeinsamen Kalender, ohne Auffüllen."""
    tage = pd.DatetimeIndex(sorted(set().union(*[set(d.index) for d in kurse.values()])))
    return {f: pd.DataFrame({t: d[f] for t, d in kurse.items()}).reindex(tage) for f in ("Open", "High", "Low", "Close")}


def ibs(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    spanne = t["High"] - t["Low"]
    return ((t["Close"] - t["Low"]) / spanne).where(spanne > 0)


def renditen(t: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Schluss zu Schluss und Eröffnung zu Schluss, je am Renditetag."""
    c, o = t["Close"], t["Open"]
    schluss = c / c.shift(1) - 1
    tag = (c / o - 1).where(o > 0)
    return schluss, tag


def nw_t(x: pd.Series, lags: int = 6) -> float:
    """t-Wert des Mittels, Newey-West mit Bartlett-Gewichten."""
    x = pd.Series(x, dtype=float).dropna()
    n = len(x)
    if n < 3:
        return float("nan")
    e = x - x.mean()
    s = float((e * e).sum()) / n
    for j in range(1, lags + 1):
        s += 2 * (1 - j / (lags + 1)) * float((e * e.shift(j)).sum()) / n
    return float(x.mean() / math.sqrt(s / n)) if s > 0 else float("nan")


def kennz(r: pd.Series) -> dict:
    r = pd.Series(r, dtype=float)
    n = len(r)
    if n < 3:
        return {"tage": n}
    wert = (1 + r).cumprod()
    spitze = np.maximum(wert.cummax(), 1.0)
    sd = r.std(ddof=1)
    return {"tage": n, "rendite": float(wert.iloc[-1] ** (252 / n) - 1), "sharpe": float(r.mean() / sd * math.sqrt(252)) if sd > 0 else None,
            "t": nw_t(r), "maxdd": float(min((wert / spitze - 1).min(), 0.0)), "mittel_bp": float(r.mean() / BP), "vola": float(sd * math.sqrt(252))}


def depot(moeglich: pd.DataFrame, signal: pd.DataFrame, r: pd.DataFrame, richtung: int, kosten_bp: float, durchgehend: bool) -> pd.DataFrame:
    """Tagesdepot am Renditetag. moeglich, signal: am Signaltag t. r: Rendite am Renditetag (Kalender wie moeglich).

    Gibt brutto, kosten, netto, kaufenhalten, investiert (Anteil), positionen, n je Renditetag zurück."""
    tage = moeglich.index
    rn = r.shift(-1)  # Rendite von t+1, an t gestellt
    gueltig = moeglich & rn.notna()
    n = gueltig.sum(axis=1)
    w = gueltig.astype(float).div(n.where(n > 0), axis=0).fillna(0.0)
    p = signal.fillna(False).astype(bool) & gueltig
    rf = rn.where(gueltig, 0.0)
    brutto = richtung * (w * p * rf).sum(axis=1)
    if durchgehend:
        vor = p.shift(1, fill_value=False).astype(bool)
        nach = p.shift(-1, fill_value=False).astype(bool)
        wege = (~vor).astype(int) + (~nach).astype(int)
        kosten = kosten_bp * BP * (w * p * wege).sum(axis=1)
    else:
        kosten = 2 * kosten_bp * BP * (w * p).sum(axis=1)
    x = pd.DataFrame({"brutto": brutto, "kosten": kosten, "kaufenhalten": (w * rf).sum(axis=1), "investiert": (w * p).sum(axis=1),
                      "positionen": p.sum(axis=1), "n": n})
    x["netto"] = x["brutto"] - x["kosten"]
    x = x.iloc[:-1]
    x.index = tage[1:]  # auf den Renditetag
    erster = x.index[x["n"] > 0]
    return x.loc[erster[0]:] if len(erster) else x.iloc[0:0]


def trades(moeglich: pd.DataFrame, signal: pd.DataFrame, r: pd.DataFrame, richtung: int) -> pd.DataFrame:
    """Ein Trade = Folge von Signaltagen eines ETFs (Schluss zu Schluss). Rendite verkettet, Renditetag des ersten Tages."""
    rn = r.shift(-1)
    gueltig = moeglich & rn.notna()
    p = signal.fillna(False).astype(bool) & gueltig
    naechster = pd.Series(list(r.index[1:]) + [pd.NaT], index=r.index)
    zeilen = []
    for etf in p.columns:
        q = p[etf]
        start = q & ~q.shift(1, fill_value=False).astype(bool)
        nr = start.cumsum()[q]
        if not len(nr):
            continue
        g = (1 + richtung * rn.loc[nr.index, etf]).groupby(nr.values)
        zeilen.append(pd.DataFrame({"etf": etf, "rendite": g.prod().values - 1, "tage": g.size().values,
                                    "tag": naechster.loc[nr.index].groupby(nr.values).first().values}))
    return pd.concat(zeilen, ignore_index=True) if zeilen else pd.DataFrame(columns=["etf", "rendite", "tage", "tag"])


def fenster(x: pd.DataFrame | pd.Series) -> dict[str, pd.DataFrame | pd.Series]:
    return {"vor": x.loc[:GRENZE], "nach": x.loc[GRENZE + pd.Timedelta(days=1):]}


def gesamt_fenster(x):
    return {**fenster(x), "quantpedia": x.loc[GRENZE + pd.Timedelta(days=1):QP_BIS], "neu": x.loc[QP_BIS + pd.Timedelta(days=1):]}


# --- Rechnung ------------------------------------------------------------------------------------------------------------

def pruefen(kurse: dict[str, pd.DataFrame], t: dict[str, pd.DataFrame], schluss: pd.DataFrame, tag: pd.DataFrame, wert: pd.DataFrame) -> tuple[dict, list[str]]:
    daten, hinweise = {}, []
    for e, d in kurse.items():
        leben = t["Close"].loc[d.index.min():d.index.max(), e]
        h, l, c, o = (t[f].loc[d.index, e] for f in ("High", "Low", "Close", "Open"))
        daten[e] = {"erster": str(d.index.min().date()), "letzter": str(d.index.max().date()), "zeilen": int(len(d)),
                    "luecken": int(leben.isna().sum()), "doppelt": int(d.index.duplicated().sum()), "hoch_gleich_tief": int((h == l).sum()),
                    "hoch_unter_tief": int((h < l).sum()), "ibs_ausserhalb": int(((wert[e] < 0) | (wert[e] > 1)).sum()),
                    "eroeffnung_fehlt": int((~(o > 0)).sum()), "eroeffnung_ausserhalb": int(((o > h * 1.0001) | (o < l * .9999)).sum()),
                    "spruenge_20": int((schluss[e].abs() > .2).sum()), "groesste": float(schluss[e].abs().max())}
    tage = t["Close"].index
    lebend = pd.DataFrame({e: (tage >= d.index.min()) & (tage <= d.index.max()) for e, d in kurse.items()}, index=tage)
    da = t["Close"].notna()
    duenn = int(((da.sum(axis=1) < lebend.sum(axis=1) / 2)).sum())
    wochenende = int((tage.dayofweek >= 5).sum())
    daten["_kalender"] = {"tage": int(len(tage)), "duenne_tage": duenn, "wochenende": wochenende}
    if wochenende:
        hinweise.append(f"{wochenende} Tage im Kalender liegen auf einem Wochenende.")
    if duenn:
        hinweise.append(f"An {duenn} Tagen hat weniger als die Hälfte der lebenden ETFs eine Zeile.")
    lu = sum(v["luecken"] for k, v in daten.items() if not k.startswith("_"))
    if lu:
        hinweise.append(f"{lu} fehlende Zeilen innerhalb der Lebenszeit der ETFs, dort keine Rendite und kein Signal.")
    gleich = (t["High"] == t["Low"])
    hl_vor, hl_nach = int(gleich.loc[:GRENZE].sum().sum()), int(gleich.loc[GRENZE + pd.Timedelta(days=1):].sum().sum())
    daten["_kalender"] |= {"hoch_gleich_tief_vor": hl_vor, "hoch_gleich_tief_nach": hl_nach}
    hinweise.append(f"{hl_vor + hl_nach} ETF-Tage mit Hoch gleich Tief zählen nicht, {hl_vor} davon vor und {hl_nach} nach dem 12.05.2013.")
    au = sum(v["ibs_ausserhalb"] for k, v in daten.items() if not k.startswith("_"))
    if au:
        hinweise.append(f"{au} Tage mit Schluss außerhalb von Hoch und Tief (IBS außerhalb 0 bis 1), für die Schwellen ohne Wirkung.")
    return daten, hinweise


def rechnen_aus(kurse: dict[str, pd.DataFrame]) -> dict:
    kurse = {e: d.sort_index()[~d.index.duplicated(keep="last")] for e, d in kurse.items()}
    t = tafeln(kurse)
    wert = ibs(t)
    moeglich = wert.notna()
    schluss, tag = renditen(t)
    daten, hinweise = pruefen(kurse, t, schluss, tag, wert)

    laeufe: dict[str, pd.DataFrame] = {}
    for sw, (unten, oben) in SCHWELLEN.items():
        for seite, sig, rich in (("kauf", wert < unten, 1), ("verkauf", wert > oben, -1)):
            laeufe[f"{seite}_{sw}_schluss"] = depot(moeglich, sig, schluss, rich, KOSTEN, True)
            laeufe[f"{seite}_{sw}_eroeffnung"] = depot(moeglich, sig, tag, rich, KOSTEN, False)

    haupt = laeufe["kauf_10_schluss"]
    bh = haupt["kaufenhalten"]
    alle = schluss.loc[haupt.index].mean(axis=1)  # alle ETFs mit Rendite an dem Tag, zur Ansicht

    tabelle = {}
    for name, x in laeufe.items():
        z = {}
        for fn, f in gesamt_fenster(x).items():
            if not len(f):
                continue
            z[fn] = {"ohne": kennz(f["brutto"]), "mit": kennz(f["netto"]), "investierte_tage": float((f["positionen"] > 0).mean()),
                     "investiert_mittel": float(f["investiert"].mean()), "positionen": int(f["positionen"].sum()), "kosten_pa": float(f["kosten"].mean() * 252),
                     "von": str(f.index[0].date()), "bis": str(f.index[-1].date())}
        tabelle[name] = z
    massstab = {fn: kennz(f) for fn, f in gesamt_fenster(bh).items() if len(f)}
    massstab_alle = {fn: kennz(f) for fn, f in gesamt_fenster(alle).items() if len(f)}

    # Trades (Schluss zu Schluss)
    pro_trade = {}
    for sw, (unten, oben) in SCHWELLEN.items():
        for seite, sig, rich in (("kauf", wert < unten, 1), ("verkauf", wert > oben, -1)):
            tr = trades(moeglich, sig, schluss, rich).set_index("tag").sort_index()
            z = {}
            for fn, f in gesamt_fenster(tr).items():
                if len(f):
                    z[fn] = {"trades": int(len(f)), "mittel_bp": float(f["rendite"].mean() / BP), "median_bp": float(f["rendite"].median() / BP),
                             "tage_mittel": float(f["tage"].mean()), "kosten_bp": 2 * KOSTEN}
            pro_trade[f"{seite}_{sw}"] = z
    # Eröffnungsvariante: jeder Signaltag ist ein eigener Trade
    naechster = pd.Series(t["Close"].index[1:], index=t["Close"].index[:-1])
    for sw, (unten, oben) in SCHWELLEN.items():
        for seite, sig, rich in (("kauf", wert < unten, 1), ("verkauf", wert > oben, -1)):
            rn = tag.shift(-1)
            ein = (rich * rn).where(sig & moeglich & rn.notna()).stack().dropna()
            ein = pd.Series(ein.values, index=pd.DatetimeIndex(naechster.loc[ein.index.get_level_values(0)].values)).sort_index()
            pro_trade[f"{seite}_{sw}_eroeffnung"] = {fn: {"trades": int(len(f)), "mittel_bp": float(f.mean() / BP), "kosten_bp": 2 * KOSTEN}
                                                     for fn, f in gesamt_fenster(ein).items() if len(f)}

    # je Jahr, je ETF
    jahr = pd.DataFrame({"kauf_ohne": haupt["brutto"], "kauf_mit": haupt["netto"], "kaufenhalten": bh,
                         "verkauf_ohne": laeufe["verkauf_10_schluss"]["brutto"]}).groupby(haupt.index.year).mean() / BP
    rn = schluss.shift(-1)
    gueltig = moeglich & rn.notna()
    p = (wert < .10) & gueltig
    je_etf = {}
    for e in kurse:
        g = gueltig[e].iloc[:-1]
        tage_r = pd.DatetimeIndex(naechster.loc[g.index[g]].values)
        s = pd.Series((rn[e] * p[e]).loc[g.index[g]].values, index=tage_r).loc[GRENZE + pd.Timedelta(days=1):]
        h = pd.Series(rn[e].loc[g.index[g]].values, index=tage_r).loc[GRENZE + pd.Timedelta(days=1):]
        sp = pd.Series(p[e].loc[g.index[g]].values, index=tage_r).loc[GRENZE + pd.Timedelta(days=1):]
        if len(s) > 10:
            je_etf[e] = {"sharpe": kennz(s)["sharpe"], "t": kennz(s)["t"], "kaufenhalten": kennz(h)["sharpe"], "signale": int(sp.sum())}

    nach = tabelle["kauf_10_schluss"]["nach"]
    bh_nach = massstab["nach"]["sharpe"]
    k = [
        {"text": "Sharpe-Verhältnis der Kaufseite nach 2013 ohne Kosten, Grenze ist Kaufen und Halten", "wert": nach["ohne"]["sharpe"], "grenze": bh_nach,
         "erfuellt": bool(nach["ohne"]["sharpe"] > bh_nach)},
        {"text": "t-Wert der mittleren Tagesrendite nach 2013 ohne Kosten", "wert": nach["ohne"]["t"], "grenze": 2, "erfuellt": bool(nach["ohne"]["t"] >= 2)},
        {"text": "Sharpe-Verhältnis der Kaufseite nach 2013 mit 5 bp pro Weg, Grenze ist Kaufen und Halten", "wert": nach["mit"]["sharpe"], "grenze": bh_nach,
         "erfuellt": bool(nach["mit"]["sharpe"] > bh_nach)},
        {"text": "t-Wert der mittleren Tagesrendite nach 2013 mit 5 bp pro Weg", "wert": nach["mit"]["t"], "grenze": 2, "erfuellt": bool(nach["mit"]["t"] >= 2)},
    ]
    f1, f2 = k[0]["erfuellt"] and k[1]["erfuellt"], k[2]["erfuellt"] and k[3]["erfuellt"]
    urteil = "haelt" if f1 and f2 else "teils" if f1 else "kippt"
    return {"urteil": urteil, "von": nach["von"], "bis": nach["bis"], "kriterien": k,
            "kennzahlen": {"frage1": f1, "frage2": f2, "laeufe": tabelle, "kaufenhalten": massstab, "kaufenhalten_alle_etfs": massstab_alle,
                           "pro_trade": pro_trade, "je_etf_nach": je_etf, "daten": daten,
                           "vor": {"von": tabelle["kauf_10_schluss"]["vor"]["von"], "bis": tabelle["kauf_10_schluss"]["vor"]["bis"]}},
            "bild": {"jahre": [int(j) for j in jahr.index], **{c: [float(v) for v in jahr[c]] for c in jahr.columns}},
            "hinweise": hinweise}


def kontrolle(kurse: dict[str, pd.DataFrame]) -> dict:
    """Nach dem ersten Lauf ergänzt, ändert keine Zahl oben: Lesart des Labs nachstellen und Quellen des Gewinns zerlegen."""
    kurse = {e: d.sort_index()[~d.index.duplicated(keep="last")] for e, d in kurse.items()}
    t = tafeln(kurse)
    wert = ibs(t)
    schluss, tag = renditen(t)
    sig = wert < .10
    aus = {}
    # 1) Lab-Lesart: N zählt auch ETFs mit Hoch gleich Tief, Ausstiegskosten am Tag nach dem Halten
    lab = depot(t["Close"].notna(), sig, schluss, 1, KOSTEN, True)
    rn = schluss.shift(-1)
    dabei = t["Close"].notna() & rn.notna()
    n = dabei.sum(axis=1)
    w = dabei.astype(float).div(n.where(n > 0), axis=0).fillna(0.0)
    p = (sig & dabei).astype(float)
    k = (KOSTEN * BP * (w * (p - p.shift(1).fillna(0.0)).abs()).sum(axis=1)).iloc[:-1]
    k.index = t["Close"].index[1:]
    lab_netto = lab["brutto"] - k.reindex(lab.index).fillna(0.0)
    aus["lab_lesart"] = {fn: {"ohne": kennz(f["brutto"]), "mit_eigene_buchung": kennz(f["netto"])} for fn, f in fenster(lab).items()}
    for fn, f in fenster(lab_netto).items():
        aus["lab_lesart"][fn]["mit_lab_buchung"] = kennz(f)
    # 2) IBS außerhalb 0..1 je Fenster
    au = ((wert < 0) | (wert > 1))
    aus["ibs_ausserhalb"] = {"vor": int(au.loc[:GRENZE].sum().sum()), "nach": int(au.loc[GRENZE + pd.Timedelta(days=1):].sum().sum())}
    # 3) Zerlegung je ETF-Signaltag nach 2013: Nacht (Schluss t bis Eröffnung t+1) und Tag (Eröffnung bis Schluss t+1)
    nacht = (t["Open"] / t["Close"].shift(1) - 1).shift(-1)
    tagr = tag.shift(-1)
    gueltig = wert.notna() & rn.notna()
    naechster = pd.Series(t["Close"].index[1:], index=t["Close"].index[:-1])
    zer = {}
    for seite, s, rich in (("kauf", wert < .10, 1), ("verkauf", wert > .90, -1)):
        m = s & gueltig
        z = {}
        for name, x in (("schluss", rn), ("nacht", nacht), ("tag", tagr)):
            v = (rich * x).where(m).stack().dropna()
            v = pd.Series(v.values, index=pd.DatetimeIndex(naechster.loc[v.index.get_level_values(0)].values))
            z[name] = {fn: float(f.mean() / BP) for fn, f in fenster(v).items()}
            z["etf_tage"] = {fn: int(len(f)) for fn, f in fenster(v).items()}
        zer[seite] = z
    aus["zerlegung_bp_je_etf_tag"] = zer
    # 4) Empfindlichkeit, nicht Teil der Regel
    haupt = depot(wert.notna(), sig, schluss, 1, KOSTEN, True)
    nach = fenster(haupt)["nach"]
    ohne2020 = nach[nach.index.year != 2020]
    jeder_tag = fenster(depot(wert.notna(), sig, schluss, 1, KOSTEN, False))["nach"]
    aus["empfindlich"] = {"nach_ohne_2020": {"ohne": kennz(ohne2020["brutto"]), "mit": kennz(ohne2020["netto"])},
                          "nach_jeder_signaltag_rein_raus": kennz(jeder_tag["netto"]),
                          "kaufenhalten_nach_ohne_2020": kennz(ohne2020["kaufenhalten"])}
    # 5) Schluss außerhalb der Spanne: mögliche Fehlkurse, die eine Umkehr vortäuschen
    sauber = depot(wert.notna(), sig & (wert >= 0), schluss, 1, KOSTEN, True)
    fn = fenster(sauber)["nach"]
    schlecht = (rn.where((wert < 0) & gueltig)).stack().dropna()
    schlecht = pd.Series(schlecht.values, index=pd.DatetimeIndex(naechster.loc[schlecht.index.get_level_values(0)].values))
    sn = fenster(schlecht)
    aus["ohne_fehlkurse"] = {"nach_ohne": kennz(fn["brutto"]), "nach_mit": kennz(fn["netto"]),
                             "signale_unter_null": {k: int(len(v)) for k, v in sn.items()}, "rendite_bp": {k: float(v.mean() / BP) if len(v) else None for k, v in sn.items()}}
    neu = haupt.loc[QP_BIS + pd.Timedelta(days=1):]
    aus["neu_gesamt"] = {"ohne": float((1 + neu["brutto"]).prod() - 1), "mit": float((1 + neu["netto"]).prod() - 1),
                         "kaufenhalten": float((1 + neu["kaufenhalten"]).prod() - 1), "tage": int(len(neu))}
    return aus


def rechnen() -> dict:
    kurse = {e: yahoo(e) for e in ETFS}
    x = rechnen_aus(kurse)
    x["kennzahlen"]["kontrolle"] = kontrolle(kurse)
    return x
