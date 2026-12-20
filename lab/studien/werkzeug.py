"""Gemeinsames für die Paper-Studien: offene Daten laden, einfache Depots rechnen, Unsicherheit messen."""
from __future__ import annotations

import io
import json
import os
import re
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from ..data import CACHE, ROOT

ORT = CACHE / "studien"
KREDIT = .005  # Aufschlag pro Jahr auf geliehenes Geld, wie bei den Fonds
BP = 1e-4
FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
OSAP = "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/Data-Release-2026.10/"
CBOE = "https://cdn.cboe.com/api/global/us_indices/daily_prices/"


# --- Laden (nur auf GitHub, Rohdaten bleiben im Zwischenspeicher und kommen nie ins Repo) ------------------------------

def frisch(p: Path, tage: float) -> bool:
    """Zwischenspeicher gilt nur begrenzt, sonst rechnen spätere Läufe still mit alten Daten."""
    return p.exists() and time.time() - p.stat().st_mtime < tage * 86400


def holen(url: str, name: str, kopf: dict | None = None, tage: float = 7) -> bytes:
    p = ORT / name
    if frisch(p, tage):
        return p.read_bytes()
    import requests

    for warten in (0, 10, 40):
        time.sleep(warten)
        r = requests.get(url, timeout=300, headers={"User-Agent": "Mozilla/5.0 (compatible; LLQuantLab research)"} | (kopf or {}))
        if r.ok:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(r.content)
            return r.content
    raise RuntimeError(f"{name}: HTTP {r.status_code}")


def sec_kopf() -> dict:
    k = os.environ.get("SEC_KONTAKT", "").strip()
    if not k:
        raise RuntimeError("Secret SEC_KONTAKT fehlt")
    return {"User-Agent": f"LL Quant Lab {k}"}


def yahoo(ticker: str, bereinigt: bool = True, ab: str = "1980-01-01") -> pd.DataFrame:
    """Tageskurse mit Open, High, Low, Close. bereinigt=True: Dividenden und Splits eingerechnet, sonst nur Splits. Der laufende Tag fehlt."""
    p = ORT / f"yahoo_{re.sub('[^A-Za-z0-9-]', '_', ticker)}_{'b' if bereinigt else 'r'}{'' if ab == '1980-01-01' else ab[:4]}.csv"
    if not frisch(p, .75):
        import yfinance as yf

        for warten in (0, 8, 30):
            time.sleep(warten)
            try:
                d = yf.Ticker(ticker).history(start=ab, auto_adjust=bereinigt)
            except Exception as e:  # noqa: BLE001
                print(f"{ticker}: {str(e)[:120]}")
                continue
            if len(d):
                break
        else:
            raise RuntimeError(f"{ticker}: Yahoo liefert nichts")
        d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
        d = d[~d.index.duplicated(keep="last")][["Open", "High", "Low", "Close"]].dropna(subset=["Close"])
        d = d[d.index < pd.Timestamp.now("UTC").tz_localize(None).normalize()]
        p.parent.mkdir(parents=True, exist_ok=True)
        d.rename_axis("Date").to_csv(p)
    return pd.read_csv(p, parse_dates=["Date"], index_col="Date")


def schluss(tickers: list[str]) -> pd.DataFrame:
    """Bereinigte Schlusskurse nebeneinander, gemeinsamer Kalender des ersten Tickers."""
    x = {t: yahoo(t)["Close"] for t in tickers}
    i = x[tickers[0]].index
    return pd.DataFrame({t: s.reindex(i).ffill() for t, s in x.items()})


def geldmarkt(idx: pd.DatetimeIndex) -> pd.Series:
    """Tagesrendite von 13-Wochen-T-Bills (^IRX), Zins vom Vortag."""
    z = yahoo("^IRX", False)["Close"].reindex(idx.union(yahoo("^IRX", False).index)).ffill().reindex(idx).shift(1).bfill() / 100
    tage = pd.Series(idx, idx).diff().dt.days.fillna(1)
    return (z * tage / 365).rename("cash")


def french(name: str) -> dict[str, pd.DataFrame]:
    """CSV-Zip von Ken French als Tabellen, Schlüssel ist die Überschrift. Renditen bleiben in Prozent, -99.99 und -999 werden leer."""
    z = zipfile.ZipFile(io.BytesIO(holen(FRENCH + name, name)))
    zeilen, out, titel, kopf, daten = z.read(z.namelist()[0]).decode("latin1").splitlines(), {}, "", None, []

    def fertig():
        if kopf and daten:
            d = pd.DataFrame([r[1:] for r in daten], index=[r[0] for r in daten], columns=kopf).astype(float)
            d = d.mask(d.isin([-99.99, -999.0]))
            n = len(d.index[0])
            if n in (6, 8):
                d.index = pd.to_datetime(d.index, format="%Y%m" if n == 6 else "%Y%m%d") + (pd.offsets.MonthEnd(0) if n == 6 else pd.Timedelta(0))
            t = titel or "Haupttabelle"
            while t in out:
                t += " (weitere)"
            out[t] = d

    for z_ in zeilen:
        teile = [a.strip() for a in z_.split(",")]
        if re.fullmatch(r"\d{4}|\d{6}|\d{8}", teile[0]) and len(teile) > 1 and kopf:
            daten.append(teile[: len(kopf) + 1])
            continue
        if daten:
            fertig()
            kopf, daten, titel = None, [], ""
        if len(teile) > 1 and not teile[0] and any(teile[1:]):
            kopf = teile[1:]
        elif z_.strip() and not kopf:
            titel = z_.strip()
    fertig()
    return out


