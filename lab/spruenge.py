"""Papierdepot, Teil 3: kleine Aktien nach einem Sprung leer verkaufen, mit echten Leihgebühren. Regeln in REGELN.md, Abschnitt „Papierdepot, Teil 3“.

Jeden Börsentag eine Datei in papier/spruenge/, geschrieben vor der nächsten Eröffnung und nie geändert. Ist ein Trade zu Ende, kommt sein Verlauf in papier/spruenge/ende/.
Aufruf, nur auf GitHub: python -m lab.spruenge [--ersatz] schreibt den Eintrag, --rechnen die Daten für die App."""
from __future__ import annotations

import ftplib
import io
import json
import sys
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .data import ROOT
from .papier import GRENZE, NY, beweis, boersentage, entscheidungstag, naechster, stand

ORT = ROOT / "papier/spruenge"
APP = ROOT / "app/public/spruenge.json"
START = pd.Timestamp("2027-01-04")  # erster Signaltag
LUECKE, UMSATZ, UMSATZ14, KURS, WERT = .05, 3.0, 5e5, 5.0, 1e9
HALTEN, PLAETZE, ANTEIL = 20, 20, 1 / 40  # je Trade ein Vierzigstel des Kapitals
NOTBREMSE = 2.0  # Schlusskurs beim Doppelten des Einstiegs: Rückkauf zur nächsten Eröffnung
SPRUNG_PRUEFEN = .5  # ab dieser Tagesbewegung muss Yahoo sie an zweiter Stelle bestätigen, bevor die Notbremse greift
QUOTE = .8  # so viele der gesuchten Aktien müssen Kurse haben
WARTEN, ARCHIV = 20, 3  # so viele Handelstage warten wir auf einen fehlenden letzten Kurs, und so lange nach dem Ende bleibt ein Verlauf noch offen
KOSTEN, KOSTEN_IWM = 25e-4, 1e-4  # je Weg
MIN_FREI = 1000  # so viele Aktien müssen zu leihen sein
MAX_GEBUEHR = 40.0  # Prozent im Jahr. Darüber frisst schon die Gebühr für 28 Kalendertage den ganzen Vorteil aus dem Rücktest auf


# --- Quellen ----------------------------------------------------------------------------------------------------------

def leihliste() -> tuple[pd.DataFrame, str]:
    """Leihgebühr in Prozent im Jahr und freie Stücke je Kürzel, aus der offenen Liste von Interactive Brokers. Dazu der Stand der Liste."""
    fehler = None
    for host in ("ftp2.interactivebrokers.com", "ftp3.interactivebrokers.com") * 2:
        try:
            b = io.BytesIO()
            with ftplib.FTP(host, timeout=90) as f:
                f.login("shortstock", "")
                f.retrbinary("RETR usa.txt", b.write)
            return liste_lesen(b.getvalue().decode("latin-1"))
        except Exception as x:  # noqa: BLE001
            fehler = x
            time.sleep(10)
    raise RuntimeError(f"Leihliste nicht erreichbar: {fehler}")


def liste_lesen(text: str) -> tuple[pd.DataFrame, str]:
    z = text.splitlines()
    kopf = next(x for x in z if x.startswith("#SYM")).lstrip("#").split("|")
    i = {n: kopf.index(n) for n in ("SYM", "CUR", "FEERATE", "AVAILABLE")}
    ende = next((x for x in z if x.startswith("#EOF")), None)
    reihen = [x.split("|") for x in z if x and not x.startswith("#")]
    if ende is None or len(reihen) < 5000:
        raise RuntimeError(f"Leihliste unvollständig: {len(reihen)} Zeilen")
    d = pd.DataFrame([(x[i["SYM"]].strip().replace(" ", "-"), x[i["CUR"]], x[i["FEERATE"]], x[i["AVAILABLE"]]) for x in reihen if len(x) >= len(kopf) - 1], columns=["sym", "cur", "gebuehr", "frei"])
    d = d[d["cur"] == "USD"]
    d["gebuehr"], d["frei"] = pd.to_numeric(d["gebuehr"], errors="coerce"), pd.to_numeric(d["frei"].str.replace(">", ""), errors="coerce")
    bof = next((x for x in z if x.startswith("#BOF")), "").split("|")
    return d.dropna(subset=["gebuehr"]).drop_duplicates("sym").set_index("sym")[["gebuehr", "frei"]], " ".join(bof[1:3])


