"""Studie 24: Kann man mitschwimmen, wenn Optionshändler zum Schluss hinterherlaufen müssen? Regeln: REGELN.md, Nr. 24."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from lab.studien import gamma as G
from lab.studien import werkzeug as w
from lab.studien.flaeche import zinsen
from lab.studien.rueckprall import nw, sharpe

MINUTEN = "https://huggingface.co/datasets/syncster-data/historical-market-data/resolve/main/data/stocks/1m"
VON, BIS, NACH_PAPER, KOSTEN = "2016-01-05", "2025-12-12", "2020-06-01", 1e-4
ZEITEN = {"15:00": 900, "15:30": 930, "15:45": 945, "15:50": 950}
KURZ = pd.to_datetime(["2016-11-25", "2017-07-03", "2017-11-24", "2018-07-03", "2018-11-23", "2018-12-24", "2019-07-03", "2019-11-29", "2019-12-24", "2020-11-27", "2020-12-24", "2021-11-26",
                       "2022-11-25", "2023-07-03", "2023-11-24", "2024-07-03", "2024-11-29", "2024-12-24", "2025-07-03", "2025-11-28", "2025-12-24"])
offen = lambda m: (960 - m) / 390


def minuten(sym: str) -> pd.DataFrame:
    """Minutenkerzen der normalen Handelszeit: tag, m (Minute seit Mitternacht in New York), open, high, low, close."""
    s = sym.upper()
    d = pd.read_parquet(io.BytesIO(w.holen(f"{MINUTEN}/{s[0]}/{s}.parquet", f"minuten_{s}.parquet", tage=60)), columns=["ts", "open", "high", "low", "close"])
    t = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
    d["tag"], d["m"] = t.dt.tz_localize(None).dt.normalize(), t.dt.hour * 60 + t.dt.minute
    return d[(d["m"] >= 570) & (d["m"] < 960)].drop(columns="ts").sort_values(["tag", "m"]).reset_index(drop=True)


def marken(d: pd.DataFrame) -> pd.DataFrame:
    """Je Tag: letzter Kurs vor jeder Uhrzeit, Einstieg eine Minute danach, letzter Kurs vor 16 Uhr, Spanne bis 15:50 Uhr."""
    g = d.groupby("tag")
    aus = pd.DataFrame({"ende": g["close"].last(), "letzte": g["m"].last()})
    for m in ZEITEN.values():
        x = d[d["m"] < m].groupby("tag")
        aus[f"vor{m}"], aus[f"vm{m}"] = x["close"].last(), x["m"].last()
        y = d[d["m"] > m].groupby("tag")
        aus[f"ein{m}"], aus[f"em{m}"] = y["open"].first(), y["m"].first()
    x = d[d["m"] < 950].groupby("tag")
    aus["hoch"], aus["tief"] = x["high"].max(), x["low"].min()
    return aus[~aus.index.isin(KURZ) & (aus["letzte"] >= 955)]


def tafel(sym: str, mit_bildern: bool = True) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Je Tag Rendite bis zur Uhrzeit, GEX beim Kurs dieser Uhrzeit, Rendite bis zum Schluss. Dazu der Weg der letzten Stunde und einzelne Gamma-Bilder."""
    lager = w.ORT / f"schlussdruck_v1_{sym}.parquet"
    if not mit_bildern and w.frisch(lager, 2):
        return pd.read_parquet(lager), pd.DataFrame(), {}
    u, mi = G.kurse(sym), minuten(sym)
    a = marken(mi).join(pd.DataFrame({"vortag": u["close"].shift(1), "dividende": u["dividend_amount"], "schluss": u["close"], "umsatz": (u["close"] * u["volume"]).rolling(21).mean().shift(1)}), how="inner")
    r = (u["close"] + u["dividend_amount"]) / u["close"].shift(1) - 1
    a["schwankung"] = r.rolling(21).std().shift(1)
    for m in ZEITEN.values():
        gut = (a[f"vm{m}"] >= m - 5) & (a[f"em{m}"] <= m + 5)
        a[f"r{m}"] = ((a[f"vor{m}"] + a["dividende"]) / a["vortag"] - 1).where(gut)
        a[f"z{m}"] = (a["ende"] / a[f"ein{m}"] - 1).where(gut)
    spalten, bilder = {}, {}
    for tag, b in G.alle_buecher(sym, 2016, 2025, u, zinsen()):
        if tag not in a.index:
            continue
        spalten[tag] = {f"gex{m}": b.gex(float(a.at[tag, f"vor{m}"]), offen(m)) for m in ZEITEN.values()} | {"gex_tief": b.gex(float(a.at[tag, "vor950"]), 0.0)}
        if sym == "spy":
            bilder[tag] = b
    a = a.join(pd.DataFrame(spalten).T)
    lager.parent.mkdir(parents=True, exist_ok=True)
    a.loc[VON:BIS].to_parquet(lager)
    weg = mi[mi["m"] >= 899].pivot_table(index="tag", columns="m", values="close").reindex(a.index).ffill(axis=1)
    return a.loc[VON:BIS], weg.loc[VON:BIS], bilder


