"""Studie 29: Fallen Aktien, aus denen Leerverkäufer schwer wieder herauskommen? Regeln: REGELN.md, Nr. 29."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w
from lab.studien.rueckprall import nw

B = "https://huggingface.co/datasets/syncster-data/historical-market-data/resolve/main/data/other"
VON, HALB, BIS = "2018-01-31", "2022-05-01", "2026-09-30"
HANDEL, LEIHE = 1e-3, .03
SPLITS = np.array([2, 3, 4, 5, 8, 10, 15, 20, 1.5])
KUERZEL = r"^[A-Z]{1,4}$|^[A-Z]{4}[A-QSTVX-Z]$"


def teile(ordner: str, n: int, spalten: list[str]) -> pd.DataFrame:
    return pd.concat([pd.read_parquet(io.BytesIO(w.holen(f"{B}/{ordner}/part-{i:04d}.parquet", f"hf_{ordner}_{i}.parquet", tage=30)), columns=spalten) for i in range(n)], ignore_index=True)


def tagesrenditen(close: pd.DataFrame, shares: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Tagesrenditen mit Split-Korrektur. close, shares: Tage mal Kürzel."""
    q = close / close.shift(1)
    r = q - 1
    x = q.to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        lq = np.abs(np.log(x))
    gross = np.argwhere(lq >= np.log(1.3))
    kand = [(t, j) for t, j in gross if np.min(np.abs(lq[t, j] - np.log(SPLITS))) <= np.log(1.03)]
    s = shares.to_numpy()
    n = 0
    for t, j in kand:
        vor = s[t - 1, j] if t > 0 else np.nan
        nach = s[t + 1:t + 131, j]
        if not np.isfinite(vor) or vor <= 0:
            continue
        ziel = 1 / x[t, j]
        if np.any(np.abs(nach / vor / ziel - 1) <= .15):
            k = SPLITS[np.argmin(np.abs(np.abs(np.log(x[t, j])) - np.log(SPLITS)))]
            faktor = k if x[t, j] < 1 else 1 / k
            r.iat[t, j] = x[t, j] * faktor - 1
            n += 1
    return r, n


