"""Gegenrechnung zu Studie 29 (Eindeckungstage) und 30 (Leerverkaufsfluss), eigener Code, nur nach REGELN.md Nr. 29 und 30.

Vor der ersten Rechnung festgelegt, wo REGELN.md offen ist:
- Handel zum Schluss des ersten Handelstags nach dem Signaltag („Wo nichts anderes steht“ der zweiten Paper-Runde).
  Nr. 29 hält bis zum Schluss des ersten Handelstags im Folgemonat. Der Monat heißt nach dem Haltemonat. Zur Ansicht: Handel am Signaltag.
- Nr. 29, Stichtag: der letzte Stichtag, der höchstens auf den 14. Kalendertag vor dem Signaltag fällt. Als Stichtag zählt ein Datum nur,
  wenn es mindestens halb so viele Kürzel hat wie die Stichtage um es herum (Median).
- Stammaktie: Kürzel nur aus 1 bis 5 Großbuchstaben. Fünf Buchstaben mit W, R oder U am Ende gelten als Optionsschein, Recht oder Einheit.
- Kurs und Börsenwert am Signaltag selbst. Fehlt der Börsenwert, Kurs mal letzte bekannte Aktienzahl.
- Eindeckungstage aus der Spalte days_to_cover, nur endlich, ab 0 und mit mittlerem Tagesumsatz über 0.
- Gruppen: aufsteigend sortiert, Gleichstand nach Kürzel, Gruppe = Platz mal Gruppenzahl durch Anzahl (abgerundet).
- Kosten 10 bp auf |Ziel minus Gewicht nach der Drift|. Verschwundene Aktien sind schon Bargeld (Rendite 0, kein Verkauf).
  Leihgebühr 3 %/12 je Monat (Nr. 29) und 3 %/252 je Handelstag (Nr. 30) auf die leer verkaufte Seite. Netto = (1 + brutto)(1 − Kosten) − 1 − Gebühr.
- Kriterium 3 bei Nr. 29: tägliche Faktoren von Ken French, über genau unsere Haltemonate aufgezinst, Monatsrenditen nach Kosten, Newey-West 3.
  Zur Ansicht dasselbe mit der Monatsdatei (Kalendermonat).
- Nr. 30: Tagesanteil nur an Tagen mit Gesamtvolumen über 0, Mittel der Tagesanteile. Mehrere Zeilen je Kürzel und Tag werden addiert.
  Jede Tranche hat feste gleiche Gewichte (die Drift innerhalb der Tranche kostet nichts), gehandelt wird der Unterschied der Netto-Gewichte
  zum Vortag. Sind weniger als 20 Tranchen offen (Anfang), ist das Depot ihr Mittel. Kriterium 3 mit Tagesrenditen nach Kosten, Newey-West 20.
- Split: Sprung = Kurs durch letzten Kurs davor, mindestens 30 % nach oben oder unten. Passt, wenn Sprung mal Verhältnis höchstens 3 % neben 1 liegt
  und die Aktienzahl an einem der Tage t bis t+130 höchstens 15 % neben Aktienzahl vom Vortag mal Verhältnis liegt.
- Kauf- und Verkaufsseite einzeln: nur ihr eigener Umsatz kostet, die Vergleichsgruppe (alle zugelassenen Aktien, gleich gewichtet) nicht.
- Fonds (ETFs) in der Kurstabelle bleiben drin, wenn ihr Kürzel passt. Die Regel kennt nur das Kürzel.
- Handelstage: Daten mit Kursen für mindestens die Hälfte der Kürzel der Tage um sie herum (Median), Montag bis Freitag.
"""
from __future__ import annotations

import io
import re
import time
import traceback
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import werkzeug as w

HF = "https://huggingface.co/datasets/syncster-data/historical-market-data/resolve/main/data/other/"
TEILE = {"short_interest": 33, "market_cap": 4, "short_volume": 16}
SPALTEN = {"short_interest": ["symbol", "settlement", "short_shares", "avg_daily_volume", "days_to_cover"],
           "market_cap": ["symbol", "date", "close", "shares", "market_cap"],
           "short_volume": ["symbol", "date", "short_volume", "total_volume"]}
KOSTEN, GEBUEHR, AB, GROSS = 10e-4, .03, 5e8, 2e9
VON29, HALB29, BIS29 = "2018-01", "2022-04", "2026-09"
VON30, HALB30, BIS30 = "2018-10-01", "2022-12-31", "2026-10-21"
FAKTOREN = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"]
_V = np.array([2, 3, 4, 5, 8, 10, 15, 20, 1.5])
VERHAELTNIS = np.r_[_V, 1 / _V]  # neue Aktien je alte, Kurs fällt auf 1/R
ETFS = ["SPY", "QQQ", "IWM", "DIA", "XLF", "XLK", "XLE", "GLD", "TLT", "EEM", "VTI", "HYG", "XRT", "SMH", "ARKK"]
PAPER29 = {"gleich_pro_monat": .0119, "ohne_kleinste_20_pro_monat": .0079, "nach_groesse_pro_monat": .0067}
PAPER30 = {"gleich_bp_tag": 5.0, "grosse_bp_tag": 2.2}
T0 = time.time()


def log(*a) -> None:
    import resource

    print(f"[{time.time() - T0:6.0f} s, {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.1f} GB]", *a, flush=True)


@dataclass
class Daten:
    tage: pd.DatetimeIndex
    sym: np.ndarray       # Kürzel, nur Stammaktien
    kurs: np.ndarray      # Tage x Kürzel, Schluss ohne Split-Bereinigung, nan = kein Kurs
    aktien: np.ndarray    # Tage x Kürzel, Aktienzahl, nan = keine Angabe
    wert: np.ndarray      # Tage x Kürzel, Börsenwert
    stich: pd.DatetimeIndex
    dtc: np.ndarray       # Stichtage x Kürzel, Eindeckungstage
    leer: np.ndarray      # Stichtage x Kürzel, leer verkaufte Aktien
    sv: np.ndarray        # Tage x Kürzel, Leerverkaufsvolumen, nan = keine Zeile
    tv: np.ndarray        # Tage x Kürzel, Gesamtvolumen


@dataclass
class Hilf:
    wert: np.ndarray      # Börsenwert, sonst Kurs mal letzte Aktienzahl
    aktien_f: np.ndarray  # Aktienzahl nach vorn getragen
    letzte: np.ndarray    # letzte Zeile mit Kurs je Kürzel
    rang: np.ndarray      # Platz des Kürzels im Alphabet


# --- kleine Werkzeuge ---------------------------------------------------------------------------------------------

