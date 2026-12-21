"""Gegenrechnung zu Nr. 38 (korrelation), nur nach REGELN.md: eigene Korrelationen aus rollenden Summen, eigenes Depot, eigene Kennzahlen."""
from __future__ import annotations

import numpy as np
import pandas as pd

from lab.studien.werkzeug import french, yahoo

SEKTOREN = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
ALLE_X = np.round(1 + .01 * np.arange(26), 2)  # 1,00 bis 1,25
BEREICH = ALLE_X[12:]  # 1,12 bis 1,25, 14 Werte
BP = 1e-4
SCHNITT = pd.Timestamp("1998-11-30")
VEROEFFENTLICHT = pd.Timestamp("2026-11-06")
LAGS = 6


# --- Daten ----------------------------------------------------------------------------------------------------------

def laden() -> tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series, list[str]]:
    """ETF-Renditen, SPY, zwölf Branchen von French, sein Markt (alles Dezimal) und Hinweise zu den Daten."""
    hin: list[str] = []
    px = {t: yahoo(t)["Close"] for t in [*SEKTOREN, "SPY"]}
    for t, s in px.items():
        if s.index.duplicated().any() or not s.index.is_monotonic_increasing:
            hin.append(f"{t}: doppelte oder ungeordnete Tage")
    p = pd.concat(px, axis=1, join="inner").sort_index()
    spy_tage = px["SPY"].index[(px["SPY"].index >= p.index[0]) & (px["SPY"].index <= p.index[-1])]
    fehlt = len(spy_tage) - len(p)
    hin.append(f"ETFs gemeinsam von {p.index[0]:%d.%m.%Y} bis {p.index[-1]:%d.%m.%Y}, {len(p)} Tage, {fehlt} SPY-Tage fehlen bei mindestens einem Sektor.")
    r = p.pct_change().iloc[1:]
    gross = float(r.abs().max().max())
    hin.append(f"Größte Tagesbewegung bei den ETFs: {gross:.3f}.")

    ind = french("12_Industry_Portfolios_daily_CSV.zip")
    k = [n for n in ind if "Value Weighted" in n]
    if not k:
        raise RuntimeError(f"Keine Tabelle mit Value Weighted: {list(ind)}")
    br = ind[k[0]]
    if br.shape[1] != 12:
        raise RuntimeError(f"{k[0]}: {br.shape[1]} Spalten statt 12")
    ff = french("F-F_Research_Data_Factors_daily_CSV.zip")
    fk = [n for n, v in ff.items() if "Mkt-RF" in v.columns and "RF" in v.columns][0]
    m = ff[fk]["Mkt-RF"] + ff[fk]["RF"]
    f = pd.concat([br, m.rename("markt")], axis=1, join="inner").sort_index()
    leer = int(f.isna().any(axis=1).sum())
    f = f.dropna()
    if f.index.duplicated().any():
        hin.append("French: doppelte Tage")
    hin.append(f"French ({k[0]}) von {f.index[0]:%d.%m.%Y} bis {f.index[-1]:%d.%m.%Y}, {len(f)} Tage, {leer} Tage mit Lücke entfernt, mittlere Marktrendite {f['markt'].mean():.4f} % pro Tag.")
    f = f / 100
    return r[SEKTOREN], r["SPY"], f.drop(columns="markt"), f["markt"], hin


# --- Rechenkern -----------------------------------------------------------------------------------------------------

def mittlere_korrelation(r: np.ndarray, n: int) -> np.ndarray:
    """Mittel der paarweisen Pearson-Korrelationen über die letzten n Zeilen, Zeile t eingeschlossen. Ganze Matrix je Fenster aus rollenden Summen, vorher nan."""
    T, N = r.shape
    x = r - r.mean(axis=0)  # ändert keine Korrelation, nur die Rundung wird kleiner
    s1 = np.vstack([np.zeros((1, N)), np.cumsum(x, axis=0)])
    s2 = np.concatenate([np.zeros((1, N, N)), np.cumsum(x[:, :, None] * x[:, None, :], axis=0)])
    a, b = s1[n:] - s1[:-n], s2[n:] - s2[:-n]
    kov = b - a[:, :, None] * a[:, None, :] / n
    sd = np.sqrt(np.einsum("tii->ti", kov))
    k = kov / (sd[:, :, None] * sd[:, None, :])
    o, u = np.triu_indices(N, 1)
    out = np.full(T, np.nan)
    out[n - 1:] = k[:, o, u].mean(axis=1)
    return out