def kleine(volumen: float = 1.4e6, feld: str = "dayvolume") -> dict[str, float]:
    """US-Aktien unter einer Milliarde Börsenwert mit genug Umsatz, aus der Suche von Yahoo. Gibt den Börsenwert zurück."""
    import yfinance as yf

    q = yf.EquityQuery("and", [yf.EquityQuery("eq", ["region", "us"]), yf.EquityQuery("lt", ["intradaymarketcap", WERT]), yf.EquityQuery("gt", ["intradaymarketcap", 1e6]), yf.EquityQuery("gt", ["intradayprice", KURS * .9]), yf.EquityQuery("gt", [feld, volumen]),
                               yf.EquityQuery("is-in", ["exchange", "NMS", "NYQ", "ASE", "NGM", "NCM"])])
    aus, von = {}, 0
    while True:
        r = yf.screen(q, offset=von, size=250, sortField="intradaymarketcap", sortAsc=True)
        z = r.get("quotes", [])
        aus |= {x["symbol"]: float(x["marketCap"]) for x in z if x.get("quoteType") == "EQUITY" and 0 < (x.get("marketCap") or 0) < WERT}
        von += 250
        if len(z) < 250 or von >= r.get("total", 0):
            return aus


def tageskurse(sym: list[str], ab: str) -> dict[str, pd.DataFrame]:
    """Tageskurse je Kürzel von Yahoo: open, close (um Splits und Dividenden bereinigt), roh (Schluss, nur um Splits bereinigt), volume, split."""
    import yfinance as yf

    aus = {}
    for i in range(0, len(sym), 100):
        teil = sym[i:i + 100]
        d = yf.download(teil, start=ab, auto_adjust=False, actions=True, progress=False, threads=4, group_by="ticker")
        for s in teil:
            if s not in d.columns.get_level_values(0):
                continue
            x = d[s].dropna(subset=["Close", "Open"])
            if len(x):
                f = x["Adj Close"] / x["Close"]
                y = pd.DataFrame({"open": x["Open"] * f, "close": x["Adj Close"], "offen": x["Open"], "roh": x["Close"], "volume": x["Volume"], "split": x["Stock Splits"]})
                y.index = pd.DatetimeIndex(y.index).tz_localize(None).normalize()
                aus[s] = y
    return aus


# --- Signal -----------------------------------------------------------------------------------------------------------

def merkmale(d: pd.DataFrame) -> pd.DataFrame:
    """Je Tag: Lücke zur Eröffnung, Umsatz im Vergleich zu den 14 Tagen davor, ob ein Split in diesen Zeitraum fällt."""
    schnitt = d["volume"].rolling(14, min_periods=14).mean().shift(1)
    split = (d["split"].fillna(0) != 0).astype(int).rolling(15, min_periods=1).max() > 0
    return pd.DataFrame({"luecke": d["offen"] / d["roh"].shift(1) - 1, "umsatz": d["volume"] / schnitt, "umsatz14": schnitt, "kurs": d["roh"], "split": split})


def signal(m: pd.DataFrame) -> pd.Series:
    return (m["luecke"] >= LUECKE) & (m["umsatz"] >= UMSATZ) & (m["umsatz14"] >= UMSATZ14) & (m["kurs"] > KURS) & ~m["split"]


# --- Entscheiden und aufschreiben ---------------------------------------------------------------------------------------

def eintraege() -> list[dict]:
    return sorted((json.loads(p.read_text()) for p in ORT.glob("20*.json")), key=lambda x: x["tag"])


def letzter_tag(tag: pd.Timestamp) -> pd.Timestamp:
    """Schluss des 20. Handelstags nach dem Signaltag, dann wird zurückgekauft."""
    return boersentage(tag + pd.Timedelta(days=1), tag + pd.Timedelta(days=45))[HALTEN - 1]


