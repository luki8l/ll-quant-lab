"""Gegenrechnung zu Nr. 49 (Ausbruch am Morgen), nur nach REGELN.md geschrieben, ohne Blick in den Code der Studie.

Aufbau: Stufe 1 rechnet je Aktie alles, was die Minuten braucht, und legt es ab. Stufe 2 wertet nur noch diese Ablage aus."""
from __future__ import annotations

import io
import os
import re
import time
import traceback
import zlib
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w
from lab.studien.eindeckung import KUERZEL, teile
from lab.studien.endspurt import DATEN, dateien
from lab.studien.schlussdruck import KURZ

STAND = "gegen49_v2"
ABLAGE = w.ORT / STAND
AB, BIS = "2016-01-04", "2026-10-21"
KURZTAGE = np.unique(np.r_[KURZ.to_numpy().astype("datetime64[D]"), np.array(["2026-11-27"], "datetime64[D]")])
MARKEN = (580, 585, 600, 630, 660, 720, 780, 840, 900, 930)
TAG_NS, MIN_NS = 86_400_000_000_000, 60_000_000_000
FASSUNGEN = ("streng", "gnaedig", "sauber")
# Fonds, die der Liste der Studie fehlen (Abgleich nach meinem ersten Lauf). Hier nur gerechnet, um zu zählen, was sie anrichten.
STUDIE_FONDS = set("ULE GLL UVXY SVXY VIXY VXX BOIL KOLD UCO SCO USO USL UNG UNL AGQ ZSL UGL BNO UGA DBC DBA DBB DBO DBP GLD SLV IAU SGOL SIVR PPLT PALL GLDM GBTC ETHE BITO IBIT FBTC ARKB BITB HODL ETHA UUP UDN FXE FXY FXB FXA FXC FXF CORN WEAT SOYB CANE YCS EUO YCL ULE CROC GSG CPER TAGS".split())

# Rohstoffe, Währungen, Krypto-Körbe, Schwankungs- und Hebelprodukte, die bei der SEC wie Firmen melden. Eigene Liste.
FONDS = set("""
GLD GLDM IAU IAUM SLV SGOL SIVR PPLT PALL GLTR OUNZ AAAU BAR PLTM GLDI SLVO PHYS PSLV CEF SPPP DGL DGP DZZ GLL UGL AGQ ZSL UGLD USLV DGLD DSLV JNUG
USO USL UNG UNL BNO UGA UHN UCO SCO UCOP BOIL KOLD USCI CPER DNO USAG UMI DBO OIL OILK DTO USOI UWT DWT UWTI DWTI UGAZ DGAZ
DBC DBA DBB DBE DBP DBS GSG GSP DJP GCC RJI RJA RJN RJZ BCI COMT PDBC FTGC CORN WEAT SOYB CANE TAGS TILL DJCI BDRY BWET BDRX
UUP UDN FXE FXY FXB FXA FXC FXF FXS FXCH FXSG EUO YCS ULE YCL CROC EUFX USDU ICI
UVXY SVXY VIXY VIXM VXX VXZ SVIX UVIX VIIX VIIZ XIV TVIX ZIV EVIX XVZ VMAX
GBTC ETHE BTC ETH BITO IBIT FBTC ARKB BITB HODL BRRR EZBC BTCO BTCW DEFI GBTCX ETHA FETH ETHV ETHW CETH EZET QETH TETH BITW GDLC GSOL BSOL VSOL FSOL SOEZ TSOL GXRP XRPC XRP XRPZ TOXR BITX LTCN BCHG ETCG ZCSH OBTC
LTC1 GLNK GAVA GSUI GDOG DOGE SOLZ BWOW OWNB MNRS XXRP LCDS HBR LTCC
CYB BNKU SPY QQQ DIA MDY GRN KRBN UBT TBT TMV TMF
NCIQ SOLC TSUI TDOG BAVA VAVX HYPG BHYP MSBT BITA THYP VBNB SUIS CLNK
""".split())


# --- Stufe 1: eine Aktie ---------------------------------------------------------------------------------------------

def kerzen(d: pd.DataFrame) -> dict:
    """Minuten in Matrizen Tage mal 390. Zeit wird aus UTC selbst in New Yorker Zeit umgerechnet."""
    t = pd.DatetimeIndex(d["ts"])
    t = (t.tz_localize("UTC") if t.tz is None else t.tz_convert("UTC")).as_unit("ns").asi8
    utc_tag = t // TAG_NS
    einzel, wo = np.unique(utc_tag, return_inverse=True)
    mittag = pd.DatetimeIndex(einzel * TAG_NS + 12 * 60 * MIN_NS).tz_localize("UTC").tz_convert("America/New_York")
    versatz = np.array([x.utcoffset().total_seconds() for x in mittag], dtype=np.int64) * 1_000_000_000
    ort = t + versatz[wo]
    tag, m = ort // TAG_NS, (ort % TAG_NS) // MIN_NS
    drin = (m >= 570) & (m < 960) & (tag >= np.datetime64(AB, "D").astype(np.int64))
    tage = np.unique(tag[drin])
    aussen = np.bincount(np.clip(np.searchsorted(tage, tag[~drin]), 0, max(len(tage) - 1, 0)), minlength=len(tage)) if len(tage) else np.zeros(0)
    z, s = np.searchsorted(tage, tag[drin]), (m[drin] - 570).astype(int)
    aus = {"tage": tage.astype("datetime64[D]"), "aussen": aussen}
    for k in ("open", "high", "low", "close", "volume"):
        x = np.full((len(tage), 390), 0.0 if k == "volume" else np.nan)
        v = d[k].to_numpy(float)[drin]
        x[z, s] = np.nan_to_num(v) if k == "volume" else np.where(v > 0, v, np.nan)
        aus[k[0].upper()] = x
    leer = ~(np.isfinite(aus["O"]) & np.isfinite(aus["H"]) & np.isfinite(aus["L"]) & np.isfinite(aus["C"]))
    for k in "OHLC":
        aus[k][leer] = np.nan
    return aus


def faktor(lr: np.ndarray) -> np.ndarray:
    """Split-Faktor (Logarithmus) je Tag: Median der drei Tage bis heute oder ab heute, je nachdem, was näher an heute liegt.
    So bleibt ein einzelner falscher Tag allein stehen und ein echter Sprung wird am richtigen Tag erkannt."""
    n = len(lr)
    if n == 0:
        return lr
    p = np.r_[np.nan, np.nan, lr, np.nan, np.nan]
    with np.errstate(all="ignore"):
        zurueck = np.nanmedian(np.c_[p[:n], p[1:n + 1], p[2:n + 2]], axis=1)
        vor = np.nanmedian(np.c_[p[2:n + 2], p[3:n + 3], p[4:n + 4]], axis=1)
    return np.where(np.abs(vor - lr) <= np.abs(zurueck - lr), vor, zurueck)


def mittel14(x: np.ndarray) -> np.ndarray:
    """Schnitt der 14 Zeilen vor der heutigen, heute nicht dabei."""
    aus = np.full(len(x), np.nan)
    if len(x) > 14:
        k = np.r_[0, np.cumsum(x)]
        aus[14:] = (k[14:-1] - k[:-15]) / 14
    return aus


def erste(b: np.ndarray) -> np.ndarray:
    """Erste wahre Spalte je Zeile, 999 wenn keine."""
    return np.where(b.any(axis=1), b.argmax(axis=1), 999)