def handel(a: pd.DataFrame, m: int = 930, kosten: float = KOSTEN, nur=None) -> pd.DataFrame:
    """Jeder mögliche Handel: Gewinn in Richtung des Tages, vor und nach Kosten, und ob GEX negativ war."""
    d = pd.DataFrame({"brutto": np.sign(a[f"r{m}"]) * a[f"z{m}"], "neg": a[f"gex{m}"] < 0, "druck": a[f"gex{m}"] / a["umsatz"], "gross": a[f"r{m}"].abs() >= a["schwankung"]})
    d = d[a[f"gex{m}"].notna() & a[f"r{m}"].notna() & a[f"z{m}"].notna() & (a[f"r{m}"] != 0)]
    d["netto"] = d["brutto"] - 2 * kosten
    return d


def tage(handelt: dict[str, pd.DataFrame], spalte: str, wahl, kalender: pd.DatetimeIndex) -> pd.Series:
    return sum(h.loc[wahl(h), spalte].reindex(kalender).fillna(0) for h in handelt.values()) / 3


def unterschied(h: pd.DataFrame) -> tuple[float, float]:
    """Mehr Gewinn je Handel bei negativem GEX, t-Wert nach Tagen gebündelt. h: alle ETFs untereinander, Index Tag."""
    X = np.c_[np.ones(len(h)), h["neg"].to_numpy(float)]
    y = h["brutto"].to_numpy()
    inv = np.linalg.inv(X.T @ X)
    b = inv @ X.T @ y
    s = pd.DataFrame(X * (y - X @ b)[:, None]).groupby(h.index.to_numpy()).sum().to_numpy()
    return float(b[1]), float(b[1] / np.sqrt((inv @ (s.T @ s) @ inv)[1, 1]))


def kennzahlen(g: pd.Series) -> dict:
    b, t = nw(g)
    k = (1 + g).cumprod()
    return {"pro_jahr": float(g.mean() * 252), "sharpe": sharpe(g), "t": float(t[0]), "verlust": float((k / k.cummax() - 1).min()), "aktiv": float((g != 0).mean())}


def auswerten(tafeln: dict[str, pd.DataFrame], wege: dict[str, pd.DataFrame]) -> dict:
    h = {s: handel(a) for s, a in tafeln.items()}
    kal = pd.DatetimeIndex(sorted(set().union(*(a.index for a in tafeln.values()))))
    neg, pos, alle = (lambda x: x["neg"]), (lambda x: ~x["neg"]), (lambda x: x["neg"] | True)
    g = tage(h, "netto", neg, kal)
    haupt, zusammen = kennzahlen(g), pd.concat(h.values())
    dif, tdif = unterschied(zusammen)
    spaet = kennzahlen(g.loc[NACH_PAPER:])
    kriterien = [
        {"text": "Gewinn pro Jahr nach Kosten, t-Wert", "wert": haupt["t"], "grenze": 3, "erfuellt": bool(haupt["pro_jahr"] > 0 and haupt["t"] >= 3)},
        {"text": "Mehr Gewinn bei negativem GEX als bei positivem, t-Wert", "wert": tdif, "grenze": 2, "erfuellt": bool(dif > 0 and tdif >= 2)},
        {"text": "Gewinn pro Jahr nach Kosten seit Juni 2020", "wert": spaet["pro_jahr"], "grenze": 0, "erfuellt": bool(spaet["pro_jahr"] > 0)},
    ]
    urteil = "haelt" if all(k["erfuellt"] for k in kriterien) else "teils" if haupt["pro_jahr"] > 0 else "kippt"
    je = lambda x: {"anzahl": int(len(x)), "brutto_bp": float(x["brutto"].mean() * 1e4), "treffer": float((x["brutto"] > 0).mean())} if len(x) else None

    def regression(x):
        y = pd.DataFrame({"y": x["ende"] / x["vor930"] - 1, "x": x["r930"], "neg": x["gex930"] < 0}).dropna()
        aus = {}
        for n, z in (("negativ", y[y["neg"]]), ("positiv", y[~y["neg"]]), ("alle", y)):
            b, t = nw(z["y"], z["x"])
            aus[n] = {"b": float(b[1] * 100), "t": float(t[1]), "r2": float(np.corrcoef(z["y"], z["x"])[0, 1] ** 2), "n": int(len(z))}
        return aus

    def pfad(wahl):
        teile = []
        for s, x in wege.items():
            t = h[s].index[wahl(h[s])]
            z = x.reindex(t)
            vorz = np.sign(tafeln[s].loc[t, "r930"])
            teile.append(z.div(z[929], axis=0).sub(1).mul(vorz, axis=0))
        z = pd.concat(teile).mean() * 1e4
        return [round(float(z[m]), 3) for m in sorted(z.index)]

    fuenf = pd.concat([x.assign(gruppe=pd.qcut(x["druck"], 5, labels=False)) for x in h.values()])
    return {"urteil": urteil, "kriterien": kriterien, "kennzahlen": {
        "haupt": haupt, "brutto": kennzahlen(tage(h, "brutto", neg, kal)), "seit_juni_2020": spaet, "bis_mai_2020": kennzahlen(g.loc[:"2020-05-31"]),
        "halbe_kosten": kennzahlen(tage({s: handel(a, kosten=KOSTEN / 2) for s, a in tafeln.items()}, "netto", neg, kal)),
        "doppelte_kosten": kennzahlen(tage({s: handel(a, kosten=KOSTEN * 2) for s, a in tafeln.items()}, "netto", neg, kal)),
        "positiv": kennzahlen(tage(h, "netto", pos, kal)), "immer": kennzahlen(tage(h, "netto", alle, kal)),
        "unterschied_bp": dif * 1e4, "t_unterschied": tdif,
        "jahre": {str(j): float(x.sum()) for j, x in g.groupby(g.index.year)},
        "etf": {s: {"netto": kennzahlen(x["netto"].where(x["neg"], 0).reindex(kal).fillna(0)), "negativ": je(x[x["neg"]]), "positiv": je(x[~x["neg"]]), "anteil_negativ": float(x["neg"].mean())} for s, x in h.items()},
        "negativ": je(zusammen[zusammen["neg"]]), "positiv_je": je(zusammen[~zusammen["neg"]]),
        "gross": {"negativ": je(zusammen[zusammen["neg"] & zusammen["gross"]]), "positiv": je(zusammen[~zusammen["neg"] & zusammen["gross"]])},
        "gruppen": [je(x) for _, x in fuenf.groupby("gruppe")],
        "zeiten": {n: kennzahlen(tage({s: handel(a, m) for s, a in tafeln.items()}, "netto", neg, kal)) | {"je": je(pd.concat([y[y["neg"]] for y in (handel(a, m) for a in tafeln.values())]))} for n, m in ZEITEN.items()},
        "regression": {s: regression(a) for s, a in tafeln.items()}, "tage": len(kal)},
        "bild": {"pfad_ab": "14:59", "negativ": pfad(neg), "positiv": pfad(pos),
                 "kurven": {"datum": [str(x.date()) for x in g.resample("ME").sum().index], "netto": [round(float(x), 5) for x in g.resample("ME").sum()], "brutto": [round(float(x), 5) for x in tage(h, "brutto", neg, kal).resample("ME").sum()]}}}


