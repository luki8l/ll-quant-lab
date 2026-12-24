"""Nr. 52, Rausgeworfen: Lohnt es sich, zu kaufen, was aus dem S&P 500 fliegt? Regeln in REGELN.md, Nr. 52.

Arnott, Brightman, Kalesnik, Wu (2023), Gegenstimme Greenwood, Sammon (2025). Liste: fja05680/sp500 (MIT), Auszug in rauswurf_liste.csv.
Kurse: Minutenkurse aus mito0o852/OHLCV-1m, dazu Yahoo, wo es dieselbe Aktie noch gibt. Im Ergebnis stehen nur Renditen, keine Kurse."""
from __future__ import annotations

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from . import werkzeug as w
from .uebernahme import monat, regression

LISTE = Path(__file__).with_name("rauswurf_liste.csv")
NACHFOLGER = {"CD": ("CAR", "2006-09-05", 10)}  # Cendant heißt seit September 2006 Avis Budget, zehn Aktien wurden zu einer
RAUS = ("market cap", "domicile", "bankruptcy")
VOR, JAHR, WEIT, KOSTEN, TOT = 60, 252, 1260, .002, 2.0
HAND = {  # von Hand geprüft: kleine Splits und Abspaltungen, bei denen der Kurs fällt, ohne dass jemand etwas verliert
    "NSI": {"2001-12-03": 1 / 7}, "CNXT": {"2002-06-26": 1 / 3}, "MDR": {"2006-06-01": 2 / 3, "2007-09-11": 1 / 2}, "UN": {"2006-05-25": 1 / 3}, "CD": {"2006-08-01": 1 / 6}, "NCR": {"2007-10-01": 1 / 2}, "TIN": {"2007-12-31": 2 / 3}, "STR": {"2010-07-01": 1 / 3},
    "TYC": {"2012-10-01": 1 / 2}, "DF": {"2013-05-24": 1 / 2, "2013-08-27": 2.0}, "SLM": {"2014-05-01": 1 / 3}, "FCPT": {"2016-01-14": 2 / 3}, "OKE": {"2001-06-12": 1 / 2}, "BGG": {"2004-11-10": 1 / 2},
    "BVSN": {"2002-08-27": 9.0}, "PALM": {"2002-11-12": 20.0}, "AMCC": {"2008-01-10": 4.0}, "BTU": {"2015-10-01": 15.0}, "FTR": {"2017-07-10": 15.0}, "WIN": {"2015-04-27": 0.0}, "CHK": {"2020-04-15": 200.0}}  # Zusammenlegungen mit dem genauen Verhältnis. 0: Abspaltung und Zusammenlegung am selben Tag, der Tag zählt als null
AB, SPAETER, FRISCH = pd.Period("2002-01"), pd.Period("2010-01"), pd.Period("2016-01")


# --- Kurse --------------------------------------------------------------------------------------------------------------

def roh(l: pd.DataFrame, bis: str = "2026-03") -> dict[str, pd.DataFrame]:
    """Schluss und Umsatz je Kürzel für alle Monate rund um seine Änderungen."""
    je: dict[str, set] = {}
    for x in l.itertuples():
        ende = x.date + pd.Timedelta(days=1860 if x.action == "remove" else 400)
        for m in pd.period_range(x.date - pd.Timedelta(days=100), min(ende, pd.Period(bis).end_time), freq="M"):
            je.setdefault(str(m), {"SPY"}).update({x.ticker, NACHFOLGER.get(x.ticker, (x.ticker,))[0]})
    with ThreadPoolExecutor(3) as ex:
        a = pd.concat(ex.map(lambda m: monat(m, sorted(je[m]), "rw_kurse"), sorted(je)), ignore_index=True)
    a["tag"] = pd.to_datetime(a["tag"])
    return {k: x.drop_duplicates("tag").set_index("tag")[["close", "dollar"]].sort_index() for k, x in a.groupby("ticker")}


