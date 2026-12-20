"""Gamma der Optionshändler (GEX) aus echten Optionsketten. Regeln: REGELN.md, Nr. 24 und 25. Nur Hilfe, keine eigene Studie."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from lab.studien.flaeche import QUELLE, Kette

ETFS = {"spy": 2008, "qqq": 2011, "iwm": 2008}
SPALTEN = ["date", "expiration", "strike", "type", "bid", "ask", "open_interest"]


def datei(sym: str, name: str, spalten=None) -> pd.DataFrame:
    if ort := os.environ.get("OPTIONEN_ORT"):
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


def jahr(sym: str, j: int) -> pd.DataFrame:
    """Optionszeilen eines Jahres mit Geld, Brief und offenen Kontrakten."""
    d = datei(sym, f"options_{j}.parquet", SPALTEN)
    d["date"], d["expiration"] = pd.to_datetime(d["date"]), pd.to_datetime(d["expiration"])
    for x in ("bid", "ask", "open_interest"):
        d[x] = d[x].astype(np.float32)
    d["type"] = pd.Categorical(d["type"], ["call", "put"])
    return d


def sitzungen(a: np.ndarray, b: np.ndarray, feiertage: np.ndarray) -> np.ndarray:
    """Handelstage nach dem Schluss von a bis zum Schluss von b."""
    eins = np.timedelta64(1, "D")
    return np.busday_count(np.asarray(a, "datetime64[D]") + eins, np.asarray(b, "datetime64[D]") + eins, holidays=feiertage)


def freie_tage(handelstage: pd.DatetimeIndex) -> np.ndarray:
    alle = pd.bdate_range(handelstage[0], handelstage[-1])
    return alle.difference(handelstage).to_numpy("datetime64[D]")


class Buch:
    """Was die Händler an einem Tag halten. Kontrakte vom Vorabend, Volatilität vom Schluss des Vortags."""

    def __init__(self, netto, x, w, rest, ganz):
        self.netto, self.x, self.w, self.rest, self.ganz = netto, x, w, rest, ganz

    def gex(self, S: float, offen: float) -> float:
        """Dollar je 1 % Bewegung beim Kurs S. offen: Anteil des heutigen Handelstags, der noch kommt (0 = Schluss)."""
        n = self.rest + offen
        m = n > 0
        v = np.sqrt(self.w[m] * n[m] / self.ganz[m])
        d1 = (np.log(S) - self.x[m]) / v + v / 2
        return float(S * np.sum(self.netto[m] * np.exp(-d1 * d1 / 2) / v) / np.sqrt(2 * np.pi))

    def kippunkt(self, S: float, offen: float = 1.0, weite: float = .15) -> float:
        """Nächster Kurs, bei dem GEX das Vorzeichen wechselt. nan, wenn es in der Spanne keinen gibt."""
        g = S * np.exp(np.linspace(-weite, weite, 121))
        y = np.array([self.gex(s, offen) for s in g])
        i = np.flatnonzero(np.sign(y[1:]) != np.sign(y[:-1]))
        if not len(i):
            return np.nan
        z = g[i] + (g[i + 1] - g[i]) * y[i] / (y[i] - y[i + 1])
        return float(z[np.argmin(np.abs(np.log(z / S)))])


def buecher(optionen: pd.DataFrame, kurs: pd.DataFrame, zins: pd.Series):
    """Je Tag (Datum, Buch). kurs: Datum als Index, close und dividend_amount, ohne Lücken."""
    k = Kette(optionen[["date", "expiration", "strike", "type", "bid", "ask"]], kurs, zins)
    frei = freie_tage(kurs.index)
    o = optionen[(optionen["open_interest"] > 0) & optionen["date"].isin(k.tage)]
    t = np.searchsorted(k.tz, o["date"].to_numpy("datetime64[D]").astype(int))
    e = o["expiration"].to_numpy("datetime64[D]").astype(int)
    K = o["strike"].to_numpy(float)
    q = np.where((o["type"] == "call").to_numpy(), 1.0, -1.0) * o["open_interest"].to_numpy(float)
    gut = (e >= k.tz[t]) & (e - k.tz[t] <= 550) & (np.abs(K / k.S[t] - 1) <= .5)
    t, e, K, q = t[gut], e[gut], K[gut], q[gut]
    ordnung = np.lexsort((K, e, t))
    t, e, K, q = t[ordnung], e[ordnung], K[ordnung], q[ordnung]
    grenzen = np.searchsorted(t, np.arange(len(k.tage) + 1))
    for i in range(1, len(k.tage)):
        a, b = grenzen[i], grenzen[i + 1]
        v = i - 1
        if a == b or k.tz[i] - k.tz[v] > 7:
            continue
        verf = [x for x in k.laufzeiten.get(v, []) if k.kurve(v, x) is not None]
        if not verf:
            continue
        ee, start = np.unique(e[a:b], return_index=True)
        ende = np.r_[start[1:], b - a]
        x, w, netto, rest, ganz = [], [], [], [], []
        r = sitzungen(np.full(len(ee), k.tz[i], "datetime64[D]"), ee.astype("datetime64[D]"), frei)
        g = sitzungen(np.full(len(ee), k.tz[v], "datetime64[D]"), ee.astype("datetime64[D]"), frei)
        for j, verfall in enumerate(ee):
            quelle = verfall if k.kurve(v, int(verfall)) is not None else min(verf, key=lambda z: abs(z - verfall))
            Kk, s, F, _, T = k.kurve(v, int(quelle))
            ok = np.isfinite(s)
            z = slice(a + start[j], a + ende[j])
            sig = np.interp(K[z], Kk[ok], s[ok])
            jahre = T if quelle == verfall else max(g[j], 1) / 252
            x.append(np.log(K[z]) - np.log(F / k.S[v]) * (1 if quelle == verfall else 0))
            w.append(sig * sig * jahre)
            netto.append(q[z])
            rest.append(np.full(z.stop - z.start, r[j], float))
            ganz.append(np.full(z.stop - z.start, max(g[j], 1), float))
        yield k.tage[i], Buch(*(np.concatenate(y) for y in (netto, x, w, rest, ganz)))


def alle_buecher(sym: str, von: int, bis: int, kurs: pd.DataFrame, zins: pd.Series):
    """Alle Tage der Jahre von..bis, Jahr für Jahr geladen, damit der Speicher reicht."""
    rest = None
    for j in range(von, bis + 1):
        d = jahr(sym, j)
        ganz = d if rest is None else pd.concat([rest, d], ignore_index=True)
        ab = d["date"].min()
        rest = d[d["date"] > d["date"].max() - pd.Timedelta(days=10)]
        for tag, b in buecher(ganz, kurs[["close", "dividend_amount"]], zins):
            if tag >= ab:
                yield tag, b


def kurse(sym: str) -> pd.DataFrame:
    """Tageskurse aus demselben Datensatz: open, high, low, close, volume, dividend_amount. Bei IWM fehlen dort die Dividenden, sie kommen von Yahoo."""
    from lab.studien.flaeche import dividenden

    u = datei(sym, "underlying_prices.parquet")
    u.index = pd.DatetimeIndex(pd.to_datetime(u["date"]))
    u = u[["open", "high", "low", "close", "volume", "dividend_amount"]].astype(float).sort_index()
    u = u[~u.index.duplicated()]
    if u["dividend_amount"].isna().all():
        u["dividend_amount"] = dividenden(sym).reindex(u.index).fillna(0)
    assert u.loc["2008":].notna().all().all()
    return u
