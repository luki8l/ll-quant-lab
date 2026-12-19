"""Gegenprüfung, zweiter Lauf: exakt gleiche Fensterränder wie im Lab, dazu die Aussagen der Blogtexte."""
import numpy as np
import pandas as pd

from .gegenbitcoin import konto, kurse
from .gegendip import HALT, LAENDER, RUECK, TIEF, land, sharpen
from .gegenhilfe import boot_index, geldmarkt
from .gegenvorlauf import signale
from .werkzeug import french, yahoo


def pa(w: pd.Series, tage: int) -> float:
    return float(w.iloc[-1] ** (365.25 / tage) - 1)


def kredit() -> dict:
    p = kurse(["VFINX", "VFITX"])
    c = geldmarkt(p.index)
    bp, q, a = {"VFINX": 10, "VFITX": 10}, {"VFINX": .93, "VFITX": .62}, {"VFINX": 1, "VFITX": 0}
    n = (p.index[-1] - pd.Timestamp("1997-01-02")).days + 1
    A = konto(p, c, a, "1997-01-02", bp)
    K = {s: konto(p, c, q, "1997-01-02", bp, aufschlag=s / 1000) for s in (0, 5, 10, 11, 12, 13, 14, 15, 20)}
    out = {"A": pa(A, n), "A_endwert": A.iloc[-1], "K": {str(s / 10): pa(w, n) for s, w in K.items()}, "K_endwert": K[5].iloc[-1], "vfinx_2_jan_1997": float(p["VFINX"].pct_change().loc["1997-01-02"])}
    null = {"VFINX": 0, "VFITX": 0}
    for start, bis in (("1993-12-31", "2021-04-30"), ("1993-12-31", "2020-12-31")):
        w = [konto(p[:bis], c, x, start, null, aufschlag=0) for x in (q, a)]
        t = (pd.Timestamp(bis) - pd.Timestamp(start)).days
        out[f"wisdomtree_{bis}"] = [pa(x / x.iloc[0], t) for x in w]
    # ab wann im Test vorne, ohne die besten Jahre
    lk, la = np.log(K[5]), np.log(A)
    d = (lk - la).groupby(lk.index.year).last().diff()
    out["vorsprung_log_je_jahr"] = {str(k): float(v) for k, v in d.dropna().items()}
    return out


def bitcoin() -> dict:
    p = kurse(["SPY", "IEF", "BTC-USD"])["2016-01-04":]
    c = geldmarkt(p.index)
    out = {}
    m = p.groupby(p.index.to_period("M")).last().pct_change().dropna()
    cm = ((1 + c).groupby(c.index.to_period("M")).prod() - 1).reindex(m.index)
    t = p.pct_change().dropna()
    for x in (m, t):
        x["basis"] = .6 * x["SPY"] + .4 * x["IEF"]
    for n, s in (("vor", slice(None, "2020-12-31")), ("ab", slice("2021-01-01", None)), ("alles", slice(None))):
        a, b = m[s], t[s]
        e = a["basis"] - cm[s]
        rho = a["basis"].corr(a["BTC-USD"])
        v = a["BTC-USD"].std() * 12**.5
        marg = cm[s].mean() * 12 + rho * e.mean() / e.std() * 12**.5 * v
        out[n] = {"n": len(a), "korr_basis_monat": rho, "korr_spy_monat": a["SPY"].corr(a["BTC-USD"]), "korr_ief_monat": a["IEF"].corr(a["BTC-USD"]), "korr_spy_tag": b["SPY"].corr(b["BTC-USD"]), "korr_basis_tag": b["basis"].corr(b["BTC-USD"]),
                  "mindest_grenzwertig": marg, "mindest_als_zinseszins": marg - v**2 / 2, "btc_mittel_x12": a["BTC-USD"].mean() * 12, "btc_zinseszins": float((1 + a["BTC-USD"]).prod() ** (12 / len(a)) - 1), "vola": v}
    z = (np.arctanh(out["ab"]["korr_basis_monat"]) - np.arctanh(out["vor"]["korr_basis_monat"])) / (1 / (out["ab"]["n"] - 3) + 1 / (out["vor"]["n"] - 3)) ** .5
    out["z_anstieg_korrelation"] = z
    # Vorsprung der Sharpe Ratio ab 2021: Unsicherheit mit 12-Monats-Blöcken
    e0, e3 = (m["basis"] - cm)["2021-01":].to_numpy(), (.97 * m["basis"] + .03 * m["BTC-USD"] - cm)["2021-01":].to_numpy()
    j = boot_index(len(e0), 12, 10_000, 11)
    sr = lambda x: x[j].mean(1) / x[j].std(1, ddof=1) * 12**.5
    out["bootstrap_sharpe_besser_ab_2021"] = float((sr(e3) > sr(e0)).mean())
    return out


