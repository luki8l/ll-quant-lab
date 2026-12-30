"""Unabhängige Gegenrechnung zu Nr. 53 (Mini-Hedgefonds), nur nach REGELN.md. Aus minifonds_daten.py kommen nur die Lader für Rohdaten.

Aufbau: Abschnitte (Kürzel, Zeit im Index, Firma) -> Kursreihe (Yahoo, geprüft gegen Minutenkurse, sonst Minutenkurse) -> Zwölf-Monats-Zahlen je Bericht -> Ränge -> Depots."""
from __future__ import annotations

import base64
import json
import math
import re
import time
import traceback
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from itertools import product

import numpy as np
import pandas as pd

from . import minifonds_daten as md
from . import werkzeug as w

T = pd.Timestamp
FERN = T("2100-01-01")
KOSTEN = .001
# Tage, an denen ein Kürzel an eine andere Firma ging, ohne dass die Mitgliederliste das zeigt (NWSA und FOXA teilt schon der Lader)
WECHSEL = {"JCI": "2016-09-06", "CB": "2016-01-15", "IR": "2020-03-03", "FOX": "2019-03-19", "UA": "2016-12-07"}  # UA: bis dahin die Aktie A, danach die Aktie C
SPLIT_HAND = {"RAI": {"2015-09-01": .5}}  # zwei für eins, im selben Quartal kamen neue Aktien für Lorillard dazu, deshalb passt die Aktienzahl nicht
# Nur für die Nebenrechnung „sauber“: Abspaltungen unter 25 Prozent in Minutenkursen und Tage, an denen Yahoo eine Abspaltung falsch herausrechnet. An diesen Tagen zählt die Rendite null.
KLEIN_ROH = {"SWY": "2014-04-15", "CTXS": "2017-02-01", "COV": "2013-07-01", "GCI": "2015-06-29", "HOT": "2016-05-13", "K": "2023-10-02", "NE": "2014-08-04", "SUN": "2012-01-18", "WRK": "2016-05-16"}
FALSCH_YAHOO = {"DHR": "2016-07-05", "XRX": "2017-01-03", "EXPE": "2011-12-21", "VTR": "2015-08-18"}
GEWINN = ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"]
UMSATZ = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"]
AUFWAND = ["CostOfRevenue", "CostOfGoodsAndServicesSold"]
VERDUENNT = ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted", "WeightedAverageNumberOfSharesOutstandingBasic"]
JE_AKTIE = ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "EarningsPerShareBasic"]
DIVIDENDE = ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"]
GLATT = np.array([1.25, 4 / 3, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 50])

tag = lambda t: int(np.datetime64(T(t), "D").astype(int))


# --- Abschnitte: wer war wann im Index, und welche Firma steckt dahinter ------------------------------------------------

def abschnitte(liste: dict) -> list[dict]:
    aus = []
    for k, a, b in md.zeitraeume(liste):
        s = T(WECHSEL[k]) if k in WECHSEL else None
        for x, y in ([(a, s), (s, b)] if s is not None and a < s < b else [(a, b)]):
            aus.append({"k": k, "a": x, "b": y})
    vor = {(n, T(d)): v for d, v, n in liste["umbenannt"]}
    nach = {(v, T(d)): n for d, v, n in liste["umbenannt"]}
    for s in aus:
        s["vor"] = vor.get((s["k"], s["a"]))
        s["nach"] = nach.get((s["k"], s["b"]))
        s["schluss"] = min([s["b"] + pd.Timedelta(days=70)] + [t["a"] for t in aus if t["k"] == s["k"] and t["a"] >= s["b"]])  # ab dann gehört das Kürzel einer anderen Firma
    return aus


def firmen(ab: list[dict], sym: pd.DataFrame, heute: dict[int, list[str]]) -> None:
    """Je Abschnitt die SEC-Nummern in zeitlicher Folge: je Quartal die Nummer mit den meisten Insider-Meldungen unter diesem Kürzel."""
    q = sym.assign(q=pd.PeriodIndex(sym["quartal"].str.upper(), freq="Q"))
    q["q"] = q["q"].map(lambda p: p.ordinal)
    je = {k: x for k, x in q.groupby("kuerzel")}
    kik = {t.upper().replace("-", ""): c for c, ts in heute.items() for t in ts}
    for s in ab:
        g = s["k"].replace(".", "")
        x = je.get(g)
        a, b = T(s["a"]).to_period("Q").ordinal, min(T(s["b"]), T("2026-12-31")).to_period("Q").ordinal
        lauf: list[list] = []
        if x is not None:
            for rand in (0, 1, 3):
                y = x[(x["q"] >= a - rand) & (x["q"] <= b + min(rand, 1))]
                if len(y):
                    break
            for quart, z in y.groupby("q"):
                c = int(z.sort_values("n")["cik"].iloc[-1])
                n = int(z["n"].max())
                if lauf and lauf[-1][0] == c:
                    lauf[-1][2], lauf[-1][3], lauf[-1][4] = quart, lauf[-1][3] + n, lauf[-1][4] + 1
                else:
                    lauf.append([c, quart, quart, n, 1])
            # einzelne Quartale mit fremder Nummer zwischen gleichen sind Tippfehler
            if len(lauf) > 1:
                summe = Counter()
                for c, _, _, n, m in lauf:
                    summe[c] += m
                gut = [c for c, m in summe.items() if m >= 2] or [summe.most_common(1)[0][0]]
                neu: list[list] = []
                for z in lauf:
                    if z[0] in gut:
                        if neu and neu[-1][0] == z[0]:
                            neu[-1][2], neu[-1][3], neu[-1][4] = z[2], neu[-1][3] + z[3], neu[-1][4] + z[4]
                        else:
                            neu.append(list(z))
                lauf = neu
        if not lauf and g in kik and s["k"] not in ("FOXA", "NWSA"):
            lauf = [[kik[g], a, b, 0, 0]]
        s["lauf"] = lauf
        folge = []
        for z in lauf:
            if z[0] in folge:
                folge.remove(z[0])
            folge.append(z[0])
        s["ciks"] = folge


def kandidaten(ab: list[dict], heute: dict[int, list[str]], umbenannt: list) -> None:
    """Mögliche Yahoo-Kürzel je Abschnitt: heutige Kürzel der Firma, das Kürzel selbst und alles, was laut Liste daraus wurde."""
    weiter = defaultdict(list)
    for d, v, n in umbenannt:
        weiter[v].append(n)
    for s in ab:
        kette, rest = [], [s["k"]]
        while rest:
            x = rest.pop()
            if x not in kette:
                kette.append(x)
                rest += weiter.get(x, [])
        cs = set(s["ciks"])
        for t in ab:
            if t["k"] in kette:
                cs |= set(t["ciks"])
        kand = [k.replace(".", "-") for k in kette]
        for c in cs:
            kand += [t for t in heute.get(c, []) if re.fullmatch(r"[A-Z]{1,5}(-[AB])?", t)][:3]
        s["kand"] = list(dict.fromkeys(kand))


