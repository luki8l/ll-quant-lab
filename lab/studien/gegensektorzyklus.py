"""Gegenrechnung zu Studie 37 (Sektor-Zyklus): Wandert das Momentum der Sektoren durch den Monat? Nur nach REGELN.md Nr. 37, eigener Code.

Vojtko und Dujava (2026) gegen Sullivan, Timmermann und White (1998/2001). Yahoo-Kurse und Ken French, im Ergebnis nur Kennzahlen.

Lesarten, festgelegt vor dem ersten Lauf mit echten Daten:
- Kalender ETFs: Tage von SPY ab dem ersten Tag, an dem alle neun Sektor-ETFs einen Schluss haben. Fehlt ein Schluss, wird der
  letzte fortgeschrieben (Rendite 0 an dem Tag), gezählt im Ergebnis. Kalender French: jede Zeile der Branchentabelle ist ein
  Handelstag (vor 1952 auch Samstage), Markt = Mkt-RF + RF auf denselben Tagen.
- D ist nur ein Monatsende, wenn danach schon ein Tag des nächsten Monats in den Daten liegt. Im letzten, noch laufenden Monat
  ist D unbekannt: dort gibt es kein Bein 3 und keinen neuen Durchgang.
- Rangliste am Schluss von D: Summe der 252 logarithmierten Tagesrenditen bis und mit D (= Kurs D / Kurs D-252 - 1).
  Nur wer alle 252 Tage hat, kommt in die Rangliste. Gleichstand: Reihenfolge der Spalten.
- Positionen über Tagespositionen im Kalender: Bein 1 Rendite am Tag D+1, Bein 2 an D+2 und D+3, Bein 3 an D'-9 bis D'-5,
  wobei D' das nächste Monatsende ist (vom Schluss D'-10 bis zum Schluss D'-5). Acht Tage je Durchgang.
- Gewichte fest, jeden Tag ein Drittel je Gewinner und Verlierer (bzw. ganzer Markt), kein Mitschwimmen der Gewichte im Bein.
- Kosten: je Bein beim Einstieg der gehandelte Anteil (lang plus kurz = 2) im ersten Renditetag, beim Ausstieg (2) im letzten
  Renditetag gebucht. Endet ein Bein erst nach dem letzten Tag der Daten, fehlt der Ausstieg. Am Wechsel von Bein 1 zu Bein 2
  dreht die Position ganz, verrechnet wird nichts (wäre gleich viel Umschlag).
- Kennzahlen über alle Tage im Fenster, ab dem ersten Renditetag des ersten Durchgangs. Sharpe = Mittel / Std (ddof 1) mal
  Wurzel 252, t nach Newey-West (Bartlett, 6 Lags, Nenner n). Rendite im Jahr: Mittel mal 252 und geometrisch.
- Frage 1: French bis zum letzten Monatsende vor dem 22.12.1998 (30.11.1998). Frage 2: ETFs bis zum letzten Tag der Daten.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .werkzeug import french, yahoo

SEKTOREN = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
SPY = "SPY"
MARKT = "_markt"
BP = 1e-4
FENSTER = 252
N = 3
KOSTEN = (0.0, 1.0, 2.0, 5.0)
ETF_START = pd.Timestamp("1998-12-22")
PAPER_BIS = pd.Timestamp("2026-06-30")
NAMEN = ("bein1", "bein2", "bein2_ungedreht", "bein3")


# --- Kalender, Rangliste, Plan ------------------------------------------------------------------------------------------

def monatsende_pos(idx: pd.DatetimeIndex) -> np.ndarray:
    """Positionen der letzten Handelstage je Monat, nur wenn der nächste Monat schon begonnen hat."""
    m = pd.Series(idx.year * 12 + idx.month)
    return np.flatnonzero((m.shift(-1) != m) & m.shift(-1).notna())


def momentum(r: pd.DataFrame) -> pd.DataFrame:
    """Rendite der letzten 252 Handelstage inklusive des Tages, leer wenn ein Tag fehlt."""
    return np.expm1(np.log1p(r).rolling(FENSTER, min_periods=FENSTER).sum())


def plan(idx: pd.DatetimeIndex, mom: pd.DataFrame) -> list[dict]:
    """Je Durchgang: Gewinner, Verlierer und die Renditetage (Positionen) der drei Beine."""
    enden, n, out = monatsende_pos(idx), len(idx), []
    for k, e in enumerate(enden):
        m = mom.iloc[e].dropna()
        if len(m) < 2 * N:
            continue
        rang = m.sort_values(ascending=False, kind="stable")
        tage = {"bein1": [e + 1], "bein2": [e + 2, e + 3]}
        if k + 1 < len(enden):
            e2 = enden[k + 1]
            tage["bein3"] = list(range(e2 - 9, e2 - 4))
        out.append({"d": e, "gewinner": list(rang.index[:N]), "verlierer": list(rang.index[-N:]), "voll": len(m) == mom.shape[1],
                    "tage": {b: [t for t in v if t < n] for b, v in tage.items()}, "ende": {b: v[-1] for b, v in tage.items()}})
    return out


def beine(r: pd.DataFrame, plaene: list[dict], gegen_markt: bool) -> dict[str, tuple[pd.Series, pd.Series, pd.Series]]:
    """Je Bein Tagesrendite, Umschlag (Anteil, lang plus kurz) und aktiv. Spalte MARKT ist SPY bzw. der Markt von French."""
    idx, n = r.index, len(r.index)
    out = {}
    for name in NAMEN:
        quelle = "bein2" if name.startswith("bein2") else name
        richtung = -1.0 if name == "bein2" else 1.0
        w = np.zeros(r.shape)
        um = np.zeros(n)
        spalte = {c: j for j, c in enumerate(r.columns)}
        for p in plaene:
            tage = p["tage"].get(quelle, [])
            if not tage:
                continue
            zeile = np.zeros(r.shape[1])
            for g in p["gewinner"]:
                zeile[spalte[g]] += richtung / N
            if gegen_markt:
                zeile[spalte[MARKT]] -= richtung
            else:
                for v in p["verlierer"]:
                    zeile[spalte[v]] -= richtung / N
            w[tage] += zeile
            brutto = float(np.abs(zeile).sum())
            um[tage[0]] += brutto
            if p["ende"][quelle] < n:
                um[p["ende"][quelle]] += brutto
        x = pd.Series((np.nan_to_num(r.to_numpy()) * w).sum(axis=1), idx)
        out[name] = (x, pd.Series(um, idx), pd.Series(np.abs(w).sum(axis=1) > 0, idx))
    return out


def zusammen(b: dict[str, tuple[pd.Series, pd.Series, pd.Series]]) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Bein 1 + Bein 2 gedreht + Bein 3."""
    teile = [b["bein1"], b["bein2"], b["bein3"]]
    return sum(t[0] for t in teile), sum(t[1] for t in teile), teile[0][2] | teile[1][2] | teile[2][2]


