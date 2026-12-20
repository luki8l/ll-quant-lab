"""Gegenrechnung zu Studie 17 (Technik), nur nach REGELN.md gebaut. Vom Lab kommen nur die Daten und die Wochenenden.

Aufbau: Je Aktie bleiben nur gültige Tage. Alle Kurse logarithmiert. Verkaufszonen sind gespiegelte Kaufzonen, deshalb gibt es jede Regel nur einmal.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

SEITEN = ("kauf", "verkauf")
VERFAHREN = ("elliott", "halte")
NAH, WEIT, HALB = .25, 3.0, .15
FENSTER, HISTORIE, VOR = 504, 252, 126
LAENGEN = tuple(range(125, 751, 25))
F_RASTER = (.01, .04, .08, .12, .16, .20, .26, .33)
M_RASTER = (.1, .3, .5, .7, .9)
W_RASTER = tuple(range(2, 26)) + (30, 40, 50)
WELLE = {2: "W2", 3: "W3", 4: "W4", 5: "W5", 6: "nach W5"}


# --- Wendepunkte --------------------------------------------------------------------------------------------------------

def wenden(H: list[float], L: list[float], s: float) -> list[tuple[int, float, int]]:
    """Bestätigte Wendepunkte (Tag, Kurs, +1 Hoch / -1 Tief). Ein Tag mit neuem Extrem prüft keine Umkehr von diesem Extrem."""
    aus, hi, ih, lo, il, r = [], H[0], 0, L[0], 0, 0
    for j in range(1, len(H)):
        h, l = H[j], L[j]
        if r > 0:
            if h > hi:
                hi, ih = h, j
            elif l <= hi - s:
                aus.append((ih, hi, 1))
                r, lo, il = -1, l, j
        elif r < 0:
            if l < lo:
                lo, il = l, j
            elif h >= lo + s:
                aus.append((il, lo, -1))
                r, hi, ih = 1, h, j
        else:
            neu_h, neu_l = h > hi, l < lo
            if neu_h:
                hi, ih = h, j
            if neu_l:
                lo, il = l, j
            oben = hi - s - l if not neu_h else -1.0      # so weit ist die Umkehr vom Hoch schon übertroffen
            unten = h - lo - s if not neu_l else -1.0
            if oben >= 0 and oben >= unten:
                aus.append((ih, hi, 1))
                r, lo, il = -1, l, j
            elif unten >= 0:
                aus.append((il, lo, -1))
                r, hi, ih = 1, h, j
    return aus


# --- Elliott ------------------------------------------------------------------------------------------------------------

def zaehlung(p: list[float], ext: float) -> dict[str, float]:
    """Aufwärtszählung P0.. mit laufendem Extrem seit dem letzten Punkt. Gibt die Mitten der Zonen zurück, leer bei Regelbruch."""
    n = len(p)
    if n == 2:
        if ext <= p[0]:
            return {}
        k = p[1] - .559 * (p[1] - p[0])
        return {"kauf": k, "verkauf": k + 1.618 * (p[1] - p[0])}
    if p[2] <= p[0]:
        return {}
    w1 = p[1] - p[0]
    if n == 3:
        return {"verkauf": p[2] + 1.618 * w1}
    if p[3] <= p[1]:
        return {}
    w3 = p[3] - p[2]
    if n == 4:
        k = p[3] - .382 * w3
        return {"kauf": k, "verkauf": k + w1} if ext > p[1] and k > p[1] else {}
    if p[4] <= p[1]:
        return {}
    if n == 5:
        return {} if w3 < w1 and w3 < ext - p[4] else {"verkauf": p[4] + min(w1, w3)}
    w5 = p[5] - p[4]
    return {"kauf": p[4]} if p[5] > p[3] and not (w3 < w1 and w3 < w5) else {}


def elliott(H: np.ndarray, L: np.ndarray, c: float, d: float) -> dict[str, tuple[float, int, float]]:
    """Je Seite (Abstand des nahen Rands in d, Punkte mit Vorzeichen der Zählung, Schwelle)."""
    aus: dict[str, tuple[float, int, float]] = {}
    Hl, Ll = H.tolist(), L.tolist()
    for schwelle in (2.0, 1.4, 1.0):
        w = wenden(Hl, Ll, schwelle * d)
        if len(w) < 2:
            continue
        nach = w[-1][0] + 1
        hoch, tief = float(H[nach:].max()), float(L[nach:].min())
        for n in range(min(6, len(w)), 1, -1):
            teil = w[-n:]
            s = -teil[0][2]                                   # +1: P0 ist ein Tief, Zählung aufwärts
            p = [s * x[1] for x in teil]
            runter = n % 2 == 0                               # gespiegelt: nach gerader Punktzahl läuft die Welle abwärts
            ext = (min if runter else max)(s * hoch, s * tief)
            for art, mitte in zaehlung(p, ext).items():
                kauf = (art == "kauf") == (s > 0)
                seite, mitte = SEITEN[0 if kauf else 1], s * mitte
                if seite in aus:
                    continue
                rand = mitte + HALB * d if kauf else mitte - HALB * d
                a = (c - rand) / d if kauf else (rand - c) / d
                schon = tief <= rand if kauf else hoch >= rand
                if NAH <= a <= WEIT and not schon:
                    aus[seite] = (a, s * n, schwelle)
        if len(aus) == 2:
            break
    return aus


# --- Haltezonen ---------------------------------------------------------------------------------------------------------

def halte(H: np.ndarray, L: np.ndarray, c: float, d: float) -> dict[str, tuple[float, int]]:
    w = wenden(H.tolist(), L.tolist(), d)
    if len(w) < 2:
        return {}
    x = np.array([p[1] for p in w])
    nahe = np.abs(x[:, None] - x[None, :]) <= HALB * d
    zahl = nahe.sum(1)
    mitte = nahe @ x / zahl
    aus = {}
    for seite, a in (("kauf", (c - mitte) / d - HALB), ("verkauf", (mitte - c) / d - HALB)):
        ok = np.flatnonzero((zahl >= 2) & (a >= NAH) & (a <= WEIT))
        if len(ok):
            b = min(ok, key=lambda i: (-zahl[i], a[i]))
            aus[seite] = (float(a[b]), int(zahl[b]))
    return aus


# --- Blasen-Formel ------------------------------------------------------------------------------------------------------

class Raster:
    """Alle 1.080 Formeln für eine Fensterlänge. Q ist die Orthonormalbasis, R gibt die Koeffizienten zurück."""

    def __init__(self, n: int):
        self.n = n
        self.f, self.m, self.w = (a.ravel() for a in np.meshgrid(F_RASTER, M_RASTER, W_RASTER, indexing="ij"))
        bis = (n - 1 + self.f[:, None] * n - np.arange(n)) / n          # tc - t in Fensterlängen
        hoch = bis ** self.m[:, None]
        wl = self.w[:, None] * np.log(bis)
        self.x = np.stack([np.ones_like(hoch), hoch, hoch * np.cos(wl), hoch * np.sin(wl)], 2)
        self.q, r = np.linalg.qr(self.x)
        self.ri = np.linalg.inv(r)
        self.schwingungen = self.w / np.pi * np.log(bis[:, 0] / bis[:, -1])
        self.erlaubt = (self.f <= .20 + 1e-12) & (self.w <= 25) & (self.schwingungen >= 2.5)

    def schlagen_an(self, y: np.ndarray) -> np.ndarray:
        """y: Reihen x Tage (Log-Schlusskurse). +1 Blase nach oben, -1 nach unten, 0 nichts."""
        S, G = len(y), len(self.f)
        mitte = y.mean(1, keepdims=True)
        z = y - mitte
        g = (z @ self.q.transpose(1, 0, 2).reshape(self.n, -1)).reshape(S, G, 4)
        fehler = (z ** 2).sum(1)[:, None] - (g ** 2).sum(2)
        ko = np.einsum("gjk,sgk->sgj", self.ri[:, 1:], g, optimize=True)
        daempfung_ok = self.m * np.abs(ko[:, :, 0]) >= self.w * np.hypot(ko[:, :, 1], ko[:, :, 2])
        fehler = np.where(daempfung_ok, fehler, np.inf)
        b = fehler.argmin(1)
        aus = np.zeros(S, np.int8)
        for i in np.flatnonzero(np.isfinite(fehler[np.arange(S), b]) & self.erlaubt[b]):
            k = b[i]
            e = z[i] - self.q[k] @ g[i, k]
            if np.abs(np.expm1(-e)).max() > .15:
                continue
            if dickey_fuller(e) <= -1.62:
                aus[i] = 1 if ko[i, k, 0] < 0 else -1
        return aus


def dickey_fuller(e: np.ndarray) -> float:
    """t-Wert von rho in e(t) - e(t-1) = rho e(t-1) + Rest, ohne Konstante."""
    x, dy = e[:-1], np.diff(e)
    xx = x @ x
    rho = (x @ dy) / xx
    rest = dy - rho * x
    return float(rho / np.sqrt(rest @ rest / (len(x) - 1) / xx))


def blasen(reihen: list[np.ndarray], tage: list[np.ndarray], laengen: tuple[int, ...] = LAENGEN, stueck: int = 1500) -> list[np.ndarray]:
    """Je Aktie eine Tafel Stichtag x (Fenster vorhanden, Treffer oben, Treffer unten)."""
    aus = [np.zeros((len(t), 3), int) for t in tage]
    wer = np.array([(i, j, t) for i, x in enumerate(tage) for j, t in enumerate(x)], int).reshape(-1, 3)
    for n in laengen:
        r = Raster(n)
        da = wer[wer[:, 2] >= n - 1]
        for a in range(0, len(da), stueck):
            teil = da[a:a + stueck]
            s = r.schlagen_an(np.stack([reihen[i][t - n + 1:t + 1] for i, _, t in teil]))
            for (i, j, _), v in zip(teil, s):
                aus[i][j] += (1, v > 0, v < 0)
    return aus


# --- Was danach passiert ------------------------------------------------------------------------------------------------

def ausgang(H: np.ndarray, L: np.ndarray, C: np.ndarray, a: np.ndarray, grenze: float = 1.0, warten: int = 63, danach: int = 63, sofort: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Kaufzone mit nahem Rand bei -a. H, L, C: Wege ab dem Tag nach dem Stichtag, in d, Null ist der Schlusskurs. Gibt Tag der Berührung (-1 nie) und gedreht (1/0, nan) zurück."""
    n = len(a)
    if sofort:
        tag = np.zeros(n, int)
    else:
        tief = np.minimum.accumulate(L[:, :warten], 1)
        tag = (tief > -a[:, None]).sum(1)
        tag[tag == warten] = -1
    dreh = np.full(n, np.nan)
    w = np.flatnonzero(tag >= 0)
    if len(w):
        j = tag[w, None] + np.arange(danach)
        x = np.take_along_axis(C[w], j, 1) + a[w, None]
        g, s = x >= grenze, x <= -grenze
        eg, es = np.where(g.any(1), g.argmax(1), danach), np.where(s.any(1), s.argmax(1), danach)
        dreh[w] = np.where(eg < es, 1.0, np.where(es < eg, 0.0, x[:, -1] > 0))
    return tag, dreh


