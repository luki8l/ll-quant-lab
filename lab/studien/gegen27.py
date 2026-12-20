"""Gegenrechnung zu Studie 27 (Auktionen) und 28 (Währungs-Carry), nur nach REGELN.md, Nr. 27 und 28.

Daten: TreasuryDirect (Auktionen), Yahoo (SHY, IEI, IEF, TLT, SPY, ^IRX), home.treasury.gov (Zinskurve, nur Ansicht),
EZB-Referenzkurse, BIS-Leitzinsen, OECD-Dreimonatszinsen (nur Ansicht). Ins Repo kommen nur Ergebnisse.
"""
from __future__ import annotations

import io
import json
import re
import traceback

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w

BP = 1e-4

# ---------- 27: Auktionen ----------
ETFS = ("SHY", "IEI", "IEF", "TLT")
ZUORDNUNG = {2: ("SHY",), 3: ("SHY", "IEI"), 5: ("IEI",), 7: ("IEI", "IEF"), 10: ("IEF",), 20: ("TLT",), 30: ("TLT",)}
VON, HALB, BIS = "2008-07-01", "2017-10-01", "2026-11-30"
ALT_BIS = "2008-06-30"
LEIHE = .005
TD = "https://www.treasurydirect.gov/TA_WS/securities/search?type={typ}&startDate={von}&endDate={bis}&format=json"
KURVE = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{j}/all"
         "?type=daily_treasury_yield_curve&field_tdr_date_value={j}&page&_format=csv")
SEITEN = {50, 100, 200, 250, 500, 1000, 2000, 5000, 10000}


def ja(v) -> bool:
    return str(v).strip().lower() in ("yes", "y", "true", "1")


