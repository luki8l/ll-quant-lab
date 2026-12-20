"""Gegenrechnung zu Studie 19 (`inflation`), nur nach REGELN.md geschrieben, ohne Blick in den Lab-Code.

Lesarten, festgelegt vor dem ersten Lauf mit echten Daten:
- Jahresraten ungerundet aus dem Index. Nur bei „5 % erstmals veröffentlicht“ zählt die amtliche, auf eine Stelle gerundete Zahl
  (ungerundet steht als zweite Lesart daneben). Dieses Fenster läuft bis zum Höhepunkt.
- Zufallsfenster liegen ganz zwischen Mai 2007 und dem letzten vollen Monat mit Preisindex. Die Phase 2007/08 zählt mit, nur die ab 2021 nicht.
- „Genauso viele Treffer“ heißt mindestens so viele.
- Körbe: Mittel der Monatsrenditen aller Fonds, die am Ende des Vormonats und am Monatsende einen Kurs haben.
- Keine Handelskosten, weil die Regel keine nennt. Größter Verlust aus Monatsenden, nominal (real steht daneben).
- live.json hat nur Freitage: genommen wird der Freitag, der dem Monatsende am nächsten liegt.
- Phasen des Papers vor 2007: Daten aus dem Paper, weil die Regel allein sie nicht alle liefert. Zusammengefasst über alle Phasenmonate.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from ..data import ROOT
from .werkzeug import ORT, french, holen, yahoo

ROHSTOFF = ["GSG", "DBC", "DJP"]
TREND = ["AQMIX", "ASFYX", "PQTIX", "RYMFX", "WTMF", "DBMF"]
EINZELN = ["SPY", "IEF", "LQD", "HYG", "XLE", "GLD", "TIP", "VNQ"]
VERLIERER = ["aktien", "staat", "6040", "firmen", "hochzins"]
GEWINNER = ["rohstoffe", "trend", "energie", "gold", "tips"]
PAPIER = {"aktien": -7, "staat": -5, "6040": -6, "firmen": -7, "hochzins": -7, "rohstoffe": 14, "trend": 25, "energie": 1, "gold": 13, "tips": 2}
PHASEN_PAPIER = [("1941-04", "1942-05"), ("1946-03", "1947-03"), ("1950-08", "1951-02"), ("1966-02", "1970-01"),
                 ("1972-07", "1974-12"), ("1977-02", "1980-03"), ("1987-02", "1990-11"), ("2007-09", "2008-07")]
P = lambda s: pd.Period(s, "M")


# --- Laden ------------------------------------------------------------------------------------------------------------

def bls_lesen(texte: list[bytes]) -> pd.Series:
    """Antworten des Statistikamts zu einer Monatsreihe. Leere Monate bleiben nan."""
    x = {}
    for t in texte:
        d = json.loads(t)
        if d.get("status") != "REQUEST_SUCCEEDED":
            raise ValueError(str(d.get("message"))[:200])
        for z in d["Results"]["series"][0]["data"]:
            if "M01" <= z["period"] <= "M12":
                try:
                    x[P(f"{z['year']}-{z['period'][1:]}")] = float(z["value"])
                except ValueError:
                    x[P(f"{z['year']}-{z['period'][1:]}")] = np.nan
    s = pd.Series(x).sort_index()
    return s.reindex(pd.period_range(s.index[0], s.index[-1], freq="M"))


def vpi_laden(jahre: list[tuple[int, int]]) -> pd.Series:
    texte = []
    for a, b in jahre:
        name = f"gegen_bls_{a}_{b}.json"
        t = holen(f"https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0?startyear={a}&endyear={b}", name, tage=20)
        if b'"REQUEST_SUCCEEDED"' not in t:  # Fehlerantwort nicht im Zwischenspeicher lassen
            (ORT / name).unlink(missing_ok=True)
        texte.append(t)
    return bls_lesen(texte)


def fuellen(s: pd.Series) -> tuple[pd.Series, list[str]]:
    """Innere Lücken gerade auffüllen, leere Monate am Ende weglassen."""
    s = s[: s.last_valid_index()]
    return s.interpolate("linear"), [str(m) for m in s.index[s.isna()]]


def monatsschluss(k: pd.Series) -> pd.Series:
    """Letzter Kurs je Monat, nur wenn er aus den letzten sieben Tagen des Monats stammt."""
    k = k.dropna()
    m = k.index.to_period("M")
    letzte = ~m.duplicated(keep="last")
    s, tag = pd.Series(k.to_numpy()[letzte], m[letzte]), k.index[letzte]
    s = s[(s.index.end_time.normalize() - tag).days <= 7]
    return s.reindex(pd.period_range(s.index[0], s.index[-1], freq="M"))


# --- Rechnen ----------------------------------------------------------------------------------------------------------

def phasen(vpi: pd.Series, schwelle: float = .02, ziel: float = .05) -> list[tuple[pd.Period, pd.Period]]:
    """Beginn: erster Monat über 2 %. Ende: höchste Jahresrate, bevor es wieder auf 2 % geht. Nur wenn 5 % erreicht werden."""
    j = (vpi / vpi.shift(12) - 1).dropna().round(10)  # genau 2 % soll auch in Gleitkommazahlen genau 2 % sein
    out, i = [], 0
    while i < len(j):
        if j.iloc[i] <= schwelle:
            i += 1
            continue
        e = i
        while e < len(j) and j.iloc[e] > schwelle:
            e += 1
        stueck = j.iloc[i:e]
        if stueck.max() >= ziel and i > 0:
            out.append((stueck.index[0], stueck.idxmax()))
        i = e
    return out


def real(r: pd.Series, vpi: pd.Series, a: pd.Period, b: pd.Period) -> float:
    """Reale Gesamtrendite der Monate a bis b: vom Ende des Vormonats bis zum Ende von b."""
    x = r.reindex(pd.period_range(a, b, freq="M"))
    return float((1 + x).prod(skipna=False) / (vpi[b] / vpi[a - 1]) - 1)


def pa(g: float, n: int) -> float:
    return float((1 + g) ** (12 / n) - 1) if np.isfinite(g) else float("nan")


def korb(r: pd.DataFrame) -> pd.Series:
    return r.mean(axis=1, skipna=True)


def tipps(r: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"aktien": r["SPY"], "staat": r["IEF"], "6040": .6 * r["SPY"] + .4 * r["IEF"], "firmen": r["LQD"], "hochzins": r["HYG"],
                         "rohstoffe": korb(r[ROHSTOFF]), "trend": korb(r[TREND]), "energie": r["XLE"], "gold": r["GLD"], "tips": r["TIP"]})


def treffer(x: dict[str, float]) -> int:
    return sum(x[n] < 0 for n in VERLIERER) + sum(x[n] > 0 for n in GEWINNER)


def rangkorr(x: dict[str, float]) -> float:
    a, b = pd.Series(x)[list(PAPIER)].rank(), pd.Series(PAPIER, dtype=float).rank()
    return float(np.corrcoef(a, b)[0, 1])


def fenster(t: pd.DataFrame, vpi: pd.Series, von: pd.Period, bis: pd.Period, n: int, ohne: tuple[pd.Period, pd.Period]) -> pd.DataFrame:
    """Alle Fenster mit n Monaten zwischen von und bis, die keinen Monat mit „ohne“ gemeinsam haben."""
    out = []
    for a in pd.period_range(von, bis - (n - 1), freq="M"):
        b = a + (n - 1)
        if a <= ohne[1] and b >= ohne[0]:
            continue
        x = {s: real(t[s], vpi, a, b) for s in PAPIER}
        out.append({"start": a, "treffer": treffer(x), "rang": rangkorr(x), "verl": sum(x[s] < 0 for s in VERLIERER), "gew": sum(x[s] > 0 for s in GEWINNER),
                    "leer": any(not np.isfinite(v) for v in x.values())})
    return pd.DataFrame(out)


def urteil(p1: bool, p2: bool, p3: bool) -> str:
    return "haelt" if p1 and p2 and p3 else "kippt" if not p1 or (not p2 and not p3) else "teils"


def tiefst(nav: np.ndarray) -> float:
    nav = np.concatenate([[1.0], nav])
    return float((nav / np.maximum.accumulate(nav) - 1).min())


def schutz(t: pd.DataFrame, vpi: pd.Series, von: pd.Period, bis: pd.Period, ph: list[tuple[pd.Period, pd.Period]]) -> list[dict]:
    idx = pd.period_range(von, bis, freq="M")
    infl = (vpi / vpi.shift(1)).reindex(idx)
    drin = np.zeros(len(idx), bool)
    for a, b in ph:
        drin |= (idx >= a) & (idx <= b)
    out = []
    for x in range(0, 45, 5):
        r = ((1 - x / 100) * t["6040"] + x / 100 * (t["rohstoffe"] + t["trend"]) / 2).reindex(idx)
        re = (1 + r) / infl
        z = {"x": x}
        for k, (a, b) in enumerate(ph, 1):
            g = real(r, vpi, a, b)
            z |= {f"phase{k}": g, f"phase{k}_pa": pa(g, len(pd.period_range(a, b, freq="M")))}
        z |= {"ruhig_pa": float(re[~drin].prod() ** (12 / (~drin).sum()) - 1), "gesamt_pa": float(re.prod() ** (12 / len(re)) - 1),
              "verlust": tiefst((1 + r).cumprod().to_numpy()), "verlust_real": tiefst(re.cumprod().to_numpy())}
        out.append(z)
    return out


def freitag(wochen: pd.DatetimeIndex, m: pd.Period, nah: bool = True) -> int:
    """Nummer der Woche, die dem Monatsende am nächsten liegt, oder der letzten davor."""
    e = m.end_time.normalize()
    d = (wochen - e).days.to_numpy()
    return int(np.abs(d).argmin()) if nah else int(np.flatnonzero(d <= 0)[-1])


def unsere(live: dict, vpi: pd.Series, a: pd.Period, b: pd.Period) -> dict:
    w, out = pd.DatetimeIndex(live["wochen"]), {}
    for f, v in live["haupt"].items():
        nav, z = live["fonds"][f][v]["nav"], {"version": v}
        for n, nah in (("real", True), ("real_freitag_davor", False)):
            i, j = freitag(w, a - 1, nah), freitag(w, b, nah)
            z[n] = nav[j] / nav[i] / (vpi[b] / vpi[a - 1]) - 1 if nav[i] and nav[j] else None
            z[n + "_tage"] = [str(w[i].date()), str(w[j].date())]
        out[f] = z
    return out


def original(m: pd.DataFrame, vpi: pd.Series, ph: list[tuple[pd.Period, pd.Period]], bis: pd.Period) -> dict:
    """Reale Rendite pro Jahr in allen Phasenmonaten zusammen, in den übrigen und je Phase."""
    infl, out = vpi / vpi.shift(1), {}
    for s in m:
        r = m[s].dropna()[:bis]
        re = (1 + r) / infl.reindex(r.index)
        drin = np.zeros(len(r), bool)
        for a, b in ph:
            drin |= (r.index >= a) & (r.index <= b)
        je = [pa(real(r, vpi, a, b), len(pd.period_range(a, b, freq="M"))) for a, b in ph]
        out[s] = {"von": str(r.index[0]), "bis": str(r.index[-1]), "phasen_pa": float(re[drin].prod() ** (12 / drin.sum()) - 1), "sonst_pa": float(re[~drin].prod() ** (12 / (~drin).sum()) - 1),
                  "mittel_der_phasen": float(np.mean(je)), "je_phase": je, "monate": int(drin.sum())}
    return out


def auswerten(r: pd.DataFrame, vpi: pd.Series, bis: pd.Period) -> dict:
    """Kern: Monatsrenditen der Fonds und Preisindex hinein, Urteil und Kennzahlen heraus."""
    ph = phasen(vpi[P("2005-01"):])
    alt, neu = [x for x in ph if x[0].year == 2007][-1], [x for x in ph if x[0].year >= 2020][0]
    t, (a, b) = tipps(r), neu
    n = len(pd.period_range(a, b, freq="M"))
    x = {s: real(t[s], vpi, a, b) for s in PAPIER}
    f = fenster(t, vpi, P("2007-05"), bis, n, neu)
    hits, rk = treffer(x), rangkorr(x)
    anteil = float((f["treffer"] >= hits).mean())
    p1, p2, p3 = x["rohstoffe"] > 0 and x["trend"] > 0, all(x[s] < 0 for s in VERLIERER), hits >= 8 and anteil <= .10

    jahr = vpi / vpi.shift(12) - 1
    erst = {"amtlich": next(m for m in pd.period_range(a, b, freq="M") if round(jahr[m] * 100, 1) >= 5), "ungerundet": next(m for m in pd.period_range(a, b, freq="M") if jahr[m] >= .05)}

    def strecke(von: pd.Period, ende: pd.Period) -> dict:
        k = len(pd.period_range(von, ende, freq="M"))
        g = {s: real(t[s], vpi, von, ende) for s in PAPIER}
        return {"von": str(von), "bis": str(ende), "monate": k, "preise": float(vpi[ende] / vpi[von - 1] - 1), "real": g, "real_pa": {s: pa(v, k) for s, v in g.items()}, "treffer": treffer(g), "rang": rangkorr(g)}

    einzel = {s: real(r[s], vpi, a, b) for s in ROHSTOFF + TREND}
    alt_einzel = {s: real(r[s], vpi, *alt) for s in ROHSTOFF + TREND}
    ohne_alt = f[(f["start"] > alt[1]) | (f["start"] + (n - 1) < alt[0])]
    return {
        "urteil": urteil(p1, p2, p3), "von": str(a), "bis": str(b),
        "kriterien": [
            {"text": "Retter: Rohstoffe und Trendfolge real über null (kleinerer Wert)", "wert": min(x["rohstoffe"], x["trend"]), "grenze": 0, "erfuellt": bool(p1)},
            {"text": "Opfer: alle fünf Verlierer real unter null (größter Wert)", "wert": max(x[s] for s in VERLIERER), "grenze": 0, "erfuellt": bool(p2)},
            {"text": "Liste: mindestens acht Treffer", "wert": hits, "grenze": 8, "erfuellt": hits >= 8},
            {"text": "Liste: höchstens 10 % der anderen Fenster schaffen so viele", "wert": anteil, "grenze": .10, "erfuellt": anteil <= .10}],
        "kennzahlen": {
            "phasen_nach_regel": [[str(u), str(v)] for u, v in ph], "jahresraten": {str(m): float(jahr[m]) for m in pd.period_range(a - 1, b, freq="M")}, "jahresrate_2007": {str(m): float(jahr[m]) for m in pd.period_range(alt[0] - 1, alt[1], freq="M")},
            "phase": strecke(a, b), "einzelfonds": einzel, "trendfonds_in_phase": int(sum(np.isfinite(einzel[s]) for s in TREND)),
            "nominal": {s: float((1 + t[s][a:b]).prod() - 1) for s in PAPIER},
            "fenster": {"zahl": len(f), "erstes": str(f["start"].min()), "letztes_endet": str(f["start"].max() + (n - 1)), "leer": int(f["leer"].sum()), "anteil_mindestens_so_viele": anteil, "zahl_mindestens_so_viele": int((f["treffer"] >= hits).sum()),
                        "verteilung": {str(k): int((f["treffer"] == k).sum()) for k in range(11)}, "mittel": float(f["treffer"].mean()), "welche": [str(s) for s in f.loc[f["treffer"] >= hits, "start"]],
                        "anteil_ab_8": float((f["treffer"] >= 8).mean()), "anteil_ohne_2007": float((ohne_alt["treffer"] >= hits).mean()), "zahl_ohne_2007": len(ohne_alt)},
            "rang": {"phase": rk, "anteil_mindestens": float((f["rang"] >= rk - 1e-12).mean()), "median": float(f["rang"].median()), "p90": float(f["rang"].quantile(.9)), "max": float(f["rang"].max())},
            "alt": strecke(*alt) | {"einzelfonds": alt_einzel}, "danach": strecke(b + 1, b + 12),
            "ab_veroeffentlichung": {k: {"monat_mit_5": str(m), "ab_ende": str(m + 1)} | strecke(m + 2, b) for k, m in erst.items()},
            "schutz": schutz(t, vpi, P("2007-05"), bis, [alt, neu]),
            "extra": {s: real(r[s], vpi, a, b) for s in ("VNQ", "BTC-USD")}, "letzter_monat": str(bis),
        },
        "bild": {"verteilung": [int((f["treffer"] == k).sum()) for k in range(11)]}, "hinweise": []}


def rechnen() -> dict:
    vpi, luecken = fuellen(vpi_laden([(2004, 2013), (2014, 2023), (2024, 2026)]))
    heute = pd.Timestamp.now("UTC").tz_localize(None).normalize()
    k, erste, hin = {}, {}, []
    for s in EINZELN + ROHSTOFF + TREND + ["BTC-USD"]:
        try:
            d = yahoo(s)["Close"]
        except RuntimeError as e:
            if s in TREND:
                hin.append(f"{s} fehlt bei Yahoo: {e}")
                k[s] = pd.Series(dtype=float, index=pd.PeriodIndex([], freq="M"))
                continue
            raise
        erste[s] = [str(d.index[0].date()), str(d.index[-1].date())]
        k[s] = monatsschluss(d)
    r = pd.DataFrame(k).sort_index()
    r = r / r.shift(1) - 1
    bis = min(vpi.index[-1], heute.to_period("M") - 1)
    d = auswerten(r, vpi, bis)
    (a, b), kz = (P(d["von"]), P(d["bis"])), d["kennzahlen"]

    roh = {}  # nur mit Splits, ohne Ausschüttungen: zeigt, ob Yahoo Ausschüttungen eingerechnet hat
    for s in EINZELN + ROHSTOFF + TREND:
        if s in erste:
            m = monatsschluss(yahoo(s, False)["Close"])
            roh[s] = float((1 + (r[s][a:b])).prod() / (m[b] / m[a - 1]) - 1)
    kz |= {"tage": erste, "ausschuettung_in_phase": roh, "luecken_vpi": luecken, "vpi_stand": {str(m): float(vpi[m]) for m in (a - 1, b, vpi.index[-1])},
           "kursluecken": {s: int(r[s].loc[max(r[s].first_valid_index(), P("2007-05")): bis].isna().sum()) for s in r if r[s].notna().any()},
           "groesste_monate": {s: [float(r[s][P("2007-05"):bis].min()), float(r[s][P("2007-05"):bis].max())] for s in r if r[s].notna().any()}}
    kz["unsere"] = unsere(json.loads((ROOT / "app/public/live.json").read_text()), vpi, a, b)
    try:
        lang, _ = fuellen(vpi_laden([(y, y + 9) for y in range(1924, 2004, 10)] + [(2004, 2013), (2014, 2023)]))
        mon = lambda x: next(iter(x.values())).pipe(lambda t: t.set_axis(t.index.to_period("M"))) / 100
        f3, mo, br = mon(french("F-F_Research_Data_Factors_CSV.zip")), mon(french("F-F_Momentum_Factor_CSV.zip")), mon(french("12_Industry_Portfolios_CSV.zip"))
        m = pd.DataFrame({"aktien": f3["Mkt-RF"] + f3["RF"], "momentum": mo.iloc[:, 0] + f3["RF"] - .02 / 12, "energie": br["Enrgy"]})
        ph = [(P(u), P(v)) for u, v in PHASEN_PAPIER]
        j = lang / lang.shift(12) - 1
        kz["original"] = original(m, lang, ph, P("2020-12")) | {
            "pruefung": [{"von": str(u), "bis": str(v), "rate_davor": float(j[u - 1]), "rate_start": float(j[u]), "rate_ende": float(j[v]), "hoechste_bis_ein_jahr_danach": str(j[u:v + 12].idxmax())} for u, v in ph],
            "nach_regel": [[str(u), str(v)] for u, v in phasen(lang)], "spalten": [str(c) for c in br.columns]}
    except Exception as e:  # noqa: BLE001  Nebenrechnung darf das Urteil nicht verhindern
        hin.append(f"Gegenprobe Ken French fehlt: {str(e)[:200]}")
    d["hinweise"] = hin
    return d