def bremse(liste: list[dict], sym: str, signal: str) -> str | None:
    """Tag des Eintrags, der für diesen Trade die Notbremse gezogen hat."""
    ende = str(letzter_tag(pd.Timestamp(signal)).date())
    return next((e["tag"] for e in liste if signal < e["tag"] < ende and sym in e.get("raus", [])), None)


def offen_nach(liste: list[dict], tag: pd.Timestamp) -> dict[str, str]:
    """Positionen, die nach dem Schluss von `tag` weiterlaufen: Kürzel und Signaltag. Nur aus den Einträgen vor diesem Tag."""
    return {n["sym"]: e["tag"] for e in liste if pd.Timestamp(e["tag"]) < tag for n in e["neu"] if letzter_tag(pd.Timestamp(e["tag"])) > tag and not bremse(liste, n["sym"], e["tag"]) and not ausgefallen(liste, n["sym"], e["tag"])}


def ausgefallen(liste: list[dict], sym: str, signal: str) -> bool:
    """Die Aktie hat am Einstiegstag nicht eröffnet. Das steht in einem Eintrag danach."""
    letzter = str(letzter_tag(pd.Timestamp(signal)).date())
    return any(sym in e.get("ausgefallen", []) for e in liste if signal < e["tag"] <= letzter)


def eintrag(tag: pd.Timestamp, funde: list[dict], leihe: pd.DataFrame, stand_liste: str, liste: list[dict], jetzt: datetime | None = None, hinweis: str | None = None, lage: dict | None = None) -> dict:
    """funde: sym, luecke, umsatz, wert. lage: was heute mit den offenen Positionen los ist, siehe `pruefen`. Die Liste der offenen Positionen kommt nur aus früheren Einträgen."""
    offen = offen_nach(liste, tag)
    lage = {k: sorted(x for x in (lage or {}).get(k, []) if x in offen) for k in ("raus", "ausgefallen", "ohne_kurs", "unklar")}
    bleibt = {x: t for x, t in offen.items() if x not in lage["raus"] + lage["ausgefallen"]}
    neu, nicht = [], []
    for f in sorted(funde, key=lambda x: (-x["umsatz"], x["sym"])):
        s = f["sym"]
        z = {"sym": s, "luecke": round(f["luecke"], 4), "umsatz": round(f["umsatz"], 1), "wert_mio": round(f["wert"] / 1e6)}
        l = leihe.loc[s] if s in leihe.index else None
        if l is not None:
            z |= {"gebuehr": round(float(l["gebuehr"]), 2), "frei": None if pd.isna(l["frei"]) else int(l["frei"])}
        grund = "läuft schon" if s in offen else "nicht zu leihen" if l is None or not l["frei"] >= MIN_FREI else "zu teuer" if l["gebuehr"] > MAX_GEBUEHR else "kein Platz" if len(bleibt) + len(neu) >= PLAETZE else None
        if grund:
            nicht.append(z | {"grund": grund})
        else:
            neu.append(z)
    d = {"tag": str(tag.date()), "geschrieben": jetzt.astimezone(timezone.utc).isoformat(timespec="seconds") if jetzt else None, "leihliste": stand_liste, "neu": neu, "nicht": nicht, **lage,
         "offen": {s: {"seit": t, "gebuehr": round(float(leihe.at[s, "gebuehr"]), 2) if s in leihe.index else None} for s, t in sorted(offen.items())}}
    return d | ({"hinweis": hinweis} if hinweis else {})


def suchen(tag: pd.Timestamp) -> tuple[list[dict], int, int]:
    k = kleine()
    d = tageskurse(sorted(k), str((tag - pd.Timedelta(days=50)).date()))
    funde, da = [], 0
    for s, x in d.items():
        m = merkmale(x)
        if tag not in m.index:
            continue
        da += 1
        if bool(signal(m).loc[tag]):
            z = m.loc[tag]
            funde.append({"sym": s, "luecke": float(z["luecke"]), "umsatz": float(z["umsatz"]), "wert": k[s]})
    print(f"{tag.date()}: {len(k)} kleine Aktien mit genug Umsatz, {da} mit Kursen, {len(funde)} Signale", flush=True)
    return funde, da, len(k)


