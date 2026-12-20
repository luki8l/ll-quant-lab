"""Gegenrechnung zu Studie 26 (Endspurt): Drehen die Verlierer des Tages in der letzten halben Stunde? Nur nach REGELN.md Nr. 26.

Baltussen, Da und Soebhag (2024), End-of-Day Reversal. Minutenkerzen von Hugging Face (syncster-data), Mitglieder des S&P 500 von fja05680.
Die Minutenkerzen werden sofort je Aktie auf wenige Tageswerte verdichtet und nie gespeichert.
"""
from __future__ import annotations

import io
import json
import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd

from .werkzeug import BP, ORT, frisch, holen, t_wert

HF = "https://huggingface.co/"
BAUM = HF + "api/datasets/syncster-data/historical-market-data/tree/main/{}"
DATEI = HF + "datasets/syncster-data/historical-market-data/resolve/main/"
MITGLIEDER = "https://raw.githubusercontent.com/fja05680/sp500/master/sp500_ticker_start_end.csv"
VON, SUCHE_BIS, PRUEF_VON, BIS = "2016-01-04", "2019-12-31", "2020-01-02", "2026-10-23"
UHR = {"1500": 900, "1530": 930, "1545": 945}  # Minuten nach Mitternacht, New Yorker Zeit
BASIS = ("vortag", "eroeffnung")
ANTEIL = (.1, .2)
KOSTEN = 3.0  # bp je Position: 2 beim Einstieg, 1 beim Ausstieg
PFAD = tuple(range(900, 961, 5))  # 15:00, 15:05, ..., 16:00
SPLIT = (2, 3, 4, 5, 8, 10, 15, 20, 1.5)
# Handelsschluss 13 Uhr an der NYSE im Zeitraum (Tag nach Thanksgiving, 3. Juli, Heiligabend)
KURZ = ("2016-11-25", "2017-07-03", "2017-11-24", "2018-07-03", "2018-11-23", "2018-12-24", "2019-07-03", "2019-11-29", "2019-12-24", "2020-11-27",
        "2020-12-24", "2021-11-26", "2022-11-25", "2023-07-03", "2023-11-24", "2024-07-03", "2024-11-29", "2024-12-24", "2025-07-03", "2025-11-28", "2025-12-24")
MIN_AKTIEN = 10  # weniger gültige Aktien an einem Tag: kein Handel
FAEDEN = 5
ZWISCHEN = "gegen26_tage.parquet"  # verdichtete Tageswerte, nur im Zwischenspeicher von GitHub


def name(z: str, b: str, a: float) -> str:
    return f"{z}_{b}_{int(round(a * 100))}"


VARIANTEN = [(z, b, a) for z in UHR for b in BASIS for a in ANTEIL]


# --- Verdichten (eine Aktie, Minuten -> Tage) --------------------------------------------------------------------------

def kurz(t: str) -> str:
    """Ticker ohne Punkt, Strich und Unterstrich: BRK.B, BRK-B und BRK_B werden BRKB."""
    return re.sub(r"[^A-Z0-9]", "", str(t).upper())


def tagnummer(d) -> int:
    return int((np.datetime64(pd.Timestamp(d).date(), "D") - np.datetime64("1970-01-01", "D")).astype(int))


def ortszeit(ts) -> np.ndarray:
    """Minuten seit 1970 in New Yorker Ortszeit. ts ist UTC: Zahl (s, ms, us oder ns), Text oder Zeitstempel."""
    s = pd.Series(ts)
    if pd.api.types.is_numeric_dtype(s):
        x = s.to_numpy(np.float64)
        g = float(np.nanmedian(np.abs(x)))
        t = pd.to_datetime(x.astype(np.int64), unit="s" if g < 1e11 else "ms" if g < 1e14 else "us" if g < 1e17 else "ns", utc=True)
    else:
        try:
            t = pd.to_datetime(s, utc=True, format="ISO8601")
        except (ValueError, TypeError):
            t = pd.to_datetime(s, utc=True, format="mixed")
    lokal = pd.DatetimeIndex(t).tz_convert("America/New_York").tz_localize(None)
    return lokal.to_numpy().astype("datetime64[m]").astype(np.int64)


