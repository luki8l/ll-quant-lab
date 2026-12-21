"""Nr. 39 Quartals-Saison: Welchen Monat im Quartal sollte man Aktien halten? Regeln in REGELN.md, Nr. 39.

Vojtko und Dujava (2026, Quantpedia), dahinter Guo und Wachter (2026, NBER), Gegenstimme Sullivan, Timmermann und White (1998).
Daten: Monatsrenditen von SPY (Yahoo, bereinigt), davor der Markt von Ken French. Im Ergebnis nur Kennzahlen."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import french, yahoo

KOSTEN = 0.0002  # pro Weg
SPY_START = pd.Timestamp("1993-02-28")
FRAGE1_VON, FRAGE1_BIS = pd.Timestamp("1926-10-31"), pd.Timestamp("1993-01-31")
MELDEDATEN = pd.Timestamp("1971-01-01")
PAPER_ENDE = pd.Timestamp("2026-10-31")
# Einzelregeln: (Monat im Quartal, der zurückgeblickt wird, Abstand in Monaten, Vorzeichen). Abstand 3 beim ersten Monat heißt:
# derselbe Monat im Vorquartal. E4/E5 und F4/F5 lesen den ersten und zweiten Monat dieses Quartals.
REGELN_EINZELN = {
    **{f"A{j}": (1, 4 - j, +1) for j in (1, 2, 3)}, **{f"B{j}": (1, 4 - j, -1) for j in (1, 2, 3)},
    **{f"C{j}": (2, 5 - j, +1) for j in (1, 2, 3)}, "C4": (2, 1, +1), **{f"D{j}": (2, 5 - j, -1) for j in (1, 2, 3)}, "D4": (2, 1, -1),
    **{f"E{j}": (3, 6 - j, +1) for j in (1, 2, 3)}, "E4": (3, 2, +1), "E5": (3, 1, +1),
    **{f"F{j}": (3, 6 - j, -1) for j in (1, 2, 3)}, "F4": (3, 2, -1), "F5": (3, 1, -1),
}


def stelle(idx: pd.DatetimeIndex) -> np.ndarray:
    """1, 2 oder 3: Monat im Quartal."""
    return (idx.month - 1) % 3 + 1


def einzel(signal: pd.Series, monat: int, abstand: int, vorzeichen: int) -> pd.Series:
    """1, wenn im gegebenen Monat im Quartal gehalten wird, sonst 0. Null oder fehlend löst nichts aus."""
    s = signal.shift(abstand)
    ok = (s > 0) if vorzeichen > 0 else (s < 0)
    return ((stelle(signal.index) == monat) & ok.fillna(False)).astype(float)


def mischung(signal: pd.Series, nr: int) -> pd.Series:
    st = stelle(signal.index)
    m1 = pd.Series(1.0, index=signal.index).where(st == 1, 0.0) if nr in (2, 4) else einzel(signal, 1, 3, +1)
    m2 = einzel(signal, 2, 1, +1)
    dez = ((signal.index.month == 12) & (signal.shift(1) > 0).fillna(False)).astype(float) if nr in (3, 4) else 0.0
    return m1 + m2 + dez


def alle_regeln(signal: pd.Series) -> dict[str, pd.Series]:
    out = {f"mischung{n}": mischung(signal, n) for n in (1, 2, 3, 4)}
    out.update({n: einzel(signal, *p) for n, p in REGELN_EINZELN.items()})
    return out


def depot(drin: pd.Series, r: pd.Series, rf: pd.Series, kosten: float) -> pd.Series:
    wechsel = drin.diff().abs().fillna(drin.abs())
    return drin * r + (1 - drin) * rf - kosten * wechsel


def nw_regression(y: np.ndarray, x: np.ndarray, lags: int = 6) -> tuple[np.ndarray, np.ndarray]:
    """Kleinste Quadrate mit Achsenabschnitt, Standardfehler nach Newey-West. Gibt Koeffizienten und t-Werte zurück."""
    X = np.column_stack([np.ones_like(x), x])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    u = y - X @ b
    g = X * u[:, None]
    S = g.T @ g
    for k in range(1, lags + 1):
        G = g[k:].T @ g[:-k]
        S += (1 - k / (lags + 1)) * (G + G.T)
    XX = np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(XX @ S @ XX))
    return b, b / se


def werte(d: pd.Series, r: pd.Series, rf: pd.Series, drin: pd.Series | None = None) -> dict:
    d, r, rf = d.dropna(), r.reindex(d.dropna().index), rf.reindex(d.dropna().index)
    if len(d) < 24:
        return {"monate": int(len(d))}
    e, m = (d - rf).to_numpy(), (r - rf).to_numpy()
    b, t = nw_regression(e, m)
    wert = (1 + d).cumprod()
    out = {"monate": int(len(d)), "rendite": float(wert.iloc[-1] ** (12 / len(d)) - 1), "schwankung": float(d.std(ddof=1) * np.sqrt(12)),
           "sharpe": float(e.mean() / e.std(ddof=1) * np.sqrt(12)), "max_verlust": float((wert / wert.cummax() - 1).min()),
           "alpha_jahr": float(b[0] * 12), "t": float(t[0]), "beta": float(b[1])}
    if drin is not None:
        out["im_markt"] = float(drin.reindex(d.index).mean())
    return out


def guo_wachter(r: pd.Series, rf: pd.Series) -> dict:
    """Zweiter Monat auf ersten Monat desselben Quartals, und erster Monat des nächsten Quartals auf zweiten Monat. Über Zins."""
    e = (r - rf).dropna()
    st = stelle(e.index)
    m1, m2 = e[st == 1], e[st == 2]
    paar1 = pd.DataFrame({"x": m1.to_numpy()}, index=m1.index + pd.offsets.MonthEnd(1)).join(m2.rename("y"), how="inner")
    paar2 = pd.DataFrame({"x": m2.to_numpy()}, index=m2.index + pd.offsets.MonthEnd(2)).join(m1.rename("y"), how="inner")
    aus = {}
    for n, p in (("fortsetzung", paar1), ("umkehr", paar2)):
        if len(p) < 12:
            aus[n] = {"n": int(len(p))}
            continue
        b, t = nw_regression(p["y"].to_numpy(), p["x"].to_numpy())
        aus[n] = {"steigung": float(b[1]), "t": float(t[1]), "n": int(len(p))}
    return aus


def bericht(signal: pd.Series, r: pd.Series, rf: pd.Series, von, bis, kosten: float) -> dict:
    regeln = alle_regeln(signal)
    sl = slice(von, bis)
    out = {"von": str(r.loc[sl].index[0].date())[:7], "bis": str(r.loc[sl].index[-1].date())[:7], "markt": werte(r.loc[sl], r, rf)}
    for n, drin in regeln.items():
        d = depot(drin, r, rf, kosten).loc[sl]
        out[n] = werte(d, r, rf, drin)
    return out


def spy_monate() -> pd.Series:
    c = yahoo("SPY")["Close"]
    letzter = c.index[-1]
    m = c.resample("ME").last()
    if letzter < letzter + pd.offsets.BMonthEnd(0):  # angefangener Monat am Ende fällt weg
        m = m.iloc[:-1]
    return m.pct_change(fill_method=None).dropna()


def french_monate() -> tuple[pd.Series, pd.Series]:
    f = next(iter(french("F-F_Research_Data_Factors_CSV.zip").values())) / 100
    return (f["Mkt-RF"] + f["RF"]).dropna(), f["RF"].dropna()


def rechnen() -> dict:
    fm, rf = french_monate()
    spy = spy_monate()
    rf_ende = rf.index[-1]
    # Signale aus SPY, wo es SPY gibt, davor aus dem Markt von French
    sig_spy = pd.concat([fm[fm.index < spy.index[0]], spy]).sort_index()
    spy_r = sig_spy.copy()
    k = {
        "french_vor_spy": bericht(fm, fm, rf, FRAGE1_VON, FRAGE1_BIS, 0.0),
        "french_vor_1971": bericht(fm, fm, rf, FRAGE1_VON, MELDEDATEN - pd.Timedelta(days=1), 0.0),
        "french_1971_1993": bericht(fm, fm, rf, MELDEDATEN, FRAGE1_BIS, 0.0),
        "spy_mit_kosten": bericht(sig_spy, spy_r, rf, SPY_START, rf_ende, KOSTEN),
        "spy_ohne_kosten": bericht(sig_spy, spy_r, rf, SPY_START, rf_ende, 0.0),
        "spy_bis_paper_cash_null": bericht(sig_spy, spy_r, rf * 0, SPY_START, min(PAPER_ENDE, rf_ende), 0.0),
        "french_spy_zeit": bericht(fm, fm, rf, SPY_START, rf_ende, 0.0),
    }
    gw = {"french_vor_spy": guo_wachter(fm.loc[:FRAGE1_BIS], rf), "spy": guo_wachter(spy.loc[SPY_START:rf_ende], rf),
          "french_alles": guo_wachter(fm, rf)}
    a1, a2 = k["french_vor_spy"]["mischung1"], k["spy_mit_kosten"]["mischung1"]
    f1 = bool(a1["alpha_jahr"] > 0 and a1["t"] >= 2)
    f2 = bool(a2["alpha_jahr"] > 0 and a2["t"] >= 2)
    urteil = "haelt" if f1 and f2 else ("teils" if f1 or f2 else "kippt")
    regeln = alle_regeln(sig_spy)
    danach = {}
    for mo in spy.index[spy.index > PAPER_ENDE]:
        danach[str(mo.date())[:7]] = {"spy": float(spy[mo]), **{f"mischung{n}": float(regeln[f"mischung{n}"].get(mo, np.nan)) for n in (1, 2, 3, 4)}}
    naechster = spy.index[-1] + pd.offsets.MonthEnd(1)
    erweitert = pd.concat([sig_spy, pd.Series([np.nan], index=[naechster])])
    plan = {f"mischung{n}": float(mischung(erweitert, n).iloc[-1]) for n in (1, 2, 3, 4)}
    return {
        "urteil": urteil, "von": k["french_vor_spy"]["von"], "bis": k["spy_mit_kosten"]["bis"],
        "kriterien": [
            {"text": "Mischung 1 auf dem Markt von French, Oktober 1926 bis Januar 1993, ohne Kosten: Alpha über null, t ≥ 2", "wert": a1["t"], "grenze": 2.0, "erfuellt": f1},
            {"text": "Mischung 1 auf SPY ab Februar 1993, 2 Basispunkte pro Weg: Alpha über null, t ≥ 2", "wert": a2["t"], "grenze": 2.0, "erfuellt": f2},
        ],
        "kennzahlen": {**k, "guo_wachter": gw, "nach_paper": danach, "naechster_monat": {"monat": str(naechster.date())[:7], **plan},
                       "kosten_bp": KOSTEN * 1e4, "zins_bis": str(rf_ende.date())[:7],
                       "paper": {"mischung1": .62, "mischung2": .67, "mischung3": .63, "mischung4": .68, "spy": .61, "A1_cash_null": .58, "C4_cash_null": .46, "spy_cash_null": .77}},
        "bild": {"sharpe_vor": {n: k["french_vor_spy"][n].get("sharpe") for n in ("markt", "mischung1", "mischung2", "mischung3", "mischung4")},
                 "sharpe_spy": {n: k["spy_mit_kosten"][n].get("sharpe") for n in ("markt", "mischung1", "mischung2", "mischung3", "mischung4")}},
        "hinweise": ["Nur Kennzahlen, keine Kurse oder Reihen.", "Signale aus SPY, wo es SPY gibt; für die ersten Monate 1993 aus dem Markt von French.",
                     "Der Markt von French umfasst alle US-Aktien, nicht nur den S&P 500."],
    }
