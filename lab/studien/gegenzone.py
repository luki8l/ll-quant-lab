"""Gegenrechnung zu Studie 14 (Zone kurz), nur nach REGELN.md geschrieben. Aus der Studie kommen nur die Lader für Listen, Firmenzuordnung und 8-K-Meldungen."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

TAGE = (5, 21, 63)
FREI = pd.DatetimeIndex(["2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06"])
L = np.log


# --- Daten je Aktie ---------------------------------------------------------------------------------------------------

def sauber(d: pd.DataFrame, tol: float = 1e-3) -> pd.Series:
    """Wahr, wenn die Kerze möglich ist: alles positiv, Eröffnung und Schluss zwischen Tief und Hoch."""
    ok = (d > 0).all(axis=1) & (d.High >= d.Low)
    return ok & (d[["Open", "Close"]].max(axis=1) <= d.High * (1 + tol)) & (d[["Open", "Close"]].min(axis=1) >= d.Low * (1 - tol))


def reaktion(zeiten: pd.Series, kal: pd.DatetimeIndex) -> list[int]:
    aus = set()
    for z in zeiten:
        tag = pd.Timestamp(z.date())
        i = kal.searchsorted(tag)                                  # erster Handelstag ab dem Meldetag
        if i < len(kal) and kal[i] == tag and z.hour >= 16:
            i += 1
        if 0 < i < len(kal) and (kal[i] - tag).days < 8:
            aus.add(int(i))
    return sorted(aus)


def je_aktie(b: pd.DataFrame, r: pd.DataFrame, kal: pd.DatetimeIndex, qt: list[int], ganz: pd.DatetimeIndex) -> dict[str, pd.Series]:
    """Alle Reihen einer Aktie auf dem gemeinsamen Kalender. b bereinigt, r nur Splits."""
    b = b[b.index.isin(kal)]
    b = b[sauber(b)]
    r = r.Close.reindex(b.index)
    q = pd.Series(False, kal)
    q.iloc[qt] = True
    q = q.reindex(b.index)
    ret = L(b.Close).diff()
    v = L(b.Open / b.Close.shift()) ** 2 + .5 * L(b.High / b.Low) ** 2 - (2 * L(2) - 1) * L(b.Close / b.Open) ** 2
    v = v.clip(lower=1e-8).where(ret.notna())
    k = (ret**2).where(~q).cumsum().ffill() / v.where(~q).cumsum().ffill()
    roh = v * k
    vor5 = roh.where(~q).rolling(5, min_periods=1).mean().shift().ffill()
    var = roh.where(~q, vor5)
    quot = (ret**2 / vor5).clip(upper=50).where(q)
    n = var.notna().cumsum()
    zeig = lambda s: s.reindex(kal).ffill().where(kal <= b.index[-1])
    # erwartete Termine: Reaktionstag + 364 Tage, auf +-3 Handelstage verteilt
    w = np.zeros(len(ganz) + 10)
    for i in qt:
        if kal[i] in b.index:
            j = ganz.searchsorted(kal[i] + pd.Timedelta(days=364))
            for m in range(j - 3, j + 4):
                if 0 <= m < len(w):
                    w[m] += 1 / 7
    aus = {"ret": ret.reindex(kal), "var": var.reindex(kal), "roh": roh.reindex(kal), "quot": quot.reindex(kal), "n": zeig(n.astype(float)), "lr": zeig(var.expanding().mean()),
           "log_r": zeig(L(r)), "sd63": zeig(ret.rolling(63).std())}
    for c in (1, 5, 25, 125):
        aus[f"g{c}"] = zeig(var.ewm(com=c).mean())
    cw = np.cumsum(w)
    for h in TAGE:
        i = np.arange(len(kal))
        aus[f"ne{h}"] = pd.Series(cw[np.minimum(i + h, len(cw) - 1)] - cw[i], kal)
    return aus


# --- Modell -----------------------------------------------------------------------------------------------------------

def kq(X: np.ndarray, Y: np.ndarray, gilt: np.ndarray, neu: np.ndarray, h: int, mindest: int) -> np.ndarray:
    """Koeffizienten je Schätztag aus allen Zeilen, deren Fenster am Schätztag vorbei ist. X: Tage x Aktien x Merkmale, hier schon über die gewünschten Aktien."""
    Xg, Yg = np.where(gilt[..., None], X, 0), np.where(gilt, Y, 0)
    XX, XY, N = np.cumsum(np.einsum("tai,taj->tij", Xg, Xg), 0), np.cumsum(np.einsum("tai,ta->ti", Xg, Yg), 0), np.cumsum(gilt.sum(1))
    B = np.full((len(neu), X.shape[-1]), np.nan)
    for j, t in enumerate(neu):
        if t - h >= 0 and N[t - h] >= mindest:
            B[j] = np.linalg.lstsq(XX[t - h], XY[t - h], rcond=None)[0]
    return B


def rechne(P: dict[str, pd.DataFrame], test: list[str], mitallen: bool = False, pooling: str = "tag", start: int = 500) -> dict:
    """Prognose, S, Fehlerquantile und Zonen für alle Tage. test: Aktien, aus denen gelernt wird."""
    sp = list(P["ret"].columns)
    kal, lern = P["ret"].index, np.array([mitallen or a in test for a in sp])
    T, A = P["ret"].shape
    lr, n = P["lr"], P["n"]
    reif = (n >= 250).to_numpy() & lr.notna().to_numpy()
    med = (P["var"] / lr).where(reif).loc[:, lern].median(axis=1)
    markt = med.rolling(5, min_periods=1).mean()
    X = np.stack([np.ones((T, A))] + [L(P[f"g{c}"] / lr).to_numpy() for c in (1, 5, 25, 125)] + [np.repeat(L(markt).to_numpy()[:, None], A, 1)], -1)
    reif &= np.isfinite(X).all(-1)
    # Faktor am Quartalstag, nur vergangene Termine
    qs, qn = P["quot"].fillna(0).cumsum(), P["quot"].notna().cumsum()
    alle = qs.loc[:, lern].sum(axis=1) / qn.loc[:, lern].sum(axis=1)
    eigen = (qs / qn).fillna(0)
    F = ((qn * eigen).add(8 * alle, axis=0)) / (qn + 8)
    neu = np.arange(start, T, 21)
    welcher = np.searchsorted(neu, np.arange(T), side="right") - 1
    out = {"kal": kal, "sp": sp, "F": F, "markt": markt}
    for h in TAGE:
        zv = P["var"].rolling(h, min_periods=max(1, h - 2)).mean().shift(-h)
        Y = L(zv / lr).to_numpy()
        gilt = reif & np.isfinite(Y)
        Bp = kq(X[:, lern], Y[:, lern], gilt[:, lern], neu, h, 5000)
        bt = np.where((welcher >= 0)[:, None], Bp[welcher], np.nan)
        prog = np.where(reif, np.exp(np.einsum("tai,ti->ta", np.nan_to_num(X), bt)), np.nan)
        Bi = np.stack([kq(X[:, [a]], Y[:, [a]], gilt[:, [a]], neu, h, 250) for a in range(A)], 1)
        bi = np.where((welcher >= 0)[:, None, None], Bi[welcher], np.nan)
        progi = np.where(reif, np.exp(np.einsum("tai,tai->ta", np.nan_to_num(X), bi)), np.nan)
        ne = P[f"ne{h}"].to_numpy()
        tage = h - ne + ne * F.to_numpy()
        S, Si = np.sqrt(prog * lr.to_numpy() * tage), np.sqrt(progi * lr.to_numpy() * tage)
        R = (P["log_r"].shift(-h) - P["log_r"]).to_numpy()
        Z = R / S
        # drei Gruppen: je Tag quer über die Lernaktien
        g = np.full((T, A), -1)
        for t in range(start, T):
            s = S[t, lern]
            s = s[np.isfinite(s)]
            if len(s) >= 9:
                g[t] = np.where(np.isfinite(S[t]), np.searchsorted(np.quantile(s, [1 / 3, 2 / 3]), np.nan_to_num(S[t])), -1)
        out[h] = {"prog": prog, "progi": progi, "S": S, "Si": Si, "R": R, "Z": Z, "g": g, "ne": ne, "ziel": zv.to_numpy(), "B": Bp[-1], "pooling": pooling, "lern": lern}
    return out


def grenzen(m: dict, h: int, t: int, p: tuple[float, float] = (.1, .9)) -> tuple[np.ndarray, np.ndarray]:
    """Untere und obere Log-Grenze aller Aktien am Tag t."""
    e = m[h]
    ab, bis = max(0, t - h - 2520 + 1), t - h + 1
    Z, S, g, lern = e["Z"][ab:bis][:, e["lern"]], e["S"][ab:bis][:, e["lern"]], e["g"][ab:bis][:, e["lern"]], e["lern"]
    ok = np.isfinite(Z)
    u, o = np.full(len(lern), np.nan), np.full(len(lern), np.nan)
    if e["pooling"] == "tag":
        gt, gv = e["g"][t], g
    else:                                                          # andere Lesart: Schwellen über alle vergangenen Fehler
        s = np.quantile(S[ok], [1 / 3, 2 / 3])
        gt, gv = np.where(np.isfinite(e["S"][t]), np.searchsorted(s, np.nan_to_num(e["S"][t])), -1), np.where(ok, np.searchsorted(s, np.nan_to_num(S)), -1)
    for k in range(3):
        q = np.quantile(Z[ok & (gv == k)], p)
        u, o = np.where(gt == k, q[0] * e["S"][t], u), np.where(gt == k, q[1] * e["S"][t], o)
    return u, o


def historie(logr: np.ndarray, h: int, t: int) -> tuple[np.ndarray, np.ndarray]:
    x = logr[max(0, t - 1250): t + 1][::-1][::h][::-1]
    d = np.diff(x, axis=0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return np.nanquantile(d, .1, axis=0), np.nanquantile(d, .9, axis=0)


# --- Messung ----------------------------------------------------------------------------------------------------------

def punkt(R, u, o):
    return (o - u) + 10 * np.maximum(u - R, 0) + 10 * np.maximum(R - o, 0)


def ziehe(W: int, laenge: float, zuege: int = 10000, saat: int = 7) -> np.ndarray:
    """Stationärer Block-Bootstrap: Häufigkeit jeder Woche je Zug."""
    rng = np.random.default_rng(saat)
    H = np.zeros((zuege, W), np.int32)
    for z in range(zuege):
        i = 0
        while i < W:
            s, l = rng.integers(W), min(rng.geometric(1 / laenge), W - i)
            np.add.at(H[z], (s + np.arange(l)) % W, 1)
            i += l
    return H


def messe(P: dict, m: dict, test: list[str]) -> dict:
    kal, sp = m["kal"], m["sp"]
    T = len(kal)
    jw = pd.Series(range(T), kal).groupby(kal.to_period("W-FRI")).last()
    wochen = [int(i) for i in jw if kal[i] >= pd.Timestamp("2018-06-01")]
    it = np.array([sp.index(a) for a in test])
    logr, sd, lr = P["log_r"].to_numpy(), P["sd63"].to_numpy(), P["lr"].to_numpy()
    aus = {}
    for h in TAGE:
        e, zeilen = m[h], []
        for t in [x for x in wochen if x + h < T]:
            u, o = grenzen(m, h, t)
            c = 1.2816 * sd[t] * h**.5
            hu, ho = historie(logr, h, t)
            R, nen = e["R"][t], np.sqrt(lr[t] * h)
            ok = np.isfinite(R + u + o + c + hu + ho)
            for a in it[ok[it]]:
                r, zz = R[a], [(u[a], o[a]), (-c[a], c[a]), (hu[a], ho[a])]
                zeilen.append([t, a, e["g"][t, a]] + [float(x <= r <= y) for x, y in zz] + [punkt(r, x, y) / nen[a] for x, y in zz] + [float(r < u[a]), float(r > o[a])])
        d = pd.DataFrame(zeilen, columns=["t", "a", "g", "tz", "tt", "th", "wz", "wt", "wh", "unten", "oben"])
        summe = d.groupby("t")[["tz", "tt", "wz", "wt", "wh"]].sum()
        summe["n"] = d.groupby("t").size()
        H = ziehe(len(summe), 26 if h == 63 else 13)
        B = pd.DataFrame(H @ summe.to_numpy(), columns=summe.columns)
        aus[h] = {"n": len(d), "wochen": len(summe), "von": str(kal[d.t.min()].date()), "bis": str(kal[d.t.max()].date()), "treffer": {"zone": d.tz.mean(), "taschenrechner": d.tt.mean(), "historie": d.th.mean()},
                  "winkler": {"zone": d.wz.mean(), "taschenrechner": d.wt.mean(), "historie": d.wh.mean()}, "besser_als_rechner": float((B.wz < B.wt).mean()), "besser_als_historie": float((B.wz < B.wh).mean()),
                  "treffer_90": list(np.quantile(B.tz / B.n, [.05, .95])), "unter": d.unten.mean(), "ueber": d.oben.mean(), "treffer_gruppe": d.groupby("g").tz.mean().to_dict(), "treffer_jahr": d.groupby(kal[d.t].year).tz.mean().to_dict()}
        # Verlustmaß des Papers
        ts = [x for x in wochen if x + h < T]
        roh = P["roh"].rolling(h, min_periods=h - 2).sum().shift(-h).to_numpy()
        r2 = (P["ret"] ** 2).rolling(h, min_periods=h - 2).sum().shift(-h).to_numpy()
        q = lambda y, f: y / f - np.log(y / f) - 1
        faelle = {"bereinigte_varianz": (e["ziel"], e["prog"] * lr, e["progi"] * lr, sd**2), "varianz_mit_quartalstagen": (roh, e["S"] ** 2, e["Si"] ** 2, h * sd**2), "renditen_quadriert": (r2, e["S"] ** 2, e["Si"] ** 2, h * sd**2)}
        aus[h]["qlike"] = {}
        for name, (y, *f) in faelle.items():
            Q = np.stack([q(y[ts][:, it], x[ts][:, it]) for x in f], -1)
            Q = Q[np.isfinite(Q).all(-1)]
            aus[h]["qlike"][name] = dict(zip(("gemeinsam", "je_aktie", "63_tage"), Q.mean(0).tolist())) | {"n": len(Q), "median": np.median(Q, 0).tolist()}
    return aus


def jetzt(P: dict, m: dict, aktien: list[str]) -> dict:
    t = len(m["kal"]) - 1
    aus = {}
    for a in aktien:
        if a not in m["sp"]:
            continue
        i = m["sp"].index(a)
        x = {"lr_jahr": float((P["lr"].iloc[t, i] * 252) ** .5), "sd63_jahr": float(P["sd63"].iloc[t, i] * 252**.5), "faktor": float(m["F"].iloc[t, i]), "tage": float(P["n"].iloc[t, i])}
        for h in TAGE:
            u, o = grenzen(m, h, t)
            x[str(h)] = {"unten": float(np.exp(u[i]) - 1), "oben": float(np.exp(o[i]) - 1), "S": float(m[h]["S"][t, i]), "ne": float(m[h]["ne"][t, i]), "g": int(m[h]["g"][t, i])}
        aus[a] = x
    return aus


# --- Laden und Ablauf -------------------------------------------------------------------------------------------------

def panel(roh: dict[str, tuple], kal: pd.DatetimeIndex) -> dict[str, pd.DataFrame]:
    zukunft = pd.bdate_range(kal[-1] + pd.Timedelta(days=1), periods=90)
    ganz = kal.append(zukunft[~zukunft.isin(FREI)])
    einzeln = {a: je_aktie(b, r, kal, q, ganz) for a, (b, r, q) in roh.items()}
    return {k: pd.DataFrame({a: e[k] for a, e in einzeln.items()}, index=kal) for k in next(iter(einzeln.values()))}


def laden() -> tuple[dict, pd.DatetimeIndex, list[str], list[str], dict]:
    from . import werkzeug as w
    from . import zone as s                                        # nur Lader

    kal = w.yahoo("SPY").loc["2005-01-01":].index
    (gross, ig), (klein, ik) = s.liste_gross(), s.liste_klein()
    boerse = {}
    for x in s.sec("https://www.sec.gov/files/company_tickers.json", "sec_company_tickers.json").values():
        boerse.setdefault(x["ticker"], x)
    roh, test, info = {}, [], {"gross": ig, "klein": ik, "fehlt": {}, "umbenannt": {}, "spaet": {}, "kaputte_zeilen": {}, "stunden": {}}
    auftraege = [(art, t, s.firma(t, *(gross if art == "gross" else klein)[t], boerse)) for art, t in s.ziehen(gross, klein)]
    auftraege += [("unsere", t, {"ticker": t, "cik": [boerse[t]["cik_str"]], "art": "gleich"}) for t in s.ZWANZIG]
    stunden = []
    for art, t, f in auftraege:
        if f["art"] not in ("gleich", "umbenannt", "neue Dachfirma"):
            info["fehlt"][t] = f["art"]
            continue
        y = f["ticker"]
        try:
            b, r = w.yahoo(y).loc["2005-01-01":], w.yahoo(y, False).loc["2005-01-01":]
        except RuntimeError as ex:
            info["fehlt"][t] = str(ex)
            continue
        if y in s.MANTEL:
            b, r = b.loc[s.MANTEL[y]:], r.loc[s.MANTEL[y]:]
        if f["art"] != "gleich":
            info["umbenannt"][t] = [y, f["art"], str(b.index[0].date())]
        if art != "unsere" and b.index[0] > pd.Timestamp("2018-06-01"):
            info["spaet"][t] = str(b.index[0].date())
        if n := int((~sauber(b)).sum()):
            info["kaputte_zeilen"][y] = n
        m = pd.concat([s.meldungen(c) for c in f["cik"]])
        m = m[[any(p.strip() == "2.02" for p in x) for x in m.punkte]]
        stunden += [(z.year, z.hour) for z in m.zeit]
        roh[y] = (b, r, reaktion(m.zeit, kal))
        if art != "unsere":
            test.append(y)
    st = pd.DataFrame(stunden, columns=["jahr", "stunde"])
    info["stunden"] = {str(k): v for k, v in (st.groupby("jahr").stunde.agg(lambda x: f"vor 9:30 {np.mean(x < 10):.2f}, 10-15 {np.mean((x >= 10) & (x < 16)):.2f}, ab 16 {np.mean(x >= 16):.2f}").to_dict()).items()}
    info["termine_je_jahr"] = {a: round(len(q) / max(1, len(b) / 252), 1) for a, (b, r, q) in roh.items() if not 3 <= len(q) / max(1, len(b) / 252) <= 5.5}
    info["test"], info["letzter_tag"] = len(test), str(kal[-1].date())
    info["enden_frueher"] = {a: str(b.index[-1].date()) for a, (b, r, q) in roh.items() if b.index[-1] < kal[-1]}
    return roh, kal, test, s.ZWANZIG, info


def paper(P: dict, m: dict, test: list[str], h: int = 21) -> dict:
    """QLIKE mit und ohne Angleichung des Niveaus (Faktor je Weg aus der Zeit vor Juni 2018), für drei Messgrößen, samt Bootstrap-Anteil gemeinsam besser als je Aktie."""
    kal, it = m["kal"], [m["sp"].index(a) for a in test]
    e, lr, sd, T = m[h], P["lr"].to_numpy(), P["sd63"].to_numpy(), len(kal)
    summe = lambda x: x.rolling(h, min_periods=h - 2).sum().shift(-h).to_numpy()
    wege = {"bereinigte_varianz": (e["ziel"], e["prog"] * lr, e["progi"] * lr, sd**2), "varianz_mit_quartalstagen": (summe(P["roh"]), e["S"] ** 2, e["Si"] ** 2, h * sd**2), "renditen_quadriert": (summe(P["ret"] ** 2), e["S"] ** 2, e["Si"] ** 2, h * sd**2)}
    jw = pd.Series(range(T), kal).groupby(kal.to_period("W-FRI")).last()
    ts = [int(i) for i in jw if kal[i] >= pd.Timestamp("2018-06-01") and i + h < T]
    grenze, aus = kal.searchsorted(pd.Timestamp("2018-06-01")) - h, {}
    for name, (y, *f) in wege.items():
        y, f = y[:, it], np.stack([x[:, it] for x in f], -1)
        ok = np.isfinite(y) & (y > 0) & (np.isfinite(f) & (f > 0)).all(-1)
        fak = np.array([(y[:grenze][ok[:grenze]] / f[:grenze, :, j][ok[:grenze]]).mean() for j in range(3)])
        for art, k in (("ohne_niveau", np.ones(3)), ("mit_niveau", fak)):
            v = y[ts][..., None] / (f[ts] * k)
            Q = np.where(ok[ts][..., None], v - np.log(np.where(v > 0, v, 1)) - 1, np.nan)
            H = ziehe(len(ts), 13)
            s, n = np.nansum(Q, 1), ok[ts].sum(1)
            B = (H @ s) / (H @ n)[:, None]
            jahr = kal[ts].year
            aus[f"{name}_{art}"] = {"gemeinsam_je_aktie_63": np.nanmean(Q, (0, 1)).tolist(), "gemeinsam_besser_als_je_aktie": float((B[:, 0] < B[:, 1]).mean()), "besser_als_63": float((B[:, 0] < B[:, 2]).mean()), "faktor": k.tolist(),
                                    "ohne_2020": np.nanmean(Q[jahr != 2020], (0, 1)).tolist()}
    return aus


def nach_sprung(P: dict, m: dict, test: list[str], h: int = 21) -> dict:
    """Wie gut ist die Zone, wenn in den letzten 21 Tagen ein Sprung ohne Quartalszahlen steckt (über vier bisherige Tagesschwankungen)?"""
    kal, it, T = m["kal"], [m["sp"].index(a) for a in test], len(m["kal"])
    gross = (P["ret"].abs() > 4 * P["sd63"].shift()) & P["quot"].isna()
    frisch = (gross.rolling(21).sum() > 0).to_numpy()
    jw = pd.Series(range(T), kal).groupby(kal.to_period("W-FRI")).last()
    z = []
    for t in [int(i) for i in jw if kal[i] >= pd.Timestamp("2018-06-01") and i + h < T]:
        u, o = grenzen(m, h, t)
        c, R = 1.2816 * P["sd63"].to_numpy()[t] * h**.5, m[h]["R"][t]
        z += [(frisch[t, a], u[a] <= R[a] <= o[a], abs(R[a]) <= c[a], o[a] - u[a], 2 * c[a]) for a in it if np.isfinite(R[a] + u[a] + c[a])]
    d = pd.DataFrame(z, columns=["frisch", "zone", "rechner", "breite", "breite_r"])
    return {str(k): x.drop(columns="frisch").astype(float).mean().to_dict() | {"n": len(x)} for k, x in d.groupby("frisch")}


def rechnen() -> dict:
    roh, kal, test, unsere, info = laden()
    spaet = [info["umbenannt"].get(t, [t])[0] for t in info["spaet"]]  # Kurse erst nach dem Stichtag: keine Testaktie
    test = [t for t in test if t not in spaet]
    roh = {t: x for t, x in roh.items() if t not in spaet}
    P = panel(roh, kal)
    m = rechne(P, test)
    aus = {"urteil": "gegenrechnung", "info": info, "messung": messe(P, m, test), "koeffizienten": {h: m[h]["B"].tolist() for h in TAGE}, "heute": jetzt(P, m, unsere),
           "paper": paper(P, m, test), "nach_sprung": nach_sprung(P, m, test), "termine_letztes_jahr": {a: [str(kal[i].date()) for i in roh[a][2] if kal[i] > kal[-1] - pd.Timedelta(days=366)] for a in unsere}}
    m2 = rechne(P, test, pooling="alle")
    aus["messung_gruppen_ueber_alles"] = {h: {k: x[k] for k in ("treffer", "winkler", "besser_als_rechner")} for h, x in messe(P, m2, test).items()}
    m3 = rechne(P, test, mitallen=True)
    aus["messung_mit_unseren_gelernt"] = {h: {k: x[k] for k in ("treffer", "winkler", "besser_als_rechner")} for h, x in messe(P, m3, test).items()}
    # NVDA ohne die zwei fraglichen Tage: Sprünge herausgenommen, alles andere gleich
    tage = [t for t in ("2026-11-20", "2026-11-23") if pd.Timestamp(t) in kal]
    if "NVDA" in roh and tage:
        faelle = {"ohne_beide_spruenge": tage, "ohne_20_11": tage[:1]}
        for name, weg in faelle.items():
            b, r, q = roh["NVDA"]
            if name == "ohne_beide_spruenge":                       # Renditen dieser Tage auf null: Kurse davor um den Sprung verschieben
                i = b.index.get_indexer(pd.DatetimeIndex(weg))
                fb, fr = b.Close.iloc[i[-1]] / b.Close.iloc[i[0] - 1], r.Close.iloc[i[-1]] / r.Close.iloc[i[0] - 1]
                b2, r2 = b.drop(b.index[i]).copy(), r.drop(r.index[i]).copy()
                b2.iloc[: i[0]] *= fb
                r2.iloc[: i[0]] *= fr
            else:
                b2, r2 = b.drop(pd.DatetimeIndex(weg)), r.drop(pd.DatetimeIndex(weg))
            P2 = panel(roh | {"NVDA": (b2, r2, q)}, kal)
            aus["nvda_" + name] = jetzt(P2, rechne(P2, test), ["NVDA"])["NVDA"]
    return aus
