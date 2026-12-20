"""Zone 1.0: 80-Prozent-Zonen für einzelne Aktien über 5, 21 und 63 Handelstage. Regeln: REGELN.md, Zweite Paper-Runde, Nr. 14.

Reiner Rechenkern ohne Netz. Derselbe Code rechnet den Test und die heutigen Zonen. Alles zum Tag t benutzt nur Kurse und Termine bis t.
Spalten: zuerst die Testaktien (nur sie bestimmen Formel, Marktfaktor, Faktor und Quantile), danach Aktien, die nur mitlaufen.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from pandas.tseries.holiday import AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr, USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday, sunday_to_monday
from pandas.tseries.offsets import CustomBusinessDay

HORIZONTE = (5, 21, 63)
SCHWERPUNKTE = (1, 5, 25, 125)
MINDEST = 250        # Tage Historie, vorher keine Zone
NEU = 21             # Handelstage zwischen zwei Schätzungen
RUECKBLICK = 2520    # Tage mit vergangenen Fehlern
KAPPE, PSEUDO = 50, 8  # Quartalstag: höchstens 50 normale Tage, acht gedachte Termine zum Mittel aller
STREUUNG = 3         # erwarteter Quartalstag ± 3 Handelstage
RAND = .10           # unten und oben je 10 %
Z80 = 1.2816
TASCHE, EIGENE = 63, 1250  # Rückblick der beiden Vergleiche


class _Nyse(AbstractHolidayCalendar):
    rules = [Holiday("Neujahr", month=1, day=1, observance=sunday_to_monday), USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
             Holiday("Juneteenth", month=6, day=19, start_date="2022-06-19", observance=nearest_workday), Holiday("Unabhängigkeit", month=7, day=4, observance=nearest_workday),
             USLaborDay, USThanksgivingDay, Holiday("Weihnachten", month=12, day=25, observance=nearest_workday)]


def kommende_tage(letzter: pd.Timestamp, n: int) -> pd.DatetimeIndex:
    """Die nächsten n Handelstage in New York nach den festen Feiertagsregeln."""
    return pd.date_range(letzter + pd.Timedelta(days=1), periods=n, freq=CustomBusinessDay(calendar=_Nyse()))


@dataclass
class Daten:
    """Tafeln Tag x Aktie. Fehlende oder gestrichene Tage sind leer."""
    tage: pd.DatetimeIndex
    namen: list[str]
    n_test: int            # die ersten n_test Spalten sind Testaktien
    o: np.ndarray          # bereinigt um Dividenden und Splits
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    kurs: np.ndarray       # Schlusskurs, nur um Splits bereinigt
    quartal: np.ndarray    # True am Reaktionstag


@dataclass
class Zonen:
    d: Daten
    r: np.ndarray          # Log-Rendite, bereinigt
    v: np.ndarray          # Tagesvarianz nach Korrektur, Quartalstage ersetzt
    lr: np.ndarray         # Mittel aller bisherigen v
    x: np.ndarray          # fünf Eingaben der Formel, Tag x Aktie x 5
    alt: np.ndarray        # Tage Historie
    faktor: np.ndarray     # so viele normale Tage zählt ein Quartalstag
    lp: np.ndarray         # Log-Schlusskurs, in Lücken der letzte bekannte
    erwartet: np.ndarray   # erwartete Quartalstage je Handelstag, reicht 70 Tage in die Zukunft
    kalender: pd.DatetimeIndex
    prognose: dict[int, np.ndarray] = field(default_factory=dict)  # Log(Varianz je Tag / lr), gemeinsame Formel
    eigene: dict[int, np.ndarray] = field(default_factory=dict)    # dasselbe, Formel je Aktie
    s: dict[int, np.ndarray] = field(default_factory=dict)         # Fensterschwankung
    n_e: dict[int, np.ndarray] = field(default_factory=dict)
    y: dict[int, np.ndarray] = field(default_factory=dict)         # Log-Rendite des Kurses über das Fenster
    gruppe: dict[int, np.ndarray] = field(default_factory=dict)    # 0 ruhig, 1 mittel, 2 wild, -1 keine


def saeubern(o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray) -> np.ndarray:
    """True, wo die Tageskerze möglich ist. Toleranz nur für Rundung."""
    t = 1e-6
    with np.errstate(invalid="ignore"):
        return (np.minimum(np.minimum(o, c), np.minimum(h, l)) > 0) & (h >= np.maximum(o, c) * (1 - t)) & (l <= np.minimum(o, c) * (1 + t))


def _auffuellen(x: np.ndarray) -> np.ndarray:
    return pd.DataFrame(x).ffill().to_numpy()


def _vor(x: np.ndarray) -> np.ndarray:
    """Wert vom Vortag."""
    return np.vstack([np.full((1, x.shape[1]), np.nan), x[:-1]])


def rohvarianz(o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Nachtsprung² + Garman-Klass und die Log-Rendite. Nach einer Lücke zählt der letzte bekannte Schluss."""
    o, h, l, c = (np.log(a) for a in (o, h, l, c))
    davor = _vor(_auffuellen(c))
    return np.maximum((o - davor) ** 2 + .5 * (h - l) ** 2 - (2 * np.log(2) - 1) * (c - o) ** 2, 1e-8), c - davor


