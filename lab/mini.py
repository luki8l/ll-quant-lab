"""Papierdepot, Teil 4: der Mini-Hedgefonds aus Nr. 53 läuft live mit. Regeln in REGELN.md, Abschnitt „Papierdepot, Teil 4“.

Am letzten Handelstag jedes Monats eine Datei in papier/mini/, geschrieben vor der nächsten Eröffnung und nie geändert. Ist der Monat vorbei, kommt die Abrechnung nach papier/mini/ende/.
Aufruf, nur auf GitHub: python -m lab.mini schreibt, was fällig ist, --rechnen die Daten für die App. Ränge und Gewichte kommen aus demselben Rechenkern wie die Studie."""
from __future__ import annotations

import io
import json
import sys
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .data import ROOT
from .papier import boersentage, entscheidungstag, naechster, stelle
from .studien import minifonds as m
from .studien import minifonds_daten as d
from .studien import werkzeug as w

ORT, APP = ROOT / "papier/mini", ROOT / "app/public/mini.json"
START = pd.Timestamp("2026-12-31")
LISTE = "https://raw.githubusercontent.com/fja05680/sp500/master/S%26P%20500%20Historical%20Components.csv"
FONDS = {"original": m.FONDS[m.ORIGINAL], "sieger": ((0, 2), 2, 0, (0, 1, 1, 1))}  # Sieger der offenen Jahre aus Nr. 53, tests/test_mini.py vergleicht mit dem Ergebnis
FORUM_N, QUOTE = 5, .97
VORHER = {"SYY": 96021, "XOM": 34088}  # neue SEC-Nummer nach einem Umbau der Firma, die alten Berichte liegen noch unter der früheren
KOSTEN = m.KOSTEN


# --- Quellen ------------------------------------------------------------------------------------------------------------

def mitglieder(tag: pd.Timestamp) -> list[str]:
    h = pd.read_csv(io.BytesIO(w.holen(LISTE, f"mini_liste_{tag.date()}.csv", tage=.5)), parse_dates=["date"]).sort_values("date")
    h = h[h["date"] <= tag]
    k = h["tickers"].iloc[-1].split(",")
    if not 495 <= len(k) <= 510 or (tag - h["date"].iloc[-1]).days > 120:
        raise RuntimeError(f"Mitgliederliste unglaubwürdig: {len(k)} Kürzel, Stand {h['date'].iloc[-1].date()}")
    return k


def kurse(symbole: list[str], ab: pd.Timestamp) -> dict[str, pd.DataFrame]:
    """Eröffnung, Schluss, bereinigter Schluss und Splits ab diesem Tag bis heute. Bis heute, weil Yahoo alte Kurse auch um spätere Splits bereinigt und wir die kennen müssen."""
    import yfinance as yf

    aus: dict[str, pd.DataFrame] = {}
    for runde in range(3):
        rest = [s for s in symbole if s not in aus]
        for i in range(0, len(rest), 60):
            x = yf.download(rest[i: i + 60], start=str(ab.date()), auto_adjust=False, actions=True, progress=False, threads=4, group_by="ticker")
            for s in rest[i: i + 60]:
                if s in x.columns.get_level_values(0):
                    y = x[s].dropna(subset=["Close"])
                    if len(y):
                        y.index = pd.DatetimeIndex(y.index).tz_localize(None).normalize()
                        aus[s] = pd.DataFrame({"o": y["Open"], "c": y["Close"], "a": y["Adj Close"], "split": y["Stock Splits"].fillna(0)}).astype(float)
            time.sleep(1)
        if len(aus) == len(symbole):
            break
        time.sleep(15)
    return aus


