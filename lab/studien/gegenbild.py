"""Gegenrechnung zu Studie 18 (Chartbild), nur nach REGELN.md geschrieben, ohne Blick in den Code des Labs.

Lesarten, festgelegt vor der ersten Rechnung mit echten Kursen:
- Wochenende k ist die letzte Kalenderzeile bis Freitag. Ein Fall braucht am Wochenende eine gültige Kerze, mindestens zehn gültige Tage bis dahin und in der Woche danach einen Schluss.
- Das Bild nimmt die letzten fünf gültigen Tage der Aktie. Ohne Spanne (Hoch = Tief) gibt es kein Bild und keinen Fall.
- Lernen: Ergebnis steht vor dem 1.6.2018 fest. Test: Bild ab 1.6.2018. Die Woche dazwischen gehört zu keinem von beiden.
- Im Test zählen nur Fälle, für die alle Signale da sind (Momentum braucht 252 Tage).
- Zehn Prozent = gerundete Zahl der Fälle der Woche durch zehn. Geprüft wird mit der Kreuzentropie auf ungewichteten Prüfbildern.
- Kurs an einem Tag ohne Kerze: letzter gültiger Schluss. Beide Beine werden jede Woche auf 1 zurückgesetzt, Umschlag = Summe |neu - alt nach Kursbewegung| über beide Beine (höchstens 4).
- Beste einfache Regel = die mit der höchsten Sharpe Ratio im ganzen Test. Die strengere Lesart (beste Regel je Bootstrap) steht daneben.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from lab import zone as z

from . import werkzeug as w

GRENZE = "2018-06-01"
REGELN = ("momentum", "monatsumkehr", "wochenumkehr")
SIGNALE = ("ki", "gerade", *REGELN)


@dataclass(frozen=True)
class Plan:
    runde: int = 100_000
    stapel: int = 128
    lernrate: float = 1e-4
    geduld: int = 3
    runden: int = 16
    pruefanteil: float = .3
    pruefbilder: int = 40_000
    netze: tuple[int, ...] = (1, 2, 3, 4, 5)
    zuege: int = 10_000
    sekunden: float = 5.2 * 3600   # Notbremse unter der Grenze von GitHub (350 Minuten)


# --- Fälle --------------------------------------------------------------------------------------------------------------

@dataclass
class Faelle:
    """Ein Fall je Zeile. woche = Nummer des Wochenendes, aktie = Spalte."""
    enden: np.ndarray       # Kalenderzeile je Wochenende
    woche: np.ndarray
    aktie: np.ndarray
    kerzen: np.ndarray      # Fall x 5 Tage x (Eröffnung, Hoch, Tief, Schluss, Schnitt, Umsatz), gedehnt: Tief 0, Hoch 1, größter Umsatz 1
    r: np.ndarray           # Rendite bis zum nächsten Wochenende
    r_spaet: np.ndarray     # dasselbe, beides einen Handelstag später (leer, wenn der Kalender endet)
    signale: dict[str, np.ndarray]


def faelle(kalender: pd.DatetimeIndex, tafeln: dict[str, pd.DataFrame]) -> Faelle:
    enden = z.wochenschluesse(kalender, str(kalender[0].date()))
    T, K = len(kalender), len(enden)
    sp = {k: [] for k in ("woche", "aktie", "kerzen", "r", "r_spaet", *REGELN)}
    for a, d in enumerate(tafeln.values()):
        n = len(d)
        zeile = kalender.get_indexer(d.index)
        assert (zeile >= 0).all() and (np.diff(zeile) > 0).all()
        bis = np.searchsorted(zeile, np.arange(T), side="right")      # gültige Tage bis einschließlich Kalendertag
        c = d["Close"].to_numpy(float)
        preis = np.where(bis > 0, c[np.maximum(bis - 1, 0)], np.nan)  # letzter gültiger Schluss je Kalendertag

        def kurs(t: np.ndarray) -> np.ndarray:
            return np.where((t >= 0) & (t < T), preis[np.clip(t, 0, T - 1)], np.nan)

        k = np.arange(K - 1)
        s, e = enden[:-1], enden[1:]
        pos = bis[s] - 1
        ok = (pos >= 9) & (bis[e] > bis[s])
        ok[ok] = zeile[pos[ok]] == s[ok]
        k, s, e, pos = k[ok], s[ok], e[ok], pos[ok]
        if not len(k):
            continue
        tag = pos[:, None] + np.arange(-4, 1)
        o, h, l = (d[x].to_numpy(float)[tag] for x in ("Open", "High", "Low"))
        schnitt = np.stack([c[tag - j] for j in range(5)]).mean(0)
        v = np.nan_to_num(d["Volume"].to_numpy(float))[tag]
        tief, hoch, vmax = l.min(1, keepdims=True), h.max(1, keepdims=True), v.max(1, keepdims=True)
        spanne = hoch - tief
        gut = spanne[:, 0] > 1e-9 * hoch[:, 0]
        with np.errstate(invalid="ignore", divide="ignore"):
            x = np.stack([*((q - tief) / spanne for q in (o, h, l, c[tag], schnitt)), np.where(vmax > 0, v / vmax, 0)], -1)
            werte = {"woche": k, "aktie": np.full(len(k), a), "kerzen": x.astype(np.float32), "r": kurs(e) / kurs(s) - 1, "r_spaet": kurs(e + 1) / kurs(s + 1) - 1,
                     "momentum": kurs(s - 21) / kurs(s - 252) - 1, "monatsumkehr": 1 - kurs(s) / kurs(s - 21),
                     "wochenumkehr": 1 - kurs(s) / kurs(np.where(k > 0, enden[np.maximum(k - 1, 0)], -1))}
        for name, wert in werte.items():
            sp[name].append(wert[gut])
    x = {name: np.concatenate(teile) for name, teile in sp.items()}
    return Faelle(enden, x["woche"], x["aktie"], x["kerzen"], x["r"], x["r_spaet"], {name: x[name] for name in REGELN})


# --- Bild ---------------------------------------------------------------------------------------------------------------

def malen(kerzen: np.ndarray) -> np.ndarray:
    """32 x 15 Punkte je Fall, 1 = weiß. Zeile 0 ist das Hoch, 24 das Tief, 25 leer, 26 bis 31 Umsatz."""
    n = len(kerzen)
    bild = np.zeros((n, 32, 15), np.uint8)
    rund = lambda x: np.floor(x + .5).astype(int)  # noqa: E731
    alle, reihe = np.arange(n), np.arange(32)[None, :]
    x = kerzen.astype(float)
    zeile = rund((1 - np.clip(x[:, :, :4], 0, 1)) * 24)
    hoehe = rund(x[:, :, 5] * 6)
    for t in range(5):
        bild[alle, zeile[:, t, 0], 3 * t] = 1
        bild[alle, zeile[:, t, 3], 3 * t + 2] = 1
        mitte = (reihe >= zeile[:, t, 1:2]) & (reihe <= zeile[:, t, 2:3]) | (reihe >= 32 - hoehe[:, t:t + 1])
        bild[:, :, 3 * t + 1] |= mitte.astype(np.uint8)
    for s in range(1, 14):                                  # Linie von der Mitte des ersten zur Mitte des letzten Tages
        t, rest = divmod(s - 1, 3)
        y = x[:, t, 4] if not rest else x[:, t, 4] * (1 - rest / 3) + x[:, t + 1, 4] * rest / 3
        da = (y >= 0) & (y <= 1)
        bild[alle[da], rund((1 - y[da]) * 24), s] = 1
    return bild


# --- Netz ---------------------------------------------------------------------------------------------------------------

def netz(seed: int):
    import torch
    from torch import nn

    torch.manual_seed(seed)
    lagen, ein = [], 1
    for aus in (64, 128):
        lagen += [nn.Conv2d(ein, aus, (5, 3), padding=(2, 1)), nn.BatchNorm2d(aus), nn.LeakyReLU(), nn.MaxPool2d((2, 1))]
        ein = aus
    n = nn.Sequential(*lagen, nn.Flatten(), nn.Dropout(.5), nn.Linear(128 * 8 * 15, 2))
    for m in n:
        if isinstance(m, (nn.Conv2d, nn.Linear)):
            nn.init.xavier_uniform_(m.weight)
            nn.init.zeros_(m.bias)
    return n


def _ausgabe(n, bilder: np.ndarray):
    import torch

    n.eval()
    with torch.no_grad():
        return torch.cat([n(torch.from_numpy(bilder[i:i + 2048]).float()[:, None]) for i in range(0, len(bilder), 2048)])


def chance(n, bilder: np.ndarray) -> np.ndarray:
    return _ausgabe(n, bilder).softmax(1)[:, 1].numpy().astype(float)


def lernen(bilder: np.ndarray, auf: np.ndarray, zum_lernen: np.ndarray, zum_pruefen: np.ndarray, seed: int, p: Plan, ende: float):
    """Ein Netz. Gibt den Stand mit der kleinsten Kreuzentropie auf den Prüfbildern zurück und das Protokoll der Runden."""
    import torch
    from torch import nn

    rng, n, verlust = np.random.default_rng(seed), netz(seed), nn.CrossEntropyLoss()
    opt = torch.optim.Adam(n.parameters(), lr=p.lernrate)
    oben, unten = zum_lernen[auf[zum_lernen]], zum_lernen[~auf[zum_lernen]]
    y_p = torch.from_numpy(auf[zum_pruefen].astype(np.int64))
    halb, protokoll, bester, stand = p.runde // 2, [], np.inf, None
    for runde in range(1, p.runden + 1):
        t0 = time.time()
        ziehen = lambda x: rng.choice(x, halb, replace=len(x) < halb)  # noqa: E731
        zug = rng.permutation(np.concatenate([ziehen(oben), ziehen(unten)]))
        n.train()
        summe = 0.0
        for i in range(0, len(zug), p.stapel):
            j = zug[i:i + p.stapel]
            l = verlust(n(torch.from_numpy(bilder[j]).float()[:, None]), torch.from_numpy(auf[j].astype(np.int64)))
            opt.zero_grad()
            l.backward()
            opt.step()
            summe += float(l.detach()) * len(j)
        aus = _ausgabe(n, bilder[zum_pruefen])
        v, treffer = float(verlust(aus, y_p)), float((aus.argmax(1) == y_p).float().mean())
        besser = v < bester
        if besser:
            bester, stand = v, {k: x.clone() for k, x in n.state_dict().items()}
        protokoll.append({"runde": runde, "lernen": summe / len(zug), "pruefen": v, "treffer": treffer})
        print(f"Netz {seed}, Runde {runde}: Lernen {summe / len(zug):.5f}, Prüfen {v:.5f}{' *' if besser else ''}, Treffer {treffer:.4f}, {time.time() - t0:.0f} s", flush=True)
        if runde - 1 - int(np.argmin([q["pruefen"] for q in protokoll])) >= p.geduld or time.time() > ende:
            break
    n.load_state_dict(stand)
    return n, protokoll


def gerade(x: np.ndarray, auf: np.ndarray) -> np.ndarray:
    """Logistische Regression mit Newton-Schritten. Gibt Konstante und 30 Gewichte zurück."""
    a = np.column_stack([np.ones(len(x)), x.astype(float)])
    b = np.zeros(a.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-a @ b))
        schritt = np.linalg.solve((a * (p * (1 - p))[:, None]).T @ a + 1e-6 * np.eye(a.shape[1]), a.T @ (auf - p) - 1e-6 * b)
        b += schritt
        if np.abs(schritt).max() < 1e-9:
            break
    return b


# --- Auswertung ---------------------------------------------------------------------------------------------------------

def rang(x: np.ndarray) -> np.ndarray:
    return pd.Series(x).rank().to_numpy()


def flaeche(s: np.ndarray, auf: np.ndarray) -> float:
    """Fläche unter der ROC-Kurve: Chance, dass ein steigender Fall das höhere Signal hat (Gleichstand zählt halb)."""
    n1 = int(auf.sum())
    n0 = len(auf) - n1
    return float((rang(s)[auf].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else float("nan")


def anzahl(n: int, art: str = "rund") -> int:
    return max(1, {"rund": int(n / 10 + .5), "ab": n // 10, "auf": -(-n // 10)}[art])


def depots(s: np.ndarray, woche: np.ndarray, aktie: np.ndarray, r: np.ndarray, art: str = "rund") -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Je Woche mit Rendite: Wochennummer, Rendite der besten, Rendite der schlechtesten zehn Prozent, Umschlag beider Beine."""
    nr, gut, schlecht, umschlag = [], [], [], []
    alt = [np.zeros(aktie.max() + 1), np.zeros(aktie.max() + 1)]
    for k in np.unique(woche):
        i = np.flatnonzero(woche == k)
        if np.isnan(r[i]).any():
            continue
        folge = i[np.lexsort((aktie[i], s[i]))]
        m = anzahl(len(i), art)
        um, paar = 0.0, []
        for b, auswahl in enumerate((folge[-m:], folge[:m])):
            neu = np.zeros_like(alt[b])
            neu[aktie[auswahl]] = 1 / m
            um += np.abs(neu - alt[b]).sum()
            neu[aktie[auswahl]] *= 1 + r[auswahl]
            alt[b] = neu
            paar.append(r[auswahl].mean())
        nr.append(k), gut.append(paar[0]), schlecht.append(paar[1]), umschlag.append(um)
    return np.array(nr), np.array(gut), np.array(schlecht), np.array(umschlag)