def gammabild(b: G.Buch, S: float, punkte: int = 61, weite: float = .10) -> dict:
    """GEX am Morgen über den möglichen Kurs, dazu je Strike (in 1-%-Schritten). Kurs von gestern = 0 %. Nur eigene Rechnung, keine Kurse."""
    x = np.linspace(-weite, weite, punkte)
    stufen = np.round(np.arange(-.10, .1001, .01), 2)
    n = b.rest + 1
    v = np.sqrt(b.w * n / b.ganz)
    d1 = (np.log(S) - b.x) / v + v / 2
    je = S * b.netto * np.exp(-d1 * d1 / 2) / v / np.sqrt(2 * np.pi)
    ort = np.round((np.exp(b.x) / S - 1) / .01).astype(int)
    calls, puts = [[round(float(je[(ort == round(s * 100)) & m].sum() / 1e9), 4) for s in stufen] for m in (b.netto > 0, b.netto < 0)]
    k = b.kippunkt(S)
    return {"x": [round(float(y), 4) for y in x], "gex": [round(b.gex(S * (1 + y), 1.0) / 1e9, 3) for y in x], "strikes": [float(s) for s in stufen], "calls": calls, "puts": puts, "kippunkt": None if np.isnan(k) else round(k / S - 1, 4)}


def rechnen() -> dict:
    tafeln, wege, bilder = {}, {}, {}
    for s in G.ETFS:
        tafeln[s], wege[s], b = tafel(s)
        bilder = b or bilder
        print(s, len(tafeln[s]), "Tage, davon mit GEX", int(tafeln[s]["gex930"].notna().sum()), flush=True)
    aus = auswerten(tafeln, wege)
    a, u = tafeln["spy"], G.kurse("spy")["close"]
    r = a["r930"].where(a["gex930"].notna())
    wahl = [r.idxmin(), r.idxmax(), pd.Timestamp("2017-10-05"), pd.Timestamp("2024-08-05"), pd.Timestamp("2025-04-04"), max(bilder)]
    aus["bild"]["tage"] = {str(t.date()): gammabild(bilder[t], float(u.shift(1)[t])) | {"tag": round(float(a.at[t, "r930"]), 4), "danach": round(float(a.at[t, "z930"]), 4)} for t in wahl if t in bilder and t in a.index}
    g = a["gex930"].resample("ME").mean() / 1e9
    aus["bild"]["gex"] = {"datum": [str(x.date()) for x in g.index], "mrd": [round(float(x), 3) for x in g]}
    return {"urteil": aus.pop("urteil"), "von": VON, "bis": BIS} | aus