def glatt(x: np.ndarray, schwerpunkt: float) -> np.ndarray:
    """Gleitendes Mittel mit Glättung 1 / (1 + Schwerpunkt), Gewichte auf eins gebracht, Lücken übersprungen."""
    return pd.DataFrame(x).ewm(com=schwerpunkt, adjust=True, ignore_na=True).mean().to_numpy()


def erwartete_termine(quartal: np.ndarray, tage: pd.DatetimeIndex, kalender: pd.DatetimeIndex) -> np.ndarray:
    """Jeder vergangene Reaktionstag plus 364 Kalendertage, gleich verteilt auf ± 3 Handelstage."""
    w = np.zeros((len(kalender), quartal.shape[1]))
    zeile, spalte = np.nonzero(quartal)
    mitte = kalender.searchsorted(tage[zeile] + pd.Timedelta(days=364))
    for k in range(-STREUUNG, STREUUNG + 1):
        ok = mitte + k < len(kalender)
        np.add.at(w, (mitte[ok] + k, spalte[ok]), 1 / (2 * STREUUNG + 1))
    return w


def vorwaerts(x: np.ndarray, n: int) -> np.ndarray:
    """Summe über t+1 bis t+n, am Ende leer."""
    c = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(x, 0)])
    out = np.full(x.shape, np.nan)
    out[:-n] = c[n + 1:] - c[1:-n]
    return out


