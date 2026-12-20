"""Nr. 13: Verliert eine Firma mit sehr hoher Marge ihren Vorsprung in fünf Jahren? Fama, French (2000) gegen Mauboussin, Callahan, Majd (2016)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .ausdauer import fuenftel
from .secdaten import auswahl, breit, jahresdaten, ohne_bruch

STARTS, NACH, GROSS, ZUEGE = (2010, 2015, 2020), (1, 3, 5), 10e9, 1000


def kappen(x: pd.DataFrame) -> pd.DataFrame:
    """Jedes Jahr beim 1. und 99. Perzentil der Firmen mit Zahl kappen."""
    return x.clip(x.quantile(.01), x.quantile(.99), axis=1)


def jahrgang(d: pd.DataFrame, m: pd.DataFrame, s: int, u: pd.DataFrame, klasse: str = "alle") -> pd.DataFrame:
    """Gekappte Margen der Firmen eines Startjahrs in den Jahren 0 bis 5 und ihre Gruppe im Startjahr."""
    f = ohne_bruch(d, auswahl(d, s), s, s + 5)
    f = f if klasse == "alle" else f[(u.loc[f, s] >= GROSS) == (klasse == "ab_10_mrd")]
    x = m.loc[f, range(s, s + 6)].set_axis(range(6), axis=1)
    x = kappen(x[x[0].notna()])
    return x.assign(gruppe=fuenftel(x[0]))


def vorsprung(x: pd.DataFrame) -> pd.Series:
    """Median der obersten Gruppe minus Median aller, Jahr 0 bis 5. Wer keine Zahl mehr hat, fehlt in beiden."""
    return x.loc[x.gruppe == 4, range(6)].median() - x[range(6)].median()


def raus(x: pd.DataFrame) -> float:
    """Anteil der obersten Gruppe, der nach fünf Jahren nicht mehr im obersten Fünftel ist, nur Firmen mit Zahl."""
    da = x[x[5].notna()]
    return float((fuenftel(da[5])[da.gruppe == 4] < 4).mean())


def rest(x: pd.DataFrame) -> pd.Series:
    v = vorsprung(x)
    return v / v[0]


def auswerten(d: pd.DataFrame) -> dict:
    u = breit(d, "umsatz")
    m = breit(d, "op") / u
    x = {s: jahrgang(d, m, s, u) for s in STARTS}
    r = pd.DataFrame({s: rest(z) for s, z in x.items()})
    wert = float(r.loc[5].mean())
    korr = pd.DataFrame({s: {h: z[0].corr(z[h]) for h in NACH} for s, z in x.items()})
    rng = np.random.default_rng(20261220)
    zug = [np.mean([rest(z.iloc[rng.integers(0, len(z), len(z))])[5] for z in x.values()]) for _ in range(ZUEGE)]
    bleibt = {s: z[z[5].notna()] for s, z in x.items()}
    klassen = {k: {s: jahrgang(d, m, s, u, k) for s in STARTS} for k in ("ab_10_mrd", "unter_10_mrd")}
    reihen = lambda t: {h: {"je_start": t.loc[h].tolist(), "mittel": float(t.loc[h].mean())} for h in NACH}
    return {
        "urteil": "haelt" if wert <= .35 else "teils" if wert <= .65 else "kippt", "von": "2010", "bis": "2025",
        "kriterien": [{"text": "Nach fünf Jahren sind höchstens 35 % des Vorsprungs übrig", "wert": wert, "grenze": .35, "erfuellt": wert <= .35},
                      {"text": "Nach fünf Jahren sind höchstens 65 % des Vorsprungs übrig, sonst kippt die Aussage", "wert": wert, "grenze": .65, "erfuellt": wert <= .65}],
        "kennzahlen": {"rest5": wert, "rest5_spanne": np.quantile(zug, [.025, .975]).tolist(), "rest5_je_start": {s: float(r.loc[5, s]) for s in STARTS}, "firmen": {s: len(z) for s, z in x.items()}, "firmen_nach5": {s: len(z) for s, z in bleibt.items()},
                       "vorsprung0": {s: float(vorsprung(z)[0]) for s, z in x.items()}, "rest5_nur_ueberlebende": float(np.mean([rest(z)[5] for z in bleibt.values()])),
                       "rangkorrelation": {h: float(np.mean([z[0].corr(z[h], method="spearman") for z in x.values()])) for h in NACH}, "raus_aus_oberster": float(np.mean([raus(z) for z in x.values()])),
                       "ohne_zahlen_nach5": {"oberste_gruppe": float(np.mean([z.loc[z.gruppe == 4, 5].isna().mean() for z in x.values()])), "alle": float(np.mean([z[5].isna().mean() for z in x.values()]))},
                       "literatur": {"fama_french_rest5": .62**5, "base_rate_book_korrelation": [.91, .79, .72], "nissim_korrelation_1_3_4": [.723, .513, .461]}},
        "bild": {"gruppen": {"jahre": list(range(6)), "reihen": {str(g + 1): np.mean([z.loc[z.gruppe == g, range(6)].median() for z in x.values()], axis=0).tolist() for g in range(5)}, "alle": np.mean([z[range(6)].median() for z in x.values()], axis=0).tolist()},
                 "rest": {"startjahre": list(STARTS), "nach": reihen(r)}, "korrelation": {"startjahre": list(STARTS), "nach": reihen(korr)},
                 "gross_klein": {k: {"rest": reihen(pd.DataFrame({s: rest(z) for s, z in t.items()})), "firmen": [len(z) for z in t.values()]} for k, t in klassen.items()}},
        "hinweise": ["Wer vor Ablauf der fünf Jahre verschwindet, fehlt in den späteren Medianen. Übernahmen und Pleiten lassen sich nicht trennen.",
                     "Das Startjahr 2020 ist das Corona-Jahr. Einmalige Verluste drücken dort die Margen im Startjahr.",
                     "Firmen ohne ausgewiesenes operatives Ergebnis fehlen."]}


def rechnen() -> dict:
    return auswerten(jahresdaten())