def sharpe(x: np.ndarray) -> float:
    return float(x.mean() / x.std(ddof=1) * 52**.5) if len(x) > 2 else float("nan")


def zahlen(s: np.ndarray, f: Faelle, i: np.ndarray, art: str = "rund") -> tuple[dict, np.ndarray, np.ndarray]:
    """Alle Angaben zu einem Signal auf den Fällen i, dazu Wochennummern und Wochenrenditen vor Kosten."""
    nr, g, sch, um = depots(s, f.woche[i], f.aktie[i], f.r[i], art)
    _, g2, sch2, um2 = depots(s, f.woche[i], f.aktie[i], f.r_spaet[i], art)
    x, y, auf = g - sch, g2 - sch2, f.r[i] > 0
    netto = y - 10 * w.BP * um2
    return {"wochen": len(x), "rendite": x.mean() * 52, "sharpe": sharpe(x), "t": float(x.mean() / x.std(ddof=1) * len(x)**.5), "t_nw": w.t_wert(x),
            "beste": g.mean() * 52, "schlechteste": sch.mean() * 52, "umschlag": um[1:].mean(), "spaet_vor_kosten": y.mean() * 52, "spaet_sharpe": sharpe(y),
            "hausregel": netto.mean() * 52, "hausregel_sharpe": sharpe(netto), "sofort_nach_kosten": (x - 10 * w.BP * um).mean() * 52,
            "nullkosten_bp_sofort": x.mean() / um.mean() / w.BP, "nullkosten_bp_spaet": y.mean() / um2.mean() / w.BP,
            "flaeche": flaeche(s, auf), "flaeche_je_woche": float(np.nanmean([flaeche(s[f.woche[i] == k], auf[f.woche[i] == k]) for k in nr]))}, nr, x