def zahl(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return float("nan")


def laufzeit(text) -> int | None:
    """Ursprüngliche Laufzeit in ganzen Jahren: "10-Year" -> 10, "9-Year 10-Month" -> 10."""
    if not isinstance(text, str):
        return None
    j, m = re.search(r"(\d+)\s*-?\s*Year", text), re.search(r"(\d+)\s*-?\s*Month", text)
    if not j and not m:
        return None
    return int(np.floor((int(j.group(1)) if j else 0) + (int(m.group(1)) if m else 0) / 12 + .5))


def eintrag(r: dict) -> dict:
    """Ein Datensatz von TreasuryDirect, vereinfacht."""
    art = f"{r.get('type', '')} {r.get('securityType', '')}".lower()
    tips = ja(r.get("tips")) or ja(r.get("inflationIndexSecurity")) or "tips" in art or any(zahl(v) > 0 for k, v in r.items() if "cpi" in k.lower())
    frn = ja(r.get("floatingRate")) or "frn" in art or "floating" in art or any(
        len(str(v or "").strip()) >= 8 and "-" in str(v) for k, v in r.items() if k.lower().startswith("frnindexdetermination") and "date" in k.lower())
    datum = pd.to_datetime(str(r.get("competitiveAuctionCloseDate") or "")[:10], errors="coerce")
    if pd.isna(datum):
        datum = pd.to_datetime(str(r.get("auctionDate") or "")[:10], errors="coerce")
    return {"cusip": r.get("cusip", ""), "datum": datum, "ankuendigung": pd.to_datetime(str(r.get("announcementDate") or "")[:10], errors="coerce"),
            "jahre": laufzeit(r.get("originalSecurityTerm")) or laufzeit(r.get("securityTerm")), "aufstockung": ja(r.get("reopening")),
            "tips": bool(tips), "frn": bool(frn), "begriff": r.get("originalSecurityTerm") or r.get("securityTerm") or ""}


def liste(b: bytes) -> list[dict]:
    z = json.loads(b)
    if isinstance(z, dict):
        z = next((v for v in z.values() if isinstance(v, list)), [])
    return [r for r in z if isinstance(r, dict)]


def auktionen_tabelle(roh: list[dict]) -> tuple[pd.DataFrame, dict]:
    """Passende Auktionen: Notes und Bonds ohne inflationsgeschützte und variable, mit Aufstockungen, nur Laufzeiten mit ETF."""
    d = pd.DataFrame([eintrag(r) for r in roh])
    n0 = len(d)
    d = d.dropna(subset=["datum"])
    n1 = len(d)
    d = d.drop_duplicates(subset=["cusip", "datum"])
    zaehl = {"datensaetze": n0, "ohne_datum": n0 - n1, "doppelt": n1 - len(d), "tips": int(d["tips"].sum()), "frn": int((d["frn"] & ~d["tips"]).sum())}
    d = d[~d["tips"] & ~d["frn"]]
    zaehl["andere_laufzeit"] = int((~d["jahre"].isin(list(ZUORDNUNG))).sum())
    d = d[d["jahre"].isin(list(ZUORDNUNG))].sort_values("datum").reset_index(drop=True)
    d["jahre"] = d["jahre"].astype(int)
    zaehl["passend"] = len(d)
    return d, zaehl


def auktionen_laden() -> tuple[pd.DataFrame, dict, list[str]]:
    hin, roh = [], []
    for typ in ("Note", "Bond"):
        z = liste(w.holen(TD.format(typ=typ, von="1990-01-01", bis="2026-12-31"), f"td_{typ}.json"))
        tage = pd.to_datetime([str(r.get("competitiveAuctionCloseDate") or r.get("auctionDate") or "")[:10] for r in z], errors="coerce")
        tage = tage[~pd.isna(tage)]
        if len(z) in SEITEN or not len(tage) or tage.min().year > 1991 or tage.max().year < 2026:
            hin.append(f"{typ}: Gesamtabfrage lieferte {len(z)} Datensätze, deshalb Jahr für Jahr abgefragt.")
            z = [r for j in range(1990, 2027) for r in liste(w.holen(TD.format(typ=typ, von=f"{j}-01-01", bis=f"{j}-12-31"), f"td_{typ}_{j}.json"))]
        print(f"TreasuryDirect {typ}: {len(z)} Datensätze", flush=True)
        roh += z
    d, zaehl = auktionen_tabelle(roh)
    return d, zaehl, hin


def kurve_laden() -> pd.DataFrame:
    """Renditen der Zinskurve (Prozent), 2, 5, 10, 30 Jahre, ab 1990."""
    teile = []
    for j in range(1990, 2027):
        d = pd.read_csv(io.BytesIO(w.holen(KURVE.format(j=j), f"kurve_{j}.csv", tage=30 if j < 2026 else 1)))
        d.index = pd.to_datetime(d.iloc[:, 0], format="mixed")
        teile.append(d[[c for c in ("2 Yr", "5 Yr", "10 Yr", "30 Yr") if c in d]])
    k = pd.concat(teile).sort_index()
    k = k[~k.index.duplicated(keep="last")].apply(pd.to_numeric, errors="coerce")
    return k.rename(columns=lambda c: int(c.split()[0]))


def ereignisse(idx: pd.DatetimeIndex, au: pd.DataFrame) -> pd.DataFrame:
    """Je Auktion und passendem ETF eine Zeile: Index der Auktion a (erster Handelstag ab Datum), der Ankündigung d, Spalte."""
    a = idx.searchsorted(au["datum"].to_numpy())
    d = idx.searchsorted(au["ankuendigung"].fillna(au["datum"]).to_numpy())
    z = []
    for i, r in enumerate(au.itertuples()):
        if a[i] >= len(idx) or r.datum < idx[0]:  # vor dem ersten Kurstag oder nach dem letzten: kein Handel
            continue
        for e in ZUORDNUNG[r.jahre]:
            z.append((int(a[i]), int(min(d[i], a[i])), ETFS.index(e), r.datum, r.jahre, r.aufstockung))
    return pd.DataFrame(z, columns=["a", "d", "spalte", "datum", "jahre", "aufstockung"])


def positionen(n: int, ev: pd.DataFrame, vor: int = 6, nach: int = 5, kurz: bool = True, ab_ankuendigung: bool = False) -> np.ndarray:
    """Position je Tag (für die Rendite dieses Tages) und ETF. Leer vom Schluss a-vor bis Schluss a, gekauft bis Schluss a+nach.

    Überlappende Fenster werden addiert und auf -1 bis +1 begrenzt.
    """
    d = np.zeros((n + 1, len(ETFS)))
    for a, ad, c in zip(ev["a"].to_numpy(), ev["d"].to_numpy(), ev["spalte"].to_numpy()):
        s = max(a - vor, ad) if ab_ankuendigung else a - vor
        if kurz and s < a:
            d[max(s + 1, 0), c] -= 1
            d[a + 1, c] += 1
        if nach > 0 and a + 1 < n:
            d[a + 1, c] += 1
            d[min(a + nach + 1, n), c] -= 1
    return np.clip(np.cumsum(d, 0)[:n], -1, 1)


def strategie(x: np.ndarray, p: np.ndarray, tage: np.ndarray, g: np.ndarray, kosten: float = BP, leihe: float = LEIHE) -> np.ndarray:
    """Tagesgewinn je ETF nach Kosten, schon mit Gewicht g. x: Rendite über dem Zins. Handel zum Schluss von t kostet am Tag t."""
    handel = np.abs(np.diff(np.vstack([p, p[-1:]]), axis=0))  # Zeile t: Wechsel zum Schluss von t
    handel[0] += np.abs(p[0])  # Einstieg in die erste Position
    return g * (p * x - kosten * handel - leihe * np.maximum(0, -p) * tage[:, None] / 365)


def verlust(r: np.ndarray) -> float:
    nav = np.cumprod(1 + r)
    return float((nav / np.maximum(np.maximum.accumulate(nav), 1) - 1).min()) if len(r) else float("nan")


def tageszahlen(r: pd.Series, von: str = VON, bis: str = BIS, ohne: tuple[str, str] | None = None) -> dict:
    """Gewinn pro Jahr (Mittel x 252), Sharpe Ratio, t-Wert (Newey-West, 10 Tage), größter Verlust, Jahresrendite."""
    r = r.loc[von:bis]
    if ohne:
        r = r[(r.index < ohne[0]) | (r.index > ohne[1])]
    x = r.to_numpy()
    if len(x) < 30 or x.std() == 0:
        return {"tage": len(x), "gewinn": float(x.mean() * 252) if len(x) else None}
    jahre = ((r.index[-1] - r.index[0]).days + 1) / 365.25
    return {"tage": len(x), "gewinn": float(x.mean() * 252), "rendite": float(np.prod(1 + x) ** (1 / jahre) - 1), "vola": float(x.std(ddof=1) * 252**.5),
            "sharpe": float(x.mean() / x.std(ddof=1) * 252**.5), "t": w.t_wert(x, 10), "verlust": verlust(x)}


def vor_nach(x: np.ndarray, da: np.ndarray, idx: pd.DatetimeIndex, ev: pd.DataFrame, von: str = VON, bis: str = BIS) -> pd.DataFrame:
    """Je Auktionstag: Rendite über dem Zins in den fünf Tagen vor dem Schluss von A (A-4 bis A) und danach (A+1 bis A+5), je ETF und gemittelt."""
    c = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(x, 0)])
    ok = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(da, 0)])
    lo, hi = idx.searchsorted(pd.Timestamp(von)), idx.searchsorted(pd.Timestamp(bis), side="right")
    z = []
    for a, g in ev.groupby("a"):
        if a - 4 < lo or a + 5 >= hi:
            continue
        zeile = {"a": a, "datum": idx[a]}
        vs, ns = [], []
        for s in sorted(set(g["spalte"])):
            if ok[a + 6, s] - ok[a - 4, s] < 10:
                continue
            v, n_ = c[a + 1, s] - c[a - 4, s], c[a + 6, s] - c[a + 1, s]
            zeile[f"vor_{ETFS[s]}"], zeile[f"nach_{ETFS[s]}"] = v, n_
            vs.append(v)
            ns.append(n_)
        if vs:
            zeile["vor"], zeile["nach"] = float(np.mean(vs)), float(np.mean(ns))
            z.append(zeile)
    return pd.DataFrame(z)