def osap(datei: str) -> pd.DataFrame:
    """Datei von Open Source Asset Pricing (Chen, Zimmermann), Ausgabe Oktober 2026, CC BY 4.0."""
    b = holen(OSAP + datei.replace(" ", "%20"), "osap_" + datei.split("/")[-1])
    return pd.read_csv(io.BytesIO(b)) if datei.endswith(".csv") else pd.read_parquet(io.BytesIO(b))


def cboe(index: str) -> pd.Series:
    d = pd.read_csv(io.BytesIO(holen(f"{CBOE}{index}_History.csv", f"cboe_{index}.csv")))
    d.index = pd.to_datetime(d["DATE"], format="%m/%d/%Y")
    return d.iloc[:, -1].astype(float).rename(index)


# --- Rechnen ----------------------------------------------------------------------------------------------------------

def monatsenden(idx: pd.DatetimeIndex) -> np.ndarray:
    m = idx.to_period("M")
    return np.flatnonzero(m[:-1] != m[1:])


def depot(r: pd.DataFrame, cash: pd.Series, ziel: dict[int, np.ndarray], kosten: np.ndarray | float, verzug: int = 1, kredit: float = KREDIT) -> pd.DataFrame:
    """Depot aus Tagesrenditen r. ziel: Signaltag -> Gewichte, Rest ist Cash (negativ = Kredit). Gehandelt wird zum Schluss von Signaltag + verzug.

    Gibt je Tag Rendite nach Kosten, Rendite vor Kosten und Umsatz zurück, ab dem ersten Handelstag.
    """
    x, c, k = np.nan_to_num(r.to_numpy()), cash.to_numpy(), np.broadcast_to(np.asarray(kosten, float), (r.shape[1],))
    faellig = {i + verzug: w for i, w in ziel.items() if i + verzug < len(r)}
    t0, w, out = min(faellig), np.zeros(r.shape[1]), []
    for t in range(t0, len(r)):
        brutto = 0.0
        if t > t0:
            rest = 1 - w.sum()
            brutto = float(w @ x[t] + rest * c[t] - kredit / 252 * (max(0.0, -rest) + np.maximum(0, -w).sum()))
            w = w * (1 + x[t]) / (1 + brutto)
        um = kost = 0.0
        if t in faellig:
            neu = np.asarray(faellig[t], float)
            um, kost = float(np.abs(neu - w).sum()), float(np.abs(neu - w) @ k)
            w = neu
        out.append(((1 + brutto) * (1 - kost) - 1, brutto, um))
    return pd.DataFrame(out, r.index[t0:], ["netto", "brutto", "umsatz"])


def kennzahlen(r: pd.Series, cash: pd.Series) -> dict:
    """Wie lab.sim.stats: Rendite und Verlust aus Tageswerten, Schwankung und Sharpe Ratio aus Monatsrenditen."""
    r = r.dropna()
    nav = (1 + r).cumprod()
    mon = lambda s: (1 + s).groupby(s.index.to_period("M")).prod() - 1
    m, c = mon(r), mon(cash.reindex(r.index).fillna(0))
    ex, dd, y = m - c, nav / np.maximum(nav.cummax(), 1) - 1, ((r.index[-1] - r.index[0]).days + 1) / 365.25
    return {"von": str(r.index[0].date()), "bis": str(r.index[-1].date()), "rendite": float(nav.iloc[-1] ** (1 / y) - 1), "vola": float(m.std(ddof=1) * 12**.5),
            "sharpe": float(ex.mean() / ex.std(ddof=1) * 12**.5), "maxdd": float(dd.min()), "tief": str(dd.idxmin().date()), "endwert": float(nav.iloc[-1])}


def bloecke(n: int, laenge: float, zuege: int, seed: int = 20261220) -> np.ndarray:
    """Zeilennummern für einen stationären Block-Bootstrap: zuege x n, Blöcke im Mittel laenge lang."""
    rng = np.random.default_rng(seed)
    neu = rng.random((zuege, n)) < 1 / laenge
    neu[:, 0] = True
    start, out = rng.integers(0, n, (zuege, n)), np.empty((zuege, n), np.int64)
    lauf = np.zeros(zuege, np.int64)
    for t in range(n):
        lauf = np.where(neu[:, t], start[:, t], (lauf + 1) % n)
        out[:, t] = lauf
    return out


def t_wert(x: np.ndarray, lags: int = 6) -> float:
    """t-Wert des Mittels mit Newey-West-Standardfehler."""
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    n, e = len(x), x - x.mean()
    s = e @ e / n + 2 * sum((1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, lags + 1))
    return float(x.mean() / np.sqrt(s / n))


def rund(x, stellen: int = 5):
    """Zahlen für die App kürzen, nan wird leer."""
    if isinstance(x, dict):
        return {str(k): rund(v, stellen) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [rund(v, stellen) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else float(f"{float(x):.{stellen}g}")
    return x


def schreiben(name: str, d: dict) -> None:
    p = ROOT / "app/src/data/studien" / f"{name}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rund(d), ensure_ascii=False, separators=(",", ":")) + "\n")
    alle = {q.stem: json.loads(q.read_text()).get("urteil") for q in sorted(p.parent.glob("*.json"))}  # Verzeichnis für die Übersicht der App
    (p.parents[1] / "urteile.json").write_text(json.dumps({k: v for k, v in alle.items() if v}, indent=1) + "\n")
    text = json.dumps(rund(d), ensure_ascii=False, indent=1)
    print(text[:60000] + ("\n(hier abgeschnitten, ganz als Download am Lauf)" if len(text) > 60000 else ""), flush=True)
