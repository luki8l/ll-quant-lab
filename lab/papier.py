"""Papierdepot: Nr. 41 (IBS um 15:50 Uhr) und Nr. 42 (Anleihen am Monatsende) laufen vorwärts mit. Regeln in REGELN.md, Abschnitt Papierdepot.

Jeden Börsentag eine Datei in papier/, geschrieben vor der nächsten Eröffnung und nie geändert. Alle Ergebnisse kommen nur aus diesen Dateien.
Aufruf, nur auf GitHub: python -m lab.papier [--ersatz] schreibt den Eintrag, --rechnen die Daten für die App, --basis lief einmal vor dem Start."""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .data import ROOT

ORT = ROOT / "papier"
APP = ROOT / "app/public/papier.json"
NY = ZoneInfo("America/New_York")
ETFS = ["QQQ", "IWM", "EWJ", "EWH", "FXI", "EWU", "EWG", "EWQ", "EWP", "EWA", "EPI", "EWD", "EWS", "EWI", "EWY"]  # wie Nr. 36 und 41
ANLEIHE = "IEF"
SCHWELLE, MIN_ETFS, LETZTE = .10, 10, 3
KOSTEN = {**{e: 2e-4 for e in ETFS}, ANLEIHE: 1e-4}  # pro Weg
TEILE = ("ibs", "monatsende", "zusammen")
IRRTUM = .10  # für beide Seiten
GRENZE = float(np.log((1 - IRRTUM) / IRRTUM))


# --- Börsenkalender ---------------------------------------------------------------------------------------------------