def handel(O, H, L, C, s, marke_h, marke_l, atr, beruehrt: bool = False, tol=0.0) -> dict[str, np.ndarray]:
    """Ausbruch nach den ersten fünf Minuten in drei Fassungen. Leerverkäufe werden gespiegelt und als Käufe gerechnet."""
    n = len(s)
    v = s[:, None]
    o, c = O * v, C * v
    h, l = np.where(v > 0, H, -L), np.where(v > 0, L, -H)
    marke = np.where(s > 0, marke_h, -marke_l)
    j = np.arange(390)[None, :]
    zeile = np.arange(n)
    da = np.isfinite(o)
    letzter = np.where(da.any(axis=1), 389 - da[:, ::-1].argmax(axis=1), 0)
    ende = c[zeile, letzter]
    with np.errstate(invalid="ignore"):
        aus_j = erste(((h >= (marke - tol)[:, None]) if beruehrt else (h > marke[:, None])) & (j >= 5))
    ok = (s != 0) & (aus_j < 999) & np.isfinite(atr) & (atr > 0)
    ja = np.where(ok, aus_j, 0)
    aus = {"ausbruch_m": np.where(ok, ja + 570, np.nan)}
    danach_j = erste(da & (j > ja[:, None]))
    for f in FASSUNGEN:
        if f == "sauber":
            gut = ok & (danach_j < 999)
            je = np.where(gut, danach_j, 0)
            ein = np.where(gut, o[zeile, je], np.nan)
            stopp = ein - .1 * atr
            with np.errstate(invalid="ignore"):
                js = erste((l <= stopp[:, None]) & (j >= je[:, None]))
            hier = js == je
        else:
            gut, je = ok, ja
            ein = np.where(gut, np.maximum(marke, o[zeile, je]), np.nan)
            stopp = ein - .1 * atr
            with np.errstate(invalid="ignore"):
                hier = gut & ((l if f == "streng" else c)[zeile, je] <= stopp)
                js = np.where(hier, je, erste((l <= stopp[:, None]) & (j > je[:, None])))
        treffer = gut & (js < 999)
        k = np.where(treffer, js, letzter)
        raus = np.where(treffer, np.where(hier, stopp, np.minimum(stopp, o[zeile, k])), ende)
        aus |= {f"{f}_ein": np.abs(ein), f"{f}_aus": np.where(gut, np.abs(raus), np.nan), f"{f}_je": np.where(gut, je + 570, np.nan), f"{f}_ja": np.where(gut, k + 570, np.nan), f"{f}_stopp": np.where(gut, treffer, np.nan)}
    return aus


def gewuerfelt(O, H, L, C, rng) -> tuple[np.ndarray, ...]:
    """Dieselben Kerzen ab 9:35 Uhr, jede mit zufälligem Vorzeichen. Schwankung je Uhrzeit bleibt, jede Richtung ist weg."""
    n = len(C)
    vor = pd.DataFrame(C).ffill(axis=1).to_numpy()
    davor = np.c_[np.full(n, np.nan), vor[:, :-1]]
    e = rng.choice([-1.0, 1.0], size=C.shape)
    with np.errstate(all="ignore"):
        ro, rh, rl, rc = (np.log(x / davor) for x in (O, H, L, C))
    rh, rl = np.where(e > 0, rh, -rl), np.where(e > 0, rl, -rh)
    ro, rc = ro * e, rc * e
    schritt = np.where(np.isfinite(rc), rc, 0.0)
    schritt[:, :5] = 0
    basis = np.log(vor[:, 4])[:, None] + np.cumsum(schritt, axis=1)
    unten = np.c_[basis[:, :1], basis[:, :-1]]
    neu = [x.copy() for x in (O, H, L, C)]
    for x, r in zip(neu, (ro, rh, rl, rc)):
        x[:, 5:] = np.exp(unten + r)[:, 5:]
    return tuple(neu)


