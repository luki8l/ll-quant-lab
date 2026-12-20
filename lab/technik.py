"""Technik 1.0: Kauf- und Verkaufszonen aus Elliott-Wellen und Haltezonen, dazu die Blasen-Formel (LPPLS). Regeln: REGELN.md, Nr. 17.

Reiner Rechenkern ohne Netz. Derselbe Code rechnet den Test und die heutigen Zonen. Alle Kurse logarithmiert, alles zum Tag t benutzt nur Tage bis t.
Seite: -1 ist die Kaufzone unter dem Kurs, +1 die Verkaufszone darüber. d ist eine Monatsbewegung.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

RUECKBLICK, MINDEST = 504, 252
D_TAGE, MONAT = 63, 21
SCHWELLEN = (2.0, 1.4, 1.0)
HALB = .15               # halbe Breite der Zone in d
NAH, FERN = .25, 3.0     # erlaubter Abstand des nahen Rands in d
WARTEN, LAUFEN = 63, 63  # Tage bis zur Berührung, Tage danach
W2, W3, W4 = .559, 1.618, .382
NAMEN = {"W2": "Ende von Welle 2", "W3": "Ziel von Welle 3", "W4": "Ende von Welle 4", "W5": "Ziel von Welle 5", "N5": "Rücklauf nach Welle 5", "H": "Haltezone"}


@dataclass
class Zone:
    seite: int      # -1 Kauf, +1 Verkauf
    mitte: float    # Log-Kurs
    d: float
    art: str        # W2 bis W5, N5 oder H
    trend: int = 0  # +1 Aufwärtszählung, -1 Abwärtszählung, 0 Haltezone
    punkte: int = 0  # Wendepunkte der Zählung oder in der Haltezone
    schwelle: float = 0

    @property
    def nah(self) -> float:
        return self.mitte - self.seite * HALB * self.d

    @property
    def fern(self) -> float:
        return self.mitte + self.seite * HALB * self.d

    def abstand(self, c: float) -> float:
        """Abstand des nahen Rands vom Schlusskurs in d, positiv, wenn der Kurs noch nicht da ist."""
        return self.seite * (self.nah - c) / self.d


def monatsbewegung(c: np.ndarray, t: int) -> float:
    return float(np.std(np.diff(c[t - D_TAGE:t + 1]), ddof=1) * MONAT**.5)


def zickzack(h: list[float], l: list[float], schwelle: float) -> tuple[list[tuple[int, float, int]], tuple[int, float]]:
    """Bestätigte Wendepunkte (Tag, Kurs, +1 Hoch oder -1 Tief) und das laufende Extrem seit dem letzten."""
    punkte: list[tuple[int, float, int]] = []
    hi, lo, jhi, jlo, n = h[0], l[0], 0, 0, len(h)
    richtung, start = 0, n
    for j in range(1, n):
        if h[j] > hi:
            hi, jhi = h[j], j
        if l[j] < lo:
            lo, jlo = l[j], j
        if jlo < j and h[j] - lo >= schwelle:
            punkte.append((jlo, lo, -1))
            richtung, ext, jext, start = 1, h[j], j, j + 1
            break
        if jhi < j and hi - l[j] >= schwelle:
            punkte.append((jhi, hi, 1))
            richtung, ext, jext, start = -1, l[j], j, j + 1
            break
    if not richtung:
        return punkte, (n - 1, h[-1])
    for j in range(start, n):
        if richtung > 0:
            if h[j] > ext:
                ext, jext = h[j], j
            elif ext - l[j] >= schwelle:
                punkte.append((jext, ext, 1))
                richtung, ext, jext = -1, l[j], j
        elif l[j] < ext:
            ext, jext = l[j], j
        elif h[j] - ext >= schwelle:
            punkte.append((jext, ext, -1))
            richtung, ext, jext = 1, h[j], j
    return punkte, (jext, ext)


def zaehlungen(punkte: list[tuple[int, float, int]], lauf: float) -> list[tuple[int, int, list[tuple[int, float, str]]]]:
    """Gültige Zählungen, längste zuerst: (Richtung, Zahl der Punkte, [(Seite, Mitte, Art)])."""
    aus = []
    for n in range(min(6, len(punkte)), 1, -1):
        s = -punkte[-n][2]  # beginnt die Zählung an einem Tief, läuft sie aufwärts
        p = [s * x[1] for x in punkte[-n:]]
        e, w1 = s * lauf, p[1] - p[0]
        if n >= 3 and p[2] <= p[0] or n >= 4 and p[3] <= p[1] or n >= 5 and p[4] <= p[1]:
            continue
        w3 = p[3] - p[2] if n >= 4 else 0
        if n == 6:
            if p[5] <= p[3] or w3 < w1 and w3 < p[5] - p[4]:
                continue
            z = [(-1, p[4], "N5")]
        elif n == 5:
            z = [(1, p[4] + min(w1, w3), "W5")]
        elif n == 4:
            k = p[3] - W4 * w3
            if e <= p[1] or k <= p[1]:
                continue
            z = [(-1, k, "W4"), (1, k + w1, "W5")]
        elif n == 3:
            z = [(1, p[2] + W3 * w1, "W3")]
        else:
            if e <= p[0]:
                continue
            k = p[1] - W2 * w1
            z = [(-1, k, "W2"), (1, k + W3 * w1, "W3")]
        aus.append((s, n, [(s * seite, s * m, art) for seite, m, art in z]))
    return aus


def elliott(h: list[float], l: list[float], c: float, d: float, zz: dict | None = None) -> dict[int, Zone]:
    """Je Seite die erste gültige Zone: größte Schwelle zuerst, darin die längste Zählung."""
    aus: dict[int, Zone] = {}
    for k in SCHWELLEN:
        punkte, lauf = zickzack(h, l, k * d) if zz is None or k not in zz else zz[k]
        if len(punkte) < 2:
            continue
        ab = punkte[-1][0] + 1
        for s, n, zonen in zaehlungen(punkte, lauf[1]):
            for seite, mitte, art in zonen:
                z = Zone(seite, mitte, d, art, s, n, k)
                if seite in aus or not NAH <= z.abstand(c) <= FERN:
                    continue
                if (min(l[ab:]) <= z.nah) if seite < 0 else (max(h[ab:]) >= z.nah):
                    continue
                aus[seite] = z
        if len(aus) == 2:
            break
    return aus


def gruppen(punkte: list[tuple[int, float, int]], d: float) -> list[tuple[int, float]]:
    """Um jeden Wendepunkt alle im Abstand bis 0,15 d: (Anzahl, Mittel)."""
    p = [x[1] for x in punkte]
    aus = []
    for a in p:
        nahe = [b for b in p if abs(b - a) <= HALB * d]
        if len(nahe) >= 2:
            aus.append((len(nahe), sum(nahe) / len(nahe)))
    return aus


def haltezonen(g: list[tuple[int, float]], c: float, d: float) -> dict[int, Zone]:
    aus: dict[int, Zone] = {}
    for seite in (-1, 1):
        z = [Zone(seite, m, d, "H", 0, n, 1.0) for n, m in g]
        z = [x for x in z if NAH <= x.abstand(c) <= FERN]
        if z:
            aus[seite] = min(z, key=lambda x: (-x.punkte, x.abstand(c)))
    return aus


def zonen(h: np.ndarray, l: np.ndarray, c: np.ndarray, t: int) -> dict | None:
    """Alle Zonen einer Aktie am Tag t, dazu die Wendepunkte für die Zeichnung."""
    if t + 1 < MINDEST:
        return None
    d, ab = monatsbewegung(c, t), max(0, t + 1 - RUECKBLICK)
    if not d > 0:
        return None
    hl, ll, ct = h[ab:t + 1].tolist(), l[ab:t + 1].tolist(), float(c[t])
    zz = {k: zickzack(hl, ll, k * d) for k in SCHWELLEN}
    g = gruppen(zz[1.0][0], d)
    e = elliott(hl, ll, ct, d, zz)
    return {"d": d, "c": ct, "elliott": e, "halt": haltezonen(g, ct, d), "doppelt": {s: any(abs(m - z.mitte) <= 2 * HALB * d for _, m in g) for s, z in e.items()}, "zickzack": zz, "ab": ab}


# --- Was nach der Berührung passiert ------------------------------------------------------------------------------------

def wege(h: np.ndarray, l: np.ndarray, c: np.ndarray, t: int, d: float) -> np.ndarray:
    """Die nächsten 126 Tage in d ab dem Schlusskurs: Hoch, Tief, Schluss. Nach dem letzten Kurs zählt der letzte Schluss."""
    n = WARTEN + LAUFEN
    aus = np.empty((3, n), np.float32)
    m = min(n, len(c) - t - 1)
    aus[0, :m], aus[1, :m], aus[2, :m] = ((x[t + 1:t + 1 + m] - c[t]) / d for x in (h, l, c))
    aus[0, m:], aus[1, m:], aus[2, m:] = -np.inf, np.inf, aus[2, m - 1] if m else 0
    return aus


def ausgang(w: np.ndarray, abstand: np.ndarray, seite: int, grenze: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """w: Fälle x 3 x 126 Tage. Tag der Berührung (0 = nächster Handelstag, -1 = nie) und ob der Kurs danach dreht."""
    weit = np.maximum.accumulate(w[:, 0, :WARTEN] if seite > 0 else -w[:, 1, :WARTEN], 1)
    tag = (weit < abstand[:, None]).sum(1)
    x = seite * w[:, 2] - abstand[:, None]  # über null: durch den nahen Rand hindurch
    j = np.arange(w.shape[2])
    drin = (j >= tag[:, None]) & (j < tag[:, None] + LAUFEN)
    nie = w.shape[2]
    dreh = np.where(((x <= -grenze) & drin).any(1), ((x <= -grenze) & drin).argmax(1), nie)
    bruch = np.where(((x >= grenze) & drin).any(1), ((x >= grenze) & drin).argmax(1), nie)
    ende = x[np.arange(len(x)), np.minimum(tag + LAUFEN, nie) - 1] < 0
    gedreht = np.where(dreh == bruch, ende, dreh < bruch)
    da = tag < WARTEN
    return np.where(da, tag, -1), gedreht & da


# --- Blasen-Formel ------------------------------------------------------------------------------------------------------

FENSTER = tuple(range(125, 751, 25))
TC, M, OMEGA = (.01, .04, .08, .12, .16, .20, .26, .33), (.1, .3, .5, .7, .9), (*range(2, 26), 30, 40, 50)
RASTER = [(f, m, w) for f in TC for m in M for w in OMEGA]
MINDEST_FENSTER = 10


def _spalten(dt: int, f: float, m: float, w: float) -> np.ndarray:
    x = dt - 1 + f * dt - np.arange(dt, dtype=float)
    p = x**m
    return np.column_stack([np.ones(dt), p, p * np.cos(w * np.log(x)), p * np.sin(w * np.log(x))])


@lru_cache(maxsize=None)
def _basis(dt: int) -> tuple[np.ndarray, np.ndarray]:
    """Orthonormale Spalten (Felder x 4 x Tage) und der Weg zurück zu B, C1, C2. Hängt nur von der Fensterlänge ab, nicht vom Kurs."""
    qr = [np.linalg.qr(_spalten(dt, *r)) for r in RASTER]
    return np.stack([q.T for q, _ in qr]).astype(np.float32), np.stack([np.linalg.inv(r)[1:] for _, r in qr]).astype(np.float32)


def anschlag(y: np.ndarray) -> np.ndarray:
    """y: Tage x Fälle, Log-Kurse eines Fensters. +1 Blase nach oben, -1 beschleunigter Absturz, 0 nichts."""
    dt, n = y.shape
    y = y - y.mean(0)
    q, zurueck = _basis(dt)
    daempfung = np.array([(w / m) ** 2 for _, m, w in RASTER], np.float32)
    yf = y.astype(np.float32)
    wert, feld = np.full(n, -1.0, np.float32), np.full(n, -1)
    for a in range(0, len(q), 135):
        g = (q[a:a + 135].reshape(-1, dt) @ yf).reshape(-1, 4, n)
        k = zurueck[a:a + 135] @ g
        gut = np.where(k[:, 0] ** 2 >= daempfung[a:a + 135, None] * (k[:, 1] ** 2 + k[:, 2] ** 2), (g**2).sum(1), -1)
        i = gut.argmax(0)
        besser = gut[i, np.arange(n)] > wert
        wert, feld = np.where(besser, gut[i, np.arange(n)], wert), np.where(besser, a + i, feld)
    aus = np.zeros(n, int)
    for r in np.unique(feld[feld >= 0]):
        f, m, w = RASTER[r]
        if f > .20 or w > 25 or w / np.pi * np.log((dt - 1 + f * dt) / (f * dt)) < 2.5:
            continue
        s = np.flatnonzero(feld == r)
        x = _spalten(dt, f, m, w)
        k = np.linalg.lstsq(x, y[:, s], rcond=None)[0]
        rest = y[:, s] - x @ k
        u, v = rest[:-1], np.diff(rest, axis=0)
        rho = (u * v).sum(0) / (u * u).sum(0)
        t = rho / np.sqrt(((v - rho * u) ** 2).sum(0) / (dt - 2) / (u * u).sum(0))
        ok = (np.abs(np.expm1(-rest)).max(0) <= .15) & (t <= -1.62)
        aus[s] = np.where(ok, -np.sign(k[1]), 0)
    return aus


def blasenwert(faelle: list[tuple[np.ndarray, int]]) -> np.ndarray:
    """faelle: (Log-Schlusskurse, Tag t). Je Fall Anteil der Fenster nach oben, nach unten und Zahl der Fenster."""
    aus = np.zeros((len(faelle), 3))
    for dt in FENSTER:
        da = [i for i, (c, t) in enumerate(faelle) if t + 1 >= dt]
        for a in range(0, len(da), 8000):
            teil = da[a:a + 8000]
            x = anschlag(np.column_stack([faelle[i][0][faelle[i][1] + 1 - dt:faelle[i][1] + 1] for i in teil]))
            aus[teil, 0] += x > 0
            aus[teil, 1] += x < 0
            aus[teil, 2] += 1
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.column_stack([np.where(aus[:, 2] >= MINDEST_FENSTER, aus[:, k] / aus[:, 2], np.nan) for k in (0, 1)] + [aus[:, 2]])
