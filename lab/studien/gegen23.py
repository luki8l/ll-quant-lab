"""Gegenrechnung zu Nr. 23 (Zwangsverkäufe), nur nach REGELN.md geschrieben, ohne den Code der Studie `zwang`.

Lesarten, festgelegt vor der ersten Rechnung mit echten Daten:
- Gekauft wird der Perp. Kosten fallen auf den gehandelten Betrag an, beim Verkauf also auf den dann gültigen Wert.
- Sicherer Zins ist eine Ausgabe: Das Geld im Coin hätte sonst Zinsen gebracht. Wochen ohne Handel sind damit genau null.
- Je Platz 5 % des Anfangskapitals, Wochengewinne werden addiert. Offene Käufe zählen am Wochenende zum Schlusskurs.
- Wochen laufen von Montag bis Sonntag 24 Uhr UTC. Ein Kauf gehört zu dem Zeitraum und Jahr, in dem gekauft wurde.
- Der Umsatzfilter gehört zum Ereignis: Ein Absturz ohne den nötigen Umsatz sperrt den Coin nicht (Gegenlesart läuft mit).
- 30 Tage Umsatz heißt: Der Coin hat mindestens 30 Tage Historie. Fehlende Tage zählen als null (Gegenlesart: ab 7 Tagen).
- Ein Platz wird in der Stunde nach dem Verkauf wieder frei, nicht schon in derselben.
- Vor und in der Absturzstunde muss gehandelt worden sein, sonst ist es eine Datenlücke und kein Absturz.
"""
from __future__ import annotations

import heapq
import io
import re
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from urllib.parse import quote
from xml.etree import ElementTree

import numpy as np
import pandas as pd

LISTE = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix="
DATEI = "https://data.binance.vision/"
PERP, SPOT = "data/futures/um/monthly/klines/", "data/spot/monthly/klines/"
PERP_TAG, FUNDING = "data/futures/um/daily/klines/", "data/futures/um/monthly/fundingRate/"

START, ENDE = pd.Timestamp("2020-01-01"), pd.Timestamp("2026-12-20")  # Raster der Stunden, Ende ausgeschlossen
MONTAG0, PRUEF, SCHLUSS = pd.Timestamp("2020-01-27"), pd.Timestamp("2023-01-02"), pd.Timestamp("2026-12-01")
STUNDE = 3_600_000
K_COIN, K_BTC = .0015, .0006
PLAETZE, SPERRE, MIN_UMSATZ, GROSS = 20, 24, 20e6, 200e6
X, HALTEN = (.05, .10, .15), (4, 24, 72)
VERBINDUNGEN = 24

STABIL = set("USDC BUSD TUSD USDP PAX DAI FDUSD USDD UST USTC USDS USDSB USD1 USDE USDT PYUSD EURI AEUR RLUSD XUSD BFUSD SUSD GUSD FRAX LUSD".split()) - {"USTC"}
WAEHRUNG = set("EUR GBP AUD TRY BRL RUB UAH NGN ZAR IDRT BIDR BKRW BVND PLN RON ARS MXN COP CZK JPY CHF CAD".split())
UMBENANNT = {"LUNA2": "LUNA", "DODOX": "DODO", "RAYSOL": "RAY"}  # Perp heißt anders als der Coin am Spotmarkt


# --- Laden ------------------------------------------------------------------------------------------------------------

_faden = threading.local()


def netz(url: str) -> bytes | None:
    """Inhalt einer Adresse, None wenn es sie nicht gibt. Andere Fehler werden wiederholt."""
    import requests

    if not hasattr(_faden, "s"):
        _faden.s = requests.Session()
    fehler = ""
    for warten in (0, 1, 3, 10, 30):
        time.sleep(warten)
        try:
            r = _faden.s.get(url, timeout=60)
        except requests.RequestException as e:
            fehler = type(e).__name__
            continue
        if r.ok:
            return r.content
        if r.status_code == 404:
            return None
        fehler = f"HTTP {r.status_code}"
    raise RuntimeError(f"{url}: {fehler}")


def liste(prefix: str) -> list[str]:
    """Alle Unterordner und Dateien unter einem Ordner des Archivs, seitenweise."""
    out, marke = [], ""
    while True:
        b = netz(LISTE + quote(prefix, safe="/") + (f"&marker={quote(marke, safe='/')}" if marke else ""))
        w = ElementTree.fromstring(b)
        neu = [e.text for e in w.findall("{*}CommonPrefixes/{*}Prefix")] + [e.text for e in w.findall("{*}Contents/{*}Key")]
        out += neu
        if (w.findtext("{*}IsTruncated") or "").lower() != "true" or not neu:
            return out
        marke = w.findtext("{*}NextMarker") or max(neu)


