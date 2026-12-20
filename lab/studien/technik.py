"""Studie 17: Dreht der Kurs an Elliott- und Haltezonen öfter als an Zufallszonen? Regeln: REGELN.md, Vierte Paper-Runde, Nr. 17."""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from lab import technik as k, zone as z
from lab.studien import werkzeug as w
from lab.studien.zone import STICHTAG, laden

VORHER, TRENNUNG = "2014-06-01", "2021-12-31"
BLOCK, ZUEGE, TAUSCH, NACHBARN, SAAT = 26, 10_000, 100, 10, 20261220
MINDEST_PUNKTE, MINDEST_ALARM = .02, 100
GITTER = np.arange(.25, 3.01, .25)
KAPPE = (10, 1000)
SEITEN = {-1: "kauf", 1: "verkauf"}


# --- Vorbereiten --------------------------------------------------------------------------------------------------------

def reihen(d: z.Daten) -> list[dict]:
    """Je Aktie nur die gültigen Tage, logarithmiert und nur um Splits bereinigt. zeile: Kalendertag -> eigener Tag."""
    aus = []
    for i in range(len(d.namen)):
        ok = np.isfinite(d.c[:, i]) & np.isfinite(d.kurs[:, i])
        faktor = np.log(d.kurs[ok, i] / d.c[ok, i])
        zeile = np.full(len(d.tage), -1)
        zeile[ok] = np.arange(ok.sum())
        # auf neun Stellen gerundet, damit auf den Cent gleiche Hochs und Tiefs wirklich gleich sind
        aus.append({n: np.round(np.log(x[ok, i]) + faktor, 9) for n, x in (("h", d.h), ("l", d.l), ("c", d.c))} | {"zeile": zeile})
    return aus


def wochen(tage: pd.DatetimeIndex, ab: str, bis: str | None = None) -> np.ndarray:
    t = z.wochenschluesse(tage, ab)
    return t[(t + k.WARTEN + k.LAUFEN < len(tage)) & (tage[t] <= pd.Timestamp(bis or tage[-1]))]


def sammeln(r: list[dict], t: np.ndarray) -> dict:
    """Alle Aktienwochen mit Weg und Zonen."""
    faelle, weg, zonen = [], [], []
    for i, x in enumerate(r):
        for j, s in enumerate(t):
            e = x["zeile"][s]
            a = k.zonen(x["h"], x["l"], x["c"], e) if e >= 0 else None
            if a is None:
                continue
            for name in ("elliott", "halt"):
                for seite, y in a[name].items():
                    zonen.append((name, seite, len(faelle), y.abstand(a["c"]), y.art, y.punkte, a["doppelt"].get(seite, False) and name == "elliott"))
            jahr = (x["c"][e] - x["c"][e - 252]) / a["d"] if e >= 252 else np.nan
            faelle.append((i, j, e, a["d"], jahr))
            weg.append(k.wege(x["h"], x["l"], x["c"], e, a["d"]))
    return {"faelle": pd.DataFrame(faelle, columns=["aktie", "woche", "tag", "d", "jahr"]), "weg": np.stack(weg), "zonen": pd.DataFrame(zonen, columns=["verfahren", "seite", "fall", "abstand", "art", "punkte", "doppelt"])}


# --- Messen -------------------------------------------------------------------------------------------------------------

def je_woche(woche: np.ndarray, wert: np.ndarray, W: int) -> np.ndarray:
    return np.bincount(woche, wert, W)


