"""Gegenrechnung zu Studie 22 (Carry), nur nach REGELN.md geschrieben. Coin kaufen, gleich viel Perp verkaufen, Funding kassieren."""
from __future__ import annotations

import io
import re
import threading
import time
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from urllib.parse import quote

import numpy as np
import pandas as pd

from .werkzeug import ORT, bloecke, geldmarkt

LISTE = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
DATEI = "https://data.binance.vision/"
TAEGLICH = {"P": "data/futures/um/daily/klines/", "S": "data/spot/daily/klines/"}  # nur für die Probe „Löcher gefüllt“
PERP, SPOT, FUND = "data/futures/um/monthly/klines/", "data/spot/monthly/klines/", "data/futures/um/monthly/fundingRate/"
TAGE = pd.date_range("2020-01-01", "2026-11-30", freq="D")
START, SUCHE_BIS, TEST_AB, NEU_AB = (pd.Timestamp(x) for x in ("2020-07-01", "2022-12-31", "2023-01-02", "2025-01-01"))
JAHR = 365.25 / 7  # Wochen pro Jahr
# Alles, was an einer Währung hängt. USTC bleibt drin (hängt seit 2022 an nichts mehr), PAXG und XAUT auch (Gold ist hier keine Währung).
RAUS = set("USDC BUSD TUSD FDUSD USDP PAX DAI UST SUSD USDS USDSB USDE USD1 XUSD BFUSD RLUSD PYUSD USDD GUSD FRAX LUSD VAI USDT EURI AEUR EURT "
           "EUR GBP AUD JPY TRY BRL RUB UAH NGN ZAR CHF CAD MXN ARS COP CZK PLN RON IDRT BIDR BVND BKRW".split())


# --- Laden ------------------------------------------------------------------------------------------------------------

_lokal = threading.local()


def abruf(url: str, params: dict | None = None) -> bytes | None:
    """Inhalt der Adresse, None bei 404. Jeder Faden hat seine eigene Verbindung."""
    import requests

    if not hasattr(_lokal, "s"):
        _lokal.s = requests.Session()
    letzter = ""
    for warten in (0, 1, 3, 8, 20, 45):
        time.sleep(warten)
        try:
            r = _lokal.s.get(url, params=params, timeout=60)
        except requests.RequestException as e:
            letzter = type(e).__name__
            continue
        if r.status_code == 404:
            return None
        if r.ok:
            return r.content
        letzter = f"HTTP {r.status_code}"
    raise RuntimeError(f"{url}: {letzter}")


def liste(prefix: str) -> tuple[list[str], list[str]]:
    """Unterordner und Dateien unter prefix, blättert weiter, bis nichts mehr kommt."""
    ordner, dateien, marke = [], [], ""
    while True:
        x = (abruf(LISTE, {"prefix": prefix, "delimiter": "/", "marker": marke}) or b"").decode("utf-8")
        o = re.findall(r"<CommonPrefixes>\s*<Prefix>([^<]+)</Prefix>", x)
        d = re.findall(r"<Key>([^<]+)</Key>", x)
        ordner, dateien = ordner + o, dateien + d
        if "<IsTruncated>true</IsTruncated>" not in x or not (o or d):
            return ordner, dateien
        n = re.search(r"<NextMarker>([^<]+)</NextMarker>", x)
        marke = n.group(1) if n else max(o + d)


def zuordnung(perps: list[str], spots: set[str]) -> dict[str, tuple[str, int]]:
    """Perp -> (Spot-Paar, Stück je Perp). Gibt es das Spot-Paar unter demselben Namen, gilt es mit Faktor 1 (zum Beispiel 1000SATS)."""
    out = {}
    for p in perps:
        m = re.fullmatch(r"(.+)USDT(?:_?SETTLED\d*)?", p)  # Lieferkontrakte wie BTCUSDT_210326 fallen hier raus
        if not m or m[1] in RAUS:
            continue
        for vorn, f in (("", 1), ("1000000", 10**6), ("1M", 10**6), ("1000", 1000)):
            coin = m[1][len(vorn):]
            if m[1].startswith(vorn) and coin and coin not in RAUS and coin + "USDT" in spots:
                out[p] = (coin + "USDT", f)
                break
    return out


def _zeilen(roh: bytes) -> list[list[str]]:
    z = zipfile.ZipFile(io.BytesIO(roh))
    return [a.split(",") for a in z.read(z.namelist()[0]).decode("utf-8").splitlines() if a]