def tagesplus(sym: str) -> float | None:
    """Tagesbewegung laut Yahoo-Kurszeile. Dort ist eine Aktienzusammenlegung sofort eingerechnet, in den alten Tageskursen manchmal erst später."""
    import yfinance as yf

    try:
        x = yf.Ticker(sym).info.get("regularMarketChangePercent")
        return None if x is None else float(x) / 100
    except Exception:  # noqa: BLE001
        return None


def pruefen(liste: list[dict], tag: pd.Timestamp, zweite=None) -> dict[str, list[str]]:
    """Was heute mit den offenen Positionen los ist. raus: Schluss beim Doppelten des Einstiegs oder höher. ausgefallen: Am Einstiegstag gab es keine Eröffnung.
    ohne_kurs: heute keine Tageskerze. unklar: extremer Tagessprung, den die zweite Angabe nicht bestätigt, also keine Notbremse."""
    aus: dict[str, list[str]] = {k: [] for k in ("raus", "ausgefallen", "ohne_kurs", "unklar")}
    offen = offen_nach(liste, tag)
    if not offen:
        return aus
    d = tageskurse(sorted(offen), str((pd.Timestamp(min(offen.values())) - pd.Timedelta(days=5)).date()))
    for x, t in offen.items():
        k = d[x][d[x].index > pd.Timestamp(t)] if x in d else pd.DataFrame()
        einstieg = naechster(pd.Timestamp(t))
        if len(k) == 0 or einstieg not in k.index:
            aus["ausgefallen" if tag > einstieg and (x in d) else "ohne_kurs"].append(x)
            continue
        if tag not in k.index:
            aus["ohne_kurs"].append(x)
            continue
        if k["close"][tag] / k["open"][einstieg] >= NOTBREMSE:
            c = d[x]["close"][:tag]
            heute = float(c.iloc[-1] / c.iloc[-2] - 1) if len(c) > 1 else 0.0
            if heute >= SPRUNG_PRUEFEN:
                b = (zweite or tagesplus)(x)
                if b is None or abs(b - heute) > .2 * (1 + heute):
                    aus["unklar"].append(x)
                    continue
            aus["raus"].append(x)
    return aus


def aufschreiben(jetzt: datetime, ersatz: bool, suche=suchen, leihe=leihliste, pruefe=pruefen) -> str | None:
    tag = entscheidungstag(jetzt)
    if tag is None or tag < START or (ORT / f"{tag.date()}.json").exists():
        print("Börse offen, zu spät" if tag is None else "Noch nicht gestartet" if tag < START else "Kein neuer Eintrag nötig")
        return None
    hinweis = None
    try:
        funde, da, gesucht = suche(tag)
        if da < max(20, QUOTE * gesucht):
            raise RuntimeError(f"Nur {da} von {gesucht} Aktien mit Kursen")
    except Exception as x:  # noqa: BLE001
        if not ersatz:
            raise
        funde, hinweis = [], f"Keine Signale möglich: {str(x)[:120]}"
    l, s = leihe()
    liste = eintraege()
    lage = pruefe(liste, tag)
    ORT.mkdir(parents=True, exist_ok=True)
    p = ORT / f"{tag.date()}.json"
    with p.open("x") as f:  # nie überschreiben
        f.write(json.dumps(eintrag(tag, funde, l, s, liste, jetzt, hinweis, lage), indent=1, ensure_ascii=False) + "\n")
    return p.name


# --- Rechnen ----------------------------------------------------------------------------------------------------------