def tabelle(b: bytes, spalten: list[int]) -> np.ndarray:
    """CSV aus einem Zip, mit oder ohne Kopfzeile."""
    z = zipfile.ZipFile(io.BytesIO(b))
    roh = z.read(z.namelist()[0])
    if not roh.strip():
        return np.empty((0, len(spalten)))
    kopf = not roh.lstrip()[:1].isdigit()
    if kopf and len(roh.strip().splitlines()) < 2:
        return np.empty((0, len(spalten)))
    return pd.read_csv(io.BytesIO(roh), header=None, skiprows=int(kopf), usecols=spalten)[spalten].to_numpy(float)


def stunde(ms: np.ndarray) -> np.ndarray:
    """Zeitstempel in Milli- oder Mikrosekunden als Stunden seit START."""
    ms = np.where(ms > 1e14, ms / 1000, ms)
    return np.rint(ms / STUNDE).astype(np.int64) - int(START.timestamp() * 1000) // STUNDE


def std(t: pd.Timestamp) -> int:
    return int((t - START) / pd.Timedelta(hours=1))


def grundcoin(symbol: str, spot: set[str]) -> str | None:
    """Spot-Coin zu einem Perp gegen USDT, sonst None. Termin-Futures, Stablecoins und Währungen fallen weg."""
    m = re.fullmatch(r"(.+)USDT(_?SETTLED\w*)?", symbol)
    if not m:
        return None
    basis = m[1]
    ohne = re.sub(r"^(1000000|10000|1000|1M)(?=.)", "", basis)
    if {basis, ohne} & (STABIL | WAEHRUNG):
        return None
    return next((b for b in (basis, ohne, UMBENANNT.get(basis, "")) if b in spot), None)