def auswerten(f: Faelle, i: np.ndarray, signal: dict[str, np.ndarray], je_netz: np.ndarray, datum: pd.DatetimeIndex, klein: np.ndarray, p: Plan) -> dict:
    """signal: Werte je Testfall i. je_netz: Netz x Testfall. datum: Tag je Wochenende. klein: je Aktie True bei S&P 600."""
    erg, reihen = {}, {}
    for name, s in signal.items():
        erg[name], nr, reihen[name] = zahlen(s, f, i)
    R = np.column_stack([reihen[n] for n in signal])
    namen = list(signal)
    n = len(R)
    zug = w.bloecke(n, 13, p.zuege, seed=7)
    mittel, streu = np.empty((p.zuege, R.shape[1])), np.empty((p.zuege, R.shape[1]))
    for b in range(0, p.zuege, 500):
        q = R[zug[b:b + 500]]
        mittel[b:b + 500], streu[b:b + 500] = q.mean(1), q.std(1, ddof=1)
    sh = mittel / streu
    for j, name in enumerate(namen):
        erg[name]["intervall"] = list(np.quantile(mittel[:, j] * 52, [.025, .975]))
        erg[name]["intervall_sharpe"] = list(np.quantile(sh[:, j] * 52**.5, [.025, .975]))
    beste = max(REGELN, key=lambda q: erg[q]["sharpe"])
    ki = sh[:, namen.index("ki")]
    sicher = float((ki > sh[:, namen.index(beste)]).mean())
    sicher_streng = float((ki > sh[:, [namen.index(q) for q in REGELN]].max(1)).mean())
    jahre = datum[nr].year
    teil = {}
    for gruppe, maske in (("gross", ~klein), ("klein", klein)):
        m = maske[f.aktie[i]]
        teil[gruppe] = {name: zahlen(s[m], f, i[m])[0] for name, s in signal.items()} if m.sum() > 100 else None
    aehnlich = {}
    for name in signal:
        if name != "ki":
            aehnlich[name] = float(np.mean([np.corrcoef(rang(signal["ki"][j]), rang(signal[name][j]))[0, 1] for j in (np.flatnonzero(f.woche[i] == k) for k in nr)]))
    return {"signale": erg, "beste_regel": beste, "sicher": sicher, "sicher_streng": sicher_streng, "teil": teil, "aehnlich": aehnlich,
            "jahre": {str(j): {name: [float(R[jahre == j, q].mean() * 52), sharpe(R[jahre == j, q])] for q, name in enumerate(namen)} for j in np.unique(jahre)},
            "netze": [{k: v for k, v in zahlen(s, f, i)[0].items() if k in ("rendite", "sharpe", "flaeche", "umschlag", "hausregel")} for s in je_netz],
            "treffer": float(((signal["ki"] > .5) == (f.r[i] > 0)).mean()), "treffer_je_netz": [float(((s > .5) == (f.r[i] > 0)).mean()) for s in je_netz],
            "wochen": [str(datum[nr[0]].date()), str(datum[nr[-1]].date())],
            "anzahl_ab": {name: zahlen(s, f, i, "ab")[0] for name, s in signal.items()}, "anzahl_auf": {name: zahlen(s, f, i, "auf")[0] for name, s in signal.items()}}


