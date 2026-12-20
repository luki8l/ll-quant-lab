"""Nr. 12: Wächst eine Firma, die fünf Jahre schnell gewachsen ist, auch weiter schneller? Chan, Karceski, Lakonishok (2003)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .secdaten import auswahl, breit, jahresdaten, ohne_bruch, pruefen, zacken

PAARE, STARTS, GROSS = (2010, 2015), range(2010, 2021), 10e9
GRENZE_KORR, GRENZE_LAUF, ZUEGE = .30, .047, 2000


def fenster(d: pd.DataFrame, u: pd.DataFrame, s: int) -> pd.DataFrame:
    """Umsatzwachstum pro Jahr in den fünf Jahren nach s und in den fünf Jahren danach, nur Firmen mit allen drei Umsätzen."""
    x = u.loc[ohne_bruch(d, auswahl(d, s), s, s + 10), [s, s + 5, s + 10]].dropna()
    return pd.DataFrame({"umsatz": x[s], "davor": (x[s + 5] / x[s]) ** .2 - 1, "danach": (x[s + 10] / x[s + 5]) ** .2 - 1})


def rang(x: pd.DataFrame) -> float:
    return float(spearmanr(x.davor, x.danach).statistic) if len(x) > 2 and x.davor.nunique() > 1 and x.danach.nunique() > 1 else np.nan


def fuenftel(x: pd.Series) -> pd.Series:
    """Fünf gleich große Gruppen, 0 = unten, 4 = oben."""
    return (x.rank(method="first") - 1) * 5 // len(x)


def ueber_median(d: pd.DataFrame, x: pd.DataFrame) -> pd.DataFrame:
    """1, wenn der Posten schneller wächst als beim Median aller Firmen der Auswahl im Vorjahr, sonst 0. Vorjahr null oder minus: 0. Zahl fehlt: leer."""
    out = {}
    for t in range(min(STARTS), max(STARTS) + 5):
        w = (x[t + 1] / x[t] - 1).where(x[t] > 0)
        m = w.reindex(ohne_bruch(d, auswahl(d, t), t, t + 1)).median()
        out[t + 1] = (w > m).astype(float).where(x[t].notna() & x[t + 1].notna())
    return pd.DataFrame(out)


def laeufe(d: pd.DataFrame, x: pd.DataFrame) -> tuple[list[float], pd.DataFrame, float]:
    """Anteil der Firmen mit 1 bis 5 Jahren in Folge über dem Median unter denen, die so lange Zahlen haben. Dazu je Firma Fünferläufe und Startjahre und der Anteil über dem Median insgesamt."""
    o, treffer, da, je = ueber_median(d, x), np.zeros(5), np.zeros(5), []
    for s in STARTS:
        z = o.loc[ohne_bruch(d, auswahl(d, s), s, s + 5), [s + k for k in range(1, 6)]]
        lebt, lauf = z.notna().cummin(axis=1), z.eq(1).cummin(axis=1)
        treffer, da = treffer + lauf.sum().to_numpy(), da + lebt.sum().to_numpy()
        je.append(pd.DataFrame({"lauf": lauf[s + 5], "da": lebt[s + 5], "plus": lebt[s + 5] & (x.loc[z.index, range(s, s + 6)] > 0).all(axis=1), "p": z.mean(axis=1), "start": s} | {f"j{k}": z[s + k] for k in range(1, 6)}))
    j = pd.concat(je)
    return (treffer / da).tolist(), j[j.da], float(j.p[j.da].mean())


def fair(j: pd.DataFrame) -> float:
    """Fünferläufe, wenn jedes Jahr neu gewürfelt würde: Produkt der fünf Jahresanteile über dem Median je Startjahr, gewichtet nach Firmen."""
    g = j.groupby("start")
    return float((g[[f"j{k}" for k in range(1, 6)]].mean().prod(axis=1) * g.size()).sum() / len(j))


def auswerten(d: pd.DataFrame) -> dict:
    u, op = breit(d, "umsatz"), breit(d, "op")
    paare = {s: fenster(d, u, s) for s in PAARE}
    korr, rng = {s: rang(x) for s, x in paare.items()}, np.random.default_rng(20261220)
    grenzen = lambda z: np.quantile(z, [.025, .975]).tolist()
    z = d.loc[zacken(d), ["cik", "jahr"]]  # Gegenprobe: ohne Firmen, deren Umsatz genau in einem der drei Stützjahre aus der Reihe fällt
    glatt = {s: x.drop(x.index.intersection(z.cik[z.jahr.isin([s, s + 5, s + 10])])) for s, x in paare.items()}
    streu = {s: grenzen([rang(x.iloc[rng.integers(0, len(x), len(x))]) for _ in range(ZUEGE)]) for s, x in paare.items()}
    lauf_u, lauf_op = laeufe(d, u), laeufe(d, op)
    je = lauf_op[1].groupby(level=0)[["lauf", "da"]].sum().to_numpy(float)  # ganze Firmen ziehen, weil sich die Startjahre überlappen
    zug = je[rng.integers(0, len(je), (ZUEGE, len(je)))].sum(axis=1)
    fuenfer, plus = lauf_op[0][4], lauf_op[1][lauf_op[1].plus]
    a, b = all(k < GRENZE_KORR for k in korr.values()), fuenfer <= GRENZE_LAUF

    gruppen = {s: x.groupby(fuenftel(x.davor))[["davor", "danach"]].median() for s, x in paare.items()}
    mittel = sum(gruppen.values()) / len(PAARE)
    weg = []
    for s in STARTS:
        f = auswahl(d, s)
        fehlt, bericht = u.loc[f, s + 5].isna(), set(d.cik[d.jahr == s + 5])
        weg.append({"start": s, "firmen": len(f), "ohne_zahlen": float(fehlt.mean()), "davon_nur_umsatz_fehlt": float(np.mean([c in bericht for c in f[fehlt]])) if fehlt.any() else 0.0})
    teile = {n: {s: x[(x.umsatz >= GROSS) == (n == "ab_10_mrd")] for s, x in paare.items()} for n in ("ab_10_mrd", "unter_10_mrd")}
    name = lambda s: f"{s}–{s + 5} gegen {s + 5}–{s + 10}"
    return {
        "urteil": "haelt" if a and b else "teils" if a or b else "kippt", "von": "2010", "bis": "2025",
        "kriterien": [{"text": f"Rangkorrelation des Umsatzwachstums {name(s)} unter 0,30", "wert": korr[s], "grenze": GRENZE_KORR, "erfuellt": korr[s] < GRENZE_KORR} for s in PAARE]
        + [{"text": "Höchstens 4,7 % der Firmen wachsen beim operativen Ergebnis fünf Jahre in Folge schneller als der Median", "wert": fuenfer, "grenze": GRENZE_LAUF, "erfuellt": b}],
        "kennzahlen": {"korrelation_mittel": float(np.mean(list(korr.values()))), "korrelation_spanne": [streu[s] for s in PAARE], "korrelation_ohne_zacken": [rang(glatt[s]) for s in PAARE], "zacken": [len(paare[s]) - len(glatt[s]) for s in PAARE], "fuenferlauf_umsatz": lauf_u[0][4], "fuenferlauf_op": fuenfer, "fuenferlauf_op_spanne": grenzen(zug[:, 0] / zug[:, 1]),
                       "fuenferlauf_op_nur_dauerhaft_profitabel": float(plus.lauf.mean()), "fairer_zufall": {"umsatz": fair(lauf_u[1]), "op": fair(lauf_op[1]), "op_nur_dauerhaft_profitabel": fair(plus) if len(plus) else np.nan}, "anteil_dauerhaft_profitabel": float(lauf_op[1].plus.mean()), "anteil_ueber_median": {"umsatz": lauf_u[2], "op": lauf_op[2]},
                       "beobachtungen": {"umsatz": len(lauf_u[1]), "op": len(lauf_op[1]), "firmen_op": len(je)}, "paper_fuenferlauf": {"umsatz": .063, "op": .036, "zufall": .031}},
        "bild": {"laeufe": {"jahre": [1, 2, 3, 4, 5], "umsatz": lauf_u[0], "op": lauf_op[0], "zufall": [.5**n for n in range(1, 6)]},
                 "fenster": [{"paar": name(s), "korrelation": korr[s], "firmen": len(paare[s])} for s in PAARE],
                 "fuenftel": [{"gruppe": int(g) + 1, "davor": float(z.davor), "danach": float(z.danach)} for g, z in mittel.iterrows()],
                 "verschwunden": weg,
                 "groesse": {n: {"korrelation": [rang(t[s]) for s in PAARE], "firmen": [len(t[s]) for s in PAARE]} for n, t in teile.items()}},
        "hinweise": ["Jahre 2009 und 2010 stehen bei kleineren Firmen erst im Bericht für 2011, weil die elektronische Pflicht für sie später begann.",
                     "Nur Firmen, die über beide Fenster Zahlen haben, zählen für die Korrelation. Übernahmen und Pleiten lassen sich mit diesen Daten nicht trennen.",
                     "Firmen ohne ausgewiesenes operatives Ergebnis fehlen bei den Läufen dieser Zahl."]}


def rechnen() -> dict:
    d = jahresdaten()
    return auswerten(d) | {"daten": pruefen(d)}