def zinsweg(kurve: pd.DataFrame, au: pd.DataFrame) -> dict:
    """Mittlere Änderung der Rendite (bp) von 10 Handelstagen vor bis 10 nach der Auktion, gemessen ab Tag -10."""
    out = {}
    for teil, (a0, a1) in {"bis_2008": ("1990-01-01", ALT_BIS), "ab_2008": (VON, BIS)}.items():
        out[teil] = {}
        for m in (2, 5, 10, 30):
            if m not in kurve:
                continue
            y = kurve[m].dropna()
            t = au[(au["jahre"] == m) & (au["datum"] >= a0) & (au["datum"] <= a1)]["datum"]
            i = y.index.searchsorted(t.to_numpy())
            wege = [y.to_numpy()[k - 10:k + 11] - y.to_numpy()[k - 10] for k in i if k >= 10 and k + 10 < len(y)]
            out[teil][str(m)] = {"auktionen": len(wege), "weg_bp": (np.mean(wege, 0) * 100).round(2).tolist() if wege else []}
    return out


def kurve_monat(r: pd.Series) -> list[float]:
    nav = (1 + r).cumprod()
    m = nav.groupby(nav.index.to_period("M")).last()
    return [100.0] + [round(float(v) * 100, 1) for v in m.to_numpy()]