def verlauf(x: pd.DataFrame, iwm: pd.DataFrame, signal: pd.Timestamp, bis: pd.Timestamp, morgens: bool, heute: pd.Timestamp) -> tuple[pd.DataFrame | None, bool]:
    """Kurs der Aktie und des IWM im Vergleich zum Einstieg (Eröffnung des Tages nach dem Signal), je Handelstag zum Schluss. Dazu, ob der Trade zu Ende ist.
    Zurückgekauft wird am Tag `bis` zum Schluss, bei der Notbremse zur Eröffnung (morgens). Gibt es dann keinen Kurs, zählt der erste danach, spätestens nach 20 Handelstagen der letzte bekannte."""
    tage = iwm.index[(iwm.index > signal) & (iwm.index <= heute)]
    if not len(tage) or tage[0] not in x.index:
        return None, False
    ziel = next((t for t in tage if t >= bis and t in x.index), None)
    spaet = [t for t in tage if t >= bis]
    fertig = ziel is not None or len(spaet) > WARTEN
    tage = tage[tage <= (ziel if ziel is not None else spaet[WARTEN] if fertig else heute)]
    p, q = x["close"].reindex(tage).ffill(), iwm["close"][tage].copy()
    if ziel is not None and morgens:
        p.iloc[-1], q.iloc[-1] = x.at[ziel, "open"], iwm.at[ziel, "open"]
    v = pd.DataFrame({"aktie": p / x.at[tage[0], "open"], "iwm": q / iwm.at[tage[0], "open"]})
    v.attrs["echt"] = int(np.flatnonzero(tage.isin(x.index))[-1]) + 1  # so viele Tage bis zum letzten echten Kurs
    return v, fertig


def ende(liste: list[dict], sym: str, signal: str) -> tuple[pd.Timestamp, bool]:
    """Geplanter letzter Tag des Trades und ob er schon zur Eröffnung endet."""
    b = bremse(liste, sym, signal)
    return (naechster(pd.Timestamp(b)), True) if b else (letzter_tag(pd.Timestamp(signal)), False)


def trade(v: pd.DataFrame, gebuehren: dict[str, float], start_gebuehr: float, fertig: bool, kosten: float = KOSTEN) -> pd.DataFrame:
    """Gewinn je Tag im Verhältnis zum Einsatz. Stückzahl bleibt fest. gebuehren: Eintragstag -> Prozent im Jahr, gilt bis zum nächsten Schluss."""
    a, m = v["aktie"].to_numpy(), v["iwm"].to_numpy()
    kurs, gegen = -np.diff(np.r_[1.0, a]), np.diff(np.r_[1.0, m])
    leihe, g = np.zeros(len(a)), start_gebuehr
    for i in range(1, len(a)):
        g = gebuehren.get(str(v.index[i - 1].date())) or g
        leihe[i] = g / 100 / 360 * (v.index[i] - v.index[i - 1]).days * 1.02 * a[i - 1]
    k = np.zeros(len(a))
    k[0] += kosten + KOSTEN_IWM
    if fertig:
        k[-1] += kosten * a[-1] + KOSTEN_IWM * m[-1]
    return pd.DataFrame({"kurs": kurs + gegen - k, "leihe": leihe, "netto": kurs + gegen - k - leihe}, index=v.index)