def aufbauen(kuerzel: list[str], k: dict[str, pd.DataFrame], tag: pd.Timestamp, cik: dict[str, int], fakten: pd.DataFrame, sic: dict[int, int]) -> tuple[m.Welt, dict]:
    """Welt mit einem einzigen Umbautag. Die zwei Handelstage danach gibt es noch nicht, dort steht der letzte Kurs, damit derselbe Rechenkern läuft."""
    erster = naechster(tag)
    zweiter = boersentage((erster + pd.offsets.MonthBegin(1)).normalize(), erster + pd.Timedelta(days=45))[0]
    kal = k["SPY"].index[k["SPY"].index <= tag].append(pd.DatetimeIndex([erster, zweiter]))
    K = d.Kurse(kal)
    for s in ["SPY", *kuerzel]:
        y = k.get(s.replace(".", "-"))
        if y is None or tag not in y.index:  # am Umbautag muss gehandelt worden sein
            continue
        splits = [(t, float(v), d.echt(float(v))) for t, v in y["split"].items() if v not in (0, 1)]
        y = y[y.index <= tag]
        z = lambda r: pd.concat([r, pd.Series([r.iloc[-1]] * 2, [erster, zweiter])])
        K.dazu(s.replace(".", "-"), z(y["o"] * y["a"] / y["c"]), z(y["a"]), z(y["c"]), splits, "yahoo")
    je = {c: g for c, g in fakten.groupby("cik")}
    D = {"kurse": K, "kal": kal, "liste": {"pleite": []}, "sic": sic, "stand": {c: d.staende(g) for c, g in je.items() if c in set(cik.values())},
         "stuecke": [{"kuerzel": s, "cik": cik.get(s), "von": pd.Timestamp("2000-01-01"), "bis": pd.Timestamp("2100-01-01"), "vorher": VORHER.get(s) if VORHER.get(s) != cik.get(s) else None, "name": s.replace(".", "-") if s.replace(".", "-") in K.c else None} for s in kuerzel]}
    m.staende_ordnen(D)
    for s, alt in VORHER.items():
        if s in cik and cik[s] != alt and (z := d.staende(fakten[fakten["cik"].isin([cik[s], alt])])):
            D["stand_echt"][cik[s], alt] = ([q["eingereicht"] for q in z], z)
    p = erster.to_period("M")
    return m.welt(D, p, p), D


def signal(tag: pd.Timestamp, vorher: dict | None = None) -> dict:
    """Der Eintrag für den Umbau nach dem Schluss von tag."""
    kuerzel = mitglieder(tag)
    heute = {d.glatt(t): c for c, ts in d.heute_kuerzel().items() for t in ts}
    cik = {s: heute[d.glatt(s)] for s in kuerzel if d.glatt(s) in heute}
    k = kurse(["SPY", *[s.replace(".", "-") for s in kuerzel]], tag - pd.Timedelta(days=480))
    fakten, sic = d.fakten(sorted({*cik.values(), *VORHER.values()}))
    W, D = aufbauen(kuerzel, k, tag, cik, fakten, sic)
    if W.drin[0].sum() < QUOTE * len(kuerzel) or min(len(W.folge[1][0]), 2 * len(W.folge[2][0])) < 400:
        raise RuntimeError(f"Zu wenige Daten: {int(W.drin[0].sum())} Kurse, {len(W.folge[1][0])} mit Value, {len(W.folge[2][0])} mit Quality")
    return eintrag(W, D, tag, vorher) | {"mitglieder": len(kuerzel), "mit_kurs": int(W.drin[0].sum()), "raenge": [len(W.folge[s][0]) for s in range(3)]}


def eintrag(W: m.Welt, D: dict, tag: pd.Timestamp, vorher: dict | None) -> dict:
    nr = {n: i for i, n in enumerate(W.namen)}
    aus: dict = {"tag": str(tag.date()), "kauf": str(naechster(tag).date()), "monat": str(W.monate[0]), "fonds": {}}
    for name, f in FONDS.items():
        alt = [{nr[s] for s in x if s in nr} for x in vorher["fonds"][name]["halten"]] if vorher else []
        z, neu = m.schritt(W, f, 0, alt)
        aus["fonds"][name] = {"gewichte": {W.namen[i]: round(float(z[i]), 5) for i in np.flatnonzero(z)}, "halten": [sorted(W.namen[i] for i in x) for x in neu]}
    C = pd.DataFrame(np.array([D["kurse"].c[n] for n in W.namen]).T).ffill(limit=5).iloc[:-2]  # ohne die zwei künftigen Tage
    note = np.where(W.drin[0], (C.tail(21).mean() / C.tail(200).mean().where(C.tail(200).notna().sum() >= 190)).to_numpy(), np.nan)
    k = np.flatnonzero(np.isfinite(note))
    top = k[np.argsort(-note[k], kind="stable")][:FORUM_N]
    aus["fonds"]["forum"] = {"liste": [W.namen[i] for i in top], "abstand": [round(float(note[i] - 1), 4) for i in top]}
    aus["listen"] = {m.SORTEN[s]: [[W.namen[i], round(float(W.werte[s, 0, i]), 4)] for i in W.folge[s][0][:6]] for s in range(3)}
    return aus


