"""Gegenrechnung zu Nr. 12, 13 und 15, nur nach REGELN.md und research/langfrist/METHODE.md. Vom Lab benutzt: der SEC-Lader und die Grundraten-Tabelle."""
from __future__ import annotations

import inspect
from datetime import date

import numpy as np
import pandas as pd
from scipy.stats import norm, rankdata

from ..aktien import ANTEILE, GROESSEN
from . import secdaten

MIO100 = 100e6


# --- Gemeinsames -------------------------------------------------------------------------------------------------------

def tafel(d: pd.DataFrame, was: str) -> pd.DataFrame:
    return d.set_index(["cik", "jahr"])[was].unstack("jahr").reindex(columns=range(2006, 2027))


def start(d: pd.DataFrame, s: int, bis: int | None = None, bruch_raus: bool = True) -> pd.Index:
    x = d[(d.jahr == s) & (d.umsatz >= MIO100) & d.sic.notna()]
    x = x[~((x.sic >= 4900) & (x.sic <= 4999)) & ~((x.sic >= 6000) & (x.sic <= 6999))]
    i = pd.Index(x.cik)
    if bruch_raus and bis:
        i = i.difference(d.cik[d.sprung & d.jahr.between(s + 1, bis)])
    return i


def rangkorr(a, b) -> float:
    return float(np.corrcoef(rankdata(a), rankdata(b))[0, 1])


# --- Nr. 12 ------------------------------------------------------------------------------------------------------------

def nr12(d: pd.DataFrame) -> dict:
    U, O, out = tafel(d, "umsatz"), tafel(d, "op"), {}
    for a, b, c in ((2010, 2015, 2020), (2015, 2020, 2025)):
        for br in (True, False):
            i = start(d, a, c, br)
            x = U.loc[i, [a, b, c]]
            y = x.dropna()
            out[f"korr_{a}{'' if br else '_mit_bruch'}"] = {"rho": rangkorr((y[b] / y[a]) ** .2 - 1, (y[c] / y[b]) ** .2 - 1), "n": len(y), "start": len(x), "weg": len(x) - len(y)}
    alle = pd.DataFrame({t: (O[t] / O[t - 1] - 1).where(O[t - 1] > 0) for t in range(2008, 2026)})
    # Median je Jahr über alle Firmen, die im Vorjahr über 100 Mio. lagen
    med_alle = {t: alle.loc[alle.index.intersection(start(d, t - 1, None)), t].median() for t in range(2010, 2026)}
    z = []
    for s in range(2010, 2021):
        i = start(d, s, s + 5)
        jahre = list(range(s + 1, s + 6))
        o = O.loc[i, range(s, s + 6)]
        voll = o.dropna()
        g = alle.loc[voll.index, jahre]
        gew = (voll > 0).all(axis=1)
        for art in ("kohorte", "alle", "start"):
            m = g.median() if art == "kohorte" else pd.Series({t: med_alle[t] for t in jahre}) if art == "alle" else alle.loc[i, jahre].median()
            u = g.gt(m, axis=1) & g.notna()
            lauf = u.all(axis=1)
            m6 = g[gew].median()
            u6 = g[gew].gt(m6, axis=1)
            z.append({"s": s, "art": art, "start": len(o), "mit_op": int(o[s].notna().sum()), "n": len(voll), "laeufe": int(lauf.sum()), "fair": float(u.mean().prod()), "n6": int(gew.sum()), "laeufe6": int(lauf[gew].sum()), "fair6": float(u[gew].mean().prod()),
                      "laeufe6e": int(u6.all(axis=1).sum()), "umsatz_weg": int(U.loc[i, s + 5].isna().sum())})
    z = pd.DataFrame(z)
    for art, t in z.groupby("art"):
        out[f"lauf_{art}"] = {"anteil": t.laeufe.sum() / t.n.sum(), "n": int(t.n.sum()), "fair": float((t.fair * t.n).sum() / t.n.sum()), "anteil_mit_weg": t.laeufe.sum() / t.mit_op.sum(),
                              "gewinn6": t.laeufe6.sum() / t.n6.sum(), "n6": int(t.n6.sum()), "fair6": float((t.fair6 * t.n6).sum() / t.n6.sum()), "gewinn6_eigener_median": t.laeufe6e.sum() / t.n6.sum(),
                              "ohne_gewinn6": (t.laeufe.sum() - t.laeufe6.sum()) / max(1, t.n.sum() - t.n6.sum()), "je_jahr": dict(zip(t.s, (t.laeufe / t.n).round(4))), "n_je_jahr": dict(zip(t.s, t.n)), "start_je_jahr": dict(zip(t.s, t.start)), "umsatz_weg": dict(zip(t.s, t.umsatz_weg))}
    return out


