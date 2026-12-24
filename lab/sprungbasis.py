"""Vorarbeit für das Papierdepot, Teil 3 (kleine Aktien nach einem Sprung). Nur alte Daten, nachträglich gefunden, kein Beleg."""
from __future__ import annotations

import concurrent.futures as cf
import io
import re
import time

import numpy as np
import pandas as pd

from .studien import werkzeug as w
from .studien.ausbruch import FONDS, HALB
from .studien.eindeckung import KUERZEL, teile
from .studien.endspurt import DATEN, dateien
from .studien.indikatoren import newey

HALTE = 20


def tage(d: pd.DataFrame, mc: pd.DataFrame) -> pd.DataFrame:
    """Tageswerte einer Aktie aus Minuten. mc: unbereinigter Schluss und Börsenwert."""
    tag, m = d["tag"].to_numpy(), d["m"].to_numpy()
    o, h, l, c, v = (d[x].to_numpy(float) for x in ("open", "high", "low", "close", "volume"))
    a = np.flatnonzero(np.r_[True, tag[1:] != tag[:-1]])
    b = np.r_[a[1:], len(tag)]
    n6 = np.add.reduceat((m < 576).astype(int), a)
    i6 = np.minimum(a + n6, b - 1)
    t = pd.DataFrame({"o": o[a], "h": np.maximum.reduceat(h, a), "l": np.minimum.reduceat(l, a), "c": c[b - 1], "v": np.add.reduceat(v, a), "v5": np.add.reduceat(np.where(m < 575, v, 0), a), "erste": m[a], "letzte": m[b - 1],
                      "o936": np.where(a + n6 < b, o[i6], np.nan)}, index=pd.DatetimeIndex(tag[a]))
    sm = np.abs(np.diff(np.log(c), prepend=np.log(c[0])))
    sm[a] = 0
    fehler = pd.Series(np.maximum.reduceat(sm, a) > np.log(2), t.index)
    x = mc.reindex(t.index).ffill(limit=5)
    t["roh"], t["wert"] = x["close"], x["market_cap"]
    f = x["close"] / t["c"]
    sprung = np.log(f).diff().abs().fillna(0)
    split = (sprung >= np.log(1.2)) & (np.log(x["close"]).diff().abs() > np.log(t["c"]).diff().abs())
    fehler |= (sprung > .03) & ~split
    ruhig = lambda q: q.astype(int).rolling(15, min_periods=1).max() == 0
    vor = t["c"].shift(1)
    tr = pd.concat([t["h"] - t["l"], (t["h"] - vor).abs(), (t["l"] - vor).abs()], axis=1).max(axis=1)
    schnitt = lambda q: q.rolling(14, min_periods=14).mean().shift(1)
    t["f"], t["fehler"] = f, fehler.cumsum()
    t["rel5"], t["reltag"], t["umsatz14"], t["atr"] = t["v5"] / schnitt(t["v5"]), t["v"] / schnitt(t["v"]), schnitt(t["v"]), schnitt(tr) * f
    t["luecke"], t["tagesplus"] = t["o"] / vor - 1, t["c"] / vor - 1
    t["gut"] = ruhig(fehler) & ruhig(split) & f.notna() & (t["erste"] <= 571) & (t["letzte"] >= np.where(t.index.isin(HALB), 775, 955))
    return t


def aktie(sym, pfad, mc):
    import requests

    for v in range(5):
        try:
            r = requests.get(f"{DATEN}/resolve/main/{pfad}", timeout=300)
            r.raise_for_status()
            break
        except Exception:  # noqa: BLE001
            if v == 4:
                raise
            time.sleep(5 * 2 ** v)
    d = pd.read_parquet(io.BytesIO(r.content), columns=["ts", "open", "high", "low", "close", "volume"])
    t = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
    d["tag"], d["m"] = t.dt.tz_localize(None).dt.normalize(), t.dt.hour * 60 + t.dt.minute
    d = d[(d["m"] >= 570) & (d["m"] < 960) & (d["tag"] >= "2016-01-04")].sort_values(["tag", "m"], kind="stable").drop_duplicates(["tag", "m"])
    if len(d) < 390 * 5:
        return None
    x = tage(d, mc)
    x.insert(0, "sym", sym)
    return x


def _a(x):
    return aktie(*x)