def yahoo_alle(kuerzel: list[str]) -> dict[str, pd.Series]:
    """Bereinigte Schlusskurse (Dividenden und Splits) aller Kürzel, die Yahoo heute noch kennt."""
    import yfinance as yf

    p = w.ORT / "rw_yahoo.parquet"
    if not w.frisch(p, 20):
        t = []
        for i in range(0, len(kuerzel), 80):
            d = yf.download(kuerzel[i: i + 80], start="2000-06-01", auto_adjust=True, progress=False, threads=6, group_by="ticker")
            t += [d[k]["Close"].dropna().rename(k) for k in kuerzel[i: i + 80] if k in d.columns.get_level_values(0)]
        a = pd.concat([x.to_frame("close").assign(ticker=x.name).rename_axis("tag").reset_index() for x in t if len(x)])
        a["tag"] = pd.DatetimeIndex(a["tag"]).tz_localize(None).normalize()
        p.parent.mkdir(parents=True, exist_ok=True)
        a.to_parquet(p)
    a = pd.read_parquet(p)
    return {k: x.set_index("tag")["close"].sort_index() for k, x in a.groupby("ticker")}


def ist_split(r: float, umsatz: float) -> float | None:
    """Zusammenlegung: Der Kurs springt über Nacht auf mindestens das 2,6-Fache, nahe an einem ganzen Vielfachen ab drei. So weit steigt keine Aktie aus dem S&P 500 von selbst.
    umsatz: Umsatz in Dollar im Verhältnis zum Median der 20 Tage davor. Kleinere Sprünge stehen in HAND, weil in der Krise 2008 echte Kursstürze wie Splits aussahen (Nachtrag 1)."""
    g = float(round(r))
    return g if r >= 2.6 and abs(r / g - 1) <= .25 and umsatz < 12 else None


def entsplitten(c: pd.DataFrame, hand: dict[str, float] | None = None) -> tuple[pd.Series, list]:
    """Splits und Abspaltungen herausrechnen, damit nur echte Kursänderungen übrig bleiben."""
    p, d = c["close"].to_numpy(float).copy(), c["dollar"].to_numpy(float)
    funde = []
    for i in range(1, len(p)):
        tag = str(c.index[i].date())
        r = c["close"].iat[i] / c["close"].iat[i - 1]
        g = (r if hand[tag] == 0 else hand[tag]) if hand and tag in hand else ist_split(r, d[i] / np.median(d[max(0, i - 20): i]))
        if g:
            p[:i] *= g
            funde.append((tag, round(float(g), 4)))
    return pd.Series(p, c.index), funde


def dieselbe(vorher: float, nachher: float, tage: int) -> bool:
    """Nachtrag 1: Die Nasdaq hängt nach einer Zusammenlegung 20 Handelstage lang ein D ans Kürzel. Kehrt es nach höchstens 25 Tagen zu einem passenden Kurs zurück, ist es dieselbe Aktie."""
    r = nachher / vorher
    return tage <= 25 and (.6 <= r <= 1.6 or (r >= 2.6 and abs(r / round(r) - 1) <= .25))


