"""Gegenrechnung zu Nr. 24 (Schlussdruck) und Nr. 25 (Rückprall), unabhängig gebaut, nur nach REGELN.md.

Gamma der Optionshändler (GEX) selbst gerechnet: Volatilität je Strike aus den Schlusskursen des Vortags, offene Kontrakte aus der Zeile des Tages.
Optionen: options-dataset-hist (MIT). Minutenkerzen: syncster-data auf Hugging Face. Ins Repo kommen nur Kennzahlen.
"""
from __future__ import annotations

import io
import json
import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr

from lab.studien import werkzeug as w

QUELLE = "https://raw.githubusercontent.com/anahatsingh-ui/options-dataset-hist/main"
MINUTEN = "https://huggingface.co/datasets/syncster-data/historical-market-data/resolve/main/data/stocks/1m/{b}/{s}.parquet"
START = {"spy": 2008, "qqq": 2011, "iwm": 2008}
ENDE_JAHR = 2025
ETFS = tuple(START)
BP = 1e-4
LAUFZEIT, BREITE = 550, .5
VON24, BIS = "2016-01-05", "2025-12-12"
SUCHE, PRUEF = ("2008-10-16", "2016-12-30"), ("2017-01-03", "2025-12-12")
HAELFTE = "2021-07-01"
NACH_PAPER = "2020-06-01"
SIEGER = "tief_negativ_3_kauf"
WURZEL2PI = np.sqrt(2 * np.pi)


# ---------- Formeln ----------
def norm_preis(v: np.ndarray, x: np.ndarray, call: np.ndarray) -> np.ndarray:
    """Black-Scholes-Preis geteilt durch den abgezinsten Terminkurs. x = ln(K/F), v = Gesamtschwankung σ·√T."""
    d1 = -x / v + v / 2
    k = np.exp(x)
    return np.where(call, ndtr(d1) - k * ndtr(d1 - v), k * ndtr(v - d1) - ndtr(-d1))


def gesamtvola(c: np.ndarray, x: np.ndarray, call: np.ndarray, schritte: int = 48) -> np.ndarray:
    """Gesamtschwankung σ·√T aus dem normierten Preis, durch Halbieren (geometrisch). nan außerhalb der Grenzen."""
    c, x, call = np.asarray(c, float), np.asarray(x, float), np.asarray(call, bool)
    a, b = np.full(c.shape, 1e-4), np.full(c.shape, 5.0)
    ok = (c > norm_preis(a, x, call)) & (c < norm_preis(b, x, call))
    for _ in range(schritte):
        m = np.sqrt(a * b)
        klein = norm_preis(m, x, call) < c
        a, b = np.where(klein, m, a), np.where(klein, b, m)
    return np.where(ok, np.sqrt(a * b), np.nan)