def korrelationen(r: pd.DataFrame, kurz: int, lang: int) -> tuple[pd.Series, pd.Series]:
    a = r.to_numpy(float)
    return pd.Series(mittlere_korrelation(a, kurz), r.index), pd.Series(mittlere_korrelation(a, lang), r.index)


def anteil(kk: pd.Series, kl: pd.Series, xs) -> pd.Series:
    """Abgesicherter Anteil, beschlossen beim Schluss von t: Anteil der X mit Korrelation kurz > X mal Korrelation lang. nan ohne lange Korrelation."""
    gilt = kk.to_numpy()[:, None] > np.asarray(xs, float)[None, :] * kl.to_numpy()[:, None]
    h = gilt.mean(axis=1)
    h[np.isnan(kl.to_numpy())] = np.nan
    return pd.Series(h, kk.index)


def depot(rm: pd.Series, h: pd.Series, bp: float, von=None, bis=None) -> pd.DataFrame:
    """Tag s hält 1 minus den Anteil vom Schluss des Vortags im Markt, der Rest ist flach (0). Kosten bp auf jede Änderung des Anteils,
    gebucht am Tag, an dem der neue Anteil gilt; jedes Fenster startet ungesichert."""
    d = pd.DataFrame({"rm": rm, "halten": h.shift(1)}).dropna()
    if von is not None:
        d = d[d.index >= pd.Timestamp(von)]
    if bis is not None:
        d = d[d.index <= pd.Timestamp(bis)]
    if d.empty:
        return d
    w = d["halten"].diff()
    w.iloc[0] = d["halten"].iloc[0]
    d["wechsel"] = w.abs()
    kosten = bp * BP * d["wechsel"]
    d["depot"] = (1 - d["halten"]) * d["rm"] - kosten
    d["kurz"] = -d["halten"] * d["rm"] - kosten
    return d


def nw_ols(y: np.ndarray, x: np.ndarray, lags: int = LAGS) -> tuple[np.ndarray, np.ndarray]:
    """OLS mit Konstante, Koeffizienten und t-Werte mit Newey-West (Bartlett, ohne Kleinstichproben-Korrektur)."""
    X = np.column_stack([np.ones(len(y)), x])
    inv = np.linalg.inv(X.T @ X)
    b = inv @ X.T @ y
    g = X * (y - X @ b)[:, None]
    S = g.T @ g
    for l in range(1, lags + 1):
        G = g[l:].T @ g[:-l]
        S += (1 - l / (lags + 1)) * (G + G.T)
    return b, b / np.sqrt(np.diag(inv @ S @ inv))


def nw_mittel_t(x: np.ndarray, lags: int = LAGS) -> float:
    """t-Wert eines Mittels mit Newey-West, zum Vergleich."""
    e = x - x.mean()
    v = e @ e
    for l in range(1, lags + 1):
        v += 2 * (1 - l / (lags + 1)) * (e[l:] @ e[:-l])
    return float(x.mean() / np.sqrt(v / len(x) ** 2))


def sharpe(x: pd.Series) -> float:
    return float(x.mean() / x.std(ddof=1) * np.sqrt(252))


def werte(d: pd.DataFrame, spalte: str = "depot") -> dict:
    if d.empty:
        return {"tage": 0}
    rp, rm = d[spalte].to_numpy(), d["rm"].to_numpy()
    b, t = nw_ols(rp, rm)
    jahre = len(d) / 252
    return {"tage": len(d), "von": f"{d.index[0]:%Y-%m-%d}", "bis": f"{d.index[-1]:%Y-%m-%d}",
            "alpha_jahr": b[0] * 252, "beta": b[1], "t": t[0], "t_mittel_rest": nw_mittel_t(rp - b[1] * rm),
            "sharpe_depot": sharpe(d[spalte]), "sharpe_markt": sharpe(d["rm"]), "rendite_jahr": float(rp.mean() * 252),
            "anteil_mittel": float(d["halten"].mean()), "anteil_tage": float((d["halten"] > 0).mean()),
            "wechsel_jahr": float(d["wechsel"].sum() / jahre)}


