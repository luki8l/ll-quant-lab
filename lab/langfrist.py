"""Langfrist-Zone: 20.000 mögliche Zukünfte je Firma statt eines Kursziels. Methode: research/langfrist/METHODE.md, Regeln: REGELN.md, Zweite Paper-Runde, Nr. 15."""
from __future__ import annotations

import json

import numpy as np
from scipy.special import ndtr

from .aktien import ANTEILE, EWIG, GROESSEN, INFLATION, JAHRE, KANTEN, PREISE_SEIT_2015, RENDITE
from .data import ROOT

PFADE, STARTWERT, RHO, BAND, STEUER = 20_000, 20261219, .25, (0.0, .45), .79
QUANTILE = [.10, .25, .50, .75, .90]

# Schrumpfende Firmen, Gesamttabelle des Base Rate Book: -25 bis -20, dann in Fünferschritten bis 0 Prozent pro Jahr
SCHRUMPF = [.1, .3, .9, 3.2, 12.4]
# Umsatzwachstum über drei Jahre, Russell 3000, Mauboussin und Callahan (2021): Umsatz in Mrd. Dollar, Median, Streuung
KLASSEN, MEDIAN3, STREUUNG3 = [1, 5, 10, 25, 50, 100], [.090, .057, .045, .040, .037, .035, .034], [.286, .142, .133, .115, .122, .123, .090]
Z_MAX, G_MIN = 2.5, -.60

GROSS_AB = 5e9  # ab diesem Umsatz gelten die Margenwerte für Große, festgelegt vor dem Eichtest (REGELN.md)
BLEIBT = {True: (.624, .761), False: (.422, .526)}  # was vom Abstand zum Normalwert bleibt: c_t = a + (1 - a) * q^t
STREUT = {True: .043, False: .083}
KLEIN_NORMAL = .049
VOR_STEUER = {"Basiskonsum": .080, "Zyklischer Konsum": .080, "Industrie": .085, "Material": .114, "Energie": .121, "IT": .149, "Gesundheit": .157, "Telekom": .193}  # Median je Branche, Base Rate Book, Exhibit 8, S. 65
NORMAL = {k: STEUER * v for k, v in VOR_STEUER.items()}  # 1.1: in 1.0 fehlte hier die Steuer
YAHOO = {"Consumer Defensive": "Basiskonsum", "Consumer Cyclical": "Zyklischer Konsum", "Industrials": "Industrie", "Basic Materials": "Material", "Energy": "Energie", "Technology": "IT", "Healthcare": "Gesundheit", "Communication Services": "Telekom"}
UMSATZ_AB, NOTAUSGANG, AUSSTIEG, VERWAESSERT = 100e6, 5, .5, .06


# --- Rechenkern: reine Funktionen -------------------------------------------------------------------------------------