def auktionen_auswerten(x: pd.DataFrame, tage: pd.Series, au: pd.DataFrame, kurve: pd.DataFrame | None = None) -> dict:
    """Studie 27 aus Renditen über dem Zins (Spalten ETFS, leer wo es den ETF nicht gibt), Kalendertagen je Handelstag und Auktionen."""
    idx, hin = x.index, []
    da = x.notna().to_numpy()
    xr = np.nan_to_num(x.to_numpy())
    td = tage.to_numpy(float)
    ev = ereignisse(idx, au)
    g4 = np.full(len(ETFS), .25)

    def lauf(e: pd.DataFrame = ev, g: np.ndarray = g4, kosten: float = BP, leihe: float = LEIHE, **kw) -> tuple[pd.Series, np.ndarray]:
        p = positionen(len(idx), e, **kw)
        p[~da] = 0
        n = strategie(xr, p, td, g, kosten, leihe)
        return pd.Series(n.sum(1), idx), n

    netto, je = lauf()
    brutto, _ = lauf(kosten=0, leihe=0)
    k = tageszahlen(netto)
    h1, h2 = tageszahlen(netto, VON, "2017-09-30"), tageszahlen(netto, HALB, BIS)
    vn = vor_nach(xr, da, idx, ev)
    diff = (vn["nach"] - vn["vor"]).to_numpy()
    t3 = w.t_wert(diff, 2)
    kriterien = [
        {"text": "Tagesgewinn nach Kosten positiv, t-Wert (Newey-West, 10 Tage) ab 3", "wert": k["t"], "grenze": 3, "erfuellt": bool(k["gewinn"] > 0 and k["t"] >= 3)},
        {"text": "Plus nach Kosten von Juli 2008 bis September 2017 (Gewinn pro Jahr)", "wert": h1["gewinn"], "grenze": 0, "erfuellt": bool(h1["gewinn"] > 0)},
        {"text": "Plus nach Kosten von Oktober 2017 bis November 2026 (Gewinn pro Jahr)", "wert": h2["gewinn"], "grenze": 0, "erfuellt": bool(h2["gewinn"] > 0)},
        {"text": "Je Auktionstag: fünf Tage danach besser als fünf Tage davor, t-Wert (Newey-West, 2 Auktionen) ab 2", "wert": t3, "grenze": 2,
         "erfuellt": bool(diff.mean() > 0 and t3 >= 2)},
    ]
    alle = kriterien[0]["erfuellt"] and kriterien[1]["erfuellt"] and kriterien[2]["erfuellt"] and kriterien[3]["erfuellt"]
    urteil = "haelt" if alle else "teils" if k["gewinn"] > 0 and k["t"] >= 2 else "kippt"

    # Rendite vor und nach der Auktion je ETF
    je_etf_vn = {}
    for e in ETFS:
        if f"vor_{e}" in vn:
            v, n_ = vn[f"vor_{e}"].dropna(), vn[f"nach_{e}"].dropna()
            je_etf_vn[e] = {"tage": len(v), "vor_bp": float(v.mean() / BP), "nach_bp": float(n_.mean() / BP), "t_diff": w.t_wert((n_ - v).to_numpy(), 2)}
    ereignis = {"auktionstage": len(vn), "vor_bp": float(vn["vor"].mean() / BP), "nach_bp": float(vn["nach"].mean() / BP),
                "differenz_bp": float(diff.mean() / BP), "t": t3, "je_etf": je_etf_vn}
    vn_alt = vor_nach(xr, da, idx, ev, idx[0].strftime("%Y-%m-%d"), ALT_BIS)
    if len(vn_alt):
        d_alt = (vn_alt["nach"] - vn_alt["vor"]).to_numpy()
        ereignis["bis_2008"] = {"auktionstage": len(vn_alt), "vor_bp": float(vn_alt["vor"].mean() / BP), "nach_bp": float(vn_alt["nach"].mean() / BP), "t": w.t_wert(d_alt, 2)}

    # nur zur Ansicht
    erster = idx[np.flatnonzero(da.any(1))[0]].strftime("%Y-%m-%d")
    je_etf = {e: tageszahlen(pd.Series(je[:, i] * 4, idx)) for i, e in enumerate(ETFS)}
    jahre = {str(j): float(netto.loc[str(j)].loc[:BIS].sum()) for j in range(idx[0].year, 2027)}
    rest = pd.Series(1, idx).groupby(idx.to_period("M")).cumcount(ascending=False).to_numpy()  # Handelstage bis Monatsende
    ansicht = {
        "bis_2008": tageszahlen(netto, erster, ALT_BIS), "bis_2008_brutto": tageszahlen(brutto, erster, ALT_BIS), "brutto": tageszahlen(brutto),
        "je_etf": je_etf, "jahre": jahre,
        "fenster_3": tageszahlen(lauf(vor=4, nach=3)[0]), "fenster_10": tageszahlen(lauf(vor=11, nach=10)[0]),
        "nur_kaufen": tageszahlen(lauf(kurz=False)[0]),
        "ohne_monatsende": tageszahlen(lauf(e=ev[rest[ev["a"].to_numpy()] >= 5])[0]),
        "nur_erste_ausgaben": tageszahlen(lauf(e=ev[~ev["aufstockung"]])[0]),
        "kosten_doppelt": tageszahlen(lauf(kosten=2 * BP, leihe=2 * LEIHE)[0]),
        "paper": {"sharpe_nach_kosten_1998_2008": .84},
    }
    skeptiker = {
        "ohne_2009_bis_2011": tageszahlen(netto, ohne=("2009-01-01", "2011-12-31")),
        "ab_august_2013": tageszahlen(netto, "2013-08-01", BIS),
        "kosten_2bp": tageszahlen(lauf(kosten=2 * BP)[0]),
        "ohne_tlt": tageszahlen(lauf(e=ev[ev["spalte"] != ETFS.index("TLT")], g=np.array([1 / 3, 1 / 3, 1 / 3, 0]))[0]),
        "ab_ankuendigung": tageszahlen(lauf(ab_ankuendigung=True)[0]),
    }
    vn_q = vor_nach(xr, da, idx, ev, "2013-08-01", BIS)
    skeptiker["ab_august_2013"]["vor_nach_t"] = w.t_wert((vn_q["nach"] - vn_q["vor"]).to_numpy(), 2) if len(vn_q) > 5 else None
    vn_o = vn[(vn["datum"] < "2009-01-01") | (vn["datum"] > "2011-12-31")]
    skeptiker["ohne_2009_bis_2011"]["vor_nach_t"] = w.t_wert((vn_o["nach"] - vn_o["vor"]).to_numpy(), 2) if len(vn_o) > 5 else None
    kurz_tage = (ev["a"] - ev["d"]).clip(upper=6)
    skeptiker["ab_ankuendigung"]["leer_tage_mittel"] = float(kurz_tage[(ev["datum"] >= VON) & (ev["datum"] <= BIS)].mean())

    # Plausibilität
    au_t = au[(au["datum"] >= VON) & (au["datum"] <= BIS)]
    verschoben = int((~pd.DatetimeIndex(ev["datum"]).isin(idx)).sum())
    if verschoben:
        hin.append(f"{verschoben} Zuordnungen (Auktion zu ETF) fielen auf einen Tag ohne Börsenhandel und zählen ab dem nächsten Handelstag.")
    zahl_j = au.assign(j=au["datum"].dt.year).groupby(["j", "jahre"]).size().unstack(fill_value=0)
    if (zahl_j.get(2, pd.Series(dtype=int)).loc[2014:] > 16).any():
        hin.append("Mehr als 16 Zwei-Jahres-Auktionen in einem Jahr: Verdacht, dass variable Anleihen (FRN) nicht erkannt wurden.")
    anzahl = x.notna().sum(axis=1)
    lpos = positionen(len(idx), ev)
    lpos[~da] = 0
    plausi = {"auktionen_pruefzeit": len(au_t), "aufstockungen_pruefzeit": int(au_t["aufstockung"].sum()),
              "je_laufzeit_pruefzeit": {str(m): int(v) for m, v in au_t["jahre"].value_counts().sort_index().items()},
              "je_jahr_und_laufzeit": {str(j): {str(m): int(v) for m, v in r.items() if v} for j, r in zahl_j.iterrows()},
              "erste_auktion": str(au["datum"].min().date()), "letzte_auktion": str(au["datum"].max().date()),
              "erster_kurstag": str(idx[0].date()), "letzter_kurstag": str(idx[-1].date()), "tage_mit_allen_etfs_ab": str(idx[np.flatnonzero(anzahl == len(ETFS))[0]].date()),
              "anteil_tage_mit_position": {e: float((lpos[:, i] != 0)[(idx >= VON) & (idx <= BIS)].mean()) for i, e in enumerate(ETFS)},
              "groesste_luecke_tage": int(td.max())}
    bild = {"kurve": {"start": (idx[0].to_period("M") - 1).strftime("%Y-%m"), "reihen": {"netto": kurve_monat(netto), "brutto": kurve_monat(brutto)}}}
    if kurve is not None:
        bild["zinsweg"] = {"tage": list(range(-10, 11)), **zinsweg(kurve, au)}
    return {"urteil": urteil, "von": VON, "bis": BIS, "kriterien": kriterien,
            "kennzahlen": k | {"haelfte_1": h1, "haelfte_2": h2, "ereignis": ereignis},
            "ansicht": ansicht, "skeptiker": skeptiker, "plausibel": plausi, "bild": bild, "hinweise": hin}


def auktionen() -> dict:
    au, zaehl, hin = auktionen_laden()
    px = w.schluss(list(ETFS))
    px = px.loc[:BIS[:4] + "-12-31"]
    r = px.pct_change(fill_method=None)
    idx = r.index[1:]
    rf = w.geldmarkt(idx)
    x = r.loc[idx].sub(rf, axis=0)
    tage = pd.Series(idx, idx).diff().dt.days.fillna(1)
    try:
        kurve = kurve_laden()
    except Exception as e:  # noqa: BLE001
        kurve = None
        hin.append(f"Zinskurve nicht geladen: {str(e)[:100]}")
    out = auktionen_auswerten(x, tage, au, kurve)
    out["hinweise"] = hin + out["hinweise"] + [
        f"TreasuryDirect: {zaehl['datensaetze']} Datensätze, davon {zaehl['tips']} inflationsgeschützt und {zaehl['frn']} variabel entfernt, "
        f"{zaehl['andere_laufzeit']} mit Laufzeit ohne ETF, {zaehl['passend']} passend.",
        "IEI gibt es erst ab Januar 2007; davor ist sein Viertel ungenutzt (betrifft nur die Ansicht vor Juli 2008).",
        "Vor und nach: Rendite über dem Zins vom Schluss A-5 bis Schluss A und vom Schluss A bis Schluss A+5, Summe der Tagesrenditen.",
    ]
    out["plausibel"]["zaehlung"] = zaehl
    return out


