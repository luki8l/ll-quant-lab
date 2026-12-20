"""Nr. 15: Stimmen die Spannen der Langfrist-Zone? Eichtest an den Jahreszahlen der SEC, Startjahre 2010 und 2015, Blick zehn Jahre.

Vor dem ersten Lauf mit echten Daten festgelegt, wo die Regel Platz lässt:

Vergangenheit  Wachstum über die längste vorhandene Strecke von höchstens drei Jahren, mindestens eines (wie lesen() in lab/aktien.py). Marge als Median der vorhandenen
               Jahre aus den letzten vier, das Startjahr muss dabei sein. Das Startjahr ist zugleich „die letzten zwölf Monate“.
Positiv        Die operative Marge im Startjahr und der Median sind beide über null. Sonst bekäme die Firma auch in der App keine Zone.
Größenklasse   Umsatz auf Dollar von 2015 umgerechnet mit den US-Verbraucherpreisen: 2010 geteilt durch 0,92, 2015 bleibt.
Wachstum       Pro Jahr vom Umsatz im Startjahr zum Umsatz zehn Jahre später, in der Vorhersage genauso aus jedem Pfad.
Vergleich A    Drei-Jahres-Wachstum, wie in der App zwischen 0 und 40 %, läuft auf 2,5 % aus. Darum herum die Streuung der Grundrate, so verschoben, dass ihr Mittelwert passt. Das ist die strengste Lesart für uns: um den Median oder als Punkt wäre A schlechter.
Vergleich B    Dieselbe Methode mit rho = 0.
CRPS           Mittel über die Firmen je Startjahr, dann Mittel der beiden Startjahre. Das entscheidet.
Gegenprobe     Dieselben Zahlen ohne Firmen, deren Umsatz im Startjahr, in den drei Jahren davor oder im Zieljahr ein Ausreißer um mehr als Faktor 2 ist (zacken). Nur zur Ansicht.
Branche        Nur für Firmen ab 5 Mrd. Dollar Umsatz nötig, aus dem SIC-Code nach der Tabelle unten. Was nirgends passt, zählt zur Industrie.

Nach dem ersten Lauf behoben (Langfrist 1.1): Die Branchenmargen für Große stehen jetzt nach Steuern, wie METHODE.md es sagt.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..aktien import ausklingen
from ..langfrist import GROSS_AB, KLEIN_NORMAL, NORMAL, RHO, STEUER, jahre, margen, schnitt, wachstum, ziehungen
from .secdaten import auswahl, jahresdaten, ohne_bruch, zacken

STARTS, NACH, PREISE = (2010, 2015), 10, {2010: .92, 2015: 1.0}
UNTEN, OBEN, ZUEGE = .72, .88, 2000

# SIC-Bereiche je Branche, die erste passende Zeile zählt: erst Ausnahmen, dann ganze Gruppen
SIC = [
    ("Zyklischer Konsum", [(1520, 1531), (2450, 2459), (2510, 2519), (3010, 3029), (3630, 3639), (3650, 3659), (3710, 3719), (3750, 3759), (3870, 3879), (5010, 5019), (5130, 5139)]),
    ("Gesundheit", [(2830, 2836), (3826, 3826), (3840, 3859), (5047, 5047), (5122, 5122), (8000, 8099), (8731, 8731)]),
    ("Basiskonsum", [(2840, 2844), (5140, 5159), (5180, 5189), (5400, 5499), (5912, 5912)]),
    ("IT", [(3570, 3579), (3660, 3689), (3820, 3829), (3860, 3869), (5045, 5045), (5065, 5065), (7370, 7379)]),
    ("Energie", [(1200, 1399), (2900, 2999), (4600, 4699), (5170, 5179)]),
    ("Material", [(3410, 3412), (5050, 5059), (5160, 5169)]),
    ("Industrie", [(2520, 2599), (2750, 2769), (7320, 7369), (7380, 7389), (7500, 7699), (8100, 8199)]),
    ("Telekom", [(4800, 4829), (4880, 4899)]),
    ("Basiskonsum", [(100, 999), (2000, 2199)]),
    ("Material", [(1000, 1499), (2400, 2499), (2600, 2699), (2800, 2899), (3000, 3099), (3200, 3399)]),
    ("Zyklischer Konsum", [(2200, 2399), (2500, 2599), (2700, 2799), (3100, 3199), (3900, 3999), (4830, 4849), (5200, 5999), (7000, 7999), (8200, 8399)]),
]


def branche(sic: float) -> str:
    return next((n for n, bereiche in SIC if any(a <= sic <= b for a, b in bereiche)), "Industrie")


def firmen(d: pd.DataFrame, s: int) -> tuple[pd.DataFrame, dict]:
    """Was am Ende des Startjahrs bekannt war, dazu Wachstum und Marge zehn Jahre später. Leer heißt: keine Zahl mehr."""
    spalten = range(s - 3, s + NACH + 1)
    u, op = (d.pivot(index="cik", columns="jahr", values=p).reindex(columns=spalten) for p in ("umsatz", "op"))
    alle = auswahl(d, s)
    u, m, sic = u.loc[alle], (op / u).loc[alle], d[d.jahr == s].set_index("cik").sic.reindex(alle)
    w3 = pd.Series(np.nan, alle)
    for n in (1, 2, 3):  # die längste Strecke gewinnt
        w3 = ((u[s] / u[s - n]) ** (1 / n) - 1).where(u[s - n].notna(), w3)
    x = pd.DataFrame({"umsatz": u[s], "w3": w3, "m0": STEUER * m[list(range(s - 3, s + 1))].median(axis=1), "branche": sic.map(branche),
                      "g10": (u[s + NACH] / u[s]) ** (1 / NACH) - 1, "m10": STEUER * m[s + NACH]})
    spitz = d[zacken(d) & d.jahr.isin([*range(s - 3, s + 1), s + NACH])].cik
    x["zacke"] = x.index.isin(spitz)
    glatt = x.index.isin(ohne_bruch(d, alle, s - 3, s + NACH))
    stufen = {"ohne_operatives_ergebnis": m[s].isna(), "marge_nicht_positiv": ~(m[s] > 0) | ~(x.m0 > 0), "ohne_vorjahr": w3.isna(), "umsatzsprung": pd.Series(~glatt, alle)}
    zahl, bleibt = {"ab_100_mio": len(x)}, pd.Series(True, alle)
    for name, weg in stufen.items():
        zahl[name] = int((bleibt & weg).sum())
        bleibt &= ~weg
    return x[bleibt], zahl | {"im_test": int(bleibt.sum()), "drei_jahre_historie": float(u.loc[bleibt, s - 3].notna().mean())}


def crps(x: np.ndarray, y: float) -> float:
    """Prognosefehler über die ganze Verteilung, x aufsteigend sortiert: mittlerer Abstand zum echten Wert minus halber mittlerer Abstand der Züge untereinander."""
    n = len(x)
    return float(np.abs(x - y).mean() - (2 * np.arange(1, n + 1) - n - 1) @ x / n**2)


def vorhersagen(x: pd.DataFrame, preise: float) -> pd.DataFrame:
    """Je Firma Grenzen, Mitte, Lage des echten Werts in der Vorhersage und CRPS. Sortierte Zufallszahlen geben sortierte Vorhersagen."""
    (e1, e2), out = map(np.sort, ziehungen()), []
    for z in x.itertuples():
        g, b = (schnitt(jahre(wachstum(z.umsatz, z.w3, e1, rho, preise))) for rho in (RHO, 0.0))
        a = b - b.mean() + schnitt(np.array(ausklingen(float(np.clip(z.w3, 0, .40)))))
        gross = z.umsatz >= GROSS_AB
        m = margen(z.m0, NORMAL[z.branche] if gross else KLEIN_NORMAL, gross, e2)[:, -1]
        zeile = {"gross": gross, "mitte_a": np.median(a)}
        for k, v, echt in (("g", g, z.g10), ("m", m, z.m10)):
            lo, mi, hi = np.quantile(v, [.1, .5, .9])
            zeile |= {f"{k}_unten": lo, f"{k}_mitte": mi, f"{k}_oben": hi, f"{k}_lage": np.searchsorted(v, echt) / len(v) if echt == echt else np.nan}
        if z.g10 == z.g10:
            zeile |= {"crps": crps(g, z.g10), "crps_a": crps(a, z.g10), "crps_b": crps(b, z.g10)}
        out.append(zeile)
    return x.join(pd.DataFrame(out, x.index))


def treffer(p: pd.DataFrame, k: str) -> dict:
    """Anteil der echten Werte im Band vom 10. bis zum 90. Perzentil, dazu darunter und darüber."""
    q = p[p[f"{k}10"].notna()]
    y, lo, hi = q[f"{k}10"], q[f"{k}_unten"], q[f"{k}_oben"]
    return {"im_band": float(((y >= lo) & (y <= hi)).mean()), "unten": float((y < lo).mean()), "oben": float((y > hi).mean()), "firmen": len(q)}


def messen(p: dict[int, pd.DataFrame]) -> tuple[dict, dict]:
    """Trefferquoten und CRPS je Startjahr."""
    return ({s: {"umsatz": treffer(x, "g"), "marge": treffer(x, "m")} for s, x in p.items()},
            {s: {"methode": float(x.crps.mean()), "a": float(x.crps_a.mean()), "b": float(x.crps_b.mean())} for s, x in p.items()})


def gruppen(p: pd.DataFrame) -> list[dict]:
    q = p[p.g10.notna()]
    t = q.groupby((q.w3.rank(method="first") - 1) * 5 // len(q))[["w3", "g_mitte", "mitte_a", "g10"]].median()
    return [{"gruppe": i + 1, "davor": z.w3, "methode": z.g_mitte, "a": z.mitte_a, "echt": z.g10} for i, z in enumerate(t.itertuples())]


def vorteil(p: dict[int, pd.DataFrame], gegen: str) -> list[float]:
    """95-%-Spanne für CRPS der Methode minus CRPS des Vergleichs. Ganze Firmen ziehen, weil viele in beiden Startjahren vorkommen."""
    diff = pd.DataFrame({s: x.crps - x[gegen] for s, x in p.items()}).dropna(how="all")
    w, da = diff.fillna(0).to_numpy(), diff.notna().to_numpy(float)
    rng, n = np.random.default_rng(20261220), len(diff)
    z = [np.mean(w[i].sum(axis=0) / da[i].sum(axis=0)) for i in (rng.integers(0, n, n) for _ in range(ZUEGE))]
    return np.quantile(z, [.025, .975]).tolist()


def auswerten(d: pd.DataFrame) -> dict:
    p, zahl = {}, {}
    for s in STARTS:
        x, zahl[s] = firmen(d, s)
        p[s] = vorhersagen(x, PREISE[s])
    tr, c = messen(p)
    tr2, c2 = messen({s: x[~x.zacke] for s, x in p.items()})
    mittel = {k: float(np.mean([c[s][k] for s in STARTS])) for k in ("methode", "a", "b")}
    band = all(UNTEN <= t["im_band"] <= OBEN for z in tr.values() for t in z.values())
    gegen_a, gegen_b = mittel["methode"] < mittel["a"], mittel["methode"] < mittel["b"]

    lage = lambda k: {s: (np.histogram(x[f"{k}_lage"].dropna(), np.linspace(0, 1, 11))[0] / x[f"{k}_lage"].notna().sum()).tolist() for s, x in p.items()}
    teile = {n: {s: x[x.gross == (n == "gross")] for s, x in p.items()} for n in ("gross", "klein")}
    mitte = lambda k: {s: {"vorhersage": float(x.loc[x[f"{k}10"].notna(), f"{k}_mitte"].median()), "echt": float(x[f"{k}10"].median()), "breite": float((x[f"{k}_oben"] - x[f"{k}_unten"]).median())} for s, x in p.items()}
    name = {"umsatz": "Umsatzwachstum", "marge": "Marge"}
    return {
        "urteil": "kippt" if not gegen_a else "haelt" if band and gegen_b else "teils", "von": "2010", "bis": "2025",
        "kriterien": [{"text": f"{name[k]} ab {s}: 72 bis 88 % der echten Werte liegen in der Spanne, die 80 % treffen soll", "wert": tr[s][k]["im_band"], "grenze": UNTEN if tr[s][k]["im_band"] < .8 else OBEN, "erfuellt": UNTEN <= tr[s][k]["im_band"] <= OBEN} for s in STARTS for k in name]
        + [{"text": "Prognosefehler beim Umsatz kleiner als bei „eigenes Wachstum läuft aus“", "wert": mittel["methode"], "grenze": mittel["a"], "erfuellt": gegen_a},
           {"text": "Prognosefehler beim Umsatz kleiner als bei der reinen Grundrate", "wert": mittel["methode"], "grenze": mittel["b"], "erfuellt": gegen_b}],
        "kennzahlen": {"crps": mittel, "crps_minus_a_spanne": vorteil(p, "crps_a"), "crps_minus_b_spanne": vorteil(p, "crps_b"), "auswahl": zahl, "mitte_wachstum": mitte("g"), "mitte_marge": mitte("m"),
                       "gegenprobe_ohne_zacken": {s: {"umsatz": tr2[s]["umsatz"]["im_band"], "marge": tr2[s]["marge"]["im_band"], "firmen": tr2[s]["umsatz"]["firmen"], "crps": c2[s]} for s in STARTS}},
        "bild": {"treffer": tr, "pit": {"umsatz": lage("g"), "marge": lage("m")}, "crps": c,
                 "firmen": {s: {"start": len(x), "verschwunden": int(x.g10.isna().sum()), "anteil_verschwunden": float(x.g10.isna().mean())} for s, x in p.items()},
                 "groesse": {n: messen(t)[0] for n, t in teile.items()},
                 "gruppen": {s: gruppen(x) for s, x in p.items()}},
        "hinweise": ["Geprüft werden nur Firmen, die nach zehn Jahren noch berichten. Übernahmen und Pleiten lassen sich mit diesen Daten nicht trennen.",
                     "Die beiden Zeiträume 2010 bis 2020 und 2015 bis 2025 überlappen zur Hälfte. Es sind eher anderthalb Versuche als zwei.",
                     f"Beim Startjahr 2010 fehlt oft die Vorgeschichte. Nur {zahl[2010]['drei_jahre_historie']:.0%} der Firmen haben drei volle Jahre davor, sonst zählen die vorhandenen, mindestens eines.".replace("%", " %"),
                     "Zahlen für 2009 und 2010 stehen bei kleineren Firmen erst im Bericht für 2011, weil die elektronische Pflicht dort später begann.",
                     "Geprüft sind Wachstum und Marge, nicht der Wert einer Firma und nicht die Rendite der Aktie."]}


def rechnen() -> dict:
    return auswerten(jahresdaten())