def verlauf(tag: pd.Timestamp, c: pd.DataFrame | None, y: pd.Series | None, kal: pd.DatetimeIndex, hand: dict | None = None) -> tuple[dict | None, str]:
    """Bereinigte Kurse vom 60. Tag vor bis zum 1.260. Tag nach der Änderung. `ende`: letzter Platz mit Kurs, wenn die Aktie danach verschwindet."""
    if tag not in kal:
        return None, "kein Handelstag"
    i = kal.get_loc(tag)
    if c is None or tag not in c.index:
        return None, "am ersten Tag kein Börsenkurs mehr"
    t = kal[max(0, i - VOR): i + WEIT + 1]
    n = i - max(0, i - VOR)
    s = c["close"].reindex(t)
    da = np.flatnonzero(s.notna().to_numpy())
    nach = da[da >= n]
    werte = s.to_numpy(float)
    luecke = [u for u in np.flatnonzero(np.diff(nach) > 10) if not dieselbe(werte[nach[u]], werte[nach[u + 1]], nach[u + 1] - nach[u])]
    letzter = nach[luecke[0]] if luecke else nach[-1]
    vorn = da[da < n]
    bruch = np.flatnonzero(np.diff(np.r_[vorn, n]) > 10)
    erster = vorn[bruch[-1] + 1] if len(bruch) and bruch[-1] + 1 < len(vorn) else n if len(bruch) else vorn[0] if len(vorn) else n
    stueck = c.reindex(t[erster: letzter + 1]).dropna()
    p, splits = entsplitten(stueck, hand)
    p, quelle = p.reindex(t).ffill().to_numpy(float, copy=True), "roh"
    p[letzter + 1:] = np.nan
    if y is not None:
        q = y.reindex(t)
        a, b = pd.Series(p, t).pct_change(fill_method=None), q.pct_change(fill_method=None)
        x = pd.concat([a, b], axis=1).iloc[: n + JAHR + 1].dropna()
        x = x[(x.abs() < .3).all(axis=1)]
        if len(x) >= 60 and x.corr().iloc[0, 1] >= .95 and pd.notna(q.iloc[n]) and q.iloc[n: letzter + 1].notna().mean() > .98:
            p, quelle = q.ffill().to_numpy(float, copy=True), "yahoo"
            z = np.flatnonzero(q.notna().to_numpy())
            p[max(letzter, z[-1]) + 1:] = np.nan
            letzter = max(letzter, z[-1])
    weg = letzter < len(t) - 1 and len(kal[kal > t[letzter]]) > 10
    voll = np.full(VOR + WEIT + 1, np.nan)
    voll[VOR - n: VOR - n + len(p)] = p
    j = VOR - n + letzter
    return {"i": i, "p": voll, "letzter": int(j), "weg": bool(weg), "tot": bool(weg and stueck["close"].iloc[-1] < TOT), "quelle": quelle, "splits": splits}, ""


def sammeln(l: pd.DataFrame, k: dict, y: dict, kal: pd.DatetimeIndex) -> tuple[pd.DataFrame, Counter]:
    z, g = [], Counter()
    for x in l.itertuples():
        v, warum = verlauf(x.date, k.get(x.ticker), y.get(x.ticker), kal, HAND.get(x.ticker))
        g[warum or "gekauft"] += 1
        if v is not None:
            z.append({"sym": x.ticker, "firma": x.company, "tag": x.date, "grund": x.reason, **v})
        elif x.action == "remove":
            print("nicht kaufbar:", x.ticker, x.date.date(), x.reason, warum, flush=True)
    return pd.DataFrame(z), g


# --- Rechnen ------------------------------------------------------------------------------------------------------------

def strecke(x, halten: int, verzug: int, totalverlust: bool) -> np.ndarray | None:
    """Tagesrenditen vom Tag nach dem Kauf bis zum Verkauf."""
    a = VOR + verzug
    if a > x.letzter or not np.isfinite(x.p[a]):
        return None
    if a == x.letzter:  # am Kauftag zum letzten Mal gehandelt, wie Lehman, Delphi und Dana (Nachtrag 1)
        return np.array([-1.0 if x.tot and totalverlust else 0.0]) if x.weg else None
    p = x.p[a: min(a + halten, x.letzter) + 1]
    r = p[1:] / p[:-1] - 1
    if x.tot and totalverlust and a + halten >= x.letzter:
        r[-1] = -1.0
    return r