# --- Abrechnen: reine Funktionen ----------------------------------------------------------------------------------------

def umbauen(pos: dict[str, float], bar: float, e: dict, name: str) -> tuple[dict[str, float], float]:
    """Nach dem Eintrag handeln. pos: Wert je Aktie. Der Fonds aus dem Forum kürzt Gewinner nicht, die anderen gehen jeden Monat auf ihr Zielgewicht."""
    wert = bar + sum(pos.values())
    if name == "forum":
        liste, neu = e["fonds"]["forum"]["liste"], dict(pos)
        for s in list(neu):
            if s not in liste:
                bar += neu.pop(s) * (1 - KOSTEN)
        fehlt = [s for s in liste if s not in neu]
        if fehlt:
            je = min((bar + sum(neu.values())) / FORUM_N, bar / len(fehlt))
            for s in fehlt:
                neu[s] = je * (1 - KOSTEN)
                bar -= je
        return neu, bar
    ziel = {s: g * wert for s, g in e["fonds"][name]["gewichte"].items()}
    kosten = KOSTEN * sum(abs(ziel.get(s, 0) - pos.get(s, 0)) for s in {*ziel, *pos})
    rest = (wert - kosten) / wert
    ziel = {s: x * rest for s, x in ziel.items()}
    return ziel, wert - kosten - sum(ziel.values())


def verlauf(eintraege: list[dict], enden: dict[str, dict], jetzt: dict[str, float], zins_jetzt: float) -> dict:
    """Stand jedes Fonds aus 100 Dollar. enden: Monat -> Abrechnung. jetzt: Rendite je Aktie seit dem letzten Kauf."""
    aus = {}
    for name in ("original", "sieger", "forum"):
        pos, bar, monate = {}, 100.0, []
        for i, e in enumerate(eintraege):
            davor = bar + sum(pos.values())
            pos, bar = umbauen(pos, bar, e, name)
            a = enden.get(e["monat"])
            r, z = (a["renditen"], a["zins"]) if a else (jetzt, zins_jetzt)
            pos = {s: x * (1 + r.get(s, 0)) for s, x in pos.items()}
            if name != "forum":
                bar *= 1 + z
            if a:
                weg = [s for s in pos if s in a["weg"]]
                bar += sum(pos.pop(s) for s in weg)
            monate.append({"monat": e["monat"], "rendite": (bar + sum(pos.values())) / davor - 1, "fertig": bool(a)})
        wert = bar + sum(pos.values())
        aus[name] = {"wert": wert, "bar": bar / wert, "monate": monate, "positionen": sorted(({"aktie": s, "anteil": x / wert, "seit": jetzt.get(s)} for s, x in pos.items()), key=lambda x: -x["anteil"])}
    gl = sp = 100.0
    for e in eintraege:
        a = enden.get(e["monat"])
        r, z = (a["renditen"], a["zins"]) if a else (jetzt, zins_jetzt)
        gl *= 1 + .9 * r.get("RSP", 0) + .1 * z
        sp *= 1 + r.get("SPY", 0)
    return aus | {"gleich": {"wert": gl}, "spy": {"wert": sp}}


def zwischenstand(eintraege: list[dict], enden: dict[str, dict], tag: pd.Timestamp, messen) -> dict:
    """Stand nach dem Schluss von tag. Ist die neueste Auswahl noch nicht gekauft, zählt der Wert des alten Depots, gezeigt wird schon die neue Auswahl."""
    aktiv = [e for e in eintraege if pd.Timestamp(e["kauf"]) <= tag]
    r, z = {}, 0.0
    if aktiv and aktiv[-1]["monat"] not in enden:
        r, _, z = messen(aktiv[-1])
    aus = verlauf(aktiv, enden, r, z)
    if len(aktiv) < len(eintraege):
        offen = {aktiv[-1]["monat"]: {"renditen": r, "zins": z, "weg": []}} if aktiv and aktiv[-1]["monat"] not in enden else {}
        neu = verlauf(eintraege, enden | offen, {}, 0.0)
        for n in ("original", "sieger", "forum"):
            aus[n] |= {"positionen": neu[n]["positionen"], "bar": neu[n]["bar"]}
    return aus


