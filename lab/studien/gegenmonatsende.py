"""Gegenrechnung zu Nr. 42 (`monatsende`), nur nach REGELN.md. Aus dem Werkzeug kommen nur die Lader, alles andere ist hier neu geschrieben.

Vorab entschieden, wo die Regel offen ist:
- Handelstage der Nullkuponanleihe sind die Tage, an denen die Fed Renditen für alle gebrauchten Laufzeiten nennt. Feiertage nur im
  Anleihemarkt fallen damit weg, h wird entsprechend länger. Für IEF und TLT gilt der Kalender von Yahoo.
- Zins des Tages: alle French-Zinsen seit dem letzten Handelstag der Anlage, meist also genau einer. So geht an Feiertagen, die nur
  einer der beiden Märkte hat, kein Zins verloren. Die engere Lesart (nur die Zeile von Tag t) läuft zum Vergleich mit.
- Nach dem Ende der French-Datei gilt der letzte bekannte Tageszins weiter.
- Ein Monat zählt nur, wenn danach schon ein Handelstag eines späteren Monats vorliegt.
- Nullkupon: Summe der stetigen Tagesrenditen minus Zins. ETF: Kauf und Verkauf zum Schluss, Zinseszins im Fenster, minus Zins, minus zwei Wege Kosten.
- Übrige Tage: alle anderen Handelstage desselben Kalendermonats, als Monatssumme.
- Newey-West mit Bartlett-Gewichten 1 - l/7, geteilt durch n, ohne Korrektur für kleine Stichproben. Sharpe mit n - 1.
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from .werkzeug import french, holen, yahoo

FED = "https://www.federalreserve.gov/data/yield-curve-tables/feds200628.csv"
PAPER = {2: .0006, 5: .0015, 10: .0025}
ZEIT = {"f1": ("1971-08", "1989-12"), "nachbau": ("1990-01", "2018-12"), "f2": ("2019-12", "2100-01")}
BETAS = ["BETA0", "BETA1", "BETA2", "BETA3", "TAU1", "TAU2"]


# --- Daten -------------------------------------------------------------------------------------------------------------

def kurve_lesen(roh: bytes) -> pd.DataFrame:
    """Alles vor der Zeile „Date,“ weg. Renditen und Parameter in Prozent, wie in der Datei."""
    t = roh.decode("latin1").replace("\r", "")
    d = pd.read_csv(io.StringIO(t[t.index("\nDate,") + 1:]), na_values=["NA", "", "."])
    d = d.set_index(pd.to_datetime(d.pop("Date")))
    return d[~d.index.duplicated(keep="last")].sort_index().astype(float)


def svensson(k: pd.DataFrame, n: np.ndarray | float) -> pd.Series:
    """Rendite in Prozent für Laufzeit n. Vor 1980 fehlt der zweite Buckel (TAU2 unter null), dann ist er null."""
    a, b = n / k["TAU1"], n / k["TAU2"].where(k["TAU2"] > 0)
    s, z = -np.expm1(-a) / a, -np.expm1(-b) / b
    return k["BETA0"] + k["BETA1"] * s + k["BETA2"] * (s - np.exp(-a)) + (k["BETA3"] * (z - np.exp(-b))).fillna(0)


def nullkupon(k: pd.DataFrame, n: int, genau: bool = False) -> pd.Series:
    """Stetige Tagesrendite: gestern Laufzeit n gekauft, heute n - h verkauft."""
    spalten = [f"SVENY{n:02d}", f"SVENY{n - 1:02d}"]
    k = k.dropna(subset=spalten + (["BETA0", "TAU1"] if genau else []))
    lang, kurz = k[spalten[0]], k[spalten[1]]
    h = pd.Series((k.index[1:] - k.index[:-1]).days / 365, k.index[1:]).reindex(k.index)
    heute = svensson(k, n - h) if genau else lang + (kurz - lang) * h
    vor = svensson(k, float(n)) if genau else lang
    return ((n * vor.shift() - (n - h) * heute) / 100).iloc[1:]


def zins(tage: pd.DatetimeIndex, rf: pd.Series, eng: bool = False) -> pd.Series:
    """Zins je Handelstag der Anlage, als Dezimalzahl. tage enthält den Tag vor der ersten Rendite."""
    hinten = tage[tage > rf.index[-1]]
    voll = pd.concat([rf, pd.Series(rf.iloc[-1], hinten)])
    if eng:
        return voll.reindex(tage).fillna(0).iloc[1:]
    stand = voll.cumsum()
    return stand.reindex(stand.index.union(tage)).ffill().reindex(tage).fillna(0).diff().iloc[1:]


# --- Fenster und Statistik ---------------------------------------------------------------------------------------------

def zaehlen(d: pd.DataFrame) -> pd.DataFrame:
    """m: Monat, hinten: 1 = letzter Handelstag, vorn: 1 = erster. Der angefangene Monat fällt weg."""
    d = d.assign(m=d.index.to_period("M"))
    d = d[d["m"] < d["m"].iloc[-1]]
    g = d.groupby("m")
    return d.assign(hinten=g.cumcount(ascending=False) + 1, vorn=g.cumcount() + 1)


def summe(d: pd.DataFrame, wahl: pd.Series, etf: bool = False, bp: float = 0) -> pd.Series:
    """Rendite über dem Zins je Monat an den gewählten Tagen."""
    g = d[wahl].groupby("m")
    if not etf:
        return g["r"].sum() - g["z"].sum()
    return (1 + g["r"].apply(lambda x: np.prod(1 + x.to_numpy()) - 1)) - (1 + g["z"].apply(lambda x: np.prod(1 + x.to_numpy()) - 1)) - 2 * bp * 1e-4


def nw_t(x: np.ndarray, lags: int = 6) -> float:
    """t-Wert des Mittels über die volle Bartlett-Matrix."""
    x = np.asarray(x, float)
    n, u = len(x), np.asarray(x, float) - np.mean(x)
    if n < 3:
        return float("nan")
    ab = np.abs(np.subtract.outer(np.arange(n), np.arange(n)))
    v = u @ np.clip(1 - ab / (lags + 1), 0, None) @ u / n**2
    return float(x.mean() / np.sqrt(v)) if v > 0 else float("nan")


def zahlen(x: pd.Series, zeit: tuple[str, str] | None = None) -> dict:
    x = (x if zeit is None else x[(x.index >= pd.Period(zeit[0], "M")) & (x.index <= pd.Period(zeit[1], "M"))]).dropna()
    s = x.std(ddof=1)
    return {"bp": x.mean() * 1e4, "t": nw_t(x), "sharpe": x.mean() / s * 12**.5 if s > 0 else float("nan"), "n": len(x), "plus": (x > 0).mean(),
            "von": str(x.index[0]), "bis": str(x.index[-1])}


def paket(d: pd.DataFrame, zeiten: dict[str, tuple[str, str]], etf: bool = False, bp: float = 0) -> dict:
    """Alles, was die Regel für eine Reihe verlangt. Einzelne Tage und übrige Tage ohne Kosten."""
    out = {}
    for name, z in zeiten.items():
        o = {f"letzte{k}": zahlen(summe(d, d["hinten"] <= k, etf, bp), z) for k in (3, 4, 5)}
        o["uebrige"] = zahlen(summe(d, d["hinten"] > 3, etf), z)
        o["alle"] = zahlen(summe(d, d["hinten"] > 0, etf), z)
        o["tage"] = {f"{v}{k}": {a: b for a, b in zahlen(summe(d, d[s] == k, etf), z).items() if a in ("bp", "t")}
                     for s, v, ks in (("hinten", "-", (5, 4, 3, 2, 1)), ("vorn", "+", (1, 2, 3))) for k in ks}
        if etf:
            o["letzte3_brutto"] = zahlen(summe(d, d["hinten"] <= 3, True, 0), z)
            o["letzte3_2bp"] = zahlen(summe(d, d["hinten"] <= 3, True, 2), z)
        out[name] = o
    return out


def jahre(x: pd.Series, ab: int = 2019) -> dict:
    x = x[x.index.year >= ab]
    return {int(j): {"bp": g.mean() * 1e4, "summe": g.sum(), "n": len(g)} for j, g in x.groupby(x.index.year)}


# --- Abgleich mit dem Lab, erst nach dem ersten eigenen Lauf ergänzt. Ändert keine der Zahlen oben ------------------------------

def abgleich(k: pd.DataFrame, rf: pd.Series) -> dict:
    """Rechnet die Lesarten des Labs nach und prüft, wie viel am Zins und an den Lags hängt."""
    out: dict = {}
    # Zins nur von Tag t, an Börsenfeiertagen der letzte bekannte Zins noch einmal (Lab)
    r = nullkupon(k, 10)
    d = zaehlen(pd.DataFrame({"r": r, "z": rf.reindex(r.index.union(rf.index)).ffill().reindex(r.index)}))
    out["null10_zins_wie_lab"] = {z: {"letzte3": zahlen(summe(d, d["hinten"] <= 3), ZEIT[z]), "uebrige": zahlen(summe(d, d["hinten"] > 3), ZEIT[z])} for z in ZEIT}
    weg = pd.PeriodIndex(["1992-12", "1993-04", "1999-05"], freq="M")
    x = summe(d, d["hinten"] <= 3)
    out["nachbau_ohne_drei_monate"] = zahlen(x[~x.index.isin(weg)], ZEIT["nachbau"])
    # Tagesrenditen im Fenster addiert statt verzinst (Lab)
    kurse = {t: yahoo(t)["Close"] for t in ("IEF", "TLT")}
    for t, c in kurse.items():
        d = zaehlen(pd.DataFrame({"r": c.pct_change().iloc[1:], "z": zins(c.index, rf)}))
        out[f"{t}_summe"] = {f"bp{b}": zahlen(summe(d, d["hinten"] <= 3) - 2e-4 * b, ZEIT["f2"]) for b in (0, 1, 2)}
        out[f"{t}_summe"]["uebrige"] = zahlen(summe(d, d["hinten"] > 3), ZEIT["f2"])
    # Wie genau ist der Tageszins von French, und was macht das mit Frage 2?
    irx = yahoo("^IRX", False)["Close"] / 100
    tage = kurse["IEF"].index
    satz = irx.reindex(irx.index.union(tage)).ffill().reindex(tage).shift()
    z_irx = (satz / (1 - satz * 91 / 360) * pd.Series(tage, tage).diff().dt.days / 360).iloc[1:]
    mon = next(v for v in french("F-F_Research_Data_Factors_CSV.zip").values() if "RF" in v and len(v) > 500)["RF"].dropna() / 100
    mon.index = mon.index.to_period("M")
    p = tage.to_period("M")
    je = pd.Series(p, tage).groupby(p).transform("size")
    z_mon = pd.Series(mon.reindex(p).ffill().to_numpy(), tage) / je
    r = kurse["IEF"].pct_change().iloc[1:]
    reihen = {"tagesdatei": zins(tage, rf), "irx": z_irx, "monatsdatei": z_mon.iloc[1:]}
    out["frage2_je_zinsquelle"] = {}
    for n, z in reihen.items():
        d = zaehlen(pd.DataFrame({"r": r, "z": z}))
        out["frage2_je_zinsquelle"][n] = {"verzinst": zahlen(summe(d, d["hinten"] <= 3, True, 1), ZEIT["f2"]), "summe": zahlen(summe(d, d["hinten"] <= 3) - 2e-4, ZEIT["f2"])}
    out["zins_pro_jahr_prozent"] = {n: {int(j): g.sum() * 100 for j, g in z[z.index.year >= 2018].groupby(z[z.index.year >= 2018].index.year)} for n, z in reihen.items()}
    # Dasselbe für die Nullkuponanleihe: Monatszins geteilt durch die Börsentage, die Tagesdatei ist auf 0,01 gerundet
    pf = rf.index.to_period("M")
    fein = pd.Series(mon.reindex(pf).ffill().to_numpy(), rf.index) / pd.Series(pf, rf.index).groupby(pf).transform("size")
    kt = k.dropna(subset=["SVENY10", "SVENY09"]).index
    d = zaehlen(pd.DataFrame({"r": nullkupon(k, 10), "z": zins(kt, fein)}))
    out["null10_monatszins"] = {z: {"letzte3": zahlen(summe(d, d["hinten"] <= 3), ZEIT[z]), "uebrige": zahlen(summe(d, d["hinten"] > 3), ZEIT[z])} for z in ZEIT}
    out["zins_mittel_pro_jahr_prozent"] = {z: {n: float(v[(v.index >= ZEIT[z][0]) & (v.index <= pd.Period(min(ZEIT[z][1], "2026-10"), "M").end_time)].mean() * 25200) for n, v in (("tagesdatei", rf), ("monatsdatei", fein))} for z in ZEIT}
    pz = (rf * 100).round(6)
    out["rf_verschiedene_werte"] = {int(j): {"werte": sorted(g.unique().tolist())[:12], "stellen": int(max(len(f"{v:.6f}".rstrip("0").split(".")[1]) for v in g))} for j, g in pz[pz.index.year >= 2018].groupby(pz[pz.index.year >= 2018].index.year)}
    d = zaehlen(pd.DataFrame({"r": r, "z": reihen["tagesdatei"]}))
    x = summe(d, d["hinten"] <= 3, True, 1)
    x = x[x.index >= pd.Period("2019-12", "M")]
    out["frage2_t_je_lags"] = {l: nw_t(x, l) for l in (0, 3, 6, 9, 12)}
    out["frage2_kosten_bis_t2_bp_je_weg"] = 1 + (x.mean() - 2 * x.mean() / nw_t(x)) * 1e4 / 2
    return out


# --- Lauf --------------------------------------------------------------------------------------------------------------

def rechnen() -> dict:
    k = kurve_lesen(holen(FED, "feds200628.csv", tage=1))
    rf = next(iter(french("F-F_Research_Data_Factors_daily_CSV.zip").values()))["RF"].dropna() / 100

    def null(n: int, genau: bool = False, eng: bool = False) -> pd.DataFrame:
        r = nullkupon(k, n, genau)
        tage = k.dropna(subset=[f"SVENY{n:02d}", f"SVENY{n - 1:02d}"]).index
        return zaehlen(pd.DataFrame({"r": r, "z": zins(tage, rf, eng)}))

    def fonds(t: str) -> pd.DataFrame:
        c = yahoo(t)["Close"]
        return zaehlen(pd.DataFrame({"r": c.pct_change().iloc[1:], "z": zins(c.index, rf)}))

    nk = {n: null(n) for n in (2, 5, 10)}
    etf = {t: fonds(t) for t in ("IEF", "TLT")}
    letzte = lambda d, e=False, bp=0: summe(d, d["hinten"] <= 3, e, bp)  # noqa: E731
    f1, f2 = zahlen(letzte(nk[10]), ZEIT["f1"]), zahlen(letzte(etf["IEF"], True, 1), ZEIT["f2"])
    ja1, ja2 = (bool(f["bp"] > 0 and f["t"] >= 2) for f in (f1, f2))

    # Näherung auf der Geraden gegen die Svensson-Formel
    g10, e10 = nk[10], null(10, genau=True)
    ab = (e10["r"] - g10["r"]).dropna() * 1e4
    formel = {"rendite10_max_abw_bp": float((svensson(k, 10.) - k["SVENY10"]).abs().max() * 100), "tag_mittel_bp": ab.mean(), "tag_max_bp": ab.abs().max(),
              **{z: zahlen(letzte(e10), ZEIT[z]) for z in ZEIT}, "uebrige_nachbau": zahlen(summe(e10, e10["hinten"] > 3), ZEIT["nachbau"])}

    # Kalender: Endet der Monat bei der Fed am selben Tag wie an der Börse?
    ende = lambda i: pd.Series(i, i.to_period("M")).groupby(level=0).max()  # noqa: E731
    a, b = ende(g10.index), ende(rf.index)
    anders = [f"{x:%Y-%m-%d} statt {y:%Y-%m-%d}" for x, y in zip(a, b.reindex(a.index)) if pd.notna(y) and x != y]
    groesse = g10.groupby("m").size()
    luecken = pd.Series(g10.index, g10.index).diff().dt.days
    x2 = letzte(etf["IEF"], True, 1)
    x2 = x2[x2.index >= pd.Period("2019-12", "M")]
    x1 = letzte(g10)
    unterschied = {z: zahlen(letzte(g10) - 3 * summe(g10, g10["hinten"] > 3) / (groesse - 3), ZEIT[z]) for z in ZEIT}

    return {
        "urteil": "haelt" if ja1 and ja2 else "teils" if ja1 or ja2 else "kippt",
        "von": f1["von"], "bis": f2["bis"],
        "kriterien": [
            {"text": "Frage 1: Nullkupon zehn Jahre, 1971 bis 1989, t-Wert", "wert": f1["t"], "grenze": 2, "erfuellt": ja1},
            {"text": "Frage 2: IEF seit Dezember 2019 nach 1 bp pro Weg, t-Wert", "wert": f2["t"], "grenze": 2, "erfuellt": ja2}],
        "kennzahlen": {
            "frage1": f1, "frage2": f2,
            "nachbau": {n: {"letzte3": zahlen(letzte(d), ZEIT["nachbau"]), "uebrige": zahlen(summe(d, d["hinten"] > 3), ZEIT["nachbau"]), "paper": PAPER[n] * 1e4} for n, d in nk.items()},
            "null10": paket(g10, ZEIT), "null2": {z: zahlen(letzte(nk[2]), ZEIT[z]) for z in ZEIT}, "null5": {z: zahlen(letzte(nk[5]), ZEIT[z]) for z in ZEIT},
            "ief": paket(etf["IEF"], {"f2": ZEIT["f2"], "vorher": ("2002-08", "2019-11")}, True, 1),
            "tlt": paket(etf["TLT"], {"f2": ZEIT["f2"], "vorher": ("2002-08", "2019-11")}, True, 1),
            "jahre": {"IEF": jahre(letzte(etf["IEF"], True, 1)), "TLT": jahre(letzte(etf["TLT"], True, 1)), "null10": jahre(x1)},
        },
        "pruefungen": {
            "formel": formel,
            "zins_eng": {z: zahlen(letzte(null(10, eng=True)), ZEIT[z]) for z in ZEIT},
            "unterschied_zu_drei_uebrigen_tagen": unterschied,
            "frage2_ohne_groessten": zahlen(x2.drop(x2.idxmax())), "frage2_ohne_kleinsten": zahlen(x2.drop(x2.idxmin())),
            "frage2_extreme": {"hoch": f"{x2.idxmax()} {x2.max():.4f}", "tief": f"{x2.idxmin()} {x2.min():.4f}"},
            "ief_ab_2022": zahlen(x2, ("2022-01", "2100-01")), "null10_ab_2022": zahlen(x1, ("2022-01", "2100-01")),
            "fed": {"erster": f"{g10.index[0]:%Y-%m-%d}", "letzter_datei": f"{k['SVENY10'].dropna().index[-1]:%Y-%m-%d}", "letzter_gerechnet": f"{g10.index[-1]:%Y-%m-%d}",
                    "tage_je_monat_min": int(groesse.iloc[1:].min()), "groesste_luecke_tage": float(luecken.max()), "groesste_tagesrendite": g10["r"].abs().max(),
                    "groesste_am": f"{g10['r'].abs().idxmax():%Y-%m-%d}", "gleiche_rendite_wie_gestern": int((k["SVENY10"].dropna().diff() == 0).sum())},
            "french": {"letzter": f"{rf.index[-1]:%Y-%m-%d}", "letzter_zins_prozent": rf.iloc[-1] * 100, "rf_min": rf.min(), "rf_max": rf.max()},
            "etf": {t: {"erster": f"{d.index[0]:%Y-%m-%d}", "letzter": f"{d.index[-1]:%Y-%m-%d}", "min_tage": int(d.groupby('m').size().iloc[1:].min())} for t, d in etf.items()},
            "monatsende_anders_als_boerse": {"zahl": len(anders), "faelle": anders[:80]},
        },
        "abgleich": abgleich(k, rf),
        "hinweise": ["Gegenrechnung, nicht für die App."],
    }