def aufteilen(f: Faelle, kalender: pd.DatetimeIndex, p: Plan, grenze: str = GRENZE) -> dict[str, np.ndarray]:
    """Zeilen zum Lernen, zum Prüfen und zum Testen."""
    datum = kalender[f.enden]
    g = pd.Timestamp(grenze)
    wochen = np.flatnonzero(datum[1:] < g)                       # Ergebnis steht vor der Grenze fest
    rng = np.random.default_rng(1)
    pruef = rng.choice(wochen, int(len(wochen) * p.pruefanteil + .5), replace=False)
    vorher = np.isin(f.woche, wochen)
    in_pruef = np.isin(f.woche, pruef)
    zum_pruefen = np.flatnonzero(vorher & in_pruef)
    alle_pruef = len(zum_pruefen)
    if len(zum_pruefen) > p.pruefbilder:
        zum_pruefen = np.sort(rng.choice(zum_pruefen, p.pruefbilder, replace=False))
    nachher = datum[f.woche] >= g
    voll = np.all([np.isfinite(s) for s in f.signale.values()], 0)
    return {"lernen": np.flatnonzero(vorher & ~in_pruef), "pruefen": zum_pruefen, "alle_pruef": np.array(alle_pruef), "test": np.flatnonzero(nachher & voll), "test_alle": np.flatnonzero(nachher),
            "lernwochen": np.array(len(wochen) - len(pruef)), "pruefwochen": np.array(len(pruef))}


