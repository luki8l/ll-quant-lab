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
    return {n["sym"]: e["tag"] for e in liste if pd.Timestamp(e["tag"]) < tag for n in e["neu"] if letzter_tag(pd.Timestamp(e["tag"])) > tag and not bremse(liste, n["sym"], e["tag"])}


def eintrag(tag: pd.Timestamp, funde: list[dict], leihe: pd.DataFrame, stand_liste: str, liste: list[dict], jetzt: datetime | None = None, hinweis: str | None = None, raus: list[str] = ()) -> dict:
    """funde: sym, luecke, umsatz, wert. raus: Positionen, bei denen heute die Notbremse greift. Die Liste der offenen Positionen kommt nur aus früheren Einträgen."""
    offen = offen_nach(liste, tag)
    raus = sorted(x for x in raus if x in offen)
    bleibt = {x: t for x, t in offen.items() if x not in raus}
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
    d = {"tag": str(tag.date()), "geschrieben": jetzt.astimezone(timezone.utc).isoformat(timespec="seconds") if jetzt else None, "leihliste": stand_liste, "neu": neu, "nicht": nicht, "raus": raus,
         "offen": {s: {"seit": t, "gebuehr": round(float(leihe.at[s, "gebuehr"]), 2) if s in leihe.index else None} for s, t in sorted(offen.items())}}
    return d | ({"hinweis": hinweis} if hinweis else {})


def suchen(tag: pd.Timestamp) -> tuple[list[dict], int]:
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
    return funde, da


def verdoppelt(liste: list[dict], tag: pd.Timestamp) -> list[str]:
    """Offene Positionen, deren Schlusskurs heute beim Doppelten des Einstiegs oder darüber liegt."""
    offen = {x: t for x, t in offen_nach(liste, tag).items() if letzter_tag(pd.Timestamp(t)) > naechster(tag)}  # am letzten Tag wird ohnehin zurückgekauft
    if not offen:
        return []
    d = tageskurse(sorted(offen), str((pd.Timestamp(min(offen.values())) - pd.Timedelta(days=5)).date()))
    aus = []
    for x, t in offen.items():
        if x not in d or tag not in d[x].index:
            print(f"{x}: heute kein Kurs")
            continue
        k = d[x][d[x].index > pd.Timestamp(t)]
        if k["close"][tag] / k["open"].iloc[0] >= NOTBREMSE:
            aus.append(x)
    return aus


def aufschreiben(jetzt: datetime, ersatz: bool, suche=suchen, leihe=leihliste, pruefe=verdoppelt) -> str | None:
    tag = entscheidungstag(jetzt)
    if tag is None or tag < START or (ORT / f"{tag.date()}.json").exists():
        print("Börse offen, zu spät" if tag is None else "Noch nicht gestartet" if tag < START else "Kein neuer Eintrag nötig")
        return None
    hinweis = None
    try:
        funde, da = suche(tag)
        if da < 20:
            raise RuntimeError(f"Nur {da} Aktien mit Kursen")
    except Exception as x:  # noqa: BLE001
        if not ersatz:
            raise
        funde, hinweis = [], f"Keine Signale möglich: {str(x)[:120]}"
    l, s = leihe()
    liste = eintraege()
    raus = pruefe(liste, tag)
    ORT.mkdir(parents=True, exist_ok=True)
    p = ORT / f"{tag.date()}.json"
    with p.open("x") as f:  # nie überschreiben
        f.write(json.dumps(eintrag(tag, funde, l, s, liste, jetzt, hinweis, raus), indent=1, ensure_ascii=False) + "\n")
    return p.name


# --- Rechnen ----------------------------------------------------------------------------------------------------------

def verlauf(x: pd.DataFrame, iwm: pd.DataFrame, ab: pd.Timestamp, bis: pd.Timestamp, morgens: bool = False) -> pd.DataFrame | None:
    """Kurs der Aktie und des IWM im Vergleich zum Einstieg (Eröffnung des Tages nach dem Signal), je Handelstag zum Schluss.
    morgens: Am letzten Tag wird schon zur Eröffnung zurückgekauft (Notbremse)."""
    tage = iwm.index[(iwm.index > ab) & (iwm.index <= bis)]
    if not len(tage) or tage[0] not in x.index:
        return None
    p = x["close"].reindex(tage).ffill()  # ausgesetzt oder verschwunden: letzter Kurs
    q = iwm["close"][tage].copy()
    if morgens and tage[-1] == bis:
        q.iloc[-1] = iwm.at[bis, "open"]
        if bis in x.index:
            p.iloc[-1] = x.at[bis, "open"]
    return pd.DataFrame({"aktie": p / x.at[tage[0], "open"], "iwm": q / iwm.at[tage[0], "open"]})


def ende(liste: list[dict], sym: str, signal: str) -> tuple[pd.Timestamp, bool]:
    """Letzter Tag des Trades und ob er schon zur Eröffnung endet."""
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


