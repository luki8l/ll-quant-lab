"""Studie 22: Zahlt dich jemand dafür, gehebelte Krypto-Käufer zu bedienen? Regeln: REGELN.md, Nr. 22. Daten: data.binance.vision."""
from __future__ import annotations

import io
import itertools
import re
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w
from lab.studien.flaeche import alpha, sharpe

S3, DATEI = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision", "https://data.binance.vision/"
FIAT = set("USDC BUSD TUSD USDP PAX FDUSD DAI SUSD UST USTC USDE USD1 XUSD BFUSD RLUSD USDS AEUR EURI EUR GBP AUD TRY BRL RUB UAH NGN ZAR JPY U".split())
AB, PRUEFUNG, NEU, BIS = "2020-07-01", "2023-01-02", "2025-01-01", "2026-11-30"
PERP_UMSATZ, SPOT_UMSATZ, TAGE = 20e6, 5e6, 60
VARIANTEN = [("btceth", None, 2, None), ("btceth", 30, 2, .05)] + [("korb", l, n, s) for l, n, s in itertools.product((7, 30), (5, 10, 20), (.10, .20))]


# ---------- Daten ----------
def hole(url: str, **kw):
    import requests

    for warten in (0, 2, 8, 30):
        time.sleep(warten)
        try:
            r = requests.get(url, timeout=90, **kw)
            if r.ok or r.status_code == 404:
                return r
        except requests.RequestException:
            pass
    raise RuntimeError(f"nicht geladen: {url}")


def liste(prefix: str, ordner: bool) -> list[str]:
    aus, marker = [], ""
    while True:
        t = hole(S3, params={"prefix": prefix, "marker": marker, **({"delimiter": "/"} if ordner else {})}).text
        z = re.findall(r"<Prefix>([^<]+)</Prefix>", t)[1:] if ordner else [k for k in re.findall(r"<Key>([^<]+)</Key>", t) if k.endswith(".zip")]
        aus += z
        if "<IsTruncated>true" not in t:
            return aus
        marker = (re.findall(r"<NextMarker>([^<]+)</NextMarker>", t) or re.findall(r"<Key>([^<]+)</Key>", t)[-1:])[0]


def spotname(perp: str, spot: set[str]) -> str | None:
    """Passendes Spot-Paar: 1000SHIBUSDT gehört zu SHIBUSDT."""
    if not re.fullmatch(r"[A-Z0-9]+USDT", perp) or perp[:-4] in FIAT:
        return None
    if perp in spot:
        return perp
    m = re.fullmatch(r"(1000000|10000|1000|1M)([A-Z0-9]+USDT)", perp)
    return m.group(2) if m and m.group(2) in spot and m.group(2)[:-4] not in FIAT else None


