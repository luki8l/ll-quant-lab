"""Nr. 49, Ausbruch am Morgen: die 20 Aktien mit dem ungewöhnlichsten Umsatz in den ersten fünf Minuten. Regeln in REGELN.md, Nr. 49."""
from __future__ import annotations

import concurrent.futures as cf
import io
import re
import time
from itertools import product

import numpy as np
import pandas as pd

from . import werkzeug as w
from .eindeckung import KUERZEL, teile
from .endspurt import DATEN, dateien
from .indikatoren import newey
from .schlussdruck import KURZ

HALB = pd.DatetimeIndex(KURZ).union(pd.to_datetime(["2026-11-27", "2026-12-24"]))
FONDS = set("""
AAAU AGQ ARKB BAR BAVA BCHG BCI BDRX BDRY BHYP BITA BITB BITO BITW BITX BNKU BNO BOIL BRRR BSOL BTC BTCO BTCW BWET BWOW CANE CEF CETH CLNK COMT CORN
CPER CROC CYB DBA DBB DBC DBE DBO DBP DBS DEFI DGAZ DGL DGLD DGP DIA DJCI DJP DNO DOGE DSLV DTO DWT DWTI DZZ ETCG ETH ETHA ETHE ETHV ETHW EUFX EUO
EVIX EZBC EZET FBTC FETH FSOL FTGC FXA FXB FXC FXCH FXE FXF FXS FXSG FXY GAVA GBTC GBTCX GCC GDLC GDOG GLD GLDI GLDM GLL GLNK GLTR GRN GSG GSOL GSP
GSUI GXRP HBR HODL HYPG IAU IAUM IBIT ICI JNUG KOLD KRBN LCDS LTC1 LTCC LTCN MDY MNRS MSBT NCIQ OBTC OIL OILK OUNZ OWNB PALL PDBC PHYS PLTM PPLT PSLV
QETH QQQ RJA RJI RJN RJZ SCO SGOL SIVR SLV SLVO SOEZ SOLC SOLZ SOYB SPPP SPY SUIS SVIX SVXY TAGS TBT TDOG TETH THYP TILL TMF TMV TOXR TSOL TSUI TVIX
UBT UCO UCOP UDN UGA UGAZ UGL UGLD UHN ULE UMI UNG UNL USAG USCI USDU USL USLV USO USOI UUP UVIX UVXY UWT UWTI VAVX VBNB VIIX VIIZ VIXM VIXY VMAX VSOL
VXX VXZ WEAT XIV XRP XRPC XRPZ XVZ XXRP YCL YCS ZCSH ZIV ZSL
""".split())
PAPER_BIS, SUCHE_BIS = pd.Timestamp("2023-12-31"), pd.Timestamp("2021-12-31")
KOSTEN, GEBUEHR = 5e-4, .0035  # 0,05 % je Weg; Gebühr des Papers in Dollar je Aktie und Weg
PLAETZE, STOPP = 20, .10
MARKEN = [580, 585, 590, 600, 615, 630, 660, 690, 720, 780, 840, 900, 930]
HALTEN = ["schluss", "nacht", "tag1", "tag5", "tag20"]
TAGE = {"schluss": 1, "nacht": 1, "tag1": 1, "tag5": 5, "tag20": 20}
FASSUNGEN = ("sauber", "streng", "gnaedig")
VARIANTEN = list(product(["kerze", "luecke"], HALTEN, [1, -1], ["beide", "kauf"]))
WUERFE = 5
NAMEN_HANDEL = ["e", "aus_streng", "aus_gnaedig", "minute", "e2", "aus_sauber"]
NAMEN_ZUFALL = ["e", "aus_streng", "aus_gnaedig", "e2", "aus_sauber", "e3", "aus_wahr"]
name = lambda v: f"{v[0]}_{v[1]}_{'mit' if v[2] > 0 else 'gegen'}_{v[3]}"


# --- Je Aktie ------------------------------------------------------------------------------------------------------------