def alle() -> tuple[pd.DataFrame, pd.DataFrame]:
    p = w.ORT / "sprungbasis_v1.parquet"
    q = w.ORT / "sprungbasis_iwm.parquet"
    if w.frisch(p, 30) and w.frisch(q, 30):
        return pd.read_parquet(p), pd.read_parquet(q)
    mc = teile("market_cap", 4, ["date", "close", "market_cap", "symbol"])
    mc["date"] = pd.to_datetime(mc["date"])
    da = dateien()
    sym = [s for s in sorted(mc["symbol"].unique()) if re.match(KUERZEL, s) and s in da and s not in FONDS]
    g = {s: k.set_index("date")[["close", "market_cap"]].groupby(level=0).last() for s, k in mc[mc["symbol"].isin(sym)].groupby("symbol")}
    aus = []
    t0 = time.time()
    with cf.ProcessPoolExecutor(4) as pool:
        for i, x in enumerate(pool.map(_a, [(s, da[s], g[s]) for s in sym], chunksize=4)):
            if x is not None:
                z = x.select_dtypes("float")
                x[z.columns] = z.astype(np.float32)
                aus.append(x)
            if i % 500 == 0:
                print(i, round(time.time() - t0), "s", flush=True)
    d = pd.concat(aus).rename_axis("tag").reset_index()
    d["sym"] = d["sym"].astype("category")
    iwm = aktie("IWM", da["IWM"], pd.DataFrame({"close": [np.nan], "market_cap": [np.nan]}, index=pd.to_datetime(["2016-01-04"]))).drop(columns="sym")
    p.parent.mkdir(parents=True, exist_ok=True)
    d.to_parquet(p)
    iwm.to_parquet(q)
    return d, iwm


def beschreiben() -> dict:
    d, iwm = alle()
    d = d.sort_values(["sym", "tag"]).reset_index(drop=True)
    g = d.groupby("sym", observed=True)
    ziel, fz = g["c"].shift(-HALTE), g["fehler"].shift(-HALTE)
    d["morgen"] = g["o"].shift(-1)
    sauber = fz == d["fehler"]
    d["r936"], d["rmorgen"] = (ziel / d["o936"] - 1).where(sauber), (ziel / d["morgen"] - 1).where(sauber)
    i = iwm.reindex(pd.DatetimeIndex(sorted(d["tag"].unique()))).ffill()
    for k, a in (("r936", i["o936"]), ("rmorgen", i["o"].shift(-1))):
        m = i["c"].shift(-HALTE) / a - 1
        d[k + "_iwm"] = d[k] - d["tag"].map(m).to_numpy()
    zul = d["gut"] & (d["o"] * d["f"] > 5) & (d["umsatz14"] >= 1e6) & (d["atr"] > .5)
    for k in ("r936", "rmorgen"):
        s = d[k].where(zul).groupby(d["tag"]).transform("mean")
        d[k + "_schnitt"] = d[k] - s
    oben = zul & (d["rel5"] >= 1)
    rang = d["rel5"].where(oben).groupby(d["tag"]).rank(ascending=False, method="first")
    klein = d["wert"] < 1e9
    sig = {"original": (oben & (rang <= 20) & klein & (d["luecke"] > 0), "r936"), "original, Einstieg nächster Morgen": (oben & (rang <= 20) & klein & (d["luecke"] > 0), "rmorgen")}
    breit = d["gut"] & (d["c"] * d["f"] > 5) & (d["umsatz14"] >= 5e5) & klein
    for gu in (0, .05, .10):
        for k in (2, 3, 5):
            sig[f"Tag: Lücke ab {gu:.0%}, Umsatz ab {k}x"] = (breit & (d["luecke"] > gu) & (d["reltag"] >= k), "rmorgen")
    sig["Tag: Tagesplus ab 10%, Umsatz ab 3x"] = (breit & (d["tagesplus"] >= .10) & (d["reltag"] >= 3), "rmorgen")
    sig["Vergleich: alle kleinen, gleiche Filter"] = (breit, "rmorgen")
    sig["Vergleich: große ab 1 Mrd., Lücke ab 5%, Umsatz ab 3x"] = (d["gut"] & (d["c"] * d["f"] > 5) & (d["umsatz14"] >= 5e5) & (d["wert"] >= 1e9) & (d["luecke"] > .05) & (d["reltag"] >= 3), "rmorgen")
    aus = {}
    for n, (m, k) in sig.items():
        x = d[m & d[k].notna()]
        z = {"trades": int(len(x)), "aktien": int(x["sym"].nunique())}
        for zn, q in (("bis2021", x[x["tag"] <= "2021-12-31"]), ("ab2022", x[x["tag"] > "2021-12-31"])):
            z[zn] = {"n": int(len(q))}
            for v in (k, k + "_iwm", k + "_schnitt"):
                y = -q[v].astype(float)
                jt = y.groupby(q["tag"]).mean()
                mi, t = newey(jt, 40)
                z[zn][v[len(k):] or "allein"] = {"mittel": float(y.mean()), "median": float(y.median()), "tagesmittel": mi, "t": t, "treffer": float((y > 0).mean()), "schlimmste": float(y.min()), "sd": float(y.std())}
        z["jahre"] = {str(j): [int(len(q)), round(float(-q[k + "_iwm"].mean()), 4)] for j, q in x.groupby(x["tag"].dt.year)}
        aus[n] = z
        print(n, z["trades"], z["aktien"], {zn: {v: (round(q["mittel"], 4), round(q["median"], 4), round(q["t"], 2)) for v, q in z[zn].items() if v != "n"} for zn in ("bis2021", "ab2022")}, "sd", round(z["ab2022"]["_iwm"]["sd"], 3), "schlimmste", round(z["ab2022"]["_iwm"]["schlimmste"], 2), z["jahre"], flush=True)
    return {"urteil": "teils", "fassungen": aus}


