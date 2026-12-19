"""Gegenrechnung zu Nr. 10 (Glück), Teil A, nur nach REGELN.md."""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr

from ..data import COUNTRIES, SECTORS, TEN
from .werkzeug import yahoo

KOSTEN = .001
WAHL = np.array([[i in c for i in range(16)] for c in combinations(range(16), 8)], float)  # 12.870 x 16


def halte(s: pd.Series) -> pd.Series:
    """Nullen heißen: Position behalten."""
    return s.replace(0, np.nan).ffill()


def signale(p: pd.Series) -> pd.DataFrame:
    """Signal zum Schluss jedes Tages, +1 oder -1."""
    s = {}
    for k in (1, 5, 10, 20):
        for l in (50, 100, 150, 200, 250):
            s[f"schnitt_{k}_{l}"] = np.sign(p.rolling(k).mean() - p.rolling(l).mean()).where(p.rolling(l).count() == l)
    for n in (21, 42, 63, 126, 189, 252):
        s[f"momentum_{n}"] = np.sign(p / p.shift(n) - 1)
    for n in (20, 55, 100, 200):
        davor = p.shift(1).rolling(n)
        s[f"ausbruch_{n}"] = (p > davor.max()).astype(float) - (p < davor.min()).astype(float)
    for n in (1, 2, 3, 5, 10, 21):
        s[f"umkehr_{n}"] = -np.sign(p / p.shift(n) - 1)
    return pd.DataFrame({k: halte(v) for k, v in s.items()})


def regeln(p: pd.Series, verzug: int = 1, kalender_verzug: int = 0) -> pd.DataFrame:
    """Tagesrenditen der 57 Regeln nach Kosten. Position am Tag t = Signal von t - 1 - verzug. Kalender ist vorher bekannt."""
    r = p.pct_change()
    pos = signale(p).shift(1 + verzug)
    tag = pd.Series(1, p.index).groupby(p.index.to_period("M")).cumsum()
    kal = pd.DataFrame({f"kalender_{k}": (tag == k).astype(float) for k in range(1, 22)})
    pos = pd.concat([pos, kal.shift(kalender_verzug)], axis=1)
    pos = pos.fillna(0)  # vor dem ersten Ausbruch noch keine Position
    um = pos.diff().abs()  # Handel zum Schluss vor dem ersten Tag der neuen Position
    if len(pos.columns) != 57:
        raise ValueError(len(pos.columns))
    return (pos.mul(r, axis=0) - KOSTEN * um).iloc[252 + 2 + verzug:]


def sharpe(x: pd.DataFrame) -> pd.Series:
    return x.mean() / x.std() * 252**.5


def pbo(m: np.ndarray) -> dict:
    """CSCV mit 16 Blöcken über Summen und Quadratsummen je Block."""
    l = len(m) // 16
    b = m[len(m) - 16 * l:].reshape(16, l, -1)
    s1, s2 = b.sum(1), (b**2).sum(1)

    def sr(w: np.ndarray) -> np.ndarray:
        n = w.sum(1, keepdims=True) * l
        mi = w @ s1 / n
        return mi / np.sqrt((w @ s2 / n - mi**2) * n / (n - 1))

    drin, raus = sr(WAHL), sr(1 - WAHL)
    sieger = drin.argmax(1)
    rang = rankdata(raus, axis=1)[np.arange(len(WAHL)), sieger]
    n = m.shape[1]
    om = rang / (n + 1)
    return {"pbo": float((om < .5).mean()), "pbo_mit_mitte": float((om <= .5).mean()), "verlust": float((raus[np.arange(len(WAHL)), sieger] < 0).mean())}


def markt(p: pd.Series, **k) -> dict:
    x = regeln(p, **k)
    a, b = x[:"2016-12-31"], x["2017-01-01":]
    sa, sb = sharpe(a), sharpe(b)
    w = sa.idxmax()
    return {"von": str(a.index[0].date()), "tage": len(a), "bis": str(b.index[-1].date()), **pbo(a.to_numpy()), "sieger": w, "sr_rueck": float(sa[w]), "sr_test": float(sb[w]), "rang": float((sb.rank()[w] - 1) / 56), "leer": int(x.isna().sum().sum())}


def urteil(t: pd.DataFrame) -> dict:
    a, b = spearmanr(t["pbo"], t["rang"]), spearmanr(t["sr_rueck"], t["rang"])
    g = int(a.statistic <= -.3) + int(abs(a.statistic) > abs(b.statistic))
    return {"pbo_rang": float(a.statistic), "p": float(a.pvalue), "sharpe_rang": float(b.statistic), "pbo_mitte_rang": float(spearmanr(t["pbo_mit_mitte"], t["rang"]).statistic), "pbo_sharpe": float(spearmanr(t["pbo"], t["sr_rueck"]).statistic),
            "mittel_rang": float(t["rang"].mean()), "median_rang": float(t["rang"].median()), "anteil_obere_haelfte": float((t["rang"] > .5).mean()), "mittel_pbo": float(t["pbo"].mean()), "median_pbo": float(t["pbo"].median()), "mittel_sr_rueck": float(t["sr_rueck"].mean()), "mittel_sr_test": float(t["sr_test"].mean()),
            "verlust_test": int((t["sr_test"] < 0).sum()), "urteil": ["kippt", "teils", "haelt"][g]}


def rechnen() -> dict:
    kurse = {t: yahoo(t)["Close"] for t in TEN + SECTORS + COUNTRIES}
    aus: dict = {}
    for name, k in {"regel": {}, "gleich_am_schluss": {"verzug": 0}, "kalender_einen_tag_spaeter": {"kalender_verzug": 1}}.items():
        t = pd.DataFrame({m: markt(p, **k) for m, p in kurse.items()}).T.infer_objects()
        for c in ("pbo", "pbo_mit_mitte", "rang", "sr_rueck", "sr_test"):
            t[c] = t[c].astype(float)
        aus[name] = urteil(t)
        if name == "regel":
            print(t.round(3).to_string())
            aus["maerkte"] = t.drop(columns=["von", "bis"]).to_dict("index")
            rng = np.random.default_rng(5)
            z = [spearmanr(q["pbo"], q["rang"]).statistic for q in (t.iloc[rng.integers(0, 36, 36)] for _ in range(5000))]
            aus["bootstrap_maerkte"] = [float(v) for v in np.nanpercentile(z, [2.5, 97.5])]
    aus["urteil"] = aus["regel"]["urteil"]
    return aus
