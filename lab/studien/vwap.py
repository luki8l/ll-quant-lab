"""Nr. 48, der heilige Gral: Long über dem VWAP, Short darunter, jede Minute. Regeln in REGELN.md, Nr. 48."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from . import werkzeug as w
from .indikatoren import newey
from .schlussdruck import KURZ, MINUTEN

HALB = set(KURZ) | {pd.Timestamp("2026-11-27"), pd.Timestamp("2026-12-24")}
ANDERE = ["SPY", "IWM", "DIA", "EEM", "GLD", "TLT"]
PAPER = (pd.Timestamp("2018-01-02"), pd.Timestamp("2023-09-28"))
DANACH = pd.Timestamp("2023-10-01")  # der 29.09.2023 zählt weder zum Paper noch zu den frischen Jahren
KOSTEN, KOSTEN_PAPER = .0055, .0005  # Dollar je Aktie und Weg: halber Cent Spanne plus 0,05 Cent Gebühr, im Paper nur die Gebühr
MIN_KERZEN = 300


def minuten(sym: str) -> pd.DataFrame:
    d = pd.read_parquet(io.BytesIO(w.holen(f"{MINUTEN}/{sym[0]}/{sym}.parquet", f"minuten_{sym}.parquet", tage=60)))
    print(sym, list(d.columns), len(d), flush=True)
    t = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
    d["tag"], d["m"] = t.dt.tz_localize(None).dt.normalize(), t.dt.hour * 60 + t.dt.minute
    d = d[(d["m"] >= 570) & (d["m"] < 960)].sort_values(["tag", "m"])
    d = d[["tag", "m", "open", "high", "low", "close", "volume"]].reset_index(drop=True)
    n = d.groupby("tag")["m"].transform("size")
    return d[(n >= MIN_KERZEN) & ~d["tag"].isin(HALB)].reset_index(drop=True)


def linie(d: pd.DataFrame, art: str = "vwap") -> np.ndarray:
    """Vergleichslinie je Minute, nur mit Daten bis zu dieser Minute."""
    if art == "eroeffnung":
        return d.groupby("tag")["open"].transform("first").to_numpy()
    tp = (d["high"] + d["low"] + d["close"]) / 3
    v = d["volume"].astype(float) if art == "vwap" else pd.Series(1.0, d.index)
    s, u = (tp * v).groupby(d["tag"]).cumsum(), v.groupby(d["tag"]).cumsum()
    return (s / u.where(u > 0)).to_numpy()


def tage(d: pd.DataFrame, art: str = "vwap", kosten: float = KOSTEN, seite: int = 0, spaeter: int = 1) -> pd.DataFrame:
    """Je Tag: Rendite mit vollem Einsatz, Wege und Rendite vor Kosten. seite: 0 beide, 1 nur Long, -1 nur Short."""
    c, o, l = d["close"].to_numpy(), d["open"].to_numpy(), linie(d, art)
    neu = np.r_[True, d["tag"].to_numpy()[1:] != d["tag"].to_numpy()[:-1]]
    ende = np.r_[neu[1:], True]
    sig = np.where(c > l, 1.0, np.where(c < l, -1.0, np.nan))
    sig = pd.Series(sig).groupby(np.cumsum(neu)).ffill().fillna(0).to_numpy()
    if seite:
        sig = np.where(sig == seite, sig, 0.0)
    pos = sig.copy()
    for _ in range(spaeter):  # Signal am Ende der Minute, Handel zur Eröffnung der nächsten
        pos = np.r_[0.0, pos[:-1]]
        pos[neu] = 0.0
    if spaeter > 1:
        zweite = np.r_[False, neu[:-1]]
        pos[zweite] = 0.0
    naechste = np.where(ende, c, np.r_[o[1:], np.nan])  # Eröffnung der nächsten Minute, am Ende des Tages der Schluss
    r = pos * (naechste / o - 1)
    vor = np.r_[0.0, pos[:-1]]
    vor[neu] = 0.0
    wege = np.abs(pos - vor) + np.where(ende, np.abs(pos), 0.0)
    k = wege * kosten / o
    g = np.cumsum(neu) - 1
    x = pd.DataFrame({"r": np.log1p(r - k), "b": np.log1p(r), "wege": wege, "bp": wege / o}).groupby(g).sum()
    x.index = pd.DatetimeIndex(d["tag"].to_numpy()[neu])
    return pd.DataFrame({"r": np.expm1(x["r"]), "brutto": np.expm1(x["b"]), "wege": x["wege"], "je_dollar": x["bp"]})


def kenn(x: pd.DataFrame) -> dict:
    m, t = newey(x["r"])
    mb, tb = newey(x["brutto"])
    v = (1 + x["r"]).cumprod()
    return {"mittel": m * 252, "t": t, "sharpe": float(x["r"].mean() / x["r"].std() * 252 ** .5), "aus_25000": float(25000 * v.iloc[-1]), "rueckgang": float((v / v.cummax() - 1).min()), "brutto": mb * 252, "t_brutto": tb, "sharpe_brutto": float(x["brutto"].mean() / x["brutto"].std() * 252 ** .5), "wege_am_tag": float(x["wege"].mean()), "grenze_cent": float(x["brutto"].mean() / x["je_dollar"].mean() * 100), "plus": float((x["r"] > 0).mean()), "tage": int(len(x)), "jahre": float(len(x) / 252)}


def rechnen() -> dict:
    q = minuten("QQQ")
    x = tage(q)
    im = (x.index >= PAPER[0]) & (x.index <= PAPER[1])
    fr = (x.index < PAPER[0]) | (x.index >= DANACH)
    p = tage(q, kosten=KOSTEN_PAPER)
    halte = q.groupby("tag")["close"].last()
    kz = {"nachbau": kenn(p[im]), "paperzeit": kenn(x[im]), "frisch": kenn(x[fr]), "frisch_paperkosten": kenn(p[fr]), "davor": kenn(x[x.index < PAPER[0]]), "danach": kenn(x[x.index >= DANACH]), "alles": kenn(x)}
    kz["halten"] = {n: float(halte[m].iloc[-1] / halte[m].iloc[0] - 1) for n, m in (("paperzeit", im), ("danach", halte.index >= DANACH))}
    art = {"vwap": x, "schnitt": tage(q, "schnitt"), "eroeffnung": tage(q, "eroeffnung"), "nur_long": tage(q, seite=1), "nur_short": tage(q, seite=-1), "eine_minute_spaeter": tage(q, spaeter=2)}
    kz["varianten"] = {n: {"alles": kenn(y), "frisch": kenn(y[fr])} for n, y in art.items()}
    l = [linie(q, a) for a in ("vwap", "schnitt")]
    kz["gleiche_seite"] = float(np.mean((q["close"].to_numpy() > l[0]) == (q["close"].to_numpy() > l[1])))
    kz["jahre"] = {str(j): kenn(y) for j, y in x.groupby(x.index.year)}
    kz["stufen"] = []
    for cent in (0, .05, .1, .2, .3, .4, .55, .8, 1.05):
        y = tage(q, kosten=cent / 100)
        kz["stufen"].append({"cent": cent, **{n: {"aus_25000": float(25000 * (1 + y["r"][m]).prod()), "sharpe": float(y["r"][m].mean() / y["r"][m].std() * 252 ** .5)} for n, m in (("paperzeit", im), ("frisch", fr))}})
    korb = {}
    for s in ANDERE:
        d = minuten(s)
        korb[s] = tage(d)
        kz.setdefault("andere", {})[s] = kenn(korb[s])
    alle = pd.DataFrame({s: y["r"] for s, y in korb.items()}).mean(axis=1)
    brutto = pd.DataFrame({s: y["brutto"] for s, y in korb.items()}).mean(axis=1)
    m, t = newey(alle)
    mb, tb = newey(brutto)
    ki = (brutto.index >= PAPER[0]) & (brutto.index <= PAPER[1])
    kf = (brutto.index < PAPER[0]) | (brutto.index >= DANACH)
    teil = {n: dict(zip(("brutto", "t_brutto"), (newey(brutto[z])[0] * 252, newey(brutto[z])[1]))) for n, z in (("paperzeit", ki), ("frisch", kf))}
    kz["jahre_paperkosten"] = {str(j): float((1 + y["r"]).prod() - 1) for j, y in p.groupby(p.index.year)}
    kz["korb"] = {**teil, "mittel": m * 252, "t": t, "sharpe": float(alle.mean() / alle.std() * 252 ** .5), "brutto": mb * 252, "t_brutto": tb, "tage": int(len(alle))}
    for n, v in kz.items():
        print(n, v, flush=True)
    wege = lambda y: [float(z) for z in (25000 * (1 + y["r"]).cumprod()).resample("ME").last()]
    ja = [bool(kz["frisch"]["mittel"] > 0 and kz["frisch"]["t"] >= 2), bool(kz["korb"]["mittel"] > 0 and kz["korb"]["t"] >= 2)]
    # Ein Beispieltag zum Anschauen: Kurs und Linie in Prozent gegen die Eröffnung, keine Kurse.
    tag = x[(x.index > PAPER[1])]["brutto"].sub(x["brutto"].median()).abs().idxmin()
    b = q[q["tag"] == tag]
    lv = linie(b.reset_index(drop=True))
    o0 = b["open"].iloc[0]
    return {"urteil": "haelt" if all(ja) else "teils" if any(ja) else "kippt", "kriterien": [{"text": "frisch", "wert": kz["frisch"]["t"], "grenze": 2, "erfuellt": ja[0]}, {"text": "korb", "wert": kz["korb"]["t"], "grenze": 2, "erfuellt": ja[1]}], "zeit": {"start": str(x.index[0].date()), "ende": str(x.index[-1].date())}, "kennzahlen": kz,
            "bild": {"start": str(x.index[0].to_period("M") - 1), "vwap": [25000.0] + wege(x), "paperkosten": [25000.0] + wege(p), "beispiel": {"tag": str(tag.date()), "kurs": [round(float(v / o0 - 1), 6) for v in b["close"]][::2], "linie": [round(float(v / o0 - 1), 6) for v in lv][::2], "wege": float(x.loc[tag, "wege"]), "brutto": float(x.loc[tag, "brutto"]), "netto": float(x.loc[tag, "r"])}}}