def depot(e: pd.DataFrame, kal: pd.DatetimeIndex, halten: int = JAHR, verzug: int = 0, kosten: float = KOSTEN, totalverlust: bool = True) -> tuple[pd.Series, pd.Series, pd.DataFrame]:
    """Je Monat der Mittelwert aller Aktien im Depot, jeder Monat neu verteilt. Dazu die Zahl der Aktien und je Aktie die ganze Rendite."""
    mon = kal.to_period("M")
    teile, je = [], []
    for x in e.itertuples():
        r = strecke(x, halten, verzug, totalverlust)
        if r is None or not len(r):
            continue
        r = r.copy()
        fertig = x.weg and VOR + verzug + halten >= x.letzter or x.letzter >= VOR + verzug + halten
        r[0] = (1 + r[0]) * (1 - kosten) - 1
        if fertig:
            r[-1] = (1 + r[-1]) * (1 - kosten) - 1
        s = x.i + verzug + 1
        teile.append(pd.Series(1 + r).groupby(mon[s: s + len(r)]).prod() - 1)
        je.append({"nr": x.Index, "rendite": float(np.prod(1 + r) - 1), "fertig": bool(fertig), "tage": len(r)})
    m = pd.concat(teile, axis=1)
    return m.mean(axis=1).sort_index(), m.notna().sum(axis=1).sort_index(), pd.DataFrame(je).set_index("nr")


def kennzahlen(m: pd.Series, f: pd.DataFrame, faktoren: tuple = ("mkt", "smb", "hml")) -> dict:
    d = pd.concat([m.rename("r"), f], axis=1).dropna()
    x = d["r"] - d["rf"]
    k = regression(x.to_numpy(), d[list(faktoren)].to_numpy())
    g = lambda s: float((1 + s).prod() ** (12 / len(d)) - 1)
    kum = (1 + d["r"]).cumprod()
    iwn, spy = d["r"] - d["iwn"], d["r"] - d["spy"]
    return {"von": str(d.index[0]), "bis": str(d.index[-1]), "monate": int(len(d)), "alpha": k["alpha"] * 12, "t": k["t"], "beta": dict(zip(faktoren, k["beta"])), "pro_jahr": g(d["r"]), "iwn_pro_jahr": g(d["iwn"]), "spy_pro_jahr": g(d["spy"]),
            "gegen_iwn": float(iwn.mean() * 12), "t_iwn": w.t_wert(iwn.to_numpy()), "gegen_spy": float(spy.mean() * 12), "t_spy": w.t_wert(spy.to_numpy()), "schwankung": float(x.std() * 12 ** .5), "sharpe": float(x.mean() / x.std() * 12 ** .5), "rueckgang": float((kum / kum.cummax().clip(lower=1) - 1).min())}


def einzeln(e: pd.DataFrame, kal: pd.DatetimeIndex, vergl: dict[str, pd.Series], halten: int = JAHR) -> pd.DataFrame:
    """Je Aktie die Rendite über das Jahr nach Kosten, dazu die der ETFs in denselben Tagen."""
    _, _, j = depot(e, kal, halten)
    d = e.loc[j.index].drop(columns=["p"]).assign(rendite=j["rendite"], fertig=j["fertig"], tage=j["tage"])
    for n, s in vergl.items():
        q = s.reindex(kal).ffill().to_numpy()
        d[n] = [q[i + t] / q[i] - 1 for i, t in zip(d["i"], d["tage"])]
    return d


def pfad(e: pd.DataFrame, kal: pd.DatetimeIndex, etf: pd.Series) -> list[float]:
    """Mittlerer Weg vom 60. Tag vor bis zum 252. Tag nach dem Rauswurf, minus ETF. Der Kauftag ist null. Verschwundene bleiben bei ihrem letzten Kurs stehen."""
    q = etf.reindex(kal).ffill().to_numpy()
    z = []
    for x in e.itertuples():
        p = x.p[: VOR + JAHR + 1].copy()
        if x.weg and x.letzter < len(p) - 1:
            p[x.letzter + 1:] = p[x.letzter]
        j = np.arange(x.i - VOR, x.i + JAHR + 1)
        b = np.where((j >= 0) & (j < len(q)), q[np.clip(j, 0, len(q) - 1)], np.nan)
        z.append(p / p[VOR] - b / b[VOR])
    return np.nanmean(np.stack(z), axis=0).tolist()


