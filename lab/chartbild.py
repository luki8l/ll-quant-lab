"""Chartbild 1.0: Kurse als kleine Schwarz-Weiß-Bilder und das Bildnetz aus Jiang, Kelly, Xiu (2023). Regeln: REGELN.md, Nr. 18.

Reiner Rechenkern ohne Netz-Zugriff. torch wird nur für Training und Vorhersage gebraucht und erst dort geladen.
Ein Bild zeigt fünf Handelstage: 32 Zeilen, 15 Spalten. Drei Spalten je Tag: Eröffnung, Spanne von Tief bis Hoch, Schluss. Dazu der Fünf-Tage-Schnitt als Linie, unten der Umsatz.
"""
from __future__ import annotations

import numpy as np

TAGE, HOEHE, BREITE = 5, 32, 15
PREIS, UMSATZ = 25, 6  # Zeilen oben für den Kurs, dann eine leere Zeile, unten der Umsatz
RUNDE, PRUEFUNG, GEDULD, HOECHSTENS, STAPEL, LERNRATE = 100_000, 40_000, 3, 16, 128, 1e-4


def bilder(o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray, m: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Je Zeile ein Fall, je Spalte ein Tag. m: Fünf-Tage-Schnitt, v: Umsatz. Zurück: Fälle x 32 x 15, null oder eins, Zeile null ist oben."""
    unten, oben = l.min(1, keepdims=True), h.max(1, keepdims=True)
    stufe = lambda x: (x - unten) / (oben - unten) * (PREIS - 1)  # null ganz unten
    zeile = np.arange(PREIS)[None, :, None]  # Höhe über dem unteren Rand
    preis = np.zeros((len(o), PREIS, BREITE), np.uint8)
    a, b = (np.rint(stufe(x))[:, None, :] for x in (l, h))
    preis[:, :, 1::3] = (zeile >= a) & (zeile <= b)
    for spalte, x in ((0, o), (2, c)):
        preis[:, :, spalte::3] = zeile == np.rint(stufe(x))[:, None, :]
    s = stufe(m)
    linie = np.full((len(o), BREITE), np.nan)
    linie[:, 1::3] = s
    for t in range(TAGE - 1):
        linie[:, 3 * t + 2], linie[:, 3 * t + 3] = s[:, t] + (s[:, t + 1] - s[:, t]) / 3, s[:, t] + 2 * (s[:, t + 1] - s[:, t]) / 3
    with np.errstate(invalid="ignore"):
        preis |= (zeile == np.rint(linie)[:, None, :]).astype(np.uint8)  # außerhalb des Bildes wird nichts gemalt
        hoch = np.nan_to_num(np.rint(v / np.maximum(v.max(1, keepdims=True), 1e-12) * UMSATZ))
    aus = np.zeros((len(o), HOEHE, BREITE), np.uint8)
    aus[:, :PREIS] = preis[:, ::-1]
    aus[:, PREIS + 1:, 1::3] = np.arange(UMSATZ, 0, -1)[None, :, None] <= hoch[:, None, :]
    return aus


def zahlen(o: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray, m: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Dieselben Angaben als 30 Zahlen statt als Bild, genauso skaliert."""
    unten, oben = l.min(1, keepdims=True), h.max(1, keepdims=True)
    return np.column_stack([(x - unten) / (oben - unten) for x in (o, h, l, c, m)] + [v / np.maximum(v.max(1, keepdims=True), 1e-12)])


def netz(seed: int):
    """Zwei Bausteine mit 64 und 128 Filtern (5 x 3), je mit Batch-Norm, Leaky ReLU und 2 x 1 Max-Pooling, dann 15.360 Verbindungen auf zwei Ausgänge. 155.138 Gewichte wie im Paper."""
    import torch
    from torch import nn

    torch.manual_seed(seed)
    teile, ein, hoehe = [], 1, HOEHE
    for aus in (64, 128):
        teile += [nn.Conv2d(ein, aus, (5, 3), padding=(2, 1)), nn.BatchNorm2d(aus), nn.LeakyReLU(.01), nn.MaxPool2d((2, 1))]
        ein, hoehe = aus, hoehe // 2
    n = nn.Sequential(*teile, nn.Flatten(), nn.Dropout(.5), nn.Linear(ein * hoehe * BREITE, 2))
    for x in n:
        if isinstance(x, (nn.Conv2d, nn.Linear)):
            nn.init.xavier_uniform_(x.weight)
            nn.init.zeros_(x.bias)
    return n.to(memory_format=torch.channels_last)


def _eingabe(x: np.ndarray, mitte: float, streuung: float):
    import torch

    return ((torch.from_numpy(x).float() - mitte) / streuung)[:, None].to(memory_format=torch.channels_last)


def vorhersagen(n, x: np.ndarray, mitte: float, streuung: float, stapel: int = 2048) -> np.ndarray:
    """Wahrscheinlichkeit für steigende Kurse."""
    import torch

    n.eval()
    with torch.no_grad():
        return np.concatenate([torch.softmax(n(_eingabe(x[i:i + stapel], mitte, streuung)), 1)[:, 1].numpy() for i in range(0, len(x), stapel)]) if len(x) else np.zeros(0, np.float32)


def verlust(p: np.ndarray, y: np.ndarray) -> float:
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return float(-np.mean(np.where(y, np.log(p), np.log(1 - p))))


def trainieren(x: np.ndarray, y: np.ndarray, xp: np.ndarray, yp: np.ndarray, seed: int, lernrate: float = LERNRATE, runde: int = RUNDE, hoechstens: int = HOECHSTENS, geduld: int = GEDULD, leise: bool = False):
    """Lernt in Runden. Nach jeder Runde wird auf den Prüfbildern gemessen, behalten wird der beste Stand."""
    import copy
    import torch
    from torch.nn.functional import cross_entropy

    rng, n = np.random.default_rng(seed), netz(seed)
    mitte, streuung = float(x.mean()), float(x.std())
    opt = torch.optim.Adam(n.parameters(), lr=lernrate)
    jung, alt = np.flatnonzero(y), np.flatnonzero(~y)  # je Runde gleich viele steigende und fallende
    bester, stand, verlauf, schlecht = np.inf, None, [], 0
    for r in range(hoechstens):
        wahl = np.concatenate([rng.choice(g, runde // 2, replace=runde // 2 > len(g)) for g in (jung, alt)])
        rng.shuffle(wahl)
        n.train()
        for i in range(0, len(wahl) - STAPEL + 1, STAPEL):
            b = wahl[i:i + STAPEL]
            opt.zero_grad()
            cross_entropy(n(_eingabe(x[b], mitte, streuung)), torch.from_numpy(y[b].astype(np.int64))).backward()
            opt.step()
        p = vorhersagen(n, xp, mitte, streuung)
        v = verlust(p, yp)
        verlauf.append({"verlust": v, "treffer": float(((p > .5) == yp).mean())})
        if not leise:
            print(f"Netz {seed}, Runde {r + 1}: Verlust {v:.5f}, Treffer {verlauf[-1]['treffer']:.4f}", flush=True)
        if v < bester:
            bester, stand, schlecht = v, copy.deepcopy(n.state_dict()), 0
        else:
            schlecht += 1
            if schlecht >= geduld:
                break
    n.load_state_dict(stand)
    return n, {"mitte": mitte, "streuung": streuung, "verlauf": verlauf}