def stammaktie(s: object) -> bool:
    return isinstance(s, str) and bool(re.fullmatch(r"[A-Z]{1,5}", s)) and not (len(s) == 5 and s[-1] in "WRU")


def vorwaerts(x: np.ndarray) -> np.ndarray:
    """Letzten endlichen Wert je Spalte nach unten tragen."""
    ok = np.isfinite(x)
    i = np.where(ok, np.arange(len(x))[:, None], 0)
    np.maximum.accumulate(i, axis=0, out=i)
    y = x[i, np.arange(x.shape[1])]
    y[~np.maximum.accumulate(ok, axis=0)] = np.nan
    return y


def letzte_zeile(x: np.ndarray) -> np.ndarray:
    ok = np.isfinite(x)
    return np.where(ok.any(0), len(x) - 1 - np.argmax(ok[::-1], axis=0), -1)


def datum(s: pd.Series) -> np.ndarray:
    """Tage als datetime64[ns], auch aus Text. Gerechnet über die wenigen verschiedenen Werte."""
    if pd.api.types.is_datetime64_any_dtype(s):
        x = pd.DatetimeIndex(s)
        return (x.tz_localize(None) if x.tz is not None else x).normalize().to_numpy("datetime64[ns]")
    c = pd.Categorical(s)
    k = c.categories
    u = pd.to_datetime(pd.Index(k.astype(str)), errors="coerce", format="mixed")
    if u.tz is not None:
        u = u.tz_localize(None)
    u = u.normalize().to_numpy("datetime64[ns]")
    return np.where(c.codes >= 0, u[np.maximum(c.codes, 0)], np.datetime64("NaT", "ns"))


def zahl(s: pd.Series) -> np.ndarray:
    return pd.to_numeric(s, errors="coerce").to_numpy(float, na_value=np.nan)


def echte_tage(tag: np.ndarray, fenster: int, wochentage: bool) -> tuple[np.ndarray, int]:
    """Daten, an denen mindestens halb so viele Kürzel stehen wie im Median der Daten um sie herum."""
    u, n = np.unique(tag[~np.isnat(tag)], return_counts=True)
    med = pd.Series(n).rolling(fenster, center=True, min_periods=1).median().to_numpy()
    gut = n >= .5 * med
    if wochentage:
        gut &= pd.DatetimeIndex(u).weekday < 5
    return u[gut], int((~gut).sum())


def zeilen(tage: np.ndarray, tag: np.ndarray) -> np.ndarray:
    """Zeile im Kalender, -1 wenn das Datum fehlt."""
    p = np.searchsorted(tage, tag)
    p = np.minimum(p, len(tage) - 1)
    return np.where(tage[p] == tag, p, -1)


def nw(y, X=None, lags: int = 3) -> tuple[np.ndarray, np.ndarray]:
    """Kleinste Quadrate mit Konstante, t-Werte nach Newey-West."""
    y = np.asarray(y, float)
    X = np.ones((len(y), 1)) if X is None else np.c_[np.ones(len(y)), np.asarray(X, float)]
    inv = np.linalg.inv(X.T @ X)
    b = inv @ X.T @ y
    u = X * (y - X @ b)[:, None]
    m = u.T @ u
    for l in range(1, min(lags, len(y) - 1) + 1):
        g = u[l:].T @ u[:-l]
        m += (1 - l / (lags + 1)) * (g + g.T)
    return b, b / np.sqrt(np.diag(inv @ m @ inv))


def verlust(x: pd.Series) -> float:
    k = (1 + x).cumprod()
    return float((k / np.maximum(k.cummax(), 1) - 1).min())


def kenn_m(x: pd.Series) -> dict:
    """Monatsreihe: Mittel, t-Wert (Newey-West 3), Sharpe Ratio, größter Verlust."""
    x = x.dropna()
    if len(x) < 3:
        return {"monate": int(len(x))}
    return {"pro_monat": float(x.mean()), "pro_jahr": float(x.mean() * 12), "t": float(nw(x, lags=3)[1][0]), "sharpe": float(x.mean() / x.std() * 12**.5),
            "verlust": verlust(x), "rendite_jahr": float((1 + x).prod() ** (12 / len(x)) - 1), "monate": int(len(x))}


def kenn_t(x: pd.Series) -> dict:
    """Tagesreihe: Mittel in bp, t-Wert (Newey-West 20), Sharpe Ratio, größter Verlust."""
    x = x.dropna()
    if len(x) < 30:
        return {"tage": int(len(x))}
    return {"bp_tag": float(x.mean() * 1e4), "pro_jahr": float(x.mean() * 252), "t": float(nw(x, lags=20)[1][0]), "sharpe": float(x.mean() / x.std() * 252**.5),
            "verlust": verlust(x), "rendite_jahr": float((1 + x).prod() ** (252 / len(x)) - 1), "tage": int(len(x))}


def alpha(x: pd.Series, F: pd.DataFrame, spalten: list[str], lags: int) -> dict:
    j = x.dropna().index.intersection(F.dropna().index)
    if len(j) < len(spalten) + 10:
        return {"n": int(len(j))}
    b, t = nw(x[j], F.loc[j, spalten], lags)
    return {"alpha": float(b[0]), "t": float(t[0]), "beta": {s: float(v) for s, v in zip(spalten, b[1:])}, "n": int(len(j)), "von": str(j[0])[:10], "bis": str(j[-1])[:10]}


def sicher(f, *a, **k):
    """Nur für Ansichten: ein Fehler dort soll das Urteil nicht verhindern."""
    try:
        return f(*a, **k)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        return {"fehler": f"{type(e).__name__}: {str(e)[:200]}"}


def kurve(x: pd.Series, start: str) -> dict:
    return {"start": start, "werte": [100.0, *((1 + x).cumprod() * 100).round(1).tolist()]}


# --- Laden (nur auf GitHub) ---------------------------------------------------------------------------------------------

def teil(ordner: str, i: int) -> pd.DataFrame:
    import pyarrow.parquet as pq

    name = f"syncster_{ordner}_{i:04d}.parquet"
    b = w.holen(f"{HF}{ordner}/part-{i:04d}.parquet", name, tage=30)
    (w.ORT / name).unlink(missing_ok=True)  # Rohdaten nicht im Zwischenspeicher von GitHub lassen
    f = pq.ParquetFile(io.BytesIO(b))
    namen = {n.lower(): n for n in f.schema_arrow.names}
    if i == 0:
        log(ordner, "Spalten", [f"{x.name}:{x.type}" for x in f.schema_arrow], "Zeilen", f.metadata.num_rows)
    fehlt = [s for s in SPALTEN[ordner] if s not in namen]
    if fehlt:
        raise RuntimeError(f"{ordner}: Spalten fehlen {fehlt}, vorhanden {list(namen)}")
    t = f.read(columns=[namen[s] for s in SPALTEN[ordner]]).to_pandas()
    t.columns = SPALTEN[ordner]
    return t


