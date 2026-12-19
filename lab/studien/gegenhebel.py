"""Gegenprüfung Nr. 4: 2x-ETFs über fünf Jahre gegen den einfachen."""
import numpy as np
import pandas as pd

from .gegenhilfe import daten, geldmarkt, kurse
from .werkzeug import french

PAARE = {"SSO": "SPY", "QLD": "QQQ", "DDM": "DIA", "MVV": "MDY", "UWM": "IWM"}


def paar(hebel: str, einfach: str) -> dict:
    p = kurse([hebel, einfach])
    c = geldmarkt(p.index)
    log1, log2 = np.log(p[einfach]), np.log(p[hebel])
    var = log1.diff().pow(2).fillna(0).cumsum()
    r_simple = p[einfach].pct_change()
    zins = np.log1p(c).cumsum()
    m = p.index.to_period("M")
    ende = pd.Series(p.index, p.index).groupby(m).last()
    voll = ende[ende.index < pd.Period("2026-12", "M")]  # Dezember 2026 ist nicht fertig
    zeilen = []
    for per, s in voll.items():
        if per < pd.Period("2009-06", "M") or per + 60 not in voll.index:
            continue
        e = voll[per + 60]
        jahre = (e - s).days / 365.25
        x1, x2 = log1[e] - log1[s], log2[e] - log2[s]
        v, z = var[e] - var[s], zins[e] - zins[s]
        formel = 2 * x1 - v - z - .009 * jahre
        hurde = z / jahre + .009 + v / jahre
        w = (p[hebel][s:e] / p[hebel][s:e].cummax() - 1).min()
        zeilen.append((s, e, x1, x2, formel, x1 / jahre > hurde, w, (p[einfach][s:e] / p[einfach][s:e].cummax() - 1).min()))
    d = pd.DataFrame(zeilen, columns=["s", "e", "x1", "x2", "formel", "ueber_hurde", "tief2", "tief1"])
    f = d["formel"] - d["x2"]
    return {"fenster": len(d), "erster": str(d["s"].iloc[0].date()), "letzter_start": str(d["s"].iloc[-1].date()), "letztes_ende": str(d["e"].iloc[-1].date()), "anteil_schlechter": float((d["x2"] < d["x1"]).mean()), "n_schlechter": int((d["x2"] < d["x1"]).sum()),
            "median_vielfaches_2x": float(np.exp(d["x2"]).median()), "median_vielfaches_1x": float(np.exp(d["x1"]).median()), "formelfehler_median_abs_log": float(f.abs().median()), "formelfehler_median_abs_relativ": float(np.expm1(f).abs().median()),
            "formelfehler_pro_jahr_median": float(f.median() / 5), "formelfehler_max_abs_relativ": float(np.expm1(f).abs().max()), "hurde_trifft": float((d["ueber_hurde"] == (d["x2"] > d["x1"])).mean()), "groesster_verlust_2x": float(d["tief2"].min()), "groesster_verlust_1x": float(d["tief1"].min()),
            "verlust_2x_seit_beginn": float((p[hebel] / p[hebel].cummax() - 1).min()), "verlust_1x_seit_beginn": float((p[einfach] / p[einfach].cummax() - 1).min()), "beginn": str(p.index[0].date()), "beta": float(p[hebel].pct_change()["2009-06-30":].cov(r_simple["2009-06-30":]) / r_simple["2009-06-30":].var()),
            "fenster_weniger_als_1_5fach": float(((np.exp(d["x2"]) - 1) < 2 * (np.exp(d["x1"]) - 1)).mean())}


def rechnen() -> dict:
    e = {h: paar(h, x) for h, x in PAARE.items()}
    med = float(np.median([v["anteil_schlechter"] for v in e.values()]))
    out = {"urteil": "haelt" if med >= .5 else "teils" if med >= .25 else "kippt", "median_anteil": med, "paare": e, "daten": daten([*PAARE, *PAARE.values()])}
    f = french("F-F_Research_Data_Factors_daily_CSV.zip")
    d = next(iter(f.values())).dropna() / 100
    out["french"] = {"von": str(d.index[0].date()), "bis": str(d.index[-1].date()), "spalten": list(d.columns)}
    mkt, rf = d["Mkt-RF"] + d["RF"], d["RF"]
    for name, auf in (("zins_rf", 0.), ("zins_rf_plus_0.5", .005)):
        for tage in (252, 365):
            kal = d.index.to_series().diff().dt.days.fillna(1) / 365 if tage == 365 else 1 / 252
            hebel = np.log1p(2 * mkt - rf - (auf + .009) * kal)
            l1, l2 = np.log1p(mkt).cumsum(), hebel.cumsum()
            g = d.index.to_period("M")
            m1, m2 = l1.groupby(g).last(), l2.groupby(g).last()
            a, b = (m1.shift(-60) - m1).dropna(), (m2.shift(-60) - m2).dropna()
            w = np.exp(l2)
            out["french"][f"{name}_{tage}"] = {"fenster": len(a), "anteil_schlechter": float((b < a).mean()), "bis_2008_start": float((b < a)[:"2009-05"].mean()), "verlust_2x": float((w / w.cummax() - 1).min()), "verlust_1x": float((np.exp(l1) / np.exp(l1).cummax() - 1).min()),
                                                "pa_2x": float(np.expm1(l2.iloc[-1] / (len(d) / 252))), "pa_1x": float(np.expm1(l1.iloc[-1] / (len(d) / 252)))}
    return out