def handel(o, h, l, c, seite: int, marke: float, atr: float) -> tuple[float, float, float, int, float, float] | None:
    """Ein Ausbruch. o, h, l, c: Minuten ab 9:35. Gibt Einstieg, Ausstieg streng, Ausstieg gnädig, die Minute des Einstiegs
    sowie Einstieg und Ausstieg der sauberen Fassung zurück. In der Einstiegsminute ist nicht bekannt, ob das Tief vor oder nach dem Einstieg kam.
    Streng zählt es, gnädig nicht. Sauber steigt erst zur Eröffnung der nächsten Minute ein, dann ist nichts mehr unklar."""
    da = h >= marke if seite > 0 else l <= marke
    if not da.any():
        return None
    i = int(np.argmax(da))
    offen = o[i] >= marke if seite > 0 else o[i] <= marke
    e = o[i] if offen else marke
    s = e - seite * STOPP * atr
    unter = c[i] <= s if seite > 0 else c[i] >= s

    def raus(ab: int, s: float = s) -> float:
        z = l[i + ab:] <= s if seite > 0 else h[i + ab:] >= s
        if not z.any():
            return float(c[-1])
        j = i + ab + int(np.argmax(z))
        if j == i:
            return float(s)
        return float(min(s, o[j]) if seite > 0 else max(s, o[j]))

    streng = raus(0)
    gnaedig = streng if offen or unter else raus(1)
    if i + 1 >= len(o):
        return float(e), streng, gnaedig, i, np.nan, np.nan
    return float(e), streng, gnaedig, i, float(o[i + 1]), raus(1, o[i + 1] - seite * STOPP * atr)


SPANNE_60 = 137.6  # mittlere quadrierte Spanne eines Zufallswegs aus 60 Schritten der Größe 1, ausgewürfelt


def zufallstag(h, l, vorher: float, g: np.random.Generator) -> tuple[np.ndarray, tuple[np.ndarray, ...]]:
    """Ein Tag, der nur aus Zufall besteht, aber in jeder Minute so stark schwankt wie der echte (gleiche mittlere Spanne von Hoch zu Tief, höchstens 10 % je Minute).
    Gibt den feinen Weg und seine Minutenkerzen zurück. Ein solcher Kurs steigt im Mittel weder noch fällt er."""
    s = np.minimum(np.log(h / l), .10) / SPANNE_60 ** .5
    z = g.standard_normal((len(h), 60), dtype=np.float32) * s[:, None] - s[:, None] ** 2 / 2
    p = (vorher * np.exp(np.cumsum(z.ravel(), dtype=float))).reshape(len(h), 60)
    return p, (p[:, 0], p.max(axis=1), p.min(axis=1), p[:, -1])


def wahrheit(p: np.ndarray, seite: int, marke: float, atr: float) -> tuple[float, float]:
    """Einstieg und Ausstieg auf dem feinen Weg, jeweils zum Kurs, der wirklich da war."""
    z = p.ravel() * seite
    i = int(np.argmax(z >= marke * seite))
    if z[i] < marke * seite:
        return np.nan, np.nan
    d = z[i:] <= z[i] - STOPP * atr
    return float(z[i] * seite), float((z[i + int(np.argmax(d))] if d.any() else z[-1]) * seite)


