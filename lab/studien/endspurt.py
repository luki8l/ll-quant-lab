"""Studie 26: Drehen die Verlierer des Tages in der letzten halben Stunde? Regeln: REGELN.md, Nr. 26."""
from __future__ import annotations

import concurrent.futures as cf
import io
from itertools import product

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w

DATEN = "https://huggingface.co/datasets/syncster-data/historical-market-data"
LISTE = "https://raw.githubusercontent.com/fja05680/sp500/master/sp500_ticker_start_end.csv"
VON, SUCHE_BIS, PRUEF_AB, BIS = "2016-01-04", "2019-12-31", "2020-01-02", "2026-10-23"
ZEITEN, AB, ANTEILE = (900, 930, 945), ("vortag", "eroeffnung"), (.10, .20)
VARIANTEN = list(product(ZEITEN, AB, ANTEILE))
EIN, AUS = 2e-4, 1e-4
SPLITS = np.array([2, 3, 4, 5, 8, 10, 15, 20, 1.5])
KURZ = pd.to_datetime(["2016-11-25", "2017-07-03", "2017-11-24", "2018-07-03", "2018-11-23", "2018-12-24", "2019-07-03", "2019-11-29", "2019-12-24", "2020-11-27", "2020-12-24", "2021-11-26",
                       "2022-11-25", "2023-07-03", "2023-11-24", "2024-07-03", "2024-11-29", "2024-12-24", "2025-07-03", "2025-11-28", "2025-12-24"])
WEG = list(range(899, 960, 5))
name = lambda v: f"{v[0] // 60}{v[0] % 60:02d}_{v[1]}_{round(v[2] * 100)}"


def marken(d: pd.DataFrame) -> pd.DataFrame:
    """Je Tag einer Aktie: Schluss, Eröffnung, letzter Kurs vor jeder Uhrzeit, Einstieg (Mittel der fünf Minuten danach), Ausstieg, Umsatz, Kurse für den Weg.
    d: tag, m (Minute in New York), open, close, volume, nur normale Handelszeit."""
    g = d.groupby("tag")
    aus = pd.DataFrame({"eroeffnung": g["open"].first(), "erste": g["m"].first(), "schluss": g["close"].last(), "umsatz": (d["close"] * d["volume"]).groupby(d["tag"]).sum()})
    spaet = d[d["m"] >= 955].groupby("tag")["close"].last()
    aus["ende"] = spaet
    for z in ZEITEN:
        v = d[(d["m"] < z) & (d["m"] >= z - 10)].groupby("tag")["close"].last()
        e = d[(d["m"] >= z) & (d["m"] < z + 5)].groupby("tag")["close"].agg(["mean", "size"])
        aus[f"vor{z}"], aus[f"ein{z}"] = v, e["mean"].where(e["size"] >= 3)
    p = d[d["m"].isin(WEG)].pivot_table(index="tag", columns="m", values="close")
    for m in WEG:
        aus[f"w{m}"] = p[m] if m in p else np.nan
    aus["vortag"] = aus["schluss"].shift(1)
    return aus


def split(vortag: pd.Series, eroeffnung: pd.Series) -> pd.Series:
    """True, wo der Sprung über Nacht wie ein Split aussieht."""
    q = (eroeffnung / vortag).to_numpy(float)
    gross = np.abs(np.log(q)) >= np.log(1.3)
    nah = np.min(np.abs(np.log(np.where(q > 1, q, 1 / q))[:, None] - np.log(SPLITS)[None, :]), axis=1) <= np.log(1.03)
    return pd.Series(gross & nah, vortag.index)


def mitglieder(liste: pd.DataFrame, tage: pd.DatetimeIndex) -> pd.DataFrame:
    """Tage mal Ticker, True wenn im Index."""
    m = pd.DataFrame(False, tage, sorted(liste["ticker"].unique()))
    for t, a, b in liste[["ticker", "start_date", "end_date"]].itertuples(index=False):
        m.loc[(tage >= a) & (tage <= (b if pd.notna(b) else tage[-1])), t] = True
    return m


def lade(pfad: str) -> pd.DataFrame:
    import requests

    for versuch in range(4):
        try:
            r = requests.get(f"{DATEN}/resolve/main/{pfad}", timeout=300)
            r.raise_for_status()
            break
        except Exception:  # noqa: BLE001
            if versuch == 3:
                raise
    d = pd.read_parquet(io.BytesIO(r.content), columns=["ts", "open", "close", "volume"])
    t = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
    d["tag"], d["m"] = t.dt.tz_localize(None).dt.normalize(), (t.dt.hour * 60 + t.dt.minute).astype(np.int16)
    d = d[(d["m"] >= 570) & (d["m"] < 960)].drop(columns="ts").sort_values(["tag", "m"])
    return marken(d).astype(np.float32)


def dateien() -> dict[str, str]:
    import requests

    aus, url = {}, "https://huggingface.co/api/datasets/syncster-data/historical-market-data/tree/main/data/stocks/1m?recursive=true&limit=1000"
    while url:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        aus |= {x["path"].split("/")[-1][:-8]: x["path"] for x in r.json() if x["type"] == "file"}
        url = r.links.get("next", {}).get("url")
    return aus