def depot(liste: list[dict], wege: dict[tuple[str, str], tuple[pd.DataFrame, bool]], heute: pd.Timestamp) -> tuple[pd.DataFrame, list[dict]]:
    """Gewinn je Tag im Verhältnis zum ganzen Kapital (jeder Trade ein Vierzigstel) und die Liste der Trades."""
    summe, trades = {}, []
    geb: dict[str, dict[str, float]] = {}
    for e in liste:
        for s, z in e["offen"].items():
            if z["gebuehr"] is not None:
                geb.setdefault(s, {})[e["tag"]] = z["gebuehr"]
    for e in liste:
        for n in e["neu"]:
            bis, gebremst = ende(liste, n["sym"], e["tag"])
            z = {"sym": n["sym"], "signal": e["tag"], "bis": str(bis.date()), "luecke": n["luecke"], "gebuehr": n["gebuehr"]} | ({"bremse": True} if gebremst else {})
            v, fertig = wege.get((e["tag"], n["sym"]), (None, False))
            if ausgefallen(liste, n["sym"], e["tag"]) or v is None or not len(v):
                trades.append(z | {"stand": "ausgefallen" if ausgefallen(liste, n["sym"], e["tag"]) else "wartet"})
                continue
            z["bis"] = str(v.index[-1].date()) if fertig else z["bis"]
            x = trade(v, geb.get(n["sym"], {}), n["gebuehr"], fertig)
            for tag, r in x.iterrows():
                q = summe.setdefault(tag, np.zeros(3))
                q += r[["kurs", "leihe", "netto"]].to_numpy() * ANTEIL
            trades.append(z | {"stand": "fertig" if fertig else "läuft", "tage": int(len(x)), "kurs": float(x["kurs"].sum()), "leihe": float(x["leihe"].sum()), "netto": float(x["netto"].sum()), "weg": [round(float(q), 4) for q in v["aktie"]], "echt": v.attrs.get("echt", len(v))})
    if not liste:
        return pd.DataFrame(columns=["kurs", "leihe", "netto"]), trades
    tage = boersentage(naechster(pd.Timestamp(liste[0]["tag"])), heute)
    return pd.DataFrame([summe.get(t, np.zeros(3)) for t in tage], index=tage, columns=["kurs", "leihe", "netto"]), trades


def wege_laden(liste: list[dict], heute: pd.Timestamp) -> dict[tuple[str, str], tuple[pd.DataFrame, bool]]:
    """Fertige Trades aus dem Archiv, laufende von Yahoo. Fehlt eine Aktie dort plötzlich, gilt der zuletzt gespeicherte Weg.
    Ins Archiv kommt ein Verlauf erst drei Handelstage nach dem Ende, damit verspätete Kurse und Splits noch ankommen."""
    aus, live = {}, []
    for e in liste:
        for n in e["neu"]:
            p = ORT / "ende" / f"{e['tag']}-{n['sym']}.json"
            if p.exists():
                z = json.loads(p.read_text())
                aus[e["tag"], n["sym"]] = pd.DataFrame({"aktie": z["aktie"], "iwm": z["iwm"]}, index=pd.DatetimeIndex(z["tage"])), True
            elif pd.Timestamp(e["tag"]) < heute and not ausgefallen(liste, n["sym"], e["tag"]):
                live.append((e["tag"], n["sym"]))
    if not live:
        return aus
    d = tageskurse(sorted({x for _, x in live} | {"IWM"}), str((pd.Timestamp(min(t for t, _ in live)) - pd.Timedelta(days=5)).date()))
    iwm = d["IWM"][d["IWM"].index <= heute]
    alt = {(t["signal"], t["sym"]): t for t in json.loads(APP.read_text()).get("trades", [])} if APP.exists() else {}
    for t, x in live:
        ab, (bis, morgens) = pd.Timestamp(t), ende(liste, x, t)
        v, fertig = verlauf(d[x][d[x].index <= heute], iwm, ab, bis, morgens, heute) if x in d else (None, False)
        a = alt.get((t, x), {})
        if v is None and a.get("weg"):  # bei Yahoo verschwunden: mit dem letzten bekannten Kurs weiter
            tage = iwm.index[(iwm.index > ab) & (iwm.index <= heute)][:a.get("echt", len(a["weg"]))]
            k = pd.DataFrame({"open": a["weg"][:len(tage)], "close": a["weg"][:len(tage)]}, index=tage)
            k.iloc[0, 0] = 1.0
            v, fertig = verlauf(k, iwm, ab, tage[-1] if a["stand"] == "fertig" and a["echt"] == len(a["weg"]) else bis, morgens and a["stand"] != "fertig", heute)
        if v is None:
            print(f"{x}: kein Kurs seit {t}")
            continue
        aus[t, x] = v, fertig
        if fertig and len(boersentage(v.index[-1], heute)) > ARCHIV:
            (ORT / "ende").mkdir(parents=True, exist_ok=True)
            with (ORT / "ende" / f"{t}-{x}.json").open("x") as f:
                f.write(json.dumps({"signal": t, "sym": x, "tage": [str(i.date()) for i in v.index], "aktie": [round(float(q), 5) for q in v["aktie"]], "iwm": [round(float(q), 5) for q in v["iwm"]]}, ensure_ascii=False) + "\n")
    return aus