def je_tag(d: pd.DataFrame, roh: pd.Series | None, wurf: int | None = None) -> pd.DataFrame:
    """d: tag, m, open, high, low, close, volume, nur 9:30 bis 16 Uhr, sortiert. roh: unbereinigte Schlusskurse. Je Tag Merkmale und Ergebnisse."""
    tag, m = d["tag"].to_numpy(), d["m"].to_numpy()
    o, h, l, c, v = (d[x].to_numpy(float) for x in ("open", "high", "low", "close", "volume"))
    a = np.flatnonzero(np.r_[True, tag[1:] != tag[:-1]])
    b = np.r_[a[1:], len(tag)]
    zahl = lambda bis: np.add.reduceat((m < bis).astype(int), a)
    n5, frueh = zahl(575), m < 575
    t = pd.DataFrame({"eroeffnung": o[a], "schluss": c[b - 1], "erste": m[a], "letzte": m[b - 1], "n5": n5, "hoch": np.maximum.reduceat(h, a), "tief": np.minimum.reduceat(l, a), "umsatz": np.add.reduceat(v, a),
                      "v5": np.add.reduceat(np.where(frueh, v, 0), a), "h5": np.maximum.reduceat(np.where(frueh, h, -np.inf), a), "l5": np.minimum.reduceat(np.where(frueh, l, np.inf), a),
                      "c5": c[np.maximum(a + n5 - 1, a)]}, index=pd.DatetimeIndex(tag[a]))
    # Ein Tag, an dem sich der Kurs in einer Minute verdoppelt oder halbiert, mischt fast immer zwei Kursniveaus.
    sprung_minute = np.abs(np.diff(np.log(c), prepend=np.log(c[0])))
    sprung_minute[a] = 0
    fehler = pd.Series(np.maximum.reduceat(sprung_minute, a) > np.log(2), t.index)
    if roh is None:
        f, split = pd.Series(1.0, t.index), pd.Series(False, t.index)
    else:
        # Verhältnis zum unbereinigten Kurs. Springt es, weil der unbereinigte Kurs springt, war es ein Split, sonst ein Datenfehler.
        r = roh.reindex(t.index).ffill(limit=5)
        f = (r / t["schluss"]).replace([np.inf, -np.inf], np.nan)
        sprung = np.log(f).diff().abs().fillna(0)
        split = (sprung >= np.log(1.2)) & (np.log(r).diff().abs() > np.log(t["schluss"]).diff().abs())
        fehler |= (sprung > .03) & ~split
    ruhig = lambda x: x.rolling(15, min_periods=1).max() == 0
    sauber = ruhig(fehler.astype(int)) & f.notna()
    vor = t["schluss"].shift(1)
    tr = pd.concat([t["hoch"] - t["tief"], (t["hoch"] - vor).abs(), (t["tief"] - vor).abs()], axis=1).max(axis=1)
    schnitt = lambda x: x.rolling(14, min_periods=14).mean().shift(1)
    t["f"], t["atr"], t["rel"] = f, schnitt(tr), t["v5"] / schnitt(t["v5"]).where(lambda x: x > 0)
    gueltig = ruhig(split.astype(int)) & (t["erste"] == 570) & (t["n5"] >= 4) & (t["letzte"] >= 955) & sauber & ~t.index.isin(HALB)
    t["zugelassen"] = gueltig & (t["eroeffnung"] * f > 5) & (schnitt(t["umsatz"]) >= 1e6) & (t["atr"] * f > .5)
    # Einstieg für den Umbau: Eröffnung der Minute 9:36, spätestens 9:40
    n6 = zahl(576)
    i6 = np.minimum(a + n6, b - 1)
    t["ein"] = np.where((a + n6 < b) & (m[i6] <= 580), o[i6], np.nan)
    t["kerze"], t["luecke"] = np.sign(t["c5"] - t["eroeffnung"]), np.sign(t["eroeffnung"] / vor - 1)
    t["schluss_kurs"] = t["schluss"]
    ende = t["schluss"].where((t["letzte"] >= np.where(t.index.isin(HALB), 775, 955)) & sauber)
    ziel = {"schluss": ende, "nacht": t["eroeffnung"].where((t["erste"] == 570) & sauber).shift(-1), "tag1": ende.shift(-1), "tag5": ende.shift(-5), "tag20": ende.shift(-20)}
    zahl_fehler = fehler.cumsum()
    for k, x in ziel.items():
        n = {"schluss": 0, "nacht": 1, "tag1": 1, "tag5": 5, "tag20": 20}[k]
        t[k] = (x / t["ein"] - 1).where(zahl_fehler.shift(-n) == zahl_fehler)
    for z in MARKEN:
        t[f"m{z}"] = c[a + zahl(z) - 1] / t["ein"] - 1
    k = t[["atr", "kerze", "zugelassen", "rel", "h5", "l5", "c5", "f"]].to_numpy()
    erg, cent = np.full((len(t), 6), np.nan), np.full((len(t), 5), np.nan)
    zufall = {} if wurf is None else {q: (np.random.default_rng([wurf, q]), np.full((len(t), 8), np.nan)) for q in range(WUERFE)}
    for j in np.flatnonzero(t["zugelassen"].to_numpy() & (t["rel"].to_numpy() >= 1) & (t["kerze"].to_numpy() != 0)):
        s = slice(a[j] + n5[j], b[j])
        x = handel(o[s], h[s], l[s], c[s], int(k[j, 1]), float(k[j, 4] if k[j, 1] > 0 else k[j, 5]), float(k[j, 0]))
        if x:
            erg[j] = x
        # Lesart: Auftrag einen Cent über dem Hoch oder unter dem Tief statt genau darauf
        x = handel(o[s], h[s], l[s], c[s], int(k[j, 1]), float((k[j, 4] if k[j, 1] > 0 else k[j, 5]) + k[j, 1] * .01 / k[j, 7]), float(k[j, 0]))
        if x:
            cent[j] = [x[q] for q in (0, 1, 2, 4, 5)]
        for g, e in zufall.values():
            fein, kerzen = zufallstag(h[s], l[s], float(k[j, 6]), g)
            marke = float(k[j, 4] if k[j, 1] > 0 else k[j, 5])
            y = handel(*kerzen, int(k[j, 1]), marke, float(k[j, 0]))
            if y:
                e[j] = (*y, *wahrheit(fein, int(k[j, 1]), marke, float(k[j, 0])))
    t[NAMEN_HANDEL] = erg
    t[[f"{n}_cent" for n in NAMEN_ZUFALL[:5]]] = cent
    for q, (_, e) in zufall.items():
        t[[f"{n}_w{q}" for n in NAMEN_ZUFALL]] = e[:, [0, 1, 2, 4, 5, 6, 7]]
    return t