def zaehlen(f: Faelle, teil: dict[str, np.ndarray], kalender: pd.DatetimeIndex, tafeln: dict, klein: np.ndarray) -> dict:
    datum, auf = kalender[f.enden], f.r > 0
    grenzen = lambda i: [str(datum[f.woche[i].min()].date()), str(datum[f.woche[i].max()].date())]  # noqa: E731
    return {"aktien": len(tafeln), "grosse": int((~klein).sum()), "kleine": int(klein.sum()), "faelle": len(f.r), "lernwochen": int(teil["lernwochen"]), "pruefwochen": int(teil["pruefwochen"]),
            "alle_pruefbilder": int(teil["alle_pruef"]), **{k: {"faelle": len(teil[k]), "steigt": float(auf[teil[k]].mean()), "wochen": len(np.unique(f.woche[teil[k]])), "von_bis": grenzen(teil[k]),
                                                                  "groesster_sprung": float(np.abs(f.r[teil[k]]).max())} for k in ("lernen", "pruefen", "test", "test_alle")}}


def studie(kalender: pd.DatetimeIndex, tafeln: dict, seite: dict, p: Plan, ablage=None) -> dict:
    beginn = time.time()
    klein = np.array([seite[t] == "klein" for t in tafeln])
    f = faelle(kalender, tafeln)
    teil = aufteilen(f, kalender, p)
    zahl = zaehlen(f, teil, kalender, tafeln, klein)
    print(zahl, flush=True)
    i, auf = teil["test"], f.r > 0
    schluessel = np.array([len(f.r), len(i), float(np.nansum(f.r))])
    if ablage is not None and ablage.exists() and np.allclose(np.load(ablage)["schluessel"], schluessel, rtol=1e-9):
        alt = np.load(ablage)
        je_netz_alle, runden, protokolle = alt["je_netz_alle"], alt["runden"].tolist(), []
        print("Netze aus der Ablage", flush=True)
    else:
        bilder = malen(f.kerzen)
        je_netz_alle, runden, protokolle = [], [], []
        for seed in p.netze:
            if time.time() - beginn > p.sekunden * .85 and je_netz_alle:
                print(f"Zeit reicht nicht für Netz {seed}", flush=True)
                break
            n, prot = lernen(bilder, auf, teil["lernen"], teil["pruefen"], seed, p, beginn + p.sekunden)
            je_netz_alle.append(chance(n, bilder[teil["test_alle"]]))
            runden.append([len(prot), int(np.argmin([q["pruefen"] for q in prot])) + 1])
            protokolle.append(prot)
            print(f"Netz {seed} fertig nach {(time.time() - beginn) / 60:.0f} Minuten, Fläche im Test {flaeche(je_netz_alle[-1], auf[teil['test_alle']]):.5f}", flush=True)
        je_netz_alle = np.array(je_netz_alle)
        if ablage is not None:
            ablage.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(ablage, schluessel=schluessel, je_netz_alle=je_netz_alle, runden=np.array(runden))
    x = f.kerzen.reshape(len(f.r), 30)
    formel, formel_alles = gerade(x[teil["lernen"]], auf[teil["lernen"]]), gerade(x[f.woche < f.woche[teil["test_alle"]].min() - 1], auf[f.woche < f.woche[teil["test_alle"]].min() - 1])
    je_netz = je_netz_alle[:, np.searchsorted(teil["test_alle"], i)]
    signal = {"ki": je_netz.mean(0), "gerade": formel[0] + x[i] @ formel[1:], **{q: s[i] for q, s in f.signale.items()}}
    a = auswerten(f, i, signal, je_netz, kalender[f.enden], klein, p)
    a["gerade_alle_wochen"] = zahlen(formel_alles[0] + x[i] @ formel_alles[1:], f, i)[0]
    a["ki_alle_testfaelle"] = zahlen(je_netz_alle.mean(0), f, teil["test_alle"])[0]
    wild = np.flatnonzero(np.abs(f.r[i]) > 1)                     # nur zur Diagnose: Wochen über 100 Prozent
    a["wilde"] = [[list(tafeln)[f.aktie[i[j]]], str(kalender[f.enden[f.woche[i[j]]]].date()), float(f.r[i[j]]), float(f.r_spaet[i[j]])] for j in wild]
    zahm = np.abs(f.r[i]) <= 1
    a["ohne_wilde"] = {name: zahlen(s[zahm], f, i[zahm])[0] for name, s in signal.items()}
    ki, beste = a["signale"]["ki"], a["signale"][a["beste_regel"]]
    ok = [ki["rendite"] > 0 and ki["intervall"][0] > 0, ki["sharpe"] > beste["sharpe"] and a["sicher"] >= .8, ki["hausregel"] > 0]
    bild = malen(f.kerzen[i])
    nr = f.woche[i]
    oben, unten = np.zeros(len(i), bool), np.zeros(len(i), bool)
    for k in np.unique(nr):
        j = np.flatnonzero(nr == k)
        folge, m = j[np.argsort(signal["ki"][j], kind="stable")], anzahl(len(j))
        oben[folge[-m:]], unten[folge[:m]] = True, True
    return {"urteil": "kippt" if not ok[0] else "haelt" if all(ok) else "teils", "von": a["wochen"][0], "bis": a["wochen"][1],
            "kriterien": [{"text": "Untere Grenze des 95-%-Intervalls der KI vor Kosten liegt über null", "wert": ki["intervall"][0], "grenze": 0, "erfuellt": ok[0]},
                          {"text": f"Anteil der Bootstraps mit höherer Sharpe Ratio als {a['beste_regel']}", "wert": a["sicher"], "grenze": .8, "erfuellt": ok[1]},
                          {"text": "Rendite der KI nach Hausregel", "wert": ki["hausregel"], "grenze": 0, "erfuellt": ok[2]}],
            "kennzahlen": {"zahl": zahl, "runden": runden, "protokolle": protokolle, "formel": formel, **a},
            "bild": {"lieblinge": np.round(bild[oben].mean(0), 2).tolist(), "verlierer": np.round(bild[unten].mean(0), 2).tolist()},
            "hinweise": ["Nur Aktien, die Yahoo noch kennt: Pleiten und Übernahmen fehlen zum Teil."]}


