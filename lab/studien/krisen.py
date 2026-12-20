"""Krisen-Simulator: Monatsrenditen von fünf Anlagen seit 1926. Keine Studie mit Urteil, nur Daten für die Seite „Krisen“. Regeln: REGELN.md, Krisen-Simulator."""
from __future__ import annotations

import io
import json
import re

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w

AB = "1926-01-31"
SHILLER = "https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv"
GOLD = "https://raw.githubusercontent.com/datasets/gold-prices/main/data/monthly-processed.csv"
WELTBANK = ["https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx",
            "https://thedocs.worldbank.org/en/doc/18675f1d1639c7a34d463f59263ba0a2-0050012025/related/CMO-Historical-Data-Monthly.xlsx"]
FED = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&series=30846b728b43bf9854ca9f1f28ede894&lastObs=&from=&to=&filetype=csv&label=include&layout=seriescolumn"
KRISEN = {"1929": "1929-09", "1973": "1973-01", "1987": "1987-08", "2000": "2000-08", "2008": "2007-10", "2020": "2020-01", "2022": "2021-12"}  # letzter Monat vor dem Fall


def bls(reihe: str, ab: int) -> pd.Series:
    """Monatsreihe vom US-Statistikamt, je Abfrage zehn Jahre. Fehlende Monate gleichmäßig aufgefüllt."""
    s, heute = {}, pd.Timestamp.now().year
    for j in range(heute - heute % 10, ab - 1, -10):
        name = f"bls_cpi_{j}.json" if reihe == "CUUR0000SA0" else f"bls_{reihe}_{j}.json"
        d = json.loads(w.holen(f"https://api.bls.gov/publicAPI/v2/timeseries/data/{reihe}?startyear={j}&endyear={min(j + 9, heute)}", name, tage=5))
        if d.get("status") != "REQUEST_SUCCEEDED":
            (w.ORT / name).unlink()
            raise RuntimeError(f"BLS {reihe} {j}: {d.get('message')}")
        for x in d["Results"]["series"][0]["data"]:
            if x["period"] != "M13" and x["value"] not in ("-", ""):
                s[pd.Timestamp(int(x["year"]), int(x["period"][1:]), 1) + pd.offsets.MonthEnd(0)] = float(x["value"])
    return np.exp(np.log(pd.Series(s).sort_index()).asfreq("ME").interpolate()).dropna()


def weltbank(b: bytes) -> pd.Series:
    """Gesamtindex der Rohstoffpreise (Pink Sheet, CC BY 4.0), Monatsmittel ab 1960."""
    t = pd.read_excel(io.BytesIO(b), sheet_name="Monthly Indices", header=None)
    zeile = t.index[t[0].astype(str).str.fullmatch(r"\d{4}M\d{2}")]
    kopf = t.loc[:zeile[0] - 1].apply(lambda s: " ".join(str(x) for x in s))
    spalte = next(i for i in t.columns[1:] if "total index" in kopf[i].lower())
    return pd.Series(t.loc[zeile, spalte].astype(float).to_numpy(), pd.to_datetime(t.loc[zeile, 0].str.replace("M", "-")) + pd.offsets.MonthEnd(0))


def anleihe(zins: pd.Series) -> pd.Series:
    """Monatsrendite einer zehnjährigen Anleihe, gekauft zum Nennwert, einen Monat später neu bewertet."""
    alt, neu, n = zins.shift(1) / 100, zins / 100, 10 - 1 / 12
    return alt / neu * (1 - (1 + neu / 2) ** (-2 * n)) + (1 + neu / 2) ** (-2 * n) - 1 + alt / 12


def stueckeln(teile: list[tuple[str | None, pd.Series]]) -> pd.Series:
    """Setzt Renditereihen aneinander: (letzter Monat, Reihe), der letzte Teil läuft bis zum Schluss."""
    aus, ab = [], pd.Timestamp("1900-01-31")
    for bis, r in teile:
        aus.append(r[(r.index > ab) & (r.index <= pd.Timestamp(bis or "2100-01-31"))])
        ab = pd.Timestamp(bis or "2100-01-31")
    return pd.concat(aus)


def amtlich(gold: pd.Series) -> pd.Series:
    """Bis Februar 1968 der amtliche US-Goldpreis: 20,67 Dollar, ab Februar 1934 35 Dollar. Der Datensatz hat dort Jahreswerte, 1931 mit einem Einbruch, den es in Dollar nicht gab."""
    g = gold.copy()
    g[g.index < "1934-02-01"] = 20.67
    g[(g.index >= "1934-02-01") & (g.index < "1968-03-01")] = 35.0
    return g