# --- Nr. 13 ------------------------------------------------------------------------------------------------------------

def kappen(x: pd.Series) -> pd.Series:
    a, b = np.nanpercentile(x, [1, 99])
    return x.clip(a, b)


def nr13(d: pd.DataFrame) -> dict:
    M, out = tafel(d, "op") / tafel(d, "umsatz"), {}
    for s in (2010, 2015, 2020):
        i = start(d, s, s + 5)
        alle0 = kappen(M.loc[i, s].dropna())
        x = pd.DataFrame({"v": M.loc[i, s - 1], "a": M.loc[i, s], "e": M.loc[i, s + 5]})
        y = x.dropna(subset=["a", "e"])
        y = y.assign(a=kappen(y.a), e=kappen(y.e))
        top = rankdata(y.a, "ordinal") > .8 * len(y)
        l0, l5 = y.a[top].median() - y.a.median(), y.e[top].median() - y.e.median()
        # Gruppen aus allen Firmen im Startjahr, auch den später verschwundenen
        t2 = alle0.index[rankdata(alle0, "ordinal") > .8 * len(alle0)]
        k0, k5 = alle0[t2].median() - alle0.median(), y.e[y.index.isin(t2)].median() - y.e.median()
        # Auswahl nach dem Jahr davor
        w = y[x.v.reindex(y.index).notna()]
        tv = rankdata(x.v.reindex(w.index), "ordinal") > .8 * len(w)
        v0, v5 = w.a[tv].median() - w.a.median(), w.e[tv].median() - w.e.median()
        out[s] = {"n": len(y), "start": len(i), "mit_marge": len(alle0), "rest": l5 / l0, "vor0": l0, "vor5": l5, "rest_gruppen_alle": k5 / k0, "rangkorr": rangkorr(y.a, y.e), "rest_vorjahr": v5 / v0, "n_vorjahr": len(w),
                  "median0": y.a.median(), "median5": y.e.median(), "bleibt_oben": float((rankdata(y.e, "ordinal")[top] > .8 * len(y)).mean())}
    out["mittel"] = {k: float(np.mean([out[s][k] for s in (2010, 2015, 2020)])) for k in ("rest", "rest_gruppen_alle", "rangkorr", "rest_vorjahr")}
    return out


# --- Nr. 15 ------------------------------------------------------------------------------------------------------------

KANTE = np.arange(-25, 51, 5.0)
MINUS = np.array([.1, .3, .9, 3.2, 12.4]) / 16.9
ZG, ZM, ZS = np.array([1, 5, 10, 25, 50, 100]) * 1e9, [9, 5.7, 4.5, 4, 3.7, 3.5, 3.4], [28.6, 14.2, 13.3, 11.5, 12.2, 12.3, 9]
MU = {"basis": .08, "zyklisch": .08, "industrie": .085, "material": .114, "energie": .121, "it": .149, "gesund": .157, "telekom": .193}


def branche(s: float) -> str:
    s, drin = int(s), lambda *b: any(a <= s <= e for a, e in b)
    if drin((1200, 1399), (2900, 2999), (3533, 3533), (4610, 4619), (5171, 5172)):
        return "energie"
    if drin((2833, 2836), (3841, 3851), (5047, 5047), (5122, 5122), (8000, 8099), (8731, 8731)):
        return "gesund"
    if drin((100, 999), (2000, 2199), (2840, 2844), (5140, 5159), (5180, 5182), (5331, 5331), (5400, 5499), (5912, 5912)):
        return "basis"
    if drin((1000, 1099), (1400, 1499), (2400, 2499), (2600, 2699), (2800, 2899), (3200, 3399), (3411, 3411)):
        return "material"
    if drin((3570, 3579), (3559, 3559), (3660, 3679), (3820, 3829), (7370, 7379), (5045, 5045)):
        return "it"
    if drin((4810, 4829), (4840, 4899)):
        return "telekom"
    if drin((1520, 1531), (2200, 2399), (2500, 2599), (2700, 2799), (3000, 3199), (3630, 3659), (3710, 3716), (3750, 3751), (3900, 3999), (4830, 4839), (5200, 5999), (7000, 7299), (7500, 7999), (8200, 8299)):
        return "zyklisch"
    return "industrie"