def signaltage(d: pd.DataFrame) -> dict:
    """Marktrendite am Tag nach einem Signal (Anteil > 0) gegen die übrigen Tage, Welch und Newey-West."""
    s = (d["halten"] > 0).to_numpy()
    a, b = d["rm"].to_numpy()[s], d["rm"].to_numpy()[~s]
    welch = (a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    _, t = nw_ols(d["rm"].to_numpy(), s.astype(float))
    voll = (d["halten"] == 1).to_numpy()
    return {"n_signal": int(s.sum()), "n_rest": int((~s).sum()), "mittel_signal": float(a.mean()), "mittel_rest": float(b.mean()),
            "unterschied": float(a.mean() - b.mean()), "t_welch": float(welch), "t_nw": float(t[1]),
            "n_alle14": int(voll.sum()), "mittel_alle14": float(d["rm"].to_numpy()[voll].mean()) if voll.any() else None}


def je_x(rm: pd.Series, kk: pd.Series, kl: pd.Series, bp: float, bis=None) -> list[dict]:
    out = []
    for x in ALLE_X:
        w = werte(depot(rm, anteil(kk, kl, [x]), bp, bis=bis))
        out.append({"x": float(x), "sharpe_mit": w["sharpe_depot"], "sharpe_ohne": w["sharpe_markt"], "anteil_tage": w["anteil_tage"],
                    "alpha_jahr": w["alpha_jahr"], "t": w["t"]})
    return out


def abgleich(er: pd.DataFrame, spy: pd.Series) -> dict:
    """Nachtrag nach dem Vergleich: rollende Summen gegen Paar-für-Paar mit pandas, Tage mit anderem Anteil im Bereich."""
    out = {}
    for kurz, lang in ((20, 60), (10, 60), (60, 252)):
        a, b = korrelationen(er, kurz, lang)
        paar = lambda n: pd.concat([er[x].rolling(n).corr(er[y]) for i, x in enumerate(er) for y in list(er)[i + 1:]], axis=1).mean(axis=1, skipna=False)
        c, e = paar(kurz), paar(lang)
        h1, h2 = anteil(a, b, BEREICH), anteil(c, e, BEREICH)
        ok = h1.notna() & h2.notna()
        anders = ok & (h1 != h2)
        tage = []
        for t in h1.index[anders][:5]:
            r = er.loc[:t].tail(kurz)
            tage.append({"tag": f"{t:%Y-%m-%d}", "anteil_summen": h1[t], "anteil_paare": h2[t], "kurz_summen": a[t], "kurz_paare": c[t],
                         "lang_summen": b[t], "lang_paare": e[t], "verhaeltnis": a[t] / b[t],
                         "kleinste_schwankung": float(r.std().min()), "spy_folgetag": float(spy.shift(-1)[t])})
        out[f"{kurz}/{lang}"] = {"tage_anders": int(anders.sum()), "nur_summen_nan": int((h1.isna() & h2.notna()).sum()),
                                 "nur_paare_nan": int((h2.isna() & h1.notna()).sum()), "max_abw_kurz": float((a - c).abs().max()),
                                 "beispiele": tage}
    return out


# --- Studie ---------------------------------------------------------------------------------------------------------

def rechnen() -> dict:
    er, spy, fr, fm, hin = laden()
    ek, ekl = korrelationen(er, 20, 60)
    fk, fkl = korrelationen(fr, 20, 60)
    eh, fh = anteil(ek, ekl, BEREICH), anteil(fk, fkl, BEREICH)

    etf = {f"{bp}bp": werte(depot(spy, eh, bp)) for bp in (0, 2, 5)}
    alt = {f"{bp}bp": werte(depot(fm, fh, bp, bis=SCHNITT)) for bp in (0, 2, 5)}
    d_etf, d_alt = depot(spy, eh, 2), depot(fm, fh, 0, bis=SCHNITT)
    q1 = alt["0bp"]["alpha_jahr"] > 0 and alt["0bp"]["t"] >= 2
    q2 = etf["2bp"]["alpha_jahr"] > 0 and etf["2bp"]["t"] >= 2
    urteil = "haelt" if q1 and q2 else "teils" if q1 or q2 else "kippt"

    fenster = {}
    for kurz, lang in ((10, 60), (60, 252)):
        a, b = korrelationen(er, kurz, lang)
        c, e = korrelationen(fr, kurz, lang)
        fenster[f"{kurz}/{lang}"] = {"etf_2bp": werte(depot(spy, anteil(a, b, BEREICH), 2)), "etf_0bp": werte(depot(spy, anteil(a, b, BEREICH), 0)),
                                     "french_vor1998_0bp": werte(depot(fm, anteil(c, e, BEREICH), 0, bis=SCHNITT))}

    tabelle_etf, tabelle_alt = je_x(spy, ek, ekl, 0), je_x(fm, fk, fkl, 0, bis=SCHNITT)
    tabelle_etf_2bp = je_x(spy, ek, ekl, 2)
    im_bereich = [z["sharpe_mit"] for z in tabelle_etf if z["x"] >= 1.12]

    start = d_etf.index[0]
    nach = d_etf[d_etf.index > VEROEFFENTLICHT]
    nach_w = {"tage": len(nach), "anteil_mittel": float(nach["halten"].mean()) if len(nach) else None,
              "rendite_depot": float((1 + nach["depot"]).prod() - 1) if len(nach) else None,
              "rendite_spy": float((1 + nach["rm"]).prod() - 1) if len(nach) else None}

    neg = {"etf": int((ekl.dropna() <= 0).sum()), "french": int((fkl.dropna() <= 0).sum())}
    hin.append(f"Tage mit mittlerer 60-Tage-Korrelation höchstens null: ETFs {neg['etf']}, French {neg['french']}. Die Regel wird dort wörtlich angewandt.")

    kennzahlen = {
        "abgleich_paarweise": abgleich(er, spy),
        "frage1_french_vor1998": alt, "frage2_etf": etf,
        "signaltag": {"etf": signaltage(d_etf), "french_vor1998": signaltage(d_alt)},
        "absicherung_allein": {"etf_2bp": werte(d_etf, "kurz"), "french_vor1998_0bp": werte(d_alt, "kurz")},
        "fenster": fenster,
        "french_etfzeit": {f"{bp}bp": werte(depot(fm, fh, bp, von=start)) for bp in (0, 2)},
        "nach_veroeffentlichung_etf_2bp": nach_w,
        "je_x": {"etf_0bp": tabelle_etf, "etf_2bp": tabelle_etf_2bp, "french_vor1998_0bp": tabelle_alt},
        "paper": {"etf_sharpe_mit_bereich_min": min(im_bereich), "etf_sharpe_mit_bereich_max": max(im_bereich),
                  "etf_sharpe_spy": tabelle_etf[0]["sharpe_ohne"], "paper_mit": [.52, .60], "paper_spy": .52},
        "mittlere_korrelation_60": {"etf": float(ekl.mean()), "french": float(fkl.mean())},
    }
    kriterien = [
        {"text": "Frage 1, French vor 1998 ohne Kosten: Alpha pro Jahr über null", "wert": alt["0bp"]["alpha_jahr"], "grenze": 0, "erfuellt": alt["0bp"]["alpha_jahr"] > 0},
        {"text": "Frage 1: t-Wert des Alphas mindestens 2", "wert": alt["0bp"]["t"], "grenze": 2, "erfuellt": alt["0bp"]["t"] >= 2},
        {"text": "Frage 2, ETFs mit 2 Basispunkten: Alpha pro Jahr über null", "wert": etf["2bp"]["alpha_jahr"], "grenze": 0, "erfuellt": etf["2bp"]["alpha_jahr"] > 0},
        {"text": "Frage 2: t-Wert des Alphas mindestens 2", "wert": etf["2bp"]["t"], "grenze": 2, "erfuellt": etf["2bp"]["t"] >= 2},
    ]
    return {"urteil": urteil, "von": etf["2bp"]["von"], "bis": etf["2bp"]["bis"], "kriterien": kriterien, "kennzahlen": kennzahlen,
            "bild": {"x": [float(x) for x in ALLE_X], "sharpe_etf": [z["sharpe_mit"] for z in tabelle_etf],
                     "sharpe_french": [z["sharpe_mit"] for z in tabelle_alt]},
            "hinweise": hin}