def rueckblick(d: pd.DataFrame, iwm: pd.DataFrame, umsatz14: float) -> tuple[list[dict], dict]:
    """Dieselben Einträge, wie sie das Papierdepot geschrieben hätte, nur ohne Leihgebühr. Dazu die Wege der Aktien.
    Kein Trade wird weggelassen, weil später etwas mit den Kursen nicht stimmt: Das hätte man vorher nicht gewusst."""
    from . import spruenge as s

    d = d.sort_values(["sym", "tag"])
    m = d["gut"] & (d["luecke"] >= s.LUECKE) & (d["reltag"] >= s.UMSATZ) & (d["umsatz14"] >= umsatz14) & (d["c"] * d["f"] > s.KURS) & (d["wert"] < s.WERT)
    x = d[m].sort_values(["tag", "reltag"], ascending=[True, False])
    je = {k: g.set_index("tag").rename(columns={"o": "open", "c": "close"})[["open", "close"]] for k, g in d[d["sym"].isin(set(x["sym"]))].groupby("sym", observed=True)}
    kurse = pd.DataFrame({"open": iwm["o"], "close": iwm["c"]})
    letzter = kurse.index[-1]
    liste, wege, offen, bremsen, ohne = [], {}, {}, {}, 0
    for t, g in x.groupby("tag"):
        offen = {k: b for k, b in offen.items() if b > t}
        neu = []
        for z in g.itertuples():
            if z.sym in offen or len(offen) >= s.PLAETZE:
                continue
            q, bis = je[z.sym], s.letzter_tag(t)
            v, fertig = s.verlauf(q, kurse, t, bis, False, letzter)
            if v is None:
                ohne += 1
                continue
            hoch = [i for i in v.index[v["aktie"] >= s.NOTBREMSE] if i < bis]
            if hoch:
                v, fertig = s.verlauf(q, kurse, t, s.naechster(hoch[0]), True, letzter)
                bremsen.setdefault(str(hoch[0].date()), []).append(z.sym)
            offen[z.sym] = v.index[-1] if fertig else bis
            neu.append({"sym": z.sym, "luecke": float(z.luecke), "umsatz": float(z.reltag), "gebuehr": 0.0})
            wege[str(t.date()), z.sym] = v, fertig
        if neu:
            liste.append({"tag": str(t.date()), "neu": neu, "nicht": [], "offen": {}, "raus": []})
    da = {e["tag"]: e for e in liste}
    for t, k in bremsen.items():
        da.setdefault(t, {"tag": t, "neu": [], "nicht": [], "offen": {}, "raus": []})["raus"] += k
    liste = sorted(da.values(), key=lambda e: e["tag"])
    print("Mindestumsatz", round(umsatz14), "Einträge", len(liste), "Trades", len(wege), "Notbremsen", sum(len(k) for k in bremsen.values()), "ohne Eröffnung", ohne, flush=True)
    return liste, wege


def yahoo_anteil(d: pd.DataFrame, zahl: int = 120) -> dict:
    """Welchen Teil des Umsatzes von Yahoo sieht die Sammlung? Gemessen an zufälligen kleinen Aktien mit genug Umsatz, je Jahr seit 2022, ohne Aktien mit Splits."""
    import yfinance as yf

    k = d[(d["tag"] >= "2022-01-01") & (d["wert"] < 1e9) & (d["umsatz14"] >= 3e5) & (d["roh"] > 5)]
    sym = sorted(np.random.default_rng(49).choice(sorted(k["sym"].astype(str).unique()), zahl, replace=False))
    y = yf.download(sym, start="2022-01-01", auto_adjust=False, actions=True, progress=False, threads=4, group_by="ticker")
    teile = []
    for q in sym:
        if q not in y.columns.get_level_values(0):
            continue
        x = y[q].dropna(subset=["Volume"])
        if not len(x) or (x["Stock Splits"].fillna(0) != 0).any():
            continue
        x.index = pd.DatetimeIndex(x.index).tz_localize(None).normalize()
        a = d[d["sym"] == q].set_index("tag")["v"].reindex(x.index)
        teile.append((a / x["Volume"].where(x["Volume"] >= 3e5)).dropna())
    z = pd.concat(teile)
    return {"aktien": len(teile), "tage": int(len(z)), "median": float(z.median()), "jahre": {str(j): round(float(g.median()), 3) for j, g in z.groupby(z.index.year)}}


