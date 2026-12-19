"""Aktien-Duelle: je Kategorie ein Großer gegen einen Kleinen. Regeln: REGELN.md, Abschnitt Aktien."""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone

import numpy as np

from .data import ROOT

KATEGORIEN = {
    "medizin": ("Medizin", "LLY", ["LMAT", "IRMD", "UFPT", "ATRC"]),
    "quanten": ("Quantencomputer", "IBM", ["RGTI", "QBTS", "QUBT"]),
    "ki": ("Künstliche Intelligenz", "PLTR", ["SOUN", "BBAI", "AI", "INOD"]),
    "ruestung": ("Rüstung", "LMT", ["DCO", "VVX", "CDRE", "MRCY", "RCAT"]),
    "basis": ("Basis-Tech", "AAPL", ["CNXN", "PLUS", "ATEN", "NTCT"]),
    "chips": ("Chips", "NVDA", ["PLAB", "POWI", "COHU", "ICHR", "UCTT"]),
    "cyber": ("Cybersecurity", "CRWD", ["RPD", "TENB", "VRNS", "OSPN"]),
    "strom": ("Strom und Netze", "GEV", ["PLPC", "THR", "POWL", "AMRC"]),
    "industrie": ("Industrie und Robotik", "ROK", ["ALNT", "CMCO", "GRC", "KAI"]),
    "konsum": ("Konsum", "COST", ["COCO", "YETI", "RCKY", "JJSF"]),
}
RENDITE = {"gross": .095, "klein": .115}  # verlangte Rendite
EWIG, JAHRE, UMBAU = .025, 10, 5  # Wachstum danach, Planjahre, Jahre bis zur reifen Marge
KLEIN_AB, KLEIN_BIS = .3e9, 5e9

# Mauboussin, Callahan, Majd (2016), The Base Rate Book: Anteil der Firmen je Bereich des realen Umsatzwachstums über zehn Jahre, 1950 bis 2015.
KANTEN = [0, 5, 10, 15, 20, 25, 30, 35, 40, 45]  # Prozent pro Jahr, letzter Bereich nach oben offen
GROESSEN = [325, 700, 1250, 2000, 3000, 4500, 7000, 12000, 25000, 50000]  # Umsatz in Mio. Dollar von 2015, danach "Mega"
ANTEILE = [[16.7, 29.3, 20.4, 10.5, 6.2, 4.2, 2.7, 1.8, 1.1, 2.1], [24.3, 32.1, 14.9, 5.2, 2.5, 1.1, .7, .2, .1, .1], [31.9, 32.1, 14.8, 4.9, 2.0, 1.1, .3, .1, 0, 0],
           [36.8, 31.2, 12.3, 4.0, 1.6, .7, .3, .1, .2, .1], [40.0, 28.8, 9.8, 4.1, 1.1, .8, .1, .1, .1, 0], [40.1, 28.1, 8.7, 3.2, .8, .4, 0, 0, 0, 0],
           [40.8, 26.5, 7.7, 2.7, .8, .5, .2, 0, 0, 0], [40.8, 25.1, 6.3, 2.1, .7, .3, .1, 0, 0, 0], [41.7, 20.8, 6.3, 2.5, .6, .1, .1, 0, 0, .1],
           [37.1, 20.2, 5.8, 1.3, .2, 0, 0, 0, 0, 0], [37.8, 17.2, 3.0, .9, 0, 0, 0, 0, 0, 0]]
PREISE_SEIT_2015, INFLATION = 1.4, .025


# --- Rechenkern: reine Funktionen, ohne Daten von außen --------------------------------------------------------------

def zufluss(umsatz: float, fcf: float, reif: float, wachstum: list[float]) -> list[float]:
    """Freier Cashflow je Jahr. Gewinner gleiten in fünf Jahren zur reifen Marge, bei Verlusten läuft der heutige Verlust in Dollar aus."""
    out, r, marge = [], umsatz, fcf / umsatz
    for t, g in enumerate(wachstum, 1):
        r *= 1 + g
        k = min(1.0, t / UMBAU)
        out.append(r * (marge + (reif - marge) * k) if fcf > 0 else fcf * (1 - k) + r * reif * k)
    return out


def barwert(cf: list[float], zins: float) -> float:
    ende = cf[-1] * (1 + EWIG) / (zins - EWIG)
    return sum(c / (1 + zins) ** t for t, c in enumerate(cf, 1)) + ende / (1 + zins) ** len(cf)