def verdichten(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Minutenkerzen einer Aktie -> eine Zeile je New Yorker Handelstag, nur 9:30 bis 16 Uhr. ts ist der Beginn der Minute.

    auf: Eröffnung (erste Kerze ab 9:30). pT: letzter Schluss vor T. eZ: Mittel der Schlüsse der Minuten Z bis Z+4.
    n955: Kerzen ab 15:55. uv: Dollar-Umsatz, früh bis 13 Uhr, spät ab 13 Uhr. Doppelte Minuten: die letzte Zeile gilt.
    """
    df = df[df["ts"].notna()]
    k = ortszeit(df["ts"])
    o, c, v = (pd.to_numeric(df[n], errors="coerce").to_numpy(np.float64) for n in ("open", "close", "volume"))
    m = k % 1440
    sel = (m >= 570) & (m < 960) & np.isfinite(c) & (c > 0)
    k, o, c, v = k[sel], o[sel], c[sel], np.nan_to_num(v[sel])
    i = np.argsort(k, kind="stable")
    k, o, c, v = k[i], o[i], c[i], v[i]
    neu = np.r_[k[1:] != k[:-1], True] if len(k) else np.zeros(0, bool)
    doppelt = int((~neu).sum())
    k, o, c, v = k[neu], o[neu], c[neu], v[neu]
    tage = np.unique(k // 1440)
    b = tage * 1440
    o = np.where(np.isfinite(o) & (o > 0), o, c)

    def pos(t: int) -> np.ndarray:
        return np.searchsorted(k, b + t)

    def letzter(t: int) -> np.ndarray:
        j = np.maximum(pos(t) - 1, 0)
        return np.where((pos(t) > 0) & (k[j] >= b + 570), c[j], np.nan) if len(k) else np.zeros(0)

    sc, su = np.r_[0.0, np.cumsum(c)], np.r_[0.0, np.cumsum(c * v)]

    def summe(a: int, z: int, s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        lo, hi = pos(a), pos(z)
        return s[hi] - s[lo], hi - lo

    out = {"auf": o[pos(570)] if len(k) else np.zeros(0), "s13": letzter(780)}
    for t in PFAD:
        out[f"p{t}"] = letzter(t)
    for z in UHR.values():
        s, n = summe(z, z + 5, sc)
        out[f"e{z}"] = np.where(n > 0, s / np.maximum(n, 1), np.nan)
    out["n955"] = summe(955, 960, sc)[1].astype(float)
    out["uv"], out["uv_frueh"], out["uv_spaet"] = summe(570, 960, su)[0], summe(570, 780, su)[0], summe(780, 960, su)[0]
    return pd.DataFrame(out, index=pd.Index(tage, name="tag")), doppelt


# --- Laden (nur auf GitHub) --------------------------------------------------------------------------------------------

_lokal = threading.local()


def _get(url: str):
    import requests

    if not hasattr(_lokal, "s"):
        _lokal.s = requests.Session()
        _lokal.s.headers["User-Agent"] = "Mozilla/5.0 (compatible; LLQuantLab research)"
    fehler = ""
    for warten in (0, 5, 20, 60, 120):
        time.sleep(warten)
        try:
            r = _lokal.s.get(url, timeout=600)
        except Exception as e:  # noqa: BLE001
            fehler = str(e)[:120]
            continue
        if r.ok:
            return r
        fehler = f"HTTP {r.status_code}"
        if r.status_code in (401, 403, 404):
            break
    raise RuntimeError(f"{url.split('?')[0][-80:]}: {fehler}")


def liste(pfad: str, rekursiv: bool = True) -> list[dict]:
    """Einträge eines Ordners im Datensatz, seitenweise über den Link-Kopf."""
    url, out = BAUM.format(pfad) + ("?recursive=true&limit=1000" if rekursiv else "?limit=1000"), []
    while url:
        r = _get(url)
        out += r.json()
        url = r.links.get("next", {}).get("url")
    return out


def symbol(pfad: str, gesucht: set[str]) -> str | None:
    """Ticker aus dem Dateipfad. Der Dateiname ohne Endung zählt, vor einer Jahreszahl abgeschnitten (AAPL_2016).
    Den Ordner nur, wenn der Dateiname nichts sagt (2016, part-0, data). Nie den Teil vor einem Strich: BAC-L ist nicht BAC."""
    teile = pfad.split("/")
    stamm = teile[-1]
    while re.search(r"\.(parquet|csv|gz|zst|zip|bz2|xz|feather|json|txt)$", stamm, re.I):
        stamm = re.sub(r"\.[A-Za-z0-9]+$", "", stamm)
    stamm = stamm.split("=")[-1]
    kandidaten = [stamm, re.sub(r"[_-](\d{4}|\d{6}|\d{8})$", "", stamm)]
    if re.fullmatch(r"(\d+|(part|data|chunk|file|bars|minute|1m)[-_0-9]*)", stamm.lower()) and len(teile) > 1:
        kandidaten.append(teile[-2].split("=")[-1])
    return next((kurz(x) for x in kandidaten if kurz(x) in gesucht), None)


ZEIT = ("ts", "timestamp", "time", "datetime", "date", "t")
NOETIG = ZEIT + ("symbol", "open", "close", "volume", "o", "c", "v", "vol")


def lesen(b: bytes, pfad: str) -> pd.DataFrame:
    """Parquet oder CSV, Spaltennamen klein. Bei Parquet nur die nötigen Spalten, das spart Speicher."""
    if re.search(r"\.parquet$", pfad, re.I):
        import pyarrow.parquet as pq

        namen = pq.ParquetFile(io.BytesIO(b)).schema_arrow.names
        d = pd.read_parquet(io.BytesIO(b), columns=[n for n in namen if n.strip().lower() in NOETIG] or None)
    else:
        komp = next((k for e, k in ((".gz", "gzip"), (".zst", "zstd"), (".bz2", "bz2"), (".xz", "xz"), (".zip", "zip")) if pfad.lower().endswith(e)), None)
        d = pd.read_csv(io.BytesIO(b), compression=komp)
    d.columns = [str(c).strip().lower() for c in d.columns]
    if "ts" not in d:
        alt = next((c for c in ZEIT if c in d), None)
        if alt is None:
            raise RuntimeError(f"{pfad}: keine Zeitspalte, Spalten {list(d.columns)[:10]}")
        d = d.rename(columns={alt: "ts"})
    d = d.rename(columns={"vol": "volume", "v": "volume", "o": "open", "c": "close"})
    return d


def eine(sym: str, pfade: list[str]) -> tuple[str, pd.DataFrame, dict]:
    """Eine Aktie laden und sofort verdichten. Die Minutenkerzen werden danach verworfen."""
    teile, info = [], {"symbole": set(), "zeilen": 0}
    for p in pfade:
        d = lesen(_get(DATEI + p).content, p)
        if "symbol" in d:
            s = {kurz(x) for x in d["symbol"].dropna().unique()[:50]}
            info["symbole"] |= s
            if len(s) > 1:
                d = d[d["symbol"].map(kurz) == sym]
        info["zeilen"] += len(d)
        teile.append(d[["ts", "open", "close", "volume"]])
    t, doppelt = verdichten(pd.concat(teile, ignore_index=True) if len(teile) > 1 else teile[0])
    info["doppelt"] = doppelt
    return sym, t, info


def mitglieder() -> pd.DataFrame:
    d = pd.read_csv(io.BytesIO(holen(MITGLIEDER, "fja05680_sp500_ticker_start_end.csv", tage=3)))
    d.columns = [str(c).strip().lower() for c in d.columns]
    return pd.DataFrame({"kurz": d["ticker"].map(kurz), "start": pd.to_datetime(d["start_date"]), "ende": pd.to_datetime(d["end_date"])})


def laden() -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Verdichtete Tageswerte aller passenden Aktien (lang: Spalte sym) und die Mitgliederliste."""
    hinweise, m = [], mitglieder()
    gesucht = set(m.loc[(m["ende"].isna() | (m["ende"] >= VON)) & (m["start"] <= BIS), "kurz"])
    p = ORT / ZWISCHEN
    if frisch(p, 3):
        print("verdichtete Tageswerte aus dem Zwischenspeicher", flush=True)
        lang, alt = pd.read_parquet(p), p.with_suffix(".json")
        return lang, m, (json.loads(alt.read_text()) if alt.exists() else []) + [f"Tageswerte aus dem Zwischenspeicher dieses Zweigs ({lang['sym'].nunique()} Aktien)."]
    dateien = [x for x in liste("data/stocks/1m") if x.get("type") == "file"]
    print(f"{len(dateien)} Dateien im Ordner, Beispiele: {[x['path'] for x in dateien[:3]]}", flush=True)
    je: dict[str, list[str]] = {}
    for f in dateien:
        s = symbol(f["path"], gesucht | {"SPY"})
        if s:
            je.setdefault(s, []).append(f["path"])
    if "SPY" not in je:
        try:
            for o in [x["path"] for x in liste("data", False) if x.get("type") == "directory" and "etf" in x["path"].lower()]:
                for f in [x for x in liste(o + "/1m") if x.get("type") == "file"]:
                    if symbol(f["path"], {"SPY"}):
                        je.setdefault("SPY", []).append(f["path"])
        except Exception as e:  # noqa: BLE001
            print(f"SPY nicht gefunden: {e}", flush=True)
    mb = sum(x.get("size", 0) for x in dateien if symbol(x["path"], gesucht | {"SPY"})) / 1e6
    mehrere = {s_: ps for s_, ps in je.items() if len(ps) > 1}
    if mehrere:
        print(f"{len(mehrere)} Ticker mit mehreren Dateien, z. B. {list(mehrere.items())[:3]}", flush=True)
    print(f"{len(je)} passende Ticker ({sum(map(len, je.values()))} Dateien, {mb:.0f} MB), {len(gesucht)} gesuchte", flush=True)
    stuecke, fehler, doppelt, fremd = [], [], 0, []
    with ThreadPoolExecutor(FAEDEN) as ex:
        auftraege = {ex.submit(eine, s, ps): s for s, ps in je.items()}
        for i, f in enumerate(as_completed(auftraege), 1):
            s = auftraege[f]
            try:
                sym, t, info = f.result()
            except Exception as e:  # noqa: BLE001
                fehler.append(f"{s}: {str(e)[:80]}")
                continue
            doppelt += info["doppelt"]
            if info["symbole"] and sym not in info["symbole"]:
                fremd.append(f"{sym}->{sorted(info['symbole'])[:2]}")
            stuecke.append(t.assign(sym=sym).reset_index())
            if i % 50 == 0:
                print(f"{i}/{len(je)} Aktien verdichtet", flush=True)
    if len(fehler) > .1 * len(je):
        raise RuntimeError(f"zu viele Ladefehler: {fehler[:5]}")
    lang = pd.concat(stuecke, ignore_index=True)
    p.parent.mkdir(parents=True, exist_ok=True)
    lang.to_parquet(p)
    hinweise.append(f"{len(dateien)} Dateien im Ordner, {len(je)} passende Ticker geladen. Doppelte Minuten (letzte Zeile gilt): {doppelt}.")
    if mehrere:
        hinweise.append(f"{len(mehrere)} Ticker aus mehreren Dateien zusammengesetzt, z. B. {', '.join(f'{k} ({len(v)})' for k, v in list(mehrere.items())[:5])}.")
    if fehler:
        hinweise.append(f"Nicht ladbar ({len(fehler)}): {'; '.join(fehler[:8])}.")
    if fremd:
        hinweise.append(f"Symbolspalte passt nicht zum Dateinamen ({len(fremd)}): {', '.join(fremd[:8])}.")
    p.with_suffix(".json").write_text(json.dumps(hinweise, ensure_ascii=False))
    return lang, m, hinweise


# --- Tafel: Tage x Aktien ----------------------------------------------------------------------------------------------

def tafel(lang: pd.DataFrame, m: pd.DataFrame) -> dict:
    """Aus den Tageswerten Felder als Matrizen (Handelstage x Aktien), dazu Kalender, verkürzte Tage, Mitgliedschaft und Split-Tage."""
    spy = lang[lang["sym"] == "SPY"].set_index("tag") if (lang["sym"] == "SPY").any() and "SPY" not in set(m["kurz"]) else None
    lang = lang[lang["sym"] != "SPY"] if spy is not None else lang
    zahl = lang.groupby("tag")["sym"].size()
    syms = sorted(lang["sym"].unique())
    mindest = min(50, max(1, len(syms) // 2))  # ein Handelstag braucht Kurse von mindestens 50 Aktien
    tage = np.array(sorted(t for t, n in zahl.items() if n >= mindest and (t + 3) % 7 < 5 and tagnummer(VON) <= t <= tagnummer(BIS)))
    zi, si = pd.Index(tage).get_indexer(lang["tag"]), pd.Index(syms).get_indexer(lang["sym"])
    ok = zi >= 0
    felder = [c for c in lang.columns if c not in ("tag", "sym")]
    F = {}
    for f in felder:
        a = np.full((len(tage), len(syms)), np.nan)
        a[zi[ok], si[ok]] = lang[f].to_numpy(float)[ok]
        F[f] = a
    datum = pd.DatetimeIndex(tage.astype("datetime64[D]"))
    # verkürzte Tage: Liste der NYSE, dazu Tage mit fast keinem Umsatz nach 13 Uhr
    with np.errstate(invalid="ignore", divide="ignore"):
        anteil = np.nanmedian(np.where(F["uv_frueh"] > 0, F["uv_spaet"] / F["uv_frueh"], np.nan), axis=1)
    liste_k = np.isin(datum, pd.DatetimeIndex(KURZ))
    daten_k = anteil < .2
    kurztag = liste_k | daten_k
    schluss = np.where(kurztag[:, None], F["s13"], F["p960"])
    vortag = np.vstack([np.full((1, len(syms)), np.nan), schluss[:-1]])
    with np.errstate(invalid="ignore", divide="ignore"):
        q = F["auf"] / vortag
    passt = np.zeros(q.shape, bool)
    for f in list(SPLIT) + [1 / x for x in SPLIT]:
        with np.errstate(invalid="ignore"):
            passt |= np.abs(q * f - 1) <= .03
    with np.errstate(invalid="ignore"):
        split = (np.abs(q - 1) >= .3) & passt
    # Mitglieder je Tag, Anfang und Ende eingeschlossen. Ein Ticker kann mehrere Zeilen haben, er zählt einmal.
    mit = np.zeros((len(tage), len(syms)), bool)
    spalte = {s: j for j, s in enumerate(syms)}
    alle = np.zeros(len(tage))
    for s, g in m.assign(ende=m["ende"].fillna(pd.Timestamp("2100-01-01"))).groupby("kurz"):
        z = np.zeros(len(tage), bool)
        for a, e in zip(g["start"], g["ende"]):
            z |= (datum >= a) & (datum <= e)
        alle += z
        if s in spalte:
            mit[:, spalte[s]] = z
    tv = pd.DataFrame(np.where(F["uv"] > 0, F["uv"], np.nan)).rolling(21, min_periods=10).mean().shift(1).to_numpy()
    return {"datum": datum, "syms": syms, "F": F, "kurztag": kurztag, "liste_k": liste_k, "daten_k": daten_k, "vortag": vortag, "split": split,
            "mit": mit, "alle": alle, "tv": tv, "spy": spy}


def grundlage(T: dict, z: str, b: str, einstieg: str = "mittel") -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Signalrendite, Handelsrendite und gültige Aktien je Tag für Uhrzeit z und Basis b."""
    F, zm = T["F"], UHR[z]
    s, x, e = F[f"p{zm}"], F["p960"], F[f"e{zm}"]
    ref = T["vortag"] if b == "vortag" else F["auf"]
    with np.errstate(invalid="ignore", divide="ignore"):
        ok = (~T["kurztag"])[:, None] & T["mit"] & ~T["split"] & (s >= 5) & (ref > 0) & np.isfinite(e) & (F["n955"] > 0) & np.isfinite(x)
        sr = s / ref - 1
        r = x / (e if einstieg == "mittel" else s) - 1
    return np.where(ok, sr, np.nan), np.where(ok, r, np.nan), ok


def rang(wert: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """Platz je Zeile (0 = kleinster Wert), ungültige ganz hinten."""
    o = np.argsort(np.where(ok, wert, np.inf), axis=1, kind="stable")
    out = np.empty_like(o)
    np.put_along_axis(out, o, np.broadcast_to(np.arange(o.shape[1]), o.shape), axis=1)
    return out


def seiten(sr: np.ndarray, r: np.ndarray, ok: np.ndarray, a: float, datum: pd.DatetimeIndex) -> pd.DataFrame:
    """Je Tag: Mittel der Handelsrendite der schlechtesten (lang) und besten (kurz) a der gültigen Aktien, dazu aller gültigen."""
    N = ok.sum(1)
    k = np.maximum(1, np.floor(a * N + .5)).astype(int)
    p = rang(sr, ok)
    los, gew = ok & (p < k[:, None]), ok & (p >= (N - k)[:, None])
    mittel = lambda w: np.where(w.sum(1) > 0, np.where(w, r, 0).sum(1) / np.maximum(w.sum(1), 1), np.nan)
    d = pd.DataFrame({"lang": mittel(los), "kurz": mittel(gew), "alle": mittel(ok), "n": k, "N": N}, index=datum)
    d = d[N >= MIN_AKTIEN]
    d["brutto"] = .5 * d["lang"] - .5 * d["kurz"]
    return d


def auswahl(wert: np.ndarray, ok: np.ndarray, oben: int | None = None, haelfte: str | None = None) -> np.ndarray:
    """Teilmenge der gültigen Aktien nach dem Umsatz der 21 Tage davor: die oberen `oben` oder die größere/kleinere Hälfte."""
    g = ok & np.isfinite(wert)
    p = rang(-wert, g)
    if oben is not None:
        return g & (p < oben)
    n = g.sum(1)[:, None]
    return g & ((p < n // 2) if haelfte == "gross" else (p >= n // 2))


# --- Kennzahlen --------------------------------------------------------------------------------------------------------

def jahr_rendite(x: pd.Series) -> float:
    return float((1 + x).prod() - 1)


def masse(brutto: pd.Series, bp: float = KOSTEN) -> dict:
    """Tagesgewinn nach Kosten: Mittel in bp, Gewinn pro Jahr (zusammengesetzt), Sharpe Ratio aus Tageswerten, t-Wert Newey-West 10 Tage."""
    n = brutto.dropna() - bp * BP
    if len(n) < 20:
        return {"tage": len(n)}
    nav = (1 + n).cumprod()
    jahre = ((n.index[-1] - n.index[0]).days + 1) / 365.25
    return {"tage": len(n), "mittel_bp": float(n.mean() / BP), "gewinn_jahr": float(nav.iloc[-1] ** (1 / jahre) - 1), "sharpe": float(n.mean() / n.std(ddof=1) * 252**.5),
            "t": t_wert(n.to_numpy(), 10), "treffer": float((n > 0).mean()), "maxdd": float((nav / nav.cummax() - 1).min())}


def kurz_masse(d: pd.DataFrame) -> dict:
    """Nach Kosten, vor Kosten und der Rückprall je Seite vor Kosten (bp)."""
    k, v = masse(d["brutto"]), masse(d["brutto"], 0)
    return {"mittel_bp": k.get("mittel_bp"), "gewinn_jahr": k.get("gewinn_jahr"), "sharpe": k.get("sharpe"), "t": k.get("t"), "tage": k["tage"],
            "vor_kosten_bp": v.get("mittel_bp"), "vor_kosten_sharpe": v.get("sharpe"), "verlierer_bp": float(d["lang"].mean() / BP),
            "gewinner_bp": float(d["kurz"].mean() / BP), "alle_bp": float(d["alle"].mean() / BP), "aktien_je_seite": float(d["n"].mean())}


def kriterien(netto: pd.Series) -> tuple[str, list[dict], dict]:
    """Urteil nach Nr. 26 aus den Tagesgewinnen nach Kosten im Prüfzeitraum."""
    n = netto.dropna()
    mittel, t = float(n.mean()), t_wert(n.to_numpy(), 10)
    jahre = {str(j): jahr_rendite(x) for j, x in n.groupby(n.index.year)}
    plus = sum(v > 0 for j, v in jahre.items() if 2020 <= int(j) <= 2026)
    spaet = jahr_rendite(n["2024-01-01":])
    weg = math.ceil(len(n) / 100)
    rest = n.drop(n.nlargest(weg).index)
    k1, k2, k3 = mittel > 0 and t >= 3, plus >= 5 and spaet > 0, float(rest.mean()) > 0
    liste_ = [{"text": "Tagesgewinn nach Kosten in bp (muss positiv sein)", "wert": mittel / BP, "grenze": 0, "erfuellt": mittel > 0},
              {"text": "t-Wert des Tagesgewinns, Newey-West 10 Tage", "wert": t, "grenze": 3, "erfuellt": t >= 3},
              {"text": "Jahre mit Plus 2020 bis 2026", "wert": plus, "grenze": 5, "erfuellt": plus >= 5},
              {"text": "2024 bis 2026 zusammen", "wert": spaet, "grenze": 0, "erfuellt": spaet > 0},
              {"text": f"Tagesgewinn ohne die besten {weg} Tage (1 %) in bp", "wert": float(rest.mean()) / BP, "grenze": 0, "erfuellt": k3}]
    urteil = "haelt" if k1 and k2 and k3 else "teils" if mittel > 0 and t >= 2 else "kippt"
    return urteil, liste_, {"jahre": jahre, "kriterium": [k1, k2, k3], "ohne_beste_summe": float(rest.sum()), "ohne_beste_zusammen": jahr_rendite(rest)}


def monatskurve(x: pd.Series) -> list[float]:
    nav = (1 + x.dropna()).groupby(x.dropna().index.to_period("M")).prod().cumprod()
    return [round(float(v), 1) for v in nav / nav.iloc[0] * 100]


def letzte_stunde(T: dict, sr: np.ndarray, ok: np.ndarray, a: float, zeilen: np.ndarray) -> dict:
    """Mittlerer Weg von Verlierern, Gewinnern und allen gültigen Aktien ab 15 Uhr, in bp gegen den letzten Kurs vor 15 Uhr."""
    F = T["F"]
    ok = ok & np.isfinite(F["p900"]) & zeilen[:, None]
    N = ok.sum(1)
    k = np.maximum(1, np.floor(a * N + .5)).astype(int)
    p = rang(sr, ok)
    gruppen = {"verlierer": ok & (p < k[:, None]), "gewinner": ok & (p >= (N - k)[:, None]), "alle": ok}
    tag = N >= MIN_AKTIEN
    out = {g: [] for g in gruppen}
    for t in PFAD:
        with np.errstate(invalid="ignore", divide="ignore"):
            rel = F[f"p{t}"] / F["p900"] - 1
        for g, w in gruppen.items():
            w = w & np.isfinite(rel)
            je = np.where(w.sum(1) > 0, np.where(w, rel, 0).sum(1) / np.maximum(w.sum(1), 1), np.nan)
            out[g].append(round(float(np.nanmean(je[tag]) / BP), 1))
    return {"minuten": [f"{t // 60}:{t % 60:02d}" for t in PFAD], **out}


# --- Auswertung ----------------------------------------------------------------------------------------------------------

def versuch(f, hinweise: list[str], was: str, sonst=None):
    """Nebenrechnung, die nicht zählt: Ein Fehler darf das Urteil nicht verhindern, er wird gemeldet."""
    try:
        return f()
    except Exception as e:  # noqa: BLE001
        hinweise.append(f"{was} nicht gerechnet: {type(e).__name__} {str(e)[:100]}")
        return sonst


def datenpruefung(T: dict, m: pd.DataFrame, sr: np.ndarray, r: np.ndarray, ok: np.ndarray, a: float, pruef: np.ndarray) -> list[str]:
    datum, h = T["datum"], []
    gesucht = set(m.loc[(m["ende"].isna() | (m["ende"] >= VON)) & (m["start"] <= BIS), "kurz"])
    h.append(f"{len(set(T['syms']) & gesucht)} von {len(gesucht)} Tickern, die seit 2016 im Index waren, haben Minutenkurse.")
    h.append(f"Handelstage {datum[0].date()} bis {datum[-1].date()}: {len(datum)}, davon verkürzt {int(T['kurztag'].sum())} (nicht gezählt).")
    nur_daten = [str(t.date()) for t in datum[T["daten_k"] & ~T["liste_k"]]]
    nur_liste = [str(t.date()) for t in datum[T["liste_k"] & ~T["daten_k"]]]
    if nur_daten:
        h.append(f"Zusätzlich verkürzt, weil nach 13 Uhr fast kein Umsatz ({len(nur_daten)}): {', '.join(nur_daten[:10])}.")
    if nur_liste:
        h.append(f"Laut NYSE verkürzt, in den Daten aber mit Umsatz nach 13 Uhr ({len(nur_liste)}): {', '.join(nur_liste[:10])}.")
    h.append(f"Split-Tage herausgenommen: {int((T['split'] & T['mit']).sum())} Aktientage von Mitgliedern.")
    da = set(datum)
    fehlende = [t for t in pd.bdate_range(VON, BIS) if t not in da]
    h.append(f"Werktage ohne Daten (Feiertage oder Lücken): {len(fehlende)}" + (f", darunter {', '.join(str(t.date()) for t in fehlende[:12])}." if len(fehlende) > 115 else "."))
    # Ausreißer: Positionen mit mehr als 20 % Bewegung bis zum Schluss sind eher Datenfehler. Gezählt, nicht entfernt.
    p, N = rang(sr, ok), ok.sum(1)
    k = np.maximum(1, np.floor(a * N + .5)).astype(int)
    pos = ok & ((p < k[:, None]) | (p >= (N - k)[:, None])) & (N >= MIN_AKTIEN)[:, None] & pruef[:, None]
    gross = pos & (np.abs(r) > .2)
    beispiele = [f"{T['syms'][j]} {datum[i].date()} {r[i, j]:+.0%}" for i, j in list(zip(*np.nonzero(gross)))[:6]]
    h.append(f"Positionen des Siegers in der Prüfung mit über 20 % Bewegung bis zum Schluss: {int(gross.sum())} von {int(pos.sum())}" + (f", z. B. {', '.join(beispiele)}." if beispiele else "."))
    duenn = [str(t.date()) for t, n, a_, kt in zip(datum, ok.sum(1), T["alle"], T["kurztag"]) if a_ > 0 and n < .6 * a_ and not kt]
    if duenn:
        h.append(f"Tage mit weniger als 60 % gültigen Mitgliedern im Sieger ({len(duenn)}): {', '.join(duenn[:8])}.")
    return h


def deckung(T: dict, ok: np.ndarray) -> dict:
    """Je Jahr: Mitglieder laut Liste, davon mit Kursen, und gültige Aktien im Sieger (Mittel je Tag)."""
    handel = ~T["kurztag"]
    mitkurs = (T["mit"] & np.isfinite(T["F"]["p960"]))[handel].sum(1)
    gueltig, alle, jahr = ok[handel].sum(1), T["alle"][handel], T["datum"][handel].year
    return {str(j): {"mitglieder": float(alle[jahr == j].mean()), "mit_kursen": float(mitkurs[jahr == j].mean()),
                     "anteil": float(mitkurs[jahr == j].sum() / alle[jahr == j].sum()), "gueltig_sieger": float(gueltig[jahr == j].mean())} for j in sorted(set(jahr))}


def auswerten(lang: pd.DataFrame, m: pd.DataFrame, hinweise: list[str]) -> dict:
    T = tafel(lang, m)
    datum, hinweise = T["datum"], list(hinweise)
    pruef = (datum >= PRUEF_VON) & (datum <= BIS)
    teil = lambda x, von, bis: x.loc[von:bis]
    tage = {}
    for z, b, a in VARIANTEN:
        sr, r, ok = grundlage(T, z, b)
        tage[name(z, b, a)] = seiten(sr, r, ok, a, datum)
    suche = {n: kurz_masse(teil(x, VON, SUCHE_BIS)) for n, x in tage.items()}
    pruefung = {n: kurz_masse(teil(x, PRUEF_VON, BIS)) for n, x in tage.items()}
    sieger = max(suche, key=lambda n: suche[n]["sharpe"] if suche[n]["sharpe"] is not None else -np.inf)
    z, b, a = next(v for v in VARIANTEN if name(*v) == sieger)
    d = teil(tage[sieger], PRUEF_VON, BIS)
    urteil, krit, extra = kriterien(d["brutto"] - KOSTEN * BP)
    sr, r, ok = grundlage(T, z, b)
    print(f"Sieger {sieger}: Urteil {urteil}, {[round(float(c['wert']), 3) for c in krit]}", flush=True)

    # Skeptiker-Proben und Nebenrechnungen (zählen nicht)
    def proben() -> dict:
        _, r_sig, _ = grundlage(T, z, b, "signal")
        x = {"normal": tage[sieger], "einstieg_letzter_kurs": seiten(sr, r_sig, ok, a, datum), "top100_umsatz": seiten(sr, r, auswahl(T["tv"], ok, oben=100), a, datum),
             "groessere_haelfte": seiten(sr, r, auswahl(T["tv"], ok, haelfte="gross"), a, datum), "kleinere_haelfte": seiten(sr, r, auswahl(T["tv"], ok, haelfte="klein"), a, datum)}
        out = {}
        for zeit, (von, bis) in {"pruefung": (PRUEF_VON, BIS), "suche": (VON, SUCHE_BIS)}.items():
            y = {n: teil(p, von, bis) for n, p in x.items()}
            out[zeit] = {"kosten_3bp": kurz_masse(y["normal"]), "kosten_1bp": masse(y["normal"]["brutto"], 1), "vor_kosten": masse(y["normal"]["brutto"], 0),
                         "doppelte_kosten": masse(y["normal"]["brutto"], 2 * KOSTEN), "einstieg_letzter_kurs": kurz_masse(y["einstieg_letzter_kurs"]),
                         "einstieg_letzter_kurs_1bp": masse(y["einstieg_letzter_kurs"]["brutto"], 1), "top100_umsatz": kurz_masse(y["top100_umsatz"]),
                         "top100_umsatz_1bp": masse(y["top100_umsatz"]["brutto"], 1), "groessere_haelfte": kurz_masse(y["groessere_haelfte"]),
                         "kleinere_haelfte": kurz_masse(y["kleinere_haelfte"])}
        return out

    def absicherung() -> dict:
        """Nur Verlierer kaufen, mit SPY abgesichert (je die Hälfte des Kapitals). Fehlt SPY: gegen alle gültigen Aktien."""
        spy, zm = T["spy"], UHR[z]
        if spy is not None:
            sp = spy.reindex([tagnummer(t) for t in datum])
            gegen = pd.Series(sp["p960"].to_numpy() / sp[f"e{zm}"].to_numpy() - 1, index=datum).reindex(tage[sieger].index)
            wer = "SPY"
        else:
            gegen, wer = tage[sieger]["alle"], "alle gültigen Aktien gleich gewichtet (SPY fehlt im Datensatz)"
        h = .5 * tage[sieger]["lang"] - .5 * gegen
        return {"gegen": wer, "pruefung": masse(teil(h, PRUEF_VON, BIS)), "suche": masse(teil(h, VON, SUCHE_BIS))}

    def korrelation() -> float:
        x = pd.concat([y["brutto"] for y in tage.values()], axis=1, sort=True).corr().to_numpy()
        return float(np.nanmean(x[np.triu_indices(len(tage), 1)]))

    netto = d["brutto"] - KOSTEN * BP
    kenn = {"sieger": sieger, "suche": suche, "pruefung": pruefung, "kosten_bp": KOSTEN, "jahre": extra["jahre"],
            "jahre_vor_kosten": {str(j): jahr_rendite(x) for j, x in d["brutto"].groupby(d.index.year)},
            "ohne_beste": {"summe": extra["ohne_beste_summe"], "zusammen": extra["ohne_beste_zusammen"]},
            "skeptiker": versuch(proben, hinweise, "Skeptiker-Proben", {}), "absicherung": versuch(absicherung, hinweise, "Absicherung", {}),
            "schlechteste_tage": [{"tag": str(t.date()), "netto": float(v)} for t, v in netto.nsmallest(5).items()],
            "deckung": versuch(lambda: deckung(T, ok), hinweise, "Deckung je Jahr", {}), "korrelation_varianten": versuch(korrelation, hinweise, "Korrelation")}
    bild = {"start": str(tage[sieger].index[0].to_period("M")), "pruef_start": PRUEF_VON[:7],
            "reihen": {"nach_kosten": monatskurve(tage[sieger]["brutto"] - KOSTEN * BP), "vor_kosten": monatskurve(tage[sieger]["brutto"])},
            "letzte_stunde": versuch(lambda: letzte_stunde(T, sr, ok, a, pruef), hinweise, "Letzte Stunde", {})}
    hinweise += versuch(lambda: datenpruefung(T, m, sr, r, ok, a, pruef), hinweise, "Datenprüfung", [])
    hinweise.append(f"Erster und letzter Tag des Siegers in der Prüfung: {d.index[0].date()} und {d.index[-1].date()}, {len(d)} Tage.")
    return {"urteil": urteil, "von": str(d.index[0].date()), "bis": str(d.index[-1].date()), "kriterien": krit, "kennzahlen": kenn, "bild": bild, "hinweise": hinweise}


def rechnen() -> dict:
    lang, m, hinweise = laden()
    return auswerten(lang, m, hinweise)