def halb(v: np.ndarray, mu: float) -> dict:
    """Wie entscheidet das Glas, wenn der Vorteil nur halb so groß ist wie im Rückblick?"""
    from .papier import GRENZE, bloecke_lang

    y, sigma, rng = v - v.mean() / 2, v.std(ddof=1), np.random.default_rng(20261224)
    i = bloecke_lang(len(v), 20, 1000, 40 * 252, rng)
    z = np.cumsum(mu / sigma**2 * (y[i] - mu / 2), axis=1)
    drin = np.abs(z) >= GRENZE
    e = np.where(drin.any(axis=1), drin.argmax(axis=1), z.shape[1] - 1)
    u = np.where(drin.any(axis=1), np.sign(z[np.arange(len(z)), e]), 0)
    return {"belegt": float((u > 0).mean()), "widerlegt": float((u < 0).mean()), "jahre_median": float(np.median(e + 1) / 252)}


def basis_rechnen() -> dict:
    """Mittel und Schwankung im Rücktest ohne Leihgebühr. Der Test vergleicht später: so gut wie seit 2022, aber nach Leihgebühr, gegen gar kein Vorteil."""
    from datetime import datetime, timezone

    from . import spruenge as s
    from .papier import probe

    d, iwm = alle()
    anteil = yahoo_anteil(d)
    print("Umsatz der Sammlung im Vergleich zu Yahoo", anteil, flush=True)
    schwelle = s.UMSATZ14 * round(anteil["median"], 2)  # so entspricht die Grenze der, die live mit Yahoo gilt
    liste, wege = rueckblick(d, iwm, schwelle)
    x, trades = s.depot(liste, wege, iwm.index[-1])
    x = x[x.index <= iwm.index[-1]]
    tr = pd.DataFrame([{**t, "jahr": int(t["signal"][:4])} for t in trades if t["stand"] == "fertig"])
    seit = x["netto"][x.index >= "2022-01-01"].to_numpy()
    mu, sigma = float(seit.mean()), float(seit.std(ddof=1))
    kn = lambda v: {"pro_jahr": float(v.mean() * 252), "schwankung": float(v.std() * 252 ** .5), "sharpe": float(v.mean() / v.std() * 252 ** .5), "t": newey(v, 40)[1], "rueckgang": float((v.cumsum() - v.cumsum().cummax()).min()), "schlimmster_tag": float(v.min())}
    tn = lambda g: {"trades": int(len(g)), "mittel": float(g["netto"].mean()), "median": float(g["netto"].median()), "gewonnen": float((g["netto"] > 0).mean()), "schlimmster": float(g["netto"].min())}
    offen = pd.Series(0, x.index)
    for t in trades:
        offen[(offen.index > t["signal"]) & (offen.index <= t["bis"])] += 1
    aus = {"gerechnet": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mu": mu, "sigma": sigma, "von": "2022-01-01", "bis": str(x.index[-1].date()), "je_jahr": 252, "umsatz_gegen_yahoo": anteil, "mindestumsatz": schwelle,
           "vor_leihe": {"seit_2022": kn(x["netto"][x.index >= "2022-01-01"]) | tn(tr[tr["jahr"] >= 2022]), "bis_2021": kn(x["netto"][x.index < "2022-01-01"]) | tn(tr[tr["jahr"] < 2022])},
           "jahre": {str(j): tn(g) | {"depot": float(x["netto"][x.index.year == j].sum())} for j, g in tr.groupby("jahr")}, "offen_im_schnitt": float(offen[offen.index >= "2022-01-01"].mean()), "voll": float((offen[offen.index >= "2022-01-01"] >= s.PLAETZE).mean()),
           "probe": probe(seit, 252, 20), "probe_halb": halb(seit, mu), "notbremsen": int(sum("bremse" in t for t in trades)), "schlimmste": tr.nsmallest(8, "netto")[["sym", "signal", "netto"]].to_dict("records")}
    import json
    print(json.dumps(aus, indent=1, ensure_ascii=False), flush=True)
    return aus