def auswerten(e: pd.DataFrame, a: pd.DataFrame, kal: pd.DatetimeIndex, f: pd.DataFrame, vergl: dict[str, pd.Series]) -> dict:
    """e: Rauswürfe, a: Neuaufnahmen."""
    ab = lambda m, von=AB: m[(m.index >= von) & (m.index <= kal[-1].to_period("M"))]
    m, zahl, je = depot(e, kal)
    alle, spaet, neu = (kennzahlen(ab(m, v), f) for v in (AB, SPAETER, FRISCH))
    eins, zwei = alle["alpha"] > 0 and alle["t"] >= 3, spaet["alpha"] > 0 and spaet["t"] >= 2
    urteil = "haelt" if eins and zwei else "teils" if alle["alpha"] > 0 and alle["t"] >= 2 else "kippt"

    def eins_(x: pd.DataFrame = e, fak=("mkt", "smb", "hml"), **k) -> dict:
        n, _, j = depot(x, kal, **k)
        b = [kennzahlen(ab(n, v), f, fak) for v in (AB, SPAETER)]
        return {"aktien": int(len(j)), "alle": {q: b[0][q] for q in ("alpha", "t", "gegen_iwn", "t_iwn", "rueckgang")}, "seit_2010": {q: b[1][q] for q in ("alpha", "t", "gegen_iwn", "t_iwn", "rueckgang")}}

    beste = je["rendite"].nlargest(5).index
    varianten = {"Regel": eins_()} | {f"{q} Monate halten": eins_(halten=21 * q) for q in (1, 3, 6, 24, 36, 60)} | {f"Kauf {q} Tage später": eins_(verzug=q) for q in (20, 60)} | {"Doppelte Kosten": eins_(kosten=2 * KOSTEN), "Nur „market cap“": eins_(e[e["grund"] == "market cap"]),
        "Ohne Totalverlust-Regel": eins_(totalverlust=False), "Ohne die fünf besten": eins_(e.drop(beste)), "Mit Momentum": eins_(fak=("mkt", "smb", "hml", "mom"))}
    ma, _, _ = depot(a, kal)
    diff = (ab(m) - ab(ma)).dropna()
    d, da = einzeln(e, kal, vergl), einzeln(a, kal, vergl)
    k = lambda x: {"n": int(len(x)), "mittel": float(x["rendite"].mean()), "median": float(x["rendite"].median()), "iwn": float(x["iwn"].mean()), "spy": float(x["spy"].mean()), "mehr_iwn": float((x["rendite"] - x["iwn"]).mean()), "mehr_iwn_median": float((x["rendite"] - x["iwn"]).median()),
                   "mehr_spy": float((x["rendite"] - x["spy"]).mean()), "besser_iwn": float((x["rendite"] > x["iwn"]).mean()), "besser_spy": float((x["rendite"] > x["spy"]).mean()), "tot": int((x["tot"] & (x["tage"] < JAHR)).sum()), "verschwunden": int((x["weg"] & (x["tage"] < JAHR)).sum())}
    fertig = d[d["fertig"]]
    j = pd.concat([ab(m).rename("r"), f], axis=1).dropna()
    jahre = {str(y): {"rendite": float((1 + x["r"]).prod() - 1), "iwn": float((1 + x["iwn"]).prod() - 1), "spy": float((1 + x["spy"]).prod() - 1), "rauswuerfe": int((e["tag"].dt.year == y).sum())} for y, x in j.groupby(j.index.year)}
    zeig = lambda x: [{**r, "tag": str(r["tag"].date())} for r in x[["sym", "firma", "tag", "grund", "rendite", "iwn", "spy", "tage", "quelle", "tot"]].to_dict("records")]
    spaeter = e["tag"] >= SPAETER.start_time
    return {"urteil": urteil, "fragen": [bool(eins), bool(zwei)], "alle": alle, "seit_2010": spaet, "seit_2016": neu, "bis_2009": kennzahlen(ab(m)[ab(m).index < SPAETER], f), "varianten": varianten, "je_aktie": k(fertig), "je_aktie_seit_2010": k(fertig[fertig["tag"] >= SPAETER.start_time]), "je_aktie_bis_2009": k(fertig[fertig["tag"] < SPAETER.start_time]),
            "aufnahmen": {"je_aktie": k(da[da["fertig"]]), "alle": kennzahlen(ab(ma), f), "seit_2010": kennzahlen(ab(ma, SPAETER), f), "unterschied": {"pro_jahr": float(diff.mean() * 12), "t": w.t_wert(diff.to_numpy()), "seit_2010": float(diff[diff.index >= SPAETER].mean() * 12), "t_seit_2010": w.t_wert(diff[diff.index >= SPAETER].to_numpy())}},
            "im_depot": float(ab(zahl).mean()), "jahre": jahre, "kurve": {"monate": [str(x) for x in j.index], **{n: (1 + j[s]).cumprod().tolist() for n, s in (("depot", "r"), ("iwn", "iwn"), ("spy", "spy"))}},
            "pfad": {"tage": list(range(-VOR, JAHR + 1)), "alle": pfad(e, kal, vergl["iwn"]), "bis_2009": pfad(e[~spaeter], kal, vergl["iwn"]), "seit_2010": pfad(e[spaeter], kal, vergl["iwn"])}, "beste": zeig(fertig.nlargest(12, "rendite")), "schlimmste": zeig(fertig.nsmallest(12, "rendite")), "aktien": zeig(d.sort_values("tag")),
            "weg": [[r["sym"], r["firma"], str(r["tag"].date()), int(r["tage"]), float(r["rendite"]), bool(r["tot"])] for r in d[d["weg"] & (d["tage"] < JAHR)].to_dict("records")], "quellen": dict(Counter(e["quelle"])), "splits": [[x.sym, *s] for x in e[e["quelle"] == "roh"].itertuples() for s in x.splits]}