def kodiert(s: pd.Series, reg: dict[str, int], neu: bool) -> np.ndarray:
    """Kürzel als Nummer im Register. neu=True nimmt neue Stammaktien auf, sonst -1 für Unbekannte."""
    c = pd.Categorical(s)
    ids = np.array([(reg.setdefault(x, len(reg)) if stammaktie(x) else -1) if neu else reg.get(x, -1) for x in c.categories] + [-1], np.int64)
    return ids[c.codes]


def laden() -> tuple[Daten, dict]:
    pr: dict = {}
    reg: dict[str, int] = {}
    stuecke, alle_sym = [], set()
    for i in range(TEILE["market_cap"]):
        t = teil("market_cap", i)
        alle_sym |= set(pd.unique(t["symbol"].astype(str)))
        j = kodiert(t["symbol"], reg, True)
        ok = j >= 0
        stuecke.append((j[ok], datum(t["date"])[ok], zahl(t["close"])[ok], zahl(t["shares"])[ok], zahl(t["market_cap"])[ok]))
        del t
    j, tag, c, a, m = (np.concatenate(x) for x in zip(*stuecke))
    del stuecke
    tage, weg = echte_tage(tag, 21, True)
    N = len(reg)
    z = zeilen(tage, tag)
    ok = (z >= 0) & ~np.isnat(tag)
    flach = z[ok] * N + j[ok]
    pr["kurse"] = {"zeilen": int(len(tag)), "kuerzel": len(alle_sym), "stammaktien": N, "erster": str(tage[0])[:10], "letzter": str(tage[-1])[:10],
                   "tage": int(len(tage)), "daten_verworfen": weg, "zeilen_ohne_tag": int((~ok).sum())}
    _, erst = np.unique(flach[::-1], return_index=True)
    nimm = len(flach) - 1 - erst
    pr["kurse"]["doppelt"] = int(len(flach) - len(nimm))
    T = len(tage)
    mats = []
    for v in (c[ok], a[ok], m[ok]):
        x = np.full(T * N, np.nan)
        x[flach[nimm]] = v[nimm]
        mats.append(x.reshape(T, N))
    del j, tag, c, a, m, z, ok, flach, nimm
    kurs, aktien, wert = mats
    kurs[~(kurs > 0)] = np.nan
    aktien[~(aktien > 0)] = np.nan
    wert[~(wert > 0)] = np.nan
    q = wert / (kurs * aktien)
    pr["kurse"]["wert_durch_kurs_mal_aktien_median"] = float(np.nanmedian(q))
    pr["kurse"]["tage_je_jahr"] = {int(y): int(n) for y, n in pd.Series(1, pd.DatetimeIndex(tage)).groupby(pd.DatetimeIndex(tage).year).sum().items()}
    sym = np.array(sorted(reg, key=reg.get))
    pr["kurse"]["enden_vor_schluss"] = int((letzte_zeile(kurs) < np.searchsorted(tage, tage[-1] - np.timedelta64(10, "D"))).sum())
    pr["etfs_in_daten"] = [e for e in ETFS if e in reg]
    log("Kurse", pr["kurse"])

    # Leerverkaufte Aktien je Stichtag
    st, ohne_kurs = [], set()
    for i in range(TEILE["short_interest"]):
        t = teil("short_interest", i)
        ohne_kurs |= {x for x in pd.Categorical(t["symbol"]).categories if stammaktie(x) and x not in reg}
        j = kodiert(t["symbol"], reg, False)
        ok = j >= 0
        st.append((j[ok], datum(t["settlement"])[ok], zahl(t["short_shares"])[ok], zahl(t["avg_daily_volume"])[ok], zahl(t["days_to_cover"])[ok]))
        del t
    j, tag, leer, adv, dtc = (np.concatenate(x) for x in zip(*st))
    del st
    stich, weg = echte_tage(tag, 11, False)
    z = zeilen(stich, tag)
    ok = (z >= 0) & ~np.isnat(tag)
    q = dtc / (leer / adv)
    pruef = np.isfinite(q) & (leer > 0) & (adv > 0)
    flach = z[ok] * N + j[ok]
    _, erst = np.unique(flach[::-1], return_index=True)
    nimm = len(flach) - 1 - erst
    dtc_sauber = np.where(np.isfinite(dtc) & (dtc >= 0) & (adv > 0), dtc, np.nan)
    K = len(stich)
    D, L = np.full(K * N, np.nan), np.full(K * N, np.nan)
    D[flach[nimm]], L[flach[nimm]] = dtc_sauber[ok][nimm], leer[ok][nimm]
    pr["leerbestand"] = {"zeilen": int(len(tag)), "stichtage": K, "erster": str(stich[0])[:10], "letzter": str(stich[-1])[:10], "daten_verworfen": weg,
                         "doppelt": int(len(flach) - len(nimm)), "dtc_durch_leer_je_umsatz_median": float(np.median(q[pruef])) if pruef.any() else None,
                         "dtc_unbrauchbar": float(np.mean(~np.isfinite(dtc_sauber))), "kuerzel_mit_daten": int(len(np.unique(j))),
                         "stammaktien_ohne_kurs": len(ohne_kurs)}
    del j, tag, leer, adv, dtc, z, ok, flach, nimm, dtc_sauber, q, pruef
    log("Leerbestand", pr["leerbestand"])

    # Tägliches Leerverkaufsvolumen
    SV, TV, NZ = np.zeros(T * N), np.zeros(T * N), np.zeros(T * N)
    zz = {"zeilen": 0, "ohne_kalendertag": 0, "erster": None, "letzter": None}
    for i in range(TEILE["short_volume"]):
        t = teil("short_volume", i)
        j = kodiert(t["symbol"], reg, False)
        tag = datum(t["date"])
        z = zeilen(tage, tag)
        zz["zeilen"] += len(t)
        ok = j >= 0
        zz["ohne_kalendertag"] += int((ok & (z < 0)).sum())
        ok &= z >= 0
        f = z[ok] * N + j[ok]
        sv, tv = zahl(t["short_volume"])[ok], zahl(t["total_volume"])[ok]
        SV += np.bincount(f, np.nan_to_num(sv), T * N)
        TV += np.bincount(f, np.nan_to_num(tv), T * N)
        NZ += np.bincount(f, None, T * N)
        if ok.any():
            a, b = str(tag[ok].min())[:10], str(tag[ok].max())[:10]
            zz["erster"] = a if zz["erster"] is None else min(zz["erster"], a)
            zz["letzter"] = b if zz["letzter"] is None else max(zz["letzter"], b)
        del t, j, tag, z, ok, f, sv, tv
    zz["doppelt"] = int((NZ > 1).sum())
    da = NZ > 0
    SV[~da], TV[~da] = np.nan, np.nan
    zz["anteil_ueber_1"] = float(np.mean(SV[da & (TV > 0)] > TV[da & (TV > 0)])) if da.any() else None
    pr["leerfluss_daten"] = zz
    del NZ, da
    log("Leerverkaufsvolumen", zz)
    d = Daten(pd.DatetimeIndex(tage), sym, kurs, aktien, wert, pd.DatetimeIndex(stich), D.reshape(K, N), L.reshape(K, N), SV.reshape(T, N), TV.reshape(T, N))
    return d, pr


