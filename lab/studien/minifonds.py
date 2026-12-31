"""Nr. 53, Mini-Hedgefonds: Taugt das Rezept aus dem Instagram-Post? Regeln in REGELN.md, Nr. 53.

Vorbild: quantscience_ (Instagram, 30.12.2026). Dahinter Novy-Marx, "Quality Investing". Gegenstimmen: Leippold, Rueegg (2018) und Tickerguard (2026).
Daten in minifonds_daten.py. Ins Repo kommen nur Ränge, Kennzahlen und Renditen in Prozent, keine Kurse."""
from __future__ import annotations

import base64
import itertools
import json
import math
from bisect import bisect_right

import numpy as np
import pandas as pd

from . import werkzeug as w
from .minifonds_daten import ENDE, FRISTEN, branche, laden, staende

AB, OFFEN_BIS, FORUM_AB = pd.Period("2011-07"), pd.Period("2020-12"), pd.Period("2010-01")
ANTEIL, DECKEL, KOSTEN = .9, .3, .001
SORTEN = ("momentum", "value", "quality")
MISCHUNG = [m for n in (1, 2, 3) for m in itertools.combinations(range(3), n)]
PLAETZE = (2, 5, 10, 20, 40)
TRICKS = ("bremse", "band", "branche", "ruhig")
FONDS = [(m, n, g, t) for m in MISCHUNG for g in ((0, 1) if len(m) > 1 else (0,)) for n in PLAETZE for t in itertools.product((0, 1), repeat=4)]
ORIGINAL = FONDS.index(((0, 1, 2), 2, 0, (0, 0, 0, 0)))
AFFEN = 5000


# --- Ränge und Renditen je Monat ----------------------------------------------------------------------------------------

class Welt:
    """Alles, was man an jedem Umbautag wusste, und was danach passierte. Zeilen: Monate, Spalten: Aktien."""

    def __init__(self, namen, monate, werte, drin, vol, r, tot, cash, spy, unten, bra, firma, kuerzel):
        self.namen, self.monate, self.werte, self.drin, self.vol, self.r, self.tot = namen, monate, werte, drin, vol, r, tot
        self.cash, self.spy, self.unten, self.bra, self.firma, self.kuerzel = cash, spy, unten, bra, firma, kuerzel
        self.folge = [[self._folge(werte[s][j], drin[j], firma[j]) for j in range(len(monate))] for s in range(3)]
        self._gesamt: dict = {}

    @staticmethod
    def _folge(x: np.ndarray, drin: np.ndarray, firma: np.ndarray) -> np.ndarray:
        """Aktien vom besten zum schlechtesten Wert. Von einer Firma mit mehreren Aktiengattungen zählt nur die erste."""
        k = np.flatnonzero(drin & np.isfinite(x))
        k = k[np.argsort(-x[k], kind="stable")]
        _, erste = np.unique(firma[k], return_index=True)
        return k[np.sort(erste)]

    def gesamt(self, m: tuple, j: int) -> np.ndarray:
        """Gesamtnote: Mittel der Ränge, nur Aktien mit einem Rang in jeder beteiligten Strategie."""
        if (m, j) not in self._gesamt:
            note, n = np.zeros(len(self.namen)), np.zeros(len(self.namen), int)
            for s in m:
                f = self.folge[s][j]
                note[f] += 1 - np.arange(len(f)) / max(1, len(f) - 1)
                n[f] += 1
            self._gesamt[m, j] = self._folge(np.where(n == len(m), note / len(m), np.nan), self.drin[j], self.firma[j])
        return self._gesamt[m, j]


def umbautage(kal: pd.DatetimeIndex, von: pd.Period, bis: pd.Period, tag: int = 1) -> tuple[list[int], list[int]]:
    """Plätze im Kalender: Rangtage (ein Handelstag davor) und Handelstage (der tag-te des Monats), dazu der Handelstag nach dem letzten Monat."""
    p = kal.to_period("M")
    handel = []
    for m in pd.period_range(von, bis + 1, freq="M"):
        d = np.flatnonzero(p == m)
        if m <= bis:
            handel.append(int(d[min(tag, len(d)) - 1]))
        else:
            handel.append(int(d[min(tag, len(d)) - 1]) if len(d) >= tag else len(kal) - 1)
    return [h - 1 for h in handel], handel