def merkmale(d: Daten) -> Zonen:
    T, N = d.c.shape
    v, r = rohvarianz(d.o, d.h, d.l, d.c)
    da = np.isfinite(v)
    q = d.quartal & da
    # Korrektur je Aktie: Spannen auf das Niveau der Tagesrenditen bringen, nur mit der Vergangenheit und ohne Quartalstage
    normal = np.where(da & ~q, 1.0, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        k = np.cumsum(np.nan_to_num(r) ** 2 * normal, 0) / np.cumsum(np.nan_to_num(v) * normal, 0)
    v = v * k
    v = np.where(da, np.maximum(v, 1e-8), np.nan)
    # Quartalstage: durch den Schnitt der fünf Tage davor ersetzen, Reaktion im Verhältnis dazu merken
    verh = np.full((T, N), np.nan)
    for t, i in zip(*np.nonzero(q)):
        davor = v[max(0, t - 12):t, i]
        davor = davor[np.isfinite(davor)][-5:]
        if len(davor) == 5:
            v[t, i] = davor.mean()
            verh[t, i] = min(r[t, i] ** 2 / v[t, i], KAPPE)
    zahl, summe = np.cumsum(np.isfinite(verh), 0), np.cumsum(np.nan_to_num(verh), 0)
    alle = summe[:, :d.n_test].sum(1, keepdims=True) / np.maximum(zahl[:, :d.n_test].sum(1, keepdims=True), 1)
    faktor = (summe + PSEUDO * alle) / (zahl + PSEUDO)
    alt = np.cumsum(np.isfinite(v), 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        lr = np.where(alt > 0, np.nancumsum(v, 0) / alt, np.nan)
        rel = np.where(alt >= MINDEST, v / lr, np.nan)[:, :d.n_test]
    hat = np.isfinite(rel).any(1)
    med = np.full((T, 1), np.nan)
    med[hat, 0] = np.nanmedian(rel[hat], 1)
    with np.errstate(invalid="ignore", divide="ignore"):
        x = np.stack([np.log(glatt(v, s) / lr) for s in SCHWERPUNKTE] + [np.repeat(np.log(glatt(med, 5)), N, 1)], -1)
    lebt = np.isfinite(d.kurs)[::-1].cumsum(0)[::-1] > 0      # bis zum letzten Kurs
    lp = np.where(lebt, np.log(_auffuellen(d.kurs)), np.nan)
    kal = d.tage.append(kommende_tage(d.tage[-1], 70))
    return Zonen(d, r, v, lr, np.where((alt >= MINDEST)[:, :, None], x, np.nan), alt, faktor, lp, erwartete_termine(q, d.tage, kal), kal)


def schaetzen(x: np.ndarray, ziel: np.ndarray, n: int, start: int, je_aktie: bool, n_test: int) -> np.ndarray:
    """Kleinste Quadrate, alle 21 Tage neu, wachsendes Fenster, nur Fenster, die am Schätztag beendet sind. Gibt die Prognose je Tag und Aktie zurück."""
    T, N, K = x.shape
    z = np.concatenate([np.ones((T, N, 1)), x], 2)
    ok = np.isfinite(z).all(2) & np.isfinite(ziel)
    if not je_aktie:
        ok[:, n_test:] = False
    a, b = np.where(ok[:, :, None], z, 0), np.where(ok, ziel, 0)
    aus, K = np.full((T, N), np.nan), K + 1
    xx, xy, zahl, bis = np.zeros((N, K, K)), np.zeros((N, K)), np.zeros(N), 0
    for t0 in range(start, T, NEU):
        ende = t0 - n + 1                                       # Fenster t mit t + n <= t0
        if ende > bis:
            s = slice(bis, ende)
            xx += np.einsum("tnj,tnk->njk", a[s], a[s])
            xy += np.einsum("tnj,tn->nj", a[s], b[s])
            zahl += ok[s].sum(0)
            bis = ende
        e = slice(t0, min(T, t0 + NEU))
        if not je_aktie:
            if zahl.sum() >= MINDEST:
                aus[e] = z[e] @ np.linalg.solve(xx.sum(0), xy.sum(0))
        else:
            for i in np.flatnonzero(zahl >= MINDEST):
                aus[e, i] = z[e, i] @ np.linalg.lstsq(xx[i], xy[i], rcond=None)[0]
    return aus


def dritteln(s: np.ndarray, n_test: int) -> np.ndarray:
    """Je Tag drei gleich große Gruppen nach S. Maßstab sind immer die Testaktien, die anderen werden nur einsortiert."""
    g = np.full(s.shape, -1, np.int8)
    for t in np.flatnonzero(np.isfinite(s[:, :n_test]).any(1)):
        test = np.sort(s[t, :n_test][np.isfinite(s[t, :n_test])])
        da = np.isfinite(s[t])
        g[t, da] = np.minimum(3 * np.searchsorted(test, s[t, da]) // len(test), 2)
    return g


def ziel(e: Zonen, n: int) -> np.ndarray:
    """Was die Formel treffen soll: Log(Mittel der Tagesvarianz über t+1 bis t+n / langes Mittel am Tag t)."""
    with np.errstate(invalid="ignore", divide="ignore"):
        x = np.log(vorwaerts(np.nan_to_num(e.v), n) / vorwaerts(np.isfinite(e.v).astype(float), n) / e.lr)
    return np.where(np.isfinite(e.y[n]) & np.isfinite(x), x, np.nan)


def rechnen(d: Daten, horizonte: tuple[int, ...] = HORIZONTE, eigene: tuple[int, ...] = ()) -> Zonen:
    """Schwankung vorhersagen. eigene: Horizonte, für die auch die Formel je Aktie geschätzt wird (Frage des Papers)."""
    e = merkmale(d)
    T = len(d.tage)
    start = 2 * MINDEST + max(HORIZONTE)
    cum = np.vstack([np.zeros((1, e.erwartet.shape[1])), np.cumsum(e.erwartet, 0)])
    for n in horizonte:
        e.y[n] = np.full(e.lp.shape, np.nan)
        e.y[n][:-n] = e.lp[n:] - e.lp[:-n]
        e.prognose[n] = schaetzen(e.x, ziel(e, n), n, start, False, d.n_test)
        if n in eigene:
            e.eigene[n] = schaetzen(e.x, ziel(e, n), n, start, True, d.n_test)
        e.n_e[n] = cum[n + 1:][:T] - cum[1:][:T]
        e.s[n] = np.sqrt(np.exp(e.prognose[n]) * fenster(e, n))
        e.s[n][~np.isfinite(e.lp)] = np.nan
        e.gruppe[n] = dritteln(e.s[n], d.n_test)
    return e


def fenster(e: Zonen, n: int) -> np.ndarray:
    """Langer Schnitt mal Zahl der Tage, wobei ein Quartalstag wie m normale Tage zählt."""
    return e.lr * (n - e.n_e[n] + e.n_e[n] * e.faktor)


def quantile(e: Zonen, n: int, t: int, rand: float = RAND) -> np.ndarray:
    """Unteres und oberes Quantil der vergangenen Fehler je Gruppe, nur Testaktien und nur Fenster, die am Tag t beendet sind."""
    s = slice(max(0, t - n + 1 - RUECKBLICK), t - n + 1)
    k = e.d.n_test
    with np.errstate(invalid="ignore"):
        z = e.y[n][s, :k] / e.s[n][s, :k]
    g, ok = e.gruppe[n][s, :k], np.isfinite(z)
    return np.array([np.quantile(z[ok & (g == j)], [rand, 1 - rand]) for j in range(3)])


def zone(e: Zonen, n: int, t: int) -> tuple[np.ndarray, np.ndarray]:
    """Untere und obere Grenze je Aktie als Log-Abstand vom Schlusskurs am Tag t."""
    q, g = quantile(e, n, t), e.gruppe[n][t]
    return tuple(np.where(g >= 0, q[g, j] * e.s[n][t], np.nan) for j in (0, 1))


def taschenrechner(e: Zonen, n: int, t: int) -> np.ndarray:
    """Halbe Breite: 1,2816 x Standardabweichung der letzten 63 Tagesrenditen x Wurzel der Tage."""
    return Z80 * np.std(np.diff(e.lp[t - TASCHE:t + 1], axis=0), axis=0, ddof=1) * n**.5


def eigene_historie(e: Zonen, n: int, t: int) -> tuple[np.ndarray, np.ndarray]:
    """Quantile der nicht überlappenden Renditen aus den letzten 1.250 Tagen, rückwärts ab t."""
    punkte = e.lp[np.arange(t, max(-1, t - EIGENE - 1), -n)]
    r = punkte[:-1] - punkte[1:]
    out = np.full((2, r.shape[1]), np.nan)
    hat = np.isfinite(r).any(0)
    out[:, hat] = np.nanquantile(r[:, hat], [RAND, 1 - RAND], axis=0)
    return out[0], out[1]


def winkler(x: np.ndarray, unten: np.ndarray, oben: np.ndarray) -> np.ndarray:
    """Breite plus 10 x Abstand zur Zone (80 %). Kleiner ist besser."""
    return oben - unten + 1 / RAND * (np.maximum(unten - x, 0) + np.maximum(x - oben, 0))


def qlike(y: np.ndarray, f: np.ndarray) -> np.ndarray:
    return y / f - np.log(y / f) - 1


def wochenschluesse(tage: pd.DatetimeIndex, ab: str) -> np.ndarray:
    """Zeile des letzten Handelstags bis zu jedem Freitag. Ist der Freitag ein Feiertag, gilt der Donnerstag."""
    freitage = pd.date_range(ab, tage[-1], freq="W-FRI")
    return np.unique(tage.searchsorted(freitage, side="right") - 1)


def reaktionstag(zeit_ny: pd.Timestamp, kalender: pd.DatetimeIndex) -> int:
    """Zeile des ersten Handelstags, an dem der Markt die Meldung kennt. Nach 16 Uhr New York zählt der nächste Tag."""
    tag = zeit_ny.tz_localize(None).normalize()
    spaet = zeit_ny.tz_localize(None) - tag > pd.Timedelta(hours=16)
    return int(kalender.searchsorted(tag, side="right" if spaet else "left"))