def urteil(x: pd.DataFrame, basis: dict) -> dict:
    """Stand des Beweisglases. Ist eine Grenze erreicht, steht das Urteil in entscheidung.json und ändert sich nicht mehr, auch wenn Kurse später berichtigt werden."""
    p = ORT / "entscheidung.json"
    if p.exists():
        return json.loads(p.read_text())
    s = beweis(x["netto"].to_numpy(), basis["mu"], basis["sigma"]) if len(x) else np.array([])
    llr = float(s[-1]) if len(s) else 0.0
    aus = {"llr": llr, "fuellung": (llr / GRENZE + 1) / 2, "stand": stand(llr), "n": int(len(x))}
    if aus["stand"] != "offen":
        i = int(np.flatnonzero(np.abs(s) >= GRENZE - 1e-12)[0])
        aus |= {"am": str(x.index[i].date()), "n": i + 1}
        with p.open("x") as f:
            f.write(json.dumps(aus, ensure_ascii=False) + "\n")
    return aus


def bericht(liste: list[dict], x: pd.DataFrame, trades: list[dict], basis: dict, jetzt: datetime) -> dict:
    fertig = [t for t in trades if t["stand"] == "fertig"]
    mitte = lambda k, l: float(np.mean([t[k] for t in l])) if l else None
    alle = [n for e in liste for n in e["neu"]]
    weg = [n for e in liste for n in e["nicht"]]
    return {"stand": jetzt.astimezone(timezone.utc).isoformat(timespec="seconds"), "beginn": str(START.date()), "eintraege": len(liste), "letzter": liste[-1]["tag"] if liste else None, "hinweis": liste[-1].get("hinweis") if liste else None,
            "tage": [str(i.date()) for i in x.index], **{f"nav_{k}": [round(float(v), 4) for v in 100 * (1 + x[k].cumsum())] for k in ("kurs", "netto")}, "leihe_summe": float(x["leihe"].sum()) if len(x) else 0.0,
            "beweis": urteil(x, basis), "trades": trades[::-1],
            "fertig": {"n": len(fertig), "kurs": mitte("kurs", fertig), "leihe": mitte("leihe", fertig), "netto": mitte("netto", fertig), "gewonnen": sum(t["netto"] > 0 for t in fertig)},
            "gebuehr_median": float(np.median([n["gebuehr"] for n in alle])) if alle else None, "nicht": {g: sum(n["grund"] == g for n in weg) for g in ("nicht zu leihen", "zu teuer", "kein Platz", "läuft schon")}, "basis": basis, "grenze": GRENZE}


def main(argv: list[str]) -> None:
    from .studien.werkzeug import rund

    jetzt = datetime.now(timezone.utc)
    if "--rechnen" not in argv and (entscheidungstag(jetzt) or START - pd.Timedelta(days=1)) < START:  # bis zum Start nur zeigen, was heute herauskäme
        tag = entscheidungstag(jetzt)
        if tag is not None:
            l, st = leihliste()
            print("Probelauf, wird nicht gespeichert:", json.dumps(eintrag(tag, suchen(tag)[0], l, st, [], jetzt), indent=1, ensure_ascii=False))
        return
    if "--rechnen" not in argv:
        print("Eintrag:", aufschreiben(jetzt, "--ersatz" in argv))
        return
    liste, basis = eintraege(), json.loads((ORT / "basis.json").read_text())
    ny = jetzt.astimezone(NY)
    heute = pd.Timestamp(ny.date())
    tage = boersentage(heute - pd.Timedelta(days=12), heute)
    heute = tage[-1] if tage[-1] < heute or ny.hour * 60 + ny.minute >= 965 else tage[-2]
    x, trades = depot(liste, wege_laden(liste, heute), heute)
    APP.write_text(json.dumps(rund(bericht(liste, x, trades, basis, jetzt), 6), ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