# ---------- 28: Währungs-Carry ----------
WAEHR = ("EUR", "JPY", "GBP", "CHF", "AUD", "NZD", "CAD", "NOK", "SEK")
ALLE = ("USD",) + WAEHR
LAND = {"US": "USD", "XM": "EUR", "JP": "JPY", "GB": "GBP", "CH": "CHF", "AU": "AUD", "NZ": "NZD", "CA": "CAD", "NO": "NOK", "SE": "SEK"}
OLAND = {"USA": "USD", "EA20": "EUR", "JPN": "JPY", "GBR": "GBP", "CHE": "CHF", "AUS": "AUD", "NZL": "NZD", "CAN": "CAD", "NOR": "NOK", "SWE": "SEK"}
EZB = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD+JPY+GBP+CHF+AUD+NZD+CAD+NOK+SEK.EUR.SP00.A?format=csvdata"
BISZ = "https://stats.bis.org/api/v1/data/WS_CBPOL/D.US+XM+JP+GB+CH+AU+NZ+CA+NO+SE/all?startPeriod=1998-01-01&format=csv"
OECD = ("https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK,4.0/USA+EA20+JPN+GBR+CHE+AUS+NZL+CAN+NOR+SWE.M.IR3TIB......"
        "?startPeriod=1998-01&format=csvfile")
W_VON, W_HALB, W_BIS, W_ALT = "2013-09", "2020-05", "2026-11", "2013-08"
HANDEL, ROLLE = 3 * BP, 1 * BP


def spalte(d: pd.DataFrame, name: str) -> pd.Series:
    for c in d.columns:
        if str(c).split(":")[0].strip().upper() == name:
            return d[c]
    raise KeyError(f"Spalte {name} fehlt: {list(d.columns)[:12]}")


def code(s: pd.Series) -> pd.Series:
    return s.astype(str).str.split(":").str[0].str.strip()


def lang(d: pd.DataFrame, schluessel: str) -> pd.DataFrame:
    return pd.DataFrame({"k": code(spalte(d, schluessel)).to_numpy(), "t": spalte(d, "TIME_PERIOD").astype(str).to_numpy(),
                         "v": pd.to_numeric(spalte(d, "OBS_VALUE"), errors="coerce").to_numpy()})


def ezb_kurse(b: bytes) -> tuple[pd.DataFrame, list[str]]:
    """Dollar je Einheit der Währung, an Fixing-Tagen der EZB. Rohdaten: Einheiten je Euro."""
    z = lang(pd.read_csv(io.BytesIO(b), low_memory=False), "CURRENCY")
    z["t"] = pd.to_datetime(z["t"])
    hin = []
    if z.duplicated(["t", "k"]).any():
        hin.append(f"EZB: {int(z.duplicated(['t', 'k']).sum())} doppelte Zeilen, die letzte gilt.")
    t = z.groupby(["t", "k"])["v"].last().unstack().sort_index()
    t = t[t["USD"].notna()]
    luecken = int(t[[c for c in t if c != "USD"]].isna().sum().sum())
    if luecken:
        hin.append(f"EZB: {luecken} fehlende Werte an Tagen mit Dollar-Fixing, mit dem Vortag gefüllt.")
    t = t.ffill()
    k = pd.DataFrame({c: t["USD"] / t[c] for c in WAEHR if c != "EUR"} | {"EUR": t["USD"]})[list(WAEHR)]
    return k, hin


def bis_zinsen(b: bytes) -> pd.DataFrame:
    """Leitzinsen in Prozent je Kalendertag (letzter bekannter Wert), Spalten ALLE."""
    z = lang(pd.read_csv(io.BytesIO(b), low_memory=False), "REF_AREA")
    z["t"] = pd.to_datetime(z["t"])
    z = z[z["k"].isin(list(LAND))].dropna(subset=["v"])
    t = z.groupby(["t", "k"])["v"].last().unstack().rename(columns=LAND).sort_index()
    return t.reindex(columns=list(ALLE))


def oecd_zinsen(b: bytes) -> pd.DataFrame:
    """Dreimonatszinsen der OECD in Prozent je Monat, Spalten ALLE."""
    d = pd.read_csv(io.BytesIO(b), low_memory=False)
    for c, gut in (("UNIT_MEASURE", "PA"), ("TRANSFORMATION", "_Z"), ("ADJUSTMENT", "N")):
        try:
            s = code(spalte(d, c))
        except KeyError:
            continue
        if (s == gut).any() and s.nunique() > 1:
            d = d[(s == gut).to_numpy()]
    z = lang(d, "REF_AREA")
    z = z[z["k"].isin(list(OLAND))].dropna(subset=["v"])
    z["t"] = pd.PeriodIndex(z["t"].str[:7], freq="M")
    return z.groupby(["t", "k"])["v"].mean().unstack().rename(columns=OLAND).reindex(columns=list(ALLE)).sort_index()


def plaetze(z: np.ndarray, k: int) -> np.ndarray:
    """Anteil jedes Werts an den k höchsten Plätzen. Gleichstände teilen sich die Plätze, leere Werte bekommen nichts."""
    out, ok = np.zeros(len(z)), ~np.isnan(z)
    werte = np.sort(z[ok])[::-1]
    if len(werte) <= k:
        out[ok] = 1.0
        return out
    g = werte[k - 1]
    ueber, gleich = ok & (z > g), ok & (z == g)
    out[ueber] = 1.0
    out[gleich] = (k - ueber.sum()) / gleich.sum()
    return out