def tabelle(name: str) -> pd.DataFrame:
    t = [x for x in w.french(name).values() if isinstance(x.index, pd.DatetimeIndex)]
    return max(t, key=len) if name.endswith("daily_CSV.zip") else t[0]


def faktoren(taeglich: bool) -> pd.DataFrame:
    """Fünf Faktoren und Momentum von Ken French als Dezimalzahl. Bleibt in der Rechnung, nur Kennzahlen gehen hinaus."""
    z = "_daily" if taeglich else ""
    f5 = tabelle(f"F-F_Research_Data_5_Factors_2x3{z}_CSV.zip")
    mo = tabelle(f"F-F_Momentum_Factor{z}_CSV.zip")
    f = f5.join(mo.iloc[:, :1].set_axis(["Mom"], axis=1), how="inner") / 100
    return f[FAKTOREN].dropna()


# --- Renditen mit Split-Erkennung ---------------------------------------------------------------------------------------

def renditen(d: Daten, korrektur: bool = True) -> tuple[np.ndarray, dict]:
    """Tagesrenditen aus Schlusskursen, nan an Tagen ohne Kurs. Mit korrektur: Splits nach REGELN.md Nr. 29 herausgerechnet."""
    T, N = d.kurs.shape
    vor = np.full_like(d.kurs, np.nan)
    vor[1:] = vorwaerts(d.kurs)[:-1]
    with np.errstate(invalid="ignore", divide="ignore"):
        q = d.kurs / vor
    r = q - 1
    with np.errstate(invalid="ignore", divide="ignore"):
        lq = np.log(q)
        spitze = (np.abs(lq[:-1]) >= np.log(2)) & (np.abs(lq[:-1] + lq[1:]) <= np.log(1.05))
    info = {"eintagesspitzen": int(spitze.sum()), "spruenge": 0, "splits": 0, "vorwaerts": 0, "rueckwaerts": 0, "passt_ohne_aktien": 0, "ereignisse": (np.zeros(0, int), np.zeros(0, int))}
    if not korrektur:
        return r, info
    with np.errstate(invalid="ignore"):
        kand = np.argwhere(np.isfinite(q) & ((q <= .7) | (q >= 1.3)))
    info["spruenge"] = int(len(kand))
    af = vorwaerts(d.aktien)
    ts, js = [], []
    for t, j in kand:
        x = q[t, j]
        abw = np.abs(x * VERHAELTNIS - 1)
        k = int(np.argmin(abw))
        if abw[k] > .03:
            continue
        R, s0 = VERHAELTNIS[k], af[t - 1, j]
        f = d.aktien[t: t + 131, j]
        f = f[np.isfinite(f)]
        if np.isfinite(s0) and len(f) and (np.abs(f / (s0 * R) - 1) <= .15).any():
            r[t, j] = x * R - 1
            ts.append(t)
            js.append(j)
            info["vorwaerts" if R > 1 else "rueckwaerts"] += 1
        else:
            info["passt_ohne_aktien"] += 1
    info["splits"] = len(ts)
    del lq, spitze
    info["ereignisse"] = (np.array(ts, int), np.array(js, int))
    return r, info


def hilf(d: Daten) -> Hilf:
    af = vorwaerts(d.aktien)
    wert = np.where(np.isfinite(d.wert), d.wert, d.kurs * af)
    return Hilf(wert, af, letzte_zeile(d.kurs), np.argsort(np.argsort(d.sym)))


# --- Nr. 29: Eindeckungstage, Monate ---------------------------------------------------------------------------------