def eingepreist(firmenwert: float, umsatz: float, fcf: float, reif: float, zins: float) -> float | None:
    """Gleichbleibendes Umsatzwachstum über zehn Jahre, bei dem der Wert genau dem heutigen Firmenwert entspricht."""
    wert = lambda g: barwert(zufluss(umsatz, fcf, reif, [g] * JAHRE), zins)
    lo, hi = -.5, 3.0
    if not wert(lo) < firmenwert < wert(hi):
        return None
    for _ in range(100):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if wert(m) < firmenwert else (lo, m)
    return (lo + hi) / 2


def ausklingen(start: float) -> list[float]:
    """Wachstum sinkt gleichmäßig vom Startwert auf das ewige Wachstum."""
    return [start + (EWIG - start) * t / (JAHRE - 1) for t in range(JAHRE)]


def szenarien(umsatz: float, fcf: float, reif: float, start: float, zins: float, netto_cash: float) -> dict[str, float]:
    """Wert des Eigenkapitals in drei Fällen. Null ist die Untergrenze, mehr als alles kann man nicht verlieren."""
    fall = {"vorsichtig": (.5 * start, .75 * reif), "mitte": (start, reif), "gut": (min(.6, 1.5 * start), min(.4, 1.25 * reif))}
    return {k: max(0.0, barwert(zufluss(umsatz, fcf, m, ausklingen(g)), zins) + netto_cash) for k, (g, m) in fall.items()}


def geschafft(umsatz: float, wachstum: float) -> float:
    """Anteil der Firmen dieser Größe, die real mindestens so schnell gewachsen sind, zehn Jahre lang."""
    zeile = ANTEILE[int(np.searchsorted(GROESSEN, umsatz / 1e6 / PREISE_SEIT_2015, side="right"))]
    real = ((1 + wachstum) / (1 + INFLATION) - 1) * 100
    if real <= 0:  # so gut wie nichts verlangt: mindestens alle, die real gewachsen sind
        return sum(zeile) / 100
    k = min(int(np.searchsorted(KANTEN, real, side="right")) - 1, len(KANTEN) - 1)
    rest = sum(zeile[k + 1:])
    innen = zeile[k] * (1 - (real - KANTEN[k]) / 5) if k < len(KANTEN) - 1 else zeile[k]  # im Bereich gleichmäßig verteilt
    return (rest + innen) / 100


def urteil(boersenwert: float, s: dict[str, float]) -> str:
    return "guenstig" if boersenwert < s["vorsichtig"] else "fair" if boersenwert <= s["mitte"] else "ambitioniert" if boersenwert <= s["gut"] else "hoffnung"


def qualitaet(x: dict, zins: float) -> dict[str, bool]:
    """Fünf Ja-Nein-Fragen."""
    kapital = x["eigenkapital"] + x["schulden"] - x["cash"]
    nopat = x["ebit"] * .79
    return {"verdient": x["fcf"] > 0, "rendite": nopat > 0 and (kapital <= 0 or nopat / kapital > zins), "marge": x["ebit"] / x["umsatz"] >= x["ebit_marge_vor3"],
            "schulden": x["schulden"] - x["cash"] <= 2 * max(0.0, x["ebitda"]), "aktien": x["aktien_wachstum"] <= .01}