def _ostern(j: int) -> date:
    a, b, c = j % 19, j // 100, j % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    x = h + m - 7 * n + 114
    return date(j, x // 31, x % 31 + 1)


def _nter(j: int, monat: int, wochentag: int, n: int) -> date:
    if n < 0:
        ende = date(j + monat // 12, monat % 12 + 1, 1) - timedelta(days=1)
        return ende - timedelta(days=(ende.weekday() - wochentag) % 7)
    erster = date(j, monat, 1)
    return erster + timedelta(days=(wochentag - erster.weekday()) % 7 + 7 * (n - 1))


def feiertage(j: int) -> set[date]:
    """Volle Schließtage der New Yorker Börse nach der festen Regel. Sonderschließungen (Staatstrauer) kennt sie nicht."""
    def fest(m: int, t: int) -> date | None:
        d = date(j, m, t)
        if d.weekday() == 6:
            return d + timedelta(days=1)
        if d.weekday() == 5:
            return None if (m, t) == (1, 1) else d - timedelta(days=1)
        return d

    f = {fest(1, 1), _nter(j, 1, 0, 3), _nter(j, 2, 0, 3), _ostern(j) - timedelta(days=2), _nter(j, 5, 0, -1), fest(7, 4), _nter(j, 9, 0, 1), _nter(j, 11, 3, 4), fest(12, 25)}
    if j >= 2022:
        f.add(fest(6, 19))
    return {x for x in f if x}


def boersentage(von: pd.Timestamp, bis: pd.Timestamp) -> pd.DatetimeIndex:
    zu = {pd.Timestamp(x) for j in range(von.year, bis.year + 1) for x in feiertage(j)}
    t = pd.bdate_range(von, bis)
    return t[~t.isin(zu)]


def stelle(tag: pd.Timestamp) -> int:
    """1 = letzter Börsentag des Monats, 2 = vorletzter und so weiter."""
    return int((boersentage(tag.replace(day=1), tag + pd.offsets.MonthEnd(0)) >= tag).sum())


def anleihe_halten(tag: pd.Timestamp) -> bool:
    """Zum Schluss dieses Tages im Depot, wenn der nächste Börsentag zu den letzten drei des Monats gehört."""
    return 2 <= stelle(tag) <= LETZTE + 1


def naechster(tag: pd.Timestamp) -> pd.Timestamp:
    return boersentage(tag + pd.Timedelta(days=1), tag + pd.Timedelta(days=12))[0]


def entscheidungstag(jetzt: datetime) -> pd.Timestamp | None:
    """Der letzte Börsentag, dessen Schluss vorbei ist. Leer, sobald der nächste Handelstag eröffnet hat: Dann ist es zu spät."""
    ny = jetzt.astimezone(NY)
    heute = pd.Timestamp(ny.date())
    tage = boersentage(heute - pd.Timedelta(days=12), heute)
    if len(tage) and tage[-1] == heute:
        m = ny.hour * 60 + ny.minute
        if 570 <= m < 965:
            return None
        return heute if m >= 965 else tage[-2]
    return tage[-1]


# --- Entscheiden und aufschreiben -------------------------------------------------------------------------------------

def eintrag(tag: pd.Timestamp, ib: pd.Series, jetzt: datetime | None = None, kurz: bool = False) -> dict:
    """Gewichte zum Schluss von `tag`, gehalten bis zum nächsten Schluss. ib: ehrlicher IBS je ETF, leer = kein Signal möglich."""
    ib = ib.reindex(ETFS)
    n = int(ib.notna().sum())
    ok = n >= MIN_ETFS and not kurz
    kauf = {e: round(1 / n, 8) for e in ETFS if ok and pd.notna(ib[e]) and ib[e] < SCHWELLE}
    halten = anleihe_halten(tag)
    d = {"tag": str(tag.date()), "geschrieben": jetzt.astimezone(timezone.utc).isoformat(timespec="seconds") if jetzt else None, "stelle": stelle(tag),
         "spanne": {e: None if pd.isna(ib[e]) else round(float(ib[e]), 4) for e in ETFS}, "ibs": kauf, "monatsende": {ANLEIHE: 1.0} if halten else {},
         "zusammen": {**kauf, **({ANLEIHE: round(1 - sum(kauf.values()), 8)} if halten and sum(kauf.values()) < 1 else {})}}
    if kurz:
        d["hinweis"] = "Halber Handelstag, kein IBS-Signal"
    elif not ok:
        d["hinweis"] = f"Nur {n} ETFs mit Kursen, kein IBS-Signal"
    return d


def eintraege() -> list[dict]:
    return sorted((json.loads(p.read_text()) for p in ORT.glob("20*.json")), key=lambda x: x["tag"])


def minuten() -> dict[str, pd.DataFrame]:
    """Minutenkerzen der letzten Tage von Yahoo, nur 9:30 bis 16:00 Uhr New York."""
    import time

    import yfinance as yf

    aus = {}
    for e in ETFS:
        for warten in (0, 5, 20):
            time.sleep(warten)
            try:
                d = yf.Ticker(e).history(period="5d", interval="1m", auto_adjust=False, prepost=False).dropna(subset=["Close"])
            except Exception as x:  # noqa: BLE001
                print(f"{e}: {str(x)[:120]}")
                continue
            if len(d):
                break
        else:
            print(f"{e}: keine Minutenkurse")
            continue
        z = d.index.tz_convert("America/New_York")
        x = pd.DataFrame({"tag": z.tz_localize(None).normalize(), "m": z.hour * 60 + z.minute, "high": d["High"].to_numpy(), "low": d["Low"].to_numpy(), "close": d["Close"].to_numpy()})
        aus[e] = x[(x["m"] >= 570) & (x["m"] < 960)].reset_index(drop=True)
    return aus


def aufschreiben(jetzt: datetime, ersatz: bool, laden=minuten) -> str | None:
    from .studien.ibsschluss import ZEIT, ehrlich

    tag = entscheidungstag(jetzt)
    if tag is None or (ORT / f"{tag.date()}.json").exists():
        print("Kein neuer Eintrag nötig" if tag is not None else "Börse offen, für den letzten Schluss ist es zu spät")
        return None
    mi = {e: d[d["tag"] == tag] for e, d in laden().items()}
    letzte = [int(d["m"].max()) for d in mi.values() if len(d)]
    kurz = len(letzte) >= MIN_ETFS and max(letzte) < 790  # Schluss um 13 Uhr
    ib = pd.Series({e: ehrlich(d, ZEIT).get(tag, np.nan) for e, d in mi.items() if len(d)}, dtype=float)
    print(tag.date(), "ETFs mit Signal:", int(ib.notna().sum()), "Kerzen:", {e: len(d) for e, d in mi.items()}, flush=True)
    if ib.notna().sum() < MIN_ETFS and not kurz and not ersatz:
        raise RuntimeError("Zu wenige Minutenkurse, der Ersatzlauf am Morgen versucht es noch einmal")
    ORT.mkdir(exist_ok=True)
    p = ORT / f"{tag.date()}.json"
    with p.open("x") as f:  # nie überschreiben
        f.write(json.dumps(eintrag(tag, ib, jetzt, kurz), indent=1, ensure_ascii=False) + "\n")
    return p.name


# --- Rechnen ----------------------------------------------------------------------------------------------------------

def depot(liste: list[dict], c: pd.DataFrame, zins: pd.Series) -> pd.DataFrame:
    """Rendite über dem Zins je Tag und Teil, nur aus den Einträgen. c: bereinigte Schlusskurse, zins: Zins vom letzten Handelstag bis zu diesem.
    Fehlt an einem Tag der Eintrag, wird zum Schluss alles verkauft und nichts gekauft."""
    if not liste:
        return pd.DataFrame(columns=list(TEILE))
    namen = [*ETFS, ANLEIHE]
    r, k = c[namen].pct_change(fill_method=None), pd.Series(KOSTEN)[namen].to_numpy()
    plan = {x["tag"]: x for x in liste}
    aus, alt = {}, {t: np.zeros(len(namen)) for t in TEILE}
    ab = c.index.searchsorted(pd.Timestamp(liste[0]["tag"]))
    for i in range(ab, len(c.index) - 1):
        x, zeile, z = plan.get(str(c.index[i].date()), {}), {}, float(zins.iloc[i + 1])
        for t in TEILE:
            g = np.array([x.get(t, {}).get(n, 0.0) for n in namen])
            heute = np.nan_to_num(r.iloc[i + 1].to_numpy(), nan=0.0)
            zeile[t] = float(g @ (heute - z * (g > 0)) - np.abs(g - alt[t]) @ k)
            alt[t] = g
        aus[c.index[i + 1]] = zeile
    return pd.DataFrame.from_dict(aus, orient="index", columns=list(TEILE))  # am ersten Tag noch leer


def monatswerte(x: pd.Series) -> pd.Series:
    """Summe je Monat, nur Monate, deren letzter Börsentag schon in den Daten liegt."""
    m = x.groupby(x.index.to_period("M")).sum()
    fertig = [p for p in m.index if boersentage(p.start_time, p.end_time.normalize())[-1] <= x.index[-1]]
    return m[fertig]


def beweis(x: np.ndarray, mu: float, sigma: float) -> np.ndarray:
    """Test von Wald: Summe der Log-Quotienten, Vorteil wie im Rücktest gegen gar kein Vorteil. Hört auf, sobald eine Grenze erreicht ist."""
    s = np.cumsum(mu / sigma**2 * (np.asarray(x, float) - mu / 2))
    raus = np.flatnonzero(np.abs(s) >= GRENZE)
    if len(raus):
        s[raus[0]:] = np.sign(s[raus[0]]) * GRENZE
    return s


def stand(llr: float) -> str:
    return "belegt" if llr >= GRENZE else ("widerlegt" if llr <= -GRENZE else "offen")


def schluesse(ab: str) -> tuple[pd.DataFrame, pd.Series]:
    """Bereinigte Schlusskurse und Zins je Handelstag, bis zum letzten Tag, dessen Schluss vorbei ist."""
    import yfinance as yf

    alle = [*ETFS, ANLEIHE, "^IRX"]
    for runde in range(4):  # yfinance lässt manchmal ein Kürzel aus („database is locked“), dann noch einmal einzeln nacheinander
        d = yf.download(alle, start=ab, auto_adjust=True, progress=False, threads=runde == 0)["Close"]
        if not d.reindex(columns=alle).isna().all().any():
            break
        time.sleep(10)
    d.index = pd.DatetimeIndex(d.index).tz_localize(None).normalize()
    ny = datetime.now(timezone.utc).astimezone(NY)
    heute = pd.Timestamp(ny.date())
    d = d[(d.index < heute) | ((d.index == heute) & (ny.hour * 60 + ny.minute >= 965))]
    c = d.dropna(subset=[ANLEIHE])
    if c[ETFS].iloc[-1].isna().any():
        raise RuntimeError(f"Schlusskurse fehlen: {list(c[ETFS].columns[c[ETFS].iloc[-1].isna()])}")
    return c, zinsen(d["^IRX"], c.index)


def zinsen(irx: pd.Series, idx: pd.DatetimeIndex) -> pd.Series:
    """Zins dreimonatiger US-Staatspapiere vom Vortag, für alle Kalendertage seit dem letzten Handelstag."""
    z = irx.dropna()
    z = z.reindex(idx.union(z.index)).ffill().reindex(idx).shift(1).bfill() / 100
    return z * pd.Series(idx, idx).diff().dt.days.fillna(1) / 365


def bericht(liste: list[dict], x: pd.DataFrame, basis: dict, jetzt: datetime) -> dict:
    tag = pd.Timestamp(liste[-1]["tag"]) if liste else (entscheidungstag(jetzt) or pd.Timestamp(jetzt.date()))
    kommt = boersentage(tag + pd.Timedelta(days=1), tag + pd.Timedelta(days=45))
    kauf = next(t for t in kommt if stelle(t) == LETZTE + 1)
    teile = {}
    for t in TEILE:
        b = basis["teile"][t]
        w = monatswerte(x[t]) if t == "monatsende" and len(x) else x[t]
        s = beweis(w.to_numpy(), b["mu"], b["sigma"]) if len(w) else np.array([])
        llr = float(s[-1]) if len(s) else 0.0
        teile[t] = {"n": int(len(w)), "summe": float(x[t].sum()) if len(x) else 0.0, "llr": llr, "fuellung": (llr / GRENZE + 1) / 2, "stand": stand(llr)}
    if len(x):
        for t in TEILE:
            teile[t]["nav"] = [round(float(v), 4) for v in 100 * (1 + x[t]).cumprod()]
    wert = {str(i.date()): z for i, z in x.iterrows()}
    letzte = []
    for e in liste[-12:]:
        z = wert.get(str(naechster(pd.Timestamp(e["tag"])).date()))
        letzte.append({"tag": e["tag"], "zusammen": e["zusammen"], "ergebnis": None if z is None else float(z["zusammen"])})
    return {"stand": jetzt.astimezone(timezone.utc).isoformat(timespec="seconds"), "start": liste[0]["tag"] if liste else None, "eintraege": len(liste), "tage": [str(i.date()) for i in x.index],
            "heute": liste[-1] if liste else None, "verkauf_am": str(naechster(tag).date()), "fenster": {"kauf": str(kauf.date()), "verkauf": str(boersentage(kauf, kauf + pd.offsets.MonthEnd(0))[-1].date())},
            "teile": teile, "letzte": letzte[::-1], "basis": basis, "grenze": GRENZE}


# --- Basis: einmal aus dem Rücktest, danach eingefroren -----------------------------------------------------------------

def basis_rechnen() -> dict:
    """Mittel und Schwankung derselben Regeln im Rücktest, dazu wie lange der Test braucht und wie oft er sich irrt."""
    from .studien import werkzeug as w
    from .studien.ibsschluss import ZEIT, ehrlich
    from .studien.ibsschluss import minuten as lager

    ib = pd.DataFrame({e: ehrlich(lager(e), ZEIT) for e in ETFS})
    c = pd.DataFrame({e: w.yahoo(e)["Close"] for e in [*ETFS, ANLEIHE]}).dropna(subset=[ANLEIHE])
    c = c[c.index >= "2015-12-01"]
    zins = zinsen(w.yahoo("^IRX", False)["Close"], c.index)
    ib = ib.where(c.reindex(ib.index)[ETFS].notna())
    genug = ib.index[(ib.notna().sum(axis=1) >= MIN_ETFS) & (ib.index >= "2016-01-01")]
    tage = c.index[(c.index >= genug[0]) & (c.index <= genug[-1])]
    kalender = boersentage(tage[0], tage[-1])
    ab = [str(t.date()) for t in kalender.symmetric_difference(tage)]
    liste = [eintrag(t, ib.loc[t] if t in ib.index else pd.Series(dtype=float)) for t in tage]
    x = depot(liste, c[c.index <= c.index[c.index.searchsorted(tage[-1]) + 1]], zins)
    seit = {"ibs": "2016-01-01", "monatsende": "2019-12-01", "zusammen": "2019-12-01"}
    teile = {}
    for t in TEILE:
        y = x[t][x.index >= seit[t]]
        y = monatswerte(y) if t == "monatsende" else y
        jahr = 12 if t == "monatsende" else 252
        v = y.to_numpy()
        teile[t] = {"mu": float(v.mean()), "sigma": float(v.std(ddof=1)), "n": int(len(v)), "von": str(y.index[0]) if t == "monatsende" else str(y.index[0].date()), "bis": str(y.index[-1]) if t == "monatsende" else str(y.index[-1].date()),
                    "pro_jahr": float(v.mean() * jahr), "schwankung": float(v.std(ddof=1) * jahr**.5), "sharpe": float(v.mean() / v.std(ddof=1) * jahr**.5), "t": w.t_wert(v), "je_jahr": jahr,
                    "probe": probe(v, jahr, 1 if t == "monatsende" else 10)}
    return {"gerechnet": datetime.now(timezone.utc).isoformat(timespec="seconds"), "kosten": {"IBS": 2e-4, ANLEIHE: 1e-4}, "irrtum": IRRTUM, "einsatz_ibs": float(np.mean([sum(e["ibs"].values()) for e in liste])),
            "kalender_weicht_ab": ab, "teile": teile}


def probe(v: np.ndarray, jahr: int, block: float, jahre: int = 40, zuege: int = 2000) -> dict:
    """Würfelt den Rücktest neu: einmal wie er war, einmal um sein Mittel verschoben. Zeigt Dauer bis zur Entscheidung und Irrtümer."""
    mu, sigma, aus = v.mean(), v.std(ddof=1), {}
    n = jahre * jahr
    rng = np.random.default_rng(20261222)
    for name, y in (("echt", v), ("nichts", v - mu)):
        ende, urteil = [], []
        for z in range(0, zuege, 200):
            i = bloecke_lang(len(v), block, 200, n, rng)
            s = np.cumsum(mu / sigma**2 * (y[i] - mu / 2), axis=1)
            drin = np.abs(s) >= GRENZE
            e = np.where(drin.any(axis=1), drin.argmax(axis=1), n - 1)
            ende.append(e + 1)
            urteil.append(np.where(drin.any(axis=1), np.sign(s[np.arange(200), e]), 0))
        e, u = np.concatenate(ende) / jahr, np.concatenate(urteil)
        aus[name] = {"belegt": float((u > 0).mean()), "widerlegt": float((u < 0).mean()), "offen": float((u == 0).mean()), "jahre_median": float(np.median(e)), "jahre_80": float(np.quantile(e, .8))}
    return aus


def bloecke_lang(n: int, laenge: float, zuege: int, ziel: int, rng: np.random.Generator) -> np.ndarray:
    """Zeilennummern für einen stationären Block-Bootstrap, `ziel` Schritte lang."""
    neu = rng.random((zuege, ziel)) < 1 / laenge
    neu[:, 0] = True
    start, aus, lauf = rng.integers(0, n, (zuege, ziel)), np.empty((zuege, ziel), np.int64), np.zeros(zuege, np.int64)
    for t in range(ziel):
        lauf = np.where(neu[:, t], start[:, t], (lauf + 1) % n)
        aus[:, t] = lauf
    return aus


def main(argv: list[str]) -> None:
    from .studien.werkzeug import rund

    if "--basis" in argv:
        p = ORT / "basis.json"
        if p.exists():
            raise RuntimeError("Die Basis steht schon fest")
        ORT.mkdir(exist_ok=True)
        p.write_text(json.dumps(rund(basis_rechnen(), 6), indent=1, ensure_ascii=False) + "\n")
        print(p.read_text())
        return
    jetzt = datetime.now(timezone.utc)
    if "--rechnen" not in argv:  # erst sichern, dann rechnen: Ein Fehler beim Rechnen darf keinen Eintrag kosten
        print("Eintrag:", aufschreiben(jetzt, "--ersatz" in argv))
        return
    liste, basis = eintraege(), json.loads((ORT / "basis.json").read_text())
    c, zins = schluesse(str((pd.Timestamp(liste[0]["tag"] if liste else jetzt.date()) - pd.Timedelta(days=10)).date()))
    APP.write_text(json.dumps(rund(bericht(liste, depot(liste, c, zins), basis, jetzt), 7), ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