NUR_ZAEHLEN = False  # Probelauf: Daten laden und zählen, kein Netz


def rechnen() -> dict:
    from .chartdaten import laden

    t0 = time.time()
    kalender, tafeln, seite, info = laden()
    print(f"Geladen in {(time.time() - t0) / 60:.1f} Minuten: {len(tafeln)} Aktien, {info}, Kalender {kalender[0].date()} bis {kalender[-1].date()}", flush=True)
    if NUR_ZAEHLEN:
        f, klein = faelle(kalender, tafeln), np.array([seite[t] == "klein" for t in tafeln])
        zahl = zaehlen(f, aufteilen(f, kalender, Plan()), kalender, tafeln, klein)
        tage = np.array([len(d) for d in tafeln.values()])
        zahl["tage_je_aktie"] = [int(tage.min()), float(np.median(tage)), int(tage.max())]
        zahl["enden_vor_kalender"] = int(sum(d.index[-1] < kalender[-1] for d in tafeln.values()))
        zahl["bildpunkte"] = float(malen(f.kerzen[:20000]).mean())
        return {"urteil": "kippt", "von": "", "bis": "", "kriterien": [], "kennzahlen": zahl, "bild": {}, "hinweise": ["Probelauf ohne Netz"]}
    return studie(kalender, tafeln, seite, replace(Plan()), w.ORT / "gegenbild_netze.npz")