def vergleich(s: dict, wahl: pd.DataFrame, W: int, rng: np.random.Generator, art: str = "tausch", grenze: float = 1.0) -> dict:
    """Je Woche: Berührungen und Drehungen an echten und an Zufallszonen, für eine Seite."""
    fall, seite, a = wahl.fall.to_numpy(), int(wahl.seite.iloc[0]), wahl.abstand.to_numpy()
    weg, woche = s["weg"][fall], s["faelle"].woche.to_numpy()[fall]
    tag, dreh = k.ausgang(weg, a, seite, grenze)
    aus = {"n": len(wahl), "tag": tag, "dreh": dreh, "echt": np.stack([je_woche(woche, tag >= 0, W), je_woche(woche, dreh, W)]), "zufall": np.zeros((2, W))}
    for _ in range(TAUSCH):
        b = rng.permutation(a) if art == "tausch" else np.maximum(a + rng.choice([-1, 1], len(a)) * rng.uniform(.4, 1, len(a)), .1)
        tag, dreh = k.ausgang(weg, b, seite, grenze)
        aus["zufall"] += np.stack([je_woche(woche, tag >= 0, W), je_woche(woche, dreh, W)]) / TAUSCH
    return aus


def quoten(x: np.ndarray, zug: np.ndarray | None) -> np.ndarray | float:
    """Anteil der Drehungen. zug: Wochen je Bootstrap."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return x[1].sum() / x[0].sum() if zug is None else x[1][zug].sum(1) / x[0][zug].sum(1)


def vorsprung(seiten: list[dict], zug: np.ndarray) -> dict:
    """Mittel der Seiten, 95-%-Intervall aus den Bootstraps."""
    wert = float(np.mean([quoten(x["echt"], None) - quoten(x["zufall"], None) for x in seiten]))
    v = np.mean([quoten(x["echt"], zug) - quoten(x["zufall"], zug) for x in seiten], 0)
    u, o = np.nanquantile(v, [.025, .975])
    return {"vorsprung": wert, "von": float(u), "bis": float(o), "besteht": bool(wert >= MINDEST_PUNKTE and u > 0), "echt": float(np.mean([quoten(x["echt"], None) for x in seiten])), "zufall": float(np.mean([quoten(x["zufall"], None) for x in seiten])),
            "zonen": int(sum(x["n"] for x in seiten)), "beruehrt": int(sum(x["echt"][0].sum() for x in seiten))}


def urteilen(besteht: dict[str, bool]) -> str:
    return "haelt" if besteht["elliott"] and besteht["halt"] else "teils" if any(besteht.values()) else "kippt"


# --- Blasen-Formel ------------------------------------------------------------------------------------------------------

def blasen(r: list[dict], s: dict, vor: np.ndarray, W: int, K: int) -> tuple[dict, list[dict], dict]:
    f = s["faelle"]
    frueh = [(r[i]["c"], e) for i in range(K) for t in vor if (e := r[i]["zeile"][t]) >= k.MINDEST]
    v = k.blasenwert(frueh)
    grenze = [float(np.nanquantile(v[:, a], .95)) for a in (0, 1)]
    wert = k.blasenwert([(r[i]["c"], e) for i, e in zip(f.aktie, f.tag)])
    alarm = np.stack([(wert[:, a] >= grenze[a]) & (wert[:, a] * wert[:, 2] >= 2 - 1e-9) for a in (0, 1)], 1)
    gemessen = np.isfinite(wert[:, 0]) & np.isfinite(f.jahr.to_numpy()) & (f.aktie.to_numpy() < K)
    seiten = []
    for a, seite in ((0, 1), (1, -1)):  # oben: dreht der Kurs nach unten? unten: dreht er nach oben?
        _, dreh = k.ausgang(s["weg"], np.zeros(len(f)), seite)
        x = {"n": 0, "echt": np.zeros((2, W)), "zufall": np.zeros((2, W)), "seite": "oben" if a == 0 else "unten"}
        for j, g in f[gemessen].groupby("woche"):
            ja, nein = g.index[alarm[g.index, a]], g.index[~alarm[g.index].any(1)]
            if len(ja) and len(nein) >= NACHBARN:
                for i in ja:
                    nahe = nein[np.argsort(np.abs(f.jahr.to_numpy()[nein] - f.jahr[i]), kind="stable")[:NACHBARN]]
                    x["echt"][:, j] += 1, dreh[i]
                    x["zufall"][:, j] += 1, dreh[nahe].mean()
                x["n"] += len(ja)
        seiten.append(x)
    mit = [x for x in seiten if x["n"] >= MINDEST_ALARM]
    return {"grenze_oben": grenze[0], "grenze_unten": grenze[1], "anteil_vorher": [float(np.nanmean(v[:, a] >= max(grenze[a], 1e-9))) for a in (0, 1)], "alarm_aktien": [int(f.aktie[gemessen & alarm[:, a]].nunique()) for a in (0, 1)], "wochen_gemessen": int(gemessen.sum())}, mit, {"seiten": seiten, "wert": wert, "alarm": alarm}


def muenzwurf(n: int = 4000) -> dict:
    """Wie oft schlägt ein einzelnes Fenster bei reinem Zufall an? Tagesschwankung 1,5 %."""
    rng = np.random.default_rng(SAAT)
    return {str(dt): float((k.anschlag(np.cumsum(rng.standard_normal((dt, n)) * .015, 0)) != 0).mean()) for dt in (125, 375, 750)}


# --- Zahlen je Aktie ----------------------------------------------------------------------------------------------------

def beruehrungen(s: dict, wahl: pd.DataFrame, tag: np.ndarray, dreh: np.ndarray) -> pd.DataFrame:
    """Alle berührten Zonenwochen. beginn: Berührungen einer Aktie, deren 63 Tage danach sich überschneiden, bekommen denselben ersten Tag."""
    f = s["faelle"]
    da = tag >= 0
    fall = wahl.fall.to_numpy()[da]
    x = pd.DataFrame({"aktie": f.aktie.to_numpy()[fall], "am": f.tag.to_numpy()[fall] + 1 + tag[da], "woche": f.woche.to_numpy()[fall], "dreh": dreh[da].astype(float)}).sort_values(["aktie", "am", "woche"], ignore_index=True)
    beginn, aktie, erster = np.empty(len(x), int), -1, 0
    for n, (i, am) in enumerate(zip(x.aktie, x.am)):
        if i != aktie or am >= erster + k.LAUFEN:
            aktie, erster = i, am
        beginn[n] = erster
    return x.assign(beginn=beginn)


def je_aktie(b: pd.DataFrame) -> pd.DataFrame:
    """Getrennte Berührungen als Gewicht, Quote über alle berührten Zonenwochen wie im Test."""
    return b.groupby("aktie").agg(n=("beginn", "nunique"), p=("dreh", "mean"))


def staerke(n: np.ndarray, p: np.ndarray, mu: float) -> float:
    """Gedachte Berührungen der Beta-Verteilung aus der Streuung zwischen den Aktien um das Mittel mu."""
    rausch = mu * (1 - mu)
    streu = ((n * (p - mu) ** 2).sum() - (len(n) - 1) * rausch) / (n.sum() - (n**2).sum() / n.sum())
    return float(np.clip(rausch / streu - 1, *KAPPE)) if streu > 0 else float(KAPPE[1])


def schaetzen(b: pd.DataFrame, K: int) -> tuple[float, float, pd.DataFrame]:
    """Mittel der Testaktien wie im Test, Stärke des Ziehens und die Zahlen je Aktie."""
    g, mu = je_aktie(b), float(b.dreh[b.aktie < K].mean())
    t = g[g.index < K]
    return mu, staerke(t.n.to_numpy(float), t.p.to_numpy(), mu), g


def ziehen(mu: np.ndarray, kappa: float, n: float, p: float, rng: np.random.Generator) -> np.ndarray:
    mu = np.clip(mu, .01, .99)
    return rng.beta(mu * kappa + n * p, (1 - mu) * kappa + n * (1 - p))


def erreichen(s: dict, W: int, K: int, bis: int | None = None) -> np.ndarray:
    """Seite x Abstand x (Fälle, erreicht) x Woche, alle Aktienwochen der Testaktien."""
    f = s["faelle"]
    ok = (f.aktie < K).to_numpy() & (f.woche.to_numpy() < (bis or W))
    woche, aus = f.woche.to_numpy()[ok], np.zeros((2, len(GITTER), 2, W))
    for a, seite in enumerate((-1, 1)):
        weit = (s["weg"][ok, 0, :k.WARTEN] if seite > 0 else -s["weg"][ok, 1, :k.WARTEN]).max(1)
        for g, x in enumerate(GITTER):
            aus[a, g] = je_woche(woche, np.ones(len(woche)), W), je_woche(woche, weit >= x, W)
    return aus


def marke(s: dict, W: int, K: int, zug: np.ndarray) -> dict:
    """Ersatz, wenn es auf einer Seite keine Zone gibt: naher Rand genau 1 d vom Kurs. Drehquote über alle Aktienwochen der Testaktien."""
    f, aus = s["faelle"], {}
    ok = (f.aktie < K).to_numpy()
    for q, name in SEITEN.items():
        tag, dreh = k.ausgang(s["weg"][ok], np.ones(ok.sum()), q)
        x = np.stack([je_woche(f.woche.to_numpy()[ok], tag >= 0, W), je_woche(f.woche.to_numpy()[ok], dreh, W)])
        p = float(quoten(x, None))
        aus[name] = {"mittel": p, "zufall": p, "ohne_geschichte": {"p": p, "spanne90": np.quantile(quoten(x, zug), [.05, .95]).tolist()}, "aktien": {}}
    return aus


def eichtest(s: dict, teile: dict, W: int, K: int, grenze: int) -> dict:
    """Schätzen mit Zonen bis Ende 2021, prüfen ab 2022."""
    rng = np.random.default_rng(SAAT + 5)
    tafel = erreichen(s, W, K, grenze)
    p = tafel[:, :, 1].sum(2) / tafel[:, :, 0].sum(2)
    zeilen, lose = [], []
    vor = w.bloecke(grenze, BLOCK, 2000)  # Wochen nur aus der ersten Hälfte
    for (name, seite), t in teile.items():
        x, woche = t["wahl"], s["faelle"].woche.to_numpy()[t["wahl"].fall]
        spaet = woche >= grenze
        a = x.abstand.to_numpy()[spaet]
        zeilen.append(pd.DataFrame({"a": a, "erwartet": np.interp(a, GITTER, p[(seite + 1) // 2]), "echt": t["tag"][spaet] >= 0}))
        b = beruehrungen(s, x, t["tag"], t["dreh"])
        mu, kappa, g = schaetzen(b[b.woche < grenze], K)
        e = t["echt"][:, :grenze]
        streu = quoten(e, vor) - quoten(e, None)
        for i, h in je_aktie(b[(b.woche >= grenze) & (b.aktie < K)]).iterrows():
            if h.n >= 5:
                q = ziehen(mu + streu, kappa, *(g.loc[i] if i in g.index else (0, 0)), rng)
                simuliert, ist = rng.binomial(int(h.n), q) / h.n, h.p
                lose.append(float((simuliert < ist - 1e-9).mean() + rng.random() * (np.abs(simuliert - ist) <= 1e-9).mean()))
    z_ = pd.concat(zeilen)
    gruppen = {}
    for name, u, o in (("bis 1 d", 0, 1), ("1 bis 2 d", 1, 2), ("über 2 d", 2, 9)):
        g = z_[(z_.a > u) & (z_.a <= o)]
        gruppen[name] = {"erwartet": float(g.erwartet.mean()), "echt": float(g.echt.mean()), "zonen": len(g)}
    lose = np.array(lose)
    drin = float(((lose >= .1) & (lose <= .9)).mean())
    return {"erreichen": gruppen, "erreichen_ok": all(abs(g["erwartet"] - g["echt"]) <= .05 for g in gruppen.values()), "drehen": drin, "drehen_faelle": len(lose), "drehen_ok": bool(.7 <= drin <= .9)}


# --- Auswerten ----------------------------------------------------------------------------------------------------------

def auswerten(d: z.Daten, seite_der: list[str]) -> dict:
    K, r = d.n_test, reihen(d)
    t, vor = wochen(d.tage, STICHTAG), wochen(d.tage, VORHER, "2018-05-31")
    W, rng = len(t), np.random.default_rng(SAAT)
    s = sammeln(r, t)
    f, zo = s["faelle"], s["zonen"]
    test = zo[f.aktie.to_numpy()[zo.fall] < K]
    zug = w.bloecke(W, BLOCK, ZUEGE)
    teile, nachbar, ergebnis, ansicht = {}, {}, {}, {}
    for name in ("elliott", "halt"):
        for seite in (-1, 1):
            wahl = test[(test.verfahren == name) & (test.seite == seite)].reset_index(drop=True)
            teile[name, seite] = vergleich(s, wahl, W, rng) | {"wahl": wahl}
            nachbar[name, seite] = vergleich(s, wahl, W, rng, "nachbar")
        ergebnis[name] = vorsprung([teile[name, -1], teile[name, 1]], zug)
        ansicht[name] = {"kauf": vorsprung([teile[name, -1]], zug), "verkauf": vorsprung([teile[name, 1]], zug), "nachbarlinien": vorsprung([nachbar[name, -1], nachbar[name, 1]], zug)}
    blase, mit, roh = blasen(r, s, vor, W, K)
    ergebnis["blase"] = vorsprung(mit, zug) if mit else {"vorsprung": None, "von": None, "bis": None, "besteht": False, "echt": None, "zufall": None, "zonen": 0, "beruehrt": 0}
    blase["seiten"] = {x["seite"]: (vorsprung([x], zug) if x["n"] else {"zonen": 0}) for x in roh["seiten"]}
    blase["muenzwurf"] = muenzwurf()

    def teil(maske, name: str, grenze: float = 1.0) -> dict:
        x = []
        for seite in (-1, 1):
            wahl = test[(test.verfahren == name) & (test.seite == seite) & maske].reset_index(drop=True)
            if len(wahl) >= 100:
                x.append(vergleich(s, wahl, W, rng, grenze=grenze))
        return vorsprung(x, zug) if x else {"zonen": 0}

    fall = test.fall.to_numpy()
    jahr, gross = d.tage[t].year.to_numpy()[f.woche.to_numpy()[fall]], np.array([x == "gross" for x in seite_der])[f.aktie.to_numpy()[fall]]
    ansicht["wellen"] = {a: teil(test.art == a, "elliott") for a in ("W2", "W3", "W4", "W5", "N5")}
    ansicht["punkte"] = {n: teil(m, "halt") for n, m in (("2", test.punkte == 2), ("3", test.punkte == 3), ("4 und mehr", test.punkte >= 4))}
    ansicht["doppelt"] = teil(test.doppelt, "elliott")
    for name in ("elliott", "halt"):
        ansicht[name] |= {"gross": teil(gross, name), "klein": teil(~gross, name), "jahre": {str(j): {a: x[a] for a in ("echt", "zufall")} for j in np.unique(jahr) if (x := teil(jahr == j, name))["zonen"]},
                          "grenze_075": teil(test.seite != 0, name, .75), "grenze_150": teil(test.seite != 0, name, 1.5), "danach21": danach(s, teile, name, rng)}

    # Zahlen für die App
    tafel = erreichen(s, W, K)
    chance = {SEITEN[q]: [{"abstand": float(GITTER[g]), "p": float(x[1].sum() / x[0].sum()), "spanne90": np.quantile(x[1][zug].sum(1) / x[0][zug].sum(1), [.05, .95]).tolist()} for g, x in enumerate(tafel[a])] for a, q in enumerate((-1, 1))}
    alle = {}
    for name in ("elliott", "halt"):
        for q in (-1, 1):
            wahl = zo[(zo.verfahren == name) & (zo.seite == q)].reset_index(drop=True)
            tag, dreh = k.ausgang(s["weg"][wahl.fall.to_numpy()], wahl.abstand.to_numpy(), q)
            mu, kappa, g = schaetzen(beruehrungen(s, wahl, tag, dreh), K)
            x = teile[name, q]
            streu, zr = quoten(x["echt"], zug) - quoten(x["echt"], None), np.random.default_rng(SAAT + 9)
            je = {}
            for i in range(K, len(d.namen)):
                n, p = g.loc[i] if i in g.index else (0, 0)
                v = ziehen(mu + streu, kappa, n, p, zr)
                je[d.namen[i]] = {"p": float(v.mean()), "spanne90": np.quantile(v, [.05, .95]).tolist(), "beruehrungen": int(n), "eigene_quote": float(p) if n else None}
            v = ziehen(mu + streu, kappa, 0, 0, zr)
            alle.setdefault(name, {})[SEITEN[q]] = {"mittel": mu, "gedachte": kappa, "zufall": float(quoten(x["zufall"], None)), "ohne_geschichte": {"p": float(v.mean()), "spanne90": np.quantile(v, [.05, .95]).tolist()}, "aktien": je}
    alle["schwankung"] = marke(s, W, K, zug)
    eich = eichtest(s, teile, W, K, int(np.searchsorted(d.tage[t], pd.Timestamp(TRENNUNG), side="right")))
    urteil = urteilen({a: v["besteht"] for a, v in ergebnis.items()})
    namen = {"elliott": "Elliott-Zonen", "halt": "Haltezonen", "blase": "Blasen-Formel"}
    return {
        "urteil": urteil, "von": str(d.tage[t[0]].date()), "bis": str(d.tage[t[-1]].date()), "kurse_bis": str(d.tage[-1].date()),
        "kriterien": [{"text": f"{namen[a]}: Vorsprung gegen Zufall mindestens 2 Punkte und 95-%-Intervall über null", "wert": v["vorsprung"], "grenze": MINDEST_PUNKTE, "erfuellt": v["besteht"]} for a, v in ergebnis.items()],
        "kennzahlen": {"aktien": K, "wochen": W, "aktienwochen": int((f.aktie < K).sum()), "anteil_mit_zone": {f"{a}_{SEITEN[q]}": len(x["wahl"]) / int((f.aktie < K).sum()) for (a, q), x in teile.items()}, "getrennte_beruehrungen": {f"{a}_{SEITEN[q]}": int(je_aktie(beruehrungen(s, x["wahl"], x["tag"], x["dreh"])).n.sum()) for (a, q), x in teile.items()}, "d_median": float(f.d[f.aktie < K].median())},
        "bild": {"verfahren": ergebnis, "ansicht": ansicht, "blase": blase, "eichtest": eich}, "app": {"erreichen": chance, "drehen": alle, "blase": {"grenze_oben": blase["grenze_oben"], "grenze_unten": blase["grenze_unten"]}}, "hinweise": []}


def danach(s: dict, teile: dict, name: str, rng: np.random.Generator) -> dict:
    """Kursbewegung in d vom Schluss am Tag der Berührung bis 21 Tage danach, in Richtung der Drehung. Echt gegen vertauscht."""
    def mittel(weg, a, seite):
        tag, _ = k.ausgang(weg, a, seite)
        j = np.flatnonzero(tag >= 0)
        return float((-seite * (weg[j, 2, np.minimum(tag[j] + 21, weg.shape[2] - 1)] - weg[j, 2, tag[j]])).mean())
    aus = {}
    for seite in (-1, 1):
        x = teile[name, seite]["wahl"]
        weg, a = s["weg"][x.fall.to_numpy()], x.abstand.to_numpy()
        aus[SEITEN[seite]] = {"echt": mittel(weg, a, seite), "zufall": float(np.mean([mittel(weg, rng.permutation(a), seite) for _ in range(20)]))}
    return aus


def rechnen() -> dict:
    d, info = laden()
    aus = auswerten(d, info["seite"])
    fehlt = len(info["fehlend"])
    aus["hinweise"] = [f"{fehlt} der {len(info['gezogen'])} gezogenen Firmen fehlen bei Yahoo, meist nach Übernahme oder Pleite. Das betrifft echte Zonen und Zufallszonen gleich.",
                       "Unsere 20 Aktien sind im Dezember 2026 ausgesucht, nicht 2018. Ihre eigene Geschichte ist deshalb zu schön, zählt aber nur so stark, wie es die Streuung zwischen den Testaktien hergibt."]
    return aus