def faktoren(vergl: dict[str, pd.Series]) -> pd.DataFrame:
    f = next(iter(w.french("F-F_Research_Data_Factors_CSV.zip").values())) / 100
    o = next(iter(w.french("F-F_Momentum_Factor_CSV.zip").values())) / 100
    d = pd.DataFrame({"mkt": f["Mkt-RF"], "smb": f["SMB"], "hml": f["HML"], "rf": f["RF"], "mom": o.iloc[:, 0]})
    d.index = d.index.to_period("M")
    for n, s in vergl.items():
        d[n] = s.groupby(s.index.to_period("M")).last().pct_change()
    return d


def liste() -> pd.DataFrame:
    return pd.read_csv(LISTE, comment="#", parse_dates=["date"], keep_default_na=False)


def rechnen() -> dict:
    l = liste()
    k = roh(l)
    kal = k["SPY"].index
    for alt, (neu, ab, faktor) in NACHFOLGER.items():
        n = k[neu][k[neu].index >= ab]
        k[alt] = pd.concat([k[alt][k[alt].index < ab], n.assign(close=n["close"] / faktor)])
    l = l[l["date"] <= kal[-1]]
    y = yahoo_alle(sorted(set(l["ticker"])))
    raus, rein = l[l["action"] == "remove"], l[l["action"] == "add"]
    e, g = sammeln(raus, k, y, kal)
    a, ga = sammeln(rein, k, y, kal)
    print("Rauswürfe:", g.most_common(), "Neuaufnahmen:", ga.most_common(), flush=True)
    vergl = {"iwn": w.yahoo("IWN")["Close"], "spy": w.yahoo("SPY")["Close"]}
    return auswerten(e, a, kal, faktoren(vergl), vergl) | {"von": str(raus["date"].min().date()), "kursdaten_bis": str(kal[-1].date()), "gezaehlt": dict(g), "gezaehlt_aufnahmen": dict(ga)}