# --- Kursreihen ---------------------------------------------------------------------------------------------------------

def vergleichen(y: pd.Series, r: pd.Series) -> tuple[float, int, float]:
    """Gleichlauf zweier Reihen von Schlusskursen: Korrelation der Tagesrenditen ohne Tage mit mehr als acht Punkten Abstand, Zahl der Tage, Anteil dieser Tage."""
    x = pd.concat([y, r], axis=1, keys=["y", "r"], sort=True).dropna()
    d = np.log(x).diff().dropna()
    if len(d) < 15:
        return np.nan, len(d), 0.0
    weit = (d["y"] - d["r"]).abs() > .08
    e = d[~weit]
    if len(e) < 15 or e["y"].std() == 0 or e["r"].std() == 0:
        return 0.0, len(d), float(weit.mean())
    return float(e["y"].corr(e["r"])), len(d), float(weit.mean())


def yahoo_reihe(x: pd.DataFrame) -> pd.DataFrame:
    """Aus Yahoo: bereinigte Eröffnung und Schluss, dazu der Kurs, wie er damals im Handel stand."""
    x = x.drop_duplicates("tag", keep="last").set_index("tag").sort_index()
    f = x["split"].where(x["split"] > 0, 1.0)
    spaeter = f[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    o = x["o"].where(x["o"] > 0)
    return pd.DataFrame({"ao": o * x["a"] / x["c"], "ac": x["a"], "sc": x["c"], "px": x["c"] * spaeter, "split": f})


def roh_reihe(s: dict, roh: dict, stueck: list[tuple[int, float]], hand: dict, notiz: list) -> pd.DataFrame | None:
    """Minutenkurse eines Abschnitts, davor die des alten Kürzels. Splits nur, wenn die Aktienzahl mitgeht, Abspaltungen von Hand."""
    x = roh.get(s["k"])
    if x is None:
        return None
    x = x[x.index < s["schluss"]]
    if s["nach"]:  # umbenannt: das alte Kürzel endet hier, das neue läuft weiter
        n = roh.get(s["nach"])
        x = x[x.index < s["b"]]
        if n is not None:
            x = pd.concat([x, n[(n.index >= s["b"]) & (n.index < s["b"] + pd.Timedelta(days=70))]])
    if s["vor"] and roh.get(s["vor"]) is not None:
        x = pd.concat([roh[s["vor"]].loc[lambda d: d.index < s["a"]], x[x.index >= s["a"]]])
    x = x[~x.index.duplicated()].sort_index()
    x = x[x.index >= s["a"] - pd.Timedelta(days=460)]
    if len(x) < 5:
        return None
    c, o = x["c"].astype(float), x["o"].astype(float)
    q = (c / c.shift()).fillna(1.0)
    faktor = pd.Series(1.0, x.index)  # Kurs danach durch Kurs davor, soweit niemand gewonnen oder verloren hat
    echt = pd.Series(1.0, x.index)
    hd = {T(d): v for k in {s["k"], s["vor"], s["nach"]} - {None} for d, v in (hand.get(k, {}) | SPLIT_HAND.get(k, {})).items()}
    for d in x.index[1:]:
        v = q[d]
        if d in hd:
            faktor[d] = hd[d] if hd[d] else v
            echt[d] = 1 / hd[d] if hd[d] else 1.0
            notiz.append([s["k"], str(d.date()), round(v, 4), "hand", None])
            continue
        if .8 < v < 1.25:
            continue
        kand = [k for g in GLATT for k in (g, 1 / g) if abs(math.log(v * k)) < .12]
        art, verh = "kurs", None
        if stueck:
            tage_ = [t for t, _ in stueck]
            i = bisect_left(tage_, tag(d))
            vor_, nach_ = [n for _, n in stueck[max(0, i - 3): i]], [n for _, n in stueck[i: i + 3]]
            if vor_ and nach_:
                verh = nach_[0] / vor_[-1] if abs(math.log(nach_[0] / vor_[-1])) > .15 or len(nach_) < 2 else nach_[1] / vor_[-1]
                for k in sorted(kand, key=lambda k: abs(math.log(v * k))):
                    if abs(math.log(verh / k)) < .12:
                        faktor[d], echt[d], art = 1 / k, k, f"split {k:.3g}"
                        break
        if art == "kurs" and (d == s["a"] and s["vor"] or d == s["b"] and s["nach"]):
            faktor[d], art = v, "umbenannt, Tag zählt null"
        notiz.append([s["k"], str(d.date()), round(v, 4), art, None if verh is None else round(verh, 3)])
    spaeter = faktor[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    ac = c * spaeter
    ao = (o * spaeter).where(o > 0)
    # einzelne kaputte Eröffnungen
    v1, v2 = np.log(ao / ac.shift()), np.log(ao / ac)
    kaputt = (v1.abs() > .15) & (v2.abs() > .15) & (np.sign(v1) == np.sign(v2))
    ao = ao.mask(kaputt)
    return pd.DataFrame({"ao": ao, "ac": ac, "sc": ac, "px": c, "split": echt})


# --- Bilanzen -----------------------------------------------------------------------------------------------------------

def zwoelf_monate(d: dict[tuple[int, int], float]) -> tuple[int, float] | None:
    """Letztes Geschäftsjahr plus laufendes Jahr minus dieselben Monate im Vorjahr, sonst vier Quartale hintereinander. Gibt Stichtag und Summe."""
    if not d:
        return None
    x = _jahr(d)
    if x:
        return x
    ende = max(e for _, e in d)
    summe, e = 0.0, ende
    for _ in range(4):
        q = [(a, b) for a, b in d if abs(b - e) <= 4 and 80 <= b - a + 1 <= 100]
        if not q:
            return None
        summe += d[q[0]]
        e = q[0][0] - 1
    return ende, summe


def _jahr(d: dict[tuple[int, int], float]) -> tuple[int, float] | None:
    ende = max(e for _, e in d)
    jahr = [(s, e) for s, e in d if e == ende and 350 <= e - s + 1 <= 379]
    if jahr:
        return ende, d[min(jahr, key=lambda z: abs(z[1] - z[0] + 1 - 365))]
    teil = [(s, e) for s, e in d if e == ende and 80 <= e - s + 1 < 350]
    if not teil:
        return None
    s, _ = min(teil)
    lang = ende - s + 1
    gj = [(a, b) for a, b in d if 350 <= b - a + 1 <= 379 and abs(b - (s - 1)) <= 7]
    if not gj:
        return None
    a, b = min(gj, key=lambda z: abs(z[1] - (s - 1)))
    vj = [(x, y) for x, y in d if abs(x - a) <= 7 and abs(y - x + 1 - lang) <= 10 and abs(y - (ende - 364)) <= 12]
    if not vj:
        return None
    v = min(vj, key=lambda z: abs(z[1] - (ende - 364)))
    return ende, d[(a, b)] + d[(s, ende)] - d[v]


def berichte(f: pd.DataFrame, ciks: list[int], seit: dict[int, pd.Timestamp]) -> list[tuple]:
    """Posten einer Firma nach Einreichdatum. Hat die Firma eine neue SEC-Nummer, zählt die alte nur bis zum ersten Bericht der neuen nach dem Wechsel."""
    teile, grenze = [], None
    for i, c in reversed(list(enumerate(ciks))):
        x = f.get(c)
        if x is None or not len(x):
            continue
        if grenze is not None:
            x = x[x["eingereicht"] < grenze]
        if i and c in seit and any(f.get(d) is not None for d in ciks[:i]):
            x = x[x["eingereicht"] >= seit[c] - pd.Timedelta(days=10)]
        if len(x):
            teile.append(x)
            grenze = x["eingereicht"].min() if grenze is None else min(grenze, x["eingereicht"].min())
    if not teile:
        return []
    x = pd.concat(teile)
    st = (x["start"] - T("1970-01-01")).dt.days
    en = (x["ende"] - T("1970-01-01")).dt.days
    ei = (x["eingereicht"] - T("1970-01-01")).dt.days
    z = sorted(zip(ei, x["posten"], [None if pd.isna(s) else int(s) for s in st], en, x["wert"]), key=lambda t: (t[0], t[1], t[3], t[2] or 0))
    return z


def staende(z: list[tuple], hellsehen: bool = False) -> list[dict]:
    """Nach jedem Bericht: was wusste man? Gewinn, Rohgewinn, Dividende über zwölf Monate, Bilanzsumme, Aktienzahl, Prüfung des Gewinns je Aktie."""
    if not z:
        return []
    je: dict[int, list] = defaultdict(list)
    for t in z:
        je[t[0]].append(t)
    dauer: dict[str, dict] = defaultdict(dict)
    punkt: dict[str, dict] = defaultdict(dict)
    letzt: dict[str, tuple] = {}
    aus = []
    for tag_ in sorted(je):
        neu = set()
        for ei, p, s, e, v in je[tag_]:
            if s is None:
                punkt[p][e] = v
            else:
                dauer[p][(s, e)] = v
            neu.add(p)
        # Posten verschmelzen: je Zeitraum der erste vorhandene in der Reihenfolge
        def misch(namen):
            d = {}
            for p in reversed(namen):
                d.update(dauer.get(p, {}))
            return d
        st: dict = {"f": tag_}
        g = [(zwoelf_monate(dauer.get(GEWINN[0], {})), 0), (zwoelf_monate(misch(GEWINN)), 1)] + [(zwoelf_monate(dauer.get(p, {})), i + 2) for i, p in enumerate(GEWINN[1:])]
        g = [(x, i) for x, i in g if x]
        if g:
            x, i = max(g, key=lambda t: (t[0][0], -t[1]))
            letzt["gewinn"] = x
        x = zwoelf_monate(dauer.get("GrossProfit", {}))
        if x:
            letzt["roh1"] = x
        um, ko = misch(UMSATZ), misch(AUFWAND)
        x = zwoelf_monate({z: um[z] - v for z, v in ko.items() if z in um})
        if x:
            letzt["roh2"] = x
        x = zwoelf_monate(misch(DIVIDENDE))
        if x:
            letzt["div"] = x
        x = zwoelf_monate(misch(JE_AKTIE))
        if x:
            letzt["je"] = (x[0], x[1], tag_)
        if punkt.get("Assets"):
            e = max(punkt["Assets"])
            letzt["assets"] = (e, punkt["Assets"][e])
        # Aktienzahl: Deckblatt, sonst die verwässerte Zahl des letzten Zeitraums
        if punkt.get("EntityCommonStockSharesOutstanding"):
            e = max(punkt["EntityCommonStockSharesOutstanding"])
            letzt["deck"] = (e, punkt["EntityCommonStockSharesOutstanding"][e])
        for p in VERDUENNT:
            if dauer.get(p) and p in neu:
                e = max(b for _, b in dauer[p])
                s = max(a for a, b in dauer[p] if b == e)
                n = dauer[p][(s, e)]
                if n > 0:
                    letzt["verd"] = (e, n, tag_)
                break
        # Gewinn durch Gewinn je Aktie gibt die Aktienzahl, mit der die Firma selbst rechnet
        paare = [(z[1], abs(v), z) for q in JE_AKTIE for z, v in dauer.get(q, {}).items() if abs(v) >= .03 and any(z in dauer.get(g_, {}) for g_ in GEWINN)]
        if paare:
            e = max(p[0] for p in paare)
            z = max(p for p in paare if p[0] == e)[2]
            v = next(dauer[q][z] for q in JE_AKTIE if z in dauer.get(q, {}) and abs(dauer[q][z]) >= .03)
            letzt["selbst"] = (e, [dauer[q][z] / v for q in GEWINN if z in dauer.get(q, {})], tag_)
        st |= {k: v for k, v in letzt.items()}
        st["stichtag"] = max([x[0] for k, x in letzt.items() if k in ("gewinn", "assets")] or [0])
        aus.append(st)
    if hellsehen:  # Falle 2: gilt ab dem Stichtag. Berichtigungen alter Jahre ändern den Stichtag nicht und gelten sofort
        for st in aus:
            st["f"] = min(st["f"], st["stichtag"] - 1) if st["stichtag"] else st["f"]  # minus eins, weil ein Bericht sonst erst am Tag nach f gilt
        aus.sort(key=lambda s: s["f"])
    return aus


def branche12(s: int) -> int:
    """Zwölf Branchen nach Fama und French."""
    b = [(1, [(100, 999), (2000, 2399), (2700, 2749), (2770, 2799), (3100, 3199), (3940, 3989)]),
         (2, [(2500, 2519), (2590, 2599), (3630, 3659), (3710, 3711), (3714, 3714), (3716, 3716), (3750, 3751), (3792, 3792), (3900, 3939), (3990, 3999)]),
         (3, [(2520, 2589), (2600, 2699), (2750, 2769), (3000, 3099), (3200, 3569), (3580, 3629), (3700, 3709), (3712, 3713), (3715, 3715), (3717, 3749), (3752, 3791), (3793, 3799), (3830, 3839), (3860, 3899)]),
         (4, [(1200, 1399), (2900, 2999)]), (5, [(2800, 2829), (2840, 2899)]), (6, [(3570, 3579), (3660, 3692), (3694, 3699), (3810, 3829), (7370, 7379)]),
         (7, [(4800, 4899)]), (8, [(4900, 4949)]), (9, [(5000, 5999), (7200, 7299), (7600, 7699)]), (10, [(2830, 2839), (3693, 3693), (3840, 3859), (8000, 8099)]), (11, [(6000, 6999)])]
    return next((n for n, r in b if any(x <= s <= y for x, y in r)), 12)


# --- Merkmale je Monat --------------------------------------------------------------------------------------------------

class Markt:
    """Alles auf einem Kalender: bereinigte Eröffnung und Schluss je Abschnitt als Tabellen."""

    def __init__(self, ab: list[dict], kal: pd.DatetimeIndex):
        n = len(ab)
        self.kal, self.ab = kal, ab
        self.ao, self.ac, self.sc, self.px = (np.full((len(kal), n), np.nan) for _ in range(4))
        self.ende = np.full(n, -1)
        for j, s in enumerate(ab):
            r = s.get("reihe")
            if r is None:
                continue
            x = r.reindex(kal)
            da = np.flatnonzero(x["ac"].notna().to_numpy())
            if not len(da):
                continue
            self.ende[j] = da[-1]
            for name in ("ac", "sc", "px"):
                getattr(self, name)[:, j] = x[name].ffill().where(np.arange(len(kal)) <= da[-1]).to_numpy()
            vortag = pd.Series(self.ac[:, j]).shift().to_numpy()
            o = x["ao"].to_numpy()
            self.ao[:, j] = np.where(np.isfinite(o), o, vortag)
        m = kal.to_period("M")
        self.erste = {p: i for i, p in reversed(list(enumerate(m)))}
        self.letzte = {p: i for i, p in enumerate(m)}
        self.tagzahl = np.array([tag(d) for d in kal])

    def monatsrendite(self, p: pd.Period, pleite: set) -> tuple[np.ndarray, np.ndarray]:
        """Von der ersten Eröffnung im Monat p bis zur ersten im nächsten. Endet der Kurs vorher, bleibt der letzte Kurs als Cash stehen."""
        a, b = self.erste[p], self.erste[p + 1]
        start = self.ao[a].copy()
        r = np.full(len(self.ab), np.nan)
        zu_ende = np.zeros(len(self.ab), bool)
        for j in range(len(self.ab)):
            if not np.isfinite(start[j]) or start[j] <= 0:
                if self.ende[j] == a - 1:  # nach dem Rangtag kam kein Kurs mehr: nicht kaufbar, Geld bleibt Cash
                    r[j], zu_ende[j] = 0.0, True
                continue
            if self.ende[j] >= b:
                r[j] = self.ao[b, j] / start[j] - 1
            else:
                zu_ende[j] = True
                r[j] = -1.0 if j in pleite else self.ac[self.ende[j], j] / start[j] - 1
        return r, zu_ende


def merkmale(mk: Markt, monate: list[pd.Period], st: list[list[dict]], sic: list[int], splits: list[list[tuple[int, float]]], nur: np.ndarray | None = None, zuerst: str = "deck") -> list[dict]:
    """Je Monat p (Handel zu dessen erster Eröffnung): Mitglieder, Momentum, Value, Quality am letzten Handelstag davor."""
    aus = []
    n = len(mk.ab)
    A = np.array([tag(s["a"]) for s in mk.ab])
    B = np.array([tag(s["b"]) for s in mk.ab])
    fs = [[s["f"] for s in x] for x in st]
    for p in monate:
        i = mk.letzte[p - 1]
        t = mk.tagzahl[i]
        dabei = (A <= t) & (t < B) if nur is None else nur.copy()
        hat = np.isfinite(mk.ac[i]) & (mk.ende >= i)
        mitglied = dabei & hat & (mk.ende >= mk.erste[p])  # wer zur Eröffnung nicht mehr gehandelt wird, ist nicht kaufbar
        z1, z12 = mk.letzte.get(p - 2), mk.letzte.get(p - 13)
        mom = mk.ac[z1] / mk.ac[z12] - 1
        val, qual, div = (np.full(n, np.nan) for _ in range(3))
        for j in np.flatnonzero(mitglied):
            if not st[j]:
                continue
            x = bisect_left(fs[j], t) - 1  # eingereicht vor dem Rangtag
            if x < 0:
                continue
            s = st[j][x]
            px = mk.px[i, j]
            sp = lambda ab_: math.prod(k for d, k in splits[j] if ab_ < d <= t)
            verd = s["verd"][1] * sp(s["verd"][2]) if "verd" in s and t - s["verd"][0] <= 420 else None
            deck = s["deck"][1] * sp(s["deck"][0]) if "deck" in s and t - s["deck"][0] <= 420 else None

            def passt(x):
                """Kommt mit dieser Aktienzahl ungefähr der Gewinn je Aktie aus dem Bericht heraus?"""
                if "je" in s and "gewinn" in s and abs(s["je"][0] - s["gewinn"][0]) <= 5 and abs(s["je"][1]) >= .03:
                    return .5 < s["gewinn"][1] / x / (s["je"][1] / sp(s["je"][2])) < 2
                if "selbst" in s and t - s["selbst"][0] <= 420:
                    return any(.5 < n_ * sp(s["selbst"][2]) / x < 2 for n_ in s["selbst"][1])
                return bool(deck and verd and 1 / 1.5 < deck / verd < 1.5)

            stk = next((x for x in ((deck, verd) if zuerst == "deck" else (verd, deck)) if x and passt(x)), None)
            if mk.ab[j]["k"] == "BRK.B" and stk and stk < 1e7:
                stk *= 1500
            if "gewinn" in s and stk and t - s["gewinn"][0] <= md.FRISTEN:
                val[j] = s["gewinn"][1] / (stk * px)
            if stk and "div" in s and t - s["div"][0] <= 420:
                div[j] = max(0.0, min(.15, abs(s["div"][1]) / (stk * px)))
            c = sic[j]
            if "assets" in s and t - s["assets"][0] <= md.FRISTEN and s["assets"][1] > 0 and not 6000 <= c <= 6999:
                roh = s.get("roh1") if "roh1" in s and t - s["roh1"][0] <= md.FRISTEN else None
                if roh is None and "roh2" in s and t - s["roh2"][0] <= md.FRISTEN and not (4000 <= c <= 4799 or 5810 <= c <= 5812):
                    roh = s["roh2"]
                if roh:
                    g = roh[1] / s["assets"][1]
                    if g <= 1.5:
                        qual[j] = g
        # nur eine Aktie je Firma bekommt einen Rang
        gesehen, doppelt = {}, np.zeros(n, bool)
        for j in sorted(np.flatnonzero(mitglied), key=lambda j: mk.ab[j]["k"]):
            c = mk.ab[j]["ciks"][-1] if mk.ab[j]["ciks"] else -1 - j
            if c in gesehen:
                doppelt[j] = True
            gesehen[c] = j
        tages = np.diff(np.log(mk.ac[i - 252: i + 1]), axis=0)
        with np.errstate(all="ignore"):
            vola = np.nanstd(tages, axis=0, ddof=1)
        for x in (mom, val, qual):
            x[~mitglied | doppelt] = np.nan
        aus.append({"p": p, "i": i, "mitglied": mitglied, "ohne": np.flatnonzero(dabei & ~hat), "M": mom, "V": val, "Q": qual, "div": div, "vola": vola})
    return aus


# --- Depots -------------------------------------------------------------------------------------------------------------

def reihenfolge(x: np.ndarray) -> list[int]:
    da = np.flatnonzero(np.isfinite(x))
    return [int(j) for j in da[np.argsort(-x[da], kind="stable")]]


def note(m: dict, teile: str) -> np.ndarray:
    """Mittel der Prozentränge, nur für Aktien mit allen Rängen der Mischung."""
    return np.mean([pd.Series(m[s]).rank(pct=True).to_numpy() for s in teile], axis=0)


def waehlen(ordnung: list[int], pos: dict[int, int], alt: list[int], n: int, bremse: bool, band: bool, deckel: bool, br: list[int]) -> list[int]:
    grenze = math.ceil(n / 3) if deckel else n
    zahl: Counter = Counter()
    neu: list[int] = []

    def rein(j):
        if len(neu) < n and zahl[br[j]] < grenze and j not in neu:
            neu.append(j)
            zahl[br[j]] += 1

    if band:
        for j in sorted((j for j in alt if pos.get(j, 10**9) < 2 * n), key=pos.get):
            rein(j)
        if bremse:
            return neu
    for j in ordnung:
        if len(neu) == n:
            break
        rein(j)
    return [j for j in neu if j in alt] if bremse else neu


def lauf(gew: list[dict[int, float]], ren: list[tuple[np.ndarray, np.ndarray]], cash: np.ndarray, kosten: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Monatsrenditen nach und vor Kosten und Umsatz. Kosten am Monatsanfang auf alles, was gehandelt wird."""
    netto, brutto, umsatz = [], [], []
    alt: dict[int, float] = {}
    for z, (r, aus_), c in zip(gew, ren, cash):
        um = sum(abs(z.get(j, 0.0) - alt.get(j, 0.0)) for j in z.keys() | alt.keys())
        g = sum(v * r[j] for j, v in z.items()) + (1 - sum(z.values())) * c
        brutto.append(g)
        umsatz.append(um)
        netto.append((1 - kosten * um) * (1 + g) - 1)
        alt = {j: v * (1 + r[j]) / (1 + g) for j, v in z.items() if not aus_[j]}
    return np.array(netto), np.array(brutto), np.array(umsatz)


def gewichte(merk: list[dict], spy_unten: list[bool], br: list[int], teile: str, n: int, zusammen: bool, bremse=False, band=False, deckel=False, ruhig=False, cache: dict | None = None) -> tuple[list[dict], list]:
    alt: dict[str, list[int]] = defaultdict(list)
    aus, wahl = [], []
    for m, unten in zip(merk, spy_unten):
        z: dict[int, float] = defaultdict(float)
        w_ = {}
        for s in ([teile] if zusammen else list(teile)):
            anzahl, anteil = (n * len(teile), .9) if zusammen else (n, .9 / len(teile))
            key = (m["p"], s)
            if key not in cache:
                o = reihenfolge(note(m, s) if len(s) > 1 else m[s])
                cache[key] = (o, {j: i for i, j in enumerate(o)})
            o, pos = cache[key]
            x = waehlen(o, pos, alt[s], anzahl, bremse and unten, band, deckel, br)
            alt[s] = w_[s] = x
            if not x:
                continue
            if ruhig:
                v = 1 / np.array([m["vola"][j] if np.isfinite(m["vola"][j]) and m["vola"][j] > 0 else np.nanmedian(m["vola"]) for j in x])
                g = anteil * len(x) / anzahl * v / v.sum()
            else:
                g = np.full(len(x), anteil / anzahl)
            for j, y in zip(x, g):
                z[j] += float(y)
        aus.append({j: min(.3, y) for j, y in z.items()})
        wahl.append(w_)
    return aus, wahl


def forum_laufen(wahl: list[list[int]], ren: list, kosten: float = .0005) -> np.ndarray:
    """Forum mit Laufenlassen: verkauft wird erst, wer nicht mehr unter den fünf Besten ist. Neue bekommen ein Fünftel des Kontos, soweit Bargeld da ist. Bargeld bringt nichts."""
    halt: dict[int, float] = {}
    bar, aus = 1.0, []
    for top, (r, z) in zip(wahl, ren):
        vorher = bar + sum(halt.values())
        for j in [j for j in halt if j not in top]:
            bar += halt.pop(j) * (1 - kosten)
        neu = [j for j in top if j not in halt]
        if neu:
            je = min((bar + sum(halt.values())) / 5, bar / len(neu))
            for j in neu:
                halt[j] = je * (1 - kosten)
                bar -= je
        halt = {j: x * (1 + r[j]) for j, x in halt.items()}
        for j in [j for j in halt if z[j]]:
            bar += halt.pop(j)
        aus.append((bar + sum(halt.values())) / vorher - 1)
    return np.array(aus)


def nw(x: np.ndarray, lags: int = 6) -> float:
    x = np.asarray(x, float)
    n, e = len(x), x - x.mean()
    s = (e * e).sum() / n
    for k in range(1, lags + 1):
        s += 2 * (1 - k / (lags + 1)) * (e[k:] * e[:-k]).sum() / n
    return float(x.mean() / math.sqrt(s / n))


def bild(r: np.ndarray, v: np.ndarray) -> dict:
    n = np.cumprod(1 + r)
    d = r - v
    return {"rendite": float(n[-1] ** (12 / len(r)) - 1), "vorsprung": float(d.mean() * 12), "t": nw(d) if np.abs(d).max() > 0 else None, "rueckgang": float((n / np.maximum(np.maximum.accumulate(n), 1) - 1).min()), "monate": len(r)}


# --- Zusammenbau --------------------------------------------------------------------------------------------------------

def bauen() -> dict:
    liste = json.loads(md.LISTE.read_text())
    sym, heute = md.symbole(), md.heute_kuerzel()
    ab = abschnitte(liste)
    firmen(ab, sym, heute)
    kandidaten(ab, heute, liste["umbenannt"])
    ciks = sorted({c for s in ab for c in s["ciks"]} | {c for s in ab if s["b"] == FERN for c, ts in heute.items() if s["k"].replace(".", "-") in ts})
    print(f"{len(ab)} Abschnitte, {len(ciks)} SEC-Nummern, ohne Nummer: {[s['k'] for s in ab if not s['ciks']]}", flush=True)
    f, sics = md.fakten(ciks)
    yk = sorted({k for s in ab for k in s["kand"]})
    print(f"{len(yk)} Yahoo-Kürzel", flush=True)
    ya = md.yahoo(yk)
    roh = md.rohkurse(md.zeitraeume(liste))
    return {"liste": liste, "ab": ab, "f": f, "sics": sics, "ya": ya, "roh": roh, "heute": heute}


def verbinden(d: dict, sauber: bool = False) -> dict:
    ab, notiz = d["ab"], []
    f = {c: x for c, x in d["f"].groupby("cik")}
    yr = {k: yahoo_reihe(x) for k, x in d["ya"].groupby("symbol")}
    hand = {k: dict(x) for k, x in md.HAND.items()}
    if sauber:
        for k, t in KLEIN_ROH.items():
            hand.setdefault(k, {})[t] = 0
        for k, t in FALSCH_YAHOO.items():
            if k in yr and T(t) in yr[k].index:
                x, i = yr[k].copy(), yr[k].index.get_loc(T(t))
                null_ = x["ac"].iloc[i] / x["ac"].iloc[i - 1]
                for sp in ("ao", "ac", "sc"):
                    x.iloc[:i, x.columns.get_loc(sp)] *= null_
                yr[k] = x
    for s in ab:
        s.pop("quelle", None), s.pop("reihe", None)
        r = d["roh"].get(s["k"])
        r = None if r is None else r[(r.index >= s["a"]) & (r.index < s["b"])]["c"]
        proben = []
        for k in s["kand"]:
            if k not in yr:
                continue
            y = yr[k]["sc"]
            y = y[(y.index >= s["a"]) & (y.index < s["b"])]
            co, n, weit = vergleichen(y, r) if r is not None else (np.nan, 0, 0.0)
            deck = len(y)
            proben.append((k, co, n, weit, deck))
        gut = [p for p in proben if p[1] >= .95 and p[3] <= .02]
        if not gut:  # zu kurz für eine Prüfung: nur das heutige Kürzel derselben Firma
            gut = [p for p in proben if not np.isfinite(p[1]) and p[4] >= 1 and (p[0] == s["k"].replace(".", "-") or p[0] in [t for c in s["ciks"] for t in d["heute"].get(c, [])]) and (r is None or len(r) < 40)]
            gut = gut[:1]
        s["proben"] = [[p[0], None if not np.isfinite(p[1]) else round(p[1], 3), p[2], round(p[3], 4)] for p in proben]
        if gut:
            k = max(gut, key=lambda p: (round(p[1], 3) if np.isfinite(p[1]) else 0, p[4]))[0]
            s["quelle"], s["reihe"] = k, yr[k]
    # gleiche Yahoo-Reihe heißt gleiche Firma: SEC-Nummern in zeitlicher Folge zusammenlegen
    je = defaultdict(list)
    for s in ab:
        if s.get("quelle"):
            je[s["quelle"]].append(s)
    for s in ab:
        folge = []
        for t in sorted(je[s["quelle"]], key=lambda t: t["a"]) if s.get("quelle") else [s]:
            for c in t["ciks"]:
                if c in folge:
                    folge.remove(c)
                folge.append(c)
        # die eigene Nummer am Ende des Abschnitts bleibt die Kennung für doppelte Gattungen
        s["folge"] = folge
    st, hell, sic, splits = [], [], [], []
    merkst: dict = {}
    for s in ab:
        key = tuple(s["folge"])
        if key not in merkst:
            seit = {}
            for t in je[s["quelle"]] if s.get("quelle") else [s]:
                for z in t["lauf"]:
                    a = pd.Period(ordinal=z[1], freq="Q").start_time
                    seit[z[0]] = min(seit.get(z[0], a), a)
            z = berichte(f, s["folge"], seit)
            merkst[key] = (staende(z), staende(z, True), z)
        a, b, z = merkst[key]
        st.append(a)
        hell.append(b)
        sic.append(next((d["sics"].get(c) for c in reversed(s["folge"]) if d["sics"].get(c)), 0))
        if not s.get("quelle"):
            stk = sorted({x["verd"][2]: x["verd"][1] for x in a if "verd" in x}.items())
            s["reihe"] = roh_reihe(s, d["roh"], stk, hand, notiz)
        r = s.get("reihe")
        sp = [] if r is None else [(tag(t), float(k)) for t, k in r["split"][r["split"] != 1].items()]
        splits.append([(t, k) for t, k in sp if min(abs(math.log(k / g)) for x in GLATT for g in (x, 1 / x)) < .006])
        s["pseudo"] = [(t, k) for t, k in sp if (t, k) not in splits[-1]]
    return {"st": st, "hell": hell, "sic": sic, "splits": splits, "notiz": notiz}


def rechnen() -> dict:
    uhr = time.time()
    d = bauen()
    print(f"Daten da nach {time.time() - uhr:.0f} s", flush=True)
    aus: dict = {}
    try:
        v = verbinden(d)
        aus = auswerten(d, v)
        x = auswerten(d, v, "verd", True)
        aus["verwaessert"] = {k: x[k] for k in ("original", "vergleich", "sieger", "frage1", "frage2", "urteil", "median_zu", "falle2", "m_original", "m_vergleich", "netto", "namen", "kaeufe", "top", "einzeln")} | {"falle1": x["falle1"]["fonds"]}
        v = verbinden(d, True)
        x = auswerten(d, v, "verd")
        aus["verwaessert_sauber"] = {k: x[k] for k in ("original", "vergleich", "sieger", "urteil", "falle2")}
        x = auswerten(d, v)
        aus["sauber"] = {k: x[k] for k in ("original", "vergleich", "sieger", "frage1", "frage2", "urteil", "median_zu", "falle2", "m_original", "m_vergleich")} | {"falle1": x["falle1"]["fonds"], "forum": {k: y for k, y in x["forum"].items() if "monat" not in k}, "wahl": {m: {k: [z[0] for z in y[k]] for k in "MVQ"} for m, y in x["kaeufe"].items()}}
    except Exception:  # Fehler sehen, ohne die geladenen Daten zu verlieren
        aus["fehler"] = traceback.format_exc()
        print(aus["fehler"], flush=True)
    print(f"fertig nach {time.time() - uhr:.0f} s", flush=True)
    return aus


def diagnose(d: dict, ab: list[dict]) -> dict:
    """Nur zur Kontrolle: große Tagessprünge in Yahoo-Reihen, Gleichlauf je Jahr, kleine Abspaltungen in den Minutenkursen."""
    sprung, schwach, weit, klein = [], [], [], []
    for s in ab:
        r = s.get("reihe")
        if r is None:
            continue
        x = r["ac"][(r.index >= s["a"] - pd.Timedelta(days=5)) & (r.index < s["b"] + pd.Timedelta(days=35))]
        q = x / x.shift() - 1
        if s.get("quelle"):
            sprung += [[s["k"], str(t.date()), round(float(y), 3)] for t, y in q.items() if y < -.2 or y > .35]
            m = d["roh"].get(s["k"])
            if m is not None:
                m = m["c"][(m.index >= s["a"]) & (m.index < s["b"])]
                for jahr, y in m.groupby(m.index.year):
                    co, n, w_ = vergleichen(r["sc"][(r.index >= s["a"]) & (r.index < s["b"]) & (r.index.year == jahr)], y)
                    if n > 40 and (co < .95 or w_ > .02):
                        schwach.append([s["k"], jahr, round(co, 3), n, round(w_, 3)])
                z = pd.concat([np.log(r["ac"]).diff(), np.log(m).diff()], axis=1, keys=["y", "r"]).dropna()
                weit += [[s["k"], str(t.date()), round(float(np.exp(e["y"]) - 1), 3), round(float(np.exp(e["r"]) - 1), 3)] for t, e in z[(z["y"] - z["r"]).abs() > .08].iterrows()]
        else:
            klein += [[s["k"], str(t.date()), round(float(y), 3)] for t, y in q.items() if -.25 < y < -.06 and not (T("2020-02-20") < t < T("2020-06-30"))]
    return {"yahoo_spruenge": sprung, "schwacher_gleichlauf": schwach, "yahoo_gegen_roh": weit, "roh_minus": klein}


def auswerten(d: dict, v: dict, zuerst: str = "deck", welt: bool = False) -> dict:
    ab = d["ab"]
    spy, irx = w.yahoo("SPY"), w.yahoo("^IRX", False)["Close"]
    kal = spy.index[(spy.index >= md.KURS_AB) & (spy.index <= T("2026-12-15"))]
    mk = Markt(ab, kal)
    pleite = {j for j, s in enumerate(ab) for t, k in d["liste"]["pleite"] if s["k"] == k and s["b"] == T(t)}
    br = [branche12(x) for x in v["sic"]]
    monate = list(pd.period_range("2010-01", "2026-11", freq="M"))
    haupt = [i for i, p in enumerate(monate) if p >= pd.Period("2011-07")]
    zins = irx.reindex(kal.union(irx.index)).ffill().reindex(kal) / 100
    cash = np.array([zins.iloc[mk.letzte[p - 1]] * (kal[mk.erste[p + 1]] - kal[mk.erste[p]]).days / 365 for p in monate])
    sc = spy["Close"].reindex(kal)
    unten = [bool(sc.iloc[mk.letzte[p - 1]] < sc.iloc[: mk.letzte[p - 1] + 1].tail(200).mean()) for p in monate]
    ren = [mk.monatsrendite(p, pleite) for p in monate]
    me = merkmale(mk, monate, v["st"], v["sic"], v["splits"], zuerst=zuerst)
    # geschätzte Dividenden für Reihen aus Minutenkursen, ein Zwölftel im Monat
    ohne_y = np.array([not s.get("quelle") for s in ab])
    for (r, _), m in zip(ren, me):
        z = np.where(ohne_y & np.isfinite(m["div"]) & (r > -1), m["div"] / 12, 0)
        r += z
    fehlt = 0
    for (r, _), m in zip(ren, me):
        x = m["mitglied"] & ~np.isfinite(r)
        fehlt += int(x.sum())
        r[x] = 0.0

    H = lambda x: [x[i] for i in haupt]
    mh, rh, ch, uh = H(me), H(ren), cash[haupt], H(unten)
    ph = [m["p"] for m in mh]
    offen = np.array([p < pd.Period("2021-01") for p in ph])
    gleich = lambda ms, teil=.9: [{int(j): teil / m["mitglied"].sum() for j in np.flatnonzero(m["mitglied"])} for m in ms]
    ver, verb, veru = lauf(gleich(mh), rh, ch, KOSTEN)
    cache: dict = {}
    ge, wahl = gewichte(mh, uh, br, "MVQ", 2, False, cache=cache)
    ori, orib, oriu = lauf(ge, rh, ch, KOSTEN)
    drei = lambda x, y=ver: {"alle": bild(x, y), "offen": bild(x[offen], y[offen]), "zu": bild(x[~offen], y[~offen])}
    spm = np.array([spy["Open"].reindex(kal).iloc[mk.erste[p + 1]] / spy["Open"].reindex(kal).iloc[mk.erste[p]] - 1 for p in ph])

    # alle 880
    namen, netto = [], []
    for teile in ("M", "V", "Q", "MV", "MQ", "VQ", "MVQ"):
        for n, zus in product((2, 5, 10, 20, 40), (False, True)):
            if zus and len(teile) == 1:
                continue
            for b, h, dk, ru in product((False, True), repeat=4):
                g, _ = gewichte(mh, uh, br, teile, n, zus, b, h, dk, ru, cache)
                x, _, _ = lauf(g, rh, ch, KOSTEN)
                namen.append(f"{teile}-{n}-{'note' if zus else 'einzeln'}-{int(b)}{int(h)}{int(dk)}{int(ru)}")
                netto.append(x)
    N = np.array(netto)
    vo, vz = (N - ver)[:, offen].mean(1) * 12, (N - ver)[:, ~offen].mean(1) * 12
    s = int(np.argmax(vo))
    rang = int((vz > vz[s]).sum()) + 1
    f1 = drei(ori)["alle"]
    ja1, ja2 = bool(f1["vorsprung"] > 0 and f1["t"] >= 2), bool(vz[s] > 0 and rang <= len(namen) // 2)
    rho = float(pd.Series(vo).corr(pd.Series(vz), method="spearman"))

    # Falle 1: nur die Mitglieder vom 30.11.2026, in allen Monaten
    heute = np.array([s_["a"] <= T("2026-11-30") < s_["b"] and s_.get("quelle") is not None for s_ in ab])
    me1 = merkmale(mk, ph, v["st"], v["sic"], v["splits"], nur=heute, zuerst=zuerst)
    g1, wahl1 = gewichte(me1, uh, br, "MVQ", 2, False, cache={})
    r1 = [(np.nan_to_num(r), z) for r, z in rh]
    f1n, _, _ = lauf(g1, r1, ch, KOSTEN)
    f1v, _, _ = lauf(gleich(me1), r1, ch, KOSTEN)
    # Falle 2: Bilanzen ab Stichtag
    me2 = merkmale(mk, ph, v["hell"], v["sic"], v["splits"], zuerst=zuerst)
    g2, _ = gewichte(me2, uh, br, "MVQ", 2, False, cache={})
    f2n, _, _ = lauf(g2, rh, ch, KOSTEN)

    # Forum: 21-Tage-Schnitt über 200-Tage-Schnitt, fünf Aktien, Januar 2010 bis November 2026
    csum = pd.DataFrame(mk.sc)
    s21, s200 = csum.rolling(21).mean().to_numpy(), csum.rolling(200).mean().to_numpy()
    forum = {}
    fwahl = {}
    for art in ("alle", "yahoo"):
        gw = []
        fwahl[art] = []
        for m in me:
            x = s21[m["i"]] / s200[m["i"]] - 1
            x = np.where(m["mitglied"] & (~ohne_y if art == "yahoo" else True), x, np.nan)
            o = reihenfolge(x)[:5]
            fwahl[art].append([[ab[j]["k"], x[j]] for j in o])
            gw.append({j: .2 for j in o})
        x = forum_laufen([list(g) for g in gw], ren)
        forum[art + "_laufen"] = {"rendite": float(np.prod(1 + x) ** (12 / len(x)) - 1), "ohne2026": float(np.prod(1 + x[:-11]) ** (12 / (len(x) - 11)) - 1)}
        x, _, _ = lauf(gw, ren, cash, .0005)
        for name, bis in (("", "2026-12"), ("_ohne2026", "2026-01")):
            t = np.array([p < pd.Period(bis) for p in monate])
            y = x[t]
            forum[art + name] = {"rendite": float(np.prod(1 + y) ** (12 / len(y)) - 1), "monate": len(y)}
        forum["monat_" + art] = [round(float(z), 5) for z in x]

    kaeufe = {}
    for m, wa, (r, z) in zip(mh, wahl, rh):
        kaeufe[str(m["p"])] = {k: [[ab[j]["k"], m[k][j], r[j], bool(z[j]), ab[j].get("quelle") or "roh"] for j in wa[k]] for k in "MVQ"}
    top = {str(m["p"]): {k: [[ab[j]["k"], m[k][j]] for j in cache[(m["p"], k)][0][:8]] for k in "MVQ"} for m in mh}
    jahr = {}
    for j in sorted({p.year for p in ph}):
        t = np.array([p.year == j for p in ph])
        jahr[j] = [float(np.prod(1 + x[t]) - 1) for x in (ori, ver, spm)]
    einzel = {k: drei(lauf(gewichte(mh, uh, br, k, 2, False, cache=cache)[0], rh, ch, KOSTEN)[0]) for k in "MVQ"}
    if welt:  # für den Abgleich mit der anderen Rechnung, bleibt im Speicher
        d["welt"] = {"p": ph, "k": [s_["k"] for s_ in ab], "q": [s_.get("quelle") or "roh" for s_ in ab], "m": mh, "r": rh, "ver": ver}
    return {"netto": base64.b64encode(np.round(N * 1e4).astype("<i2").tobytes()).decode(), "namen": namen, "original": drei(ori), "original_vor_kosten": drei(orib, verb), "vergleich": drei(ver), "spy": drei(spm), "einzeln": einzel, "umsatz": [float(oriu.mean() * 12), float(veru.mean() * 12)],
            "frage1": ja1, "frage2": ja2, "urteil": ["Kippt", "Teils", "Hält"][ja1 + ja2],
            "sieger": {"name": namen[s], "offen": vo[s], "zu": vz[s], "rang": rang, "von": len(namen), "rho": rho, "bilder": drei(N[s])}, "median_zu": float(np.median(vz)), "ueber_null_zu": int((vz > 0).sum()), "ueber_null_offen": int((vo > 0).sum()),
            "fonds": {n: [a, b] for n, a, b in zip(namen, vo, vz)},
            "falle1": {"fonds": drei(f1n), "vergleich": drei(f1v), "kaeufe": {str(m["p"]): {k: [[ab[j]["k"], m[k][j], r[j]] for j in wa[k]] for k in "MVQ"} for m, wa, (r, _) in zip(me1, wahl1, r1)}},
            "falle2": drei(f2n), "forum": forum, "forum_wahl": {a: {str(p): x for p, x in zip(monate, y)} for a, y in fwahl.items()}, "jahre": jahr,
            "monate": [str(p) for p in ph], "m_original": ori, "m_vergleich": ver, "m_cash": ch, "unten": uh,
            "kaeufe": kaeufe, "top": top,
            "zahl": {str(m["p"]): [int(m["mitglied"].sum())] + [int(np.isfinite(m[k]).sum()) for k in "MVQ"] for m in mh}, "ohne_kurs": dict(Counter(ab[j]["k"] for m in mh for j in m["ohne"])), "ohne_rendite": fehlt,
            "abschnitte": [[s_["k"], str(s_["a"].date()), str(s_["b"].date()), s_.get("quelle") or ("roh" if s_.get("reihe") is not None else "nichts"), s_["folge"], c, s_["proben"]] for s_, c in zip(ab, v["sic"])],
            "diagnose": diagnose(d, ab), "spruenge": v["notiz"], "pseudo": {s_["k"]: [[str(np.datetime64(t, "D")), k] for t, k in s_["pseudo"]] for s_ in ab if s_.get("pseudo") and s_.get("quelle")}}