def monatsenden(tage: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(pd.Series(tage, tage).groupby(tage.to_period("M")).max().to_numpy())


def gruppen(dtc: pd.Series, n: int = 10) -> pd.Series:
    return pd.qcut(dtc.rank(method="first"), n, labels=False)


def monat(r: pd.DataFrame, a: pd.Timestamp, b: pd.Timestamp) -> pd.Series:
    """Rendite je Aktie von Schluss a bis Schluss b, nach dem letzten Kurs Bargeld."""
    x = r.loc[(r.index > a) & (r.index <= b)]
    return (1 + x.fillna(0)).prod() - 1


def bilden(dtc: pd.Series, gewicht: pd.Series | None = None, n: int = 10) -> pd.Series:
    """Gewichte: Gruppe mit den wenigsten Eindeckungstagen +1, mit den meisten −1."""
    g = gruppen(dtc, n)
    lang, kurz = g.index[g == 0], g.index[g == n - 1]
    gw = pd.Series(1.0, dtc.index) if gewicht is None else gewicht.reindex(dtc.index).fillna(0)
    out = pd.Series(0.0, dtc.index)
    out[lang] = gw[lang] / gw[lang].sum()
    out[kurz] = -gw[kurz] / gw[kurz].sum()
    return out


def strategie(r: pd.DataFrame, signal: dict, mcap: dict, art: str = "gleich", leihe: float = LEIHE, handel: float = HANDEL, alle: dict | None = None) -> pd.DataFrame:
    """Je Monat: Gewinn nach Kosten, Kauf- und Verkaufsseite gegen alle Aktien, Zahl der Aktien. signal und mcap: Monatsende -> Series je Kürzel."""
    enden = sorted(signal)
    zeilen, alt = [], pd.Series(dtype=float)
    for a, b in zip(enden[:-1], enden[1:]):
        s = signal[a]
        if len(s) < 50:
            continue
        g = bilden(s, mcap[a] if art == "wert" else None)
        m = monat(r, a, b).reindex(g.index).fillna(0)
        lang, kurz = float((g.clip(lower=0) * m).sum()), float((-g.clip(upper=0) * m).sum())
        schnitt = float(m.mean())
        dreh = float(g.sub(alt.reindex(g.index).fillna(0), fill_value=0).abs().sum() + alt.drop(g.index, errors="ignore").abs().sum())
        netto = lang - kurz - dreh * handel - leihe / 12
        zeilen.append((b, lang - kurz, netto, lang - schnitt, schnitt - kurz, len(s), dreh))
        alt = g
    return pd.DataFrame(zeilen, columns=["monat", "brutto", "netto", "kauf", "verkauf", "aktien", "dreh"]).set_index("monat")


def kenn(g: pd.Series) -> dict:
    b, t = nw(g.to_numpy(), lags=3)
    k = (1 + g).cumprod()
    return {"pro_monat": float(g.mean()), "pro_jahr": float(g.mean() * 12), "sharpe": float(g.mean() / g.std() * 12**.5) if g.std() > 0 else float("nan"), "t": float(t[0]), "verlust": float((k / k.cummax() - 1).min()), "monate": int(len(g)), "treffer": float((g > 0).mean())}


def signale(si: pd.DataFrame, close: pd.DataFrame, mc: pd.DataFrame, enden: pd.DatetimeIndex, mindest: float = 5e8, spalte: str = "days_to_cover", aktien: pd.DataFrame | None = None) -> tuple[dict, dict]:
    """Je Monatsende: Eindeckungstage der zugelassenen Aktien und Börsenwert."""
    stich = np.sort(si["settlement"].unique())
    sig, gross = {}, {}
    si = si.set_index(["settlement", "symbol"]).sort_index()
    for e in enden:
        ok = stich[stich <= np.datetime64(e - pd.Timedelta(days=14))]
        if not len(ok):
            continue
        x = si.loc[ok[-1]]
        v = x[spalte] if spalte != "quote" else x["short_shares"] / aktien.loc[e].reindex(x.index)
        p, m = close.loc[e], mc.loc[e]
        zul = v.index[v.index.isin(p.index[(p >= 5) & (m >= mindest)]) & v.notna().to_numpy() & (x["avg_daily_volume"] > 0).to_numpy()]
        sig[e], gross[e] = v[zul].astype(float), m[zul].astype(float)
    return sig, gross


def faktoren(enden) -> pd.DataFrame | None:
    try:
        f = next(iter(w.french("F-F_Research_Data_5_Factors_2x3_CSV.zip").values()))
        m = next(iter(w.french("F-F_Momentum_Factor_CSV.zip").values()))
    except Exception as e:  # noqa: BLE001
        print("French fehlt:", str(e)[:200])
        return None
    x = f.join(m, how="inner") / 100
    x.index = x.index.to_period("M")
    return x


def auswerten(r: pd.DataFrame, sig: dict, gross: dict, fak: pd.DataFrame | None, extra: dict | None = None) -> dict:
    s = strategie(r, sig, gross)
    p = s.loc[VON:BIS]
    g = p["netto"]
    h = kenn(g)
    haelften = [float(g.loc[:HALB].iloc[:-1].mean() * 12), float(g.loc[HALB:].mean() * 12)]
    alpha = t_alpha = float("nan")
    if fak is not None:
        f = fak.reindex(g.index.to_period("M"))
        ok = f.notna().all(axis=1).to_numpy()
        b, t = nw(g.to_numpy()[ok], f.drop(columns=[c for c in f.columns if c == "RF"]).to_numpy()[ok], lags=3)
        alpha, t_alpha = float(b[0] * 12), float(t[0])
    kriterien = [
        {"text": "Monatsgewinn nach Kosten, t-Wert", "wert": h["t"], "grenze": 3, "erfuellt": bool(h["pro_jahr"] > 0 and h["t"] >= 3)},
        {"text": "Plus in beiden Hälften, schwächere Hälfte pro Jahr", "wert": min(haelften), "grenze": 0, "erfuellt": bool(min(haelften) > 0)},
        {"text": "Alpha gegen sechs Faktoren pro Jahr", "wert": alpha, "grenze": 0, "erfuellt": bool(alpha > 0)},
    ]
    urteil = "haelt" if all(k["erfuellt"] for k in kriterien) else "teils" if h["pro_jahr"] > 0 and h["t"] >= 2 else "kippt"
    k = {"haupt": h, "haelften": haelften, "alpha": alpha, "t_alpha": t_alpha, "vor_kosten": kenn(p["brutto"]),
         "kauf": kenn(p["kauf"]), "verkauf": kenn(p["verkauf"]), "aktien_je_monat": float(p["aktien"].mean()), "dreh_je_monat": float(p["dreh"].mean()),
         "wert": kenn(strategie(r, sig, gross, "wert").loc[VON:BIS, "netto"]), "ohne_leihe": kenn(strategie(r, sig, gross, leihe=0).loc[VON:BIS, "netto"]), "leihe_6": kenn(strategie(r, sig, gross, leihe=.06).loc[VON:BIS, "netto"]),
         "jahre": {str(j): float((1 + x).prod() - 1) for j, x in g.groupby(g.index.year)},
         "schlimm": {str(t.date())[:7]: float(x) for t, x in g.nsmallest(5).items()}, "beste": {str(t.date())[:7]: float(x) for t, x in g.nlargest(5).items()}}
    if "2021-01" in g.index.strftime("%Y-%m"):
        k["januar_2021"] = float(g.loc["2021-01"].iloc[0])
    for name, (sg, gr) in (extra or {}).items():
        k[name] = kenn(strategie(r, sg, gr).loc[VON:BIS, "netto"])
    kurve = lambda x: [round(float(v), 2) for v in (1 + x).cumprod() * 100]
    return {"urteil": urteil, "von": str(g.index[0].date()), "bis": str(g.index[-1].date()), "kriterien": kriterien, "kennzahlen": k,
            "bild": {"start": g.index[0].strftime("%Y-%m"), "netto": kurve(g), "kauf": kurve(p["kauf"]), "verkauf": kurve(p["verkauf"]), "gruppen": gruppenbild(r, sig)}}


def gruppenbild(r: pd.DataFrame, sig: dict) -> list[float]:
    """Mittlere Monatsrendite jeder der zehn Gruppen, gleich gewichtet, vor Kosten."""
    enden = sorted(sig)
    summe, n = np.zeros(10), 0
    for a, b in zip(enden[:-1], enden[1:]):
        if a < pd.Timestamp(VON) - pd.Timedelta(days=40) or b > pd.Timestamp(BIS) or len(sig[a]) < 50:
            continue
        g = gruppen(sig[a])
        m = monat(r, a, b).reindex(g.index).fillna(0)
        summe += m.groupby(g).mean().reindex(range(10)).fillna(0).to_numpy()
        n += 1
    return [round(float(x), 5) for x in summe / max(n, 1)]


def rechnen() -> dict:
    si = teile("short_interest", 33, ["settlement", "short_shares", "avg_daily_volume", "days_to_cover", "symbol"])
    si["settlement"] = pd.to_datetime(si["settlement"])
    si = si[si["symbol"].str.match(KUERZEL)].drop_duplicates(["settlement", "symbol"], keep="last")
    mc = teile("market_cap", 4, ["date", "close", "shares", "market_cap", "symbol"])
    mc["date"] = pd.to_datetime(mc["date"])
    mc = mc[mc["symbol"].str.match(KUERZEL)].drop_duplicates(["date", "symbol"], keep="last")
    close = mc.pivot(index="date", columns="symbol", values="close").sort_index()
    shares = mc.pivot(index="date", columns="symbol", values="shares").reindex_like(close).ffill()
    cap = mc.pivot(index="date", columns="symbol", values="market_cap").reindex_like(close)
    del mc
    r, n_split = tagesrenditen(close, shares)
    print("Kurse", close.shape, "Splits erkannt", n_split, "Leerverkauf", si.shape, flush=True)
    enden = monatsenden(close.index)
    sig, gross = signale(si, close, cap, enden)
    sig2, gross2 = signale(si, close, cap, enden, mindest=2e9)
    sig3, gross3 = signale(si, close, cap, enden, spalte="quote", aktien=shares)
    aus = auswerten(r, sig, gross, faktoren(enden), {"ab_2_mrd": (sig2, gross2), "quote": (sig3, gross3)})
    aus["kennzahlen"]["splits"] = n_split
    aus["kennzahlen"]["verschwunden"] = int(sum((close[c].last_valid_index() or close.index[0]) < close.index[-60] for c in set().union(*(set(v.index) for v in sig.values()))))
    return aus