def ziehungen(pfade: int = PFADE) -> tuple[np.ndarray, np.ndarray]:
    """Normalverteilte Zufallszahlen fürs Wachstum und Laplace-verteilte für die Marge, zweite Hälfte gespiegelt. Für alle Firmen dieselben."""
    rng = np.random.default_rng(STARTWERT)
    e1, e2 = rng.standard_normal(pfade // 2), rng.laplace(size=pfade // 2)
    return np.concatenate([e1, -e1]), np.concatenate([e2, -e2])


def grundrate(umsatz: float, preise: float = PREISE_SEIT_2015) -> tuple[np.ndarray, np.ndarray]:
    """Verteilung des realen Wachstums über zehn Jahre: Anteil der Firmen unter jeder Kante, dazu die Kanten. Dazwischen gleichmäßig."""
    zeile = ANTEILE[int(np.searchsorted(GROESSEN, umsatz / 1e6 / preise, side="right"))]
    rest = max(0.0, 100 - sum(zeile))
    anteile = np.array([rest * s / sum(SCHRUMPF) for s in SCHRUMPF] + zeile)
    return np.concatenate([[0.0], np.cumsum(anteile) / anteile.sum()]), np.array([-25, -20, -15, -10, -5, *KANTEN, 50]) / 100


def auffaellig(umsatz: float, w3: float) -> float:
    """Wie weit das eigene Wachstum der letzten drei Jahre vom Üblichen der Größenklasse abweicht, in Streuungen."""
    k = int(np.searchsorted(KLASSEN, umsatz / 1e9, side="right"))
    return float(np.clip((w3 - MEDIAN3[k]) / STREUUNG3[k], -Z_MAX, Z_MAX))


def wachstum(umsatz: float, w3: float, e1: np.ndarray, rho: float = RHO, preise: float = PREISE_SEIT_2015) -> np.ndarray:
    """Wachstum pro Jahr über zehn Jahre je Pfad, mit Inflation."""
    u = ndtr(rho * auffaellig(umsatz, w3) + np.sqrt(1 - rho**2) * e1)
    return (1 + np.interp(u, *grundrate(umsatz, preise))) * (1 + INFLATION) - 1


def jahre(g: np.ndarray) -> np.ndarray:
    """Wachstum je Pfad und Jahr: im Schnitt g, gleichmäßig auf 2,5 % im zehnten Jahr."""
    t = np.arange(JAHRE)
    return np.maximum(G_MIN, g[:, None] + (g[:, None] - EWIG) * (1 - 2 * t / (JAHRE - 1)))


def schnitt(g_t: np.ndarray) -> np.ndarray:
    """Wachstum pro Jahr vom ersten zum letzten Umsatz."""
    return np.prod(1 + g_t, axis=-1) ** (1 / g_t.shape[-1]) - 1


def margen(m0: float, normal: float, gross: bool, e2: np.ndarray) -> np.ndarray:
    """Operative Marge nach Steuern je Pfad und Jahr. Ein Zug je Pfad."""
    a, q = BLEIBT[gross]
    c = a + (1 - a) * q ** np.arange(1, JAHRE + 1)
    return normal + c * (m0 - normal) + STREUT[gross] * np.sqrt(1 - c**2) * e2[:, None]


def werte(umsatz: float, g_t: np.ndarray, m_t: np.ndarray, kapitalumschlag: float, netto: float, zins: float) -> np.ndarray:
    """Wert des Eigenkapitals je Pfad: Cashflow nach Kapitalbedarf, Endwert, Notausgang nach fünf Jahren."""
    s = umsatz * np.cumprod(1 + g_t, axis=1)
    davor = np.concatenate([np.full((len(s), 1), umsatz), s[:, :-1]], axis=1)
    cf = s * m_t - np.maximum(0, s - davor) / kapitalumschlag
    ende = np.maximum(0, s[:, -1] * (1 + EWIG) * m_t[:, -1] - s[:, -1] * EWIG / kapitalumschlag) / (zins - EWIG)
    k, v = NOTAUSGANG, (1 + zins) ** -np.arange(1.0, JAHRE + 1)
    rest = (cf[:, k:] @ v[k:] + ende * v[-1]) / v[k - 1]
    rest = np.maximum(rest, AUSSTIEG * s[:, k - 1] / kapitalumschlag)
    return np.maximum(0, cf[:, :k] @ v[:k] + rest * v[k - 1] + netto)


def umschlag(umsatz: float, kapital: float) -> float:
    """Umsatz je Dollar gebundenes Kapital. Ohne gebundenes Kapital gilt die obere Grenze."""
    return float(np.clip(umsatz / kapital, .5, 2.5)) if kapital > 0 else 2.5


def zone(chance: float) -> str:
    return "guenstig" if chance >= .75 else "fair" if chance >= .5 else "ambitioniert" if chance >= .25 else "hoffnung"


def firma(x: dict, zins: float, e1: np.ndarray, e2: np.ndarray) -> dict:
    """Zone einer Firma aus den Feldern von eingaben.json. Alles im Verhältnis zum heutigen Börsenwert."""
    m0, gross = STEUER * float(np.median([*x["op_jahre"], x["op_marge"]])), x["umsatz"] >= GROSS_AB
    branche = YAHOO.get(x["branche"])
    out = {"zins": zins, "marge0": m0, "gross": gross, "branche": branche, "verwaesserung": x["aktien_wachstum"] > VERWAESSERT}
    grund = "Umsatz unter 100 Mio. Dollar" if x["umsatz"] < UMSATZ_AB else "in den letzten Jahren meist kein operativer Gewinn" if m0 <= 0 else "Branche ohne Grundrate" if branche is None else None
    if grund:
        return {"zone": None, "grund": grund} | out
    m_t = margen(m0, NORMAL[branche] if gross else KLEIN_NORMAL, gross, e2)
    ku, netto = umschlag(x["umsatz"], x["eigenkapital"] + x["schulden"] - x["cash"]), x["cash"] - x["schulden"]

    def lauf(rho: float) -> tuple[np.ndarray, np.ndarray]:
        g_t = jahre(wachstum(x["umsatz"], x["wachstum3"], e1, rho))
        return g_t, werte(x["umsatz"], g_t, m_t, ku, netto, zins) / x["boersenwert"]

    g_t, v = lauf(RHO)
    q, chance = lambda z: np.quantile(z, QUANTILE).tolist(), float((v >= 1).mean())
    return {"zone": zone(chance), "chance": chance, "wert": q(v), "rendite": ((1 + zins) * np.quantile(v, QUANTILE) ** (1 / JAHRE) - 1).tolist(), "umsatz_jahr1": np.quantile(x["umsatz"] * (1 + g_t[:, 0]), [.1, .9]).tolist(),
            "rho": {f"{r:g}": float((lauf(r)[1] >= 1).mean()) for r in BAND}, "wachstum": q(schnitt(g_t)), "marge": q(m_t[:, -1]), "kapitalumschlag": ku} | out


def zonen() -> dict:
    """Die 20 Aktien der Duelle. Rang nach der mittleren Zehn-Jahres-Rendite (Median), bei Gleichstand nach der Chance."""
    d, zug = json.loads((ROOT / "research/aktien/eingaben.json").read_text()), ziehungen()
    out = {t: firma(d["firmen"][t], RENDITE[seite], *zug) for paar in d["wahl"].values() for t, seite in zip(paar, ("gross", "klein"))}
    reihe = sorted((t for t in out if out[t]["zone"]), key=lambda t: (-out[t]["rendite"][2], -out[t]["chance"]))
    for i, t in enumerate(reihe, 1):
        out[t]["rang"] = i
    return {"stand": max(x["stand"] for x in d["firmen"].values()), "pfade": PFADE, "quantile": QUANTILE, "firmen": out}


def main() -> None:
    from .studien.werkzeug import rund

    d = zonen()
    (ROOT / "app/src/data/langfrist.json").write_text(json.dumps(rund(d), indent=1, ensure_ascii=False) + "\n")
    for t, x in sorted(d["firmen"].items(), key=lambda z: z[1].get("rang", 99)):
        print(f"{t:5} " + (f"Rang {x['rang']:2}  {x['zone']:12} {x['chance']:6.1%} (rho 0: {x['rho']['0']:.1%}, 0,45: {x['rho']['0.45']:.1%})  Wert {' / '.join(f'{w:.2f}' for w in x['wert'])}  Rendite {' / '.join(f'{w:.1%}' for w in x['rendite'])}" if x["zone"] else f"keine Zone: {x['grund']}"))


if __name__ == "__main__":
    main()
