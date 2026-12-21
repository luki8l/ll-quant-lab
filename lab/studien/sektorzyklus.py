"""Nr. 37 Sektor-Zyklus: Wandert das Momentum der Sektoren durch den Monat? Regeln in REGELN.md, Nr. 37.

Vojtko und Dujava (2026, Quantpedia), Gegenstimme Sullivan, Timmermann und White (2001). Daten: bereinigte Tageskurse von
Yahoo für die neun Sektor-ETFs und SPY, davor die zwölf Branchen von Ken French. Im Ergebnis nur Kennzahlen."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import french, monatsenden, t_wert, yahoo

ETFS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
MARKT = "MARKT"
FENSTER = 252
ANZAHL = 3
KOSTEN = 0.0002  # pro Weg
KOSTEN_LISTE = (0.0, 0.0001, 0.0002, 0.0005)
ETF_START = pd.Timestamp("1998-12-22")
FRAGE1_ENDE = pd.Timestamp("1998-11-30")  # Monatsende vor dem ersten ETF-Tag
PAPER_ENDE = pd.Timestamp("2026-06-30")
# Tage relativ zu D: Bein 1 hält D+1, Bein 2 hält D+2 und D+3, Bein 3 hält D-9 bis D-5 (Einstieg beim Schluss D-10)
BEINE = {"bein1": "nach", "bein2": "nach", "bein3": "vor"}


def gewichte(R: pd.DataFrame, form: str, bein2_gedreht: bool = True) -> dict[str, np.ndarray]:
    """Gewichte je Tag und Anlage für jedes Bein. Zeile t ist die Position, die die Rendite von Tag t trägt (vom Schluss t-1 bis t).
    R hat die Anlagen und als letzte Spalte den Markt. form: lv (Gewinner gegen Verlierer) oder lm (Gewinner gegen Markt)."""
    n, k = R.shape
    anlagen = [c for c in R.columns if c != MARKT]
    im = R.columns.get_loc(MARKT)
    spalten = np.array([R.columns.get_loc(c) for c in anlagen])
    lr = np.log1p(R[anlagen]).rolling(FENSTER, min_periods=FENSTER).sum().to_numpy()
    enden = monatsenden(R.index)
    W = {b: np.zeros((n, k)) for b in BEINE}
    for z, i in enumerate(enden):
        werte = lr[i]
        ok = ~np.isnan(werte)
        if ok.sum() < 2 * ANZAHL:
            continue
        kand = np.flatnonzero(ok)
        reihe = kand[np.argsort(-werte[kand], kind="stable")]
        gew, verl = spalten[reihe[:ANZAHL]], spalten[reihe[-ANZAHL:]]
        mom = np.zeros(k)
        mom[gew] = 1 / ANZAHL
        if form == "lv":
            mom[verl] = -1 / ANZAHL
        else:
            mom[im] = -1.0
        if i + 1 < n:
            W["bein1"][i + 1] = mom
        for d in (2, 3):
            if i + d < n:
                W["bein2"][i + d] = -mom if bein2_gedreht else mom
        if z + 1 < len(enden):
            j = enden[z + 1]
            if j - 10 >= i + 3:
                W["bein3"][j - 9: j - 4] = mom
    return W


def reihe(R: pd.DataFrame, W: np.ndarray, kosten: float) -> pd.Series:
    """Tägliche Rendite nach Kosten. Gehandelt wird, wenn sich die Position von einem Tag zum nächsten ändert."""
    r = np.nan_to_num(R.to_numpy())
    brutto = (W * r).sum(axis=1)
    wechsel = np.abs(np.diff(W, axis=0, prepend=np.zeros((1, W.shape[1])))).sum(axis=1)
    return pd.Series(brutto - kosten * wechsel, index=R.index)


def umschlag(W: np.ndarray) -> np.ndarray:
    return np.abs(np.diff(W, axis=0, prepend=np.zeros((1, W.shape[1])))).sum(axis=1)


def werte(r: pd.Series) -> dict:
    r = r.dropna()
    if len(r) < 20:
        return {"tage": int(len(r))}
    wert = (1 + r).cumprod()
    s = r.std(ddof=1)
    return {"tage": int(len(r)), "rendite": float(wert.iloc[-1] ** (252 / len(r)) - 1), "schwankung": float(s * np.sqrt(252)),
            "sharpe": float(r.mean() / s * np.sqrt(252)) if s > 0 else 0.0, "max_verlust": float((wert / wert.cummax() - 1).min()),
            "t": t_wert(r.to_numpy()), "mittel_bp": float(r.mean() * 1e4)}


def lauf(R: pd.DataFrame) -> dict:
    """Alle Beine, beide Formen, alle Kosten. Die Reihen beginnen am Tag nach der ersten Rangliste."""
    aus = {}
    for form in ("lv", "lm"):
        W = gewichte(R, form)
        W["zusammen"] = W["bein1"] + W["bein2"] + W["bein3"]
        W["bein2_gleich"] = gewichte(R, form, bein2_gedreht=False)["bein2"]
        start = int(np.flatnonzero(np.abs(W["zusammen"]).sum(axis=1) > 0)[0])
        for b, w in W.items():
            for kk in KOSTEN_LISTE:
                aus[(form, b, kk)] = reihe(R, w, kk).iloc[start:]
            u = pd.Series(umschlag(w), index=R.index).iloc[start:]
            aus[(form, b, "umschlag")] = u
            aus[(form, b, "dabei")] = pd.Series(np.abs(w).sum(axis=1) > 0, index=R.index).iloc[start:]
    return aus


def schwelle(brutto: pd.Series, u: pd.Series) -> float:
    """Kosten pro Weg in Basispunkten, bei denen die mittlere Tagesrendite null wird."""
    return float(brutto.mean() / u.mean() * 1e4) if u.mean() > 0 else float("nan")


def bericht(a: dict, ab=None, bis=None) -> dict:
    """Kennzahlen für einen Zeitraum, alle Beine und Formen."""
    def schnitt(x: pd.Series) -> pd.Series:
        if ab is not None:
            x = x[x.index >= ab]
        if bis is not None:
            x = x[x.index <= bis]
        return x
    out = {}
    for form in ("lv", "lm"):
        for b in ("bein1", "bein2", "bein3", "zusammen", "bein2_gleich"):
            brutto = schnitt(a[(form, b, 0.0)])
            u = schnitt(a[(form, b, "umschlag")])
            out[f"{form}_{b}"] = {**{f"k{int(round(kk * 1e4))}": werte(schnitt(a[(form, b, kk)])) for kk in KOSTEN_LISTE},
                                  "schwelle_bp": schwelle(brutto, u), "umschlag_jahr": float(u.mean() * 252),
                                  "dabei": float(schnitt(a[(form, b, "dabei")]).mean())}
    if len(schnitt(a[("lv", "zusammen", 0.0)])):
        x = schnitt(a[("lv", "zusammen", 0.0)])
        out["von"], out["bis"] = str(x.index[0].date()), str(x.index[-1].date())
    return out


def jahrzehnte(x: pd.Series) -> dict:
    d = (x.index.year // 10) * 10
    return {f"{j}er": {"mittel_jahr": float(x[d == j].mean() * 252), "t": t_wert(x[d == j].to_numpy()), "tage": int((d == j).sum())} for j in sorted(set(d))}


def etf_daten() -> pd.DataFrame:
    c = pd.DataFrame({e: yahoo(e)["Close"] for e in ETFS + ["SPY"]}).sort_index()
    c = c[c.index >= ETF_START].dropna()
    R = c.pct_change().iloc[1:]
    return R.rename(columns={"SPY": MARKT})


def french_daten() -> pd.DataFrame:
    ind = french("12_Industry_Portfolios_daily_CSV.zip")
    vw = next(v for k, v in ind.items() if "Value Weighted" in k) / 100
    f = next(iter(french("F-F_Research_Data_Factors_daily_CSV.zip").values())) / 100
    R = vw.copy()
    R[MARKT] = (f["Mkt-RF"] + f["RF"]).reindex(R.index)
    return R.dropna()


def rechnen() -> dict:
    E, F = etf_daten(), french_daten()
    e, f = lauf(E), lauf(F)
    frage1 = bericht(f, bis=FRAGE1_ENDE)
    etf_alles = bericht(e)
    z1, z2 = frage1["lv_zusammen"]["k0"], etf_alles["lv_zusammen"]["k2"]
    f1 = bool(z1["mittel_bp"] > 0 and z1["t"] >= 2)
    f2 = bool(z2["mittel_bp"] > 0 and z2["t"] >= 2)
    urteil = "haelt" if f1 and f2 else ("teils" if f1 or f2 else "kippt")
    ze, zf = e[("lv", "zusammen", 0.0)], f[("lv", "zusammen", 0.0)]
    gemeinsam = ze.index.intersection(zf.index)
    korr = {b: float(np.corrcoef(e[("lv", b, 0.0)].reindex(gemeinsam), f[("lv", b, 0.0)].reindex(gemeinsam))[0, 1]) for b in ("bein1", "bein2", "bein3", "zusammen")}
    return {
        "urteil": urteil, "von": str(zf.index[0].date()), "bis": str(ze.index[-1].date()),
        "kriterien": [
            {"text": "Branchen von French 1927 bis 1998, ohne Kosten: mittlere Tagesrendite über null, t ≥ 2", "wert": z1["t"], "grenze": 2.0, "erfuellt": f1},
            {"text": "Neun Sektor-ETFs bis heute, 2 Basispunkte pro Weg: mittlere Tagesrendite über null, t ≥ 2", "wert": z2["t"], "grenze": 2.0, "erfuellt": f2},
        ],
        "kennzahlen": {
            "french_vor_etf": frage1, "etf_alles": etf_alles, "etf_bis_paper": bericht(e, bis=PAPER_ENDE), "etf_nach_paper": bericht(e, ab=PAPER_ENDE + pd.Timedelta(days=1)),
            "french_etf_zeit": bericht(f, ab=ETF_START), "korrelation_etf_french": korr, "kosten_bp": KOSTEN * 1e4,
            "french_bis": str(F.index[-1].date()), "etf_von": str(E.index[0].date()),
            "paper": {"lv_zusammen": {"rendite": .0599, "sharpe": .55}, "lm_zusammen": {"rendite": .0377, "sharpe": .54}, "lv_bein1": {"sharpe": .42}, "lv_bein2": {"sharpe": .46}, "lv_bein3": {"sharpe": .32}},
        },
        "bild": {"jahrzehnte_french": jahrzehnte(zf), "jahrzehnte_etf": jahrzehnte(ze)},
        "hinweise": ["Nur Kennzahlen, keine Kurse oder Reihen.", "Die Branchen von French konnte man vor 1993 nicht als Fonds kaufen. Frage 1 prüft, ob es das Muster gab, nicht ob man es handeln konnte.",
                     "Die Gewichte bleiben innerhalb eines Beins gleich. Das kleine Nachjustieren dafür ist in den Kosten nicht eingerechnet."],
    }