def welt(D: dict, von: pd.Period, bis: pd.Period, tag: int = 1, fest: pd.Timestamp | None = None, hellsehen: bool = False, nur_kurse: bool = False) -> Welt:
    """fest: Mitglieder dieses Tages für alle Monate (Falle 1). hellsehen: Bilanzen gelten ab dem Stichtag (Falle 2)."""
    K, kal, st = D["kurse"], D["kal"], [x for x in D["stuecke"] if x["name"]]
    rang, handel = umbautage(kal, von, bis, tag)
    vor, _ = umbautage(kal, von - 12, bis, tag)  # Rangtage der zwölf Monate davor
    namen = sorted({x["name"] for x in st})
    nr = {n: i for i, n in enumerate(namen)}
    M, S = len(handel) - 1, len(namen)
    werte = np.full((3, M, S), np.nan)
    drin, tot = np.zeros((M, S), bool), np.zeros((M, S), bool)
    vol, r, firma, kuerzel = np.full((M, S), np.nan), np.zeros((M, S)), np.tile(-1 - np.arange(S), (M, 1)), np.full((M, S), "", object)
    pleite = {(k, pd.Timestamp(t)) for t, k in D["liste"]["pleite"]}
    O, C = np.array([K.o[n] for n in namen]).T, np.array([K.c[n] for n in namen]).T
    RK = np.array([K.rk[n] for n in namen]).T
    F, FF = pd.DataFrame(C).ffill(limit=5).to_numpy(), pd.DataFrame(C).ffill().to_numpy()  # FF: War eine Aktie am Verkaufstag ausgesetzt, zählt ihr letzter Kurs
    lr = np.full_like(C, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        lr[1:] = C[1:] / F[:-1] - 1
    ende = np.array([K.ende[n] for n in namen])
    bra = np.full(S, "", object)
    stand = D["stand_hell"] if hellsehen else D["stand_echt"]
    for j in range(M):
        t, h, h2 = rang[j], handel[j], handel[j + 1]
        heute = kal[t]
        stich = fest if fest is not None else heute
        for x in st:
            if not x["von"] <= stich < x["bis"]:
                continue
            i = nr[x["name"]]
            if drin[j, i] or not np.isfinite(F[t, i]) or ende[i] < h:
                continue
            auf = O[h, i] if np.isfinite(O[h, i]) else F[h - 1, i]
            if not np.isfinite(auf) or auf <= 0:
                continue
            drin[j, i], kuerzel[j, i], firma[j, i] = True, x["kuerzel"], x["cik"] or -1 - i
            bra[i] = bra[i] or branche(D["sic"].get(x["cik"], 0))
            if ende[i] < h2:
                tot[j, i] = True
                r[j, i] = C[ende[i], i] / auf - 1
                if any(k == x["kuerzel"] and abs((d - kal[ende[i]]).days) <= 40 for k, d in pleite):
                    r[j, i] = -1.0
            else:
                raus = O[h2, i] if np.isfinite(O[h2, i]) else FF[h2 - 1, i]
                r[j, i] = raus / auf - 1
            # Momentum: Kurs vor einem Monat durch Kurs vor zwölf Monaten
            a, b = F[vor[j + 11], i], F[vor[j], i]
            if np.isfinite(a) and np.isfinite(b) and b > 0:
                werte[0, j, i] = a / b - 1
            q = lr[max(0, t - 251): t + 1, i]
            if np.isfinite(q).sum() >= 120:
                vol[j, i] = np.nanstd(q)
            if nur_kurse:
                continue
            for c in (x["cik"], (x["cik"], x["vorher"]) if x["vorher"] else None):
                z = _stand(stand, c, heute)
                if z is None:
                    continue
                tage = (heute - pd.Timestamp("1970-01-01")).days
                if not np.isfinite(werte[1, j, i]) and np.isfinite(z["gewinn"]) and z["passt"] and np.isfinite(z["aktien"]) and tage - z["stichtag"] <= FRISTEN and np.isfinite(RK[t, i]):
                    cap = z["aktien"] * K.stueckzahl(x["name"], z["eingereicht"], heute) * RK[t, i]
                    if 5e8 <= cap <= 2e13:
                        werte[1, j, i] = z["gewinn"] / cap
                sic = D["sic"].get(x["cik"], 0)
                if not np.isfinite(werte[2, j, i]) and np.isfinite(z["roh"]) and z["vermoegen"] > 0 and tage - z["stichtag_roh"] <= FRISTEN and not 6000 <= sic <= 6999 and (z["selbst"] or not (4000 <= sic <= 4799 or 5810 <= sic <= 5812)):
                    q_ = z["roh"] / z["vermoegen"]
                    if abs(q_) <= 1.5:
                        werte[2, j, i] = q_
    assert np.isfinite(r).all(), [(namen[i], str(kal[handel[j]].date())) for j, i in np.argwhere(~np.isfinite(r))[:20]]
    spy_o, spy_c = K.o["SPY"], pd.Series(K.c["SPY"])
    lang = spy_c.rolling(200).mean().to_numpy()
    rf = w.geldmarkt(kal).to_numpy()
    cash = np.array([np.prod(1 + rf[handel[j] + 1: handel[j + 1] + 1]) - 1 for j in range(M)])
    spy = np.array([spy_o[handel[j + 1]] / spy_o[handel[j]] - 1 for j in range(M)])
    unten = np.array([spy_c.iloc[t] < lang[t] for t in rang[:M]])
    return Welt(namen, pd.period_range(von, bis, freq="M"), werte, drin, vol, r, tot, cash, spy, unten, bra, firma, kuerzel)


def _stand(stand: dict, c, heute: pd.Timestamp) -> dict | None:
    if c is None or c not in stand:
        return None
    tage, liste = stand[c]
    i = bisect_right(tage, heute - pd.Timedelta(days=1)) - 1
    return liste[i] if i >= 0 else None


def staende_ordnen(D: dict) -> None:
    """stand_echt: gültig ab der Einreichung. stand_hell: gültig am Abend des Stichtags, als hätte man die Zahlen sofort gekannt (der Tag Abzug hebt den in _stand auf)."""
    D["stand_echt"] = {c: ([z["eingereicht"] for z in v], v) for c, v in D["stand"].items() if v}
    hell = {}
    for c, v in D["stand"].items():
        je: dict = {}
        for z in v:
            if z["stichtag"] > 0:
                je.setdefault(z["stichtag"], z)
        k = sorted(je)
        hell[c] = ([pd.Timestamp("1970-01-01") + pd.Timedelta(days=int(a) - 1) for a in k], [je[a] for a in k])
    D["stand_hell"] = hell


# --- Fonds --------------------------------------------------------------------------------------------------------------

def waehlen(folge: np.ndarray, n: int, alt: set, band: bool, deckel: bool, bra: np.ndarray) -> list[int]:
    """Die n Besten. Mit Halteband bleiben alte zuerst, solange sie unter den besten 2n sind. Mit Deckel höchstens ein Drittel je Branche."""
    grenze, aus, je = math.ceil(n / 3) if deckel else n, [], {}
    erst = [i for i in folge[: 2 * n] if i in alt] if band else []
    for i in itertools.chain(erst, folge):
        if len(aus) == n:
            break
        if i in aus or je.get(bra[i], 0) >= grenze:
            continue
        aus.append(int(i))
        je[bra[i]] = je.get(bra[i], 0) + 1
    return aus


def schritt(W: Welt, f: tuple, j: int, alt: list[set]) -> tuple[np.ndarray, list[set]]:
    """Zielgewichte eines Fonds am Umbautag j und was jede Strategie danach hält. alt: was sie bisher hielt."""
    m, n, note, (bremse, band, deckel, ruhig) = f
    reihen = [(W.gesamt(m, j), n * len(m), ANTEIL)] if note else [(W.folge[s][j], n, ANTEIL / len(m)) for s in m]
    z, neu = np.zeros(len(W.namen)), []
    for (folge, plaetze, anteil), bisher in zip(reihen, alt or [set()] * len(reihen)):
        wahl = waehlen(folge, plaetze, bisher, bool(band), bool(deckel), W.bra)
        if not wahl:
            neu.append(set())
            continue
        if ruhig:
            v = W.vol[j, wahl]
            g = 1 / np.where(np.isfinite(v) & (v > 0), v, np.nanmedian(W.vol[j]))
            g = g / g.sum() * len(wahl) / plaetze
        else:
            g = np.full(len(wahl), 1 / plaetze)
        if bremse and W.unten[j]:
            bleibt = np.array([i in bisher for i in wahl])
            wahl, g = [i for i, b in zip(wahl, bleibt) if b], g[bleibt]
        z[wahl] += anteil * g
        neu.append(set(wahl))
    return np.minimum(z, DECKEL), neu


def ziele(W: Welt, f: tuple) -> np.ndarray:
    """Zielgewichte je Monat für einen Fonds: Mischung, Aktien je Strategie, Gesamtnote ja oder nein, vier Tricks."""
    Z, alt = np.zeros((len(W.monate), len(W.namen))), []
    for j in range(len(W.monate)):
        Z[j], alt = schritt(W, f, j, alt)
    return Z


def gleich(W: Welt) -> np.ndarray:
    return ANTEIL * W.drin / W.drin.sum(1, keepdims=True)


def laufen(W: Welt, Z: np.ndarray, kosten: float = KOSTEN) -> dict:
    """Monatsrenditen vor und nach Kosten. Gehandelt wird jeden Monat zurück auf das Zielgewicht."""
    alt = np.zeros(Z.shape[1])
    brutto, netto, dreh = np.zeros(len(Z)), np.zeros(len(Z)), np.zeros(len(Z))
    for j in range(len(Z)):
        z, r = Z[j], W.r[j]
        dreh[j] = np.abs(z - alt).sum()
        brutto[j] = z @ r + (1 - z.sum()) * W.cash[j]
        netto[j] = (1 - kosten * dreh[j]) * (1 + brutto[j]) - 1
        alt = np.where(W.tot[j], 0, z * (1 + r)) / (1 + brutto[j])
    return {"brutto": brutto, "netto": netto, "dreh": dreh}


def forum(W: Welt, note: np.ndarray, kosten: float = .0005, n: int = 5, buch: np.ndarray | None = None) -> np.ndarray:
    """Der Trick aus dem Forum: die fünf mit dem größten Abstand zum 200-Tage-Schnitt, je 20 %, raus erst beim Verlassen der Top 5, Gewinner werden nicht gekürzt, Cash bringt nichts. buch: bekommt die Gewichte je Monat."""
    x, bar, aus = np.zeros(note.shape[1]), 1.0, np.zeros(len(note))
    for j in range(len(note)):
        davor = bar + x.sum()
        k = np.flatnonzero(W.drin[j] & np.isfinite(note[j]))
        top = k[np.argsort(-note[j, k], kind="stable")][:n]
        raus = np.setdiff1d(np.flatnonzero(x), top)
        bar += x[raus].sum() * (1 - kosten)
        x[raus] = 0
        neu = [i for i in top if x[i] == 0]
        if neu:
            je = min((bar + x.sum()) / n, bar / len(neu))
            x[neu] = je * (1 - kosten)
            bar -= je * len(neu)
        if buch is not None:
            buch[j] = x / davor
        x = x * (1 + W.r[j])
        bar += x[W.tot[j]].sum()
        x[W.tot[j]] = 0
        aus[j] = (bar + x.sum()) / davor - 1
    return aus


def affen(W: Welt, n: int = AFFEN, seed: int = 53) -> np.ndarray:
    """Zufallsfonds mit demselben Bau wie das Original: je Strategie zwei zufällige Aktien, die dort einen Rang haben. Vor Kosten, Monate mal Affen."""
    rng = np.random.default_rng(seed)
    aus = np.zeros((len(W.monate), n))
    for j in range(len(W.monate)):
        wahl = []
        for s in range(3):
            f = W.folge[s][j]
            a, b = rng.integers(0, len(f), n), rng.integers(0, len(f) - 1, n)
            wahl += [f[a], f[b + (b >= a)]]
        wahl = np.array(wahl)
        r = W.r[j][wahl]
        gleich_ = (wahl[:, None] == wahl[None]).sum(1)  # wie oft dieselbe Aktie gezogen wurde
        g = np.minimum(ANTEIL / 6 * gleich_, DECKEL) / gleich_
        aus[j] = (g * r).sum(0) + (1 - g.sum(0)) * W.cash[j]
    return aus


# --- Auswertung ---------------------------------------------------------------------------------------------------------

def kenn(x: np.ndarray, v: np.ndarray, cash: np.ndarray, dreh: np.ndarray | None = None) -> dict:
    """x: Monatsrenditen, v: Vergleich."""
    k = np.cumprod(1 + x)
    d = x - v
    aus = {"pro_jahr": float(k[-1] ** (12 / len(x)) - 1), "vorsprung": float(d.mean() * 12), "t": w.t_wert(d), "schwankung": float(x.std(ddof=1) * 12 ** .5), "sharpe": float((x - cash).mean() / (x - cash).std(ddof=1) * 12 ** .5),
           "rueckgang": float((k / np.maximum.accumulate(np.r_[1.0, k])[1:] - 1).min()), "schlimmster": float(x.min()), "besser": float((d > 0).mean())}
    if dreh is not None:
        aus["umschlag"] = float(dreh.mean() * 12 / 2)
    return aus


def reality_check(X: np.ndarray, zuege: int = 2000) -> float:
    """White (2000), auf die Schwankung geteilt: Wie oft ist unter lauter Fonds ohne Vorsprung der beste mindestens so gut? X: Fonds mal Monate, Vorsprung."""
    X = X[X.std(1) > 1e-9]
    n, mu, s = X.shape[1], X.mean(1), X.std(1, ddof=1)
    beob = (mu / s).max()
    idx = w.bloecke(n, 6, zuege, 53)
    return float(np.mean([((X[:, i].mean(1) - mu) / s).max() >= beob for i in idx]))


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    r = lambda x: np.argsort(np.argsort(x)).astype(float)
    return float(np.corrcoef(r(a), r(b))[0, 1])


def paare(werte: dict[str, np.ndarray], stelle) -> dict:
    """Derselbe Fonds einmal ohne und einmal mit einer Zutat. stelle(f): Fonds ohne die Zutat -> derselbe mit, sonst None."""
    ij = [(i, FONDS.index(g)) for i, f in enumerate(FONDS) if (g := stelle(f)) is not None]
    a, b = np.array(ij).T
    return {"n": len(ij)} | {k: {"mittel": float((v[b] - v[a]).mean()), "median": float(np.median(v[b] - v[a])), "besser": float((v[b] > v[a]).mean()), "q10": float(np.quantile(v[b] - v[a], .1)), "q90": float(np.quantile(v[b] - v[a], .9))} for k, v in werte.items()}


def mit_trick(k: int):
    return lambda f: None if f[3][k] else (f[0], f[1], f[2], tuple(1 if i == k else x for i, x in enumerate(f[3])))


def kaeufe(W: Welt, Z: np.ndarray, monate: list[str]) -> list[dict]:
    """Jeder zusammenhängende Kauf des Originals mit Dauer und Ergebnis."""
    aus = []
    for i in np.flatnonzero(Z.any(0)):
        j = 0
        while j < len(Z):
            if Z[j, i] == 0:
                j += 1
                continue
            a = j
            while j < len(Z) and Z[j, i] > 0:
                j += 1
            aus.append({"aktie": str(W.kuerzel[a, i]), "reihe": W.namen[i], "von": monate[a], "monate": j - a, "rendite": float(np.prod(1 + W.r[a:j, i]) - 1), "beitrag": float((Z[a:j, i] * W.r[a:j, i]).sum()),
                        "warum": [SORTEN[s] for s in range(3) if i in W.folge[s][a][:2]]})
    return aus


def als_text(X: np.ndarray) -> str:
    """Monatsrenditen in Basispunkten, 16 Bit, Base64."""
    return base64.b64encode(np.clip(np.round(X * 1e4), -32767, 32767).astype("<i2").tobytes()).decode()


def rechnen() -> dict:
    D = laden()
    ber = D["bericht"]
    staende_ordnen(D)
    vorher = {(x["cik"], x["vorher"]) for x in D["stuecke"] if x["vorher"] and x["cik"]}
    F = pd.read_parquet(w.ORT / "mf_fakten.parquet")
    for c, v in vorher:
        z = staende(F[F["cik"].isin([c, v])])
        if z:
            D["stand_echt"][c, v] = ([q["eingereicht"] for q in z], z)
    bis = ENDE.to_period("M")
    W = welt(D, AB, bis)
    monate = [str(m) for m in W.monate]
    offen = W.monate <= OFFEN_BIS
    zu = ~offen
    print(f"{len(monate)} Monate, {len(W.namen)} Aktien, je Monat im Mittel {W.drin.sum(1).mean():.0f} mit Kurs, Ränge {[round(float(np.mean([len(f) for f in W.folge[s]]))) for s in range(3)]}", flush=True)

    V = laufen(W, gleich(W))
    alle = np.zeros((len(FONDS), len(monate)))
    dreh = np.zeros(len(FONDS))
    for i, f in enumerate(FONDS):
        x = laufen(W, ziele(W, f))
        alle[i], dreh[i] = x["netto"], x["dreh"].mean() * 6
    ZO = ziele(W, FONDS[ORIGINAL])
    O = laufen(W, ZO)
    v = V["netto"]
    X = alle - v
    teil = {"alles": np.ones(len(monate), bool), "offen": offen, "zu": zu}
    vor = {k: X[:, m].mean(1) * 12 for k, m in teil.items()}
    drueber = lambda y: {k: kenn(y["netto"][m], v[m], W.cash[m], y.get("dreh", np.zeros(len(m)))[m]) for k, m in teil.items()}
    sieger = int(np.argmax(vor["offen"]))
    rang = {k: (np.argsort(np.argsort(-vor[k])) + 1) for k in teil}

    og = drueber(O)
    t1 = og["alles"]["t"]
    sg = {k: kenn(alle[sieger][m], v[m], W.cash[m]) for k, m in teil.items()}
    f1 = og["alles"]["vorsprung"] > 0 and t1 >= 2
    f2 = vor["zu"][sieger] > 0 and rang["zu"][sieger] <= len(FONDS) // 2
    kriterien = [{"text": "Das Rezept aus dem Post gegen den Vergleich, t-Wert", "wert": t1, "grenze": 2, "erfuellt": bool(f1)},
                 {"text": "Der Sieger der offenen Jahre, Vorsprung pro Jahr in den verschlossenen", "wert": float(vor["zu"][sieger]), "grenze": 0, "erfuellt": bool(f2)}]

    ruhe = lambda m: np.array([(lambda k: (k / np.maximum.accumulate(np.r_[1.0, k])[1:] - 1).min())(np.cumprod(1 + x[m])) for x in alle])
    masse = {f"{a}_{b}": y for b, m in (("offen", offen), ("zu", zu)) for a, y in (("vorsprung", vor[b]), ("rueckgang", ruhe(m)))}
    tricks = {t: paare(masse, mit_trick(k)) for k, t in enumerate(TRICKS)}
    tricks["gesamtnote"] = paare(masse, lambda f: (f[0], f[1], 1, f[3]) if len(f[0]) > 1 and not f[2] else None)
    groesse = {str(n): {k: float(np.mean([vor[k][i] for i, f in enumerate(FONDS) if f[1] == n])) for k in ("offen", "zu")} | {"streuung": float(np.std([vor["alles"][i] for i, f in enumerate(FONDS) if f[1] == n]))} for n in PLAETZE}
    mischung = {"".join("MVQ"[s] for s in m): {k: float(np.mean([vor[k][i] for i, f in enumerate(FONDS) if f[0] == m])) for k in ("offen", "zu")} for m in MISCHUNG}

    A = affen(W)
    affe = {}
    for k, m in teil.items():
        j = np.prod(1 + A[m], 0) ** (12 / m.sum()) - 1
        o = float(np.prod(1 + O["brutto"][m]) ** (12 / m.sum()) - 1)
        h, kanten = np.histogram(j, bins=np.arange(np.floor(j.min() * 100) / 100, np.ceil(j.max() * 100) / 100 + .005, .01))
        affe[k] = {"original": o, "vergleich": float(np.prod(1 + V["brutto"][m]) ** (12 / m.sum()) - 1), "spy": float(np.prod(1 + W.spy[m]) ** (12 / m.sum()) - 1), "geschlagen": float((j < o).mean()), "median": float(np.median(j)), "q5": float(np.quantile(j, .05)), "q95": float(np.quantile(j, .95)),
                   "bester": float(j.max()), "schlechtester": float(j.min()), "ab": float(kanten[0]), "zahl": h.tolist()}

    kalender = []
    for tag in range(1, 21):
        U = W if tag == 1 else welt(D, AB, bis, tag=tag)
        a, b = laufen(U, ziele(U, FONDS[ORIGINAL]))["netto"], laufen(U, gleich(U))["netto"]
        s = laufen(U, ziele(U, FONDS[sieger]))["netto"]
        kalender.append({"tag": tag, "pro_jahr": float(np.prod(1 + a) ** (12 / len(a)) - 1), "vergleich": float(np.prod(1 + b) ** (12 / len(b)) - 1), "vorsprung": float((a - b).mean() * 12), "sieger": float(np.prod(1 + s) ** (12 / len(s)) - 1)})

    def falle(U: Welt) -> dict:
        a, b = laufen(U, ziele(U, FONDS[ORIGINAL]))["netto"], laufen(U, gleich(U))["netto"]
        return {"original": kenn(a, v, W.cash), "vergleich": kenn(b, v, W.cash), "gegen_eigenen": kenn(a, b, W.cash), "aktien": float(U.drin.sum(1).mean()), "kurve": np.cumprod(1 + a).tolist(), "kurve_vergleich": np.cumprod(1 + b).tolist()}

    H = welt(D, AB, bis, fest=ENDE)
    fallen = {"heute": falle(H), "hellsehen": falle(welt(D, AB, bis, hellsehen=True))}
    HZ = ziele(H, FONDS[ORIGINAL])
    damals = np.array([[n in W.namen and W.drin[j, W.namen.index(n)] for n in H.namen] for j in range(len(monate))])
    fremd = np.where(damals, 0, HZ)
    fallen["heute"] |= {"fremd_anteil": float((fremd > 0).sum() / (HZ > 0).sum()), "beitrag_fremd": float((fremd * H.r).sum() / (HZ * H.r).sum()), "fremde": sorted(kaeufe(H, fremd, monate), key=lambda x: -x["beitrag"])[:12]}
    for x in fallen["heute"]["fremde"]:  # ab wann die Aktie wirklich im Index war
        x["index_ab"] = str(min((s["von"] for s in D["stuecke"] if s["name"] == x["reihe"] and s["von"] >= pd.Period(x["von"]).start_time), default=pd.NaT))[:7]

    # Der Trick aus dem Forum, ab Januar 2010
    G = welt(D, FORUM_AB, bis, nur_kurse=True)
    C = np.array([D["kurse"].c[n] for n in G.namen]).T
    c = pd.DataFrame(C).ffill(limit=5)
    ma = (c.rolling(21).mean() / c.rolling(200, min_periods=190).mean()).to_numpy()
    rt, _ = umbautage(D["kal"], FORUM_AB, bis)
    note = ma[rt[:-1]]
    lebt = np.array([D["kurse"].quelle[n] == "yahoo" for n in G.namen])
    fo = {}
    for name, x in (("alle", note), ("nur_yahoo", np.where(lebt, note, np.nan))):
        y = forum(G, x, buch=(Z := np.zeros_like(note)))
        k = np.cumprod(1 + y)
        fo[name] = {"pro_jahr": float(k[-1] ** (12 / len(y)) - 1), "rueckgang": float((k / np.maximum.accumulate(np.r_[1.0, k])[1:] - 1).min()), "kurve": k.tolist(), "aktien_2010": int((G.drin[0] & np.isfinite(x[0])).sum()),
                    "jahre": {str(j): float(np.prod(1 + y[G.monate.year == j]) - 1) for j in sorted(set(G.monate.year))},
                    "beste_seit_2025": sorted(({"aktie": str(G.kuerzel[-1, i] or G.namen[i]), "beitrag": float((Z[s_, i] * G.r[s_, i]).sum()), "monate": int((Z[s_, i] > 0).sum())} for s_ in [G.monate.year >= 2025] for i in np.flatnonzero(Z[s_].any(0))), key=lambda q: -q["beitrag"])[:8]}
    for name in ("alle", "nur_yahoo"):
        y = np.diff(np.r_[1.0, fo[name]["kurve"]]) / np.r_[1.0, fo[name]["kurve"]][:-1]
        o = G.monate.year < 2026
        fo[name] |= {"t_gegen_spy": w.t_wert(y - G.spy), "ohne_2026": float(np.prod(1 + y[o]) ** (12 / o.sum()) - 1), "spy_ohne_2026": float(np.prod(1 + G.spy[o]) ** (12 / o.sum()) - 1), "t_ohne_2026": w.t_wert((y - G.spy)[o]), "schwankung": float(y.std(ddof=1) * 12 ** .5)}
    for name, x in (("alle", note), ("nur_yahoo", np.where(lebt, note, np.nan))):  # zum Vergleich: jeden Monat zurück auf je 20 %, statt Gewinner laufen zu lassen
        Z = np.zeros_like(x)
        for j in range(len(Z)):
            k = np.flatnonzero(G.drin[j] & np.isfinite(x[j]))
            Z[j, k[np.argsort(-x[j, k], kind="stable")][:5]] = .2
        fo[name]["gleich_verteilt"] = float(np.prod(1 + laufen(G, Z, .0005)["netto"]) ** (12 / len(Z)) - 1)
    fo |= {"spy_kurve": np.cumprod(1 + G.spy).tolist(), "spy": float(np.prod(1 + G.spy) ** (12 / len(G.spy)) - 1), "behauptet": .299, "behauptet_rueckgang": -.465, "monate": len(G.monate)}

    kf = sorted(kaeufe(W, ZO, monate), key=lambda x: x["rendite"])
    einzel = []
    for j in range(len(monate)):
        zeile = []
        for s in range(3):
            f = W.folge[s][j][:6]
            zeile.append([[str(W.kuerzel[j, i]), round(float(W.werte[s, j, i]), 4), round(float(W.r[j, i]), 4), int(W.tot[j, i]), W.namen[i]] for i in f])
        einzel.append(zeile)
    gezeigt = {x[0] for z in einzel for s in z for x in s} | {x["aktie"] for x in fallen["heute"]["fremde"]} | {k for k, _, b in D["zeit"] if b > ENDE}
    namen = {k: v for k, v in D["liste"].get("namen", {}).items() if k in gezeigt}
    ber |= {"monate": len(monate), "mitglieder": float(np.mean([sum(x["von"] <= m.end_time < x["bis"] for x in D["stuecke"]) for m in W.monate - 1])), "mit_kurs": float(W.drin.sum(1).mean()), "mit_kurs_2011": int(W.drin[0].sum()), "raenge": {SORTEN[s]: float(np.mean([len(f) for f in W.folge[s]])) for s in range(3)},
            "yahoo": int(sum(q == "yahoo" for q in D["kurse"].quelle.values())), "aus_minuten": len(ber["minuten"]), "verschwunden_im_lauf": int(W.tot.sum())}
    fuer = {k: kenn(W.spy[m], v[m], W.cash[m]) for k, m in teil.items()}
    aus = {"urteil": "haelt" if f1 and f2 else "teils" if f1 or f2 else "kippt", "von": monate[0], "bis": monate[-1], "offen_bis": str(OFFEN_BIS), "kriterien": kriterien,
           "original": og, "ohne_kosten": {k: kenn(O["brutto"][m], V["brutto"][m], W.cash[m]) for k, m in teil.items()}, "doppelte_kosten": {k: kenn(laufen(W, ZO, 2 * KOSTEN)["netto"][m], laufen(W, gleich(W), 2 * KOSTEN)["netto"][m], W.cash[m]) for k, m in teil.items()},
           "vergleich": {k: kenn(v[m], v[m], W.cash[m], V["dreh"][m]) | {"t": None} for k, m in teil.items()}, "spy": fuer, "sieger": {"nr": sieger, "fonds": _fonds(sieger), "rang_zu": int(rang["zu"][sieger]), **sg},
           "alle": {"n": len(FONDS), "ueber_vergleich": {k: float((vor[k] > 0).mean()) for k in teil}, "ueber_spy": {k: float((np.prod(1 + alle[:, m], 1) > np.prod(1 + W.spy[m])).mean()) for k, m in teil.items()}, "spearman": spearman(vor["offen"], vor["zu"]), "reality_check": {k: reality_check(X[:, m]) for k, m in teil.items()},
                    "top20_spaeter": float(vor["zu"][np.argsort(-vor["offen"])[:20]].mean()), "rest_spaeter": float(np.delete(vor["zu"], np.argsort(-vor["offen"])[:20]).mean()), "groesse": groesse, "mischung": mischung},
           "tricks": tricks, "affen": affe, "kalender": kalender, "fallen": fallen, "forum": fo, "kurve": {"original": np.cumprod(1 + O["netto"]).tolist(), "spy": np.cumprod(1 + W.spy).tolist()}, "jahre": {str(j): {"original": float(np.prod(1 + O["netto"][W.monate.year == j]) - 1), "vergleich": float(np.prod(1 + v[W.monate.year == j]) - 1), "spy": float(np.prod(1 + W.spy[W.monate.year == j]) - 1), "sieger": float(np.prod(1 + alle[sieger][W.monate.year == j]) - 1)} for j in sorted(set(W.monate.year))},
           "kaeufe": {"n": len(kf), "gewonnen": float(np.mean([x["rendite"] > 0 for x in kf])), "schlechteste": kf[:12], "beste": kf[::-1][:12]}, "daten": ber}
    schreib = {"monate": monate, "offen": int(offen.sum()), "fonds": [[list(f[0]), f[1], f[2], list(f[3])] for f in FONDS], "netto": als_text(alle), "vergleich": als_text(v), "spy": als_text(W.spy), "cash": als_text(W.cash), "original_dreh": [round(float(x), 3) for x in O["dreh"]], "umschlag": [round(float(x), 1) for x in dreh],
               "raenge": einzel, "namen": namen}
    (w.ROOT / "app/src/data/studien/minifonds_alle.json").write_text(json.dumps(schreib, ensure_ascii=False, separators=(",", ":")) + "\n")
    return aus


def _fonds(i: int) -> dict:
    m, n, g, t = FONDS[i]
    return {"mischung": [SORTEN[s] for s in m], "plaetze": n, "gesamtnote": bool(g), "tricks": [x for x, a in zip(TRICKS, t) if a]}
