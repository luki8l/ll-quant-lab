"""Gegenrechnung Nr. 49, letzter Teil: Verdient die gnädige Fassung auch auf reinen Zufallskursen? Und was bleibt, wenn der eine Cent über dem Hoch bezahlt wird?

Eigene Bauweise. Der Zufallskurs läuft in Dollar, nicht in Logarithmen: gleich große, trendlose Schritte. So ist er ohne Korrektur im Mittel null, für Käufe wie für Leerverkäufe.
A: Schrittweite so, dass die mittlere quadrierte Spanne jeder Minute der echten entspricht. B: dasselbe mit der über elf Minuten geglätteten Spanne, weil die Spanne einer einzelnen Minute selbst schon Zufall enthält.
Verworfen vor den echten Daten: jede Minute auf genau die echte Spanne strecken. Das ist kein fairer Zufall mehr, die Wahrheit lag im Test mit erfundenen Kursen bei -0,2 R."""
from __future__ import annotations

import os
import traceback
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from lab.studien import gegenausbruch as G
from lab.studien.endspurt import dateien

SCHRITTE, ZIEHUNGEN, STUECK = 120, 5, 40
CENT = .01


def spannenmass(n: int = SCHRITTE, wege: int = 200_000) -> float:
    """Mittlere quadrierte Spanne von n Kursen eines Wegs mit Schrittweite 1."""
    rng, s = np.random.default_rng(4949), 0.0
    for _ in range(20):
        p = np.cumsum(rng.standard_normal((wege // 20, n)), axis=1)
        s += float((np.ptp(p, axis=1) ** 2).mean())
    return s / 20


def wege(H: np.ndarray, L: np.ndarray, start: np.ndarray, mass: float, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Zwei feine Wege ab 9:35 Uhr aus denselben Würfen, Zeilen mal 385 mal SCHRITTE. Minuten ohne Handel stehen still."""
    weit = np.nan_to_num(H[:, 5:] - L[:, 5:])
    p = np.cumsum(rng.standard_normal((*weit.shape, SCHRITTE)), axis=2)
    aus = []
    da = weit > 0
    fenster = lambda y: pd.DataFrame(y).T.rolling(11, center=True, min_periods=1).sum().T.to_numpy()
    glatt = np.where(da, np.sqrt(fenster(weit**2) / np.maximum(fenster(da.astype(float)), 1)), 0)
    for mal in (weit / mass**.5, glatt / mass**.5):
        q = p * mal[:, :, None]
        ende = np.cumsum(q[:, :, -1], axis=1)
        aus.append(start[:, None, None] + np.c_[np.zeros(len(q)), ende[:, :-1]][:, :, None] + q)
    return tuple(aus)


def minutenkerzen(p: np.ndarray, echt: tuple[np.ndarray, ...]) -> list[np.ndarray]:
    """Erste fünf Minuten echt, danach die Kerzen des feinen Wegs. Wo es keine echte Kerze gibt, gibt es auch hier keine."""
    da = np.isfinite(echt[3][:, 5:])
    neu = [x.copy() for x in echt]
    for x, y in zip(neu, (p[:, :, 0], p.max(axis=2), p.min(axis=2), p[:, :, -1])):
        x[:, 5:] = np.where(da, y, np.nan)
    return neu


def feiner_weg(p: np.ndarray, s: np.ndarray, marke_h: np.ndarray, marke_l: np.ndarray, atr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Was wirklich passiert wäre: Kauf zum ersten Kurs an oder über der Marke, Verkauf zum ersten Kurs am oder hinter dem Stopp, sonst zum Schluss."""
    z = p.reshape(len(p), -1) * s[:, None]
    i = np.arange(len(p))
    drueber = z >= np.where(s > 0, marke_h, -marke_l)[:, None]
    k = np.where(drueber.any(axis=1), drueber.argmax(axis=1), -1)
    ok = (k >= 0) & (s != 0)
    ein = z[i, np.maximum(k, 0)]
    raus = (z <= (ein - .1 * atr)[:, None]) & (np.arange(z.shape[1])[None, :] > k[:, None])
    aus = np.where(raus.any(axis=1), z[i, raus.argmax(axis=1)], z[:, -1])
    return np.where(ok, np.abs(ein), np.nan), np.where(ok, np.abs(aus), np.nan)


def aktie(sym: str, d: pd.DataFrame, x: pd.DataFrame, mass: float) -> pd.DataFrame:
    """x: die Zeilen dieser Aktie unter den 20 höchsten, mit tag, atr, F, s. Gibt Ein- und Ausstieg jeder Fassung zurück."""
    k = G.kerzen(d)
    z = np.searchsorted(k["tage"], x["tag"].to_numpy().astype("datetime64[D]"))
    O, H, L, C = (k[q][z] for q in "OHLC")
    zeile, da = np.arange(len(z)), np.isfinite(C)
    h5, l5, c5 = np.nanmax(H[:, :5], axis=1), np.nanmin(L[:, :5], axis=1), C[zeile, 4 - da[:, 4::-1].argmax(axis=1)]
    atr, F, s = (x[q].to_numpy(float) for q in ("atr", "F", "s"))
    aus = {}

    def merken(vor: str, e: dict, welche=("streng", "gnaedig", "sauber")) -> None:
        for f in welche:
            aus[f"{vor}|{f}|ein"], aus[f"{vor}|{f}|aus"] = e[f"{f}_ein"], e[f"{f}_aus"]

    merken("echt_ueber", G.handel(O, H, L, C, s, h5, l5, atr))
    merken("echt_beruehrt", G.handel(O, H, L, C, s, h5, l5, atr, True))
    c = CENT / F
    merken("echt_cent", G.handel(O, H, L, C, s, h5 + c, l5 - c, atr, True, .1 * c))
    rng = np.random.default_rng([49, zlib.crc32(sym.encode())])
    teile: dict[str, list] = {}
    for a in range(0, len(z), STUECK):
        q = slice(a, a + STUECK)
        echt = tuple(m[q] for m in (O, H, L, C))
        for n in range(ZIEHUNGEN):
            for bau, p in zip("AB", wege(H[q], L[q], c5[q], mass, rng)):
                kz = minutenkerzen(p, echt)
                e = G.handel(*kz, s[q], h5[q], l5[q], atr[q], True)
                for f in G.FASSUNGEN:
                    for w in ("ein", "aus"):
                        teile.setdefault(f"{bau}{n}|{f}|{w}", []).append(e[f"{f}_{w}"])
                for w, y in zip(("ein", "aus"), feiner_weg(p, s[q], h5[q], l5[q], atr[q])):
                    teile.setdefault(f"{bau}{n}|wahr|{w}", []).append(y)
                if bau == "A" and n < 2:
                    # Derselbe Zufall auf ganze Cent gerundet: drei Arten, den Ausbruch zu buchen
                    cc = c[q][:, None]
                    rund = [np.round(m / cc) * cc for m in kz]
                    hr, lr = np.round(h5[q] / c[q]) * c[q], np.round(l5[q] / c[q]) * c[q]
                    for art, g in (("ueber", G.handel(*rund, s[q], hr, lr, atr[q])), ("beruehrt", G.handel(*rund, s[q], hr, lr, atr[q], True)), ("cent", G.handel(*rund, s[q], hr + c[q], lr - c[q], atr[q], True, .1 * c[q]))):
                        for w in ("ein", "aus"):
                            teile.setdefault(f"cent{n}_{art}|gnaedig|{w}", []).append(g[f"gnaedig_{w}"])
    return pd.DataFrame(aus | {k_: np.concatenate(v) for k_, v in teile.items()}, index=x.index)


def arbeit(auf: tuple) -> tuple[pd.DataFrame, str]:
    sym, pfad, x, mass = auf
    import warnings

    warnings.simplefilter("ignore", RuntimeWarning)
    try:
        return aktie(sym, G.laden(pfad), x, mass), ""
    except Exception as e:  # noqa: BLE001
        return pd.DataFrame(), f"{sym}: {type(e).__name__} {str(e)[:80]}"


def zeile(x: pd.DataFrame, e: pd.DataFrame, vor: str, f: str, T: int, zeiten: dict) -> dict:
    """R vor Kosten und Gesamtgewinn mit der Gebühr des Papers, dieselben Gewichte wie im Original."""
    y = x.copy()
    y["p_ein"], y["p_aus"], y["p_stopp"] = e[f"{vor}|{f}|ein"], e[f"{vor}|{f}|aus"], np.nan
    d, tr = G.depot(y, "p", 0, T, .0035)
    aus = {}
    for n, m in zeiten.items():
        k, q = G.kurz(d, tr, m), tr["R"][m[tr["t"].to_numpy()]]
        aus[n] = {"R": k["R_vor"], "R_fehler": float(q.std() / len(q)**.5), "gesamt_gebuehr": k["gesamt"], "sharpe_gebuehr": k["sharpe"], "trades": k["trades"]}
    return aus


def rechnen() -> dict:
    b, m = G.tafeln()
    T, tage = len(m["tage"]), m["tage"]
    _, oben = G.auswahl(b)
    x = b[oben & (b["s"] != 0)]
    zeiten = {"paperzeit": np.asarray(tage < "2024-01-01"), "danach": np.asarray(tage >= "2024-01-01")}
    start = int(x["t"].min())
    zeiten["paperzeit"] &= np.arange(T) >= start
    da, mass = dateien(), spannenmass()
    print("Zeilen", len(x), "Aktien", x["sym"].nunique(), "Spannenmaß", round(mass, 2), "stetig wäre", round(4 * np.log(2) * SCHRITTE, 1), flush=True)
    auf = [(s, da[s], g[["tag", "atr", "F", "s"]], mass) for s, g in x.groupby("sym")]
    teile, fehler = [], []
    with ProcessPoolExecutor(max_workers=(os.cpu_count() or 2) + 1) as p:
        for i, (e, f) in enumerate(p.map(arbeit, auf, chunksize=4)):
            teile.append(e)
            if f:
                fehler.append(f)
            if i % 400 == 0:
                print(i, "von", len(auf), flush=True)
    print("Fehler", fehler, flush=True)
    try:
        e = pd.concat([t for t in teile if len(t)]).reindex(x.index)
        e.to_parquet(G.w.ORT / "gegen49_zufall.parquet")
        return tabelle(x, e, b, T, zeiten) | {"schritte": SCHRITTE, "spannenmass": mass, "fehler_laden": fehler}
    except Exception as ex:  # noqa: BLE001
        traceback.print_exc()
        return {"fehler": f"{type(ex).__name__}: {ex}"}


def tabelle(x, e, b, T, zeiten) -> dict:
    alle = sorted({tuple(c.split("|")[:2]) for c in e.columns})
    aus: dict = {"einzeln": {f"{v}_{f}": zeile(x, e, v, f, T, zeiten) for v, f in alle}}
    # Abgleich mit dem Lauf davor: dieselben Trades
    aus["abgleich_ueber"] = {f: float(np.nanmax(np.abs(e[f"echt_ueber|{f}|aus"] / x[f"{f}_aus"] - 1))) for f in G.FASSUNGEN}
    aus["abgleich_beruehrt"] = {f: float(np.nanmax(np.abs(e[f"echt_beruehrt|{f}|aus"] / x[f"b_{f}_aus"] - 1))) for f in G.FASSUNGEN}
    mittel = {}
    for bau in "AB":
        for f in (*G.FASSUNGEN, "wahr"):
            for z in zeiten:
                q = [aus["einzeln"][f"{bau}{n}_{f}"][z] for n in range(ZIEHUNGEN)]
                r = np.array([k["R"] for k in q])
                mittel[f"{bau}_{f}_{z}"] = {"R": [round(float(k), 3) for k in r], "R_mittel": float(r.mean()), "R_fehler": float(np.mean([k["R_fehler"] for k in q]) / ZIEHUNGEN**.5), "gesamt_gebuehr": [round(k["gesamt_gebuehr"], 3) for k in q]}
    aus["mittel"] = mittel
    # Die ehrliche Variante auch mit 5 Basispunkten und t-Wert, falls sie das Urteil berühren könnte
    y = x.copy()
    for f in G.FASSUNGEN:
        y[f"{f}_ein"], y[f"{f}_aus"] = e[f"echt_cent|{f}|ein"], e[f"echt_cent|{f}|aus"]
    aus["echt_cent_kosten"] = {f"{f}_{bp}": {z: {k: v for k, v in G.kurz(*G.depot(y, f, bp, T), ma).items() if k in ("tag_bp", "t", "gesamt", "R_nach")} for z, ma in zeiten.items()} for f in G.FASSUNGEN for bp in (0, 5)}
    return aus