def bewerten(x: dict, seite: str, marge_gross: float | None) -> dict:
    zins, f = RENDITE[seite], x["fcf"] / x["umsatz"]
    margen = [m for m in x["fcf_margen"] if m is not None]
    if sum(m > 0 for m in margen) >= 3:
        reif, quelle = float(np.clip(np.median(margen + [f]), .05, .35)), "eigene"
    else:
        reif, quelle = float(np.clip(marge_gross if marge_gross is not None else .15, .10, .20)), "annahme" if marge_gross is None else "gross"
    netto = x["cash"] - x["schulden"]
    start = float(np.clip((x["wachstum3"] + x["wachstum_quartal"]) / 2, 0, .40))
    g = eingepreist(x["boersenwert"] - netto, x["umsatz"], x["fcf"], reif, zins)
    s = szenarien(x["umsatz"], x["fcf"], reif, start, zins, netto)
    q = qualitaet(x, zins)
    # Gegenprobe: heutige Marge statt reifer. Wer Geld verliert, bekommt die halbe angenommene.
    andere = min(f, .40) if f > 0 else reif / 2
    s2 = szenarien(x["umsatz"], x["fcf"], andere, start, zins, netto)
    ziel = [x["umsatz"] * (1 + k * start) for k in (.5, 1.0)]
    return {"zins": zins, "reif": reif, "reif_quelle": quelle, "start": start, "eingepreist": g, "geschafft": None if g is None else geschafft(x["umsatz"], g), "szenarien": s,
            "urteil": urteil(x["boersenwert"], s), "gegenprobe": {"marge": andere, "eingepreist": eingepreist(x["boersenwert"] - netto, x["umsatz"], x["fcf"], andere, zins), "urteil": urteil(x["boersenwert"], s2)}, "qualitaet": q, "punkte": sum(q.values()), "ziel12": ziel,
            "empfindlich": {f"{z:.3f}": eingepreist(x["boersenwert"] - netto, x["umsatz"], x["fcf"], reif, z) for z in (zins - .02, zins - .01, zins, zins + .01, zins + .02)}}


# --- Daten ----------------------------------------------------------------------------------------------------------

def _zeile(df, namen, spalte: int = 0, default=None):
    for n in [namen] if isinstance(namen, str) else namen:
        if df is not None and n in df.index and df.shape[1] > spalte:
            v = df.loc[n].iloc[spalte]
            if v == v and v is not None:
                return float(v)
    return default


def letzte_zwoelf(ttm, quartale, jahr, pflicht: str):
    """Zwölf Monate als eine Spalte. Erst Yahoos eigene Summe, sonst vier lückenlose Quartale, sonst das letzte Geschäftsjahr."""
    if ttm is not None and _zeile(ttm, pflicht) is not None:
        return ttm, "zwölf Monate"
    if quartale.shape[1] >= 4 and 250 <= (quartale.columns[0] - quartale.columns[3]).days <= 290:
        return quartale.iloc[:, :4].sum(axis=1, min_count=4).to_frame(), "vier Quartale"
    return jahr, "Geschäftsjahr"


def anteil(namen, *tabellen) -> float:
    """Posten geteilt durch den Umsatz derselben Spalte. Erste Tabelle mit beiden Werten zählt. Fehlt alles, fällt die Firma raus."""
    for df in tabellen:
        v, u = _zeile(df, namen), _zeile(df, "Total Revenue")
        if v is not None and u:
            return v / u
    raise ValueError(f"{namen} fehlt")