def tafel() -> tuple[dict[str, pd.DataFrame], pd.DataFrame, pd.DataFrame]:
    """Spalten je Merkmal (Tage mal Ticker), Mitglieder und Abdeckung je Jahr. Zwischenergebnis wird gespeichert."""
    lager = w.ORT / "endspurt_v1.parquet"
    liste = pd.read_csv(io.BytesIO(w.holen(LISTE, "sp500_start_ende.csv", tage=30)), parse_dates=["start_date", "end_date"])
    liste = liste[liste["end_date"].isna() | (liste["end_date"] >= VON)]
    if w.frisch(lager, 3):
        lang = pd.read_parquet(lager)
    else:
        da = dateien()
        ticker = sorted(set(liste["ticker"]) & set(da)) + ["SPY"]
        teile = {}
        with cf.ThreadPoolExecutor(6) as p:
            for t, x in zip(ticker, p.map(lambda t: lade(da[t]), ticker)):
                teile[t] = x
        lang = pd.concat(teile, names=["ticker", "tag"])
        lager.parent.mkdir(parents=True, exist_ok=True)
        lang.to_parquet(lager)
        print("Aktien mit Kursen", len(teile), flush=True)
    breit = {c: lang[c].unstack("ticker").sort_index().loc[VON:BIS] for c in lang.columns}
    tage = breit["ende"].index
    mit = mitglieder(liste, tage).reindex(columns=breit["ende"].columns, fill_value=False)
    alle = mitglieder(liste, tage).sum(axis=1)
    abdeckung = pd.DataFrame({"mitglieder": alle, "mit_kursen": mit.sum(axis=1)})
    return breit, mit, abdeckung


def gueltig(b: dict[str, pd.DataFrame], mit: pd.DataFrame) -> pd.DataFrame:
    ok = mit & b["vortag"].notna() & b["ende"].notna() & ~split(b["vortag"].stack(), b["eroeffnung"].stack()).unstack().reindex_like(mit).fillna(False).astype(bool)
    ok = ok.drop(columns="SPY", errors="ignore").reindex(columns=mit.columns, fill_value=False)
    tag_ok = (~ok.index.isin(KURZ)) & (ok.sum(axis=1) >= 100)
    return ok & np.asarray(tag_ok)[:, None]


def signal(b: dict[str, pd.DataFrame], ok: pd.DataFrame, v) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(Rendite bis zur Uhrzeit, Rendite vom Einstieg bis zum Ausstieg), nur wo gehandelt werden kann."""
    z, ab, _ = v
    basis = b["vortag"] if ab == "vortag" else b["eroeffnung"]
    r = b[f"vor{z}"] / basis - 1
    dann = b["ende"] / b[f"ein{z}"] - 1
    k = ok & r.notna() & dann.notna() & (b[f"vor{z}"] >= 5)
    return r.where(k), dann.where(k)


def seiten(r: pd.DataFrame, a: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Masken der Verlierer und Gewinner: schlechteste und beste a der handelbaren Aktien je Tag."""
    rang = r.rank(axis=1, pct=True, method="first")
    return rang <= a, rang > 1 - a


def tagesgewinn(r: pd.DataFrame, dann: pd.DataFrame, a: float, ein: float = EIN, aus: float = AUS) -> pd.DataFrame:
    """Je Tag: Verlierer, Gewinner (Mittel), Gewinn halb lang, halb kurz, vor und nach Kosten."""
    v, g = seiten(r, a)
    lang, kurz = dann.where(v).mean(axis=1), dann.where(g).mean(axis=1)
    brutto = (lang - kurz) / 2
    n = r.notna().sum(axis=1)
    x = pd.DataFrame({"verlierer": lang, "gewinner": kurz, "brutto": brutto, "netto": brutto - (ein + aus), "n": n}).fillna({"brutto": 0, "netto": 0})
    x.loc[n < 100, ["brutto", "netto"]] = 0
    return x


def sharpe(x) -> float:
    x = np.asarray(x, float)
    return float(x.mean() / x.std(ddof=1) * 252**.5) if len(x) > 2 and x.std() > 0 else float("nan")


def t_wert(y, lags: int = 10) -> float:
    """t-Wert des Mittels nach Newey-West."""
    u = np.asarray(y, float) - np.mean(y)
    v = u @ u
    for l in range(1, lags + 1):
        v += 2 * (1 - l / (lags + 1)) * (u[l:] @ u[:-l])
    return float(np.mean(y) / np.sqrt(v) * len(u)) if v > 0 else float("nan")


def kennzahlen(g: pd.Series) -> dict:
    t = [t_wert(g.to_numpy())]
    k = (1 + g).cumprod()
    ohne = g[g < g.quantile(.99)]
    return {"pro_jahr": float(g.mean() * 252), "sharpe": sharpe(g), "t": float(t[0]), "verlust": float((k / k.cummax() - 1).min()), "tage": int((g != 0).sum()), "ohne_beste": float(ohne.mean() * 252), "trefferquote": float((g[g != 0] > 0).mean())}