def zehn(u: np.ndarray, umsatz: float, preise: float) -> np.ndarray:
    """Nominales Zehn-Jahres-Wachstum am Quantil u der Größenklasse."""
    zeile = np.array(ANTEILE[sum(umsatz / 1e6 / preise >= g for g in GROESSEN)], float)
    p = np.concatenate([MINUS * (100 - zeile.sum()), zeile]) / 100
    c = np.concatenate([[0], p.cumsum()])
    j = np.clip(np.searchsorted(c, u) - 1, 0, 14)
    return (1 + (KANTE[j] + 5 * (u - c[j]) / np.where(p[j] > 0, p[j], 1)) / 100) * 1.025 - 1


def logfaktor(g: np.ndarray) -> np.ndarray:
    """Log von Umsatz in zehn Jahren durch Umsatz heute."""
    return sum(np.log1p(np.maximum(g + (g - .025) * (1 - 2 * (t - 1) / 9), -.6)) for t in range(1, 11))


def crps(x: np.ndarray, y: float) -> float:
    x, n = np.sort(x), len(x)
    return float(np.abs(x - y).mean() - ((2 * np.arange(1, n + 1) - n - 1) * x).sum() / n**2)


def nr15(d: pd.DataFrame) -> dict:
    n, r = 20000, np.random.default_rng(20261219)
    a, b = r.random(n // 2), r.random(n // 2)
    e1 = norm.ppf(np.r_[a, 1 - a])
    e2 = np.r_[b, 1 - b] - .5
    e2 = np.sign(e2) * -np.log1p(-2 * np.abs(e2))
    U, M, sic = tafel(d, "umsatz"), tafel(d, "op") / tafel(d, "umsatz"), d.drop_duplicates(["cik", "jahr"]).set_index(["cik", "jahr"]).sic
    out, zeilen = {}, []
    for s, preise in ((2010, 218.056 / 237.017), (2015, 1.0)):
        grund = {}
        for c in start(d, s, s + 10):
            m4 = M.loc[c, range(s - 3, s + 1)].dropna()
            z0 = {"s": s, "cik": c, "da": U.at[c, s + 10] == U.at[c, s + 10], "m0": .79 * m4.median() if len(m4) else np.nan, "m0b": .79 * np.median([*m4, M.at[c, s]]) if len(m4) and M.at[c, s] == M.at[c, s] else np.nan}
            if not z0["m0"] > 0:
                continue
            u0 = U.at[c, s]
            k = next((k for k in (3, 2, 1) if U.at[c, s - k] > 0), None)
            w = None if k is None else (u0 / U.at[c, s - k]) ** (1 / k) - 1
            z0 |= {"u0": u0, "k": k or 0, "w": w, "op_da": M.at[c, s] > 0}
            if not z0["da"]:
                zeilen.append(z0)
                continue
            y = np.log(U.at[c, s + 10] / u0)
            i = int((u0 >= ZG).sum())
            zz = 0.0 if w is None else float(np.clip((100 * w - ZM[i]) / ZS[i], -2.5, 2.5))
            klasse = sum(u0 / 1e6 / preise >= g for g in GROESSEN)
            if klasse not in grund:
                gb = zehn(norm.cdf(e1), u0, preise)
                grund[klasse] = (gb, logfaktor(gb))
            gb, lb = grund[klasse]
            gm = zehn(norm.cdf(.25 * zz + (1 - .0625) ** .5 * e1), u0, preise)
            lm = logfaktor(gm)
            q = np.quantile(lm, [.1, .9])
            s0 = float(np.clip(w or 0.0, 0, .4))
            pa = sum(np.log1p(s0 + (.025 - s0) * t / 9) for t in range(10))
            ga = np.exp(pa / 10) - 1
            yg = np.exp(y / 10) - 1
            bg = np.exp(lb / 10) - 1
            w1 = u0 / U.at[c, s - 1] - 1 if U.at[c, s - 1] > 0 else w
            s2 = float(np.clip(((w or 0) + (w1 or 0)) / 2, 0, .4))
            g2 = np.exp(sum(np.log1p(s2 + (.025 - s2) * t / 9) for t in range(10)) / 10) - 1
            z0 |= {"hMittel": crps(bg - bg.mean() + ga, yg), "hMedian": crps(bg - np.median(bg) + ga, yg), "hPunkt": abs(ga - yg), "h2Mittel": crps(bg - bg.mean() + g2, yg), "h2Median": crps(bg - np.median(bg) + g2, yg)}
            if U.at[c, s + 1] > 0:  # erstes Jahr: Band umsatz_jahr1 der App
                q1 = np.quantile(gm + (gm - .025), [.1, .9])
                z0 |= {"j1_drin": bool(q1[0] <= U.at[c, s + 1] / u0 - 1 <= q1[1]), "j1_unter": bool(U.at[c, s + 1] / u0 - 1 < q1[0])}
            z0 |= {"y": y, "drin": q[0] <= y <= q[1], "unter": y < q[0], "C": crps(lm, y) / 10, "B": crps(lb, y) / 10, "Apunkt": abs(pa - y) / 10, "Amittel": crps(lb - lb.mean() + pa, y) / 10, "Amedian": crps(lb - np.median(lb) + pa, y) / 10,
                   "gC": crps(np.exp(lm / 10) - 1, yg), "gB": crps(np.exp(lb / 10) - 1, yg), "gApunkt": abs(ga - yg), "gAmittel": crps(gb - gb.mean() + ga, yg), "gAmedian": crps(gb - np.median(gb) + ga, yg),
                   "fehler_C": abs(np.median(lm) - y) / 10, "fehler_A": abs(pa - y) / 10}
            me = M.at[c, s + 10]
            if me == me:
                gross = u0 >= 5e9
                mu, bb, ct = (MU[branche(sic.get((c, s)))], .043, .624 + .376 * .761**10) if gross else (.049, .083, .422 + .578 * .526**10)
                for name, m0 in (("m", z0["m0"]), ("mb", z0["m0b"])):
                    qm = np.quantile(mu + ct * (m0 - mu) + bb * (1 - ct**2) ** .5 * e2, [.1, .9])
                    z0 |= {name + "_drin": qm[0] <= .79 * me <= qm[1], name + "_unter": .79 * me < qm[0], "gross": gross}
            zeilen.append(z0)
    t = pd.DataFrame(zeilen)
    f = t[t.da]
    masse = ["C", "B", "Apunkt", "Amittel", "Amedian"]
    for name, x in (("2010", f[f.s == 2010]), ("2015", f[f.s == 2015]), ("zusammen", f), ("2015_drei_jahre", f[(f.s == 2015) & (f.k == 3)])):
        boot = np.random.default_rng(5).integers(0, len(x), (2000, len(x)))
        diff = {a: (x.C - x[a]).to_numpy(float) for a in masse[1:]}
        out[name] = {"n": len(x), "weg": int((~t.da & (t.s == int(name))).sum()) if name.isdigit() else None, "k": x.k.value_counts().to_dict(), "umsatz": x.drin.astype(float).mean(), "unter": x.unter.astype(float).mean(), "n_marge": int(x.m_drin.notna().sum()), "marge": x.m_drin.dropna().astype(float).mean(), "marge_unter": x.m_unter.dropna().astype(float).mean(),
                     "marge_fuenf_werte": x.mb_drin.dropna().astype(float).mean(), "marge_gross": x.m_drin[x.gross.eq(True)].astype(float).mean(), "marge_klein": x.m_drin[x.gross.eq(False)].astype(float).mean()} \
            | {k: x[k].mean() for k in masse} | {"g" + k: x["g" + k].mean() for k in masse} | {"fehler_C": x.fehler_C.mean(), "fehler_A": x.fehler_A.mean()} | {"C_minus_" + a: np.percentile(v[boot].mean(1), [2.5, 97.5]) for a, v in diff.items()}
    t.attrs["f"] = None
    return out, f


# --- Stichprobe gegen die Rohfelder der SEC ----------------------------------------------------------------------------

def stichprobe(d: pd.DataFrame, kette: dict, anzahl: int = 30) -> list[dict]:
    import json

    from .werkzeug import holen, sec_kopf
    x = d[(d.umsatz >= MIO100) & d.jahr.between(2009, 2025) & d.sic.notna()]
    x = x[~x.sic.between(4900, 4999) & ~x.sic.between(6000, 6999)].sample(anzahl, random_state=4711)
    alt: dict[int, list] = {}
    for k, v in kette.items():
        alt.setdefault(v, []).append(k)
    erloes = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueGoodsNet"]
    out = []
    for z in x.itertuples():
        bestes = None
        for cik in [int(z.cik), *alt.get(z.cik, [])]:
            try:
                j = json.loads(holen(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", f"gegen_{cik}.json", sec_kopf()))
            except RuntimeError as e:
                print(cik, str(e)[-40:], flush=True)
                continue
            us = j["facts"].get("us-gaap", {})
            def posten(p):
                return [e for e in us.get(p, {}).get("units", {}).get("USD", []) if e["form"] in ("10-K", "10-K/A") and e["end"] == str(z.ende.date()) and "start" in e
                        and 350 <= (date.fromisoformat(e["end"]) - date.fromisoformat(e["start"])).days + 1 <= 380 and e["filed"] > e["end"]]
            alles = [(e["filed"], p, e["val"], e["start"], e["fy"], e["accn"]) for p in erloes for e in posten(p)]
            if not alles:
                continue
            erster = min(a[0] for a in alles)
            if bestes is None or erster < bestes["filed"]:
                da = [a for a in alles if a[0] == erster]
                gesamt = [a for a in da if a[1] != "SalesRevenueGoodsNet"] or da
                w = max(gesamt, key=lambda a: a[2])
                o = sorted((e["filed"], e["val"]) for e in posten("OperatingIncomeLoss"))
                bestes = {"cik": cik, "filed": erster, "posten": w[1], "umsatz": w[2], "start": w[3], "fy": w[4], "andere": {a[1][:30]: a[2] for a in da if a[2] != w[2]}, "op": o[0][1] if o else None, "op_filed": o[0][0] if o else None, "spaeter": sorted({a[2] for a in alles} - {a[2] for a in da})}
        jahr = z.ende.year - (z.ende.month <= 5)  # ohne die sieben Tage Spielraum
        if bestes is None:
            out.append({"name": z.name, "jahr": z.jahr, "fehlt": True})
            continue
        op = None if z.op != z.op else z.op
        out.append({"name": z.name[:28], "jahr": z.jahr, "ende": str(z.ende.date()), "tabelle": z.umsatz / 1e6, "roh": bestes["umsatz"] / 1e6, "posten": bestes["posten"][:34], "start": bestes["start"], "filed": bestes["filed"], "fy": bestes["fy"], "op": None if op is None else op / 1e6, "op_roh": None if bestes["op"] is None else bestes["op"] / 1e6,
                    "andere": {k: v / 1e6 for k, v in bestes["andere"].items()}, "spaeter": [v / 1e6 for v in bestes["spaeter"]][:3],
                    "ok_umsatz": bestes["umsatz"] == z.umsatz, "ok_op": bestes["op"] == op, "ok_datum": bestes["filed"] == str(z.eingereicht.date()), "ok_jahr": jahr == z.jahr})
    return out


def wie_lab(f: pd.DataFrame) -> dict:
    """CRPS im jährlichen Wachstum mit der Firmenauswahl des Labs: Marge im Startjahr positiv, mindestens ein Vorjahr. Mittel der beiden Startjahre."""
    x = f[f.op_da.astype(bool) & (f.k > 0)]
    sp = ["gC", "gB", "hMittel", "hMedian", "hPunkt", "h2Mittel", "h2Median"]
    je = x.groupby("s")[sp].mean()
    out = {"n": x.groupby("s").size().to_dict(), "band": x.assign(u=x.drin.astype(float)).groupby("s").u.mean().to_dict(), "band_marge": x[x.m_drin.notna()].assign(u=lambda t: t.m_drin.astype(float)).groupby("s").u.mean().to_dict(),
           "jahr1": x[x.j1_drin.notna()].assign(u=lambda t: t.j1_drin.astype(float)).groupby("s").u.mean().to_dict(), "jahr1_unter": x[x.j1_unter.notna()].assign(u=lambda t: t.j1_unter.astype(float)).groupby("s").u.mean().to_dict(),
           "crps": je.mean().to_dict(), "crps_je": {int(i): r.to_dict() for i, r in je.iterrows()}}
    cs, rng = x.cik.unique(), np.random.default_rng(99)
    for a in sp[1:]:
        w = x.assign(v=x.gC - x[a]).pivot(index="cik", columns="s", values="v").reindex(cs)
        z = [w.iloc[rng.integers(0, len(cs), len(cs))].mean().mean() for _ in range(1000)]
        out["C_minus_" + a] = [*np.percentile(z, [2.5, 97.5]), float(np.mean(np.array(z) < 0))]
    return out


def umsatzlaeufe(d: pd.DataFrame) -> dict:
    U = tafel(d, "umsatz")
    G = U / U.shift(1, axis=1) - 1
    med = {t: G.loc[start(d, t - 1), t].median() for t in range(2011, 2026)}
    n = lauf = 0
    fair = 0.0
    for s in range(2010, 2021):
        i, j = start(d, s, s + 5), range(s + 1, s + 6)
        g = G.loc[i, j].dropna()
        o = g.gt(pd.Series({t: med[t] for t in j}), axis=1)
        n, lauf, fair = n + len(g), lauf + int(o.all(axis=1).sum()), fair + len(g) * o.mean().prod()
    return {"n": n, "anteil": lauf / n, "fair": fair / n}


def repariert():
    """_nachfolger, wie es gemeint war: Sortieren und Entdoppeln steht im Original hinter dem Kommentarzeichen."""
    q = inspect.getsource(secdaten._nachfolger)
    neu = q.replace("verbinden.sort_values", "verbinden\n    m = m.sort_values")
    assert neu != q
    raum = dict(vars(secdaten))
    exec(neu, raum)
    return raum["_nachfolger"]


def lesarten(d: pd.DataFrame, f: pd.DataFrame) -> dict:
    """Urteilsfrage Nr. 15: Methode minus Vergleich A je Auswahl, Maßstab und Mitte, immer Mittel der beiden Startjahre. Dazu exakte Bänder ohne Zufallszahlen."""
    out = {}
    for auswahl, x in (("lab", f[f.op_da.astype(bool) & (f.k > 0)]), ("weit", f)):
        je = x.groupby("s")[["C", "B", "Amittel", "Amedian", "Apunkt", "gC", "gB", "hMittel", "hMedian", "hPunkt"]].mean().mean()
        out[auswahl] = {"log": {k: je[k] for k in ("C", "B", "Amittel", "Amedian", "Apunkt")}, "wachstum": {k: je[k] for k in ("gC", "gB", "hMittel", "hMedian", "hPunkt")}, "n": len(x)}
        drin = []
        for z in x.itertuples():
            i = int((z.u0 >= ZG).sum())
            zz = 0.0 if z.w is None or z.w != z.w else float(np.clip((100 * z.w - ZM[i]) / ZS[i], -2.5, 2.5))
            lo, hi = logfaktor(zehn(norm.cdf(.25 * zz + (1 - .0625) ** .5 * norm.ppf(np.array([.1, .9]))), z.u0, .92 if z.s == 2010 else 1.0))
            drin.append(lo <= z.y <= hi)
        out[auswahl]["band_exakt"] = x.assign(q=np.array(drin, float)).groupby("s").q.mean().to_dict()
    return out


def margen_nachher(d: pd.DataFrame) -> dict:
    M, out = tafel(d, "op") / tafel(d, "umsatz"), {}
    for s in (2010, 2015, 2020):
        x = M.loc[start(d, s, s + 5), [s - 1, s, s + 5]].dropna().set_axis(["v", "a", "e"], axis=1)
        rest = lambda nach: (lambda t: (x.e[t].median() - x.e.median()) / (x.a[t].median() - x.a.median()))(rankdata(x[nach], "ordinal") > .8 * len(x))
        y = M.loc[start(d, s, s + 5), [s, s + 5]].dropna().set_axis(["a", "e"], axis=1)
        k = pd.DataFrame({c: kappen(y[c]) for c in y})
        out[s] = {"n": len(x), "nach_startjahr": rest("a"), "nach_vorjahr": rest("v"), "pearson": k.a.corr(k.e), "pearson_ohne_unter_minus_50": k[(k.a > -.5) & (k.e > -.5)].corr().iloc[0, 1], "rang": rangkorr(y.a, y.e)}
    return out | {"mittel": {k: float(np.mean([out[s][k] for s in (2010, 2015, 2020)])) for k in ("nach_startjahr", "nach_vorjahr", "pearson", "pearson_ohne_unter_minus_50", "rang")}}


def rechnen() -> dict:
    d = secdaten.jahresdaten()
    n15, f = nr15(d)
    return {"urteil": "gegenprobe", "lesarten": lesarten(d, f), "margen_nachher": margen_nachher(d), "nr12": nr12(d), "umsatzlaeufe": umsatzlaeufe(d), "nr13": nr13(d), "nr15": n15, "wie_lab": wie_lab(f)}