# --- Kennzahlen ---------------------------------------------------------------------------------------------------------

def nw_t(x: pd.Series, lags: int = 6) -> float:
    """t-Wert des Mittels mit Newey-West-Varianz (Bartlett, Nenner n)."""
    a = np.asarray(x, dtype=float)
    n = len(a)
    if n < lags + 2:
        return float("nan")
    e = a - a.mean()
    v = e @ e / n
    for k in range(1, lags + 1):
        v += 2.0 * (1.0 - k / (lags + 1.0)) * (e[k:] @ e[:-k]) / n
    return float(a.mean() / math.sqrt(v / n)) if v > 0 else float("nan")


def sharpe(x: pd.Series) -> float:
    s = float(x.std(ddof=1))
    return float(x.mean() / s * math.sqrt(252)) if s > 0 else float("nan")


def bericht(x: pd.Series, um: pd.Series, aktiv: pd.Series, von: pd.Timestamp, bis: pd.Timestamp) -> dict:
    """Kennzahlen im Fenster [von, bis], alle Tage gezählt."""
    m = (x.index >= von) & (x.index <= bis)
    x, um, aktiv = x[m], um[m], aktiv[m]
    if len(x) < 10:
        return {"tage": int(len(x))}
    d = {"von": str(x.index[0].date()), "bis": str(x.index[-1].date()), "tage": int(len(x)), "investiert": float(aktiv.mean())}
    for c in KOSTEN:
        netto = x - c * BP * um
        d[f"bp_{c:g}"] = float(netto.mean() / BP)
        if c in (0.0, 2.0):
            d[f"sharpe_{c:g}"] = sharpe(netto)
            d[f"t_{c:g}"] = nw_t(netto)
    d["jahr_0"] = float(x.mean() * 252)
    d["jahr_geo_0"] = float(np.prod(1 + x.to_numpy()) ** (252 / len(x)) - 1)
    d["null_bei_bp"] = float(x.mean() / (um.mean() * BP)) if um.mean() > 0 else None
    return d


