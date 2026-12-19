"""Studie 11: Lohnt es sich, auf einen Rücksetzer zu warten? Cao, Chong, Villalon, AQR (2025), Hold the Dip."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..data import COUNTRIES, NAMES
from .werkzeug import BP, geldmarkt, yahoo

TIEFE = [.05, .10, .15, .20]
RUECK = [5, 10, 15, 21, 63, 126, 252]
DAUER = [21, 42, 63, 126, 252, 756, 1260]
KOSTEN, START = 10 * BP, 252  # START: der 253. Handelstag, ab hier zählen Signale und Vergleich
NIE = -10**9


def signale(k: np.ndarray, tiefe: float, rueck: int) -> np.ndarray:
    """P(t) / P(t-L) - 1 <= -X, frühestens am 253. Handelstag."""
    s = np.zeros(len(k), bool)
    s[rueck:] = k[rueck:] / k[:-rueck] - 1 <= -tiefe
    s[:START] = False
    return s


def lage(s: np.ndarray, dauer: int) -> np.ndarray:
    """Investiert nach dem Schluss von Tag t? Kauf am Schluss nach dem Signal, dann dauer Tage. Jedes neue Signal startet die Uhr neu."""
    i = np.arange(len(s))
    letztes = np.r_[NIE, np.maximum.accumulate(np.where(s, i, NIE))[:-1]]
    return i - letztes <= dauer


def warten(drin: np.ndarray, r: np.ndarray, c: np.ndarray, kosten: float = KOSTEN) -> np.ndarray:
    """Tagesrenditen ab dem Tag nach START: im Markt oder in T-Bills, jeder Wechsel kostet."""
    vor, nach = drin[START:-1], drin[START + 1:]
    return (1 + np.where(vor, r[START + 1:], c[START + 1:])) * (1 - kosten * (vor != nach)) - 1


def halten(r: np.ndarray, kosten: float = KOSTEN) -> np.ndarray:
    x = r[START + 1:].copy()
    x[0] = (1 + x[0]) * (1 - kosten) - 1
    return x


def sharpe(x: np.ndarray, c: np.ndarray, monat: np.ndarray) -> np.ndarray:
    """Sharpe Ratio aus Monatsrenditen wie in werkzeug.kennzahlen, für viele Spalten zugleich. monat: Anfangszeile je Monat."""
    mon = lambda z: np.expm1(np.add.reduceat(np.log1p(z), monat, axis=0))
    e = mon(x) - mon(c)[:, None]
    s = e.std(axis=0, ddof=1)
    return np.where(s > 1e-12, e.mean(axis=0) / np.where(s > 1e-12, s, 1) * 12**.5, np.nan)


def markt(k: pd.Series, cash: pd.Series, kosten: float = KOSTEN) -> dict:
    """Alle 196 Varianten gegen Halten. Tabellen: Tiefe x Rückblick x Haltedauer, leer ohne Signal."""
    p, c = k.to_numpy(), cash.to_numpy()
    r = np.r_[0, p[1:] / p[:-1] - 1]
    m = k.index[START + 1:].to_period("M")
    monat = np.r_[0, np.flatnonzero(m[1:] != m[:-1]) + 1]
    form = (len(TIEFE), len(RUECK), len(DAUER))
    reihen, anteil = [halten(r, kosten)], np.full(form, np.nan)
    for a, x in enumerate(TIEFE):
        for b, l in enumerate(RUECK):
            s = signale(p, x, l)
            for d, h in enumerate(DAUER):
                drin = lage(s, h)
                anteil[a, b, d] = drin[START:-1].mean()
                reihen.append(warten(drin, r, c, kosten))
    sr = sharpe(np.column_stack(reihen), c[START + 1:], monat)
    v = np.where(anteil > 0, sr[1:].reshape(form), np.nan)
    return {"halten": float(sr[0]), "diff": v - sr[0], "anteil": np.where(anteil > 0, anteil, np.nan), "von": str(k.index[START].date()), "bis": str(k.index[-1].date())}


def kurz(m: dict) -> dict:
    """Median, Mittel und Anteil schlechterer Varianten. zufall: was bei gleich viel Zeit im Markt ohne jedes Gespür zu erwarten wäre."""
    d, a = m["diff"][~np.isnan(m["diff"])], m["anteil"][~np.isnan(m["diff"])]
    return {"median": float(np.median(d)), "mittel": float(d.mean()), "schlechter": float((d < 0).mean()), "sharpe_halten": m["halten"], "varianten": len(d), "zeit_im_markt": float(np.median(a)),
            "zufall": float(np.median((np.sqrt(a) - 1) * m["halten"])), "von": m["von"], "bis": m["bis"]}


def urteil(laender: int) -> str:
    return "haelt" if laender >= 12 else "teils" if laender >= 9 else "kippt"


def beispiel(k: pd.Series, cash: pd.Series) -> dict:
    """SPY: nach minus 10 % in 21 Tagen kaufen, ein Jahr halten. Endwert von 1 Dollar gegen Halten."""
    p, c = k.to_numpy(), cash.to_numpy()
    r = np.r_[0, p[1:] / p[:-1] - 1]
    drin = lage(signale(p, .10, 21), 252)
    jahre = (k.index[-1] - k.index[START]).days / 365.25
    w, h = float((1 + warten(drin, r, c)).prod()), float((1 + halten(r)).prod())
    return {"von": str(k.index[START].date()), "bis": str(k.index[-1].date()), "warten": w, "halten": h, "warten_pa": w ** (1 / jahre) - 1, "halten_pa": h ** (1 / jahre) - 1,
            "zeit_im_markt": float(drin[START:-1].mean()), "kaeufe": int((drin[START + 1:] & ~drin[START:-1]).sum())}


def rechnen() -> dict:
    kurse = {t: yahoo(t)["Close"]["1996":] for t in COUNTRIES}
    cash = {t: geldmarkt(k.index) for t, k in kurse.items()}
    m = {t: markt(k, cash[t]) for t, k in kurse.items()}
    land = {t: {"name": NAMES[t]} | kurz(x) for t, x in m.items()}
    unter = sum(v["median"] < 0 for v in land.values())
    alle = np.stack([x["diff"] for x in m.values()])  # Land x Tiefe x Rückblick x Haltedauer
    mittel = lambda achsen: np.nansum(alle, axis=achsen) / np.maximum((~np.isnan(alle)).sum(axis=achsen), 1)
    gitter, dauer = np.where(np.isnan(alle).all(axis=(0, 3)), np.nan, mittel((0, 3))), mittel((0, 1, 2))

    spy = yahoo("SPY")["Close"]
    geld = geldmarkt(spy.index)
    bis = spy[:"2025-09-30"]
    aqr = kurz(markt(bis, geld[:"2025-09-30"], 0))
    mon = pd.DataFrame({t: k.groupby(k.index.to_period("M")).last().pct_change() for t, k in kurse.items()}).corr().to_numpy()
    hinweise = [f"Die Länder-ETFs laufen stark zusammen (mittlere Korrelation der Monatsrenditen {mon[np.triu_indices(len(mon), 1)].mean():.2f}). {len(land)} Länder sind keine {len(land)} unabhängigen Belege.".replace("0.", "0,"),
                "Ohne Gespür verliert Warten schon dadurch, dass man seltener im Markt ist: Bei zufälligen Einstiegen wäre die Sharpe Ratio etwa Wurzel aus der Zeit im Markt mal Halten (Spalte zufall)."]
    for t, k in kurse.items():
        r, luecke = k.pct_change().abs(), int(pd.Series(k.index).diff().dt.days.max())
        if r.max() > .2 or luecke > 7:
            n = int((r > .2).sum())
            hinweise.append(f"{t}: {n} {'Tag' if n == 1 else 'Tage'} mit mehr als 20 % Bewegung (größte {r.max() * 100:.0f} % am {r.idxmax():%d.%m.%Y}), längste Lücke {luecke} Kalendertage.")
        if land[t]["varianten"] < 196:
            hinweise.append(f"{t}: {196 - land[t]['varianten']} Varianten ohne Signal.")
    return {
        "urteil": urteil(unter), "von": min(v["von"] for v in land.values()), "bis": max(v["bis"] for v in land.values()),
        "kriterien": [{"text": "Länder, in denen die mittlere Variante (Median) eine schlechtere Sharpe Ratio hat als Halten. Hält ab 12 von 17", "wert": unter, "grenze": 12, "erfuellt": unter >= 12},
                      {"text": "Dieselbe Zahl. Teils ab 9 von 17", "wert": unter, "grenze": 9, "erfuellt": unter >= 9}],
        "kennzahlen": {"laender_unter_null": unter, "laender": len(land), "median_der_laender": float(np.median([v["median"] for v in land.values()])), "mittel_aller_varianten": float(np.nanmean(alle)),
                       "besser_als_zufall": sum(v["median"] > v["zufall"] for v in land.values()), "je_haltedauer": {str(h): float(x) for h, x in zip(DAUER, dauer)},
                       "paper": {"spy_ohne_kosten": aqr, "aqr_mittel_seit_1989": -.27}},
        "bild": {"laender": land, "gitter": {"tiefe": TIEFE, "rueckblick": RUECK, "werte": gitter.tolist()}, "beispiel": beispiel(spy, geld)},
        "hinweise": hinweise,
    }