def auswerten(b: dict[str, pd.DataFrame], mit: pd.DataFrame, abdeckung: pd.DataFrame) -> dict:
    ok = gueltig(b, mit)
    such, pruef = slice(VON, SUCHE_BIS), slice(PRUEF_AB, BIS)
    erg, reihen = {}, {}
    for v in VARIANTEN:
        r, dann = signal(b, ok, v)
        reihen[v] = tagesgewinn(r, dann, v[2])
        erg[name(v)] = {"suche": kennzahlen(reihen[v]["netto"].loc[such]), "pruefung": kennzahlen(reihen[v]["netto"].loc[pruef])}
    sieger = max(VARIANTEN, key=lambda v: erg[name(v)]["suche"]["sharpe"])
    x = reihen[sieger].loc[pruef]
    g, p = x["netto"], erg[name(sieger)]["pruefung"]
    jahre = g.groupby(g.index.year).sum()
    kriterien = [
        {"text": "Tagesgewinn nach Kosten, t-Wert", "wert": p["t"], "grenze": 3, "erfuellt": bool(p["pro_jahr"] > 0 and p["t"] >= 3)},
        {"text": "Jahre im Plus von 2020 bis 2026 (nötig 5), dazu 2024 bis 2026 zusammen im Plus", "wert": int((jahre > 0).sum()), "grenze": 5, "erfuellt": bool((jahre > 0).sum() >= 5 and g.loc["2024":].sum() > 0)},
        {"text": "Gewinn pro Jahr ohne das beste Hundertstel der Tage", "wert": p["ohne_beste"], "grenze": 0, "erfuellt": bool(p["ohne_beste"] > 0)},
    ]
    urteil = "haelt" if all(k["erfuellt"] for k in kriterien) else "teils" if p["pro_jahr"] > 0 and p["t"] >= 2 else "kippt"
    r, dann = signal(b, ok, sieger)
    spy = (b["ende"]["SPY"] / b[f"ein{sieger[0]}"]["SPY"] - 1).reindex(g.index)
    nur_kauf = (x["verlierer"] - spy - 2 * (EIN + AUS)).where(x["n"] >= 100, 0).fillna(0)
    gross = b["umsatz"].rolling(21, min_periods=15).mean().shift(1)
    oben = gross.where(r.notna()).rank(axis=1, pct=True) > .5
    groesse = {n: kennzahlen(tagesgewinn(r.where(m), dann.where(m), sieger[2])["netto"].loc[pruef]) for n, m in (("gross", oben), ("klein", ~oben))}
    v, gw = seiten(r, sieger[2])

    def weg(maske):
        z = [b[f"w{m}"].where(maske).loc[pruef] for m in WEG]
        bezug = b[f"vor{sieger[0]}"].where(maske).loc[pruef] if sieger[0] in WEG else z[0]
        return [round(float(((q / z[0]) - 1).stack().mean() * 1e4), 2) for q in z] if bezug is not None else []

    monat = lambda s: [round(float(q), 5) for q in s.resample("ME").sum()]
    return {"urteil": urteil, "kriterien": kriterien, "kennzahlen": {
        "sieger": name(sieger), "varianten": erg, "rang": float(pd.Series({n: e["suche"]["sharpe"] for n, e in erg.items()}).corr(pd.Series({n: e["pruefung"]["sharpe"] for n, e in erg.items()}), method="spearman")),
        "pruefung": p, "brutto": kennzahlen(x["brutto"]), "doppelte_kosten": kennzahlen(x["brutto"] - 2 * (EIN + AUS)), "nur_verlierer_gegen_spy": kennzahlen(nur_kauf),
        "seiten_bp": {"verlierer": float(x["verlierer"].mean() * 1e4), "gewinner": float(x["gewinner"].mean() * 1e4), "spy": float(spy.mean() * 1e4)},
        "jahre": {str(j): float(s) for j, s in jahre.items()}, "groesse": groesse, "aktien_je_tag": float(x["n"].mean()),
        "schlechteste_tage": {str(t.date()): float(s) for t, s in g.nsmallest(5).items()}, "beste_tage": {str(t.date()): float(s) for t, s in g.nlargest(5).items()},
        "abdeckung": {str(j): [round(float(a.mitglieder.mean()), 1), round(float(a.mit_kursen.mean()), 1)] for j, a in abdeckung.groupby(abdeckung.index.year)}},
        "bild": {"weg_ab": "14:59", "minuten": WEG, "verlierer": weg(v), "gewinner": weg(gw), "datum": [str(t.date()) for t in g.resample("ME").sum().index], "netto": monat(g), "brutto": monat(x["brutto"])}}


def rechnen() -> dict:
    b, mit, abdeckung = tafel()
    e = auswerten(b, mit, abdeckung)
    return {"urteil": e.pop("urteil"), "von": PRUEF_AB, "bis": BIS} | e