def tag(ms: pd.Series) -> pd.Series:
    """Kalendertag in UTC aus Milli- oder Mikrosekunden."""
    x = ms.astype("int64")
    return pd.to_datetime(np.where(x > 10**14, x // 1000, x), unit="ms").normalize()


def zip_csv(b: bytes) -> list[list[str]]:
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        return [x.split(",") for x in z.read(z.namelist()[0]).decode().splitlines() if x[:1].isdigit()]


def kerzen(b: bytes) -> pd.DataFrame:
    z = pd.DataFrame(zip_csv(b))
    return pd.DataFrame({"hoch": z[2].astype(float).to_numpy(), "schluss": z[4].astype(float).to_numpy(), "umsatz": z[7].astype(float).to_numpy()}, tag(z[0]))


def funding(b: bytes) -> pd.DataFrame:
    """Summe je Tag. Die Zahlung um 0 Uhr gehört zum Tag davor, wer bis zum Schluss hält, bekommt sie."""
    z = pd.DataFrame(zip_csv(b))
    t = pd.to_datetime(z[0].astype("int64") - 30 * 60 * 1000, unit="ms").dt.normalize()
    return pd.DataFrame({"f": z[2].astype(float).to_numpy()}, pd.DatetimeIndex(t)).groupby(level=0).sum()


def reihe(prefix: str, lesen) -> pd.DataFrame | None:
    k = [x for x in liste(prefix, False)]
    d = [lesen(r.content) for x in k if (r := hole(DATEI + x)).ok]
    d = [x for x in d if len(x)]
    if not d:
        return None
    d = pd.concat(d)
    return d.groupby(level=0).sum() if "f" in d and d.index.duplicated().any() else d[~d.index.duplicated(keep="last")].sort_index()


def laden() -> dict[str, pd.DataFrame]:
    """Tafeln Tag x Coin: perp, hoch, spot, f, u_perp, u_spot. Einmal geladen, dann aus dem Zwischenspeicher."""
    felder, ort = ["perp", "hoch", "spot", "f", "u_perp", "u_spot"], w.ORT
    if all((ort / f"carry_{x}.parquet").exists() for x in felder):
        return {x: pd.read_parquet(ort / f"carry_{x}.parquet") for x in felder}
    spot = {x.split("/")[-2] for x in liste("data/spot/monthly/klines/", True)}
    paare = {p: s for x in liste("data/futures/um/monthly/fundingRate/", True) if (s := spotname(p := x.split("/")[-2], spot))}
    print("Perps mit Spot:", len(paare), flush=True)
    with ThreadPoolExecutor(24) as ex:
        perp = {p: d for p, d in zip(paare, ex.map(lambda p: reihe(f"data/futures/um/monthly/klines/{p}/1d/", kerzen), paare)) if d is not None}
        gross = [p for p, d in perp.items() if (d["umsatz"].rolling(30, min_periods=30).median() >= PERP_UMSATZ).any()]
        print("je groß genug:", len(gross), flush=True)
        sp = dict(zip(gross, ex.map(lambda p: reihe(f"data/spot/monthly/klines/{paare[p]}/1d/", kerzen), gross)))
        fu = dict(zip(gross, ex.map(lambda p: reihe(f"data/futures/um/monthly/fundingRate/{p}/", funding), gross)))
    gut = [p for p in gross if sp[p] is not None and fu[p] is not None]
    tage = pd.date_range("2020-01-01", BIS)
    tafel = lambda q, feld: pd.DataFrame({p: q[p][feld].reindex(tage) for p in gut})
    d = {"perp": tafel(perp, "schluss"), "hoch": tafel(perp, "hoch"), "spot": tafel(sp, "schluss"), "f": tafel(fu, "f"), "u_perp": tafel(perp, "umsatz"), "u_spot": tafel(sp, "umsatz")}
    faktor = 10.0 ** np.round(np.log10((d["perp"] / d["spot"]).median()))
    d["spot"] = d["spot"] * faktor
    ort.mkdir(parents=True, exist_ok=True)
    for x, t in d.items():
        t.to_parquet(ort / f"carry_{x}.parquet")
    return d


# ---------- Rechnung ----------
@dataclass
class Markt:
    tage: pd.DatetimeIndex
    coins: list[str]
    P: np.ndarray
    H: np.ndarray
    S: np.ndarray
    F: np.ndarray
    erlaubt: np.ndarray
    zins: np.ndarray
    mittel: dict = field(default_factory=dict)

    @classmethod
    def aus(cls, d: dict[str, pd.DataFrame], zins: pd.Series) -> "Markt":
        beide = (d["perp"].notna() & d["spot"].notna())
        alt = beide.cumsum() >= TAGE
        med = lambda x: x.rolling(30, min_periods=30).median()
        nah = (d["perp"] / d["spot"] - 1).abs() <= .2
        ok = beide & alt & nah & (med(d["u_perp"]) >= PERP_UMSATZ) & (med(d["u_spot"]) >= SPOT_UMSATZ)
        m = cls(d["perp"].index, list(d["perp"]), d["perp"].to_numpy(), d["hoch"].to_numpy(), d["spot"].to_numpy(), d["f"].fillna(0).to_numpy(), ok.to_numpy(), zins.reindex(d["perp"].index).to_numpy())
        f = d["f"].where(beide)
        m.mittel = {l: (f.rolling(l, min_periods=l).mean() * 365).to_numpy() for l in (7, 30)}
        return m


def auswahl(m: Markt, t: int, variante, gehalten: set[int]) -> list[int]:
    art, l, n, schwelle = variante
    if art == "btceth":
        k = [m.coins.index(c) for c in ("BTCUSDT", "ETHUSDT")]
        return [c for c in k if l is None or m.mittel[l][t, c] > schwelle]
    x = np.where(m.erlaubt[t], m.mittel[l][t], np.nan)
    rang = [int(c) for c in np.argsort(-np.nan_to_num(x, nan=-9e9), kind="stable") if np.isfinite(x[c])]
    bleibt = [c for c in rang[:2 * n] if c in gehalten and x[c] > .05]
    return (bleibt + [c for c in rang[:n] if c not in gehalten and x[c] > schwelle])[:n]


def lauf(m: Markt, variante, kosten: float = 1.0, verzug: int = 1, sicherheit: float = .5, start: str = "2020-06-28") -> tuple[pd.Series, dict]:
    """Tagesrendite des Kapitals und Nebenzahlen. start: erster Entscheidungstag (Sonntag)."""
    n, KS, KP, bindung, liq = variante[2], 15e-4 * kosten, 10e-4 * kosten, 1 + sicherheit, .95 + sicherheit
    C, pos, r, ziel, faellig = 1.0, {}, np.zeros(len(m.tage)), None, -1
    info = {"liq": 0, "nachschuss": 0, "kosten": 0.0, "umschlag": 0.0, "plaetze": [], "je_coin": {}, "funding": 0.0}
    a = m.tage.get_loc(pd.Timestamp(start))
    for t in range(a, len(m.tage)):
        C0, g = C, 0.0
        g += max(C - sum(bindung * p[2] for p in pos.values()), 0) * m.zins[t]
        for c in list(pos):
            q, ref, gr = pos[c]
            P0, S0, P1, S1 = m.P[t - 1, c], m.S[t - 1, c], m.P[t, c], m.S[t, c]
            if not (np.isfinite(P1) and np.isfinite(S1)):
                x, k = 0.0, q * (S0 * KS + P0 * KP)
                info["umschlag"] += 2 * q * P0 / C0
                del pos[c]
            elif m.H[t, c] >= liq * ref:
                x, k = q * (S1 - S0) - q * (liq * ref - P0) - .01 * q * liq * ref, q * S1 * KS
                info["liq"] += 1
                info["umschlag"] += 2 * q * P1 / C0
                del pos[c]
            else:
                z = q * P0 * m.F[t, c]
                x, k = q * ((S1 - S0) - (P1 - P0)) + z, 0.0
                info["funding"] += z / C0
            g += x - k
            info["kosten"] += k / C0
            info["je_coin"][c] = info["je_coin"].get(c, 0.0) + (x - k) / C0
        C += g
        if t == faellig and ziel is not None:
            ziel_da = [c for c in ziel if np.isfinite(m.P[t, c]) and np.isfinite(m.S[t, c])]
            gr, k = C / bindung / n, 0.0
            for c in set(pos) | set(ziel_da):
                alt, neu = pos.get(c, (0.0, 0, 0))[0], gr / m.P[t, c] if c in ziel_da else 0.0
                kk = abs(neu - alt) * (m.S[t, c] * KS + m.P[t, c] * KP)
                k += kk
                info["umschlag"] += abs(neu - alt) * (m.S[t, c] + m.P[t, c]) / C
                info["je_coin"][c] = info["je_coin"].get(c, 0.0) - kk / C
                if neu:
                    pos[c] = (neu, m.P[t, c], gr)
                else:
                    pos.pop(c, None)
            info["kosten"] += k / C
            info["plaetze"].append(len(pos) / n)
            C -= k
        else:
            for c, (q, ref, gr) in list(pos.items()):
                if m.P[t, c] >= 1.2 * ref:
                    neu = gr / m.P[t, c]
                    k = abs(neu - q) * (m.S[t, c] * KS + m.P[t, c] * KP)
                    C -= k
                    info["kosten"] += k / C
                    info["umschlag"] += abs(neu - q) * (m.S[t, c] + m.P[t, c]) / C
                    info["nachschuss"] += 1
                    info["je_coin"][c] = info["je_coin"].get(c, 0.0) - k / C
                    pos[c] = (neu, m.P[t, c], gr)
        if m.tage[t].dayofweek == 6:
            ziel, faellig = auswahl(m, t, variante, set(pos)), t + verzug
        r[t] = C / C0 - 1
    return pd.Series(r, m.tage), info


# ---------- Auswertung ----------
woche = lambda x: (1 + x).groupby(x.index.to_period("W-SUN")).prod() - 1
name = lambda v: "btceth_immer" if v[1] is None else "btceth_schwelle" if v[0] == "btceth" else f"korb_{v[1]}t_{v[2]}_{round(v[3] * 100)}"


def zahlen(r: pd.Series, zins: pd.Series, ab: str, bis: str = BIS) -> dict:
    r, z = r.loc[ab:bis], zins.loc[ab:bis]
    u = woche(r - z)
    v, j = (1 + r).cumprod(), len(r) / 365.25
    dd = v / np.maximum(v.cummax(), 1) - 1
    return {"rendite": float(v.iloc[-1] ** (1 / j) - 1), "zins": float((1 + z).prod() ** (1 / j) - 1), "vorsprung": float(u.mean() * 52.18), "schwankung": float(u.std(ddof=1) * 52.18**.5), "sharpe": sharpe(u.to_numpy()),
            "verlust": float(dd.min()), "tief": str(dd.idxmin().date()), "schlechtester_tag": [str(r.idxmin().date()), float(r.min())]}


def rechnen() -> dict:
    d = laden()
    tage = d["perp"].index
    zins = w.geldmarkt(tage)
    m = Markt.aus(d, zins)
    btc = d["perp"]["BTCUSDT"].pct_change(fill_method=None)
    print("Coins", len(m.coins), "zugelassen je Tag: Median", int(np.median(m.erlaubt[200:].sum(1))), "heute", int(m.erlaubt[-1].sum()), flush=True)
    erg, info = {}, {}
    for v in VARIANTEN:
        erg[name(v)], info[name(v)] = lauf(m, v)
    vor_ende = "2023-01-01"
    alle = [{"name": name(v), "suche": zahlen(erg[name(v)], zins, AB, vor_ende), "pruefung": zahlen(erg[name(v)], zins, PRUEFUNG), "neu": zahlen(erg[name(v)], zins, NEU),
             "jahre": {str(j): float(woche((erg[name(v)] - zins).loc[str(j)]).sum()) for j in range(2020, 2027)}, "liq": info[name(v)]["liq"], "plaetze": float(np.mean(info[name(v)]["plaetze"]))} for v in VARIANTEN]
    bester = max(alle, key=lambda a: a["suche"]["sharpe"])
    v = next(x for x in VARIANTEN if name(x) == bester["name"])
    r, inf = erg[name(v)], info[name(v)]
    u = woche((r - zins).loc[PRUEFUNG:BIS])
    i = w.bloecke(len(u), 13, 10000)
    mittel = u.to_numpy()[i].mean(1) * 52.18
    b = woche((btc - zins).loc[PRUEFUNG:BIS])
    a, t, beta = alpha(u.to_numpy(), b.to_numpy())
    p = bester["pruefung"]
    ki = np.quantile(mittel, [.025, .975]).tolist()
    punkte = [p["vorsprung"] > 0 and ki[0] > 0, bester["neu"]["vorsprung"] > 0, a > 0 and t >= 2]
    urteil = "haelt" if all(punkte) else "teils" if p["vorsprung"] > 0 else "kippt"

    # nur zur Ansicht
    probe = {"kosten_doppelt": {"kosten": 2.0}, "kosten_halb": {"kosten": .5}, "ein_tag_spaeter": {"verzug": 2}, "mehr_sicherheit": {"sicherheit": 1.0}}
    proben = {}
    for k, kw in probe.items():
        x, y = lauf(m, v, **kw)
        proben[k] = {"pruefung": zahlen(x, zins, PRUEFUNG), "neu": zahlen(x, zins, NEU), "liq": y["liq"]}
    jf = {str(j): {"btc": float(d["f"]["BTCUSDT"].loc[str(j)].mean() * 365), "eth": float(d["f"]["ETHUSDT"].loc[str(j)].mean() * 365), "median": float(np.nanmedian(np.where(m.erlaubt, d["f"], np.nan)[tage.year == j]) * 365), "coins": float(m.erlaubt[tage.year == j].sum(1).mean())} for j in range(2020, 2027)}
    je = sorted(((m.coins[c][:-4], float(x)) for c, x in inf["je_coin"].items()), key=lambda x: x[1])
    kurve = lambda x: (100 * (1 + x.loc[AB:BIS]).cumprod()).groupby(x.loc[AB:BIS].index.to_period("M")).last().round(2).tolist()
    jahre_ges = (len(r.loc["2020-06-28":])) / 365.25
    x = p["vorsprung"]
    return {"urteil": urteil, "von": PRUEFUNG, "bis": BIS,
            "kriterien": [{"text": "Vorsprung vor dem Zins pro Jahr, untere Grenze der 95-%-Spanne über null", "wert": ki[0], "grenze": 0, "erfuellt": punkte[0]},
                          {"text": "Vorsprung vor dem Zins seit Januar 2025", "wert": bester["neu"]["vorsprung"], "grenze": 0, "erfuellt": punkte[1]},
                          {"text": "Alpha gegen Bitcoin, t-Wert ab 2", "wert": t, "grenze": 2, "erfuellt": punkte[2]}],
            "kennzahlen": {"sieger": name(v), **{k: bester[k] for k in ("suche", "pruefung", "neu")}, "intervall": ki, "alpha": a, "t": t, "beta": beta, "pleite": x / (1 + x), "coins": len(m.coins), "liq": inf["liq"], "nachschuss": inf["nachschuss"],
                           "umschlag": inf["umschlag"] / jahre_ges, "kosten": inf["kosten"] / jahre_ges, "funding": inf["funding"] / jahre_ges, "plaetze": bester["plaetze"], "positive_wochen": float((u > 0).mean())},
            "bild": {"alle": alle, "proben": proben, "funding": jf, "schlechteste": je[:6], "beste": je[-6:][::-1], "kurve": {"start": "2020-07", "reihen": {"carry": kurve(r), "btceth": kurve(erg["btceth_immer"]), "zins": kurve(zins)}}}}
