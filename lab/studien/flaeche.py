"""Studie 20: Verdient man noch daran, Schwankung zu verkaufen? Regeln: REGELN.md, Nr. 20. Optionsdaten: options-dataset-hist (MIT), Tagesschluss SPY, QQQ, IWM."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr

from lab.studien import werkzeug as w

QUELLE = "https://raw.githubusercontent.com/anahatsingh-ui/options-dataset-hist/main"
JAHRE = {"spy": 2008, "qqq": 2011, "iwm": 2008}
SUCHE_BIS, KURZ, LANG = "2016-12-31", (21, 45, 30), (70, 120, 90)
BAUSTEINE = ["straddle", "put25", "put10", "call25", "schiefe", "kondor", "lang", "kalender"]
ARTEN = ["vor", "nach", "streng"]
SIGNALE = ["immer", "kurve", "praemie", "beides"]
GEBUEHR, ETF_KOSTEN, ANTEIL = .65 / 100, 1e-4, .25
MONEY, TAGE = [.80, .85, .90, .95, 1.0, 1.05, 1.10, 1.15], [14, 30, 60, 90, 180, 365]


# ---------- Formeln ----------
def preis(F, K, T, s, df, call):
    v = np.maximum(s * np.sqrt(T), 1e-9)
    d1 = np.log(F / K) / v + v / 2
    return df * np.where(call, F * ndtr(d1) - K * ndtr(d1 - v), K * ndtr(v - d1) - F * ndtr(-d1))


def vola(p, F, K, T, df, call):
    """Implizite Volatilität durch Halbieren. nan, wo der Preis außerhalb der Grenzen liegt."""
    p, K, call = np.asarray(p, float), np.asarray(K, float), np.asarray(call)
    a, b = np.full(p.shape, .01), np.full(p.shape, 4.0)
    ok = (p > preis(F, K, T, a, df, call)) & (p < preis(F, K, T, b, df, call))
    for _ in range(34):
        m = (a + b) / 2
        zu_klein = preis(F, K, T, m, df, call) < p
        a, b = np.where(zu_klein, m, a), np.where(zu_klein, b, m)
    return np.where(ok, (a + b) / 2, np.nan)


def delta(S, F, K, T, s, df, call):
    v = max(s * T**.5, 1e-9)
    d1 = np.log(F / K) / v + v / 2
    return F / S * df * (ndtr(d1) if call else ndtr(d1) - 1)


def vega(F, K, T, s, df):
    v = max(s * T**.5, 1e-9)
    d1 = np.log(F / K) / v + v / 2
    return df * F * T**.5 * np.exp(-d1 * d1 / 2) / (2 * np.pi) ** .5


# ---------- Daten ----------
def datei(sym: str, name: str) -> pd.DataFrame:
    ort = os.environ.get("OPTIONEN_ORT")
    spalten = ["date", "expiration", "strike", "type", "bid", "ask"] if name.startswith("options") else None
    if ort:
        return pd.read_parquet(Path(ort) / sym / name, columns=spalten)
    import requests

    for versuch in range(4):
        r = requests.get(f"{QUELLE}/{sym}/{name}", timeout=600)
        if r.ok:
            break
    r.raise_for_status()
    with tempfile.NamedTemporaryFile(suffix=".parquet") as f:
        f.write(r.content)
        f.flush()
        return pd.read_parquet(f.name, columns=spalten)


class Kette:
    """Alle Optionen eines ETF, je Tag, Verfall und Strike eine Zeile mit vier Kursen."""

    def __init__(self, optionen: pd.DataFrame, kurs: pd.DataFrame, zins: pd.Series):
        """optionen: date, expiration, strike, type, bid, ask. kurs: Datum als Index, close und dividend_amount. zins: pro Jahr, je Monat (PeriodIndex)."""
        alle = kurs["close"]
        self.tage = pd.DatetimeIndex(np.unique(optionen["date"].to_numpy("datetime64[D]"))).intersection(alle.index)  # 15.1.2024: zwei Zeilen an einem Feiertag
        optionen = optionen[optionen["date"].isin(self.tage)]
        self.S = alle.reindex(self.tage).to_numpy(float)
        self.D = kurs["dividend_amount"].cumsum().reindex(self.tage).diff().fillna(0).to_numpy(float)  # an einzelnen Tagen fehlen die Optionen, Dividenden zählen trotzdem
        self.r = zins.reindex(self.tage.to_period("M")).ffill().to_numpy(float)
        assert np.isfinite(self.S).all() and np.isfinite(self.r).all()
        lr = np.log((alle + kurs["dividend_amount"]) / alle.shift(1))
        self.rv = (lr.pow(2).rolling(21).mean() * 252).pow(.5).reindex(self.tage).to_numpy()
        tz = self.tage.to_numpy("datetime64[D]").astype(int)
        self.tz = tz
        t = np.searchsorted(tz, optionen["date"].to_numpy("datetime64[D]").astype(int))
        e = optionen["expiration"].to_numpy("datetime64[D]").astype(int)
        K = np.round(optionen["strike"].to_numpy(float) * 1000).astype(np.int64)
        call = (optionen["type"] == "call").to_numpy()
        gut = (e - tz[t] >= 0) & (e - tz[t] <= 550) & (np.abs(K / 1000 / self.S[t] - 1) <= .5)
        schluessel = (t.astype(np.int64) * 40000 + e) * 10**7 + K
        b, a = optionen["bid"].to_numpy(np.float32), optionen["ask"].to_numpy(np.float32)
        teil = {}
        for c in (True, False):
            m = gut & (call == c)
            o = np.argsort(schluessel[m], kind="stable")
            teil[c] = schluessel[m][o], b[m][o], a[m][o]
        k, ic, ip = np.intersect1d(teil[True][0], teil[False][0], return_indices=True)
        self.K = (k % 10**7) / 1000
        self.cb, self.ca, self.pb, self.pa = teil[True][1][ic], teil[True][2][ic], teil[False][1][ip], teil[False][2][ip]
        g = k // 10**7
        start = np.r_[0, np.flatnonzero(np.diff(g)) + 1]
        self.gruppe = {(int(x // 40000), int(x % 40000)): (int(i), int(j)) for x, i, j in zip(g[start], start, np.r_[start[1:], len(g)])}
        self.laufzeiten: dict[int, list[int]] = {}
        for tt, ee in self.gruppe:
            self.laufzeiten.setdefault(tt, []).append(ee)
        self.letzter = {e: int(np.searchsorted(tz, e, side="right") - 1) for e in {e for _, e in self.gruppe}}  # letzter Handelstag bis zum Verfall
        self._kurve: dict = {}

    def T(self, t: int, e: int) -> float:
        return (min(e, self.tz[self.letzter[e]] if self.letzter[e] < len(self.tz) - 1 else e) - self.tz[t]) / 365

    def kurve(self, t: int, e: int):
        """(Strikes, Volatilitäten, F, df, T) eines Tages und Verfalls, None ohne brauchbare Kurse."""
        if (t, e) in self._kurve:
            return self._kurve[t, e]
        aus = None
        if (t, e) in self.gruppe and self.T(t, e) > 0:
            i, j = self.gruppe[t, e]
            K, c, p = self.K[i:j], (self.cb[i:j] + self.ca[i:j]).astype(float) / 2, (self.pb[i:j] + self.pa[i:j]).astype(float) / 2
            echt = (self.cb[i:j] > 0) & (self.pb[i:j] > 0) & (self.ca[i:j] >= self.cb[i:j]) & (self.pa[i:j] >= self.pb[i:j])
            if echt.sum() >= 3:
                T = self.T(t, e)
                df = np.exp(-self.r[t] * T)
                m = np.flatnonzero(echt)[np.argmin(np.abs(c - p)[echt])]
                F = K[m] + (c[m] - p[m]) / df
                call = K >= F
                geld = np.where(call, self.cb[i:j], self.pb[i:j])
                s = vola(np.where(call, c, p), F, K, T, df, call)
                s[geld <= 0] = np.nan
                if abs(F / self.S[t] - 1) < .1 and np.isfinite(s).sum() >= 3:
                    aus = K, s, float(F), float(df), T
        self._kurve[t, e] = aus
        return aus

    def am_geld(self, t: int, e: int) -> float:
        k = self.kurve(t, e)
        if k is None:
            return np.nan
        ok = np.isfinite(k[1])
        return float(np.interp(k[2], k[0][ok], k[1][ok]))

    def iv(self, t: int, ziel: int) -> float:
        """Volatilität am Geld für eine feste Laufzeit, Varianz mal Zeit linear."""
        z = sorted((e - self.tz[t], e) for e in self.laufzeiten.get(t, []) if e - self.tz[t] >= 7)
        z = [(n, s) for n, e in self._nahe(z, ziel) if np.isfinite(s := self.am_geld(t, e))]
        if not z:
            return np.nan
        n, s = np.array([x[0] for x in z], float), np.array([x[1] for x in z])
        if ziel <= n[0] or ziel >= n[-1]:
            return float(s[np.argmin(np.abs(n - ziel))])
        return float(np.sqrt(np.interp(ziel, n, s * s * n) / ziel))

    def glatt(self, t: int, e: int) -> float:
        """Abstand von Terminkurs zu ETF pro Jahr, Median der letzten fünf Tage. So steckt keine Bewegung nach 16 Uhr im Delta."""
        z = [np.log(k[2] / self.S[x]) / k[4] for x in range(max(t - 4, 0), t + 1) if (k := self.kurve(x, e)) is not None]
        return float(np.median(z)) if z else 0.0

    @staticmethod
    def _nahe(z, ziel):
        u, o = [x for x in z if x[0] <= ziel][-1:], [x for x in z if x[0] > ziel][:1]
        return u + o

    def kurse(self, t: int, e: int, K: float):
        """(cb, ca, pb, pa) oder None."""
        if (t, e) not in self.gruppe:
            return None
        i, j = self.gruppe[t, e]
        x = i + int(np.searchsorted(self.K[i:j], K - 1e-6))
        return None if x >= j or abs(self.K[x] - K) > 1e-6 else (float(self.cb[x]), float(self.ca[x]), float(self.pb[x]), float(self.pa[x]))


# ---------- Positionen ----------
def waehle(k: Kette, t: int, spanne) -> int | None:
    z = [e for e in k.laufzeiten.get(t, []) if spanne[0] <= e - k.tz[t] <= spanne[1] and k.kurve(t, e) is not None]
    return min(z, key=lambda e: (abs(e - k.tz[t] - spanne[2]), e)) if z else None


def strike(k: Kette, t: int, e: int, ziel: float, call: bool) -> float | None:
    """Strike mit dem Delta am nächsten am Ziel, nur aus dem Geld."""
    K, s, F, df, T = k.kurve(t, e)
    m = np.isfinite(s) & ((K >= F) if call else (K < F))
    if not m.any():
        return None
    v = s[m] * T**.5
    d1 = np.log(F / K[m]) / v + v / 2
    d = F / k.S[t] * df * (ndtr(d1) if call else ndtr(d1) - 1)
    i = int(np.argmin(np.abs(d - ziel)))
    return float(K[m][i]) if abs(d[i] - ziel) <= .1 else None


def beine(k: Kette, t: int, name: str, e1: int, e2: int | None):
    """Liste (Verfall, Strike, Call?, Menge), negativ heißt verkauft."""
    def geld(e):
        K, s, F, *_ = k.kurve(t, e)
        m = np.isfinite(s)
        return float(K[m][np.argmin(np.abs(K[m] - F))])
    if name in ("lang", "kalender") and e2 is None:
        return None
    A = geld(e1)
    p25, p10, c25, c10 = strike(k, t, e1, -.25, False), strike(k, t, e1, -.10, False), strike(k, t, e1, .25, True), strike(k, t, e1, .10, True)
    kurz = [(e1, A, True, -1.0), (e1, A, False, -1.0)]
    if name == "straddle":
        return kurz
    if name in ("put25", "put10", "call25"):
        K = {"put25": p25, "put10": p10, "call25": c25}[name]
        return K and [(e1, K, name == "call25", -1.0)]
    if name == "schiefe":
        return p25 and c25 and [(e1, p25, False, -1.0), (e1, c25, True, 1.0)]
    if name == "kondor":
        return p10 and c10 and kurz + [(e1, p10, False, 1.0), (e1, c10, True, 1.0)]
    B = geld(e2)
    if name == "lang":
        return [(e2, B, True, -1.0), (e2, B, False, -1.0)]
    sig = lambda e, K: float(np.interp(K, *(x[np.isfinite(k.kurve(t, e)[1])] for x in k.kurve(t, e)[:2])))
    v1, v2 = (vega(k.kurve(t, e)[2], K, k.kurve(t, e)[4], sig(e, K), k.kurve(t, e)[3]) for e, K in ((e1, A), (e2, B)))
    return kurz + [(e2, B, True, v1 / v2), (e2, B, False, v1 / v2)]


def lauf(k: Kette, t0: int, t1: int, teile):
    """Gewinn je Tag t0..t1 geteilt durch den Kurs beim Start: vor Kosten, nach Kosten und streng. None, wenn beim Start ein Kurs fehlt.
    Streng: Delta ohne Wissen aus der Zeit nach 16 Uhr, und verkaufte Calls werden vor der Dividende ausgeübt, wenn es sich für den Käufer lohnt."""
    n, S = t1 - t0 + 1, k.S
    mitte, dlt, dlt16 = np.zeros((len(teile), n)), np.zeros((len(teile), n)), np.zeros((len(teile), n))
    kosten, frueh = np.zeros(n), np.zeros(n)
    for j, (e, K, call, q) in enumerate(teile):
        q0 = k.kurse(t0, e, K)
        if q0 is None:
            return None
        g, b = (q0[0], q0[1]) if call else (q0[2], q0[3])
        if b <= 0 or b < g or (q < 0 and g < .05):
            return None
        kosten[0] += abs(q) * ((b - g) / 2 + GEBUEHR)
        s_alt = basis = None
        halb = (b - g) / 2
        for i in range(n):
            t = t0 + i
            T = k.T(t, e)
            if T <= 0 or (i == n - 1 and t == k.letzter[e]):
                mitte[j, i] = max(S[t] - K, 0) if call else max(K - S[t], 0)
                continue
            kv, x = k.kurve(t, e), k.kurse(t, e, K)
            if kv is not None:
                z = int(np.searchsorted(kv[0], K - 1e-6))
                if z < len(kv[0]) and abs(kv[0][z] - K) < 1e-6 and np.isfinite(kv[1][z]):
                    s_alt = float(kv[1][z])
                F, df = kv[2], kv[3]
                basis = np.log(F / S[t]) / T
            else:
                F, df = S[t] * np.exp((basis or 0) * T), np.exp(-k.r[t] * T)
            if s_alt is None:
                return None
            mg = None if x is None else ((x[0], x[1]) if call else (x[2], x[3]))
            if mg and mg[1] > 0 and mg[1] >= mg[0]:
                mitte[j, i], halb = (mg[0] + mg[1]) / 2, (mg[1] - mg[0]) / 2
            else:
                mitte[j, i] = float(preis(F, K, T, s_alt, df, call))
            dlt[j, i] = delta(S[t], F, K, T, s_alt, df, call)
            dlt16[j, i] = delta(S[t], S[t] * np.exp(k.glatt(t, e) * T), K, T, s_alt, df, call)
            if call and q < 0 and i < n - 1 and k.D[t + 1] > 0 and K < S[t] and x and x[3] > 0:
                frueh[i + 1] += -q * max(k.D[t + 1] - (x[2] + x[3]) / 2 - K * k.r[t] * T, 0)
        if t1 < k.letzter[e]:  # lange Option wird am Markt geschlossen
            kosten[-1] += abs(q) * (halb + GEBUEHR)
    q = np.array([x[3] for x in teile])
    V, tag = q @ mitte, np.diff(k.tz[t0:t1 + 1]) / 365

    def gewinn(d):
        h = -(q @ d)
        h[-1] = 0
        g = np.zeros(n)
        g[1:] = np.diff(V) + h[:-1] * (S[t0 + 1:t1 + 1] + k.D[t0 + 1:t1 + 1] - S[t0:t1]) - k.r[t0:t1] * tag * (V[:-1] + h[:-1] * S[t0:t1])
        return g, g - kosten - np.abs(np.diff(np.r_[0, h])) * S[t0:t1 + 1] * ETF_KOSTEN

    vor, nach = gewinn(dlt)
    return vor / S[t0], nach / S[t0], (gewinn(dlt16)[1] - frueh) / S[t0]


def handeln(k: Kette) -> tuple[dict, pd.DataFrame]:
    """Tagesgewinne aller 32 Varianten vor und nach Kosten, dazu die Signale je Woche."""
    n = len(k.tage)
    wochen = pd.Series(range(n), k.tage).groupby(k.tage.to_period("W-FRI")).last().to_numpy()
    aus = {(b, s, a): np.zeros(n) for b in BAUSTEINE for s in SIGNALE for a in ARTEN}
    zeilen = []
    for t in wochen:
        e1 = waehle(k, t, KURZ)
        if t == 0 or e1 is None or e1 > k.tz[-1]:
            continue
        e2, t1 = waehle(k, t, LANG), k.letzter[e1]
        iv30, iv90 = k.iv(t - 1, 30), k.iv(t - 1, 90)
        an = {"immer": True, "kurve": iv90 > iv30, "praemie": iv30 > k.rv[t - 1]}
        an["beides"] = an["kurve"] and an["praemie"]
        z = {"tag": k.tage[t], "iv30": iv30, "iv90": iv90, "rv": k.rv[t - 1], "danach": k.rv[t + 21] if t + 21 < n else np.nan, **an}
        for b in BAUSTEINE:
            teile = beine(k, t, b, e1, e2)
            erg = lauf(k, t, t1, teile) if teile else None
            z[b] = np.nan if erg is None else float(erg[1].sum())
            if erg is None:
                continue
            for s in SIGNALE:
                if an[s]:
                    for a, g in zip(ARTEN, erg):
                        aus[b, s, a][t:t1 + 1] += ANTEIL * g
        zeilen.append(z)
    return {x: pd.Series(y, k.tage) for x, y in aus.items()}, pd.DataFrame(zeilen)


# ---------- Auswertung ----------
woche = lambda s: s.groupby(s.index.to_period("W-FRI")).sum()
sharpe = lambda x: float(np.mean(x) / np.std(x, ddof=1) * 52**.5) if np.std(x) > 0 else np.nan


def etf_woche(k: Kette) -> pd.Series:
    S = pd.Series(k.S, k.tage)
    tag = np.r_[0, np.diff(k.tz)] / 365
    return woche(((S + k.D) / S.shift(1) - 1).fillna(0) - np.r_[0, k.r[:-1]] * tag)


def alpha(y: np.ndarray, x: np.ndarray, lags: int = 8) -> tuple[float, float, float]:
    """Alpha pro Jahr, t-Wert (Newey-West) und Beta."""
    X = np.c_[np.ones(len(x)), x]
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    u = X * (y - X @ b)[:, None]
    m = u.T @ u
    for l in range(1, lags + 1):
        g = u[l:].T @ u[:-l]
        m += (1 - l / (lags + 1)) * (g + g.T)
    i = np.linalg.inv(X.T @ X)
    return float(b[0] * 52), float(b[0] / (i @ m @ i)[0, 0] ** .5), float(b[1])


def flaechen(k: Kette) -> dict:
    """Volatilität je Woche auf festem Gitter, in Zehntelprozent. -1, wo es keine Kurse gibt."""
    n = len(k.tage)
    wochen = pd.Series(range(n), k.tage).groupby(k.tage.to_period("W-FRI")).last().to_numpy()
    aus = []
    for t in wochen:
        zeilen = []
        for e in sorted(k.laufzeiten.get(t, [])):
            kv = k.kurve(t, e) if e - k.tz[t] >= 7 else None
            if kv is not None:
                m = np.isfinite(kv[1])
                zeilen.append((e - k.tz[t], np.interp(np.array(MONEY) * k.S[t], kv[0][m], kv[1][m], left=np.nan, right=np.nan)))
        g = np.full((len(TAGE), len(MONEY)), -1)
        for j in range(len(MONEY)):
            z = [(x, y[j]) for x, y in zeilen if np.isfinite(y[j])]
            if len(z) >= 2:
                d, s = np.array([x for x, _ in z], float), np.array([y for _, y in z])
                for i, T in enumerate(TAGE):
                    if d[0] <= T <= d[-1] or (T == 14 and d[0] <= 21) or (T == 365 and d[-1] >= 300):
                        g[i, j] = round(1000 * (np.sqrt(np.interp(T, d, s * s * d) / T) if d[0] <= T <= d[-1] else s[0 if T < d[0] else -1]))
        aus.append(g.ravel().tolist())
    return {"tage": [str(k.tage[t].date()) for t in wochen], "strikes": MONEY, "laufzeiten": TAGE, "vola": aus, "kurs": [round(float(k.S[t] / k.S[wochen[0]]) * 100) for t in wochen]}


def zinsen() -> pd.Series:
    import json

    d = json.loads((w.ROOT / "app/src/data/studien/krisen.json").read_text())
    c = pd.Series(d["renditen"]["cash"], pd.period_range(d["start"], periods=len(d["renditen"]["cash"]), freq="M"))
    return (c.shift(-1) * 12).ffill()


def dividenden(sym: str) -> pd.Series:
    """Aus dem Abstand zwischen bereinigtem und unbereinigtem Kurs bei Yahoo."""
    if os.environ.get("OPTIONEN_ORT"):
        print(sym, "ohne Dividenden, nur Probelauf", flush=True)
        return pd.Series(dtype=float)
    r, b = w.yahoo(sym.upper(), False)["Close"], w.yahoo(sym.upper(), True)["Close"]
    f = b / r
    d = r.shift(1) * (1 - f.shift(1) / f)
    return d.where(d > 2e-4 * r, 0).fillna(0)


def kette(sym: str) -> Kette:
    teile = []
    for j in range(JAHRE[sym], 2026):
        d = datei(sym, f"options_{j}.parquet")
        teile.append(pd.DataFrame({"date": d["date"].to_numpy("datetime64[D]"), "expiration": d["expiration"].to_numpy("datetime64[D]"), "strike": d["strike"].astype(np.float32).round(3).to_numpy(), "type": pd.Categorical(d["type"], ["call", "put"]), "bid": d["bid"].astype(np.float32).to_numpy(), "ask": d["ask"].astype(np.float32).to_numpy()}))
    u = datei(sym, "underlying_prices.parquet")
    u.index = pd.to_datetime(u["date"])
    u = u[["close", "dividend_amount"]].astype(float).sort_index()
    if u["dividend_amount"].isna().all():  # bei IWM fehlen die Dividenden im Datensatz
        u["dividend_amount"] = dividenden(sym).reindex(u.index).fillna(0)
    assert u.loc["2008":].notna().all().all()
    return Kette(pd.concat(teile, ignore_index=True), u, zinsen())


def einzeln(sym: str):
    """Ein ETF: Wochengewinne aller Varianten, Wochenrendite des ETF, Signale und bei SPY die Flächen."""
    k = kette(sym)
    tag, sig = handeln(k)
    print(sym, len(k.tage), "Tage", len(sig), "Wochen", flush=True)
    return {x: woche(s) for x, s in tag.items()}, etf_woche(k), sig, flaechen(k) if sym == "spy" else None


def rechnen() -> dict:
    wo, etf, sig, fl = {}, {}, {}, None
    for sym in JAHRE:
        wo[sym], etf[sym], sig[sym], x = einzeln(sym)
        fl = x or fl
    grenze = pd.Period(SUCHE_BIS, "W-FRI").start_time
    teil = {"suche": lambda s: s[s.index.start_time < grenze], "pruefung": lambda s: s[s.index.start_time >= grenze]}
    alle = [{"baustein": b, "signal": s, **{f"{sym}_{p}_{a}": sharpe(f(wo[sym][b, s, a])) for sym in JAHRE for p, f in teil.items() for a in ARTEN}} for b in BAUSTEINE for s in SIGNALE]
    sieger = max(alle, key=lambda x: x["spy_suche_nach"])
    x = (sieger["baustein"], sieger["signal"])
    erg = {}
    for sym in JAHRE:
        p = {a: teil["pruefung"](wo[sym][*x, a]) for a in ARTEN}
        s0 = teil["suche"](wo[sym][*x, "nach"])
        fak = .10 / (s0.std(ddof=1) * 52**.5)
        z = p["nach"].to_numpy()
        i = w.bloecke(len(z), 13, 10000)
        bs = z[i].mean(1) / z[i].std(1, ddof=1) * 52**.5
        a, t, b = alpha(z * fak, teil["pruefung"](etf[sym]).to_numpy())
        nav = (z * fak).cumsum()
        y = p["streng"].to_numpy()
        streng = {"sharpe": sharpe(y), "intervall": np.quantile(y[i].mean(1) / y[i].std(1, ddof=1) * 52**.5, [.025, .975]).tolist(), "t": alpha(y, teil["pruefung"](etf[sym]).to_numpy())[1]}
        erg[sym] = {"sharpe": sharpe(z), "sharpe_vor": sharpe(p["vor"].to_numpy()), "intervall": np.quantile(bs, [.025, .975]).tolist(), "alpha": a, "t": t, "beta": b,
                    "rendite": float(z.mean() * 52 * fak), "tiefster": float((nav - np.maximum.accumulate(np.r_[0, nav])[1:]).min()), "schlechteste_woche": [str(p["nach"].idxmin().end_time.date()), float(z.min() * fak)], "streng": streng, "wochen": len(z), "im_markt": float(sig[sym].loc[sig[sym]["tag"] >= "2017-01-01", x[1]].mean())}
    s, q, i = erg["spy"], erg["qqq"], erg["iwm"]
    punkte = [s["sharpe"] > 0 and s["intervall"][0] > 0, s["alpha"] > 0 and s["t"] >= 2, q["sharpe"] > 0 and i["sharpe"] > 0]
    urteil = "haelt" if all(punkte) else "teils" if min(s["sharpe"], q["sharpe"], i["sharpe"]) > 0 else "kippt"
    rang = {sym: float(pd.Series([y["spy_suche_nach"] for y in alle]).corr(pd.Series([y[f"{sym}_pruefung_nach"] for y in alle]), method="spearman")) for sym in JAHRE}
    jahre = {}
    for sym in JAHRE:
        u = wo[sym]["straddle", "immer", "vor"]
        e = etf[sym]
        jahre[sym] = [{"von": j, "sharpe": sharpe(m.to_numpy()), "alpha_t": alpha(m.to_numpy(), e[m.index].to_numpy())[1]} for j in range(2008, 2026, 3) if len(m := u[(u.index.year >= j) & (u.index.year < j + 3)]) > 100]
    verlauf = {}
    for sym in JAHRE:
        z = wo[sym][*x, "nach"]
        z = (z * .10 / (teil["suche"](z).std(ddof=1) * 52**.5)).cumsum()
        m = z.groupby(z.index.end_time.to_period("M")).last()
        verlauf[sym] = {"monat": [str(i_) for i_ in m.index], "stand": m.round(3).tolist()}
    kosten = {b: float(1e4 * (wo["spy"][b, "immer", "vor"] - wo["spy"][b, "immer", "nach"]).mean() / (wo["spy"][b, "immer", "vor"].std() + 1e-12)) for b in BAUSTEINE}
    hilft = [[sym, b, y[f"{sym}_pruefung_nach"] > x_[f"{sym}_pruefung_nach"], y[f"{sym}_pruefung_streng"] > x_[f"{sym}_pruefung_streng"]] for sym in JAHRE for b in BAUSTEINE for y, x_ in [(next(q for q in alle if (q["baustein"], q["signal"]) == (b, "kurve")), next(q for q in alle if (q["baustein"], q["signal"]) == (b, "immer")))]]
    iv = {sym: {p: {c: float(m[c].mean()) for c in ("iv30", "iv90", "danach", "kurve", "praemie")} for p, m in (("suche", z[z["tag"] < "2017-01-01"]), ("pruefung", z[z["tag"] >= "2017-01-01"]))} for sym, z in sig.items()}
    kriterien = [{"text": "SPY: Sharpe Ratio nach Kosten, untere Grenze der 95-%-Spanne über null", "wert": s["intervall"][0], "grenze": 0, "erfuellt": punkte[0]},
                 {"text": "SPY: Alpha nach Abzug des Aktienrisikos mit t-Wert ab 2", "wert": s["t"], "grenze": 2, "erfuellt": punkte[1]},
                 {"text": "QQQ und IWM: Sharpe Ratio nach Kosten über null", "wert": min(q["sharpe"], i["sharpe"]), "grenze": 0, "erfuellt": punkte[2]}]
    return {"urteil": urteil, "von": "2017-01-02", "bis": fl["tage"][-1], "kriterien": kriterien, "kennzahlen": {"sieger": {"baustein": x[0], "signal": x[1], "suche": sieger["spy_suche_nach"]}, "ergebnis": erg, "rang": rang, "signal": iv, "kosten": kosten},
            "bild": {"alle": alle, "praemie": jahre, "hilft": hilft, "verlauf": verlauf, "flaeche": fl}}