def vorlauf() -> dict:
    d = signale(kurse(["SPY", "IEF"]))
    h = d["pos"].shift(1).fillna(0)
    b = h * d["spread"]
    k = h.shift(-1).sub(h).abs().fillna(0) * 20e-4
    out = {}
    for n, v, bis in (("nachbau", "2002-09-01", "2023-03-17"), ("ganz", "2002-09-01", None), ("neben", "2023-03-20", None), ("test", "2025-04-01", None)):
        x, y = b[v:bis], (b - k)[v:bis]
        m = x.groupby(x.index.to_period("M")).sum()
        ohne = x[x.index.to_period("M") != pd.Period("2020-03", "M")]
        out[n] = {"summe": x.sum(), "maerz_2020": float(m.get(pd.Period("2020-03", "M"), 0)), "okt_2008": float(m.get(pd.Period("2008-10", "M"), 0)), "top5_monate": {str(i): float(w) for i, w in m.nlargest(5).items()},
                  "zinseszins_pa": float(np.exp(np.log1p(x).mean() * 252) - 1), "netto_zinseszins_pa": float(np.exp(np.log1p(y).mean() * 252) - 1), "ohne_maerz_2020_pa": ohne.mean() * 252, "sharpe_tag": x.mean() / x.std() * 252**.5, "sharpe_tag_ohne_maerz_2020": ohne.mean() / ohne.std() * 252**.5,
                  "sharpe_monat_zinseszins": (lambda q: q.mean() / q.std() * 12**.5)((1 + x).groupby(x.index.to_period("M")).prod() - 1), "se_sharpe": (252 / len(x)) ** .5}
    return out


def nacht() -> dict:
    out = {}
    for t in ("SOUN", "AAPL", "SPY"):
        y = yahoo(t)
        n, g = (np.log(y["Open"] / y["Close"].shift()).loc["2022-07-01":], np.log(y["Close"] / y["Open"]).loc["2022-07-01":])
        out[t] = {"nacht_vielfaches": float(np.exp(n.sum())), "tag_vielfaches": float(np.exp(g.sum())), "halten_vielfaches": float(np.exp((n + g).sum())), "gleich_vortag": float((n.abs() < 1e-9).mean())}
    y = yahoo("SPY")
    d = ((y["Open"] / y["Close"].shift() - 1) - (y["Close"] / y["Open"] - 1)).loc["2022-07-01":].to_numpy()
    for blk in (5, 21, 63):
        out[f"bootstrap_block_{blk}"] = float((d[boot_index(len(d), blk, 10_000, 5)].mean(1) > 0).mean())
    return out