def monate29(d: Daten, h: Hilf, L: np.ndarray, signal: str = "dtc", ab: float = AB, gross_gewichtet: bool = False, verzug: int = 1,
             gebuehr: float = GEBUEHR, kosten: float = KOSTEN, splits: tuple | None = None, info: dict | None = None) -> pd.DataFrame:
    """Je Haltemonat: Zehntel nach Eindeckungstagen (oder Leerverkaufsquote), wenigste gekauft, meiste leer verkauft. L: aufsummierte log(1 + Rendite)."""
    T, N = d.kurs.shape
    me = w.monatsenden(d.tage)
    stich = d.stich.to_numpy()
    alt = np.zeros(N)
    aus, lang_je, kurz_je, fehlt, extrem = [], np.zeros(N, bool), np.zeros(N, bool), [], []
    von, bis = pd.Period(VON29, "M"), pd.Period(BIS29, "M")
    for a, b in zip(me[:-1], me[1:]):
        monat = d.tage[a + 1].to_period("M")
        if monat < von or monat > bis:
            continue
        s, e = a + verzug, b + verzug
        if e >= T:
            fehlt.append(str(monat))
            continue
        k = int(np.searchsorted(stich, (d.tage[a] - pd.Timedelta(days=14)).to_datetime64(), side="right")) - 1
        if k < 0:
            fehlt.append(str(monat))
            continue
        with np.errstate(invalid="ignore", divide="ignore"):
            x = d.dtc[k] if signal == "dtc" else d.leer[k] / h.aktien_f[a]
            p, m = d.kurs[a], h.wert[a]
            ok = np.isfinite(p) & (p >= 5) & np.isfinite(m) & (m >= ab) & np.isfinite(x)
        idx = np.flatnonzero(ok)
        n = len(idx)
        if n < 10:
            fehlt.append(str(monat))
            continue
        o = idx[np.lexsort((h.rang[idx], x[idx]))]
        g = np.arange(n) * 10 // n
        hp = np.expm1(L[e] - L[s])
        gew = np.nan_to_num(m) if gross_gewichtet else np.ones(N)
        mittel = lambda j: float(gew[j] @ hp[j] / gew[j].sum())
        lang, kurz = o[g == 0], o[g == 9]
        ziel = np.zeros(N)
        ziel[lang] = gew[lang] / gew[lang].sum()
        ziel[kurz] = -gew[kurz] / gew[kurz].sum()
        brutto = float(ziel @ hp)
        um_l = float(np.abs(np.maximum(ziel, 0) - np.maximum(alt, 0)).sum())
        um_k = float(np.abs(np.minimum(ziel, 0) - np.minimum(alt, 0)).sum())
        kost, geb = kosten * (um_l + um_k), gebuehr / 12 * float(-ziel[kurz].sum())
        alle = mittel(idx)
        zeile = {"monat": monat, "s": s, "e": e, "stich": str(stich[k])[:10], "brutto": brutto, "netto": (1 + brutto) * (1 - kost) - 1 - geb, "kosten": kost, "gebuehr": geb,
                 "umsatz": um_l + um_k, "lang": mittel(lang), "kurz": mittel(kurz), "alle": alle, "n": n, "n_lang": len(lang), "n_kurz": len(kurz),
                 "dtc_lang": float(np.median(x[lang])), "dtc_kurz": float(np.median(x[kurz]))}
        zeile["kauf"], zeile["verkauf"] = zeile["lang"] - alle, alle - zeile["kurz"]
        zeile["kauf_netto"], zeile["verkauf_netto"] = zeile["kauf"] - kosten * um_l, zeile["verkauf"] - kosten * um_k - geb
        for q_ in range(10):
            zeile[f"z{q_}"] = mittel(o[g == q_])
        if splits is not None and len(splits[0]):
            drin = np.zeros(N, bool)
            drin[lang], drin[kurz] = True, True
            zeile["splits"] = int(((splits[0] > s) & (splits[0] <= e) & drin[splits[1]]).sum())
        aus.append(zeile)
        for seite, j_ in (("kauf", lang), ("verkauf", kurz)):
            b_ = j_[np.argsort(-np.abs(ziel[j_] * hp[j_]))[:2]]
            extrem += [{"monat": str(monat), "seite": seite, "kuerzel": str(d.sym[q_]), "rendite": float(hp[q_]), "beitrag": float(ziel[q_] * hp[q_])} for q_ in b_]
        lang_je[lang], kurz_je[kurz] = True, True
        alt = ziel * (1 + hp) / (1 + brutto)
        alt[h.letzte < e] = 0.0
    if info is not None:
        info.update(lang=lang_je, kurz=kurz_je, fehlt=fehlt, extrem=sorted(extrem, key=lambda z: -abs(z["beitrag"]))[:10])
    return pd.DataFrame(aus).set_index("monat")


def fenster_faktoren(F: pd.DataFrame, tage: pd.DatetimeIndex, df: pd.DataFrame) -> pd.DataFrame:
    """Tägliche Faktoren über genau unsere Haltemonate aufgezinst. Nur Monate, die French ganz abdeckt."""
    lf = np.log1p(F).cumsum()
    out = {}
    for monat, s, e in zip(df.index, df["s"], df["e"]):
        a, b = tage[s], tage[e]
        i, j = F.index.searchsorted(a, "right") - 1, F.index.searchsorted(b, "right") - 1
        if i < 0 or F.index[-1] < b:
            continue
        out[monat] = np.expm1(lf.iloc[j] - lf.iloc[i])
    return pd.DataFrame(out).T.reindex(columns=FAKTOREN) if out else pd.DataFrame(columns=FAKTOREN)


def urteil(mittel: float, t: float, kriterien: list[dict]) -> str:
    return "haelt" if all(k["erfuellt"] for k in kriterien) else "teils" if mittel > 0 and t >= 2 else "kippt"