def gewichte(z: np.ndarray, art: str = "dollar") -> np.ndarray:
    """Gewichte der neun Währungen gegen den Dollar aus zehn Zinsen (Dollar zuerst), in Prozent."""
    z = np.round(np.asarray(z, float), 4)
    if art == "dollar":
        if np.isnan(z[0]):
            return np.zeros(len(WAEHR))
        return np.nan_to_num(np.sign(z[1:] - z[0])) / 9
    if art == "ohne":
        return (plaetze(z[1:], 4) - plaetze(-z[1:], 4)) / 8
    if art == "drei":
        return ((plaetze(z, 3) - plaetze(-z, 3)) / 6)[1:]
    raise ValueError(art)


def zinsstand(z_tag: pd.DataFrame, bis: pd.Timestamp) -> pd.DataFrame:
    """Kalender-Tageszinsen bis zum Datum, mit dem letzten bekannten Wert gefüllt."""
    tage = pd.date_range(min(z_tag.index[0], bis), bis)
    return z_tag.reindex(z_tag.index.union(tage)).ffill().reindex(tage)


def carry(kurse: pd.DataFrame, z_tag: pd.DataFrame, signal: pd.DataFrame, art: str = "dollar", kf: float = 1.0) -> tuple[pd.DataFrame, pd.Series]:
    """Monatsrenditen der Regel und Tagesverlauf des Depots (NAV).

    kurse: Dollar je Einheit an Fixing-Tagen. z_tag: Kalender-Tageszinsen in Prozent (Spalten ALLE), danach wird verzinst.
    signal: Zinsen zum Bilden der Position je Monatsende-Fixing (Index = Fixing-Tage).
    """
    idx = kurse.index
    f = np.array([i for i in w.monatsenden(idx) if idx[i] in signal.index])
    z = z_tag.reindex(columns=list(ALLE))
    c = (z.fillna(0) / 36500).cumsum().shift(1, fill_value=0.0)  # Zins bis zum Vortag aufsummiert
    c = c.reindex(c.index.union(idx)).ffill().reindex(idx)
    dz = (c[list(WAEHR)].to_numpy() - c[["USD"]].to_numpy())
    s = kurse.to_numpy()
    W = np.array([gewichte(signal.loc[idx[i]].reindex(list(ALLE)).to_numpy(), art) for i in f])
    W[np.isnan(s[f])] = 0.0
    alt = np.vstack([np.zeros((1, len(WAEHR))), W[:-1]])
    kost = kf * (HANDEL * np.abs(W - alt).sum(1) + ROLLE * np.abs(W).sum(1))
    zeilen, nav_t, nav_w, nav = [], [], [], 1.0
    for k in range(len(f) - 1):
        a, e = f[k], f[k + 1]
        fx = np.nan_to_num(s[a + 1:e + 1] / s[a] - 1)
        zi = dz[a + 1:e + 1] - dz[a]
        wert = (fx + zi) @ W[k] - kost[k]
        nav_t += list(idx[a + 1:e + 1])
        nav_w += list(nav * (1 + wert))
        zeilen.append((idx[e].to_period("M"), wert[-1], wert[-1] + kost[k], fx[-1] @ W[k], zi[-1] @ W[k], kost[k],
                       int((W[k] > 1e-12).sum()), int((W[k] < -1e-12).sum()), float(W[k].sum())))
        nav *= 1 + wert[-1]
    m = pd.DataFrame(zeilen, columns=["monat", "netto", "brutto", "kurs", "zins", "kosten", "lang", "kurz", "netto_gewicht"]).set_index("monat")
    return m, pd.Series(nav_w, pd.DatetimeIndex(nav_t))


def alpha(y: np.ndarray, x: np.ndarray, lags: int = 3) -> tuple[float, float, float]:
    """Alpha pro Jahr (Monatsdaten), t-Wert (Newey-West) und Beta."""
    X = np.c_[np.ones(len(x)), x]
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    u = X * (y - X @ b)[:, None]
    m = u.T @ u
    for l in range(1, lags + 1):
        g = u[l:].T @ u[:-l]
        m += (1 - l / (lags + 1)) * (g + g.T)
    i = np.linalg.inv(X.T @ X)
    return float(b[0] * 12), float(b[0] / (i @ m @ i)[0, 0] ** .5), float(b[1])


def monatszahlen(m: pd.Series, nav: pd.Series | None = None, von: str = W_VON, bis: str = W_BIS) -> dict:
    """Gewinn pro Jahr (Mittel x 12), Sharpe Ratio, t-Wert (Newey-West, 3 Monate), größter Verlust (aus Tageswerten, wenn da)."""
    m = m.loc[pd.Period(von, "M"):pd.Period(bis, "M")]
    x = m.to_numpy()
    if len(x) < 6 or x.std() == 0:
        return {"monate": len(x), "gewinn": float(x.mean() * 12) if len(x) else None}
    if nav is not None:
        p = nav.index.to_period("M")
        start = nav[p < pd.Period(von, "M")]
        n = nav[(p >= pd.Period(von, "M")) & (p <= pd.Period(bis, "M"))] / (start.iloc[-1] if len(start) else 1.0)
        dd = float((n / np.maximum(n.cummax(), 1) - 1).min())
    else:
        dd = verlust(x)
    return {"monate": len(x), "gewinn": float(x.mean() * 12), "rendite": float(np.prod(1 + x) ** (12 / len(x)) - 1), "vola": float(x.std(ddof=1) * 12**.5),
            "sharpe": float(x.mean() / x.std(ddof=1) * 12**.5), "t": w.t_wert(x, 3), "verlust": dd, "treffer": float((x > 0).mean())}


def signal_tag(kurse: pd.DataFrame, z_tag: pd.DataFrame) -> pd.DataFrame:
    """Leitzinsen des Vortags zu jedem Monatsende-Fixing."""
    f = kurse.index[w.monatsenden(kurse.index)]
    z = zinsstand(z_tag, f[-1])
    return pd.DataFrame(z.reindex(f - pd.Timedelta(days=1)).to_numpy(), f, z.columns)


