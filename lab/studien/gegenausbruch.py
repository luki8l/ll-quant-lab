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

STAND = "gegen49_v1"
ABLAGE = w.ORT / STAND
AB, BIS = "2016-01-04", "2026-10-21"
KURZTAGE = np.unique(np.r_[KURZ.to_numpy().astype("datetime64[D]"), np.array(["2026-11-27"], "datetime64[D]")])
MARKEN = (580, 585, 600, 630, 660, 720, 780, 840, 900, 930)
TAG_NS, MIN_NS = 86_400_000_000_000, 60_000_000_000
FASSUNGEN = ("streng", "gnaedig", "sauber")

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
""".split()) - {"BTC1"}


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


def handel(O, H, L, C, s, marke_h, marke_l, atr) -> dict[str, np.ndarray]:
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
        aus_j = erste((h > marke[:, None]) & (j >= 5))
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


def aktie(sym: str, d: pd.DataFrame, roh: pd.Series, boerse: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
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
        for m in MARKEN:
            z[f"w{m}"] = voll[:, m - 570 - 1]
        att = z["atr"].to_numpy()
        z["docht_o"] = np.nanmax(H[:, 5:] - np.fmax(O, C)[:, 5:], axis=1) / att
        z["docht_u"] = np.nanmax(np.fmin(O, C)[:, 5:] - L[:, 5:], axis=1) / att
        s = np.sign(z["c5"].to_numpy() - z["o5"].to_numpy())
        z["s"] = s
        for k_, x_ in handel(O, H, L, C, s, z["h5"].to_numpy(), z["l5"].to_numpy(), att).items():
            z[k_] = x_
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
    ta, tb, fehler = [], [], []
    for sym, pfad, roh, wert in liste:
        try:
            a, b = aktie(sym, lader(pfad), roh, wert)
        except Exception as e:  # noqa: BLE001
            fehler.append(f"{sym}: {type(e).__name__} {str(e)[:80]}")
            continue
        for x, l in ((a, ta), (b, tb)):
            if len(x):
                x.insert(0, "sym", sym)
                l.append(klein(x))
    ABLAGE.mkdir(parents=True, exist_ok=True)
    for art, l in (("b", tb), ("a", ta)):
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
    syms = sorted((set(mc["symbol"].unique()) & set(da)) - FONDS)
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


def rechnen() -> dict:
    """Erster kleiner Lauf: Kürzel zeigen, wenige Aktien mit Splits durch die ganze Kette, Umsatz roh oder bereinigt."""
    da = dateien()
    mc = boersenwerte()
    syms = sorted((set(mc["symbol"].unique()) & set(da)) - FONDS)
    print(len(syms), " ".join(syms), flush=True)
    print("gestrichen", sorted((set(mc["symbol"].unique()) & set(da)) & FONDS), flush=True)
    si = teile("short_interest", 33, ["settlement", "avg_daily_volume", "symbol"])
    si["settlement"] = pd.to_datetime(si["settlement"])
    probe = "NVDA TSLA AAPL AMZN GOOGL AVGO CMG MNST FAST CPRT SRE ODFL MLI TTEK NLY HPP IVR ARR CIM AEVA EAF LODE ACET DFDV TENX GE C NFLX PANW ORLY WMT LRCX ANET SHOP GME AMC AAL SIRI LCID SPCE CLOV TLRY PLUG FCEL WKHS XOM KO".split()
    for s in probe:
        if s not in da or s not in set(syms):
            print(s, "fehlt")
            continue
        x = mc[mc["symbol"] == s].set_index("date")
        t0 = time.time()
        d = laden(da[s])
        t1 = time.time()
        a, b = aktie(s, d, x["close"], x["market_cap"])
        t2 = time.time()
        a = a.set_index("tag")
        z = a[a["ok"]]
        seg = (z["g"].diff().abs() > .15).cumsum()
        y = si[si["symbol"] == s].drop_duplicates("settlement").set_index("settlement")["avg_daily_volume"].sort_index()
        # mittlerer Umsatz der Minuten im Zeitraum zwischen zwei Stichtagen gegen den rohen Durchschnitt der FINRA
        kap = {}
        for v, e in zip(y.index[:-1], y.index[1:]):
            q = a["v"][(a.index > v) & (a.index <= e)]
            if len(q) >= 5 and y[e] > 0:
                kap[e] = float(q.mean() / y[e])
        kap = pd.Series(kap, dtype=float)
        teile_ = []
        for n, g in z.groupby(seg):
            kk = kap[(kap.index >= g.index[0]) & (kap.index <= g.index[-1])] if len(kap) else kap
            teile_.append((str(g.index[0].date()), round(float(np.exp(g["g"].median())), 4), "Umsatz/FINRA", round(float(kk.median()), 3) if len(kk) else None, "gerade", round(float(g["gerade"].mean()), 2), "Bruch", round(float(g["bruch"].mean()), 2), "aussen", round(float(g["aussen"].mean()))))
        print(s, len(d), str(d["volume"].dtype), "Tage", len(a), "ungültig", int((~a["ok"] & ~a["kurz"]).sum()), "Zeilen b", len(b), f"{t1 - t0:.1f}s {t2 - t1:.1f}s", teile_[:12], flush=True)
    return {"probe": True}


if __name__ == "__main__":
    try:
        print(rechnen())
    except Exception:  # noqa: BLE001
        traceback.print_exc()