def hebel() -> dict:
    d = next(iter(french("F-F_Research_Data_Factors_daily_CSV.zip").values())).dropna() / 100
    mkt, rf = d["Mkt-RF"] + d["RF"], d["RF"]
    kal = d.index.to_series().diff().dt.days.fillna(1) / 365
    l1, l2 = np.log1p(mkt).cumsum(), np.log1p(2 * mkt - rf - .014 * kal).cumsum()
    g = d.index.to_period("M")
    m1, m2 = l1.groupby(g).last(), l2.groupby(g).last()
    x = ((m2.shift(-60) - m2) < (m1.shift(-60) - m1))[(m1.shift(-60)).notna()]
    j = x.groupby(x.index.year // 10 * 10).agg(["mean", "size"])
    jahre = (d.index[-1] - d.index[0]).days / 365.25
    return {"anteil": float(x.mean()), "jahrzehnte": {str(k): [float(v["mean"]), int(v["size"])] for k, v in j.iterrows()}, "rendite": [float(np.expm1(l.iloc[-1] / jahre)) for l in (l1, l2)]}


def dip() -> dict:
    out, alle = {}, {}
    for t in LAENDER:
        p = yahoo(t)["Close"]["1996-01-01":]
        alle[t] = land(p, geldmarkt(p.index), frueh=False)["_d"]
    a = pd.DataFrame(alle)
    s = a.stack()
    out["je_haltedauer"] = {str(h): float(s[s.index.get_level_values(2) == h].mean()) for h in HALT}
    out["fuenf_jahre_positiv"] = float((s[s.index.get_level_values(2) == 1260] > 0).mean())
    out["fuenf_jahre_laender_median_positiv"] = int((a[a.index.get_level_values(2) == 1260].median() > 0).sum())
    out["gitter"] = {f"{x}": [float(s[(s.index.get_level_values(0) == x) & (s.index.get_level_values(1) == L)].mean()) for L in RUECK] for x in TIEF}
    out["zellen_mit_haltedauer_positiv"] = [int((a.mean(axis=1) > 0).sum()), len(a)]
    p = yahoo("SPY")["Close"]
    c = geldmarkt(p.index)
    x = land(p[:"2025-09-30"], c[:"2025-09-30"], bps=0, frueh=False)
    out["spy_wie_aqr"] = [x["median_m"], x["mittel_m"], x["schlechter_m"]]
    sig = (p / p.shift(21) - 1 <= -.10) & (np.arange(len(p)) >= 252)
    drin = sig.astype(float).shift(2, fill_value=0.).rolling(252, min_periods=1).max()
    r = p.pct_change().fillna(0)
    y = (drin * r + (1 - drin) * c - drin.shift(-1).sub(drin).abs().fillna(0) * 1e-3).iloc[253:]
    out["beispiel"] = {"warten": float((1 + y).prod()), "halten": float((1 + r.iloc[253:]).prod() * .999), "zeit": float(drin.iloc[253:].mean()), "von": str(p.index[252].date())}
    out["beispiel_sharpe"] = {k: float(v.iloc[0]) for k, v in sharpen(y.to_frame(), c.iloc[253:]).items()} | {f"halten_{k}": float(v.iloc[0]) for k, v in sharpen(r.iloc[253:].to_frame(), c.iloc[253:]).items()}
    return out


def kurspruefung() -> dict:
    """Verdächtige Ausschüttungen (Sprung im Bereinigungsfaktor) und Ausreißer, die am nächsten Tag zurückkommen."""
    out = {}
    for t in ["SPY", "IEF", "VFINX", "VFITX", "QQQ", "DIA", "MDY", "IWM", "SSO", "QLD", "DDM", "MVV", "UWM"] + LAENDER:
        b, r = yahoo(t)["Close"], yahoo(t, False)["Close"]
        f = (b / r).pct_change()
        x = b.pct_change()
        hin = x[(x.abs() > .06) & (x.shift(-1).abs() > .06) & (x * x.shift(-1) < 0) & (((1 + x) * (1 + x.shift(-1)) - 1).abs() < .02)]
        out[t] = {"faktor_gross": {str(i.date()): round(float(v), 4) for i, v in f[f > .04].items()}, "faktor_negativ": {str(i.date()): round(float(v), 5) for i, v in f[f < -1e-4].items()}, "hin_und_her": {str(i.date()): round(float(v), 4) for i, v in hin.items()},
                  "letzte": {str(i.date()): round(float(v), 4) for i, v in x.loc["2026-11-18":"2026-11-27"].items()} if t in ("SPY", "EWT", "EWY", "IEF", "EWJ") else None}
    return out


def rechnen() -> dict:
    return {f.__name__: f() for f in (kredit, bitcoin, vorlauf, nacht, hebel, dip, kurspruefung)}