def depot(liste: list[dict], wege: dict[tuple[str, str], pd.DataFrame], heute: pd.Timestamp) -> tuple[pd.DataFrame, list[dict]]:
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
            v = wege.get((e["tag"], n["sym"]))
            if v is None or not len(v):
                trades.append(z | {"stand": "wartet"})
                continue
            fertig = v.index[-1] >= bis
            x = trade(v, geb.get(n["sym"], {}), n["gebuehr"], fertig)
            for tag, r in x.iterrows():
                q = summe.setdefault(tag, np.zeros(3))
                q += r[["kurs", "leihe", "netto"]].to_numpy() * ANTEIL
            trades.append(z | {"stand": "fertig" if fertig else "läuft", "tage": int(len(x)), "kurs": float(x["kurs"].sum()), "leihe": float(x["leihe"].sum()), "netto": float(x["netto"].sum()), "weg": [round(float(q), 4) for q in v["aktie"]]})
    if not liste:
        return pd.DataFrame(columns=["kurs", "leihe", "netto"]), trades
    tage = boersentage(naechster(pd.Timestamp(liste[0]["tag"])), heute)
    return pd.DataFrame([summe.get(t, np.zeros(3)) for t in tage], index=tage, columns=["kurs", "leihe", "netto"]), trades


def wege_laden(liste: list[dict], heute: pd.Timestamp) -> dict:
    """Fertige Trades aus dem Archiv, laufende von Yahoo. Fehlt eine Aktie dort plötzlich, gilt der zuletzt gespeicherte Weg."""
    aus, live = {}, []
    for e in liste:
        for n in e["neu"]:
            p = ORT / "ende" / f"{e['tag']}-{n['sym']}.json"
            if p.exists():
                z = json.loads(p.read_text())
                aus[e["tag"], n["sym"]] = pd.DataFrame({"aktie": z["aktie"], "iwm": z["iwm"]}, index=pd.DatetimeIndex(z["tage"]))
            elif pd.Timestamp(e["tag"]) < heute:
                live.append((e["tag"], n["sym"]))
    if not live:
        return aus
    d = tageskurse(sorted({s for _, s in live} | {"IWM"}), str((pd.Timestamp(min(t for t, _ in live)) - pd.Timedelta(days=5)).date()))
    iwm = d["IWM"][d["IWM"].index <= heute]
    alt = {(t["signal"], t["sym"]): t.get("weg") for t in json.loads(APP.read_text()).get("trades", [])} if APP.exists() else {}
    for t, s in live:
        ab, (schluss, morgens) = pd.Timestamp(t), ende(liste, s, t)
        bis = min(heute, schluss)
        v = verlauf(d[s][d[s].index <= heute], iwm, ab, bis, morgens and bis == schluss) if s in d else None
        if v is None and alt.get((t, s)):
            tage = iwm.index[(iwm.index > ab) & (iwm.index <= bis)]
            w = alt[t, s] + [alt[t, s][-1]] * (len(tage) - len(alt[t, s]))
            v = pd.DataFrame({"aktie": w[:len(tage)], "iwm": iwm["close"][tage] / iwm.at[tage[0], "open"]}, index=tage)
        if v is None:
            print(f"{s}: kein Kurs seit {t}")
            continue
        aus[t, s] = v
        if v.index[-1] >= schluss:
            (ORT / "ende").mkdir(parents=True, exist_ok=True)
            with (ORT / "ende" / f"{t}-{s}.json").open("x") as f:
                f.write(json.dumps({"signal": t, "sym": s, "tage": [str(i.date()) for i in v.index], "aktie": [round(float(q), 5) for q in v["aktie"]], "iwm": [round(float(q), 5) for q in v["iwm"]]}, ensure_ascii=False) + "\n")
    return aus


def bericht(liste: list[dict], x: pd.DataFrame, trades: list[dict], basis: dict, jetzt: datetime) -> dict:
    s = beweis(x["netto"].to_numpy(), basis["mu"], basis["sigma"]) if len(x) else np.array([])
    llr = float(s[-1]) if len(s) else 0.0
    fertig = [t for t in trades if t["stand"] == "fertig"]
    mitte = lambda k, l: float(np.mean([t[k] for t in l])) if l else None
    alle = [n for e in liste for n in e["neu"]]
    weg = [n for e in liste for n in e["nicht"]]
    return {"stand": jetzt.astimezone(timezone.utc).isoformat(timespec="seconds"), "beginn": str(START.date()), "eintraege": len(liste), "letzter": liste[-1]["tag"] if liste else None, "hinweis": liste[-1].get("hinweis") if liste else None,
            "tage": [str(i.date()) for i in x.index], **{f"nav_{k}": [round(float(v), 4) for v in 100 * (1 + x[k].cumsum())] for k in ("kurs", "netto")}, "leihe_summe": float(x["leihe"].sum()) if len(x) else 0.0,
            "beweis": {"llr": llr, "fuellung": (llr / GRENZE + 1) / 2, "stand": stand(llr), "n": int(len(x))}, "trades": trades[::-1],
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