def aktie(sym: str, d: pd.DataFrame, roh: pd.Series, boerse: pd.Series, fuellen: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tafel a: jeder Tag. Tafel b: Tage, an denen die Aktie zugelassen sein könnte, mit allen Handelsergebnissen."""
    k = kerzen(d)
    tage, O, H, L, C, V = (k[x] for x in ("tage", "O", "H", "L", "C", "V"))
    if len(tage) < 20:
        return pd.DataFrame(), pd.DataFrame()
    with np.errstate(all="ignore"):
        import warnings
        warnings.simplefilter("ignore", RuntimeWarning)
        da = np.isfinite(C)
        zeile = np.arange(len(tage))
        frueh = da[:, :5].any(axis=1)
        o5 = np.where(frueh, O[zeile, da[:, :5].argmax(axis=1)], np.nan)
        c5 = np.where(frueh, C[zeile, 4 - da[:, 4::-1].argmax(axis=1)], np.nan)
        h5, l5 = np.nanmax(H[:, :5], axis=1), np.nanmin(L[:, :5], axis=1)
        c = np.where(da.any(axis=1), C[zeile, 389 - da[:, ::-1].argmax(axis=1)], np.nan)
        a = pd.DataFrame({"tag": tage.astype("datetime64[s]"), "o5": o5, "h": np.nanmax(H, axis=1), "l": np.nanmin(L, axis=1), "c": c, "v": V.sum(axis=1), "v5": V[:, :5].sum(axis=1), "n": da.sum(axis=1), "aussen": k["aussen"]})
        # Vielfache: Um Splits bereinigter Umsatz ist oft ein glattes Vielfaches des Faktors. Hilft später zu erkennen, was roh ist.
        vv = V[:, 5:]
        a["gerade"] = ((vv % 2 == 0) & (vv > 0)).sum(axis=1) / np.maximum((vv > 0).sum(axis=1), 1)
        a["bruch"] = ((vv % 1 != 0) & (vv > 0)).sum(axis=1) / np.maximum((vv > 0).sum(axis=1), 1)
        i = pd.DatetimeIndex(a["tag"])
        a["roh"], a["wert"] = roh.reindex(i).to_numpy(), boerse.reindex(i).to_numpy()
        a["kurz"] = np.isin(tage, KURZTAGE)
        lr = np.log(a["roh"].to_numpy() / c)
        if fuellen:  # Fehlt der unbereinigte Kurs, gilt der Faktor vom nächsten Tag, an dem es ihn gibt
            lr = pd.Series(lr).ffill().bfill().to_numpy()
        hat = np.isfinite(lr)
        g = np.full(len(a), np.nan)
        g[hat] = faktor(lr[hat])
        a["g"] = g
        a["abstand"] = np.abs(lr - g)
        a["ok"] = hat & (a["abstand"].to_numpy() <= .03) & ~a["kurz"].to_numpy() & (a["v"].to_numpy() > 0)
        a["last_m"] = 389 - da[:, ::-1].argmax(axis=1) + 570
        # Fenster nur über gültige volle Tage
        q = np.flatnonzero(a["ok"].to_numpy())
        if len(q) < 16:
            return a, pd.DataFrame()
        x = a.iloc[q]
        F = np.exp(x["g"].to_numpy())
        cv = np.r_[np.nan, x["c"].to_numpy()[:-1]]
        tr = (np.maximum(x["h"], cv) - np.minimum(x["l"], cv)).to_numpy().copy()
        tr[0] = 0
        atr = mittel14(tr)
        atr[:15] = np.nan
        v, v5 = x["v"].to_numpy(), x["v5"].to_numpy()
        z = pd.DataFrame({"zeile": q, "F": F, "vortag": cv, "atr": atr, "vm": mittel14(v * F) / F, "vm_ohne": mittel14(v), "rv": v5 * F / mittel14(v5 * F), "rv_ohne": v5 / mittel14(v5)})
        tz = tage[q].astype("datetime64[D]").astype(np.int64)
        spanne = np.full(len(q), 999)
        spanne[14:] = tz[14:] - tz[:-14]
        # Tage seit dem letzten Split (Sprung im Faktor über 15 %), in gültigen Zeilen
        sprung = np.r_[0, np.abs(np.diff(x["g"].to_numpy())) > .15]
        letzte = np.maximum.accumulate(np.where(sprung > 0, np.arange(len(q)), -9999))
        z["seit_split"] = np.minimum(np.arange(len(q)) - letzte, 999)
        z["splitgroesse"] = np.where(letzte >= 0, np.r_[0, np.diff(x["g"].to_numpy())][np.maximum(letzte, 0)], 0)
        umsatz = np.fmax(np.fmax(z["vm"], z["vm_ohne"]), z["vm_ohne"] / F)
        dabei = (o5[q] * F > 5) & (atr * F > .5) & (umsatz >= .7e6) & (spanne <= 30) & np.isfinite(atr)
        z = z[np.asarray(dabei)].reset_index(drop=True)
        if not len(z):
            return a, pd.DataFrame()
        r = z["zeile"].to_numpy()
        O, H, L, C, V, da = O[r], H[r], L[r], C[r], V[r], da[r]
        zz = np.arange(len(r))
        for s in ("tag", "o5", "h", "l", "c", "v", "v5", "n", "wert", "last_m"):
            z[s] = a[s].to_numpy()[r]
        z["h5"], z["l5"], z["c5"] = h5[r], l5[r], c5[r]
        for m0 in (575, 576):
            e = erste(da & (np.arange(390)[None, :] >= m0 - 570))
            gut = e <= m0 - 570 + 4
            z[f"e{m0}"] = np.where(gut, O[zz, np.where(gut, e, 0)], np.nan)
            z[f"e{m0}_m"] = np.where(gut, e + 570, np.nan)
        z["c576"] = np.nanmedian(C[:, 5:11], axis=1)
        voll = pd.DataFrame(C).ffill(axis=1).to_numpy()
        mitte = np.abs(np.log(np.c_[O[:, 1:] / voll[:, :-1], C[:, 1:] / voll[:, :-1]]))
        z["minsprung"] = np.nanmax(mitte, axis=1)  # größter Sprung von einer Minute zur nächsten
        for m in MARKEN:
            z[f"w{m}"] = voll[:, m - 570 - 1]
        att = z["atr"].to_numpy()
        z["docht_o"] = np.nanmax(H[:, 5:] - np.fmax(O, C)[:, 5:], axis=1) / att
        z["docht_u"] = np.nanmax(np.fmin(O, C)[:, 5:] - L[:, 5:], axis=1) / att
        s = np.sign(z["c5"].to_numpy() - z["o5"].to_numpy())
        z["s"] = s
        for k_, x_ in handel(O, H, L, C, s, z["h5"].to_numpy(), z["l5"].to_numpy(), att).items():
            z[k_] = x_
        for k_, x_ in handel(O, H, L, C, s, z["h5"].to_numpy(), z["l5"].to_numpy(), att, True).items():
            if k_.endswith(("_ein", "_aus")):
                z["b_" + k_] = x_
        rng = np.random.default_rng(zlib.crc32(sym.encode()))
        w_ = handel(*gewuerfelt(O, H, L, C, rng), s, z["h5"].to_numpy(), z["l5"].to_numpy(), att)
        for f in FASSUNGEN:
            z[f"wurf_{f}"] = s * (w_[f"{f}_aus"] - w_[f"{f}_ein"]) / (.1 * att)
    return a, z


def laden(pfad: str) -> pd.DataFrame:
    import requests

    for versuch in range(7):
        try:
            r = requests.get(f"{DATEN}/resolve/main/{pfad}", timeout=300)
            if r.status_code == 200:
                return pd.read_parquet(io.BytesIO(r.content), columns=["ts", "open", "high", "low", "close", "volume"])
            fehler = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            fehler = str(e)[:100]
        time.sleep(5 * 2**versuch)
    raise RuntimeError(f"{pfad}: {fehler}")


def klein(d: pd.DataFrame) -> pd.DataFrame:
    for c in d.columns:
        if d[c].dtype == np.float64:
            d[c] = d[c].astype(np.float32)
    return d


def paket(nr: int, liste: list, lader=laden) -> str:
    """Ein Bündel Aktien rechnen und ablegen."""
    ta, tb, tc, td, fehler = [], [], [], [], []
    for sym, pfad, roh, wert in liste:
        try:
            d = lader(pfad)
            a, b = (pd.DataFrame(), pd.DataFrame()) if sym in FONDS else aktie(sym, d, roh, wert)
            a2 = b2 = pd.DataFrame()
            if sym in FONDS or (len(a) and (a["roh"].isna() & ~a["kurz"]).sum() > 5):
                a2, b2 = aktie(sym, d, roh, wert, True)
        except Exception as e:  # noqa: BLE001
            fehler.append(f"{sym}: {type(e).__name__} {str(e)[:80]}")
            continue
        for x, l in ((a, ta), (b, tb), (a2, tc), (b2, td)):
            if len(x):
                x.insert(0, "sym", sym)
                l.append(klein(x))
    ABLAGE.mkdir(parents=True, exist_ok=True)
    for art, l in (("d", td), ("c", tc), ("b", tb), ("a", ta)):
        x = pd.concat(l, ignore_index=True) if l else pd.DataFrame({"sym": []})
        x["sym"] = x["sym"].astype("category")
        x.to_parquet(ABLAGE / f"{art}_{nr:04d}.parquet", compression="zstd")
    return f"{nr}: {len(ta)} Aktien, {sum(map(len, tb))} Zeilen, Fehler {fehler}"


def boersenwerte() -> pd.DataFrame:
    mc = teile("market_cap", 4, ["date", "close", "market_cap", "symbol"])
    mc["date"] = pd.to_datetime(mc["date"])
    return mc[mc["symbol"].str.match(KUERZEL)].drop_duplicates(["date", "symbol"], keep="last")


def stufe1(nur: list[str] | None = None) -> None:
    da = dateien()
    mc = boersenwerte()
    syms = sorted((set(mc["symbol"].unique()) & set(da)) - STUDIE_FONDS)
    if nur is None:
        print("Aktien", len(syms), "Fonds gestrichen", sorted((set(mc["symbol"].unique()) & set(da)) & FONDS), flush=True)
    else:
        syms = [s for s in nur if s in set(syms)]
    gr = {s: x.set_index("date") for s, x in mc[mc["symbol"].isin(syms)].groupby("symbol")}
    del mc
    pakete = [syms[i:i + 40] for i in range(0, len(syms), 40)]
    offen = [i for i in range(len(pakete)) if not (ABLAGE / f"a_{i:04d}.parquet").exists()]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=(os.cpu_count() or 2) + 1) as p:
        lauf = [p.submit(paket, i, [(s, da[s], gr[s]["close"], gr[s]["market_cap"]) for s in pakete[i]]) for i in offen]
        for i, x in enumerate(as_completed(lauf)):
            t = x.result()
            if i % 10 == 0 or not t.endswith("[]"):
                print(round(time.time() - t0), "s", t, flush=True)


# --- Stufe 2: Auswertung ---------------------------------------------------------------------------------------------

def nw(x: np.ndarray, lags: int) -> tuple[float, float]:
    """Mittel und t-Wert nach Newey und West, von Hand mit Bartlett-Gewichten."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 30:
        return (float(x.mean()) if n else float("nan")), float("nan")
    e = x - x.mean()
    s = e @ e / n
    for k in range(1, min(lags, n - 1) + 1):
        s += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return float(x.mean()), float(x.mean() / np.sqrt(s / n)) if s > 0 else float("nan")


def tafeln(weit: bool = False) -> tuple[pd.DataFrame, dict]:
    """b als lange Tafel mit Zeilennummern t (Tag) und j (Aktie), dazu Matrizen Tage mal Aktien aus a.
    weit: Aktien mit fehlenden unbereinigten Kursen mit aufgefülltem Faktor, dazu die Fonds, die der Studie durchgerutscht sind."""
    nr = sorted(int(p.stem[2:]) for p in ABLAGE.glob("a_*.parquet"))
    spalten = ["sym", "tag", "o5", "c", "v", "v5", "g", "ok", "kurz", "aussen", "gerade", "bruch"]
    lies = lambda art, sp=None: pd.concat([(x[sp] if sp else x).astype({"sym": str}) for i in nr if len(x := pd.read_parquet(ABLAGE / f"{art}_{i:04d}.parquet"))], ignore_index=True)
    a = lies("a", spalten)
    if weit:
        c_ = lies("c", spalten)
        ersetzt = set(c_["sym"])
        a = pd.concat([a[~a["sym"].isin(ersetzt)], c_], ignore_index=True)
    syms = np.array(sorted(a["sym"].unique()))
    z = a.groupby("tag").size()
    alle = z.index[(z >= min(500, len(syms) / 4)) & (z.index <= BIS)]
    tage = alle[~np.isin(alle.to_numpy().astype("datetime64[D]"), KURZTAGE)]
    a = a[a["tag"].isin(tage)]
    t, j = tage.get_indexer(a["tag"]), np.searchsorted(syms, a["sym"].to_numpy(str))
    m = {"tage": pd.DatetimeIndex(tage), "syms": syms, "halbe": int(len(alle) - len(tage))}
    for k in ("o5", "c", "v", "v5", "g", "aussen", "gerade", "bruch"):
        x = np.full((len(tage), len(syms)), np.nan, np.float32)
        x[t, j] = a[k].to_numpy()
        m[k] = x
    ok = np.zeros((len(tage), len(syms)), bool)
    ok[t, j] = a["ok"].to_numpy(bool)
    m["ok"] = ok
    m["da"] = np.isfinite(m["c"])
    del a
    b = lies("b")
    if weit:
        b = pd.concat([b[~b["sym"].isin(ersetzt)], lies("d")], ignore_index=True)
    b = b[b["tag"].isin(tage)].reset_index(drop=True)
    b["t"], b["j"] = tage.get_indexer(b["tag"]), np.searchsorted(syms, b["sym"].to_numpy(str))
    b["jahr"] = b["tag"].dt.year
    return b, m


def auswahl(b: pd.DataFrame, vm: str = "vm", rv: str = "rv", n: int = 20) -> tuple[np.ndarray, np.ndarray]:
    """(zugelassen, unter den n höchsten) nach den Regeln."""
    zul = (b["o5"] * b["F"] > 5) & (b["atr"] * b["F"] > .5) & (b[vm] >= 1e6)
    k = b[zul & (b[rv] >= 1)]
    r = k.groupby("t")[rv].rank(ascending=False, method="first")
    oben = np.zeros(len(b), bool)
    oben[r.index[r <= n]] = True
    return zul.to_numpy(), oben


def depot(x: pd.DataFrame, f: str, bp: float | None, T: int, gebuehr: float = 0) -> tuple[np.ndarray, pd.DataFrame]:
    """Tagesrendite des Depots und Trades: je Trade ein Zwanzigstel, 1 % davon Risiko, höchstens vierfach. bp: Kosten je Weg in Basispunkten."""
    y = x[x[f"{f}_ein"].notna()]
    ein, aus, s, atr, F = (y[k].to_numpy(float) for k in (f"{f}_ein", f"{f}_aus", "s", "atr", "F"))
    risiko = .1 * atr
    gewinn = s * (aus - ein)
    kosten = (bp or 0) * 1e-4 * (ein + aus) + 2 * gebuehr / F  # Gebühr je echte Aktie, in bereinigten Kursen
    g = np.minimum(.01 * ein / risiko, 4) / 20
    rendite = g * (gewinn - kosten) / ein
    tr = pd.DataFrame({"t": y["t"].to_numpy(), "sym": y["sym"].to_numpy(), "jahr": y["jahr"].to_numpy(), "s": s, "R": gewinn / risiko, "Rn": (gewinn - kosten) / risiko, "r": rendite, "g": g, "stopp": y[f"{f}_stopp"].to_numpy(), "docht": np.maximum(y["docht_o"], y["docht_u"]).to_numpy(), "ohne_stopp": s * (y["c"].to_numpy(float) / ein - 1)})
    return np.bincount(tr["t"], weights=tr["r"], minlength=T), tr


def kurz(d: np.ndarray, tr: pd.DataFrame, maske: np.ndarray) -> dict:
    """Kennzahlen eines Zeitraums."""
    q = d[maske]
    z = tr[maske[tr["t"].to_numpy()]]
    m, t = nw(q, 10)
    return {"tage": int(len(q)), "trades": int(len(z)), "tag_bp": m * 1e4, "t": t, "sharpe": float(q.mean() / q.std() * 252**.5) if q.std() > 0 else None, "gesamt": float(np.prod(1 + q) - 1),
            "R_vor": float(z["R"].mean()), "R_nach": float(z["Rn"].mean()), "treffer": float((z["Rn"] > 0).mean()), "stopp": float(z["stopp"].mean()), "gewicht": float(z["g"].mean() * 20)}


VARIANTEN = [(r, m, e, w_) for r in ("fuenf", "luecke") for m in (1, -1) for e in ("schluss", "eroeffnung", "tag1", "tag5", "tag20") for w_ in ("beide", "kauf")]
HALTEN = {"schluss": 0, "eroeffnung": 1, "tag1": 1, "tag5": 5, "tag20": 20}
vname = lambda v: f"{v[0]}_{'mit' if v[1] > 0 else 'gegen'}_{v[2]}_{v[3]}"


def ausgaenge(b: pd.DataFrame, m: dict, fuellen: bool = True) -> dict[str, np.ndarray]:
    """Rendite je Zeile vom Einstieg 9:36 Uhr bis zu jedem Ausgang. Fehlt der Kurs am Ausgangstag, gilt der letzte gültige Schluss."""
    T = len(m["tage"])
    c = pd.DataFrame(np.where(m["ok"], m["c"], np.nan))
    c = (c.ffill() if fuellen else c).to_numpy()
    o = np.where(m["ok"], m["o5"], np.nan)
    t, j, e = b["t"].to_numpy(), b["j"].to_numpy(), b["e576"].to_numpy(float)
    aus = {}
    for k, h in HALTEN.items():
        z = t + h
        gut = z < T
        z = np.where(gut, z, 0)
        p = b["c"].to_numpy(float) if k == "schluss" else c[z, j].astype(float)
        if k == "eroeffnung":
            q = o[z, j].astype(float)
            p = np.where(np.isfinite(q), q, c[t, j]) if fuellen else q
        aus[k] = np.where(gut, p / e - 1, np.nan)
    return aus


def rettung(b: pd.DataFrame, zul: np.ndarray, oben: np.ndarray, r: dict, T: int, kosten: float = 1e-3, lesart: str = "gegen_schnitt", markt: dict | None = None) -> dict[str, np.ndarray]:
    """40 Reihen: je Tag Mittel der Trades gegen den Schnitt aller zugelassenen Aktien, nach Kosten. Leer, wenn kein Trade."""
    t = b["t"].to_numpy()
    richtung = {"fuenf": b["s"].to_numpy(float), "luecke": np.sign(b["o5"].to_numpy(float) - b["vortag"].to_numpy(float))}
    reihen = {}
    schnitt = {}
    for k, x in r.items():
        if markt is not None:
            schnitt[k] = markt[k]
            continue
        gut = zul & np.isfinite(x)
        with np.errstate(all="ignore"):
            schnitt[k] = np.bincount(t[gut], weights=x[gut], minlength=T) / np.bincount(t[gut], minlength=T)
    for v in VARIANTEN:
        s = richtung[v[0]] * v[1]
        x = r[v[2]]
        gut = oben & np.isfinite(x) & (s > 0 if v[3] == "kauf" else s != 0)
        tt, ss = t[gut], s[gut]
        y = ss * (x[gut] - schnitt[v[2]][tt]) if lesart != "minus_schnitt" else ss * x[gut] - schnitt[v[2]][tt]
        n = np.bincount(tt, minlength=T)
        with np.errstate(all="ignore"):
            reihen[vname(v)] = np.where(n > 0, np.bincount(tt, weights=y, minlength=T) / n - kosten, np.nan)
    return reihen


def lags(name: str) -> int:
    return max(10, 2 * HALTEN[name.split("_")[2]])


def beide_zeiten(reihen: dict, such: np.ndarray, pruef: np.ndarray) -> dict:
    aus = {}
    for k, x in reihen.items():
        a, b = nw(x[such], lags(k)), nw(x[pruef], lags(k))
        aus[k] = {"such_bp": a[0] * 1e4, "such_t": a[1], "pruef_bp": b[0] * 1e4, "pruef_t": b[1]}
    return aus


def sieger(v: dict) -> str:
    return max((k for k in v if np.isfinite(v[k]["such_t"])), key=lambda k: v[k]["such_t"])


def spy(m: dict) -> dict[str, np.ndarray]:
    """SPY im selben Zeitraum: Einstieg 9:36 Uhr, dieselben Ausgänge."""
    p = ABLAGE / "spy.parquet"
    if not p.exists():
        k = kerzen(laden("data/stocks/1m/S/SPY.parquet"))
        voll = pd.DataFrame(k["C"]).ffill(axis=1).to_numpy()
        pd.DataFrame({"o": k["O"][:, 0], "e": k["O"][:, 6], "c": voll[:, -1]}, index=pd.DatetimeIndex(k["tage"].astype("datetime64[s]"))).to_parquet(p)
    x = pd.read_parquet(p).reindex(m["tage"])
    e, c, o = (x[k].to_numpy(float) for k in "eco")
    v = lambda z, h: np.r_[z[h:], np.full(h, np.nan)] / e - 1
    return {"schluss": c / e - 1, "eroeffnung": v(o, 1), "tag1": v(c, 1), "tag5": v(c, 5), "tag20": v(c, 20)}


def umsatzart(m: dict) -> tuple[np.ndarray, dict]:
    """Ist der Umsatz roh oder um Splits bereinigt? Vergleich mit dem rohen Tagesschnitt der FINRA je Stichtag (halber Monat).
    Gibt je Tag und Aktie True, wenn der Umsatz bereinigt ist, und eine Übersicht."""
    si = teile("short_interest", 33, ["settlement", "avg_daily_volume", "symbol"])
    si["settlement"] = pd.to_datetime(si["settlement"])
    si = si[si["symbol"].isin(m["syms"]) & (si["avg_daily_volume"] > 0)].drop_duplicates(["settlement", "symbol"])
    stich = np.sort(si["settlement"].unique())
    adv = si.pivot(index="settlement", columns="symbol", values="avg_daily_volume").reindex(columns=m["syms"]).to_numpy(float)
    tage = m["tage"].to_numpy()
    T, S = m["v"].shape
    art = np.full((T, S), np.nan, np.float32)  # 1 bereinigt, 0 roh, leer unbekannt
    grund = np.full((len(stich), S), np.nan)
    hoehe = []
    for i in range(1, len(stich)):
        z = np.flatnonzero((tage > stich[i - 1]) & (tage <= stich[i]))
        if len(z) < 5:
            continue
        with np.errstate(all="ignore"):
            import warnings
            warnings.simplefilter("ignore", RuntimeWarning)
            y = np.log(np.nanmean(np.where(m["da"][z], m["v"][z], np.nan), axis=0) / adv[i])
            x = np.nanmedian(np.where(m["ok"][z], m["g"][z], np.nan), axis=0)
        ohne = np.abs(x) < .05
        grund[i] = np.where(ohne, y, np.nan)
        # bereinigt: y - x sieht aus wie bei Aktien ohne Split (0,3 bis 1,05), roh: y selbst
        passt = lambda q: np.maximum(np.maximum(np.log(.28) - q, q - np.log(1.1)), 0)
        mit = np.abs(x) >= .3
        a, b_ = passt(y - x), passt(y)
        klar = mit & (np.abs(a - b_) > .1)
        e = np.where(klar, (a < b_).astype(float), np.nan)
        art[z] = e[None, :]
        hoehe.append({"tag": str(stich[i])[:10], "ohne_split": float(np.nanmedian(np.exp(y[ohne]))), "anteil_hoch": float(np.nanmean(np.exp(y[ohne]) > .7)), "bereinigt_vor": float(np.nanmean(e[x > .3])), "bereinigt_rueck": float(np.nanmean(e[x < -.3])), "n_vor": int(np.isfinite(e[x > .3]).sum()), "n_rueck": int(np.isfinite(e[x < -.3]).sum())})
    return art, {"verlauf": hoehe}


def fenster14(m: dict, einheit: np.ndarray, zeilen: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """vm und rv neu gerechnet. einheit: Umrechnung des Umsatzes je Tag in heutige Aktien (Faktor F, wenn roh, 1, wenn schon bereinigt)."""
    T, S = m["v"].shape
    vm, rv = np.full((T, S), np.nan, np.float32), np.full((T, S), np.nan, np.float32)
    F = np.exp(m["g"].astype(float))
    for j in range(S):
        q = np.flatnonzero(m["ok"][:, j])
        if len(q) < 16:
            continue
        v, v5 = m["v"][q, j].astype(float) * einheit[q, j], m["v5"][q, j].astype(float) * einheit[q, j]
        with np.errstate(all="ignore"):
            vm[q, j], rv[q, j] = mittel14(v) / F[q, j], v5 / mittel14(v5)
    t, j = zeilen["t"].to_numpy(), zeilen["j"].to_numpy()
    return vm[t, j], rv[t, j]


def jahre(x: np.ndarray, tage: pd.DatetimeIndex, l: int) -> dict:
    aus = {}
    for y in sorted(set(tage.year)):
        m_, t = nw(x[tage.year == y], l)
        aus[str(y)] = [m_ * 1e4, t]
    return aus


def blockwurf(x: np.ndarray, block: int, n: int = 4000) -> float:
    """Anteil der Block-Stichproben, deren Mittel über null liegt."""
    x = x[np.isfinite(x)]
    rng = np.random.default_rng(49)
    k = int(np.ceil(len(x) / block))
    anf = rng.integers(0, len(x) - block + 1, (n, k))
    s = np.r_[0, np.cumsum(x)]
    return float(((s[anf + block] - s[anf]).sum(axis=1) > 0).mean())


def kalenderzeit(b: pd.DataFrame, m: dict, zul: np.ndarray, oben: np.ndarray, v: str, kosten: float = 1e-3) -> np.ndarray:
    """Dieselbe Variante ohne Überlappung: Jeden Tag laufen h Teildepots, gemessen wird die Tagesrendite aller zusammen gegen den Schnitt."""
    r, mit, e, w_ = v.split("_")
    h = HALTEN[e]
    T, S = m["c"].shape
    c = pd.DataFrame(np.where(m["ok"], m["c"], np.nan)).ffill().to_numpy(float)
    with np.errstate(all="ignore"):
        tagesr = np.nan_to_num(np.vstack([np.full(S, np.nan), c[1:] / c[:-1] - 1]))
    s = (b["s"].to_numpy(float) if r == "fuenf" else np.sign(b["o5"].to_numpy(float) - b["vortag"].to_numpy(float))) * (1 if mit == "mit" else -1)
    ein = b["c"].to_numpy(float) / b["e576"].to_numpy(float) - 1
    t, j = b["t"].to_numpy(), b["j"].to_numpy()
    gz, gt = zul & np.isfinite(ein), oben & np.isfinite(ein) & (s > 0 if w_ == "kauf" else s != 0)
    summe, anz = np.zeros(T), np.zeros(T)
    oz, ot = np.argsort(t[gz], kind="stable"), np.argsort(t[gt], kind="stable")
    zj, zt, ze = j[gz][oz], t[gz][oz], ein[gz][oz]
    tj, tt, te, ts = j[gt][ot], t[gt][ot], ein[gt][ot], s[gt][ot]
    for d in range(T):
        a0, a1 = np.searchsorted(zt, [d, d + 1])
        b0, b1 = np.searchsorted(tt, [d, d + 1])
        if a1 == a0 or b1 == b0 or d + h >= T:
            continue
        jz, jt, st = zj[a0:a1], tj[b0:b1], ts[b0:b1]
        # Kauf und Halten je Teildepot, Wert der Positionen wächst mit
        rz, rt = 1 + ze[a0:a1], 1 + te[b0:b1]
        summe[d] += (st * ((rt - 1) - (rz - 1).mean())).mean() - kosten / 2
        anz[d] += 1
        for k in range(d + 1, d + h + 1):
            nz, nt = rz * (1 + tagesr[k, jz]), rt * (1 + tagesr[k, jt])
            summe[k] += (st * ((nt - rt) - (nz - rz).mean())).mean() - (kosten / 2 if k == d + h else 0)
            anz[k] += 1
            rz, rt = nz, nt
    return np.where(anz > 0, summe / (h + 1), np.nan)


def auswerten() -> dict:
    b, m = tafeln()
    tage, T = m["tage"], len(m["tage"])
    print("Tage", T, "halbe raus", m["halbe"], "Aktien", len(m["syms"]), "Zeilen", len(b), flush=True)
    alt, neu = (tage >= "2016-01-01") & (tage < "2024-01-01"), tage >= "2024-01-01"
    such, pruef = tage < "2022-01-01", tage >= "2022-01-01"
    zul, oben = auswahl(b)
    n_zul, n_oben = np.bincount(b["t"][zul], minlength=T), np.bincount(b["t"][oben], minlength=T)
    start = int(np.argmax(n_oben > 0))
    alt, such = alt & (np.arange(T) >= start), such & (np.arange(T) >= start)
    x = b[oben]
    aus: dict = {"daten": {"aktien": len(m["syms"]), "tage": T, "erster": str(tage[start].date()), "letzter": str(tage[-1].date()), "zugelassen_je_jahr": {str(y): float(n_zul[tage.year == y].mean()) for y in sorted(set(tage.year))}, "unter20_tage": int((n_oben[start:] < 20).sum()),
                            "rv_mittel_top20": {str(y): float(z.median()) for y, z in x.groupby("jahr")["rv"]}, "ohne_9_36": int(x["e576"].isna().sum())}}
    # --- Frage 1
    f1: dict = {}
    for f in FASSUNGEN:
        for bp in (0, 1, 2, 5, 10):
            d, tr = depot(x, f, bp, T)
            f1[f"{f}_{bp}"] = {"paperzeit": kurz(d, tr, alt), "danach": kurz(d, tr, neu)}
        d, tr = depot(x, f, 0, T, .0035)
        f1[f"{f}_gebuehr"] = {"paperzeit": kurz(d, tr, alt), "danach": kurz(d, tr, neu)}
    aus["frage1"] = f1
    d, tr = depot(x, "sauber", 5, T)
    d0, tr0 = depot(x, "sauber", 0, T)
    aus["frage1_jahre_5bp"], aus["frage1_jahre_0bp"] = jahre(np.where(np.arange(T) >= start, d, np.nan), tage, 10), jahre(np.where(np.arange(T) >= start, d0, np.nan), tage, 10)
    aus["frage1_R_jahre"] = {str(y): [float(z["R"].mean()), float(z["Rn"].mean()), float(z["R"].median()), int(len(z))] for y, z in tr.groupby("jahr")}
    aus["frage1_seiten"] = {k: {z: [float(q["R"].mean()), float(q["Rn"].mean()), int(len(q))] for z, q in (("paperzeit", h[alt[h["t"]]]), ("danach", h[neu[h["t"]]]))} for k, h in (("kauf", tr[tr["s"] > 0]), ("leer", tr[tr["s"] < 0]))}
    # Ohne die extremsten Trades und ohne Kerzen mit unmöglichem Docht
    ex: dict = {}
    for name, ma in (("paperzeit", alt), ("danach", neu)):
        q = tr0[ma[tr0["t"].to_numpy()]].merge(tr[["t", "sym", "Rn", "r"]], on=["t", "sym"], suffixes=("", "_5"))
        weg = q["R"].abs() >= q["R"].abs().quantile(.999)
        doc = q["docht"] > 1
        k = q[~weg]
        tagw = lambda z: nw(np.bincount(z["t"], weights=z["r_5"], minlength=T)[ma], 10)
        ex[name] = {"R_alle": float(q["R"].mean()), "R_median": float(q["R"].median()), "R_ohne_01": float(k["R"].mean()), "Rn_ohne_01": float(k["Rn_5"].mean()), "tag_bp_t_ohne_01": [tagw(k)[0] * 1e4, tagw(k)[1]], "R_ohne_docht": float(q["R"][~doc].mean()), "Rn_ohne_docht": float(q["Rn_5"][~doc].mean()), "docht_trades": int(doc.sum()),
                    "R_groesste": [[r.sym, str(tage[r.t].date()), round(float(r.R), 1)] for r in q.reindex(q["R"].abs().sort_values(ascending=False).index).head(12).itertuples()], "ohne_beste_10_tage_bp": float(np.sort(d[ma])[:-10].mean() * 1e4)}
    aus["frage1_extrem"] = ex
    # Eichung an echten Kerzen mit gewürfelten Vorzeichen
    aus["eichung_echt"] = {f: {z: [float(x[f"wurf_{f}"][ma[x["t"]]].mean()), float(x[f"wurf_{f}"][ma[x["t"]]].std() / np.sqrt(x[f"wurf_{f}"][ma[x["t"]]].notna().sum()))] for z, ma in (("paperzeit", alt), ("danach", neu))} for f in FASSUNGEN}
    aus["eichung_jahre"] = {str(y): float(z.mean()) for y, z in x.groupby("jahr")["wurf_sauber"]}
    # Nach relativem Umsatz, alle zugelassenen
    q = b[zul]
    _, tq = depot(q, "sauber", 5, T)
    tq["rv"] = q.loc[q["sauber_ein"].notna(), "rv"].to_numpy()
    aus["nach_rv"] = {str(k): [float(z["R"].mean()), float(z["Rn"].mean()), int(len(z))] for k, z in tq.groupby(pd.cut(tq["rv"], [0, .5, 1, 1.5, 2, 3, 5, 10, 20, 1e9]), observed=True)}
    aus["ohne_stopp"] = {z: [float(tr0["ohne_stopp"][ma[tr0["t"]]].mean() * 1e4), nw(np.where(np.bincount(tr0["t"], minlength=T) > 0, np.bincount(tr0["t"], weights=tr0["ohne_stopp"], minlength=T) / np.maximum(np.bincount(tr0["t"], minlength=T), 1), np.nan)[ma], 10)[1]] for z, ma in (("paperzeit", alt), ("danach", neu))}
    # --- Frage 2
    r = ausgaenge(b, m)
    markt = spy(m)
    reihen = rettung(b, zul, oben, r, T)
    v40 = beide_zeiten(reihen, such, pruef)
    s = sieger(v40)
    aus["varianten"], aus["sieger"], aus["sieger_werte"] = v40, s, v40[s]
    zaehl = lambda v: {"pruef_t2": int(sum(z["pruef_bp"] > 0 and z["pruef_t"] >= 2 for z in v.values())), "pruef_plus": int(sum(z["pruef_bp"] > 0 for z in v.values())), "such_t2": int(sum(z["such_bp"] > 0 and z["such_t"] >= 2 for z in v.values())), "pruef_minus_t2": int(sum(z["pruef_t"] <= -2 for z in v.values()))}
    aus["zaehlung"] = zaehl(v40)
    aus["rangliste"] = [[k, round(v40[k]["such_t"], 2), round(v40[k]["pruef_bp"], 1), round(v40[k]["pruef_t"], 2)] for k in sorted(v40, key=lambda k: -v40[k]["such_t"])[:10]]
    h = s.split("_")[2]
    gz = r[h]
    L = lags(s)
    z = reihen[s]
    si: dict = {"jahre": jahre(np.where(np.arange(T) >= start, z, np.nan), tage, L), "n_tage": [int(np.isfinite(z[such]).sum()), int(np.isfinite(z[pruef]).sum())]}
    si["t_lags"] = {str(l): [nw(z[such], l)[1], nw(z[pruef], l)[1]] for l in (0, 5, 10, 20, 40, 60, 80)}
    bl = max(2 * HALTEN[h], 10)
    si["block_anteil_ueber_null"] = [blockwurf(z[such], bl), blockwurf(z[pruef], bl)]
    if HALTEN[h] > 1:
        si["ohne_ueberlappung"] = {n_: [float(np.mean([nw(z[ma][k::HALTEN[h]], 0)[1] for k in range(HALTEN[h])])), float(np.min([nw(z[ma][k::HALTEN[h]], 0)[1] for k in range(HALTEN[h])])), float(np.max([nw(z[ma][k::HALTEN[h]], 0)[1] for k in range(HALTEN[h])]))] for n_, ma in (("such", such), ("pruef", pruef))}
    if h != "eroeffnung":
        kz = kalenderzeit(b, m, zul, oben, s)
        si["kalenderzeit"] = {n_: [nw(kz[ma], 10)[0] * 1e4, nw(kz[ma], 10)[1], nw(kz[ma], 10)[0] * 252] for n_, ma in (("such", such), ("pruef", pruef))}
    # Andere Lesarten und Vergleiche
    ander = lambda rr, name=s: [nw(rr[name][such], L)[0] * 1e4, nw(rr[name][such], L)[1], nw(rr[name][pruef], L)[0] * 1e4, nw(rr[name][pruef], L)[1]]
    si["gegen_spy"] = ander(rettung(b, zul, oben, r, T, markt=markt))
    si["ohne_vergleich"] = ander(rettung(b, zul, oben, r, T, markt={k: np.zeros(T) for k in r}))
    for l_ in ("minus_schnitt",):
        w2 = beide_zeiten(rettung(b, zul, oben, r, T, lesart=l_), such, pruef)
        si["lesart_minus_schnitt"] = {"sieger": sieger(w2), "werte": w2[sieger(w2)], "gleicher": w2[s], "zaehlung": zaehl(w2)}
    r_leer = ausgaenge(b, m, fuellen=False)
    si["ohne_auffuellen"] = ander(rettung(b, zul, oben, r_leer, T))
    si["ohne_kosten"] = ander(rettung(b, zul, oben, r, T, kosten=0))
    # Extreme Trades, kleine Aktien, Preis, Ausfälle
    ri = (b["s"].to_numpy(float) if s.startswith("fuenf") else np.sign(b["o5"].to_numpy(float) - b["vortag"].to_numpy(float))) * (1 if "_mit_" in s else -1)
    nimmt = oben & np.isfinite(gz) & (ri > 0 if s.endswith("kauf") else ri != 0)
    grenze = np.quantile(np.abs(gz[nimmt]), .999)
    si["ohne_01_extrem"] = ander(rettung(b, zul, oben & ~(np.abs(gz) >= grenze), r, T))
    si["gekappt_01"] = ander(rettung(b, zul, oben, {h: np.clip(gz, -grenze, grenze)} | {k: v for k, v in r.items() if k != h}, T))
    si["extreme"] = [[b["sym"].iat[i], str(b["tag"].iat[i].date()), round(float(gz[i]), 2), int(ri[i])] for i in np.flatnonzero(nimmt)[np.argsort(-np.abs(gz[nimmt]))[:15]]]
    wert = b["wert"].to_numpy(float)
    si["boersenwert"] = {n_: ander(rettung(b, zul, oben & (wert >= u) & (wert < o_), r, T)) + [int((nimmt & (wert >= u) & (wert < o_)).sum())] for n_, u, o_ in (("unter_1_mrd", 0, 1e9), ("1_bis_5", 1e9, 5e9), ("5_bis_20", 5e9, 2e10), ("ueber_20", 2e10, 1e15))}
    preis = (b["o5"] * b["F"]).to_numpy(float)
    si["preis"] = {n_: ander(rettung(b, zul, oben & (preis >= u) & (preis < o_), r, T)) for n_, u, o_ in (("5_bis_10", 0, 10), ("10_bis_50", 10, 50), ("ueber_50", 50, 1e9))}
    y = (ri * gz)[nimmt]
    tp = pruef[b["t"].to_numpy()[nimmt]]
    ueber = v40[s]["pruef_bp"] / 1e4
    si["trades"] = [int((~tp).sum()), int(tp.sum())]
    si["trade_mittel_median"] = [float(np.mean(y[tp])), float(np.median(y[tp]))]
    si["ausfall_noetig"] = {"bei_minus_50": ueber / (.5 + ueber) if ueber > 0 else None, "bei_minus_90": ueber / (.9 + ueber) if ueber > 0 else None}
    letzter = np.where(m["ok"].any(axis=0), T - 1 - m["ok"][::-1].argmax(axis=0), 0)
    si["verschwunden"] = {"aktien": int((letzter < T - 25).sum()), "trades": int((letzter[b["j"].to_numpy()[nimmt]] < T - 25).sum())}
    aus["sieger_gegenproben"] = si
    # --- Splits und Umsatzart
    aus["splits"] = splitprobe(b, m, zul, oben, r, such, pruef, alt, neu, s)
    # Weg der 20 nach dem Einstieg
    xx = x[x["e576"].notna()]
    weg = {str(k): (xx[f"w{k}"] / xx["e576"] - 1) for k in MARKEN} | {"960": xx["c"] / xx["e576"] - 1}
    aus["weg"] = {n_: {k: [float(z[ma[xx["t"]]].mean() * 1e4), float((z * xx["s"])[ma[xx["t"]]].mean() * 1e4)] for k, z in weg.items()} for n_, ma in (("such", such), ("pruef", pruef))}
    return aus


def splitprobe(b, m, zul, oben, r, such, pruef, alt, neu, s) -> dict:
    """Stehen Aktien nach einem Split zu Unrecht unter den 20? Und was ändert es, den Umsatz richtig umzurechnen?"""
    T = len(m["tage"])
    aus: dict = {}
    nah = (b["seit_split"] <= 13).to_numpy()
    aus["anteil_top20_nach_split"] = float(nah[oben].mean())
    aus["anteil_zugelassen_nach_split"] = float(nah[zul].mean())
    vorw, rueck = nah & (b["splitgroesse"] < 0).to_numpy(), nah & (b["splitgroesse"] > 0).to_numpy()
    aus["top20_nach_vorwaerts"], aus["top20_nach_rueckwaerts"] = int((vorw & oben).sum()), int((rueck & oben).sum())
    aus["zugelassen_nach_vorwaerts"], aus["zugelassen_nach_rueckwaerts"] = int((vorw & zul).sum()), int((rueck & zul).sum())
    tag = b["seit_split"].to_numpy()
    aus["rv_median_nach_rueckwaerts"] = {str(k): [round(float(b["rv"][zul & rueck_ & (tag >= u) & (tag <= o)].median()), 2), round(float(b["rv_ohne"][zul & rueck_ & (tag >= u) & (tag <= o)].median()), 2)] for rueck_ in [(b["splitgroesse"] > 0).to_numpy()] for k, u, o in (("0", 0, 0), ("1-5", 1, 5), ("6-13", 6, 13), ("14-30", 14, 30))}
    aus["rv_median_nach_vorwaerts"] = {str(k): [round(float(b["rv"][zul & v_ & (tag >= u) & (tag <= o)].median()), 2), round(float(b["rv_ohne"][zul & v_ & (tag >= u) & (tag <= o)].median()), 2)] for v_ in [(b["splitgroesse"] < 0).to_numpy()] for k, u, o in (("0", 0, 0), ("1-5", 1, 5), ("6-13", 6, 13), ("14-30", 14, 30))}
    art, bericht = umsatzart(m)
    v = pd.DataFrame(bericht["verlauf"])
    v["jahr"] = v["tag"].str[:4]
    aus["umsatz_gegen_finra"] = {j: {k: round(float(z[k].mean()), 3) for k in ("ohne_split", "anteil_hoch", "bereinigt_vor", "bereinigt_rueck", "n_vor", "n_rueck")} for j, z in v.groupby("jahr")}
    # Umrechnung je Tag: bekannt aus dem Vergleich, sonst nächster bekannter Tag derselben Aktie, vor dem ersten FINRA-Stichtag bereinigt
    a = pd.DataFrame(art)
    a = a.ffill().bfill().fillna(1.0).to_numpy()
    F = np.exp(m["g"].astype(float))
    einheit = np.where(a > .5, 1.0, F)
    b = b.copy()
    b["vm_k"], b["rv_k"] = fenster14(m, einheit, b)
    b["vm_r"], b["rv_r"] = fenster14(m, F, b)
    aus["selbsttest_roh"] = [float(np.nanmax(np.abs(b["rv_r"] / b["rv"] - 1))), float(np.nanmax(np.abs(b["vm_r"] / b["vm"] - 1)))]
    zk, ok = auswahl(b, "vm_k", "rv_k")
    aus["zugelassen_anders"] = {"nur_regel": int((zul & ~zk).sum()), "nur_richtig": int((zk & ~zul).sum()), "beide": int((zul & zk).sum())}
    aus["top20_gleich"] = {str(j): float((oben & ok & (b["jahr"] == j)).sum() / max((oben & (b["jahr"] == j)).sum(), 1)) for j in sorted(b["jahr"].unique())}
    erg: dict = {}
    for n_, z_, o_ in (("umsatz_richtig", zk, ok), ("ohne_split_tage", zul & ~nah, None)):
        if o_ is None:
            c = b.copy()
            c.loc[nah, "vm"] = 0
            z_, o_ = auswahl(c)
        q = b[o_]
        zeile = {}
        for bp in (0, 5):
            d, tr = depot(q, "sauber", bp, T)
            zeile[f"sauber_{bp}"] = {"paperzeit": kurz(d, tr, alt), "danach": kurz(d, tr, neu)}
        w40 = beide_zeiten(rettung(b, z_, o_, r, T), such, pruef)
        zeile |= {"sieger": sieger(w40), "sieger_werte": w40[sieger(w40)], "alter_sieger": w40[s], "pruef_t2": [k for k, z in w40.items() if z["pruef_bp"] > 0 and z["pruef_t"] >= 2]}
        erg[n_] = zeile
    aus["ergebnis"] = erg
    return aus


def zusatz() -> dict:
    """Nach dem Vergleich mit der Studie: Woher kommen die Unterschiede, und welche Kurse sind falsch?"""
    aus: dict = {}
    b, m = tafeln()
    tage, T = m["tage"], len(m["tage"])
    alt, neu = tage < "2024-01-01", tage >= "2024-01-01"
    such, pruef = tage < "2022-01-01", tage >= "2022-01-01"
    zul, oben = auswahl(b)
    x = b[oben]

    def beide(q: pd.DataFrame) -> dict:
        e = {}
        for f in FASSUNGEN:
            for n_, kw in (("frei", dict(bp=0)), ("gebuehr", dict(bp=0, gebuehr=.0035)), ("5bp", dict(bp=5))):
                d, tr = depot(q, f, kw["bp"], T, kw.get("gebuehr", 0))
                e[f"{f}_{n_}"] = {z: {k: v for k, v in kurz(d, tr, ma).items() if k in ("tag_bp", "t", "gesamt", "R_vor", "R_nach", "trades")} for z, ma in (("paperzeit", alt), ("danach", neu))}
        return e

    # 1. Berührung des Hochs reicht als Ausbruch
    y = x.copy()
    for f in FASSUNGEN:
        y[f"{f}_ein"], y[f"{f}_aus"] = y[f"b_{f}_ein"], y[f"b_{f}_aus"]
    aus["beruehrung"] = beide(y)
    # 2. Falsche Kurse: Sprünge von Minute zu Minute über 25 %, Tagessprünge wie ein Split ohne Änderung des Faktors
    gross = (b["minsprung"] > np.log(1.25)).to_numpy()
    aus["minutensprung"] = {"zugelassen": int((gross & zul).sum()), "top20": int((gross & oben).sum()), "liste": [[r.sym, str(r.tag.date()), round(float(np.exp(r.minsprung)), 2), round(float(r.docht_o), 1), round(float(r.docht_u), 1), round(float(r.s * (r.sauber_aus - r.sauber_ein) / (.1 * r.atr)), 1), round(float(r.c / r.vortag), 3)] for r in b[gross & oben].sort_values("minsprung", ascending=False).head(40).itertuples()]}
    aus["ohne_minutensprung"] = beide(b[oben & ~gross])
    c = np.where(m["ok"], m["c"], np.nan).astype(float)
    with np.errstate(all="ignore"):
        q = np.log(c[1:] / c[:-1])
        teiler = np.log(np.array([1.5, 2, 3, 4, 5, 6, 7, 8, 10, 15, 20, 25, 30, 40, 50]))
        nah = (np.abs(q) > np.log(1.45)) & (np.min(np.abs(np.abs(q)[:, :, None] - teiler[None, None, :]), axis=2) < .02) & (np.abs(m["g"][1:] - m["g"][:-1]) < .05)
    zt, zj = np.nonzero(nah)
    verdacht = np.zeros((T, len(m["syms"])), bool)
    for a_, j_ in zip(zt, zj):
        verdacht[max(a_ - 20, 0):a_ + 1, j_] = True  # Haltedauern bis 20 Tage, die über den Sprung laufen
    v = verdacht[b["t"].to_numpy(), b["j"].to_numpy()]
    aus["tagessprung_wie_split"] = {"tage": int(len(zt)), "top20_fenster": int((v & oben).sum()), "liste": [[str(m["syms"][j_]), str(tage[a_ + 1].date()), round(float(np.exp(q[a_, j_])), 3)] for a_, j_ in zip(zt, zj) if verdacht[a_, j_] and (oben & (b["j"].to_numpy() == j_) & (b["t"].to_numpy() <= a_) & (b["t"].to_numpy() >= a_ - 20)).any()][:60]}
    r = ausgaenge(b, m)
    w40 = beide_zeiten(rettung(b, zul & ~v & ~gross, oben & ~v & ~gross, r, T), such, pruef)
    aus["frage2_ohne_verdacht"] = {"sieger": sieger(w40), "werte": w40[sieger(w40)], "luecke_gegen_tag5_beide": w40["luecke_gegen_tag5_beide"], "luecke_gegen_tag20_beide": w40["luecke_gegen_tag20_beide"], "pruef_t2": [k for k, z in w40.items() if z["pruef_t"] >= 2]}
    # CRWD: nur Verhältnisse, keine Kurse
    for s_ in ("CRWD", "MRNA"):
        j_ = int(np.searchsorted(m["syms"], s_))
        z_ = np.flatnonzero(tage >= "2026-04-15")
        aus[f"probe_{s_}"] = [[str(tage[k].date()), round(float(np.exp(m["g"][k, j_])), 3), round(float(m["c"][k, j_] / m["c"][k - 1, j_]), 3), round(float(m["o5"][k, j_] / m["c"][k - 1, j_]), 3), bool(m["ok"][k, j_])] for k in z_ if abs(np.log(m["c"][k, j_] / m["c"][k - 1, j_])) > .1 or not m["ok"][k, j_] or abs(np.log(m["o5"][k, j_] / m["c"][k - 1, j_])) > .1][:40]
        h = b[(b["sym"] == s_) & (b["tag"] >= "2026-04-15") & ((b["minsprung"] > .1) | (b["docht_o"] > 1) | (b["docht_u"] > 1))]
        aus[f"kerzen_{s_}"] = [[str(q_.tag.date()), round(float(np.exp(q_.minsprung)), 3), round(float(q_.docht_o), 2), round(float(q_.docht_u), 2), round(float(q_.h / q_.l), 3)] for q_ in h.itertuples()][:40]
    # 3. Kleine Aktien nach Seite und Jahr, Variante des Siegers
    e = r["tag20"]
    lu = -np.sign(b["o5"].to_numpy(float) - b["vortag"].to_numpy(float))
    klein_ = oben & (b["wert"].to_numpy(float) < 1e9) & np.isfinite(e) & (lu != 0)
    aus["klein"] = {"kauf": rand(b, zul, klein_ & (lu > 0), r, T, such, pruef), "leer": rand(b, zul, klein_ & (lu < 0), r, T, such, pruef), "jahre": {str(y_): int(n_) for y_, n_ in b["jahr"][klein_].value_counts().sort_index().items()}, "aktien": int(b["sym"][klein_].nunique()),
                    "mittel_je_jahr": jahre(rettung(b, zul, klein_, r, T)["luecke_gegen_tag20_beide"], tage, 40)}
    # Einzelne Trades, an denen der Sieger hängt
    k_ = oben & np.isfinite(e) & (lu != 0)
    reihe = rettung(b, zul, oben, r, T)
    def beitrag(name: str, h_: int) -> float:
        q_ = reihe[name][such]
        q_ = q_[np.isfinite(q_)]
        return float(q_[np.argsort(-np.abs(q_))[:h_]].sum() / len(q_) * 1e4)  # was die zehn größten Tage zum Mittel beitragen
    aus["groesste_10_tage_bp"] = {n_: beitrag(n_, 10) for n_ in ("luecke_gegen_tag20_beide", "luecke_gegen_tag5_beide")}
    # Rausfiltern nach dem Schluss: Zeilen, die nur wegen des heutigen Schlusskurses fehlen
    aus["heute_verworfen"] = int(((np.isfinite(m["g"])) & ~m["ok"] & np.vstack([np.zeros((1, len(m["syms"])), bool), m["ok"][:-1]])).sum())
    del b, x, y
    # 4. Wie die Studie: Faktor aufgefüllt, übersehene Fonds dabei
    b, m = tafeln(weit=True)
    zul, oben = auswahl(b)
    f_ = b["sym"].isin(FONDS).to_numpy()
    T2 = len(m["tage"])
    aus["uebersehene_fonds"] = {"zeilen_zugelassen": int((f_ & zul).sum()), "top20": int((f_ & oben).sum()), "anteil_top20": float((f_ & oben).sum() / oben.sum()), "je_jahr": {str(k): int(n_) for k, n_ in b["jahr"][f_ & oben].value_counts().sort_index().items()}, "wer": {k: int(n_) for k, n_ in b["sym"][f_ & oben].value_counts().head(15).items()}}
    c2 = pd.read_parquet(ABLAGE / "a_0000.parquet", columns=["sym"])
    aus["aufgefuellt"] = {"top20": int((b["wert"].isna().to_numpy() & ~f_ & oben).sum()), "wer": {k: int(n_) for k, n_ in b["sym"][b["wert"].isna().to_numpy() & ~f_ & oben].value_counts().head(20).items()}}
    del c2
    if T2 == T:
        r = ausgaenge(b, m)
        for n_, z_ in (("wie_studie", np.ones(len(b), bool)), ("nur_aufgefuellt", ~f_)):
            zz, oo = auswahl(b[z_].reset_index(drop=True))
            bb = b[z_].reset_index(drop=True)
            rr = {k: v_[z_] for k, v_ in r.items()}
            w40 = beide_zeiten(rettung(bb, zz, oo, rr, T), such, pruef)
            d, tr = depot(bb[oo], "sauber", 5, T)
            aus[n_] = {"sauber_5": {z: kurz(d, tr, ma) for z, ma in (("paperzeit", alt), ("danach", neu))}, "sieger": sieger(w40), "werte": w40[sieger(w40)], "varianten": w40, "pruef_t2": [k for k, z in w40.items() if z["pruef_t"] >= 2]}
        r2 = ausgaenge(b, m, fuellen=False)
        w40 = beide_zeiten(rettung(b, zul, oben, r2, T), such, pruef)
        aus["wie_studie_ohne_auffuellen"] = {"sieger": sieger(w40), "werte": w40[sieger(w40)], "luecke_gegen_tag20_beide": w40["luecke_gegen_tag20_beide"], "luecke_gegen_tag5_beide": w40["luecke_gegen_tag5_beide"]}
        lu = -np.sign(b["o5"].to_numpy(float) - b["vortag"].to_numpy(float))
        neu_ = oben & b["wert"].isna().to_numpy() & ~f_ & np.isfinite(r["tag20"])
        o_ = np.flatnonzero(neu_)[np.argsort(-np.abs(r["tag20"][neu_]))[:12]]
        aus["groesste_neue"] = [[b["sym"].iat[i], str(b["tag"].iat[i].date()), round(float(r["tag20"][i]), 2), int(lu[i])] for i in o_]
    return aus


def rand(b, zul, maske, r, T, such, pruef) -> list:
    x = rettung(b, zul, maske, r, T)["luecke_gegen_tag20_beide"]
    return [nw(x[such], 40)[0] * 1e4, nw(x[such], 40)[1], nw(x[pruef], 40)[0] * 1e4, nw(x[pruef], 40)[1], int(maske.sum())]


def rechnen() -> dict:
    import shutil

    shutil.rmtree(w.ORT / "gegen49_v1", ignore_errors=True)
    stufe1()
    try:
        return auswerten() | {"zusatz": zusatz()}
    except Exception as e:  # noqa: BLE001 - Ablage soll auch dann gespeichert werden
        traceback.print_exc()
        return {"fehler": f"{type(e).__name__}: {e}"}