def lade_symbol(s: str) -> dict:
    """Stundenkerzen und Funding eines Perps. Löcher der Monatsdateien kommen aus den Tagesdateien."""
    def kerzen(name: str, pflicht: bool) -> np.ndarray | None:
        b = netz(DATEI + quote(name, safe="/"))
        if b is None and pflicht:
            raise RuntimeError(f"{name} steht in der Liste, fehlt aber")
        return None if b is None else tabelle(b, [0, 2, 3, 4, 5, 7])

    teile = [kerzen(n, True) for n in liste(f"{PERP}{s}/1h/") if n.endswith(".zip")]
    info = {"dateien": len(teile), "tage_ergaenzt": 0, "tage_fehlen": 0, "funding_fehlt": 0, "vwap_daneben": 0}
    if not teile:
        return {"s": s, "leer": True, "info": info}
    n_std = std(ENDE)
    da = np.zeros(n_std + 24 * 40, bool)
    for t in teile:
        h = stunde(t[:, 0])
        da[h[(h >= 0) & (h < len(da))]] = True
    if not da.any():
        return {"s": s, "leer": True, "info": info}
    erste, letzte = int(np.flatnonzero(da)[0]), int(np.flatnonzero(da)[-1])
    monatsende = std((START + pd.Timedelta(hours=letzte)).to_period("M").end_time.ceil("D"))
    bis = n_std if letzte >= std(SCHLUSS) - 24 else min(monatsende, n_std)
    for d in np.unique((np.flatnonzero(~da[erste:bis]) + erste) // 24):
        tag = (START + pd.Timedelta(days=int(d))).strftime("%Y-%m-%d")
        t = kerzen(f"{PERP_TAG}{s}/1h/{s}-1h-{tag}.zip", False)
        info["tage_fehlen" if t is None or not len(t) else "tage_ergaenzt"] += 1
        if t is not None:
            teile.append(t)
    k = np.concatenate(teile)
    h = stunde(k[:, 0])
    k, h = k[(h >= 0) & (h < n_std)], h[(h >= 0) & (h < n_std)]
    h, i = np.unique(h, return_index=True)
    k = k[i]
    hoch, tief, zu, menge, dollar = k[:, 1:].T
    ok = (menge > 0) & (dollar > 0) & (zu > 0)
    schnitt = np.divide(dollar, menge, out=np.full(len(h), np.nan), where=ok)
    info["vwap_daneben"] = int(((schnitt > hoch * 1.0005) | (schnitt < tief * .9995)).sum())
    fund = np.zeros(n_std, np.float32)
    gibt = set()
    for n in liste(f"{FUNDING}{s}/"):
        if n.endswith(".zip"):
            f = tabelle(netz(DATEI + quote(n, safe="/")), [0, 2])
            j = stunde(f[:, 0])
            gut = (j >= 0) & (j < n_std) & np.isfinite(f[:, 1])
            fund[j[gut]] = f[gut, 1]
            gibt.add(n[-11:-4])
    monate = set((START + pd.to_timedelta(h[ok & (h < std(SCHLUSS))], unit="h")).strftime("%Y-%m"))
    info["funding_fehlt"] = len(monate - gibt)
    return {"s": s, "h": h[ok].astype(np.int32), "hoch": hoch[ok], "zu": zu[ok], "schnitt": np.clip(schnitt, tief, hoch)[ok],
            "dollar": dollar[ok], "fund": fund, "info": info}


# --- Ereignisse -------------------------------------------------------------------------------------------------------

def abstuerze(h: np.ndarray, zu: np.ndarray, dollar: np.ndarray, n_std: int) -> pd.DataFrame:
    """Alle Stunden mit mindestens 5 % Minus zum Schluss der Vorstunde, mit den Filtern als Spalten."""
    p, u = np.full(n_std, np.nan), np.zeros(n_std)
    p[h], u[h] = zu, dollar
    r = np.full(n_std, np.nan)
    r[1:] = p[1:] / p[:-1] - 1
    su, sn = np.r_[0, np.cumsum(u)], np.r_[0, np.cumsum(~np.isnan(p))]
    t = np.flatnonzero(r <= -min(X) + 1e-12)
    a = np.maximum(t - 168, 0)
    anzahl = sn[t] - sn[a]
    schnitt = np.where(anzahl >= 24, (su[t] - su[a]) / np.maximum(anzahl, 1), np.inf)
    tage = pd.Series(u.reshape(-1, 24).sum(1))
    erster = int(h[0]) // 24
    tage[:erster] = np.nan
    med30 = tage.rolling(30, min_periods=30).median().shift(1).to_numpy()
    med7 = tage.rolling(30, min_periods=7).median().shift(1).to_numpy()
    return pd.DataFrame({"t": t, "r": r[t], "faktor": u[t] / schnitt, "med": med30[t // 24], "med7": med7[t // 24]})


@dataclass
class Daten:
    namen: list[str]
    zu: np.ndarray       # letzter Schlusskurs, über Lücken fortgeschrieben (Stunden x Perps)
    schnitt: np.ndarray  # Durchschnittspreis der Stunde, leer ohne Handel
    hoch: np.ndarray
    fund: np.ndarray     # aufsummiert: Funding mal Kurs der Vorstunde
    ereignisse: pd.DataFrame
    btc: int
    zins: np.ndarray     # je Tag, pro Jahr
    lebt: np.ndarray
    info: dict


def zusammenbauen(stuecke, zins: np.ndarray, n: int) -> Daten:
    """Alle Perps nebeneinander. stuecke liefert die Ergebnisse von lade_symbol, in beliebiger Reihenfolge."""
    T = std(ENDE)
    zu, schnitt, hoch = (np.full((T, n), np.nan, np.float32, order="F") for _ in range(3))
    fund = np.zeros((T, n), order="F")
    namen, ev, lebt, info, c = [], [], np.zeros(n, bool), {}, 0
    for d in stuecke:
        for k, v in d["info"].items():
            info[k] = info.get(k, 0) + v
        if d.get("leer") or not len(d["h"]):
            continue
        h = d["h"]
        roh = np.full(T, np.nan)
        roh[h] = d["zu"]
        voll = pd.Series(roh).ffill().to_numpy()
        zu[:, c], schnitt[h, c], hoch[h, c] = voll, d["schnitt"], d["hoch"]
        fund[1:, c] = np.cumsum(np.nan_to_num(d["fund"][1:] * voll[:-1]))
        e = abstuerze(h, d["zu"], d["dollar"], T)
        ev.append(e.assign(c=c))
        lebt[c] = h[-1] >= std(SCHLUSS) - 24
        namen.append(d["s"])
        c += 1
        if c % 100 == 0:
            print(f"{c} Perps geladen", flush=True)
    e = pd.concat(ev, ignore_index=True)
    btc = namen.index("BTCUSDT")
    e = e[e.c != btc]
    for i, s in enumerate(namen):  # abgewickelte Kontrakte, die denselben Coin doppelt führen
        haupt = re.sub(r"USDT_?SETTLED\w*$", "USDT", s)
        if haupt != s and haupt in namen:
            doppelt = (e.c == i) & np.isfinite(schnitt[e.t, namen.index(haupt)])
            info["doppelte_ereignisse"] = info.get("doppelte_ereignisse", 0) + int(doppelt.sum())
            e = e[~doppelt]
    e = e.sort_values(["t", "r", "c"], ignore_index=True)
    return Daten(namen, zu[:, :c], schnitt[:, :c], hoch[:, :c], fund[:, :c], e, btc, zins, lebt[:c], info)


def zins_je_tag() -> np.ndarray:
    """Dreimonatige US-Staatspapiere, je Kalendertag der letzte vorher bekannte Stand."""
    from .werkzeug import yahoo

    z = yahoo("^IRX", False)["Close"] / 100
    tage = pd.date_range(START, ENDE - pd.Timedelta(days=1))
    return z.reindex(z.index.union(tage)).ffill().shift(1).reindex(tage).ffill().bfill().to_numpy()


def laden() -> Daten:
    zins = zins_je_tag()  # zuerst, damit ein Ausfall nichts kostet
    spot = {m[1] for p in liste(SPOT) if (m := re.fullmatch(r"(.+)USDT", p.rstrip("/").split("/")[-1]))}
    alle = [p.rstrip("/").split("/")[-1] for p in liste(PERP)]
    symbole = [s for s in alle if grundcoin(s, spot)]
    ohne = [s for s in alle if s.endswith("USDT") and s not in symbole]
    print(f"{len(alle)} Perps im Archiv, {len(symbole)} mit Spot-Paar. Ohne: {' '.join(ohne)}", flush=True)
    print("Dabei:", " ".join(symbole), flush=True)
    with ThreadPoolExecutor(VERBINDUNGEN) as pool:
        auftraege = [pool.submit(lade_symbol, s) for s in symbole]

        def fertige():
            for a in as_completed(auftraege):
                d = a.result()
                a._result = None  # Speicher freigeben
                yield d

        d = zusammenbauen(fertige(), zins, len(symbole))
    d.info["perps_im_archiv"] = len(alle)
    return d


# --- Handeln ----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Variante:
    x: float
    umsatz: bool
    h: int
    btc: bool

    @property
    def name(self) -> str:
        return f"x{round(self.x * 100)}_{'umsatz5' if self.umsatz else 'alle'}_h{self.h}_{'btc' if self.btc else 'ohne'}"


VARIANTEN = [Variante(x, u, h, b) for x in X for u in (False, True) for h in HALTEN for b in (False, True)]


def auswaehlen(d: Daten, v: Variante, plaetze: int = PLAETZE, verzug: int = 1, sperre_preis: bool = False, gleich_frei: bool = False, jung: bool = False) -> pd.DataFrame:
    """Welche Abstürze werden gekauft? Gibt Ereignisstunde t, Coin c, Kaufstunde e und Verkaufsstunde x zurück."""
    e = d.ereignisse
    stark = (e.faktor >= 5).to_numpy() if v.umsatz else np.ones(len(e), bool)
    an = (e.r <= -v.x + 1e-12).to_numpy() & ((e.med7 if jung else e.med) >= MIN_UMSATZ).to_numpy()
    if not sperre_preis:
        an &= stark
    ts, cs, rs, st = e.t.to_numpy()[an], e.c.to_numpy()[an], e.r.to_numpy()[an], stark[an]
    T, frei_ab, offen, out = len(d.zu), {}, [], []
    for t, c, r, s in zip(ts.tolist(), cs.tolist(), rs.tolist(), st.tolist()):  # je Stunde größter Absturz zuerst
        if t < frei_ab.get(c, 0):
            continue
        frei_ab[c] = t + SPERRE
        kauf, verkauf = t + verzug, t + verzug + v.h
        while offen and (offen[0] < kauf or (gleich_frei and offen[0] == kauf)):
            heapq.heappop(offen)
        if not s or verkauf >= T or len(offen) >= plaetze or not np.isfinite(d.schnitt[kauf, c]):
            continue
        heapq.heappush(offen, verkauf)
        frei_ab[c] = max(t + SPERRE, verkauf)
        out.append((t, c, kauf, verkauf, r))
    return pd.DataFrame(out, columns=["t", "c", "e", "x", "r"]).astype({"t": int, "c": int, "e": int, "x": int, "r": float})


def preis(d: Daten, c, h) -> np.ndarray:
    """Durchschnitt der Stunde, ohne Handel der letzte Schlusskurs."""
    p = d.schnitt[h, c].astype(float)
    return np.where(np.isfinite(p), p, d.zu[h, c])


def gewinn(d: Daten, k: pd.DataFrame, btc: bool, kosten: float = 1, kaufpreis: str = "schnitt", bis: np.ndarray | None = None) -> np.ndarray:
    """Gewinn je gekauftem Dollar nach allen Kosten. bis: Zwischenstand zum Schluss dieser Stunde, noch ohne Verkauf."""
    c, e, x, B = k.c.to_numpy(), k.e.to_numpy(), k.x.to_numpy(), d.btc
    offen = np.zeros(len(k), bool) if bis is None else bis < x
    ende = x if bis is None else np.minimum(bis, x)
    p0 = {"schnitt": lambda: preis(d, c, e), "hoch": lambda: d.hoch[e, c].astype(float), "absturz": lambda: d.zu[k.t.to_numpy(), c].astype(float)}[kaufpreis]()
    w = np.where(offen, d.zu[ende, c], preis(d, c, ende)) / p0
    g = w - 1 - kosten * K_COIN * (1 + np.where(offen, 0, w)) - (d.fund[ende, c] - d.fund[e, c]) / p0
    g = g - d.zins[e // 24] * (ende - e + offen) / 8760
    if btc:
        b0 = preis(d, B, e)
        wb = np.where(offen, d.zu[ende, B], preis(d, B, ende)) / b0
        g = g - (wb - 1) - kosten * K_BTC * (1 + np.where(offen, 0, wb)) + (d.fund[ende, B] - d.fund[e, B]) / b0
    return g


# --- Messen -----------------------------------------------------------------------------------------------------------

def grenzen() -> np.ndarray:
    """Letzte Stunde jeder Woche. Der 30.11.2026 ist ein Montag und wird als eigener letzter Tag gezählt."""
    wochen = np.arange(std(MONTAG0) + 167, std(ENDE), 168)
    return np.unique(np.r_[wochen, std(SCHLUSS) - 1, std(ENDE) - 1])


def wochengewinne(d: Daten, k: pd.DataFrame, anteil: float, g: np.ndarray, **wie) -> np.ndarray:
    """Gewinn je Woche in Anteilen des Kapitals, offene Käufe am Wochenende zum Schlusskurs."""
    G = grenzen()
    out, vorher = np.zeros(len(G)), np.zeros(len(k))
    w0, w1 = np.searchsorted(G, k.e.to_numpy()), np.searchsorted(G, k.x.to_numpy())
    for s in range(int((w1 - w0).max(initial=0)) + 1):
        w = w0 + s
        lauf = w <= w1
        stand = np.where(w >= w1, g, 0.0)
        mitten = w < w1
        if mitten.any():
            stand[mitten] = gewinn(d, k[mitten], bis=G[w[mitten]], **wie)
        np.add.at(out, w[lauf], anteil * (stand - vorher)[lauf])
        vorher = np.where(lauf, stand, vorher)
    return out


def btc_wochen(d: Daten) -> np.ndarray:
    G, p = grenzen(), d.zu[:, d.btc].astype(float)
    vor = np.r_[std(MONTAG0) - 1, G[:-1]]
    r = p[G] / p[vor] - 1 - d.zins[(vor + 1) // 24] * (G - vor) / 8760
    d.info["btc_wochen_ohne_kurs"] = int(np.isnan(r).sum())
    return np.nan_to_num(r)


def alpha(y: np.ndarray, m: np.ndarray, lags: int = 8) -> tuple[float, float, float]:
    """Konstante, ihr t-Wert nach Newey-West und das Beta."""
    A = np.c_[np.ones(len(y)), m]
    b = np.linalg.lstsq(A, y, rcond=None)[0]
    z = A * (y - A @ b)[:, None]
    S = z.T @ z
    for j in range(1, lags + 1):
        q = z[j:].T @ z[:-j]
        S += (1 - j / (lags + 1)) * (q + q.T)
    inv = np.linalg.inv(A.T @ A)
    se = float(np.sqrt(max((inv @ S @ inv)[0, 0], 0)))
    return float(b[0]), float(b[0] / se) if se > 0 else float("nan"), float(b[1])


def sharpe(y: np.ndarray) -> float:
    s = y.std(ddof=1)
    return float(y.mean() / s * 52**.5) if s > 0 else float("nan")


def ohne_beste(g: np.ndarray, anteil: float = .01) -> float:
    """Mittlerer Gewinn ohne das beste Hundertstel, aufgerundet."""
    n = int(np.ceil(len(g) * anteil))
    return float(np.sort(g)[:-n].mean()) if len(g) > n else float("nan")


def messen(d: Daten, k: pd.DataFrame, btc: bool, plaetze: int = PLAETZE, weg: np.ndarray | None = None, **wie) -> dict:
    """Such- und Prüfzeit eines Satzes von Käufen. weg: Käufe, die nachträglich gestrichen werden."""
    if weg is not None:
        k = k[~weg]
    g = gewinn(d, k, btc, **wie)
    y, m, G = wochengewinne(d, k, 1 / plaetze, g, btc=btc, **wie), btc_wochen(d), grenzen()
    suche, pruef = G < std(PRUEF), (G >= std(PRUEF)) & (G < std(SCHLUSS))
    e = k.e.to_numpy()
    gs, gp = g[e < std(PRUEF)], g[(e >= std(PRUEF)) & (e < std(SCHLUSS))]
    jahr = (START + pd.to_timedelta(e, unit="h")).year.to_numpy()
    a, t, b = alpha(y[pruef], m[pruef])
    mittel = lambda v: float(v.mean()) if len(v) else float("nan")
    jahre = {str(j): {"kaeufe": int(q.sum()), "mittel": mittel(g[q]), "summe": float(g[q].sum() / plaetze)}
             for j in range(2020, 2027) if (q := (jahr == j) & (e < std(SCHLUSS))) is not None}
    tag = k.t.to_numpy()[(e >= std(PRUEF)) & (e < std(SCHLUSS))] // 24
    haufen = pd.Series(gp - mittel(gp)).groupby(tag).sum().to_numpy() if len(gp) else np.array([np.nan])
    return {"suche": {"kaeufe": len(gs), "mittel": mittel(gs), "sharpe": sharpe(y[suche]), "t": alpha(y[suche], m[suche])[1]},
            "pruefung": {"kaeufe": len(gp), "mittel": mittel(gp), "median": float(np.median(gp)) if len(gp) else float("nan"), "treffer": mittel(gp > 0),
                         "sharpe": sharpe(y[pruef]), "alpha_jahr": a * 52, "t": t, "beta": b, "ohne_beste_1pct": ohne_beste(gp),
                         "summe": float(y[pruef].sum()), "t_tage": mittel(gp) / (float(np.sqrt((haufen**2).sum())) / max(len(gp), 1)) if len(gp) > 1 else float("nan"),
                         "absturztage": int(len(np.unique(tag))), "schlechteste_woche": float(y[pruef].min())},
            "jahre": jahre, "_g": g, "_k": k, "_y": y}


def urteil(m: dict) -> tuple[str, list[bool]]:
    p = m["pruefung"]
    k = [p["alpha_jahr"] > 0 and p["t"] >= 3, all(m["jahre"][j]["summe"] > 0 for j in ("2023", "2024", "2025", "2026")), p["ohne_beste_1pct"] > 0]
    return ("haelt" if all(k) else "teils" if p["mittel"] > 0 and p["t"] >= 2 else "kippt"), k


def kurz(m: dict) -> dict:
    p = m["pruefung"]
    return {"urteil": urteil(m)[0], "erfuellt": urteil(m)[1], "kaeufe": p["kaeufe"], "mittel": p["mittel"], "t": p["t"], "sharpe": p["sharpe"], "ohne_beste_1pct": p["ohne_beste_1pct"],
            "jahre": {j: m["jahre"][j]["mittel"] for j in ("2023", "2024", "2025", "2026")}}


def suchen(d: Daten, **wie) -> tuple[Variante, dict[str, dict]]:
    """Alle 36 Varianten, Sieger nach der Sharpe Ratio der Suchzeit mit mindestens 100 Käufen."""
    alle = {}
    for v in VARIANTEN:
        if not v.btc:
            k = auswaehlen(d, v, **wie)
        alle[v.name] = messen(d, k, v.btc)
    wert = lambda v: s["sharpe"] if (s := alle[v.name]["suche"])["kaeufe"] >= 100 and np.isfinite(s["sharpe"]) else -np.inf
    return max(VARIANTEN, key=wert), alle


def zufallskauf(d: Daten, k: pd.DataFrame, btc: bool, zuege: int = 200) -> np.ndarray:
    """Mittlerer Gewinn, wenn dieselben Coins im selben Monat zu zufälligen Stunden gekauft werden, je Ziehung."""
    rng, summe = np.random.default_rng(23), np.zeros(zuege)
    for c, h, e in zip(k.c, k.x - k.e, k.e):
        m = (START + pd.Timedelta(hours=int(e))).to_period("M")
        a, b = std(m.start_time), min(std((m + 1).start_time), len(d.zu) - int(h))
        gut = np.flatnonzero(np.isfinite(d.schnitt[a:b, c])) + a
        z = rng.choice(gut, zuege)
        summe += gewinn(d, pd.DataFrame({"t": z, "c": c, "e": z, "x": z + h}), btc)
    return summe / max(len(k), 1)


# --- Alles ------------------------------------------------------------------------------------------------------------

def auswerten(d: Daten) -> dict:
    sieger, alle = suchen(d)
    m = alle[sieger.name]
    u, erf = urteil(m)
    print(f"Sieger {sieger.name}: {u}", flush=True)
    p, k, g = m["pruefung"], m["_k"], m["_g"]
    e, t = k.e.to_numpy(), k.t.to_numpy()
    drin = (e >= std(PRUEF)) & (e < std(SCHLUSS))
    tag = (START + pd.to_timedelta(t // 24, unit="D")).strftime("%Y-%m-%d").to_numpy()
    je_tag = pd.Series(g[drin] / PLAETZE).groupby(tag[drin]).agg(["sum", "count"]).sort_values("sum", ascending=False)
    beste = je_tag.index[:5].tolist()  # Tag des Absturzes, nicht des Verkaufs
    zeige = lambda i: {"perp": d.namen[k.c.iloc[i]], "kauf": str(START + pd.Timedelta(hours=int(e[i])))[:16], "absturz": float(k.r.iloc[i]), "gewinn": float(g[i])}
    ordnung = [i for i in np.argsort(g) if drin[i]]
    luecke = np.array([not np.isfinite(d.schnitt[a:b + 1, c]).all() for a, b, c in zip(e, k.x, k.c)], bool)

    def anders(**wie) -> dict:
        """Sieger mit anderen Handelsregeln."""
        mess = {n: wie.pop(n) for n in ("kosten", "kaufpreis") if n in wie}
        return kurz(messen(d, auswaehlen(d, sieger, **wie), sieger.btc, wie.get("plaetze", PLAETZE), **mess))

    lesarten = {}
    for n, wie in {"sperre_auch_ohne_umsatz": {"sperre_preis": True}, "platz_sofort_frei": {"gleich_frei": True}, "ab_7_tagen_historie": {"jung": True}}.items():
        s2, a2 = suchen(d, **wie)
        lesarten[n] = {"sieger": s2.name} | kurz(a2[s2.name])
    zufall = zufallskauf(d, k[drin], sieger.btc)
    frisch = (e >= std(SCHLUSS))
    ohne_grenze = auswaehlen(d, sieger, plaetze=10**9)
    go = gewinn(d, ohne_grenze, sieger.btc)[(ohne_grenze.e >= std(PRUEF)) & (ohne_grenze.e < std(SCHLUSS))]
    weg = {"ohne_10_10_2025": tag == "2025-10-10", "ohne_10_und_11_10_2025": np.isin(tag, ["2025-10-10", "2025-10-11"]), "ohne_bester_tag": np.isin(tag, beste[:1]),
           "ohne_fuenf_beste_tage": np.isin(tag, beste), "ohne_fuenf_beste_und_schlechteste": np.isin(tag, beste + je_tag.index[-5:].tolist())}
    rang = lambda a: pd.Series(a).rank().to_numpy()
    gut = [v.name for v in VARIANTEN if alle[v.name]["suche"]["kaeufe"] >= 100]
    korr = float(np.corrcoef(rang([alle[n]["suche"]["sharpe"] for n in gut]), rang([alle[n]["pruefung"]["sharpe"] for n in gut]))[0, 1]) if len(gut) > 2 else float("nan")
    beginn = np.sort(e[drin])
    info = d.info
    return {
        "urteil": u, "von": "2023-01-02", "bis": "2026-11-30", "sieger": sieger.name,
        "kriterien": [
            {"text": "Alpha gegen Bitcoin nach Kosten, t-Wert", "wert": p["t"], "grenze": 3, "erfuellt": erf[0]},
            {"text": "Schlechtestes der vier Jahre, Gewinn in Anteilen des Kapitals", "wert": min(m["jahre"][j]["summe"] for j in ("2023", "2024", "2025", "2026")), "grenze": 0, "erfuellt": erf[1]},
            {"text": "Mittlerer Gewinn je Kauf ohne das beste Hundertstel", "wert": p["ohne_beste_1pct"], "grenze": 0, "erfuellt": erf[2]}],
        "kennzahlen": {
            "suche": m["suche"], "pruefung": p, "jahre": m["jahre"],
            "rangkorrelation": korr, "varianten_t_ab_2": sum(alle[v.name]["pruefung"]["t"] >= 2 for v in VARIANTEN), "varianten_t_ab_3": sum(alle[v.name]["pruefung"]["t"] >= 3 for v in VARIANTEN),
            "einzelne_tage": {"beste": {n: {"gewinn": float(je_tag["sum"][n]), "kaeufe": int(je_tag["count"][n])} for n in beste}, "anteil_fuenf_beste": float(je_tag["sum"].iloc[:5].sum() / je_tag["sum"].sum()) if len(je_tag) else None,
                              "anteil_10_10_2025": float(je_tag["sum"].get("2025-10-10", 0) / je_tag["sum"].sum()) if len(je_tag) else None}
            | {n: kurz(messen(d, k, sieger.btc, weg=w)) for n, w in weg.items()},
            "kaufpreis": {"schluss_der_absturzstunde": anders(kaufpreis="absturz"), "durchschnitt": kurz(m), "hoch": anders(kaufpreis="hoch")},
            "plaetze_10": anders(plaetze=10), "eine_stunde_spaeter": anders(verzug=2), "doppelte_kosten": anders(kosten=2), "lesarten": lesarten,
            "ohne_platzgrenze": {"kaeufe": len(go), "mittel": float(go.mean()) if len(go) else None},
            "zufallsstunden": {"mittel": float(zufall.mean()), "p95": float(np.quantile(zufall, .95))},
            "nur_lebende": float(g[drin & d.lebt[k.c.to_numpy()]].mean()) if (drin & d.lebt[k.c.to_numpy()]).any() else None,
            "dezember_2026": {"kaeufe": int(frisch.sum()), "mittel": float(g[frisch].mean()) if frisch.any() else None},
            "schlechteste": [zeige(i) for i in ordnung[:8]], "beste": [zeige(i) for i in ordnung[::-1][:8]],
            "mit_luecke_beim_halten": {"kaeufe": int((luecke & drin).sum()), "mittel": float(g[luecke & drin].mean()) if (luecke & drin).any() else None},
            "plaetze_im_schnitt": float((k.x - k.e)[drin].sum() / (std(SCHLUSS) - std(PRUEF))), "erster_kauf": str(START + pd.Timedelta(hours=int(beginn[0])))[:16] if len(beginn) else None},
        "bild": {"varianten": {v.name: {"suche": alle[v.name]["suche"], "pruefung": {q: alle[v.name]["pruefung"][q] for q in ("kaeufe", "mittel", "sharpe", "t")}, "urteil": urteil(alle[v.name])[0]} for v in VARIANTEN}},
        "daten": info | {"perps": len(d.namen), "lebend": int(d.lebt.sum()), "abstuerze": len(d.ereignisse), "zugelassene_abstuerze": int((d.ereignisse.med >= MIN_UMSATZ).sum())},
        "hinweise": ["Funding für Dezember 2026 gibt es im Archiv noch nicht, dort steht null.",
                     f"{info.get('tage_ergaenzt', 0)} fehlende Coin-Tage kamen aus den Tagesdateien, {info.get('tage_fehlen', 0)} gibt es auch dort nicht (meist Ende des Handels).",
                     f"In {info.get('funding_fehlt', 0)} Coin-Monaten fehlt die Funding-Datei."]}


def rechnen() -> dict:
    return auswerten(laden())