# --- Lauf ---------------------------------------------------------------------------------------------------------------

def lesen() -> tuple[list[dict], dict[str, dict]]:
    return [json.loads(p.read_text()) for p in sorted(ORT.glob("20*.json"))], {p.stem: json.loads(p.read_text()) for p in (ORT / "ende").glob("*.json")}


def halten(e: dict) -> set[str]:
    return {s for n in FONDS for s in e["fonds"][n]["gewichte"]} | set(e["fonds"]["forum"]["liste"]) | {"SPY", "RSP"}


def renditen(e: dict, bis: pd.Timestamp, zur_eroeffnung: bool) -> tuple[dict[str, float], list[str], float]:
    """Von der Eröffnung am Kauftag bis zur Eröffnung (Abrechnung) oder zum Schluss (Zwischenstand) von bis."""
    kauf = pd.Timestamp(e["kauf"])
    k = {s: y[y.index <= bis] for s, y in kurse(sorted(halten(e)), kauf - pd.Timedelta(days=7)).items()}
    r, weg = {}, []
    for s in halten(e):
        y = k.get(s)
        if y is None or kauf not in y.index:
            raise RuntimeError(f"{s}: kein Kurs am Kauftag {kauf.date()}")
        auf = y["o"] * y["a"] / y["c"]
        if bis in y.index:
            ende = auf[bis] if zur_eroeffnung else y["a"][bis]
        else:  # verschwunden: der letzte Kurs zählt
            ende = y["a"].iloc[-1]
            weg.append(s)
        r[s] = float(ende / auf[kauf] - 1)
    zins = w.geldmarkt(k["SPY"].index[k["SPY"].index <= bis]).loc[lambda x: x.index > kauf]
    return r, sorted(weg), float(np.prod(1 + zins) - 1)


def main(jetzt: datetime) -> None:
    ORT.joinpath("ende").mkdir(parents=True, exist_ok=True)
    eintraege, enden = lesen()
    tag = entscheidungstag(jetzt)
    if tag is None:
        print("Die Börse ist offen, nichts zu tun")
        return
    for e in eintraege:
        m2 = pd.Period(e["monat"]) + 1
        h2 = boersentage(m2.start_time, m2.start_time + pd.Timedelta(days=10))[0]
        if e["monat"] not in enden and tag >= h2:
            r, weg, z = renditen(e, h2, True)
            (ORT / "ende" / f"{e['monat']}.json").write_text(json.dumps({"monat": e["monat"], "von": e["kauf"], "bis": str(h2.date()), "renditen": {s: round(x, 6) for s, x in sorted(r.items())}, "weg": weg, "zins": round(z, 7), "geschrieben": jetzt.isoformat(timespec="seconds")}, ensure_ascii=False, indent=1) + "\n")
            print("abgerechnet:", e["monat"])
    monat = str(naechster(tag).to_period("M"))
    if stelle(tag) == 1 and tag >= START and not (ORT / f"{monat}.json").exists():
        x = signal(tag, eintraege[-1] if eintraege else None) | {"geschrieben": jetzt.isoformat(timespec="seconds")}
        (ORT / f"{monat}.json").write_text(json.dumps(x, ensure_ascii=False, indent=1) + "\n")
        print("Eintrag:", monat, json.dumps(x["fonds"], ensure_ascii=False))


def rechnen(jetzt: datetime) -> None:
    eintraege, enden = lesen()
    aus: dict = {"stand": jetzt.isoformat(timespec="seconds"), "eintraege": len(eintraege), "naechster": None, "letzter": eintraege[-1] if eintraege else None}
    if eintraege:
        e = eintraege[-1]
        tag = entscheidungstag(jetzt) or boersentage(pd.Timestamp(jetzt.date()) - pd.Timedelta(days=12), pd.Timestamp(jetzt.date()) - pd.Timedelta(days=1))[-1]
        aus |= {"bis": str(tag.date()), "fonds": zwischenstand(eintraege, enden, tag, lambda x: renditen(x, tag, False))}
    APP.write_text(json.dumps(w.rund(aus, 6), ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    jetzt = datetime.now(timezone.utc)
    rechnen(jetzt) if "--rechnen" in sys.argv else main(jetzt)