def oecd_ansicht(kurse: pd.DataFrame, oecd: pd.DataFrame, sig: pd.DataFrame, m: pd.DataFrame) -> dict:
    """Dieselbe Regel mit OECD-Dreimonatszinsen des Monats, wo es sie gibt. Der Zins wird beim Bilden festgeschrieben, wie beim Termingeschäft."""
    f = kurse.index[w.monatsenden(kurse.index)]
    osig = pd.DataFrame(oecd.reindex(f.to_period("M")).to_numpy(), f, oecd.columns)
    oz = osig.reindex(pd.date_range(f[0], kurse.index[-1])).ffill()
    mo, navo = carry(kurse, oz, osig)
    richtung = lambda z: np.sign(np.round(z[list(WAEHR)].to_numpy(), 4) - np.round(z[["USD"]].to_numpy(), 4))
    a_b, a_o = richtung(sig), richtung(osig.reindex(sig.index))
    da = ~np.isnan(a_b) & ~np.isnan(a_o) & (sig.index >= pd.Timestamp("2013-08-01"))[:, None]
    beide = pd.concat([mo["netto"], m["netto"]], axis=1).loc[pd.Period(W_VON, "M"):pd.Period(W_BIS, "M")]
    return monatszahlen(mo["netto"], navo) | {"gleiche_richtung": float((a_b[da] == a_o[da]).mean()) if da.any() else None,
                                              "korrelation_mit_leitzins": float(beide.corr().iloc[0, 1]),
                                              "monate_mit_daten": {c: int(oecd[c].notna().sum()) for c in ALLE}}


def waehrung_auswerten(kurse: pd.DataFrame, z_tag: pd.DataFrame, spy_ex: pd.Series, mix: pd.DataFrame, oecd: pd.DataFrame | None = None) -> dict:
    """Studie 28. spy_ex: Monatsrendite SPY über dem Zins (Index Periode). mix: Monatsrenditen SPY, IEF, Zins (Spalten spy, ief, zins)."""
    hin = []
    z = zinsstand(z_tag, kurse.index[-1])
    sig = signal_tag(kurse, z_tag)
    m, nav = carry(kurse, z, sig)
    k = monatszahlen(m["netto"], nav)
    h1, h2 = monatszahlen(m["netto"], nav, W_VON, "2020-04"), monatszahlen(m["netto"], nav, W_HALB, W_BIS)
    pr = m.loc[pd.Period(W_VON, "M"):pd.Period(W_BIS, "M"), "netto"]
    s = spy_ex.reindex(pr.index)
    ok = s.notna().to_numpy()
    a, ta, b = alpha(pr.to_numpy()[ok], s.to_numpy()[ok])
    kriterien = [
        {"text": "Monatsgewinn nach Kosten positiv, t-Wert (Newey-West, 3 Monate) ab 3", "wert": k["t"], "grenze": 3, "erfuellt": bool(k["gewinn"] > 0 and k["t"] >= 3)},
        {"text": "Plus nach Kosten von September 2013 bis April 2020 (Gewinn pro Jahr)", "wert": h1["gewinn"], "grenze": 0, "erfuellt": bool(h1["gewinn"] > 0)},
        {"text": "Plus nach Kosten von Mai 2020 bis November 2026 (Gewinn pro Jahr)", "wert": h2["gewinn"], "grenze": 0, "erfuellt": bool(h2["gewinn"] > 0)},
        {"text": "Alpha gegen SPY über dem Zins positiv (pro Jahr)", "wert": a, "grenze": 0, "erfuellt": bool(a > 0)},
    ]
    urteil = "haelt" if all(x["erfuellt"] for x in kriterien) else "teils" if k["gewinn"] > 0 and k["t"] >= 2 else "kippt"

    def teile(mm: pd.DataFrame, von: str, bis: str) -> dict:
        x = mm.loc[pd.Period(von, "M"):pd.Period(bis, "M")]
        return {"kurs_pro_jahr": float(x["kurs"].mean() * 12), "zins_pro_jahr": float(x["zins"].mean() * 12), "kosten_pro_jahr": float(x["kosten"].mean() * 12),
                "anteil_zins_am_brutto": float(x["zins"].sum() / x["brutto"].sum()) if x["brutto"].sum() else None,
                "lang_mittel": float(x["lang"].mean()), "kurz_mittel": float(x["kurz"].mean()), "dollar_wette_mittel": float(-x["netto_gewicht"].mean())}

    ersten = m.index[0].strftime("%Y-%m")
    zs = sig.copy()
    zs.index = zs.index.to_period("M")
    ueber = (zs["USD"] > zs[list(WAEHR)].mean(axis=1))
    dollar_hoch = {"pruefzeit": float(ueber.loc[pd.Period("2013-08", "M"):pd.Period("2026-10", "M")].mean()),
                   "vor_2013": float(ueber.loc[:pd.Period("2013-07", "M")].mean())}
    m_oh, nav_oh = carry(kurse, z, sig, "ohne")
    m_3, nav_3 = carry(kurse, z, sig, "drei")
    m_dk, nav_dk = carry(kurse, z, sig, kf=2.0)
    alt = {"netto": monatszahlen(m["netto"], nav, ersten, W_ALT), "brutto": monatszahlen(m["brutto"], None, ersten, W_ALT),
           "ohne_dollar_brutto": monatszahlen(m_oh["brutto"], None, ersten, W_ALT), "ohne_dollar_netto": monatszahlen(m_oh["netto"], nav_oh, ersten, W_ALT),
           "teile": teile(m, ersten, W_ALT), "paper": {"sharpe_brutto_1976_2013": .78, "ohne_dollar_sharpe": .49}}
    schlimm = {x: (float(m.loc[pd.Period(x, "M"), "netto"]) if pd.Period(x, "M") in m.index else None) for x in ("2008-10", "2015-01", "2020-03", "2024-07", "2024-08")}
    ansicht = {
        "jahre": {str(j): float((1 + m["netto"][m.index.year == j]).prod() - 1) for j in sorted(set(m.index.year))},
        "ohne_dollar": monatszahlen(m_oh["netto"], nav_oh), "drei_gegen_drei": monatszahlen(m_3["netto"], nav_3),
        "vor_2013": alt, "schlimmste_monate": schlimm, "kosten_doppelt": monatszahlen(m_dk["netto"], nav_dk), "brutto": monatszahlen(m["brutto"]),
        "alpha": {"alpha": a, "t": ta, "beta": b},
    }
    # 10 % Carry neben 60 % SPY und 40 % IEF (Carry braucht kein Kapital, es kommt oben drauf)
    mx = mix.loc[pd.Period(W_VON, "M"):pd.Period(W_BIS, "M")].dropna()
    sechzig = .6 * mx["spy"] + .4 * mx["ief"]
    mit = sechzig + .1 * m["netto"].reindex(mx.index).fillna(0)

    def depot(r: pd.Series) -> dict:
        ex = r - mx["zins"]
        return {"rendite": float(np.prod(1 + r) ** (12 / len(r)) - 1), "vola": float(r.std(ddof=1) * 12**.5), "sharpe": float(ex.mean() / ex.std(ddof=1) * 12**.5),
                "verlust": verlust(r.to_numpy())}
    ansicht["depot_60_40"] = {"ohne_carry": depot(sechzig), "mit_10_prozent_carry": depot(mit),
                              "korrelation": float(np.corrcoef(sechzig, m["netto"].reindex(mx.index).fillna(0))[0, 1])}
    if oecd is not None:
        try:
            ansicht["oecd"] = oecd_ansicht(kurse, oecd, sig, m)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            hin.append(f"OECD-Ansicht nicht gerechnet: {str(e)[:100]}")
    skeptiker = {"teile_pruefzeit": teile(m, W_VON, W_BIS), "teile_vor_2013": teile(m, ersten, W_ALT), "dollarzins_ueber_schnitt": dollar_hoch}

    # Plausibilität
    erst = {c: str(z_tag[c].first_valid_index().date()) if z_tag[c].notna().any() else None for c in ALLE}
    ohne_zins = int(np.isnan(sig.to_numpy()).sum())
    if ohne_zins:
        hin.append(f"{ohne_zins} Mal fehlte zum Monatsende ein Leitzins; diese Währung hatte dann keine Position.")
    plausi = {"erster_fixing": str(kurse.index[0].date()), "letzter_fixing": str(kurse.index[-1].date()), "fixing_tage": len(kurse),
              "erster_leitzins": erst, "letzte_leitzinsen": {c: float(v) for c, v in z.iloc[-1].items() if pd.notna(v)},
              "kurse_letzter_tag": {c: float(v) for c, v in kurse.iloc[-1].items()},
              "groesste_tagesaenderung": {c: float(v) for c, v in kurse.pct_change(fill_method=None).abs().max().items()},
              "monate_pruefzeit": int(((m.index >= pd.Period(W_VON, "M")) & (m.index <= pd.Period(W_BIS, "M"))).sum())}
    pk = lambda mm: [100.0] + [round(float(v) * 100, 1) for v in (1 + mm["netto"]).cumprod().to_numpy()]
    bild = {"kurve": {"start": (m.index[0] - 1).strftime("%Y-%m"), "reihen": {"regel": pk(m), "ohne_dollar": pk(m_oh), "drei_gegen_drei": pk(m_3)}},
            "jahre": {str(j): round(v, 4) for j, v in ansicht["jahre"].items()}}
    return {"urteil": urteil, "von": "2013-09-01", "bis": "2026-11-30", "kriterien": kriterien,
            "kennzahlen": k | {"haelfte_1": h1, "haelfte_2": h2, "alpha": a, "alpha_t": ta, "beta": b},
            "ansicht": ansicht, "skeptiker": skeptiker, "plausibel": plausi, "bild": bild, "hinweise": hin}