def fed(b: bytes) -> pd.Series:
    """Zins dreimonatiger US-Staatspapiere, Monatsmittel ab 1934 (Federal Reserve, H.15)."""
    z = [x.replace('"', "").split(",") for x in b.decode("utf-8-sig").splitlines()]
    s = {pd.Timestamp(x[0] + "-01") + pd.offsets.MonthEnd(0): float(x[1]) for x in z if re.fullmatch(r"\d{4}-\d{2}", x[0]) and re.fullmatch(r"-?[\d.]+", x[1])}
    return pd.Series(s).sort_index()


def bauen(sh: pd.DataFrame, gold: pd.Series, grosshandel: pd.Series, welt: pd.Series, zins: pd.Series, preise: pd.Series) -> pd.DataFrame:
    """Alles Monatsmittel. sh: Shiller mit Spalten SP500, Dividend, Long Interest Rate."""
    p = sh["SP500"]
    r = lambda s: s.pct_change(fill_method=None)
    t = pd.DataFrame({
        "aktien": (p + sh["Dividend"].ffill() / 12) / p.shift(1) - 1,
        "staat": anleihe(sh["Long Interest Rate"]),
        "gold": r(amtlich(gold)),
        "rohstoffe": stueckeln([("1960-01-31", r(grosshandel)), (None, r(welt))]),
        "cash": stueckeln([(str(zins.index[0].date()), pd.Series(0.0, p.index)), (None, zins.shift(1) / 1200)]),
        "preise": r(preise)}).loc[AB:]
    return t.loc[:min(t[k].last_valid_index() for k in t)]


def tagestief(kurs: pd.Series, start: str) -> float:
    """Größter Rückgang nach Tagesschlüssen, ohne Dividenden: vom Hoch rund um den Start (drei Monate davor und danach) bis zum Tief der 36 Monate danach."""
    m = pd.Timestamp(start) + pd.offsets.MonthEnd(0)
    x = kurs[m - pd.DateOffset(months=3):m + pd.DateOffset(months=3)]
    return float(kurs[x.idxmax():x.idxmax() + pd.DateOffset(months=36)].min() / x.max() - 1)


def verlauf(r: pd.DataFrame, mix: dict[str, float], start: str, monate: int = 120, real: bool = False) -> np.ndarray:
    """100 am Ende des Startmonats, danach jeden Monat auf den Mix zurückgestellt. Prüfwert für die Rechnung im Browser."""
    t = r.loc[r.index > pd.Timestamp(start) + pd.offsets.MonthEnd(0)].iloc[:monate]
    x = 1 + sum(g * t[k] for k, g in mix.items())
    return 100 * np.r_[1, (x / (1 + t["preise"]) if real else x).cumprod()]


def rechnen() -> dict:
    sh = pd.read_csv(io.BytesIO(w.holen(SHILLER, "shiller.csv", tage=5)), parse_dates=["Date"]).set_index("Date")
    g = pd.read_csv(io.BytesIO(w.holen(GOLD, "gold.csv", tage=5)), parse_dates=["Date"]).set_index("Date")["Price"]
    for x in (sh, g):
        x.index = x.index + pd.offsets.MonthEnd(0)
    for i, u in enumerate(WELTBANK):
        try:
            wb = weltbank(w.holen(u, f"weltbank_{i}.xlsx", tage=20))
            break
        except Exception as e:  # noqa: BLE001
            print("Weltbank", i, str(e)[:200])
    heute = pd.Timestamp.now().normalize()
    fertig = bauen(sh, g, bls("WPU00000000", 1920), wb, fed(w.holen(FED, "fed_tb3.csv", tage=5)), bls("CUUR0000SA0", 1920))
    fertig = fertig[fertig.index < heute]
    assert fertig.notna().all().all(), fertig.isna().sum()
    tage = w.yahoo("^GSPC", False, "1927-12-01")["Close"]
    mixe = {"aktien": {"aktien": 1}, "depot": {"aktien": .6, "staat": .4}, "viertel": {"aktien": .25, "staat": .25, "gold": .25, "cash": .25}}
    pruef = {k: {m: {("real" if q else "nominal"): (lambda v: [float(v.min() / 100 - 1), int(v.argmin()), float(v[-1])])(verlauf(fertig, x, s, real=q)) for q in (False, True)} for m, x in mixe.items()} for k, s in KRISEN.items()}
    je = {k: {"rendite": float((1 + fertig[k]).prod() ** (12 / len(fertig)) - 1), "schwankung": float(fertig[k].std() * 12**.5)} for k in fertig}
    print("Weltbank bis", wb.index[-1].date(), "Monate", len(fertig), fertig.index[0].date(), fertig.index[-1].date())
    return {"start": str(fertig.index[0].date())[:7], "ende": str(fertig.index[-1].date())[:7], "krisen": KRISEN, "tagestief": {k: tagestief(tage, s) for k, s in KRISEN.items()}, "pruef": pruef, "je_jahr": je, "renditen": {k: [round(float(x), 4) for x in fertig[k]] for k in fertig}}