def seite_drehen(w: dict[str, np.ndarray], seite: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    return (w["H"], w["L"], w["C"]) if seite == "kauf" else (-w["L"], -w["H"], -w["C"])


def ziehungen(wochen: int, zuege: int = 10_000, block: int = 26, start: int = 17_006) -> np.ndarray:
    """Gewicht jeder Woche je Bootstrap. Feste Blöcke von 26 Wochen, am Ende geht es vorn weiter."""
    rng = np.random.default_rng(start)
    stuecke = -(-wochen // block)
    i = (rng.integers(0, wochen, (zuege, stuecke, 1)) + np.arange(block)).reshape(zuege, -1)[:, :wochen] % wochen
    g = np.zeros((zuege, wochen))
    np.add.at(g, (np.arange(zuege)[:, None], i), 1)
    return g


def je_woche(woche: np.ndarray, werte: np.ndarray, W: int) -> np.ndarray:
    ok = np.isfinite(werte)
    return np.bincount(woche[ok], werte[ok], W)


def spanne(x: np.ndarray, q: tuple[float, float] = (.025, .975)) -> list[float]:
    return [float(v) for v in np.nanquantile(x, q)]


# --- Alles zusammen -----------------------------------------------------------------------------------------------------

def aktie(d, i: int) -> dict[str, np.ndarray]:
    """Gültige Tage einer Aktie, Hoch, Tief, Schluss logarithmiert und nur um Splits bereinigt."""
    with np.errstate(invalid="ignore", divide="ignore"):
        f = d.kurs[:, i] / d.c[:, i]
        h, l, c = np.log(d.h[:, i] * f), np.log(d.l[:, i] * f), np.log(d.kurs[:, i])
    z = np.flatnonzero(np.isfinite(h) & np.isfinite(l) & np.isfinite(c))
    c = c[z]
    md = np.full(len(z), np.nan)
    if len(z) > 63:
        md[63:] = np.lib.stride_tricks.sliding_window_view(np.diff(c), 63).std(1, ddof=1) * 21**.5
    return {"zeile": z, "H": h[z], "L": l[z], "C": c, "d": md}


def stellen(a: dict, wochen: np.ndarray, vor: int) -> tuple[np.ndarray, np.ndarray]:
    """Wochen, an deren letztem Handelstag die Aktie gültig ist, mit 252 Tagen Historie und vor Tagen danach. Gibt (Woche, Platz in der Reihe)."""
    p = np.searchsorted(a["zeile"], wochen)
    ok = p < len(a["zeile"])
    ok[ok] &= a["zeile"][p[ok]] == wochen[ok]
    ok &= (p >= HISTORIE - 1) & (p + vor < len(a["zeile"]))
    return np.flatnonzero(ok), p[ok]


def zonen(a: dict, t: int) -> dict[str, dict]:
    s = slice(max(0, t - FENSTER + 1), t + 1)
    H, L, c, d = a["H"][s], a["L"][s], float(a["C"][t]), float(a["d"][t])
    return {"elliott": elliott(H, L, c, d), "halte": halte(H, L, c, d)}


def anteil(gut: np.ndarray, alle: np.ndarray) -> float:
    return float(np.sum(gut) / np.sum(alle)) if np.sum(alle) else float("nan")


def auswerten(d, wochenschluesse, stichproben: list[tuple[str, str]], perm: int = 100, zuege: int = 10_000, mit_blasen: bool = True) -> dict:
    uhr = time.time()
    tage, k = d.tage, d.n_test
    wo = wochenschluesse(tage, "2018-06-01")
    W = len(wo)
    akt = [aktie(d, i) for i in range(len(d.namen))]

    # 1. Zonen aller Aktienwochen der Testaktien
    wer, woche, ort = [], [], []
    for i in range(k):
        w, p = stellen(akt[i], wo, VOR)
        wer += [i] * len(w); woche += w.tolist(); ort += p.tolist()
    wer, woche, ort = (np.array(x, int) for x in (wer, woche, ort))
    N = len(wer)
    weg = {}
    md = np.array([akt[i]["d"][t] for i, t in zip(wer, ort)])
    null = np.array([akt[i]["C"][t] for i, t in zip(wer, ort)])
    for s in "HLC":
        weg[s] = (np.stack([akt[i][s][t + 1:t + VOR + 1] for i, t in zip(wer, ort)]) - null[:, None]) / md[:, None]
    ab = {(v, s): np.full(N, np.nan) for v in VERFAHREN for s in SEITEN}
    art = {x: np.zeros(N, int) for x in ab}
    stufe = {s: np.zeros(N) for s in SEITEN}
    for j in range(N):
        z = zonen(akt[wer[j]], ort[j])
        for v in VERFAHREN:
            for s, e in z[v].items():
                ab[v, s][j], art[v, s][j] = e[0], e[1]
                if v == "elliott":
                    stufe[s][j] = e[2]
    print(f"{N} Aktienwochen, {W} Wochen, {time.time() - uhr:.0f} s", flush=True)
    W_da = int(woche.max()) + 1                                # letzte Woche mit 126 Tagen danach
    gew = ziehungen(W_da, zuege)

    # 2. Echte und vertauschte Zonen
    kz: dict = {"aktienwochen": N, "wochen": W_da}
    rng = np.random.default_rng(99)
    vorsprung, ergebnis = {}, {}
    for v in VERFAHREN:
        boot, punkt = [], []
        for s in SEITEN:
            w = np.flatnonzero(np.isfinite(ab[v, s]))
            HLC = [x[w] for x in seite_drehen(weg, s)]
            a = ab[v, s][w]
            tag, dreh = ausgang(*HLC, a)
            zt, zd = np.zeros(len(w)), np.zeros(len(w))         # je Aktienwoche: wie oft berührt und gedreht über alle Vertauschungen
            bew_z = []
            quote_je = []
            for _ in range(perm):
                tz, dz = ausgang(*HLC, rng.permutation(a))
                zt += tz >= 0; zd += np.nan_to_num(dz)
                quote_je.append(np.nanmean(dz))
                b = np.flatnonzero(tz >= 0)
                bew_z.append(np.mean(HLC[2][b, tz[b] + 21] - HLC[2][b, tz[b]]))
            g = woche[w]
            tafel = np.stack([np.bincount(g, np.nan_to_num(dreh), W_da), np.bincount(g, tag >= 0, W_da), np.bincount(g, zd, W_da), np.bincount(g, zt, W_da)], 1)
            summe = gew @ tafel
            boot.append(summe[:, 0] / summe[:, 1] - summe[:, 2] / summe[:, 3])
            echt, zufall = np.nanmean(dreh), anteil(zd, zt)
            punkt.append(echt - zufall)
            b = np.flatnonzero(tag >= 0)
            richtung = 1 if s == "kauf" else -1
            bewegung = richtung * (HLC[2][b, tag[b] + 21] - HLC[2][b, tag[b]])   # Kursbewegung mit echtem Vorzeichen
            ergebnis[v, s] = {"w": w, "tag": tag, "dreh": dreh, "zt": zt, "zd": zd}
            lang = ausgang(*HLC, a, danach=64)[1] if HLC[2].shape[1] >= 126 else dreh
            kz[f"{v}_{s}"] = {"zonen": len(w), "beruehrt": int((tag >= 0).sum()), "drehquote": float(echt), "zufall": float(zufall), "zufall_streuung": float(np.std(quote_je)), "beruehrt_anteil_zufall": float(zt.sum() / perm / len(w)),
                              "abstand_mittel": float(a.mean()), "bewegung21": float(bewegung.mean()), "bewegung21_zufall": float(richtung * np.mean(bew_z)), "drehquote_64_schluesse": float(np.nanmean(lang)),
                              "drehquote_075": float(np.nanmean(ausgang(*HLC, a, .75)[1])), "drehquote_15": float(np.nanmean(ausgang(*HLC, a, 1.5)[1])), "weder_noch": float(np.mean([not (np.abs(HLC[2][i, t:t + 63] + x) >= 1).any() for i, (t, x) in enumerate(zip(tag, a)) if t >= 0]))}
        vorsprung[v] = {"wert": float(np.mean(punkt)), "intervall": spanne(np.mean(boot, 0)), "kauf": punkt[0], "verkauf": punkt[1]}
    print(f"Zonen und Zufall fertig, {time.time() - uhr:.0f} s", flush=True)

    # 3. Ansichten: je Welle und je Zahl der Punkte
    def gruppe(v: str, wahl) -> dict:
        z = {}
        for s in SEITEN:
            e = ergebnis[v, s]
            m = wahl(art[v, s][e["w"]])
            z[s] = {"zonen": int(m.sum()), "beruehrt": int((e["tag"][m] >= 0).sum()), "drehquote": anteil(np.nan_to_num(e["dreh"][m]), e["tag"][m] >= 0), "zufall": anteil(e["zd"][m], e["zt"][m])}
        n = sum(x["beruehrt"] for x in z.values())
        z["beide"] = {"zonen": sum(x["zonen"] for x in z.values()), "beruehrt": n, "drehquote": sum(x["drehquote"] * x["beruehrt"] for x in z.values() if x["beruehrt"]) / n if n else None}
        return z
    wellen = {name: gruppe("elliott", lambda a, p=p: np.abs(a) == p) for p, name in WELLE.items()}
    wellen["aufwaerts"] = gruppe("elliott", lambda a: a > 0)
    wellen["abwaerts"] = gruppe("elliott", lambda a: a < 0)
    punkte = {name: gruppe("halte", f) for name, f in (("2", lambda a: a == 2), ("3", lambda a: a == 3), ("4", lambda a: a == 4), ("5+", lambda a: a >= 5))}
    kz["elliott_schwellen"] = {s: {str(x): int((stufe[s] == x).sum()) for x in (2.0, 1.4, 1.0)} for s in SEITEN}

    # 4. Erreicht in 63 Tagen
    stufen = np.arange(.25, 3.01, .25)
    frueh = tage[wo[woche]] < pd.Timestamp("2022-01-01")
    tabelle, frueh_tab = {}, {}
    for s in SEITEN:
        L = seite_drehen(weg, s)[1][:, :63].min(1)
        treffer = L[:, None] <= -stufen
        zug = gew @ np.stack([np.bincount(woche, t, W_da) for t in treffer.T.astype(float)] + [np.bincount(woche, minlength=W_da)], 1)
        tabelle[s] = {f"{x:.2f}": [float(treffer[:, j].mean())] + spanne(zug[:, j] / zug[:, -1], (.05, .95)) for j, x in enumerate(stufen)}
        frueh_tab[s] = treffer[frueh].mean(0)

    # 5. Eichtest (Zusatz)
    eich = eichen(ergebnis, ab, wer, woche, ort, frueh, frueh_tab, stufen, gew, W_da, k)

    # 6. Blasen-Formel
    blase = {}
    if mit_blasen:
        blase, vorsprung["blase"] = blasentest(akt, k, wochenschluesse(tage, "2014-06-01"), tage, wo, wer, woche, ort, weg, md, gew, W_da)
        print(f"Blasen fertig, {time.time() - uhr:.0f} s", flush=True)

    besteht = {v: bool(x["wert"] is not None and x["wert"] >= .02 and x["intervall"][0] > 0) for v, x in vorsprung.items()}
    urteil = "haelt" if besteht["elliott"] and besteht["halte"] else "teils" if any(besteht.values()) else "kippt"

    proben = {}
    for name, tag in stichproben:
        i = next((x for x in range(k, len(d.namen)) if d.namen[x] == name), None)
        if i is None:
            continue
        zeile = int(tage.searchsorted(pd.Timestamp(tag), side="right") - 1)
        p = int(np.searchsorted(akt[i]["zeile"], zeile))
        if p < HISTORIE - 1 or p >= len(akt[i]["zeile"]) or akt[i]["zeile"][p] != zeile:
            proben[f"{name} {tag}"] = None
            continue
        z = zonen(akt[i], p)
        proben[f"{name} {tage[zeile].date()}"] = {"d": float(akt[i]["d"][p]), "elliott": {s: {"nah": e[0], "fern": e[0] + 2 * HALB, "welle": WELLE[abs(e[1])], "zaehlung": "auf" if e[1] > 0 else "ab", "schwelle": e[2]} for s, e in z["elliott"].items()},
                                                  "halte": {s: {"nah": e[0], "fern": e[0] + 2 * HALB, "punkte": e[1]} for s, e in z["halte"].items()}}
    je_aktie = {d.namen[i]: [int((wer == i).sum())] + [int((np.isfinite(ab[x]) & (wer == i)).sum()) for x in ab] for i in range(k)}
    return {"urteil": urteil, "von": str(tage[wo[woche.min()]].date()), "bis": str(tage[wo[woche.max()]].date()),
            "kriterien": [{"text": f"{v}: Vorsprung vor dem Zufall mindestens 2 Punkte, Intervall über null", "wert": x["wert"], "grenze": .02, "intervall": x["intervall"], "erfuellt": besteht[v]} for v, x in vorsprung.items()],
            "kennzahlen": kz | {"vorsprung": vorsprung, "wellen": wellen, "haltepunkte": punkte, "blase": blase, "eichtest": eich, "je_aktie": {n: " ".join(map(str, x)) for n, x in je_aktie.items()}, "letzter_tag": str(tage[-1].date())},
            "bild": {"erreicht63": tabelle, "stichproben": proben}, "hinweise": []}


def blasentest(akt, k, wochen14, tage, wo, wer, woche, ort, weg, md, gew, W_da) -> tuple[dict, dict]:
    """Alarmgrenzen aus Juni 2014 bis Mai 2018, danach Alarm gegen die zehn ähnlichsten Testaktien derselben Woche."""
    eich = wochen14[tage[wochen14] < pd.Timestamp("2018-06-01")]
    vorher = [stellen(akt[i], eich, 0) for i in range(k)]
    pl = [np.concatenate([vorher[i][1], ort[wer == i]]) for i in range(k)]
    tafeln = blasen([akt[i]["C"] for i in range(k)], pl)
    alt = np.concatenate([tafeln[i][:len(vorher[i][1])] for i in range(k)])
    neu = np.zeros((len(wer), 3), int)
    for i in range(k):
        neu[wer == i] = tafeln[i][len(vorher[i][1]):]
    alt = alt[alt[:, 0] >= 10]
    gut = neu[:, 0] >= 10
    aus = {"eichwochen": len(alt), "bewertet": int(gut.sum())}
    alarm, grenze = {}, {}
    for j, name in ((1, "oben"), (2, "unten")):
        w = alt[:, j] / alt[:, 0]
        grenze[name] = float(np.sort(w)[::-1][int(np.ceil(.05 * len(w))) - 1])          # diesen Wert haben 5 % der Aktienwochen erreicht
        alarm[name] = gut & (neu[:, j] / np.maximum(neu[:, 0], 1) >= grenze[name] - 1e-12) & (neu[:, j] >= 2)
        stufen = {str(x): float((alt[:, j] >= x).mean()) for x in range(1, 9)}
        aus[name] = {"grenze": grenze[name], "quantil95": float(np.quantile(w, .95)), "anteil_erreicht_2014_18": float((w >= grenze[name] - 1e-12).mean()), "anteil_mindestens_x_fenster": stufen, "alarme": int(alarm[name].sum())}
    ruhig = gut & ~alarm["oben"] & ~alarm["unten"]
    jahr = np.array([akt[i]["C"][t] - akt[i]["C"][t - 252] if t >= 252 else np.nan for i, t in zip(wer, ort)]) / md
    boot, punkt = [], []
    for name, seite in (("unten", "kauf"), ("oben", "verkauf")):
        HLC = seite_drehen(weg, seite)
        _, dreh = ausgang(*HLC, np.zeros(len(wer)), sofort=True)
        a = np.flatnonzero(alarm[name])
        vgl, zahl = np.full(len(a), np.nan), np.zeros(len(a), int)
        for x, j in enumerate(a):
            m = np.flatnonzero(ruhig & (woche == woche[j]) & np.isfinite(jahr))
            m = m[np.argsort(np.abs(jahr[m] - jahr[j]), kind="stable")[:10]]
            zahl[x] = len(m)
            vgl[x] = dreh[m].mean() if len(m) else np.nan
        richtung = 1 if seite == "kauf" else -1
        aus[name] |= {"drehquote": float(dreh[a].mean()) if len(a) else None, "vergleich": float(np.nanmean(vgl)) if len(a) else None, "wenigste_vergleiche": int(zahl.min()) if len(a) else 0, "wochen_mit_alarm": int(len(np.unique(woche[a]))), "aktien_mit_alarm": int(len(np.unique(wer[a]))),
                      "bewegung21": float(richtung * np.mean(HLC[2][a, 20])) if len(a) else None, "jahr_d_mittel": float(np.nanmean(jahr[a])) if len(a) else None, "quote_alle_ruhigen": float(dreh[ruhig].mean())}
        if len(a) >= 100:
            t = np.stack([np.bincount(woche[a], dreh[a], W_da), np.bincount(woche[a], np.nan_to_num(vgl), W_da), np.bincount(woche[a], minlength=W_da)], 1)
            z = gew @ t
            with np.errstate(invalid="ignore", divide="ignore"):
                boot.append((z[:, 0] - z[:, 1]) / z[:, 2])
            punkt.append(float(dreh[a].mean() - np.nanmean(vgl)))
            aus[name]["intervall"] = spanne(boot[-1])
    if not punkt:
        return aus, {"wert": None, "intervall": [None, None]}
    return aus, {"wert": float(np.mean(punkt)), "intervall": spanne(np.mean(boot, 0)), "seiten": len(punkt)}


# --- Eichtest der Zahlen je Aktie (Zusatz) ------------------------------------------------------------------------------

def beruehrungen(tag: np.ndarray, dreh: np.ndarray, aktien: np.ndarray, platz: np.ndarray, k: int) -> np.ndarray:
    """Je Aktie (Drehungen, Berührungen): mehrere Zonenwochen mit demselben Berührungstag zählen einmal, mit ihrem Mittel."""
    b = tag >= 0
    t = pd.DataFrame({"a": aktien[b], "t": platz[b] + tag[b], "x": dreh[b]}).groupby(["a", "t"]).x.mean().reset_index()
    return np.stack([np.bincount(t.a, t.x, k), np.bincount(t.a, minlength=k)], 1)


def staerke(kn: np.ndarray) -> tuple[float, float]:
    """Mittel und gedachte Berührungen: Streuung der Quoten zwischen den Aktien minus Zufallsrauschen."""
    g, n = kn[kn[:, 1] > 0].T
    mu = g.sum() / n.sum()
    q = g / n
    v = np.sum(n * (q - mu) ** 2) / n.sum() - mu * (1 - mu) * len(n) / n.sum()     # mit Berührungen gewichtet
    return float(mu), float(np.clip(mu * (1 - mu) / v - 1, 10, 1000)) if v > 0 else 1000.0


def eichen(erg, ab, wer, woche, ort, frueh, frueh_tab, stufen, gew, W_da, k) -> dict:
    ist, soll, abst = [], [], []
    drin, aus, rng = [], {}, np.random.default_rng(5)
    for (v, s), e in erg.items():
        w = e["w"]
        sp = ~frueh[w]
        a = ab[v, s][w]
        ist.append(e["tag"][sp] >= 0); soll.append(np.interp(a[sp], stufen, frueh_tab[s])); abst.append(a[sp])
        alt = beruehrungen(e["tag"][~sp], e["dreh"][~sp], wer[w][~sp], ort[w][~sp], k)
        neu = beruehrungen(e["tag"][sp], e["dreh"][sp], wer[w][sp], ort[w][sp], k)
        mu, M = staerke(alt)
        g = woche[w][~sp]
        t = gew @ np.stack([np.bincount(g, np.nan_to_num(e["dreh"][~sp]), W_da), np.bincount(g, e["tag"][~sp] >= 0, W_da)], 1)
        zug = np.clip(mu + t[:, 0] / t[:, 1] - np.nanmean(e["dreh"][~sp]), .01, .99)
        treffer = []
        for i in np.flatnonzero(neu[:, 1] >= 5):
            m = rng.choice(zug, 4000)
            p = rng.beta(m * M + alt[i, 0], (1 - m) * M + alt[i, 1] - alt[i, 0])
            K = rng.binomial(int(neu[i, 1]), p)
            x = round(float(neu[i, 0]))
            u = (K < x).mean() + rng.random() * (K == x).mean()
            treffer.append(.1 <= u <= .9)
        drin += treffer
        aus[f"{v}_{s}"] = {"mittel": mu, "staerke": M, "eigene_beruehrungen": int(alt[:, 1].sum()), "drin": float(np.mean(treffer)) if treffer else None, "faelle": len(treffer)}
    ist, soll, abst = (np.concatenate(x) for x in (ist, soll, abst))
    for name, m in (("bis 1 d", abst <= 1), ("1 bis 2 d", (abst > 1) & (abst <= 2)), ("ueber 2 d", abst > 2)):
        aus["erreichen " + name] = [float(ist[m].mean()), float(soll[m].mean())] if m.any() else None
    return aus | {"drehen_drin": float(np.mean(drin)) if drin else None, "drehen_faelle": len(drin)}


PROBEN = [("AAPL", "2020-04-17"), ("NVDA", "2023-06-30"), ("LLY", "2024-08-16"), ("IBM", "2019-10-18"), ("COST", "2022-06-17")]


def rechnen() -> dict:
    from lab import zone as z
    from .zone import laden
    d, info = laden()
    print("Testaktien:", d.n_test, "Tage:", d.tage[0].date(), d.tage[-1].date(), flush=True)
    return auswerten(d, z.wochenschluesse, PROBEN)