SPALTEN = ["rel", "kerze", "luecke", "f", "atr", "ein", "schluss_kurs"] + NAMEN_HANDEL + [f"{n}_cent" for n in NAMEN_ZUFALL[:5]] + [f"{n}_w{q}" for q in range(WUERFE) for n in NAMEN_ZUFALL]


def aktie(sym: str, pfad: str, roh: pd.Series | None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Zeilen der auffälligen Tage, dazu Summe und Zahl je Tag für den Schnitt aller zugelassenen Aktien."""
    import requests

    for versuch in range(5):
        try:
            r = requests.get(f"{DATEN}/resolve/main/{pfad}", timeout=300)
            r.raise_for_status()
            break
        except Exception:  # noqa: BLE001
            if versuch == 4:
                raise
            time.sleep(5 * 2 ** versuch)
    d = pd.read_parquet(io.BytesIO(r.content), columns=["ts", "open", "high", "low", "close", "volume"])
    t = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
    d["tag"], d["m"] = t.dt.tz_localize(None).dt.normalize(), t.dt.hour * 60 + t.dt.minute
    d = d[(d["m"] >= 570) & (d["m"] < 960) & (d["tag"] >= "2016-01-04")].sort_values(["tag", "m"], kind="stable").drop_duplicates(["tag", "m"])
    renditen = HALTEN + [f"m{z}" for z in MARKEN]
    if len(d) < 390 * 20:
        leer = pd.DataFrame()
        return leer, leer, leer
    x = je_tag(d, roh, int.from_bytes(sym.encode(), "big") % 2 ** 32)
    alle = x.loc[x["zugelassen"], renditen]
    z = x[x["zugelassen"] & (x["rel"] >= 1)][SPALTEN + renditen].astype(np.float32)
    z.insert(0, "sym", sym)
    return z, alle.fillna(0).astype(np.float64), alle.notna().astype(np.int32)


def _arbeit(x):
    return x[0], aktie(*x)


def tafel() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Auffällige Aktientage, Schnitt aller zugelassenen Aktien je Tag, Zahl der zugelassenen, SPY."""
    lager = [w.ORT / f"ausbruch_v4_{n}.parquet" for n in ("zeilen", "schnitt", "zahl", "spy")]
    if all(w.frisch(p, 20) for p in lager):
        z, u, n, spy = (pd.read_parquet(p) for p in lager)
        return z, u, n, spy, {}
    mc = teile("market_cap", 4, ["date", "close", "symbol"])
    mc["date"] = pd.to_datetime(mc["date"])
    da = dateien()
    sym = [s for s in sorted(mc["symbol"].unique()) if re.match(KUERZEL, s) and s in da and s not in FONDS]
    roh = {s: g.set_index("date")["close"].groupby(level=0).last() for s, g in mc[mc["symbol"].isin(sym)].groupby("symbol")}
    del mc
    t0, zeilen, su, zz, fehlt = time.time(), [], None, None, []
    spy = _arbeit(("SPY", da["SPY"], None))[1]
    auf = [(s, da[s], roh[s]) for s in sym]
    with cf.ProcessPoolExecutor(4) as p:
        for i, (s, (a, b, c)) in enumerate(p.map(_arbeit, auf, chunksize=4)):
            if not len(b):
                fehlt.append(s)
            else:
                zeilen.append(a)
                su = b if su is None else su.add(b, fill_value=0)
                zz = c if zz is None else zz.add(c, fill_value=0)
            if i % 400 == 0:
                print(i, "von", len(auf), round(time.time() - t0), "s", flush=True)
    z = pd.concat(zeilen).rename_axis("tag").reset_index()
    u, n = su / zz.where(zz > 0), zz
    z["sym"] = z["sym"].astype("category")
    lager[0].parent.mkdir(parents=True, exist_ok=True)
    # SPY: alle Tage, nicht nur auffällige. Zugelassen ist er immer.
    sp = spy[1].where(spy[2] > 0)
    for p, x in zip(lager, (z, u, n, sp)):
        x.to_parquet(p)
    print("Aktien", len(auf), "ohne zugelassenen Tag", len(fehlt), "auffällige Aktientage", len(z), flush=True)
    return z, u, n, sp, {}


# --- Eichung und Rechnen ---------------------------------------------------------------------------------------------------

def eichung(faktor: float, tage: int = 15000, fein: int = 60, seed: int = 49) -> dict:
    """Zufallskurse ohne jedes Muster. Wahr ist im Mittel null, weil niemand zufällige Kurse schlagen kann.
    Zeigt, wie weit die strenge und die gnädige Fassung danebenliegen. faktor: Tagesspanne in Vielfachen der üblichen Spanne (ATR).
    Am Morgen schwankt es viermal so stark wie am Mittag, das klingt mit 20 Minuten ab."""
    g, atr, aus = np.random.default_rng(seed), 5.0, []
    form = 1 + 3 * np.exp(-np.arange(390) / 20)
    s = np.repeat(form / (form ** 2).sum() ** .5, fein) * faktor * atr / 1.596 / fein ** .5  # mittlere Spanne einer Zufallsbewegung: 1,596 Standardabweichungen
    for _ in range(tage):
        p = 100 + np.cumsum(g.standard_normal(390 * fein) * s)
        q = p.reshape(390, fein)
        o, h, l, c = q[:, 0], q.max(axis=1), q.min(axis=1), q[:, -1]
        k = np.sign(c[4] - o[0])
        marke = h[:5].max() if k > 0 else l[:5].min()
        x = handel(o[5:], h[5:], l[5:], c[5:], int(k), marke, atr)
        if x is None:
            aus.append((0.0, 0.0, 0.0, 0.0))
            continue
        r = STOPP * atr
        e, streng, gnaedig, _i, e2, sauber = x
        z = p[5 * fein:]
        i = int(np.argmax(z * k >= marke * k))
        d = (z[i:] * k) <= z[i] * k - r
        wahr = k * ((z[i + int(np.argmax(d))] if d.any() else z[-1]) - z[i]) / r
        aus.append((wahr, k * (streng - e) / r, k * (gnaedig - e) / r, k * (sauber - e2) / r if e2 == e2 else 0.0))
    m, f = np.mean(aus, axis=0), np.std(aus, axis=0) / tage ** .5
    return {n: {"R": float(a), "fehler": float(b)} for n, a, b in zip(("wahr", "streng", "gnaedig", "sauber"), m, f)}


def spitze(z: pd.DataFrame, plaetze: int = PLAETZE) -> pd.DataFrame:
    """Je Tag die Aktien mit dem höchsten relativen Umsatz."""
    return z[z.groupby("tag")["rel"].rank(ascending=False, method="first") <= plaetze].reset_index(drop=True)


def trades(x: pd.DataFrame, art: str, kosten: float, gebuehr: float = 0.0, w: str = "") -> pd.DataFrame:
    """Je Ausbruch: Rendite nach Kosten, Ergebnis in Einheiten des Risikos (R) und Anteil am Depot wie im Paper."""
    spalte = {"streng": "e", "gnaedig": "e", "wahr": "e3"}.get(art, "e2") + w
    y = x[x[spalte].notna()]
    e = y[spalte].astype(float)
    risiko = STOPP * y["atr"].astype(float) / e
    raus = y["schluss_kurs"] if art == "ohne_stopp" else y[f"aus_{art}{w}"]
    r = y["kerze"] * (raus.astype(float) / e - 1) - 2 * kosten - 2 * gebuehr / (e * y["f"])
    return pd.DataFrame({"tag": y["tag"], "seite": y["kerze"], "rendite": r, "R": r / risiko, "anteil": np.minimum(.01 / PLAETZE / risiko, 4 / PLAETZE), "risiko": risiko, "rel": y["rel"]})


def depot(t: pd.DataFrame, tage: pd.DatetimeIndex) -> pd.Series:
    return (t["rendite"] * t["anteil"]).groupby(t["tag"]).sum().reindex(tage).fillna(0.0)


def kenn(r: pd.Series, t: pd.DataFrame | None = None) -> dict:
    m, tw = newey(r)
    k = (1 + r).cumprod()
    aus = {"mittel": m * 252, "t": tw, "sharpe": float(r.mean() / r.std() * 252 ** .5) if r.std() > 0 else 0.0, "gesamt": float(k.iloc[-1] - 1), "aus_25000": float(25000 * k.iloc[-1]), "rueckgang": float((k / k.cummax() - 1).min()), "tage": int(len(r))}
    if t is not None and len(t):
        aus |= {"R": float(t["R"].mean()), "bp": float(t["rendite"].mean() * 1e4), "treffer": float((t["rendite"] > 0).mean()), "trades": int(len(t)), "trades_am_tag": float(len(t) / len(r))}
    return aus


def kohorte(x: pd.DataFrame, u: pd.DataFrame, v, kosten: float = KOSTEN) -> pd.Series:
    """Umbau: Mittel je Tag der gewählten Aktien gegen den Schnitt aller zugelassenen, nach Kosten."""
    signal, halt, sinn, seite = v
    s = x[signal].astype(float) * sinn
    r = s * (x[halt].astype(float) - u[halt].reindex(x["tag"]).to_numpy()) - 2 * kosten
    da = (s > 0 if seite == "kauf" else s != 0) & r.notna()
    return r[da].groupby(x["tag"][da]).mean()


def kurz(r: pd.Series, tage: int) -> dict:
    m, t = newey(r, max(10, 2 * tage))
    return {"mittel": m, "jahr": m * 252 / tage, "t": t, "tage": int(len(r))}


def rechnen() -> dict:
    z, u, n, spy, _ = tafel()
    tage = u.index.sort_values()
    x = spitze(z)
    print("Tage", len(tage), tage[0].date(), tage[-1].date(), "zugelassen je Tag", n["schluss"].groupby(n.index.year).mean().round(0).to_dict(), "auffällig je Tag", round(len(z) / len(tage)), flush=True)
    zeiten = {"paper": tage[tage <= PAPER_BIS], "danach": tage[tage > PAPER_BIS]}
    kz: dict = {"original": {}, "stufen": [], "jahre": {}}
    # Teil 1: das Original
    for art in FASSUNGEN + ("ohne_stopp",):
        for kn, (k, g) in {"paperkosten": (0.0, GEBUEHR), "ohne": (0.0, 0.0), "echt": (KOSTEN, 0.0)}.items():
            t = trades(x, art, k, g)
            for zn, zt in zeiten.items():
                kz["original"].setdefault(art, {}).setdefault(kn, {})[zn] = kenn(depot(t, zt), t[t["tag"].isin(zt)])
    for bp in (0, 1, 2, 3, 5, 7.5, 10):
        zeile = {"bp": bp}
        for art in FASSUNGEN:
            t = trades(x, art, bp / 1e4)
            zeile[art] = {zn: {"aus_25000": float(25000 * (1 + depot(t, zt)).prod()), "R": float(t.loc[t["tag"].isin(zt), "R"].mean())} for zn, zt in zeiten.items()}
        kz["stufen"].append(zeile)
    echt, frei = {a: trades(x, a, KOSTEN) for a in FASSUNGEN}, {a: trades(x, a, 0.0) for a in FASSUNGEN}
    kz["unklar"] = float((frei["streng"]["rendite"].to_numpy() != frei["gnaedig"]["rendite"].to_numpy()).mean())
    kz["risiko_bp"] = float(frei["sauber"]["risiko"].median() * 1e4)
    kz["grenze_bp"] = {a: {zn: float((t.loc[m, "rendite"] * t.loc[m, "anteil"]).sum() / (2 * t.loc[m, "anteil"]).sum() * 1e4) for zn, zt in zeiten.items() for m in [t["tag"].isin(zt)]} for a, t in frei.items()}
    for j in sorted(set(tage.year)):
        zt = tage[tage.year == j]
        kz["jahre"][str(j)] = {a: {"echt": float((1 + depot(t, zt)).prod() - 1), "R_brutto": float(b.loc[b["tag"].dt.year == j, "R"].mean())} for a in FASSUNGEN for t, b in [(echt[a], frei[a])]}
    kz["seiten"] = {s: {zn: {a: float(b.loc[b["tag"].isin(zt) & (b["seite"] == v), "R"].mean()) for a, b in frei.items()} for zn, zt in zeiten.items()} for s, v in (("kauf", 1), ("leer", -1))}
    alle = trades(z, "sauber", 0.0)
    kz["nach_umsatz"] = [{"ab": a, "bis": b, "R": float(g["R"].mean()), "trades": int(len(g))} for a, b in ((1, 1.5), (1.5, 2), (2, 3), (3, 5), (5, 10), (10, 30), (30, 1e9)) for g in [alle[(alle["rel"] >= a) & (alle["rel"] < b)]] if len(g)]
    # Gegenprobe nach dem ersten Lauf: dieselben Aktien, Tage und Marken, aber ab 9:35 Uhr ein reiner Zufallskurs mit der echten Schwankung jeder Minute.
    arten = FASSUNGEN + ("wahr",)
    kz["zufall"] = {a: [{zn: kenn(depot(t, zt), t[t["tag"].isin(zt)]) for zn, zt in zeiten.items()} for q in range(WUERFE) for t in [trades(x, a, 0.0, GEBUEHR, f"_w{q}")]] for a in arten}
    kz["zufall_frei"] = {a: {zn: [float(t.loc[t["tag"].isin(zt), "R"].mean()) for q in range(WUERFE) for t in [trades(x, a, 0.0, 0.0, f"_w{q}")]] for zn, zt in zeiten.items()} for a in arten}
    un = frei["streng"]["rendite"].to_numpy() != frei["gnaedig"]["rendite"].to_numpy()
    kz["unklare_trades"] = {"anteil": float(un.mean()), "zahl": int(un.sum()), "R_gnaedig": float(frei["gnaedig"]["R"][un].mean()), "R_streng": float(frei["streng"]["R"][un].mean()), "R_uebrige": float(frei["gnaedig"]["R"][~un].mean())}
    kz["ein_cent"] = {a: {zn: kenn(depot(t, zt), t[t["tag"].isin(zt)]) for zn, zt in zeiten.items()} for a in FASSUNGEN for t in [trades(x, a, 0.0, GEBUEHR, "_cent")]}
    # Die extremsten Trades: Hängt das Ergebnis an wenigen Aktientagen?
    t = echt["sauber"]
    kern = t[t["R"].rank(pct=True).between(.0005, .9995)]
    kz["ohne_extreme"] = {zn: kenn(depot(kern, zt), kern[kern["tag"].isin(zt)]) for zn, zt in zeiten.items()}
    kz["groesste"] = [{"sym": str(x["sym"][i]), "tag": str(x["tag"][i].date()), "R": float(t["R"][i])} for i in t["R"].abs().nlargest(12).index]
    kz["erste_minute"] = float((x["minute"].dropna() == 0).mean())
    kz["eichung"] = {str(q): eichung(q) for q in (1, 2, 3)}
    kz["spanne"] = float(((x[[f"m{q}" for q in MARKEN] + ["schluss"]].max(axis=1) - x[[f"m{q}" for q in MARKEN] + ["schluss"]].min(axis=1)) * x["ein"] / x["atr"]).median())
    kz["rel_median"] = float(x["rel"].median())

    # Teil 2: der Umbau. Auswahl nur mit der Suchzeit, dann genau ein Test.
    var = {}
    for v in VARIANTEN:
        r = kohorte(x, u, v)
        var[name(v)] = {"suche": kurz(r[r.index <= SUCHE_BIS], TAGE[v[1]]), "pruefung": kurz(r[r.index > SUCHE_BIS], TAGE[v[1]])}
    sieger = max(VARIANTEN, key=lambda v: var[name(v)]["suche"]["t"])
    s = name(sieger)
    r = kohorte(x, u, sieger)
    us = pd.DataFrame({c: spy[c] for c in HALTEN}).reindex(u.index)
    kz["umbau"] = {"sieger": s, "variante": list(sieger), "suche": var[s]["suche"], "pruefung": var[s]["pruefung"], "ohne_kosten": {n_: kurz(q, TAGE[sieger[1]]) for n_, q in (("suche", kohorte(x, u, sieger, 0.0).loc[:SUCHE_BIS]), ("pruefung", kohorte(x, u, sieger, 0.0).loc[SUCHE_BIS + pd.Timedelta(days=1):]))},
                   "gegen_spy": {n_: kurz(q, TAGE[sieger[1]]) for n_, q in (("suche", kohorte(x, us, sieger).loc[:SUCHE_BIS]), ("pruefung", kohorte(x, us, sieger).loc[SUCHE_BIS + pd.Timedelta(days=1):]))},
                   "jahre": {str(j): float(g.mean()) for j, g in r.groupby(r.index.year)}}
    kz["varianten"] = var
    kz["positiv_in_suche"] = int(sum(var[name(v)]["suche"]["t"] >= 2 for v in VARIANTEN))

    # Bild: der mittlere Weg nach 9:36 Uhr in Richtung des Signals, gegen den Schnitt, vor Kosten
    weg = {}
    for signal in ("kerze", "luecke"):
        for zn, m in (("suche", x["tag"] <= SUCHE_BIS), ("pruefung", x["tag"] > SUCHE_BIS)):
            y = x[m & (x[signal] != 0)]
            weg[f"{signal}_{zn}"] = [float((y[signal] * (y[k].astype(float) - u[k].reindex(y["tag"]).to_numpy())).groupby(y["tag"]).mean().mean() * 1e4) for k in [f"m{q}" for q in MARKEN] + HALTEN]
    a = kz["original"]["sauber"]["echt"]["danach"]
    ja1 = bool(a["mittel"] > 0 and a["t"] >= 2)
    p = var[s]["pruefung"]
    ja2 = bool(p["mittel"] > 0 and p["t"] >= 2)
    urteil = "haelt" if ja1 and ja2 else "teils" if ja1 or ja2 else "kippt"
    import json
    print(json.dumps(w.rund(kz, 4), ensure_ascii=False), "\n", weg, "\n", urteil, ja1, ja2, flush=True)
    kurve = lambda art, k, g=0.0, w="": [25000.0] + [float(q) for q in (25000 * (1 + depot(trades(x, art, k, g, w), tage)).cumprod()).resample("ME").last()]
    return {"urteil": urteil, "kriterien": [{"text": "original", "wert": a["t"], "grenze": 2, "erfuellt": ja1}, {"text": "umbau", "wert": p["t"], "grenze": 2, "erfuellt": ja2}],
            "zeit": {"start": str(tage[0].date()), "ende": str(tage[-1].date())}, "zugelassen": {str(j): float(q) for j, q in n["schluss"].groupby(n.index.year).mean().items()}, "kennzahlen": kz,
            "bild": {"start": str(tage[0].to_period("M") - 1), "marken": MARKEN, "halten": HALTEN, "weg": weg, **{f"paper_{a}": kurve(a, 0.0, GEBUEHR) for a in FASSUNGEN}, **{f"echt_{a}": kurve(a, KOSTEN) for a in FASSUNGEN}, "zufall_gnaedig": [kurve("gnaedig", 0.0, GEBUEHR, f"_w{q}") for q in range(WUERFE)]}}