def waehrung() -> dict:
    kurse, hin = ezb_kurse(w.holen(EZB, "ezb_exr.csv", tage=1))
    z_tag = bis_zinsen(w.holen(BISZ, "bis_cbpol.csv", tage=1))
    kurse = kurse.loc[:"2026-12-31"]
    spy = w.yahoo("SPY")["Close"]
    ief = w.yahoo("IEF")["Close"].reindex(spy.index).ffill()
    rf = w.geldmarkt(spy.index[1:])
    mon = lambda r: (1 + r).groupby(r.index.to_period("M")).prod() - 1
    spy_m, ief_m, rf_m = mon(spy.pct_change(fill_method=None).iloc[1:]), mon(ief.pct_change(fill_method=None).iloc[1:]), mon(rf)
    letzter = spy.index[-1].to_period("M")
    mix = pd.DataFrame({"spy": spy_m, "ief": ief_m, "zins": rf_m}).loc[:letzter - 1]
    try:
        oecd = oecd_zinsen(w.holen(OECD, "oecd_ir3.csv", tage=1))
    except Exception as e:  # noqa: BLE001
        oecd = None
        hin.append(f"OECD-Zinsen nicht geladen: {str(e)[:100]}")
    out = waehrung_auswerten(kurse, z_tag, (spy_m - rf_m).loc[:letzter - 1], mix, oecd)
    out["hinweise"] = hin + out["hinweise"] + [
        "Signal mit den Leitzinsen des Kalendertags vor dem letzten Fixing des Monats; verzinst wird jeder Kalendertag mit dem an ihm gültigen Leitzins.",
        "Innerhalb des Monats bleibt der Bestand in der Fremdwährung liegen (Kursänderung seit Monatsbeginn plus aufgelaufene Zinsdifferenz); Kosten beim Bilden.",
        "Drei gegen drei: unter allen zehn Währungen samt Dollar; fällt der Dollar in eine Gruppe, bleibt dieser Platz leer. Gleichstände teilen sich die Plätze.",
        "10 % Carry kommt oben auf das 60/40-Depot (Carry braucht kein Kapital); 60/40 monatlich zurückgestellt, ohne Kosten.",
    ]
    return out


def rechnen() -> dict:
    try:
        out = auktionen()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        out = {"urteil": None, "fehler": f"{type(e).__name__}: {str(e)[:300]}"}
    try:
        out["waehrung"] = waehrung()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        out["waehrung"] = {"urteil": None, "fehler": f"{type(e).__name__}: {str(e)[:300]}"}
    return out