def jahrzehnte(x: pd.Series, von: pd.Timestamp, bis: pd.Timestamp) -> dict:
    """Mittlere Tagesrendite in Bp und t je Jahrzehnt, ohne Kosten."""
    x = x[(x.index >= von) & (x.index <= bis)]
    out = {}
    for j, g in x.groupby((x.index.year // 10) * 10):
        out[f"{j}er"] = {"bp": float(g.mean() / BP), "t": nw_t(g), "tage": int(len(g))}
    return out


# --- Daten --------------------------------------------------------------------------------------------------------------

def etf_daten() -> tuple[pd.DataFrame, list[str]]:
    """Tagesrenditen der neun Sektoren und SPY (Spalte MARKT) auf dem Kalender von SPY."""
    hinweise = []
    k = {t: yahoo(t)["Close"] for t in SEKTOREN + [SPY]}
    for t, s in k.items():
        if s.index.duplicated().any():
            hinweise.append(f"{t}: doppelte Tage entfernt.")
    k = {t: s[~s.index.duplicated(keep="last")] for t, s in k.items()}
    start = max(s.index[0] for t, s in k.items() if t in SEKTOREN)
    kal = k[SPY].index[k[SPY].index >= start]
    fremd = sorted(set().union(*[set(s.index[s.index >= start]) for s in k.values()]) - set(kal))
    if fremd:
        hinweise.append(f"{len(fremd)} Tage nur bei einzelnen Sektoren, nicht bei SPY: nicht im Kalender.")
    px = pd.DataFrame({t: s.reindex(kal) for t, s in k.items()})
    luecken = int(px.isna().sum().sum())
    if luecken:
        hinweise.append(f"{luecken} fehlende Schlüsse fortgeschrieben.")
    px = px.ffill()
    r = px.pct_change().rename(columns={SPY: MARKT})
    sprung = (pd.Series(kal, kal).diff().dt.days > 5).sum()
    hinweise.append(f"ETFs: {kal[0].date()} bis {kal[-1].date()}, {len(kal)} Tage, Kalenderlücken über fünf Tage: {int(sprung)}.")
    return r, hinweise


def french_daten() -> tuple[pd.DataFrame, list[str]]:
    """Tagesrenditen der zwölf Branchen (nach Börsenwert) und des Marktes (Spalte MARKT), als Anteil."""
    hinweise = []
    b = french("12_Industry_Portfolios_daily_CSV.zip")
    schluessel = [s for s in b if "Value Weighted" in s and "weitere" not in s]
    ind = b[schluessel[0]] / 100
    f = french("F-F_Research_Data_Factors_daily_CSV.zip")
    fak = next(t for t in f.values() if {"Mkt-RF", "RF"} <= set(t.columns))
    markt = (fak["Mkt-RF"] + fak["RF"]) / 100
    doppelt = int(ind.index.duplicated().sum() + markt.index.duplicated().sum())
    if doppelt:
        hinweise.append(f"French: {doppelt} doppelte Tage entfernt.")
    ind = ind[~ind.index.duplicated(keep="last")].sort_index()
    markt = markt[~markt.index.duplicated(keep="last")].sort_index()
    nur = len(ind.index.symmetric_difference(markt.index))
    if nur:
        hinweise.append(f"French: {nur} Tage nur in einer der beiden Dateien, Kalender der Branchen genommen.")
    r = ind.copy()
    r[MARKT] = markt.reindex(ind.index)
    leer = int(r.isna().sum().sum())
    hinweise.append(f"French ({schluessel[0]}): {r.index[0].date()} bis {r.index[-1].date()}, {len(r)} Tage, {r.shape[1] - 1} Branchen, leere Werte: {leer}.")
    return r, hinweise


# --- Ablauf -------------------------------------------------------------------------------------------------------------

def strategie(r: pd.DataFrame) -> dict:
    """Alles für einen Datensatz: Plan, Beine beider Formen, zusammengesetzt."""
    anlagen = [c for c in r.columns if c != MARKT]
    p = plan(r.index, momentum(r[anlagen]))
    wl, wm = beine(r, p, False), beine(r, p, True)
    ueberlapp = 0
    for q in p:
        if "bein3" in q["tage"] and q["tage"]["bein3"] and q["tage"]["bein3"][0] <= q["d"] + 3:
            ueberlapp += 1
    return {"plan": p, "wl": wl, "wm": wm, "wl_z": zusammen(wl), "wm_z": zusammen(wm), "ueberlapp": ueberlapp,
            "start": r.index[p[0]["d"] + 1] if p else None, "unvoll": sum(not q["voll"] for q in p)}


def formbericht(s: dict, form: str, von: pd.Timestamp, bis: pd.Timestamp) -> dict:
    d = {"zusammen": bericht(*s[f"{form}_z"], von, bis)}
    for name in NAMEN:
        d[name] = bericht(*s[form][name], von, bis)
    return d


def rechnen() -> dict:
    re_, hin_e = etf_daten()
    rf, hin_f = french_daten()
    e, f = strategie(re_), strategie(rf)
    hinweise = hin_e + hin_f
    for name, s in (("ETFs", e), ("French", f)):
        hinweise.append(f"{name}: {len(s['plan'])} Durchgänge, erster Renditetag {s['start'].date()}, Überlappungen der Beine: {s['ueberlapp']}, Durchgänge mit unvollständiger Rangliste: {s['unvoll']}.")

    # Fenster
    f_enden = rf.index[monatsende_pos(rf.index)]
    f1_bis = f_enden[f_enden < ETF_START].max()
    f1_von, e_von, e_bis = f["start"], e["start"], re_.index[-1]
    f_nach_von = rf.index[rf.index > f1_bis][0]

    frage1 = bericht(*f["wl_z"], f1_von, f1_bis)
    frage2 = bericht(*e["wl_z"], e_von, e_bis)
    ja1 = frage1["bp_0"] > 0 and frage1["t_0"] >= 2
    ja2 = frage2["bp_2"] > 0 and frage2["t_2"] >= 2
    urteil = "haelt" if ja1 and ja2 else "teils" if ja1 or ja2 else "kippt"

    # French gegen ETFs auf gemeinsamen Tagen
    gem = re_.index.intersection(rf.index)
    gem = gem[(gem >= e_von) & (gem <= e_bis)]
    xe, xf = e["wl_z"][0].reindex(gem), f["wl_z"][0].reindex(gem)
    akt = e["wl_z"][2].reindex(gem) & f["wl_z"][2].reindex(gem)
    gleich = int((e["wl_z"][2].reindex(gem) == f["wl_z"][2].reindex(gem)).sum())
    korrelation = {"alle_tage": float(xe.corr(xf)), "investierte_tage": float(xe[akt].corr(xf[akt])), "tage": int(len(gem)),
                   "gleich_aktiv_anteil": gleich / len(gem) if len(gem) else None}
    mkt_spy = float(re_[MARKT].reindex(gem).corr(rf[MARKT].reindex(gem)))
    hinweise.append(f"Plausibilität: Korrelation SPY gegen Markt von French {mkt_spy:.3f} auf {len(gem)} gemeinsamen Tagen.")

    kennzahlen = {
        "frage1": frage1,
        "frage2": frage2,
        "french_bis_1998": {"gegen_verlierer": formbericht(f, "wl", f1_von, f1_bis), "gegen_markt": formbericht(f, "wm", f1_von, f1_bis)},
        "etf": {"gegen_verlierer": formbericht(e, "wl", e_von, e_bis), "gegen_spy": formbericht(e, "wm", e_von, e_bis)},
        "etf_bis_juni_2026": {"gegen_verlierer": bericht(*e["wl_z"], e_von, PAPER_BIS), "gegen_spy": bericht(*e["wm_z"], e_von, PAPER_BIS)},
        "etf_ab_juli_2026": {"gegen_verlierer": bericht(*e["wl_z"], PAPER_BIS + pd.Timedelta(days=1), e_bis),
                             "gegen_spy": bericht(*e["wm_z"], PAPER_BIS + pd.Timedelta(days=1), e_bis)},
        "french_ab_1998": {"gegen_verlierer": bericht(*f["wl_z"], f_nach_von, rf.index[-1]), "gegen_markt": bericht(*f["wm_z"], f_nach_von, rf.index[-1]),
                           "im_etf_fenster": bericht(*f["wl_z"], e_von, e_bis), "korrelation_zu_etf": korrelation},
        "jahrzehnte": {"french": jahrzehnte(f["wl_z"][0], f1_von, rf.index[-1]), "etf": jahrzehnte(e["wl_z"][0], e_von, e_bis)},
        "paper": {"jahr": .0599, "sharpe": .55, "bis": "2026-06"},
    }
    kriterien = [
        {"text": "Frage 1: French bis Nov. 1998, mittlere Tagesrendite ohne Kosten über null (Bp)", "wert": frage1["bp_0"], "grenze": 0, "erfuellt": frage1["bp_0"] > 0},
        {"text": "Frage 1: t-Wert (Newey-West, 6 Lags) mindestens 2", "wert": frage1["t_0"], "grenze": 2, "erfuellt": frage1["t_0"] >= 2},
        {"text": "Frage 2: ETFs mit 2 Bp pro Weg, mittlere Tagesrendite über null (Bp)", "wert": frage2["bp_2"], "grenze": 0, "erfuellt": frage2["bp_2"] > 0},
        {"text": "Frage 2: t-Wert mit 2 Bp mindestens 2", "wert": frage2["t_2"], "grenze": 2, "erfuellt": frage2["t_2"] >= 2},
    ]
    return {"urteil": urteil, "von": str(f1_von.date()), "bis": str(e_bis.date()), "kriterien": kriterien, "kennzahlen": kennzahlen,
            "bild": {}, "hinweise": hinweise}
