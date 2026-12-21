"""Gegenprüfung zu Nr. 39 (quartal): Monat im Quartal, eigene Rechnung nur nach REGELN.md, ohne den Code der Studie."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import werkzeug as w

KOSTEN = 2e-4  # pro Weg, bei jedem Wechsel zwischen Markt und Cash
LAGS = 6
START1, ENDE1 = pd.Period("1926-10", "M"), pd.Period("1993-01", "M")
START2 = pd.Period("1993-02", "M")
PAPIER_ENDE = pd.Period("2026-10", "M")
TEILUNG = pd.Period("1970-12", "M")  # vor 1971 / 1971 bis 1992

# Name -> (Zielmonat im Quartal, Quelle "vor" = Vorquartal oder "dies" = dieses Quartal, Monat k, Vorzeichen)
REGELN: dict[str, tuple[int, str, int, int]] = {}
for _vz, _plus, _minus in ((1, "ACE", ""), (-1, "BDF", "")):
    for _ziel, _b in zip((1, 2, 3), _plus):
        for _k in (1, 2, 3):
            REGELN[f"{_b}{_k}"] = (_ziel, "vor", _k, _vz)
        for _i, _k in enumerate(range(1, _ziel), start=4):
            REGELN[f"{_b}{_i}"] = (_ziel, "dies", _k, _vz)
MISCHUNGEN = ["M1", "M2", "M3", "M4"]


def monatsrenditen(close: pd.Series, heute: pd.Timestamp) -> pd.Series:
    """Rendite von Monatsende zu Monatsende (letzter Handelstag). Liegt der letzte Kurs im laufenden Monat, fällt dieser Monat weg."""
    m = close.groupby(close.index.to_period("M")).last()
    if m.index[-1] == heute.to_period("M"):
        m = m.iloc[:-1]
    return m.pct_change().dropna()


def tabelle(r: pd.Series) -> pd.DataFrame:
    """Quartal x Monat im Quartal (1, 2, 3), lückenlos über alle Quartale."""
    p = r.index
    t = pd.DataFrame({"q": p.asfreq("Q"), "j": (p.month - 1) % 3 + 1, "r": r.to_numpy()}).pivot(index="q", columns="j", values="r")
    return t.reindex(pd.period_range(t.index.min(), t.index.max(), freq="Q")).reindex(columns=[1, 2, 3])


def lagen(sig: pd.Series) -> pd.DataFrame:
    """Position je Regel und Monat (1 Markt, 0 Cash). Nur Monate vor dem Zielmonat zählen; null oder fehlend heißt Cash."""
    p = sig.index
    q, j = p.asfreq("Q"), np.asarray((p.month - 1) % 3 + 1)
    tab = tabelle(sig)
    out = {}
    for name, (ziel, wo, k, vz) in REGELN.items():
        assert wo == "vor" or k < ziel
        x = tab[k].reindex(q - 1 if wo == "vor" else q).to_numpy()
        out[name] = ((np.nan_to_num(x * vz, nan=0.0) > 0) & (j == ziel)).astype(float)
    d = pd.DataFrame(out, index=p)
    dez = d["E5"] * (np.asarray(p.month) == 12)  # Dezember, wenn November im Plus war
    d["M1"] = d["A1"] + d["C4"]
    d["M2"] = (j == 1).astype(float) + d["C4"]
    d["M3"] = d["M1"] + dez
    d["M4"] = d["M2"] + dez
    assert d.to_numpy().max() <= 1
    return d


def depot(r: np.ndarray, rf: np.ndarray, pos: np.ndarray, kosten: float) -> np.ndarray:
    """Monatsrendite: Markt oder Zins. Ein Wechsel am Schluss des Vormonats kostet im neuen Monat. Vor dem ersten Monat liegt alles in Cash."""
    wechsel = np.abs(np.diff(np.r_[0.0, pos]))
    return (1 + pos * r + (1 - pos) * rf) * (1 - kosten * wechsel) - 1


def regression(y: np.ndarray, x: np.ndarray | None, lags: int = LAGS) -> dict:
    """OLS mit Achsenabschnitt, t-Werte mit Newey-West (Bartlett, ohne Kleinstichproben-Korrektur) und klassisch."""
    X = np.ones((len(y), 1)) if x is None else np.column_stack([np.ones(len(y)), x])
    xx = np.linalg.inv(X.T @ X)
    b = xx @ X.T @ y
    e = y - X @ b
    g = X * e[:, None]
    s = g.T @ g
    for l in range(1, lags + 1):
        h = g[l:].T @ g[:-l]
        s += (1 - l / (lags + 1)) * (h + h.T)
    nw = np.sqrt(np.diag(xx @ s @ xx))
    ols = np.sqrt(np.diag(xx) * (e @ e) / (len(y) - X.shape[1]))
    return {"b": b, "t": b / nw, "t_ols": b / ols, "n": len(y)}


def werte(r: np.ndarray, rf: np.ndarray, m: np.ndarray, pos: np.ndarray) -> dict:
    """Kennzahlen eines Depots gegen den Markt m im selben Fenster."""
    ex = r - rf
    nav = np.r_[1.0, np.cumprod(1 + r)]
    g = regression(ex, m - rf) if not np.array_equal(r, m) else {"b": [0.0, 1.0], "t": [np.nan], "t_ols": [np.nan]}  # Markt gegen sich selbst
    return {"rendite": nav[-1] ** (12 / len(r)) - 1, "schwankung": r.std(ddof=1) * 12**.5, "sharpe": ex.mean() / ex.std(ddof=1) * 12**.5,
            "verlust": (nav / np.maximum.accumulate(nav) - 1).min(), "im_markt": pos.mean(), "alpha": 12 * g["b"][0], "beta": g["b"][1],
            "t": g["t"][0], "t_ols": g["t_ols"][0], "monate": len(r)}


def fenster(r: pd.Series, sig: pd.Series, rf: pd.Series, von: pd.Period, bis: pd.Period, kosten: float, namen: list[str] | None = None) -> dict:
    """Alle Regeln und Mischungen in einem Fenster; der Markt ist r selbst."""
    lg = lagen(sig)
    i = pd.period_range(von, bis, freq="M")
    x, z, lg = r.reindex(i).to_numpy(), rf.reindex(i).to_numpy(), lg.reindex(i)
    assert not np.isnan(x).any() and not np.isnan(z).any() and not lg.isna().any().any(), f"Lücke in {von}..{bis}"
    out = {"markt": werte(x, z, x, np.ones(len(x)))}
    for n in namen or MISCHUNGEN + list(REGELN):
        p = lg[n].to_numpy()
        out[n] = werte(depot(x, z, p, kosten), z, x, p)
    return out


def guo_wachter(ex: pd.Series) -> dict:
    """Fortsetzung: Monat 2 auf Monat 1 desselben Quartals. Umkehr: Monat 1 des nächsten Quartals auf Monat 2."""
    t = tabelle(ex)
    out = {}
    for name, x, y in (("fortsetzung", t[1], t[2]), ("umkehr", t[2], t[1].shift(-1))):
        d = pd.DataFrame({"x": x, "y": y}).dropna()
        g = regression(d["y"].to_numpy(), d["x"].to_numpy())
        out[name] = {"steigung": g["b"][1], "t": g["t"][1], "t_ols": g["t_ols"][1], "quartale": g["n"]}
    return out


def ab(s: pd.Series, von: pd.Period, bis: pd.Period) -> pd.Series:
    return s[(s.index >= von) & (s.index <= bis)]


def urteil(f1: bool, f2: bool) -> str:
    return "haelt" if f1 and f2 else "teils" if f1 or f2 else "kippt"


def pruefen(name: str, s: pd.Series) -> str:
    i = s.index
    voll = pd.period_range(i.min(), i.max(), freq="M")
    assert i.is_unique and i.is_monotonic_increasing, name
    return f"{name}: {i.min()} bis {i.max()}, {len(s)} Monate, {len(voll) - len(s)} fehlen."


def rechnen() -> dict:
    ff = next(d for d in w.french("F-F_Research_Data_Factors_CSV.zip").values() if isinstance(d.index, pd.DatetimeIndex))
    ff = ff.dropna(subset=["Mkt-RF", "RF"])
    ff.index = ff.index.to_period("M")
    markt, rf = (ff["Mkt-RF"] + ff["RF"]) / 100, ff["RF"] / 100
    spy = monatsrenditen(w.yahoo("SPY")["Close"], pd.Timestamp.now("UTC").tz_localize(None))
    spy = spy[spy.index >= START2]
    ende = min(rf.index.max(), spy.index.max())
    sig = pd.concat([markt[markt.index < START2], spy])  # Signale vor SPY aus dem Markt von French
    hinweise = [pruefen("Markt French", markt), pruefen("SPY", spy), pruefen("Signalreihe", sig)]
    ueber = pd.concat([spy, ab(markt, START2, ende)], axis=1, keys=["s", "m"]).dropna()
    hinweise.append(f"SPY gegen Markt French {START2}..{ende}: Korrelation {ueber.s.corr(ueber.m):.4f}, "
                    f"Mittel SPY minus Markt {12 * (ueber.s - ueber.m).mean():+.4f} pro Jahr.")

    teil1 = fenster(markt, markt, rf, START1, ENDE1, 0.0)
    teil2 = fenster(spy, sig, rf, START2, ende, KOSTEN)
    teil2_ohne = fenster(spy, sig, rf, START2, ende, 0.0)
    teil2_french = fenster(markt, markt, rf, START2, ende, 0.0)
    vor71 = fenster(markt, markt, rf, START1, TEILUNG, 0.0, MISCHUNGEN + ["A1", "C4"])
    ab71 = fenster(markt, markt, rf, TEILUNG + 1, ENDE1, 0.0, MISCHUNGEN + ["A1", "C4"])
    papier_bis = min(PAPIER_ENDE, ende)
    papier = fenster(spy, sig, rf, START2, papier_bis, 0.0, MISCHUNGEN + ["A1", "C4"])
    roh = {}  # zum Vergleich mit dem Paper auch ohne Abzug des Zinses
    i = pd.period_range(START2, papier_bis, freq="M")
    lg = lagen(sig).reindex(i)
    for n in ["markt"] + MISCHUNGEN:
        x = spy.reindex(i).to_numpy() if n == "markt" else depot(spy.reindex(i).to_numpy(), rf.reindex(i).to_numpy(), lg[n].to_numpy(), 0.0)
        roh[n] = x.mean() / x.std(ddof=1) * 12**.5

    # Nachtrag nach dem Vergleich: Kosten wie im Lab (abgezogen statt multipliziert, Lage von Januar 1993 zählt beim ersten Wechsel)
    lg_alle, i2 = lagen(sig), pd.period_range(START2, ende, freq="M")
    wie_lab = {}
    for n in MISCHUNGEN + ["A1", "C4"]:
        p = lg_alle[n]
        x = (p * sig + (1 - p) * rf - KOSTEN * p.diff().abs()).reindex(i2).to_numpy()
        wie_lab[n] = werte(x, rf.reindex(i2).to_numpy(), spy.reindex(i2).to_numpy(), p.reindex(i2).to_numpy())

    ex_f, ex_s = markt - rf, (spy - rf).dropna()
    gw = {"1926_1993": guo_wachter(ab(ex_f, markt.index.min(), ENDE1)), "1993_heute_spy": guo_wachter(ab(ex_s, START2, ende)),
          "1993_heute_french": guo_wachter(ab(ex_f, START2, ende)), "vor_1971": guo_wachter(ab(ex_f, markt.index.min(), TEILUNG)),
          "1971_1993": guo_wachter(ab(ex_f, TEILUNG + 1, ENDE1)), "1926_2024": guo_wachter(ab(ex_f, markt.index.min(), pd.Period("2024-12", "M"))),
          "1926_1973": guo_wachter(ab(ex_f, markt.index.min(), pd.Period("1973-12", "M"))),
          "1974_2024": guo_wachter(ab(ex_f, pd.Period("1974-01", "M"), pd.Period("2024-12", "M"))),
          "1926_2024_roh": guo_wachter(ab(markt, markt.index.min(), pd.Period("2024-12", "M")))}

    f1, f2 = teil1["M1"], teil2["M1"]
    ja1, ja2 = f1["alpha"] > 0 and f1["t"] >= 2, f2["alpha"] > 0 and f2["t"] >= 2
    lg = lagen(sig)
    danach = [{"monat": str(p), "spy": spy[p], **{n: int(lg.loc[p, n]) for n in MISCHUNGEN}} for p in spy.index if p > PAPIER_ENDE]
    return {
        "urteil": urteil(ja1, ja2), "von": str(START1), "bis": str(ende),
        "kriterien": [
            {"text": f"Frage 1: Alpha von Mischung 1 auf dem Markt von French, {START1} bis {ENDE1}, ohne Kosten (t-Wert)", "wert": f1["t"], "grenze": 2, "erfuellt": bool(ja1)},
            {"text": f"Frage 2: Alpha von Mischung 1 auf SPY, {START2} bis {ende}, 2 Basispunkte pro Weg (t-Wert)", "wert": f2["t"], "grenze": 2, "erfuellt": bool(ja2)},
        ],
        "kennzahlen": {
            "frage1": {k: f1[k] for k in ("alpha", "beta", "t", "t_ols", "sharpe", "im_markt", "monate")},
            "frage2": {k: f2[k] for k in ("alpha", "beta", "t", "t_ols", "sharpe", "im_markt", "monate")},
            "sharpe": {"frage1": {n: teil1[n]["sharpe"] for n in ["markt"] + MISCHUNGEN}, "frage2": {n: teil2[n]["sharpe"] for n in ["markt"] + MISCHUNGEN},
                       "frage2_ohne_kosten": {n: teil2_ohne[n]["sharpe"] for n in ["markt"] + MISCHUNGEN}},
            "papier": {"bis": str(papier_bis), "sharpe": {n: papier[n]["sharpe"] for n in ["markt"] + MISCHUNGEN}, "sharpe_ohne_zinsabzug": roh,
                       "A1": papier["A1"], "C4": papier["C4"]},
            "einzel": {"A1": {"frage1": teil1["A1"], "frage2": teil2["A1"]}, "C4": {"frage1": teil1["C4"], "frage2": teil2["C4"]}},
            "vor_1971": vor71, "ab_1971": ab71,
            "guo_wachter": gw,
            "danach": danach,
            "nachtrag_kosten_wie_lab": wie_lab,
        },
        "alle": {"frage1": teil1, "frage2": teil2, "frage2_ohne_kosten": teil2_ohne, "frage2_markt_french": teil2_french},
        "bild": {},
        "hinweise": hinweise + [
            "Gegenprüfung: Signale vor Februar 1993 kommen aus dem Markt von French (SPY beginnt Ende Januar 1993).",
            "Kosten: Wechsel am Schluss des Vormonats kosten 2 Basispunkte im neuen Monat; das Depot startet in Cash.",
            "Alpha und Guo/Wachter über Zins; Newey-West mit 6 Lags ohne Kleinstichproben-Korrektur. Bei Frage 2 ist der Markt SPY.",
        ],
    }