def gamma(S: np.ndarray, K: np.ndarray, div: np.ndarray, zins: float, T: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Gamma je Aktie. Terminkurs F = (S − Dividenden bis Verfall)·e^(rT), v = restliche Gesamtschwankung."""
    F = (S - div) * np.exp(zins * T)
    d1 = np.log(F / K) / v + v / 2
    return np.exp(-d1 * d1 / 2) / WURZEL2PI / ((S - div) * v)


# ---------- Kalender ----------
def feiertage(jahre: range) -> set:
    """NYSE-Feiertage nach Regel, nur für Tage nach dem Ende der Kursdaten (Restlaufzeit langer Optionen)."""
    from pandas.tseries.holiday import GoodFriday, USLaborDay, USMartinLutherKingJr, USMemorialDay, USPresidentsDay, USThanksgivingDay

    aus = set()
    for j in jahre:
        for h in (USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay, USLaborDay, USThanksgivingDay):
            aus |= set(h.dates(f"{j}-01-01", f"{j}-12-31"))
        for m, d in ((1, 1), (6, 19), (7, 4), (12, 25)):
            x = pd.Timestamp(j, m, d)
            aus.add(x + pd.Timedelta(days=1) if x.dayofweek == 6 else x - pd.Timedelta(days=1) if x.dayofweek == 5 else x)
    return aus


def kalender(tage: pd.DatetimeIndex) -> np.ndarray:
    """Handelstage als Tageszahl: bekannte Tage, danach Werktage ohne Feiertage bis Ende 2028."""
    weiter = pd.bdate_range(tage[-1] + pd.Timedelta(days=1), "2028-12-31")
    frei = feiertage(range(tage[-1].year, 2029))
    weiter = weiter[~weiter.isin(list(frei))]
    return np.r_[tage.to_numpy("datetime64[D]").astype(np.int64), weiter.to_numpy("datetime64[D]").astype(np.int64)]


def verkuerzt(tage: pd.DatetimeIndex) -> np.ndarray:
    """Schluss um 13 Uhr: 3. Juli, Tag nach Thanksgiving, 24. Dezember, soweit Handelstage."""
    m, d, wt = tage.month, tage.day, tage.dayofweek
    nach_tg = (m == 11) & (wt == 4) & (d >= 23) & (d <= 29)
    return np.asarray(((m == 7) & (d == 3)) | ((m == 12) & (d == 24)) | nach_tg)


# ---------- Daten ----------
def lesen(sym: str, name: str, spalten: list[str] | None = None) -> pd.DataFrame:
    ort = os.environ.get("OPTIONEN_ORT")
    if ort:
        return pd.read_parquet(Path(ort) / sym / name, columns=spalten)
    import requests

    for _ in range(4):
        r = requests.get(f"{QUELLE}/{sym}/{name}", timeout=600)
        if r.ok:
            break
    r.raise_for_status()
    with tempfile.NamedTemporaryFile(suffix=".parquet") as f:
        f.write(r.content)
        f.flush()
        return pd.read_parquet(f.name, columns=spalten)


def yahoo_dividenden(sym: str) -> pd.Series:
    """Dividende am Ex-Tag aus bereinigtem und unbereinigtem Yahoo-Kurs: Faktor vor dem Ex-Tag ist 1 − D/Schluss des Vortags."""
    u, b = w.yahoo(sym.upper(), False)["Close"], w.yahoo(sym.upper(), True)["Close"]
    f = (b / u).dropna()
    u = u.reindex(f.index)
    d = u.shift(1) * (1 - f.shift(1) / f)
    return d.where(d > 2e-4 * u, 0.0).fillna(0.0)


def tageskurse(sym: str) -> pd.DataFrame:
    """Unbereinigte Tageskurse mit Dividende am Ex-Tag."""
    u = lesen(sym, "underlying_prices.parquet")
    u.index = pd.to_datetime(u["date"])
    u = u.sort_index()
    u = u[~u.index.duplicated(keep="last")]
    d = pd.DataFrame({c: pd.to_numeric(u[c], errors="coerce") for c in ("open", "high", "low", "close", "volume", "dividend_amount")})
    if d["dividend_amount"].isna().all():  # IWM: im Datensatz keine Dividenden
        d["dividend_amount"] = np.nan if os.environ.get("OPTIONEN_ORT") else yahoo_dividenden(sym).reindex(d.index).fillna(0.0)
    d = d.rename(columns={"dividend_amount": "div"})
    d["div"] = d["div"].fillna(0.0)
    return d.loc["2007-06-01":BIS]


def zins_monat() -> pd.Series:
    """Zins pro Jahr je Monat aus krisen.json: Wert des Vormonats, also ohne Blick nach vorn."""
    d = json.loads((w.ROOT / "app/src/data/studien/krisen.json").read_text())
    c = pd.Series(d["renditen"]["cash"], pd.period_range(d["start"], periods=len(d["renditen"]["cash"]), freq="M"))
    return c * 12


def minuten_roh(sym: str) -> pd.DataFrame:
    b = w.holen(MINUTEN.format(b=sym[0].upper(), s=sym.upper()), f"minuten_{sym}.parquet", tage=30)
    return pd.read_parquet(io.BytesIO(b))


def zeit_ny(ts: pd.Series) -> pd.DatetimeIndex:
    if pd.api.types.is_numeric_dtype(ts):
        x = float(np.nanmedian(ts.to_numpy(float)))
        einheit = "ns" if x > 1e17 else "us" if x > 1e14 else "ms" if x > 1e11 else "s"
        t = pd.to_datetime(ts, unit=einheit, utc=True)
    else:
        t = pd.to_datetime(ts, utc=True)
    return pd.DatetimeIndex(t).tz_convert("America/New_York")


def minuten_tage(roh: pd.DataFrame, sym: str, versatz: int = 0) -> tuple[pd.DataFrame, dict]:
    """Je Handelstag die Kurse, die die Regeln brauchen. Minute = Beginn der Kerze (versatz −1, falls die Daten das Ende angeben)."""
    if "symbol" in roh:
        roh = roh[roh["symbol"].astype(str).str.upper() == sym.upper()]
    z = zeit_ny(roh["ts"])
    m = pd.DataFrame({"tag": z.tz_localize(None).normalize(), "min": z.hour * 60 + z.minute + versatz, "open": roh["open"].to_numpy(float), "high": roh["high"].to_numpy(float),
                      "low": roh["low"].to_numpy(float), "close": roh["close"].to_numpy(float), "vol": roh["volume"].to_numpy(float)})
    m = m.sort_values(["tag", "min"]).drop_duplicates(["tag", "min"], keep="last")
    diag = {"zeilen": int(len(m)), "erste": str(m["tag"].min().date()), "letzte": str(m["tag"].max().date()), "ausserhalb": float(((m["min"] < 570) | (m["min"] >= 960)).mean())}
    v = m.groupby("min")["vol"].sum()
    diag["volumen_929_930_1559_1600"] = [float(v.get(x, 0) / v.sum()) for x in (569, 570, 959, 960)]
    r = m[(m["min"] >= 570) & (m["min"] < 960)]
    g = r.groupby("tag")

    def letzter(bis: int, ab: int = 570, spalte: str = "close"):
        x = r[(r["min"] <= bis) & (r["min"] >= ab)].groupby("tag")
        return x[spalte].last(), x["min"].last()

    def erster(ab: int, bis: int):
        x = r[(r["min"] >= ab) & (r["min"] <= bis)].groupby("tag")
        return x["open"].first(), x["min"].first()

    p1529, m1529 = letzter(929, 900)
    p1549, _ = letzter(949, 930)
    o1531, m1531 = erster(931, 940)
    o1530, _ = erster(930, 940)
    raus, mraus = letzter(959, 931)
    bis1549 = r[r["min"] <= 949].groupby("tag")
    t = pd.DataFrame({"p1529": p1529, "m1529": m1529, "o1530": o1530, "o1531": o1531, "m1531": m1531, "raus": raus, "mraus": mraus, "p1549": p1549,
                      "h1549": bis1549["high"].max(), "l1549": bis1549["low"].min(), "ende": g["min"].max(), "schluss_min": g["close"].last(),
                      "o570": r[r["min"] == 570].groupby("tag")["open"].first(), "o571": r[r["min"] == 571].groupby("tag")["open"].first()})
    return t, diag


def versatz_finden(mi: pd.DataFrame, kurs: pd.DataFrame) -> tuple[int, list]:
    """Steht die Minute für Beginn oder Ende der Kerze? Beim Beginn trifft die Eröffnung der Kerze 9:30 den amtlichen Eröffnungskurs."""
    o = kurs["open"].reindex(mi.index)
    a, b = float(np.nanmedian(np.abs(mi["o570"] / o - 1))), float(np.nanmedian(np.abs(mi["o571"] / o - 1)))
    return (-1 if b < a else 0), [a, b]


# ---------- Gamma ----------
class Gamma:
    """Läuft Tag für Tag durch die Optionen eines ETF: Volatilitätskurven des Vortags, GEX mit den offenen Kontrakten des Tages."""

    def __init__(self, kurs: pd.DataFrame, zins: pd.Series, cal: np.ndarray):
        self.kurs, self.cal = kurs, cal
        self.zins = zins
        dcum = kurs["div"].cumsum()
        self.div_tag, self.div_cum = kurs.index.to_numpy("datetime64[D]").astype(np.int64), dcum.to_numpy(float)
        self.kurven: dict | None = None
        self.p: int | None = None
        self.zeilen: list = []
        self.gamma_ds = []

    def dsum(self, t: int, e: np.ndarray) -> np.ndarray:
        """Dividenden mit Ex-Tag nach t bis e."""
        i = np.searchsorted(self.div_tag, e, side="right") - 1
        j = np.searchsorted(self.div_tag, t, side="right") - 1
        return np.where(i >= 0, self.div_cum[np.maximum(i, 0)], 0) - (self.div_cum[j] if j >= 0 else 0)

    def n(self, a: int, e: np.ndarray, inkl: bool) -> np.ndarray:
        """Handelstage bis e (einschließlich), ab a (inkl=True: a mitgezählt)."""
        return np.searchsorted(self.cal, e, side="right") - np.searchsorted(self.cal, a, side="left" if inkl else "right")

    def kurven_bauen(self, t: int, e, K, call, bid, ask, zins: float) -> dict:
        """Je Verfall: Strikes und Gesamtschwankung aus Optionen aus dem Geld. Terminkurs aus der Put-Call-Parität."""
        aus = {}
        ok = (bid > 0) & (ask >= bid)
        mitte = (bid + ask) / 2
        grenzen = np.r_[0, np.flatnonzero(np.diff(e)) + 1, len(e)]
        Fs = np.full(len(e), np.nan)
        for a, b in zip(grenzen[:-1], grenzen[1:]):
            if e[a] <= t:
                continue
            df = np.exp(-zins * (e[a] - t) / 365)
            kk, cc, oo, mm = K[a:b], call[a:b], ok[a:b], mitte[a:b]
            ck, pk = kk[cc & oo], kk[~cc & oo]
            gem, ic, ip = np.intersect1d(ck, pk, return_indices=True)
            if len(gem) == 0:
                continue
            diff = mm[cc & oo][ic] - mm[~cc & oo][ip]
            wahl = np.argsort(np.abs(diff))[:5]
            Fs[a:b] = float(np.median(gem[wahl] + diff[wahl] / df))
        x = np.log(K / Fs)
        aus_geld = np.where(call, K >= Fs, K < Fs) & ok & np.isfinite(Fs)
        dfs = np.exp(-zins * (e - t) / 365)
        v = np.full(len(e), np.nan)
        i = np.flatnonzero(aus_geld)
        v[i] = gesamtvola(mitte[i] / (dfs[i] * Fs[i]), x[i], call[i])
        for a, b in zip(grenzen[:-1], grenzen[1:]):
            s = np.flatnonzero(np.isfinite(v[a:b])) + a
            if len(s) >= 2:
                o = np.argsort(K[s], kind="stable")
                aus[int(e[a])] = (K[s][o], v[s][o])
        return aus

    def tag(self, t: int, rows: dict, spots: dict, zins: float) -> dict:
        """GEX des Tages t für mehrere Zeitpunkte. spots: Name -> (Kurs, Rest des Tages als Anteil, Optionen von heute weglassen)."""
        aus = {k: np.nan for k in spots}
        e, K, call, oi = rows["e"], rows["K"], rows["call"], rows["oi"]
        if self.kurven:
            m = (oi > 0) & (e >= t) & (e - t <= LAUFZEIT)
            e, K, call, oi = e[m], K[m], call[m], oi[m]
            v = np.full(len(e), np.nan)
            nah = np.array(sorted(self.kurven))
            n_p = self.n(self.p, e, inkl=False)
            for x in np.unique(e):
                s = e == x
                if x in self.kurven:
                    k, vv = self.kurven[x]
                    v[s] = np.interp(K[s], k, vv)
                elif len(nah):
                    y = int(nah[np.argmin(np.abs(nah - x))])
                    k, vv = self.kurven[y]
                    v[s] = np.interp(K[s], k, vv) * np.sqrt(max(n_p[s][0], 1) / max(self.n(self.p, np.array([y]), inkl=False)[0], 1))
            n_t = self.n(t, e, inkl=True)
            T, dv = (e - t) / 365, self.dsum(t, e)
            for name, (S, rest, ohne) in spots.items():
                if not np.isfinite(S):
                    continue
                r_tage = n_t - 1 + rest
                ok = np.isfinite(v) & (r_tage > 0) & (np.abs(K / S - 1) <= BREITE) & (n_p > 0)
                if ohne:
                    ok &= n_t >= 2
                vr = v[ok] * np.sqrt(r_tage[ok] / n_p[ok])
                g = gamma(S, K[ok], dv[ok], zins, T[ok], vr)
                aus[name] = float(np.sum(np.where(call[ok], 1, -1) * g * oi[ok]) * 100 * S * S * .01)
        return aus


def gex_reihe(sym: str, kurs: pd.DataFrame, minuten: pd.DataFrame | None, zins: pd.Series, cal: np.ndarray) -> pd.DataFrame:
    """GEX je Tag: um 15:29 (Nr. 24), zum Schluss ohne heute verfallende Optionen (Nr. 25), um 15:49 ohne heute verfallende (nur zur Ansicht)."""
    g = Gamma(kurs, zins, cal)
    tage = set(kurs.index.to_numpy("datetime64[D]").astype(np.int64).tolist())
    zeilen = []
    for j in range(START[sym], ENDE_JAHR + 1):
        d = lesen(sym, f"options_{j}.parquet", ["date", "expiration", "strike", "type", "bid", "ask", "open_interest", "gamma"])
        dt = d["date"].astype("category")
        dc = pd.to_datetime(dt.cat.categories, format="%Y-%m-%d").to_numpy("datetime64[D]").astype(np.int64)
        tz = dc[dt.cat.codes.to_numpy()]
        ec = d["expiration"].astype("category")
        ez = pd.to_datetime(ec.cat.categories, format="%Y-%m-%d").to_numpy("datetime64[D]").astype(np.int64)[ec.cat.codes.to_numpy()]
        a = {"t": tz, "e": ez, "K": d["strike"].to_numpy(float), "call": (d["type"] == "call").to_numpy(), "bid": d["bid"].to_numpy(float), "ask": d["ask"].to_numpy(float),
             "oi": d["open_interest"].to_numpy(float), "gds": d["gamma"].to_numpy(float)}
        del d, dt, ec
        o = np.lexsort((a["K"], a["e"], tz))
        a = {k: v[o] for k, v in a.items()}
        grenzen = np.r_[0, np.flatnonzero(np.diff(a["t"])) + 1, len(a["t"])]
        for x, y in zip(grenzen[:-1], grenzen[1:]):
            t = int(a["t"][x])
            if t not in tage:  # 15.1.2024: Zeilen an einem Feiertag
                continue
            tag = pd.Timestamp(np.datetime64(t, "D"))
            z = float(zins.get(tag.to_period("M"), np.nan))
            r = {k: v[x:y] for k, v in a.items()}
            C = float(kurs.at[tag, "close"])
            mi = minuten.loc[tag] if minuten is not None and tag in minuten.index else None
            spots = {"gex24": (float(mi["p1529"]) if mi is not None else np.nan, 1 / 13, False), "gex25": (C, 0.0, True),
                     "gex1549": (float(mi["p1549"]) if mi is not None else np.nan, 10 / 390, True)}
            werte = g.tag(t, r, spots, z) if g.p is not None else {k: np.nan for k in spots}
            m = (r["oi"] > 0) & (r["e"] > t) & (np.abs(r["K"] / C - 1) <= BREITE)
            ds = float(np.sum(np.where(r["call"][m], 1, -1) * r["gds"][m] * r["oi"][m]) * 100 * C * C * .01)
            zeilen.append({"tag": tag, **werte, "gex_ds": ds, "kurven": len(g.kurven or {}), "vortag": pd.Timestamp(np.datetime64(g.p, "D")) if g.p is not None else pd.NaT})
            g.kurven, g.p = g.kurven_bauen(t, r["e"], r["K"], r["call"], r["bid"], r["ask"], z), t
        print(sym, j, len(zeilen), flush=True)
        del a
    return pd.DataFrame(zeilen).set_index("tag")


# ---------- Statistik ----------
def hac(y: np.ndarray, X: np.ndarray, lags: int, zeit: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Kleinste Quadrate mit Newey-West-Fehlern. Mit zeit: Driscoll-Kraay, Beiträge je Tag zuerst addiert."""
    y, X = np.asarray(y, float), np.asarray(X, float)
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    u = X * (y - X @ b)[:, None]
    if zeit is not None:
        _, inv = np.unique(zeit, return_inverse=True)
        uu = np.zeros((inv.max() + 1, X.shape[1]))
        np.add.at(uu, inv, u)
        u = uu
    S = u.T @ u
    for l in range(1, lags + 1):
        G = u[l:].T @ u[:-l]
        S += (1 - l / (lags + 1)) * (G + G.T)
    A = np.linalg.inv(X.T @ X)
    return b, np.sqrt(np.diag(A @ S @ A))


def t_mittel(x: np.ndarray, lags: int = 10) -> float:
    x = np.asarray(x, float)
    b, s = hac(x, np.ones((len(x), 1)), lags)
    return float(b[0] / s[0])


def sharpe(x) -> float:
    x = np.asarray(x, float)
    return float(x.mean() / x.std(ddof=1) * 252**.5) if len(x) > 2 and x.std() > 0 else np.nan


# ---------- Nr. 24 ----------
def tafel24(kurs: pd.DataFrame, mi: pd.DataFrame, gex: pd.DataFrame, angepasst: bool) -> pd.DataFrame:
    """Je Tag eines ETF: Rendite bis 15:29, Richtung, Rendite des Handels ab 15:31 (und ab 15:30), GEX."""
    k = kurs.loc[VON24:BIS]
    vor = kurs["close"].shift(1).reindex(k.index)
    m = mi.reindex(k.index)
    if angepasst:  # Minutenkurse mit Dividenden bereinigt: Vortag aus derselben Reihe, Dividende steckt schon drin
        r = m["p1529"] / m["schluss_min"].shift(1) - 1
    else:
        r = (m["p1529"] + k["div"]) / vor - 1
    s = np.sign(r)
    t = pd.DataFrame({"r": r, "richtung": s, "g": gex["gex24"].reindex(k.index), "halb": verkuerzt(k.index),
                      "roh": s * (m["raus"] / m["o1531"] - 1), "roh1530": s * (m["raus"] / m["o1530"] - 1),
                      "mit_minuten": m["p1529"].notna() & m["o1531"].notna() & m["raus"].notna(), "ende": m["ende"],
                      "sigma": ((kurs["close"] + kurs["div"]) / kurs["close"].shift(1) - 1).rolling(21).std().shift(1).reindex(k.index)})
    t["handel"] = (t["g"] < 0) & (t["richtung"] != 0) & t["roh"].notna()
    return t


def tagesreihe(tafeln: dict, kosten: float = BP, spalte: str = "roh", maske=None) -> pd.Series:
    """Drittel je ETF, Gewinn nach Kosten an Tagen mit Handel, sonst null. Verkürzte Tage fallen weg."""
    teile = []
    for t in tafeln.values():
        h = t["handel"] & t[spalte].notna()
        teile.append(pd.Series(np.where(h, t[spalte] - 2 * kosten, 0.0), t.index) / 3)
    x = pd.concat(teile, axis=1).sum(axis=1)
    halb = next(iter(tafeln.values()))["halb"]
    x = x[~halb.reindex(x.index).fillna(False).to_numpy(bool)]
    return x[maske(x.index)] if maske is not None else x


def urteil24(tafeln: dict, kosten: float = BP, spalte: str = "roh", maske=None) -> dict:
    x = tagesreihe(tafeln, kosten, spalte, maske)
    tt = t_mittel(x.to_numpy())
    zeilen = []
    for sym, t in tafeln.items():
        u = t[~t["halb"] & t[spalte].notna() & (t["richtung"] != 0) & t["g"].notna()]
        if maske is not None:
            u = u[maske(u.index)]
        zeilen.append(pd.DataFrame({"tag": u.index, "y": u[spalte].to_numpy() - 2 * kosten, "neg": (u["g"] < 0).to_numpy(float), "sym": sym}))
    p = pd.concat(zeilen, ignore_index=True)
    if p["neg"].nunique() == 2:
        b, s = hac(p["y"].to_numpy(), np.c_[np.ones(len(p)), p["neg"].to_numpy()], 10, zeit=p["tag"].to_numpy())
    else:
        b, s = np.full(2, np.nan), np.full(2, np.nan)
    spaet = x[x.index >= NACH_PAPER]
    k = [x.mean() > 0 and tt >= 3, b[1] > 0 and b[1] / s[1] >= 2, spaet.mean() > 0]
    urteil = "haelt" if all(k) else "teils" if x.mean() > 0 else "kippt"
    neg, pos = p[p["neg"] == 1]["y"], p[p["neg"] == 0]["y"]
    return {"urteil": urteil, "punkte": k, "tage": len(x), "mittel": float(x.mean()), "pro_jahr": float(x.mean() * 252), "sharpe": sharpe(x), "t": tt,
            "diff": float(b[1]), "diff_t": float(b[1] / s[1]), "je_handel_neg": float(neg.mean()), "je_handel_pos": float(pos.mean()), "n_neg": len(neg), "n_pos": len(pos),
            "nach_paper": float(spaet.mean() * 252), "nach_paper_t": t_mittel(spaet.to_numpy())}


def ansicht24(tafeln: dict) -> dict:
    x = tagesreihe(tafeln)
    jahre = {str(j): {"pro_jahr": float(g.mean() * 252), "sharpe": sharpe(g)} for j, g in x.groupby(x.index.year)}
    je_etf = {}
    for sym, t in tafeln.items():
        u = t[~t["halb"] & t["handel"]]
        y = u["roh"] - 2 * BP
        alle = t[~t["halb"] & t["g"].notna()]
        je_etf[sym] = {"handel": len(u), "anteil_neg": float((alle["g"] < 0).mean()), "je_handel": float(y.mean()), "t": t_mittel(y.to_numpy()) if len(y) > 20 else np.nan,
                       "treffer": float((y > 0).mean()), "pro_jahr_drittel": float(y.sum() / len(alle) * 252)}
    p = pd.concat([t.assign(sym=s) for s, t in tafeln.items()])
    p = p[~p["halb"] & p["roh"].notna() & p["g"].notna() & (p["richtung"] != 0)].copy()
    fuenf = {}
    for s, t in p.groupby("sym"):
        q = pd.qcut(t["g"].rank(method="first"), 5, labels=False)
        fuenf[s] = [float((t["roh"] - 2 * BP)[q == i].mean()) for i in range(5)]
    gross = p[np.abs(p["r"]) >= p["sigma"]]
    reg = {}
    for name, u in (("neg", p[p["g"] < 0]), ("pos", p[p["g"] >= 0])):
        if len(u) < 30:
            continue
        y = u["roh"] * u["richtung"]  # Rendite der letzten halben Stunde, nicht der Handel
        b, s_ = hac(y.to_numpy(), np.c_[np.ones(len(u)), u["r"].to_numpy()], 10, zeit=u.index.to_numpy())
        reg[name] = {"steigung": float(b[1]), "t": float(b[1] / s_[1]), "n": len(u)}
    v = tagesreihe(tafeln, 0.0)
    v = v[v.index < "2020-06-01"]
    return {"jahre": jahre, "etf": je_etf, "paperzeit_vor_kosten": {"bis": "2020-05", "sharpe": sharpe(v), "pro_jahr": float(v.mean() * 252)}, "gex_fuenftel": fuenf, "grosse_bewegung": {"je_handel_neg": float((gross[gross["g"] < 0]["roh"] - 2 * BP).mean()), "je_handel_pos": float((gross[gross["g"] >= 0]["roh"] - 2 * BP).mean()), "n": len(gross)},
            "regression": reg, "kosten": {k: urteil24(tafeln, c)["pro_jahr"] for k, c in (("vor", 0), ("halb", BP / 2), ("doppelt", 2 * BP))}}


# ---------- Nr. 25 ----------
def tafel25(kurs: pd.DataFrame, gex: pd.DataFrame, zins: pd.Series, ab: str | None, mi: pd.DataFrame | None = None) -> pd.DataFrame:
    """Je Tag eines ETF: Rendite, Zins, Signale, GEX und GEX-Rang."""
    k = kurs.copy()
    r = (k["close"] + k["div"]) / k["close"].shift(1) - 1
    tage = pd.Series(k.index, k.index).diff().dt.days.fillna(1)
    rf = zins.reindex(k.index.to_period("M")).to_numpy() * tage / 365
    sig = r.rolling(21).std().shift(1)
    lage = (k["close"] - k["low"]) / (k["high"] - k["low"])
    g = gex["gex25"].reindex(k.index)
    adv = (k["volume"] * k["close"]).rolling(21).mean().shift(1)
    z = g / adv
    rang = z.rolling(252, min_periods=150).apply(lambda a: np.nan if np.isnan(a[-1]) else np.mean(a[~np.isnan(a)] <= a[-1]), raw=True)
    t = pd.DataFrame({"r": r, "rf": rf, "x": r - rf, "minus": r <= -sig, "plus": r >= sig, "tief": lage <= .2, "hoch": lage >= .8, "g": g,
                      "negativ": g < 0, "rang": rang <= 1 / 3, "gok": g.notna()})
    t["x_morgen"] = k["close"] / k["open"] - 1 - rf  # erster Tag bei Kauf zur Eröffnung, Dividende am Ex-Tag fällt vor dem Kauf an
    if mi is not None:
        m = mi.reindex(k.index)
        l15 = (m["p1549"] - m["l1549"]) / (m["h1549"] - m["l1549"])
        t["tief1549"], t["neg1549"] = l15 <= .2, gex["gex1549"].reindex(k.index) < 0
    if ab is not None:
        t.loc[t.index < ab, ["minus", "plus", "tief", "hoch"]] = False
    return t


def positionen(sig: pd.DataFrame, halte: int) -> tuple[list[pd.DataFrame], pd.DataFrame]:
    """Signal (Spalten ETF, +1 Kauf, −1 Leerverkauf) zum Schluss von t -> Gewichte je Haltetag h = 1..halte und gehandelte Menge je Tag (brutto, je Tranche)."""
    a = sig.to_numpy(float)
    teil = 1 / 3 / halte
    je_h, um = [], np.abs(a) * teil
    for h in range(1, halte + 1):
        x = np.zeros_like(a)
        x[h:] = a[:-h] * teil
        je_h.append(pd.DataFrame(x, sig.index, sig.columns))
    um[halte:] += np.abs(a[:-halte]) * teil
    return je_h, pd.DataFrame(um, sig.index, sig.columns)


def variante(tafeln: dict, name: str, von: str, bis: str, kosten: float = BP, spalte_sig: str | None = None, spalte_g: str | None = None, erster: str | None = None) -> dict:
    """Eine der 24 Varianten im Fenster: Tagesrendite über dem Zins nach Kosten, dazu Halten und die einzelnen Käufe.
    Signale nur im Fenster und nur, wenn die Haltezeit im Fenster endet. erster: andere Rendite für den ersten Haltetag (Kauf am Morgen)."""
    signal, gfilter, halte, richtung = name.split("_")
    halte = int(halte)
    idx = next(iter(tafeln.values())).index
    fenster = (idx >= von) & (idx <= bis)
    letzte = np.flatnonzero(fenster).max()
    s, x, x1, kaeufe = {}, {}, {}, []
    for sym, t in tafeln.items():
        gf = pd.Series(True, t.index) if gfilter == "egal" else t[spalte_g or gfilter].fillna(False).astype(bool)
        lang = t[spalte_sig or signal].fillna(False).astype(bool) & gf
        kurz = t["plus" if signal == "minus" else "hoch"].fillna(False).astype(bool) & gf if richtung == "beide" else pd.Series(False, t.index)
        a = (lang.astype(float) - kurz.astype(float)).where(fenster & (np.arange(len(idx)) + halte <= letzte), 0.0)
        s[sym], x[sym] = a, t["x"].fillna(0.0)
        x1[sym] = t[erster].fillna(0.0) if erster else x[sym]
        xa, x1a, aa, ga = x[sym].to_numpy(), x1[sym].to_numpy(), a.to_numpy(), t["g"].to_numpy()
        for i in np.flatnonzero(aa != 0):
            kaeufe.append({"sym": sym, "tag": idx[i], "dir": aa[i], "x": aa[i] * (x1a[i + 1] + xa[i + 2:i + 1 + halte].sum()) - 2 * kosten, "g": ga[i]})
    S, X, X1 = pd.DataFrame(s), pd.DataFrame(x), pd.DataFrame(x1)
    je_h, um = positionen(S, halte)
    netto = (je_h[0] * X1).sum(axis=1) + sum((wh * X).sum(axis=1) for wh in je_h[1:]) - (um * kosten).sum(axis=1)
    da = pd.DataFrame({sym: pd.Series(t.index >= ("2011-03-23" if sym == "qqq" else "2008-01-01"), t.index) for sym, t in tafeln.items()})
    halten = (X * da.astype(float) / 3).sum(axis=1)
    gewicht = sum(wh for wh in je_h).abs().sum(axis=1)
    return {"netto": netto[fenster], "halten": halten[fenster], "kaeufe": pd.DataFrame(kaeufe, columns=["sym", "tag", "dir", "x", "g"]), "gewicht": gewicht[fenster]}


def auswerten25(v: dict) -> dict:
    y, h = v["netto"].to_numpy(), v["halten"].to_numpy()
    X = np.c_[np.ones(len(y)), h]
    b, s = hac(y, X, 10)
    res = y - X @ b
    k = v["kaeufe"]
    return {"sharpe": sharpe(y), "sharpe_halten": sharpe(h), "pro_jahr": float(y.mean() * 252), "alpha": float(b[0] * 252), "t": float(b[0] / s[0]), "beta": float(b[1]),
            "ir": float(b[0] / res.std(ddof=1) * 252**.5), "im_markt": float(v["gewicht"].mean()), "kaeufe": len(k), "je_kauf": float(k["x"].mean()) if len(k) else np.nan,
            "treffer": float((k["x"] > 0).mean()) if len(k) else np.nan}


NAMEN = [f"{s}_{g}_{h}_{r}" for s in ("minus", "tief") for g in ("egal", "negativ", "rang") for h in (1, 3) for r in ("kauf", "beide")]


def rueckprall(tafeln: dict) -> dict:
    suche = {n: auswerten25(variante(tafeln, n, *SUCHE)) for n in NAMEN}
    pruef_alle = {n: auswerten25(variante(tafeln, n, *PRUEF)) for n in NAMEN}
    beste = max(suche, key=lambda n: suche[n]["sharpe"] if np.isfinite(suche[n]["sharpe"]) else -np.inf)
    v = variante(tafeln, SIEGER, *PRUEF)
    e = auswerten25(v)
    y = v["netto"]
    h1, h2 = y[y.index < HAELFTE], y[y.index >= HAELFTE]
    k = v["kaeufe"].dropna(subset=["g"])
    neg = k[k["g"] < 0]["x"]
    # derselbe Handel ohne Gamma-Filter, aufgeteilt nach GEX
    ohne = variante(tafeln, "tief_egal_3_kauf", *PRUEF)["kaeufe"].dropna(subset=["g"])
    neg_o, rest_o = ohne[ohne["g"] < 0]["x"], ohne[ohne["g"] >= 0]["x"]
    p = [e["alpha"] > 0 and e["t"] >= 3, h1.mean() > 0 and h2.mean() > 0, neg_o.mean() > rest_o.mean()]
    urteil = "haelt" if all(p) else "teils" if e["alpha"] > 0 and e["t"] >= 2 else "kippt"
    zufall = []
    rng = np.random.default_rng(20261220)
    for _ in range(300):  # gleiche Zahl Käufe je ETF an zufälligen Tagen
        zz = {}
        for sym, t in tafeln.items():
            n = int((v["kaeufe"]["sym"] == sym).sum())
            z = t.copy()
            z["tief"] = False
            frei = np.flatnonzero((t.index >= PRUEF[0]) & (t.index <= PRUEF[1]))[:-3]
            z.loc[t.index[rng.choice(frei, n, replace=False)], "tief"] = True
            z["negativ"] = True
            zz[sym] = z
        zufall.append(auswerten25(variante(zz, SIEGER, *PRUEF))["alpha"])
    je_etf = {}
    for sym in tafeln:
        kk = v["kaeufe"][v["kaeufe"]["sym"] == sym]
        je_etf[sym] = {"kaeufe": len(kk), "je_kauf": float(kk["x"].mean()) if len(kk) else np.nan, "anteil_neg_schluss": float((tafeln[sym].loc[PRUEF[0]:PRUEF[1], "g"] < 0).mean())}
    jahre = {str(j): float(g.mean() * 252) for j, g in y.groupby(y.index.year)}
    extra = {"doppelte_kosten": auswerten25(variante(tafeln, SIEGER, *PRUEF, kosten=2 * BP)), "halbe_kosten": auswerten25(variante(tafeln, SIEGER, *PRUEF, kosten=BP / 2)),
             "ohne_2020": None, "ohne_gamma": auswerten25(variante(tafeln, "tief_egal_3_kauf", *PRUEF))}
    yy = v["netto"][v["netto"].index.year != 2020]
    hh = v["halten"][v["halten"].index.year != 2020]
    b, s = hac(yy.to_numpy(), np.c_[np.ones(len(yy)), hh.to_numpy()], 10)
    extra["ohne_2020"] = {"alpha": float(b[0] * 252), "t": float(b[0] / s[0])}
    if all("tief1549" in t for t in tafeln.values()):
        extra["signal_1549"] = auswerten25(variante(tafeln, SIEGER, *PRUEF, spalte_sig="tief1549", spalte_g="neg1549"))
    extra["kauf_am_morgen"] = auswerten25(variante(tafeln, SIEGER, *PRUEF, erster="x_morgen"))
    kriterien = [{"text": "Alpha gegen Halten nach Kosten, t-Wert ab 3 (Newey-West, 10 Tage)", "wert": e["t"], "grenze": 3, "erfuellt": p[0]},
                 {"text": "Über dem Zins ein Plus in beiden Hälften, 2017 bis Juni 2021 und Juli 2021 bis 2025 (die schwächere, pro Jahr)", "wert": float(min(h1.mean(), h2.mean()) * 252), "grenze": 0, "erfuellt": p[1]},
                 {"text": "Gleicher Handel ohne Gamma-Filter: je Kauf an Tagen mit negativem GEX minus übrige Tage", "wert": float(neg_o.mean() - rest_o.mean()), "grenze": 0, "erfuellt": p[2]}]
    return {"urteil": urteil, "von": str(y.index[0].date()), "bis": str(y.index[-1].date()), "kriterien": kriterien,
            "kennzahlen": {**e, "haelfte1": float(h1.mean() * 252), "haelfte2": float(h2.mean() * 252), "je_kauf_neg": float(neg_o.mean()), "je_kauf_uebrige": float(rest_o.mean()),
                           "n_neg": len(neg_o), "n_uebrige": len(rest_o), "sieger_je_kauf_neg": float(neg.mean()), "etf": je_etf, "jahre": jahre,
                           "zufall_alpha": {"mittel": float(np.mean(zufall)), "q95": float(np.quantile(zufall, .95)), "rang": float(np.mean(np.array(zufall) < e["alpha"]))}},
            "suche": {"sieger_nachgerechnet": beste, "sieger_sharpe": suche[beste]["sharpe"], "eingefroren": suche[SIEGER], "ohne_gamma": suche["tief_egal_3_kauf"]},
            "alle": {n: {"suche": suche[n]["sharpe"], "pruefung": pruef_alle[n]["sharpe"], "alpha_t": pruef_alle[n]["t"]} for n in NAMEN},
            "rang": float(pd.Series({n: suche[n]["sharpe"] for n in NAMEN}).corr(pd.Series({n: pruef_alle[n]["sharpe"] for n in NAMEN}), method="spearman")),
            "nur_ansicht": extra}


# ---------- Ablauf ----------
def daten(sym: str, mit_minuten: bool) -> dict:
    """Tageskurse und Minutenkurse eines ETF, alles aus dem Netz zuerst, damit ein Fehler früh auffällt."""
    kurs = tageskurse(sym)
    mi, diag, angepasst = None, {}, False
    if mit_minuten:
        roh = minuten_roh(sym)
        mi, diag = minuten_tage(roh, sym)
        versatz, abw = versatz_finden(mi, kurs)
        if versatz:
            mi, diag = minuten_tage(roh, sym, versatz)
        del roh
        diag["versatz"], diag["eroeffnung_abweichung_930_931"] = versatz, abw
        x = mi["schluss_min"].reindex(kurs.index) / kurs["close"] - 1
        diag["abstand_schluss_median"] = {str(j): float(np.abs(g).median()) for j, g in x.groupby(x.index.year) if g.notna().any()}
        diag["fehlende_tage"] = int(kurs.loc[VON24:BIS].index.difference(mi.index).size)
        angepasst = bool(np.abs(x.dropna().iloc[:250]).median() > .003)  # erstes Jahr: bereinigte Reihe läge dort weit unter dem Schluss
        diag["angepasst"] = angepasst
        e = mi["ende"].reindex(kurs.loc[VON24:BIS].index)
        diag["kurz_laut_daten"] = [str(d.date()) for d in e.index[(e < 900).to_numpy()]]
        diag["kurz_laut_regel"] = [str(d.date()) for d in kurs.loc[VON24:BIS].index[verkuerzt(kurs.loc[VON24:BIS].index)]]
        diag["einstieg_nicht_1531"] = int((mi["m1531"] > 931).sum())
        diag["ausstieg_nicht_1559"] = int((mi["mraus"] < 959).sum())
    return {"kurs": kurs, "mi": mi, "diag": diag, "angepasst": angepasst}


def rechnen(mit_minuten: bool | None = None) -> dict:
    """Beide Studien. Ohne Minutenkurse (lokal) nur die Plausibilität des Gammas, keine Renditen."""
    zins = zins_monat()
    spy = tageskurse("spy")
    cal = kalender(spy.index)
    if mit_minuten is None:
        mit_minuten = not os.environ.get("OPTIONEN_ORT")
    d = {sym: daten(sym, mit_minuten) for sym in ETFS}
    for sym, x in d.items():
        x["gex"] = gex_reihe(sym, x["kurs"], x["mi"], zins, cal)
    hinweise = []
    plausi = {}
    for sym, x in d.items():
        g = x["gex"]
        z = g[["gex25", "gex_ds"]].dropna()
        plausi[sym] = {"tage": len(g), "erster": str(g.index[0].date()), "vortag_nicht_gestern": int((g["vortag"].notna() & (g["vortag"] < x["kurs"]["close"].shift(1).index.to_series().shift(1).reindex(g.index))).sum()),
                       "gleiches_vorzeichen_wie_datensatz": float((np.sign(z["gex25"]) == np.sign(z["gex_ds"])).mean()), "korrelation_datensatz": float(z.corr().iloc[0, 1]),
                       "anteil_neg_schluss": float((g["gex25"] < 0).mean()), "anteil_neg_1529": float((g["gex24"].dropna() < 0).mean()) if g["gex24"].notna().any() else None,
                       "gleiches_vorzeichen_1529_schluss": float((np.sign(g["gex24"]) == np.sign(g["gex25"]))[g["gex24"].notna()].mean()) if g["gex24"].notna().any() else None,
                       "ohne_optionen": [str(t.date()) for t in x["kurs"].loc["2008-01-02":BIS].index.difference(g.index) if t >= pd.Timestamp(f"{START[sym]}-01-01")][:30], **x["diag"]}
    if not mit_minuten:
        return {"probelauf": True, "plausi": plausi}
    try:  # Gegenprobe der Yahoo-Dividenden (so kommen sie für IWM) an SPY, wo der Datensatz sie hat
        y = yahoo_dividenden("spy").reindex(d["spy"]["kurs"].index).fillna(0).loc["2008":BIS]
        z = d["spy"]["kurs"]["div"].loc["2008":BIS]
        plausi["dividenden_yahoo_gegen_datensatz_spy"] = {"tage_yahoo": int((y > 0).sum()), "tage_datensatz": int((z > 0).sum()), "gleiche_tage": int(((y > 0) & (z > 0)).sum()), "summe_yahoo": float(y.sum()), "summe_datensatz": float(z.sum())}
    except Exception as e:  # noqa: BLE001
        hinweise.append(f"Gegenprobe der Dividenden ging nicht: {str(e)[:80]}")
    tafeln = {sym: tafel24(x["kurs"], x["mi"], x["gex"], x["angepasst"]) for sym, x in d.items()}
    u = urteil24(tafeln)
    pruefen = {"kosten_halb": urteil24(tafeln, BP / 2), "einstieg_1530": urteil24(tafeln, spalte="roh1530"), "ohne_2020": urteil24(tafeln, maske=lambda i: i.year != 2020)}
    idx = d["spy"]["kurs"].index
    t25 = {sym: tafel25(x["kurs"], x["gex"], zins, "2011-03-23" if sym == "qqq" else None, x["mi"]).reindex(idx) for sym, x in d.items()}
    rp = rueckprall(t25)
    v = variante(t25, SIEGER, *PRUEF)
    rp["bild"] = {"start": PRUEF[0][:7], "reihen": {"rueckprall_ueber_zins": monatskurve(v["netto"]), "halten_ueber_zins": monatskurve(v["halten"])}}
    for sym, t in tafeln.items():
        n = int((~t["halb"] & ~t["mit_minuten"]).sum())
        if n:
            hinweise.append(f"{sym.upper()}: an {n} vollen Tagen fehlen Minutenkurse für Signal, Einstieg oder Ausstieg, dort kein Handel.")
        n = int((~t["halb"] & t["g"].isna()).sum())
        if n:
            hinweise.append(f"{sym.upper()}: an {n} vollen Tagen fehlt die Optionskette, dort kein GEX und kein Handel.")
    kriterien = [{"text": "Tagesgewinn nach Kosten positiv, t-Wert ab 3 (Newey-West, 10 Tage)", "wert": u["t"], "grenze": 3, "erfuellt": u["punkte"][0]},
                 {"text": "Derselbe Handel: je Handel bei negativem GEX minus bei positivem, t-Wert ab 2", "wert": u["diff_t"], "grenze": 2, "erfuellt": u["punkte"][1]},
                 {"text": "Nach Kosten ein Plus von Juni 2020 bis Dezember 2025 (pro Jahr)", "wert": u["nach_paper"], "grenze": 0, "erfuellt": u["punkte"][2]}]
    x = tagesreihe(tafeln)
    return {"urteil": u["urteil"], "von": str(x.index[0].date()), "bis": str(x.index[-1].date()), "kriterien": kriterien,
            "kennzahlen": {**{k: v for k, v in u.items() if k not in ("urteil", "punkte")}, "anteil_neg": {s: float((t.loc[~t["halb"] & t["g"].notna(), "g"] < 0).mean()) for s, t in tafeln.items()},
                           "skeptiker": {k: {"urteil": v["urteil"], "punkte": v["punkte"], "t": v["t"], "diff_t": v["diff_t"], "pro_jahr": v["pro_jahr"], "nach_paper": v["nach_paper"]} for k, v in pruefen.items()},
                           "ansicht": ansicht24(tafeln)},
            "rueckprall": rp, "plausi": plausi, "bild": {"start": str(x.index[0].to_period("M")), "reihen": {"schlussdruck": monatskurve(x)}},
            "hinweise": hinweise}


def monatskurve(x: pd.Series) -> list:
    m = (1 + x).groupby(x.index.to_period("M")).prod()
    return [round(float(v), 1) for v in 100 * m.cumprod()]