def _tag(ms: float) -> int:
    return int(ms // (86_400_000_000 if ms > 1e14 else 86_400_000))


def kerzen(roh: bytes) -> list[tuple]:
    """(Tag seit 1970, Hoch, Schluss, Umsatz in Dollar)."""
    return [(_tag(float(a[0])), float(a[2]), float(a[4]), float(a[7])) for a in _zeilen(roh) if a[0][:1].isdigit()]


def zahlungen(roh: bytes) -> list[tuple]:
    """(Minute seit 1970, Satz). Auf die volle Minute gerundet, weil die Zeitstempel um Millisekunden wackeln."""
    z = _zeilen(roh)
    k = z[0].index("last_funding_rate") if "last_funding_rate" in z[0] else 2
    return [(round(float(a[0]) / (1000 if float(a[0]) > 1e14 else 1) / 60_000), float(a[k])) for a in z if a[0][:1].isdigit()]


def monate(wurzel: str, sym: str, art: str) -> list[tuple[str, str]]:
    """Vorhandene Monatsdateien eines Paares im Zeitraum: (Monat, Schlüssel)."""
    tief = "1d/" if art == "1d" else ""
    out = []
    for k in liste(f"{wurzel}{sym}/{tief}")[1]:
        m = re.search(rf"-{art}-(\d{{4}}-\d{{2}})\.zip$", k)
        if m and "2020-01" <= m[1] <= "2026-11":
            out.append((m[1], k))
    return sorted(out)


def laden_paare(wurzel: str, paare: dict[str, str], art: str, pool: ThreadPoolExecutor) -> tuple[pd.DataFrame, dict]:
    """Alle Monatsdateien der Paare als lange Tabelle. paare: Symbol -> erster nötiger Monat. Dazu fehlende Monate mitten in der Reihe."""
    namen = list(paare)
    da = dict(zip(namen, pool.map(lambda s: [x for x in monate(wurzel, s, art) if x[0] >= paare[s]], namen)))
    auftrag = [(s, k) for s in namen for _, k in da[s]]
    lesen = zahlungen if art == "fundingRate" else kerzen
    roh = list(pool.map(lambda a: (a[0], a[1], (lambda b: None if b is None else lesen(b))(abruf(DATEI + quote(a[1])))), auftrag))
    zeilen = [(s, *z) for s, _, teil in roh if teil for z in teil]
    luecken = {s: n for s in namen if da[s] and (n := len(pd.period_range(da[s][0][0], da[s][-1][0], freq="M")) - len(da[s]))}
    print(f"{wurzel}: {len(namen)} Paare, {len(auftrag)} Dateien, {sum(t is None for *_, t in roh)} nicht gefunden, Lücken {luecken}", flush=True)
    return pd.DataFrame(zeilen, columns=["sym", "minute", "satz"] if art == "fundingRate" else ["sym", "tag", "hoch", "schluss", "umsatz"]), {"paare": len(namen), "dateien": len(auftrag), "luecken": luecken}


def breit(d: pd.DataFrame, spalte: str, namen: list[str]) -> pd.DataFrame:
    x = d.drop_duplicates(["sym", "tag"], keep="last").pivot(index="tag", columns="sym", values=spalte)
    x.index = pd.to_datetime(x.index, unit="D")
    return x.reindex(index=TAGE, columns=namen).astype(float)


def laden() -> dict:
    """Tafeln Tag x Perp. Kurse gelten immer für ein einzelnes Stück des Coins."""
    dateien = {k: ORT / f"gegen22_{k}.parquet" for k in ("perp", "spot", "fund", "karte")}
    if not all(p.exists() for p in dateien.values()):
        ORT.mkdir(parents=True, exist_ok=True)
        name = lambda o: o.rstrip("/").rsplit("/", 1)[1]
        perps, spots = [name(o) for o in liste(PERP)[0]], {name(o) for o in liste(SPOT)[0]}
        karte = zuordnung(perps, spots)
        print(f"{len(perps)} Perps, {len(spots)} Spot-Paare, {len(karte)} Perps mit Spot-Paar; abgewickelt: {[p for p in perps if 'SETTLED' in p]}", flush=True)
        with ThreadPoolExecutor(24) as pool:
            perp, _ = laden_paare(PERP, {p: "2020-01" for p in karte}, "1d", pool)
            u = breit(perp, "umsatz", list(karte)).fillna(0).rolling(30).median().max()
            gross = [p for p in karte if u[p] >= 20e6]
            erster = {p: str(pd.to_datetime(t, unit="D"))[:7] for p, t in perp.groupby("sym")["tag"].min().items()}
            ab = {}
            for p in gross:
                ab[karte[p][0]] = min(erster[p], ab.get(karte[p][0], "9999"))
            spot, _ = laden_paare(SPOT, ab, "1d", pool)
            fund, _ = laden_paare(FUND, {p: erster[p] for p in gross}, "fundingRate", pool)
        perp[perp["sym"].isin(gross)].to_parquet(dateien["perp"])
        spot.to_parquet(dateien["spot"])
        fund.to_parquet(dateien["fund"])
        pd.DataFrame([(p, karte[p][0], karte[p][1]) for p in gross], columns=["perp", "spot", "stueck"]).to_parquet(dateien["karte"])
    t = {k: pd.read_parquet(p) for k, p in dateien.items()}
    return tafeln(t["perp"], t["spot"], t["fund"], t["karte"])


def tafeln(perp: pd.DataFrame, spot: pd.DataFrame, fund: pd.DataFrame, karte: pd.DataFrame) -> dict:
    namen, stueck = list(karte["perp"]), karte["stueck"].to_numpy(float)
    P, H, UP = (breit(perp, s, namen) for s in ("schluss", "hoch", "umsatz"))
    S, US = (breit(spot, s, list(dict.fromkeys(karte["spot"])))[list(karte["spot"])].set_axis(namen, axis=1) for s in ("schluss", "umsatz"))
    f = fund.drop_duplicates(["sym", "minute"], keep="last").assign(tag=lambda d: d["minute"] // 1440).groupby(["tag", "sym"], as_index=False)["satz"].sum()
    F = breit(f, "satz", namen)
    gilt = (UP > 0) & (US > 0) & P.gt(0) & S.gt(0)  # Nach dem Ende laufen manche Kerzen ohne Umsatz weiter, das ist kein Kurs mehr
    return {"P": P / stueck, "H": H / stueck, "S": S, "F": F, "UP": UP, "US": US, "gilt": gilt, "spot": pd.Series(list(karte["spot"]), namen), "stueck": pd.Series(stueck, namen)}


# --- Auswahl und Simulation -------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Variante:
    name: str
    n: int
    tage: int = 30
    schwelle: float | None = None
    korb: bool = True
    schalter: str = "einzeln"  # btceth über einer Schwelle: jeder Coin für sich, beide gemeinsam nach dem Mittel, oder jeder gegen das Eineinhalbfache des Zinses


VARIANTEN = [Variante("btceth immer", 2, korb=False), Variante("btceth ueber 5", 2, 30, .05, False)] + \
            [Variante(f"korb L{l} N{n} ab{s}", n, l, s / 100) for l in (7, 30) for n in (5, 10, 20) for s in (10, 20)]


@dataclass(frozen=True)
class Annahmen:
    spot: float = 15e-4
    perp: float = 10e-4
    verzug: int = 1
    sicherheit: float = .5
    sicherheit_zins: bool = False  # Zins auch auf die hinterlegte Sicherheit
    pfand: bool = False  # Coin ist das Pfand: ein Paar bindet 1 Dollar, keine Zwangsschließung und kein Zurückstellen
    gleichstand: str = "umsatz"  # wer vorn steht, wenn das Funding genau gleich ist


def vorbereiten(t: dict) -> dict:
    """Zulassung und Signale, jeweils nur mit Daten bis zum Schluss des Tages. Alles als Matrizen."""
    up30, us30 = (t[k].fillna(0).rolling(30).median() for k in ("UP", "US"))
    abstand = (t["P"] / t["S"] - 1).abs()
    zu = t["gilt"] & (t["gilt"].cumsum() >= 60) & (up30 >= 20e6) & (us30 >= 5e6)
    weit = zu & (abstand > .20)
    zu &= abstand <= .20
    for s in t["spot"][t["spot"].duplicated(keep=False)].unique():  # ein Coin, zwei Kontrakte: nur der größere zählt
        c = list(t["spot"].index[t["spot"] == s])
        zu[c] &= up30[c].eq(up30[c].max(axis=1), axis=0)
    out = {k: t[k].to_numpy(float) for k in ("P", "H", "S")}
    out |= {"F": np.nan_to_num(t["F"].to_numpy(float)), "gilt": t["gilt"].to_numpy(bool), "zu": zu.to_numpy(bool), "up30": np.nan_to_num(up30.to_numpy()), "namen": list(t["P"].columns), "idx": t["P"].index}
    out["sig"] = {l: np.round(t["F"].fillna(0).rolling(l).sum().to_numpy() / l * 365, 9) for l in (7, 30)}
    out |= {"weit": weit, "abc": np.argsort(np.argsort(out["namen"]))}
    return out


def wahl(m: dict, v: Variante, d: int, drin: set[int], an: Annahmen) -> list[int]:
    """Zielcoins nach der Entscheidung am Tag d. Wer drin ist, behält seinen Platz, solange er darf. Neue füllen nur freie Plätze, die höchsten zuerst."""
    if not v.korb:
        be = [m["namen"].index(c) for c in ("BTCUSDT", "ETHUSDT")]
        s = {i: m["sig"][30][d, i] for i in be}
        if v.schalter == "gemeinsam":
            s = dict.fromkeys(be, sum(s.values()) / 2)
        grenze = None if v.schwelle is None else max(v.schwelle, 1.5 * m["zins"][d]) if v.schalter == "huerde" else v.schwelle
        return [i for i in be if m["gilt"][d, i] and (grenze is None or s[i] > grenze)]
    s = m["sig"][v.tage][d]
    k = np.flatnonzero(m["zu"][d] & np.isfinite(s))
    zweit = -m["up30"][d, k] if an.gleichstand == "umsatz" else m["abc"][k]
    k = k[np.lexsort((zweit, -s[k]))]
    bleibt = [int(i) for i in k[: 2 * v.n] if i in drin and s[i] > .05]
    neu = [int(i) for i in k[: v.n] if i not in drin and s[i] > v.schwelle]
    return bleibt + neu[: v.n - len(bleibt)]


def simulieren(m: dict, v: Variante, zins: np.ndarray, an: Annahmen = Annahmen(), ab: pd.Timestamp = START) -> dict:
    """Tagesweise ab dem ersten Tag, Startkapital 1. Gibt Renditen, Bestandteile (Anteil am Vortageswert) und Ereignisse zurück."""
    P, H, S, F, gilt, idx = m["P"], m["H"], m["S"], m["F"], m["gilt"], m["idx"]
    ks, kp, bindet = an.spot, an.perp, 1.0 if an.pfand else 1 + an.sicherheit
    t0, T = idx.get_loc(ab), len(idx)
    bar, paar = 1.0, {}  # paar: i -> [Stück, Perp-Kurs der letzten Anpassung, Dollargröße, gebundenes Geld samt Gewinn]
    ziel, raus, teile, coins = None, set(), np.zeros((T, 7)), np.zeros((T, P.shape[1]))
    ereignis, belegt = [], np.zeros(T)
    for t in range(t0, T):
        v0, kost, umsatz, strafe, fund, preis = bar + sum(x[3] for x in paar.values()), 0.0, 0.0, 0.0, 0.0, 0.0
        z = zins[t] * (bar + (sum(an.sicherheit * x[2] for x in paar.values()) if an.sicherheit_zins else 0))
        bar += z

        def handeln(i: int, stueck: float) -> float:
            nonlocal kost, umsatz
            g = stueck * (S[t, i] * ks + P[t, i] * kp)
            kost, umsatz = kost + g, umsatz + stueck * (S[t, i] + P[t, i])
            coins[t, i] -= g / v0
            return g

        for i in list(paar):
            q, ref, _, _ = paar[i]
            f, zu = q * F[t, i] * P[t - 1, i], not an.pfand and H[t, i] >= 1.45 * ref
            x = 1.45 * ref if zu else P[t, i]
            g = q * (S[t, i] - S[t - 1, i]) - q * (x - P[t - 1, i])
            fund, preis = fund + f, preis + g
            coins[t, i] += (g + f) / v0
            paar[i][3] += g + f
            if zu:
                s, k = .01 * q * x, q * (S[t, i] * ks + x * kp)
                strafe, kost, umsatz = strafe + s, kost + k, umsatz + q * (S[t, i] + x)
                coins[t, i] -= (s + k) / v0
                bar += paar.pop(i)[3] - s - k
                raus.add(i)
                ereignis.append((t, "zwang", i, float((g + f - s - k) / v0)))
        if ziel and t == ziel[0]:
            wer = [i for i in ziel[1] if i not in raus and gilt[t, i]]
            wert = bar + sum(x[3] for x in paar.values())
            d = wert / v.n / bindet
            g = sum(handeln(i, abs((d / S[t, i] if i in wer else 0) - (paar[i][0] if i in paar else 0))) for i in sorted(set(wer) | set(paar)))
            paar = {i: [d / S[t, i], P[t, i], d, bindet * d] for i in wer}
            bar, ziel = wert - g - len(wer) * bindet * d, None
        elif not an.pfand:
            for i, x in paar.items():
                if P[t, i] >= 1.2 * x[1]:
                    neu = x[2] / S[t, i]
                    bar += x[3] - bindet * x[2] - handeln(i, abs(x[0] - neu))
                    paar[i] = [neu, P[t, i], x[2], bindet * x[2]]
                    ereignis.append((t, "zurueck", i, 0.0))
        if t + 1 < T:
            for i in [i for i in paar if not gilt[t + 1, i]]:
                bar += paar[i][3] - handeln(i, paar[i][0])
                del paar[i]
                ereignis.append((t, "ende", i, 0.0))
        if idx[t].dayofweek == 6:
            ziel, raus = (t + an.verzug, wahl(m, v, t, set(paar), an)), set()
        wert = bar + sum(x[3] for x in paar.values())
        teile[t] = wert / v0 - 1, fund / v0, preis / v0, kost / v0, strafe / v0, z / v0, umsatz / v0
        belegt[t] = len(paar) / v.n
    tab = pd.DataFrame(teile[t0:], idx[t0:], ["netto", "funding", "preis", "kosten", "strafe", "zins", "umsatz"])
    return {"tag": tab, "belegt": pd.Series(belegt[t0:], idx[t0:]), "coins": coins, "ereignis": ereignis}


# --- Messen -----------------------------------------------------------------------------------------------------------

def wochen(r: pd.Series) -> pd.Series:
    """Wochenrenditen von Montagsschluss zu Montagsschluss, also von Handel zu Handel."""
    return (1 + r).resample("W-MON").prod() - 1


def fenster(x: pd.Series, von: pd.Timestamp, bis: pd.Timestamp) -> pd.Series:
    """Wochen, die nach dem Schluss von `von` enden und spätestens am Tag `bis`."""
    return x[(x.index > von) & (x.index <= bis)]


def sharpe(x: pd.Series) -> float:
    return float(x.mean() / x.std(ddof=1) * JAHR**.5) if x.std(ddof=1) > 0 else float("nan")


def alpha(y: np.ndarray, x: np.ndarray, lags: int = 8) -> dict:
    """Regression mit Newey-West-Fehlern (Bartlett-Gewichte)."""
    X = np.column_stack([np.ones(len(x)), x])
    inv = np.linalg.inv(X.T @ X)
    b = inv @ X.T @ y
    u = X * (y - X @ b)[:, None]
    mitte = u.T @ u
    for k in range(1, lags + 1):
        g = u[k:].T @ u[:-k]
        mitte += (1 - k / (lags + 1)) * (g + g.T)
    se = np.sqrt(np.diag(inv @ mitte @ inv))
    return {"alpha": float(b[0] * JAHR), "t": float(b[0] / se[0]), "beta": float(b[1]), "t_beta": float(b[1] / se[1])}


def pruefen(x: pd.Series, btc: pd.Series, zuege: np.ndarray) -> dict:
    """Die drei Kriterien auf Wochen über dem Zins ab 2023."""
    w, b = fenster(x, TEST_AB, TAGE[-1]), fenster(btc, TEST_AB, TAGE[-1])
    mittel = w.to_numpy()[zuege].mean(axis=1) * JAHR
    neu = float(fenster(x, NEU_AB - pd.Timedelta(days=1), TAGE[-1]).mean() * JAHR)
    a = alpha(w.to_numpy(), b.to_numpy())
    d = {"vorsprung": float(w.mean() * JAHR), "von": float(np.quantile(mittel, .025)), "bis": float(np.quantile(mittel, .975)), "seit2025": neu, "sharpe": sharpe(w), **a}
    ja = [d["vorsprung"] > 0 and d["von"] > 0, neu > 0, a["t"] >= 2]
    return d | {"ja": ja, "urteil": "haelt" if all(ja) else "teils" if d["vorsprung"] > 0 else "kippt"}


def durchgang(m: dict, zins: pd.Series, btc: pd.Series, zuege: np.ndarray, an: Annahmen = Annahmen()) -> dict:
    """Suche und Prüfung einmal komplett unter den Annahmen an."""
    z, zw, out = zins.to_numpy(), wochen(zins[START:]), {}
    for v in VARIANTEN:
        s = simulieren(m, v, z, an)
        x = wochen(s["tag"]["netto"]) - zw
        out[v.name] = {"lauf": s, "x": x, "suche": sharpe(fenster(x, START, SUCHE_BIS)), "test": pruefen(x, btc, zuege)}
    return {"alle": out, "sieger": max(out, key=lambda k: np.nan_to_num(out[k]["suche"], nan=-9))}


def bestandteile(s: dict, von: pd.Timestamp, bis: pd.Timestamp, zins: pd.Series) -> dict:
    """Woraus die Rendite besteht, pro Jahr und einfach addiert."""
    t = s["tag"][von:bis]
    j = len(t) / 365.25
    return {k: float(t[k].sum() / j) for k in ("funding", "preis", "kosten", "strafe", "zins", "umsatz")} | {"tbills": float(zins[von:bis].sum() / j), "belegt": float(s["belegt"][von:bis].mean())}


def loecher(t: dict, laengstens: int = 10) -> pd.DataFrame:
    """Kurze Löcher zwischen zwei gültigen Tagen: Coin, Seite (P oder S), Tag."""
    out = []
    for n in t["gilt"].columns:
        da = np.flatnonzero(t["gilt"][n].to_numpy())
        for a, b in zip(da[:-1], da[1:]):
            if 1 < b - a <= laengstens + 1:
                out += [(n, k, d) for d in TAGE[a + 1: b] for k in "PS" if np.isnan(t[k].at[d, n])]
    return pd.DataFrame(out, columns=["coin", "seite", "tag"])


def gefuellt(t: dict, l: pd.DataFrame) -> tuple[dict, int]:
    """Dieselben Tafeln, kurze Löcher aus den Tagesdateien gefüllt. Dazu die Zahl der gefundenen Dateien."""
    sym = lambda z: z.coin if z.seite == "P" else t["spot"][z.coin]
    with ThreadPoolExecutor(24) as pool:
        roh = list(pool.map(lambda z: abruf(f"{DATEI}{TAEGLICH[z.seite]}{quote(sym(z))}/1d/{quote(sym(z))}-1d-{z.tag:%Y-%m-%d}.zip"), l.itertuples()))
    neu = {k: x.copy() for k, x in t.items()}
    for z, b in zip(l.itertuples(), roh):
        if b and (k := kerzen(b)):
            _, hoch, zu, um = k[-1]
            f = t["stueck"][z.coin] if z.seite == "P" else 1
            neu[z.seite].at[z.tag, z.coin], neu["U" + z.seite].at[z.tag, z.coin] = zu / f, um
            if z.seite == "P":
                neu["H"].at[z.tag, z.coin] = hoch / f
    neu["gilt"] = (neu["UP"] > 0) & (neu["US"] > 0) & neu["P"].gt(0) & neu["S"].gt(0)
    return neu, sum(b is not None for b in roh)


def rechnen() -> dict:
    t = laden()
    zins = geldmarkt(TAGE)
    m = vorbereiten(t)
    out = auswerten(t, m, zins)
    out["kennzahlen"]["zusatz"] = zusatz(t, m, zins)
    return out


def zusatz(t: dict, m: dict, zins: pd.Series) -> dict:
    """Nach dem ersten Lauf ergänzt, zählt nicht fürs Urteil: Wie fest steht ein Vorsprung nahe null, und was machen Löcher in den Daten?"""
    m, v, z = m | {"zins": zins.to_numpy() * 365}, VARIANTEN[1], zins.to_numpy()
    btc = wochen(t["S"]["BTCUSDT"].pct_change().fillna(0)[START:]) - wochen(zins[START:])
    zuege = bloecke(204, 13, 10_000)
    kurz = lambda r: {k: x for k, x in pruefen(wochen(r) - wochen(zins[r.index[0]:]), btc, zuege).items() if k != "ja"}
    r = simulieren(m, v, z)["tag"]["netto"]
    ab, j = TEST_AB + pd.Timedelta(days=1), len(zuege)
    so = lambda x: (1 + x).resample("W-SUN").prod() - 1
    w = fenster(so(r) - so(zins[START:]), TEST_AB, TAGE[-1])
    jahre = len(r[ab:]) / 365.25
    neu = fenster(wochen(r) - wochen(zins[START:]), NEU_AB - pd.Timedelta(days=1), TAGE[-1]).to_numpy()
    mittel = neu[bloecke(len(neu), 13, 10_000)].mean(axis=1) * JAHR
    out = {"messung": {"Wochen Montag bis Montag": kurz(r)["vorsprung"], "Wochen Montag bis Sonntag": float(w.mean() * JAHR), "Tage": float((r - zins[START:])[ab:].mean() * 365.25),
                       "mit Zinseszins": float((1 + r[ab:]).prod() ** (1 / jahre) - (1 + zins[ab:]).prod() ** (1 / jahre)), "ab 2.1. Tagesbeginn": float((r - zins[START:])[TEST_AB:].mean() * 365.25),
                       "Neustart am 1.1.2023": kurz(simulieren(m, v, z, ab=pd.Timestamp("2023-01-01"))["tag"]["netto"])["vorsprung"]},
           "seit2025_intervall": [float(np.quantile(mittel, q)) for q in (.025, .975)], "anteil_zuege_ueber_null": float((fenster(wochen(r) - wochen(zins[START:]), TEST_AB, TAGE[-1]).to_numpy()[zuege].mean(axis=1) > 0).sum() / j)}
    fair = Annahmen(10e-4, 2e-4, sicherheit_zins=True)
    out["schalter"] = {f"{s}, {n}": kurz(simulieren(m, replace(v, schalter=s), z, an)["tag"]["netto"]) for s in ("gemeinsam", "huerde") for n, an in (("Regelkosten", Annahmen()), ("Maker und Zins auf Sicherheit", fair), ("Pfand und Maker", Annahmen(10e-4, 2e-4, pfand=True)))}
    l = loecher(t)
    print("Kurze Löcher je Tag und Seite:", l.groupby(["tag", "seite"]).size().rename(lambda x: str(x)[:10], level=0).to_dict(), flush=True)
    voll, da = gefuellt(t, l)
    d = durchgang(vorbereiten(voll), zins, btc, zuege)
    out["gefuellt"] = {"gesucht": len(l), "gefunden": da, "sieger": d["sieger"], "alle": {k: [x["suche"], x["test"]["vorsprung"], x["test"]["seit2025"], x["test"]["urteil"]] for k, x in d["alle"].items()}}
    return out


def auswerten(t: dict, m: dict, zins: pd.Series) -> dict:
    namen = np.array(m["namen"])
    btc = wochen(t["S"]["BTCUSDT"].pct_change().fillna(0)[START:]) - wochen(zins[START:])
    zuege = bloecke(len(fenster(btc, TEST_AB, TAGE[-1])), 13, 10_000)
    g = durchgang(m, zins, btc, zuege)
    sieger, alle = g["sieger"], g["alle"]
    e, lauf = alle[sieger]["test"], alle[sieger]["lauf"]
    tag = lauf["tag"]["netto"][TEST_AB + pd.Timedelta(days=1):]
    nav = (1 + tag).cumprod()

    # Datenkontrolle: Was lief auseinander, wo fehlt etwas, welcher Faktor passt nicht?
    faktor = (t["P"] / t["S"]).where(t["gilt"]).median()
    bruch = {n: float(x) for n, x in faktor.items() if np.isfinite(x) and abs(x - 1) > .05}
    spanne = t["P"].notna() & t["S"].notna()
    ohne_fund = (m["zu"] & t["F"].isna().to_numpy()).sum(axis=0)
    luecke = {str(n): int(k) for n in namen if (k := (~t["gilt"][n][t["gilt"][n].idxmax(): t["gilt"][n][::-1].idxmax()]).sum())}
    weit = m["weit"].sum()
    sprung = []
    for v, d in alle.items():
        c = d["lauf"]["coins"]
        for a, i in zip(*np.nonzero(np.abs(c) > .02)):
            sprung.append((v, str(TAGE[a].date()), str(namen[i]), round(float(c[a, i]), 4)))
    print("Faktoren weit weg von 1:", bruch)
    print("Tage über 20 % Abstand trotz Zulassung:", weit[weit > 0].to_dict())
    print("Zugelassen, aber kein Funding am Tag:", {str(namen[i]): int(k) for i, k in enumerate(ohne_fund) if k})
    print("Tage ohne gemeinsamen Kurs mitten in der Reihe:", luecke)
    print("Kerzen ohne Umsatz:", int((spanne & ~t["gilt"]).sum().sum()), "Coins:", int((spanne & ~t["gilt"]).any().sum()))
    print("Coin-Tage über 2 % des Kapitals:", len(sprung), sprung[:150], flush=True)

    def kurz(x: dict) -> dict:
        return {k: x[k] for k in ("vorsprung", "von", "bis", "seit2025", "sharpe", "alpha", "t", "beta", "urteil")}

    proben = {
        "doppelte Kosten": Annahmen(30e-4, 20e-4), "halbe Kosten": Annahmen(7.5e-4, 5e-4), "ohne Kosten": Annahmen(0, 0), "ein Tag mehr Verzug": Annahmen(verzug=2), "1,00 Sicherheit": Annahmen(sicherheit=1.0),
        "nur Maker (10 und 2 bp)": Annahmen(10e-4, 2e-4), "Zins auf Sicherheit": Annahmen(sicherheit_zins=True), "Coin als Pfand": Annahmen(pfand=True),
        "Maker und Zins auf Sicherheit": Annahmen(10e-4, 2e-4, sicherheit_zins=True), "Pfand und Maker": Annahmen(10e-4, 2e-4, pfand=True), "Pfand ohne Kosten": Annahmen(0, 0, pfand=True), "Gleichstand nach Alphabet": Annahmen(gleichstand="abc"),
    }
    ansicht = {}
    for n, an in proben.items():
        d = durchgang(m, zins, btc, zuege, an)
        ansicht[n] = {"sieger": d["sieger"], "suche": d["alle"][d["sieger"]]["suche"], **kurz(d["alle"][d["sieger"]]["test"]), "regelsieger": kurz(d["alle"][sieger]["test"]),
                      "alle14": {k: [x["suche"], x["test"]["vorsprung"], x["test"]["seit2025"], x["test"]["urteil"]] for k, x in d["alle"].items()}}
        print(n, {k: ansicht[n][k] for k in ("sieger", "vorsprung", "von", "seit2025", "t", "urteil")}, flush=True)

    jahr = lambda x: (1 + x).groupby(x.index.year).prod() - 1
    funding = pd.DataFrame({"BTC": t["F"]["BTCUSDT"], "ETH": t["F"]["ETHUSDT"], "Median": t["F"].where(pd.DataFrame(m["zu"], TAGE, namen)).median(axis=1)})
    beitrag = pd.Series(lauf["coins"][TAGE > TEST_AB].sum(axis=0), namen)
    beitrag = beitrag[beitrag != 0].sort_values()
    arten = {v: dict(Counter(f"{art} {'Test' if TAGE[a] > TEST_AB else 'Suche'}" for a, art, *_ in d["lauf"]["ereignis"])) for v, d in alle.items()}
    text = lambda s: f"{100 * s:.2f} %".replace(".", ",")
    return {
        "urteil": e["urteil"], "von": str(TEST_AB.date()), "bis": str(TAGE[-1].date()),
        "kriterien": [
            {"text": f"{sieger}: Rendite über dem Zins pro Jahr, Untergrenze des 95-%-Intervalls (Mittel {text(e['vorsprung'])})", "wert": e["von"], "grenze": 0, "erfuellt": e["ja"][0]},
            {"text": "Rendite über dem Zins pro Jahr, Januar 2025 bis November 2026", "wert": e["seit2025"], "grenze": 0, "erfuellt": e["ja"][1]},
            {"text": "t-Wert des Alphas gegen Bitcoin (Wochen, Newey-West 8)", "wert": e["t"], "grenze": 2, "erfuellt": e["ja"][2]},
        ],
        "kennzahlen": {
            "sieger": sieger, "sharpe_suche": alle[sieger]["suche"], "pruefung": kurz(e), "wochen": [len(fenster(btc, START, SUCHE_BIS)), zuege.shape[1]],
            "varianten": {k: {"suche": x["suche"], **kurz(x["test"]), "teile": bestandteile(x["lauf"], TEST_AB + pd.Timedelta(days=1), TAGE[-1], zins), "teile2025": bestandteile(x["lauf"], NEU_AB, TAGE[-1], zins),
                              "teile_suche": bestandteile(x["lauf"], START, SUCHE_BIS, zins), "jahre": (jahr(x["lauf"]["tag"]["netto"]) - jahr(zins[START:])).to_dict(), "ereignisse": arten[k]} for k, x in alle.items()},
            "groesster_verlust": float((nav / np.maximum(nav.cummax(), 1) - 1).min()), "schlechtester_tag": [str(tag.idxmin().date()), float(tag.min())],
            "coins_schlecht": beitrag.head(8).to_dict(), "coins_gut": beitrag.tail(8)[::-1].to_dict(), "coins_zahl": len(beitrag),
            "zwang": [(str(TAGE[a].date()), str(namen[i]), x) for a, art, i, x in lauf["ereignis"] if art == "zwang"][:60],
            "totalverlust_pro_jahr": max(0.0, e["vorsprung"]),
            "funding_jahre": {k: (s.groupby(s.index.year).mean() * 365).to_dict() for k, s in funding.items()}, "zins_jahre": jahr(zins).to_dict(),
            "zugelassen": pd.Series(m["zu"].sum(axis=1), TAGE).groupby(TAGE.year).mean().to_dict(), "proben": ansicht,
            "daten": {"perps": len(namen), "faktor_falsch": bruch, "ohne_funding": int(ohne_fund.sum()), "abstand_tage": int(weit.sum()), "stueck": t["stueck"][t["stueck"] > 1].to_dict()},
        },
        "bild": {"start": str(START)[:7], "reihen": {k: [round(float(a), 1) for a in (100 * (1 + r).cumprod()).resample("ME").last()]
                                                     for k, r in {"Sieger": lauf["tag"]["netto"], "btceth immer": alle["btceth immer"]["lauf"]["tag"]["netto"], "Zins": zins[START:]}.items()}},
        "hinweise": ["Gegenrechnung nur nach REGELN.md, ohne den Code der Hauptstudie."],
    }