def auswerten29(d: Daten, h: Hilf, L: np.ndarray, L_roh: np.ndarray, sp: dict, ff_t: pd.DataFrame, ff_m: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    info: dict = {}
    df = monate29(d, h, L, splits=sp["ereignisse"], info=info)
    log("Nr. 29 gerechnet", len(df), "Monate", df.index[0], df.index[-1])
    x = df["netto"]
    k1 = kenn_m(x)
    halb = [float(x.loc[:pd.Period(HALB29, "M")].mean()), float(x.loc[pd.Period(HALB29, "M") + 1:].mean())]
    Ff = fenster_faktoren(ff_t, d.tage, df)
    a6 = alpha(x, Ff, FAKTOREN, 3)
    kriterien = [
        {"text": "Monatsgewinn nach Kosten, t-Wert (Newey-West, 3 Monate)", "wert": k1["t"], "grenze": 3, "erfuellt": bool(k1["pro_monat"] > 0 and k1["t"] >= 3)},
        {"text": "Plus in beiden Hälften, schwächere Hälfte pro Monat", "wert": min(halb), "grenze": 0, "erfuellt": bool(min(halb) > 0)},
        {"text": "Alpha gegen fünf Faktoren und Momentum, pro Monat", "wert": a6.get("alpha", float("nan")), "grenze": 0, "erfuellt": bool(a6.get("alpha", -1) > 0)}]
    u = urteil(k1["pro_monat"], k1["t"], kriterien)
    Fm = ff_m.copy()
    Fm.index = Fm.index.to_period("M")
    ohne_jan = x.drop(pd.Period("2021-01", "M"), errors="ignore")
    schlimm = x.nsmallest(5)
    verschw = lambda m: float(np.mean(d.tage[np.maximum(h.letzte[m], 0)] < d.tage[-1] - pd.Timedelta(days=10))) if m.any() else None
    ansicht = {
        "nach_groesse": sicher(lambda: {k: kenn_m(v) for k, v in monate29(d, h, L, gross_gewichtet=True)[["brutto", "netto"]].items()}),
        "ab_2_mrd": sicher(lambda: {k: kenn_m(v) for k, v in monate29(d, h, L, ab=GROSS)[["brutto", "netto"]].items()}),
        "ohne_leihgebuehr": kenn_m(df["netto"] + df["gebuehr"]),
        "leihgebuehr_6": kenn_m(df["netto"] - df["gebuehr"]),
        "leerverkaufsquote": sicher(lambda: {k: kenn_m(v) for k, v in monate29(d, h, L, signal="quote")[["brutto", "netto"]].items()}),
        "handel_am_signaltag": sicher(lambda: {k: kenn_m(v) for k, v in monate29(d, h, L, verzug=0)[["brutto", "netto"]].items()}),
        "ohne_split_erkennung": sicher(lambda: {k: kenn_m(v) for k, v in monate29(d, h, L_roh)[["brutto", "netto"]].items()}),
        "ohne_januar_2021": kenn_m(ohne_jan),
        "januar_2021": {c: float(df.loc[pd.Period("2021-01", "M"), c]) for c in ("brutto", "netto", "lang", "kurz", "alle")} if pd.Period("2021-01", "M") in df.index else None,
        "schlimmste": {str(k): float(v) for k, v in schlimm.items()},
        "beste": {str(k): float(v) for k, v in x.nlargest(5).items()},
        "jahre": {str(j): float((1 + v).prod() - 1) for j, v in x.groupby(x.index.year)},
        "alpha_monatsdatei": sicher(alpha, x, Fm, FAKTOREN, 3),
        "alpha_vor_kosten": sicher(alpha, df["brutto"], Ff, FAKTOREN, 3)}
    kz = {"netto": k1, "haelften": halb, "alpha": a6, "vor_kosten": kenn_m(df["brutto"]),
          "kauf": {"brutto": kenn_m(df["kauf"]), "netto": kenn_m(df["kauf_netto"])}, "verkauf": {"brutto": kenn_m(df["verkauf"]), "netto": kenn_m(df["verkauf_netto"])},
          "alle_aktien": kenn_m(df["alle"]), "zehntel_pro_monat": [float(df[f"z{q}"].mean()) for q in range(10)],
          "umsatz_pro_monat": float(df["umsatz"].mean()), "kosten_pro_monat": float(df["kosten"].mean()), "gebuehr_pro_monat": float(df["gebuehr"].mean()),
          "aktien_je_monat": {"mittel": float(df["n"].mean()), "min": int(df["n"].min()), "max": int(df["n"].max()), "je_zehntel": float(df["n_lang"].mean())},
          "dtc_median": {"kauf": float(df["dtc_lang"].median()), "verkauf": float(df["dtc_kurz"].median())},
          "verschwinden_spaeter": {"kauf": verschw(info["lang"]), "verkauf": verschw(info["kurz"])},
          "splits_in_den_depots": int(df["splits"].sum()) if "splits" in df else 0,
          "groesste_beitraege": info["extrem"],
          "fonds_im_depot": {s_: [str(v) for v in d.sym[info[s_] & np.isin(d.sym, ETFS)]] for s_ in ("lang", "kurz")},
          "monate_ohne_daten": info["fehlt"], "erster_stichtag": df["stich"].iloc[0],
          "paper": PAPER29, "ansicht": ansicht}
    start = str(df.index[0] - 1)
    bild = {"start": start, "reihen": {"netto": kurve(x, start)["werte"], "vor_kosten": kurve(df["brutto"], start)["werte"],
                                       "kauf_netto": kurve(df["kauf_netto"], start)["werte"], "verkauf_netto": kurve(df["verkauf_netto"], start)["werte"]},
            "zehntel": kz["zehntel_pro_monat"]}
    return {"urteil": u, "von": str(df.index[0]), "bis": str(df.index[-1]), "kriterien": kriterien, "kennzahlen": kz, "bild": bild}, df


# --- Nr. 30: Leerverkaufsfluss, Tage ---------------------------------------------------------------------------------

def anteil30(d: Daten) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        q = np.where(d.tv > 0, d.sv / d.tv, np.nan)
    return pd.DataFrame(q).rolling(5, min_periods=4).mean().to_numpy()


def gruppen30(d: Daten, h: Hilf, A: np.ndarray, ab: float = AB, n_gr: int = 5) -> np.ndarray:
    """Je Signaltag t: Fünftel nach Anteil, -1 = nicht zugelassen."""
    T, N = A.shape
    G = np.full((T, N), -1, np.int8)
    for t in np.flatnonzero(np.isfinite(A).any(1)):
        with np.errstate(invalid="ignore"):
            ok = np.isfinite(A[t]) & np.isfinite(d.kurs[t]) & (d.kurs[t] >= 5) & np.isfinite(h.wert[t]) & (h.wert[t] >= ab)
        idx = np.flatnonzero(ok)
        n = len(idx)
        if n < n_gr:
            continue
        o = idx[np.lexsort((h.rang[idx], A[t, idx]))]
        G[t, o] = np.arange(n) * n_gr // n
    return G


def tranchen(G: np.ndarray, gruppe: int | None, gew: np.ndarray | None = None) -> np.ndarray:
    """Gewichte je Signaltag, Summe 1. gruppe=None: alle zugelassenen."""
    m = (G >= 0) if gruppe is None else (G == gruppe)
    x = m * (1.0 if gew is None else np.nan_to_num(gew))
    s = x.sum(1, keepdims=True)
    return np.divide(x, s, out=np.zeros(x.shape), where=s > 0)


def _lag(X: np.ndarray, k: int) -> np.ndarray:
    Y = np.zeros_like(X)
    Y[k:] = X[: len(X) - k]
    return Y


def halten(Wt: np.ndarray, skip: int = 1, dauer: int = 20) -> np.ndarray:
    """Gewichte nach dem Schluss von Tag c: Mittel der offenen Tranchen t mit t+skip <= c <= t+skip+dauer-1."""
    C = np.cumsum(Wt, axis=0)
    K = np.cumsum(Wt.sum(1) > 0).astype(float)
    W = _lag(C, skip) - _lag(C, skip + dauer)
    del C
    n = _lag(K, skip) - _lag(K, skip + dauer)
    W[np.abs(W) < 1e-12] = 0.0
    return np.divide(W, n[:, None], out=np.zeros(W.shape), where=n[:, None] > 0)


def gang(W: np.ndarray, r0: np.ndarray) -> np.ndarray:
    """Tagesrendite: Gewichte vom Vortag mal Rendite des Tags."""
    g = np.zeros(len(W))
    g[1:] = np.einsum("ij,ij->i", W[:-1], r0[1:])
    return g


def umsatz(W: np.ndarray) -> np.ndarray:
    u = np.zeros(len(W))
    u[0] = np.abs(W[0]).sum()
    u[1:] = np.abs(np.diff(W, axis=0)).sum(1)
    return u


def depot30(WL: np.ndarray, WS: np.ndarray, r0: np.ndarray, kosten: float = KOSTEN, gebuehr: float = GEBUEHR) -> pd.DataFrame:
    W = WL - WS
    g = gang(W, r0)
    u = umsatz(W)
    kurz = np.zeros(len(W))
    kurz[1:] = np.maximum(-W[:-1], 0).sum(1)
    return pd.DataFrame({"brutto": g, "netto": (1 + g) * (1 - kosten * u) - 1 - gebuehr / 252 * kurz, "umsatz": u, "kurz": kurz})


def fenster30(x: pd.Series) -> pd.Series:
    return x.loc[VON30:BIS30]


def monatlich(x: pd.Series) -> pd.Series:
    return (1 + x).groupby(x.index.to_period("M")).prod() - 1


def auswerten30(d: Daten, h: Hilf, r0: np.ndarray, r0_roh: np.ndarray, ff_t: pd.DataFrame, df29: pd.DataFrame | None, x29: pd.Series | None) -> dict:
    A = anteil30(d)
    erste = int(np.flatnonzero(np.isfinite(A).any(1))[0]) if np.isfinite(A).any() else 0
    G = gruppen30(d, h, A)
    n_t = (G >= 0).sum(1)
    log("Nr. 30 Gruppen", "erster Signaltag", d.tage[erste].date(), "Aktien je Tag", int(np.median(n_t[n_t > 0])))
    i = d.tage
    WL, WS, WA = (halten(tranchen(G, g)) for g in (0, 4, None))
    dep = depot30(WL, WS, r0).set_index(i)
    x = fenster30(dep["netto"])
    k1 = kenn_t(x)
    halb = [float(x.loc[:HALB30].mean()), float(x.loc[pd.Timestamp(HALB30) + pd.Timedelta(days=1):].mean())]
    a6 = alpha(x, ff_t, FAKTOREN, 20)
    kriterien = [
        {"text": "Tagesgewinn nach Kosten, t-Wert (Newey-West, 20 Tage)", "wert": k1["t"], "grenze": 3, "erfuellt": bool(k1["bp_tag"] > 0 and k1["t"] >= 3)},
        {"text": "Plus in beiden Hälften, schwächere Hälfte in bp pro Tag", "wert": min(halb) * 1e4, "grenze": 0, "erfuellt": bool(min(halb) > 0)},
        {"text": "Alpha gegen fünf Faktoren und Momentum, bp pro Tag", "wert": a6.get("alpha", float("nan")) * 1e4, "grenze": 0, "erfuellt": bool(a6.get("alpha", -1) > 0)}]
    u = urteil(k1["bp_tag"], k1["t"], kriterien)
    log("Nr. 30 Haupt", u, k1)
    gL, gS, gA = (pd.Series(gang(W_, r0), i) for W_ in (WL, WS, WA))
    kauf_b, verk_b = fenster30(gL - gA), fenster30(gA - gS)
    kurz_s = pd.Series(_lag(WS.sum(1), 1), i)
    kauf_n = kauf_b - KOSTEN * fenster30(pd.Series(umsatz(WL), i))
    verk_n = verk_b - KOSTEN * fenster30(pd.Series(umsatz(WS), i)) - GEBUEHR / 252 * fenster30(kurz_s)
    roh = depot30(WL, WS, r0_roh).set_index(i)
    W = WL - WS
    beitrag = W[:-1] * r0[1:]
    top = np.argmax(np.abs(beitrag), axis=1)
    groesst = np.abs(beitrag[np.arange(len(top)), top])
    im = np.flatnonzero((i[1:] >= pd.Timestamp(VON30)) & (i[1:] <= pd.Timestamp(BIS30)))
    extrem30 = [{"tag": str(i[k + 1].date()), "kuerzel": str(d.sym[top[k]]), "rendite": float(r0[k + 1, top[k]]), "beitrag": float(beitrag[k, top[k]]), "tag_brutto": float(dep["brutto"].iloc[k + 1])}
                for k in im[np.argsort(-groesst[im])[:10]]]
    del WL, WS, WA, W, beitrag

    def variante(G_=None, gew=None, skip=1, dauer=20, r_=r0) -> dict:
        G_ = G if G_ is None else G_
        a_, b_ = halten(tranchen(G_, 0, gew), skip, dauer), halten(tranchen(G_, 4, gew), skip, dauer)
        v = depot30(a_, b_, r_).set_index(i)
        return {"brutto": kenn_t(fenster30(v["brutto"])), "netto": kenn_t(fenster30(v["netto"])), "alpha3_brutto": alpha(fenster30(v["brutto"]), ff_t, FAKTOREN[:3], 20),
                "umsatz_pro_tag": float(fenster30(v["umsatz"]).mean())}

    fuenftel = []
    for g in range(5):
        fuenftel.append(float(fenster30(pd.Series(gang(halten(tranchen(G, g)), r0), i)).mean() * 1e4))
    ab2 = sicher(lambda: variante(gruppen30(d, h, A, ab=GROSS)))
    ansicht = {"ab_2_mrd": ab2, "nach_groesse": sicher(variante, gew=h.wert), "ohne_uebersprungenen_tag": sicher(variante, skip=0), "halten_5_tage": sicher(variante, dauer=5),
               "ohne_split_erkennung": {"brutto": kenn_t(fenster30(roh["brutto"])), "netto": kenn_t(fenster30(roh["netto"]))},
               "jahre": {str(j): float((1 + v).prod() - 1) for j, v in x.groupby(x.index.year)}}
    if df29 is not None and x29 is not None:
        def kombi() -> dict:
            n = dep["netto"].to_numpy()
            ok = (i >= pd.Timestamp(VON30)) & (i <= pd.Timestamp(BIS30))
            m30 = {}
            for monat, s, e in zip(df29.index, df29["s"], df29["e"]):
                if ok[s + 1: e + 1].all():
                    m30[monat] = float(np.prod(1 + n[s + 1: e + 1]) - 1)
            m30 = pd.Series(m30)
            j = m30.index.intersection(x29.index)
            mix = .5 * x29[j] + .5 * m30[j]
            return {"halb_halb": kenn_m(mix), "nr29": kenn_m(x29[j]), "nr30": kenn_m(m30[j]), "korrelation": float(x29[j].corr(m30[j]))}
        ansicht["mit_nr29"] = sicher(kombi)
    vk = fenster30(dep["brutto"])
    kz = {"netto": k1, "haelften_bp_tag": [v * 1e4 for v in halb], "alpha": {**a6, "alpha_bp_tag": a6.get("alpha", float("nan")) * 1e4},
          "vor_kosten": {**kenn_t(vk), "alpha3": alpha(vk, ff_t, FAKTOREN[:3], 20), "alpha6": alpha(vk, ff_t, FAKTOREN, 20)},
          "kauf": {"brutto": kenn_t(kauf_b), "netto": kenn_t(kauf_n)}, "verkauf": {"brutto": kenn_t(verk_b), "netto": kenn_t(verk_n)},
          "fuenftel_bp_tag": fuenftel, "groesste_beitraege": extrem30, "umsatz_pro_tag": float(fenster30(dep["umsatz"]).mean()), "kosten_bp_tag": float(fenster30(dep["umsatz"]).mean() * KOSTEN * 1e4),
          "gebuehr_bp_tag": float(fenster30(dep["kurz"]).mean() * GEBUEHR / 252 * 1e4),
          "aktien_je_tag": {"mittel": float(n_t[(i >= pd.Timestamp(VON30)) & (i <= pd.Timestamp(BIS30))].mean()), "erster_signaltag": str(d.tage[erste].date())},
          "paper": PAPER30, "ansicht": ansicht}
    m = monatlich(x)
    start = str(m.index[0] - 1)
    bild = {"start": start, "reihen": {"netto": kurve(m, start)["werte"], "vor_kosten": kurve(monatlich(vk), start)["werte"],
                                       "kauf_netto": kurve(monatlich(kauf_n), start)["werte"], "verkauf_netto": kurve(monatlich(verk_n), start)["werte"]},
            "fuenftel_bp_tag": fuenftel}
    return {"urteil": u, "von": str(x.index[0].date()), "bis": str(x.index[-1].date()), "kriterien": kriterien, "kennzahlen": kz, "bild": bild}


# --- Zusammen ---------------------------------------------------------------------------------------------------------

def komma(x: float, n: int = 2) -> str:
    return f"{x:.{n}f}".replace(".", ",")


def auswerten(d: Daten, ff_t: pd.DataFrame, ff_m: pd.DataFrame, pr: dict | None = None) -> dict:
    pr = pr or {}
    h = hilf(d)
    r, sp = renditen(d)
    r_roh, _ = renditen(d, False)
    log("Splits", {k: v for k, v in sp.items() if k != "ereignisse"})
    r0, r0_roh = np.nan_to_num(r), np.nan_to_num(r_roh)
    del r, r_roh
    with np.errstate(invalid="ignore"):
        gross = int(((np.abs(r0) > 1) | (r0 < -.75)).sum())
    L, L_roh = np.cumsum(np.log1p(r0), axis=0), np.cumsum(np.log1p(r0_roh), axis=0)
    e29, df29 = auswerten29(d, h, L, L_roh, sp, ff_t, ff_m)
    del L, L_roh
    log("Nr. 29", e29["urteil"], e29["kennzahlen"]["netto"])
    e30 = auswerten30(d, h, r0, r0_roh, ff_t, df29, df29["netto"])
    # Prüfungen der Daten
    stich = d.stich.to_numpy()
    sir = []
    for a in w.monatsenden(d.tage):
        k = int(np.searchsorted(stich, (d.tage[a] - pd.Timedelta(days=14)).to_datetime64(), side="right")) - 1
        if k < 0:
            continue
        with np.errstate(invalid="ignore", divide="ignore"):
            ok = (d.kurs[a] >= 5) & (h.wert[a] >= AB) & np.isfinite(d.leer[k])
            sir.append(float(np.mean(d.leer[k][ok] / h.aktien_f[a][ok] > 1)) if ok.any() else np.nan)
    ff_bis = str(ff_t.index[-1].date())
    tf = set(ff_t.index)
    ueber = (d.tage >= ff_t.index[0]) & (d.tage <= ff_t.index[-1])
    tf_hier = {t for t in tf if d.tage[0] <= t <= d.tage[-1]}
    pr["kalender_gegen_french"] = {"nur_bei_uns": int(sum(t not in tf for t in d.tage[ueber])), "nur_bei_french": int(len(tf_hier - set(d.tage[ueber])))}
    pr["splits"] = {k: v for k, v in sp.items() if k != "ereignisse"}
    pr["riesige_tagesrenditen_nach_korrektur"] = gross
    pr["leerverkaufsquote_ueber_1"] = float(np.nanmean(sir)) if sir else None
    pr["french_bis"] = ff_bis
    k29, k30 = e29["kennzahlen"], e30["kennzahlen"]
    hinweise = [
        "Kurse ohne Dividenden und nur mit selbst erkannten Splits. Fehlende Dividenden wirken gegen die Kaufseite, fehlende Pleiten gegen die Verkaufsseite.",
        f"Split-Erkennung: {sp['splits']} Splits gefunden ({sp['vorwaerts']} normale, {sp['rueckwaerts']} umgekehrte), {sp['passt_ohne_aktien']} Sprünge passen zu einem Verhältnis, aber die Aktienzahl ändert sich nicht.",
        f"Herkunft syncster-data: Eindeckungstage durch (leer verkaufte Aktien je Tagesumsatz) im Median {pr.get('leerbestand', {}).get('dtc_durch_leer_je_umsatz_median')}.",
        f"Im Mittel {komma(k29['aktien_je_monat']['mittel'], 0)} zugelassene Aktien je Monat bei Nr. 29, {komma(k30['aktien_je_tag']['mittel'], 0)} je Tag bei Nr. 30.",
        f"Faktoren von Ken French bis {ff_bis}, nur als Kennzahl verwendet.",
        f"Kurstabelle: {pr.get('kurse', {}).get('stammaktien')} Stammaktien-Kürzel, davon {pr.get('kurse', {}).get('enden_vor_schluss')} mit Ende vor dem letzten Tag. "
        f"Bei den Leerverkäufen stehen {pr.get('leerbestand', {}).get('stammaktien_ohne_kurs')} weitere Stammaktien-Kürzel ohne Kurs, sie fehlen.",
        "Kürzel werden über beide Tabellen nur nach dem Text verbunden. Ein Wechsel des Kürzels oder ein neu vergebenes Kürzel kann falsch zuordnen."]
    if pr.get("etfs_in_daten"):
        hinweise.append(f"In der Kurstabelle stehen auch Fonds (zum Beispiel {', '.join(pr['etfs_in_daten'][:5])}). Die Regel kennt nur das Kürzel und lässt sie drin.")
    if k29["monate_ohne_daten"]:
        hinweise.append(f"Monate ohne passende Daten: {', '.join(k29['monate_ohne_daten'])}.")
    e29["hinweise"], e29["pruefung"] = hinweise, pr
    e30["hinweise"] = hinweise[:2] + hinweise[3:]
    return {**e29, "leerfluss": e30}


def rechnen() -> dict:
    d, pr = laden()
    log("geladen", d.kurs.shape, "Stichtage", len(d.stich))
    ff_t, ff_m = faktoren(True), faktoren(False)
    log("French täglich", ff_t.index[0].date(), ff_t.index[-1].date(), "monatlich", ff_m.index[0].date(), ff_m.index[-1].date())
    return auswerten(d, ff_t, ff_m, pr)