def lesen(t: str) -> dict:
    """Ein Unternehmen von Yahoo. Alles in der Berichtswährung, nur Firmen mit Dollar-Bilanz."""
    import yfinance as yf

    y = yf.Ticker(t)
    info, kurs = y.info, y.history(period="10d", auto_adjust=False)["Close"].dropna()
    kurs = kurs[[d.date() < datetime.now(timezone.utc).date() for d in kurs.index]]
    voll = lambda df, zeile: df.loc[:, df.loc[zeile].notna()]  # Yahoo führt frische Berichte manchmal erst als leere Spalte
    ij, iq, cj, bq = voll(y.income_stmt, "Total Revenue"), voll(y.quarterly_income_stmt, "Total Revenue"), voll(y.cashflow, "Operating Cash Flow"), voll(y.quarterly_balance_sheet, "Stockholders Equity")
    vorjahr = next((k for k in range(1, iq.shape[1]) if abs((iq.columns[0] - iq.columns[k]).days - 365) <= 20), None)
    cq = voll(y.quarterly_cashflow, "Operating Cash Flow")
    (it, art_i), (ct, art_c) = letzte_zwoelf(y.ttm_income_stmt, iq, ij, "Total Revenue"), letzte_zwoelf(y.ttm_cashflow, cq, cj, "Operating Cash Flow")
    cj = cj.reindex(columns=ij.columns)  # gleiche Geschäftsjahre nebeneinander, auch wenn Yahoo eines erst halb führt
    vier = iq.iloc[:, :4].sum(axis=1, min_count=4).to_frame() if iq.shape[1] >= 4 else None
    op = ["Operating Income", "Total Operating Income As Reported"]
    op_marge = anteil(op, it, vier, ij)
    op_jahre = [_zeile(ij, op, k) / _zeile(ij, "Total Revenue", k) for k in range(min(4, ij.shape[1])) if _zeile(ij, op, k) is not None]
    if len(op_jahre) < 3:
        raise ValueError(f"{t}: operatives Ergebnis fehlt in zu vielen Jahren")
    if info.get("financialCurrency", "USD") != "USD":
        raise ValueError(f"{t}: Bilanz nicht in Dollar")
    umsatz, jahre = _zeile(it, "Total Revenue"), [_zeile(ij, "Total Revenue", k) for k in range(4)]
    fcf = lambda df, k=0: _zeile(df, "Operating Cash Flow", k, 0.0) + _zeile(df, "Capital Expenditure", k, 0.0) - _zeile(df, "Stock Based Compensation", k, 0.0)
    # Hinkt der Cashflow ein Quartal hinterher, zählt seine Marge auf den Umsatz derselben zwölf Monate.
    ab = next((k for k in range(iq.shape[1]) if iq.columns[k] == cq.columns[0]), 0)
    basis = float(iq.loc["Total Revenue"].iloc[ab: ab + 4].sum()) if ab and iq.shape[1] >= ab + 4 and art_c == "zwölf Monate" else umsatz
    aktien = max(info.get("impliedSharesOutstanding") or 0, info.get("sharesOutstanding") or 0, _zeile(iq, "Diluted Average Shares", 0, 0.0))
    alt = [_zeile(ij, "Diluted Average Shares", k) for k in range(4)]
    n = max(k for k in range(4) if jahre[k])
    return {
        "name": info.get("shortName", t), "zeitraum": [art_i, str(iq.columns[0].date()), art_c, str(cq.columns[0].date())], "stand": str(kurs.index[-1].date()), "boersenwert": aktien * float(kurs.iloc[-1]), "bilanz": str(bq.columns[0].date()), "geschaeftsjahre": [str(c.date()) for c in ij.columns[:4]],
        "umsatz": umsatz, "umsatz_jahre": jahre, "fcf": fcf(ct) / basis * umsatz, "fcf_gemeldet": fcf(ct), "umsatz_dazu": basis, "fcf_teile": {"betrieb": _zeile(ct, "Operating Cash Flow"), "investiert": _zeile(ct, "Capital Expenditure", 0, 0.0), "aktienloehne": _zeile(ct, "Stock Based Compensation", 0, 0.0)},
        "jahr0": {"umsatz": jahre[0], "betrieb": _zeile(cj, "Operating Cash Flow"), "aktienloehne": _zeile(cj, "Stock Based Compensation")},
        "fcf_margen": [fcf(cj, k) / jahre[k] if jahre[k] and _zeile(cj, "Operating Cash Flow", k) is not None else None for k in range(4)],
        "wachstum3": (jahre[0] / jahre[n]) ** (1 / n) - 1 if n else 0.0, "wachstum_quartal": _zeile(iq, "Total Revenue", 0) / _zeile(iq, "Total Revenue", vorjahr) - 1 if vorjahr else None,
        "ebit": op_marge * umsatz, "ebitda": max(op_marge, anteil(["Normalized EBITDA", "EBITDA"], it, vier, ij)) * umsatz, "gewinn": _zeile(it, ["Net Income Common Stockholders", "Net Income"], 0, 0.0),
        "ebit_marge_vor3": op_jahre[-1],  # ältestes der vier Jahre mit Angabe
        "op_marge": op_marge, "op_jahre": op_jahre, "branche": info.get("sector"),  # für die Langfrist-Zone
        "cash": _zeile(bq, ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"], 0, 0.0) + _zeile(bq, ["Investmentin Financial Assets", "Available For Sale Securities"], 0, 0.0),
        "schulden": _zeile(bq, "Current Debt", 0, 0.0) + _zeile(bq, "Long Term Debt", 0, 0.0) + _zeile(bq, "Preferred Stock Equity", 0, 0.0) + _zeile(bq, "Minority Interest", 0, 0.0),
        "eigenkapital": _zeile(bq, "Stockholders Equity", 0, 0.0), "aktien": aktien, "aktien_wachstum": (alt[0] / alt[n]) ** (1 / n) - 1 if n and alt[0] and alt[n] else 0.0,
        "quelle_text": info.get("longBusinessSummary", "")[:700],
    }


def sec(t: str, x: dict, kontakt: str, verzeichnis: dict) -> dict:
    """Letztes Geschäftsjahr gegen den Originalbericht bei der SEC. Gibt die Abweichung je Posten zurück (0 = gleich)."""
    import urllib.request

    req = urllib.request.Request(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{verzeichnis[t]:010d}.json", headers={"User-Agent": f"LL Quant Lab {kontakt}"})
    fakten = json.load(urllib.request.urlopen(req, timeout=60))["facts"]["us-gaap"]
    tags = {"umsatz": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"],
            "betrieb": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"], "aktienloehne": ["ShareBasedCompensation"]}
    ende, out = x["geschaeftsjahre"][0], {}
    for k, namen in tags.items():
        werte = [w["val"] for n in namen for w in fakten.get(n, {}).get("units", {}).get("USD", []) if w["form"].startswith("10-K") and w.get("start") and abs((datetime.fromisoformat(w["end"]) - datetime.fromisoformat(ende)).days) <= 7 and (datetime.fromisoformat(w["end"]) - datetime.fromisoformat(w["start"])).days > 350]
        out[k] = werte
    return {k: (None if not w or not x["jahr0"][k] else min((v / x["jahr0"][k] - 1 for v in w), key=abs)) for k, w in out.items()}


def these() -> dict | None:
    """Die eingefrorene Bewertung vom Starttag."""
    alle = sorted((ROOT / "thesen").glob("*.json"))
    return json.loads(alle[0].read_text()) if alle else None


def einfrieren() -> None:
    d, p = rechnen(), ROOT / "thesen" / f"{datetime.now(timezone.utc):%Y-%m-%d}.json"
    if these():
        raise RuntimeError("These ist schon eingefroren und wird nie geändert")
    p.parent.mkdir(exist_ok=True)
    felder = ("ticker", "boersenwert", "umsatz", "bilanz", "eingepreist", "geschafft", "reif", "start", "szenarien", "urteil", "gegenprobe", "punkte", "ziel12")
    p.write_text(json.dumps({"stand": d["stand"], "wahl": {x["id"]: [x["gross"]["ticker"], x["klein"]["ticker"]] for x in d["duelle"]}, "firmen": {x[s]["ticker"]: {k: x[s][k] for k in felder} for x in d["duelle"] for s in ("gross", "klein")}}, indent=1, ensure_ascii=False) + "\n")


def notizen() -> None:
    """Zahlen für die Notiztexte, Stand jetzt. Die Texte bleiben so, auch wenn sich Kurse und Bilanzen später ändern."""
    felder = ("boersenwert", "umsatz", "fcf", "fcf_teile", "wachstum3", "wachstum_quartal", "eingepreist", "reif")
    d = rechnen()
    (ROOT / "app/src/data/aktien-notizen.json").write_text(json.dumps({"stand": d["stand"], "firmen": {x[s]["ticker"]: {k: x[s][k] for k in felder} for x in d["duelle"] for s in ("gross", "klein")}}, indent=1) + "\n")


def laden() -> None:
    roh, caps, fest = {}, {}, these()
    for kat, (_, gross, kleine) in KATEGORIEN.items():
        kleine = [fest["wahl"][kat][1]] if fest else kleine  # nach der ersten Auswahl bleiben die Paare
        for t in [gross] + kleine:
            for warten in (0, 15, 45):
                time.sleep(warten or 1)
                try:
                    roh[t] = lesen(t)
                    break
                except (TypeError, ValueError, KeyError) as e:  # fehlende Zahlen werden durch Warten nicht besser
                    print(f"{t}: übersprungen, {e}")
                    break
                except Exception as e:  # noqa: BLE001
                    fehler = e
            else:
                print(f"{t}: {fehler}")
            if t not in roh:
                continue
            caps[t] = roh[t]["boersenwert"]
            print(f"{kat:10} {t:5} Börsenwert {caps[t]/1e9:9.2f} Mrd  Umsatz {roh[t]['umsatz']/1e9:8.2f}  FCF {roh[t]['fcf']/1e9:7.2f}  {roh[t]['zeitraum']}")
    out = {"geladen": datetime.now(timezone.utc).isoformat(timespec="seconds"), "wahl": {}, "kandidaten": {}, "firmen": {}}
    for kat, (_, gross, kleine) in KATEGORIEN.items():
        kleine = [fest["wahl"][kat][1]] if fest else kleine
        ok = [t for t in kleine if fest and t in caps or t in caps and KLEIN_AB <= caps[t] <= KLEIN_BIS and all(roh[t]["umsatz_jahre"]) and roh[t]["wachstum_quartal"] is not None]
        if gross not in roh or not ok:
            raise RuntimeError(f"{kat}: Daten unvollständig")
        klein = max(ok, key=caps.get)
        out["wahl"][kat] = [gross, klein]
        out["kandidaten"][kat] = {t: caps.get(t) for t in kleine}
        for t in (gross, klein):
            print(f"TEXT {t}: {roh[t].pop('quelle_text')}")
            out["firmen"][t] = roh[t]
    kontakt = os.environ.get("SEC_KONTAKT", "").strip()
    if kontakt:
        import urllib.request
        req = urllib.request.Request("https://www.sec.gov/files/company_tickers.json", headers={"User-Agent": f"LL Quant Lab {kontakt}"})
        verzeichnis = {v["ticker"]: v["cik_str"] for v in json.load(urllib.request.urlopen(req, timeout=60)).values()}
        for t, x in out["firmen"].items():
            time.sleep(.5)
            x["sec"] = sec(t, x, kontakt, verzeichnis)
            print("SEC", t, x["geschaeftsjahre"][0], {k: None if v is None else f"{v:+.2%}" for k, v in x["sec"].items()})
    else:
        print("SEC-Abgleich übersprungen: Secret SEC_KONTAKT fehlt")
    p = ROOT / "research/aktien/eingaben.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")


def rechnen() -> dict:
    d = json.loads((ROOT / "research/aktien/eingaben.json").read_text())
    fest = these()
    start = lambda t: {"these": {k: fest["firmen"][t][k] for k in ("boersenwert", "umsatz", "urteil", "ziel12")}} if fest else {}
    out = {"stand": max(x["stand"] for x in d["firmen"].values()), "these": fest and fest["stand"], "grundrate": {"kanten": KANTEN, "groessen": GROESSEN, "anteile": ANTEILE, "preise": PREISE_SEIT_2015, "inflation": INFLATION}, "duelle": []}
    for kat, (gross, klein) in d["wahl"].items():
        a, b = d["firmen"][gross], d["firmen"][klein]
        ra = bewerten(a, "gross", None)
        rb = bewerten(b, "klein", ra["reif"])
        felder = ("name", "boersenwert", "umsatz", "umsatz_jahre", "geschaeftsjahre", "bilanz", "fcf", "fcf_teile", "fcf_margen", "sec", "wachstum3", "wachstum_quartal", "ebit", "ebitda", "cash", "schulden", "aktien_wachstum", "eigenkapital", "ebit_marge_vor3")
        out["duelle"].append({"id": kat, "name": KATEGORIEN[kat][0], "gross": {"ticker": gross} | {k: a.get(k) for k in felder} | ra | start(gross), "klein": {"ticker": klein} | {k: b.get(k) for k in felder} | rb | start(klein)})
    (ROOT / "app/src/data/aktien.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    return out


def main() -> None:
    if "--laden" in sys.argv:
        laden()
    if "--einfrieren" in sys.argv:
        einfrieren()
    if "--notizen" in sys.argv:
        notizen()
    for d in rechnen()["duelle"]:
        for seite in ("gross", "klein"):
            x = d[seite]
            s, b = x["szenarien"], x["boersenwert"]
            g = "   –  " if x["eingepreist"] is None else f"{x['eingepreist']:6.1%}"
            h = " – " if x["geschafft"] is None else f"{x['geschafft']:5.1%}"
            print(f"{d['id']:10} {x['ticker']:5} {b/1e9:8.1f} Mrd  eingepreist {g}  geliefert {x['wachstum3']:6.1%}/{x['wachstum_quartal']:6.1%}  geschafft {h}  reif {x['reif']:.0%} ({x['reif_quelle']})  Wert {s['vorsichtig']/b:.2f}/{s['mitte']/b:.2f}/{s['gut']/b:.2f}  Qualität {x['punkte']}/5  {x['urteil']:12} Gegenprobe {x['gegenprobe']['marge']:.0%} → {x['gegenprobe']['urteil']}")


if __name__ == "__main__":
    main()
