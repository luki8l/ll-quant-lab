"""Studie 3: Verdient man mit US-Aktien nur nachts? Haghani, Ragulin, Dewey (2022), Night Moves."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..data import SECTORS
from .werkzeug import BP, bloecke, geldmarkt, kennzahlen, t_wert, yahoo

TEST = "2022-07-01"
BREITE = ["SPY", "QQQ", "IWM", "DIA"] + SECTORS
AKTIEN = ["LLY", "ATRC", "IBM", "RGTI", "PLTR", "SOUN", "LMT", "VVX", "AAPL", "ATEN", "NVDA", "POWI", "CRWD", "RPD", "GEV", "PLPC", "ROK", "KAI", "COST", "COCO"]
AB = {"GEV": "2024-04-02"}  # erster regulärer Handelstag, davor nur Handel per Erscheinen
KOSTEN = [0, 1, 10]  # bp je Trade
BLOCK, ZUEGE = 21, 10_000


def teile(d: pd.DataFrame) -> pd.DataFrame:
    """Nacht = Schluss bis Eröffnung, Tag = Eröffnung bis Schluss. Die Nacht zählt zu dem Tag, an dem sie endet. Tage ohne Eröffnung fallen weg."""
    o, c, vor = d["Open"].where(d["Open"] > 0), d["Close"], d["Close"].shift(1)
    return pd.DataFrame({"nacht": o / vor - 1, "tag": c / o - 1, "halten": c / vor - 1}).iloc[1:].dropna()


def nach_kosten(x: pd.DataFrame, bp: float) -> pd.DataFrame:
    """Nacht und Tag handeln zweimal täglich, Halten kauft einmal."""
    k = 1 - bp * BP
    out = x.copy()
    out[["nacht", "tag"]] = (1 + x[["nacht", "tag"]]) * k**2 - 1
    out.iloc[0, out.columns.get_loc("halten")] = (1 + x["halten"].iloc[0]) * k - 1
    return out


def pro_jahr(r: pd.Series) -> float:
    return float((1 + r).prod() ** (365.25 / ((r.index[-1] - r.index[0]).days + 1)) - 1)


def wahrscheinlich(diff: np.ndarray, block: float = BLOCK, zuege: int = ZUEGE) -> dict:
    """Block-Bootstrap: Wie oft ist die Nacht im Mittel besser als der Tag?"""
    m = diff[bloecke(len(diff), block, zuege)].mean(axis=1)
    return {"p": float((m > 0).mean()), "von": float(np.quantile(m, .025) * 252), "bis": float(np.quantile(m, .975) * 252)}


def urteil(a: bool, b: bool) -> str:
    return "kippt" if not a else "haelt" if b else "teils"


def auswertung(x: pd.DataFrame, cash: pd.Series) -> dict:
    """Mittelwerte je Tag, dazu Rendite, Sharpe Ratio und Endwert je Kostenstufe."""
    k = {str(bp): {n: kennzahlen(r, cash) for n, r in nach_kosten(x, bp).items()} for bp in KOSTEN}
    d = (x["nacht"] - x["tag"]).to_numpy()
    return {"von": str(x.index[0].date()), "bis": str(x.index[-1].date()), "tage": len(x), "mittel": {n: float(r.mean()) for n, r in x.items()},
            "mittel_log": {n: float(np.log1p(r).mean()) for n, r in x.items()}, "differenz": float(d.mean()), "t": t_wert(d), "kosten": k}


def rechnen() -> dict:
    hinweise, breite, aktien = [], {}, {}
    roh = yahoo("SPY")
    x, cash = teile(roh), geldmarkt(roh.index)
    assert float(((1 + x["nacht"]) * (1 + x["tag"]) - 1 - x["halten"]).abs().max()) < 1e-9
    test, frueher = auswertung(x[TEST:], cash), auswertung(x[:"2022-06-30"], cash)
    boot = wahrscheinlich((x["nacht"] - x["tag"])[TEST:].to_numpy())

    eins = test["kosten"]["1"]
    a, b = test["differenz"] > 0, eins["nacht"]["sharpe"] > eins["halten"]["sharpe"]
    for t in BREITE:
        y = teile(yahoo(t))
        je = {}
        for n, z in (("test", y[TEST:]), ("vorher", y[:"2022-06-30"])):
            je[n] = {"von": str(z.index[0].date()), "nacht": pro_jahr(z["nacht"]), "tag": pro_jahr(z["tag"]), "a": bool(z["nacht"].mean() > z["tag"].mean())}
        breite[t] = je.pop("test") | {"vorher": je["vorher"]}
    for t in AKTIEN:
        try:
            d = yahoo(t)
        except RuntimeError as e:
            hinweise.append(f"{t}: keine Kurse ({e}).")
            continue
        y = teile(d[AB.get(t, "1900"):])[TEST:]
        aktien[t] = {"von": str(y.index[0].date()), "bis": str(y.index[-1].date()), "nacht": pro_jahr(y["nacht"]), "tag": pro_jahr(y["tag"]), "halten": pro_jahr(y["halten"])}
        if aktien[t]["bis"] != test["bis"]:
            hinweise.append(f"{t}: Kurse nur bis {aktien[t]['bis']}.")

    # Zustand der Eröffnungskurse
    o, vor = roh["Open"], roh["Close"].shift(1)
    daneben = (o > roh["High"] * 1.0001) | (o < roh["Low"] * .9999)
    gleich = ((o / vor - 1).abs() < 1e-6).iloc[1:]
    je_jahr = pd.Series(x.index).diff().dt.days.max()
    eroeffnung = {"fehlt": len(roh) - 1 - len(x), "ausserhalb_der_spanne": int(daneben.sum()), "ausserhalb_im_test": int(daneben[TEST:].sum()), "gleich_vortag_bis_2000": float(gleich[:"2000"].mean()),
                  "gleich_vortag_2001_bis_2021": float(gleich["2001":"2021"].mean()), "gleich_vortag_im_test": float(gleich[TEST:].mean()), "laengste_luecke_tage": int(je_jahr), "doppelt": int(roh.index.duplicated().sum()),
                  "groesste_nacht": float(x["nacht"].abs().max()), "groesster_tag": float(x["tag"].abs().max())}
    hinweise.append("Yahoo-Eröffnung ist der erste gemeldete Kurs, nicht unbedingt ein Preis, zu dem man große Mengen bekam.")
    hinweise.append("Nacht und Tag rechnen ohne Zins auf das ruhende Geld. Bei der Nacht ist das richtig, beim Tag kämen über Nacht T-Bills dazu.")

    kurve = (1 + x).cumprod()
    m = kurve.groupby(kurve.index.to_period("M")).last() * 100
    start = roh.index[0].to_period("M")
    assert m.index[0] == start + 1 and len(m) == (m.index[-1] - m.index[0]).n + 1
    elm, lps = kurve[:"2022-05-31"].iloc[-1], x[:"2023-12-31"]
    quartal = (1 + lps).groupby(lps.index.to_period("Q")).prod() - 1
    n = int(test["tage"])
    return {
        "urteil": urteil(a, b), "von": test["von"], "bis": test["bis"],
        "kriterien": [
            {"text": "Mittlere Nachtrendite minus mittlere Tagrendite von SPY, je Handelstag", "wert": test["differenz"], "grenze": 0, "erfuellt": a},
            {"text": "Sharpe Ratio von nur nachts (1 bp je Trade) minus Sharpe Ratio von Halten", "wert": eins["nacht"]["sharpe"] - eins["halten"]["sharpe"], "grenze": 0, "erfuellt": b}],
        "kennzahlen": {"test": test, "vorher": frueher, "breite_a_ja": sum(v["a"] for v in breite.values()), "breite_a_ja_vorher": sum(v["vorher"]["a"] for v in breite.values()), "breite_zahl": len(breite),
                       "kosten_bis_null_bp": float(np.log1p(x["nacht"][TEST:]).sum() / (2 * n) / BP), "eroeffnung": eroeffnung,
                       "paper": {"bis": "2022-05-31", "nacht": float(elm["nacht"]), "halten": float(elm["halten"]), "tag": float(elm["tag"]), "elm": {"nacht": 17.5, "halten": 15.2, "tag": .873},
                                 "quartal_bis_2023": {k: float(v) for k, v in quartal.mean().items()}, "lou_polk_skouras": {"nacht": .0184, "tag": .0021}}},
        "bild": {"kurve": {"start": str(start), "reihen": {k: [100.0] + [round(float(v), 1) for v in m[k]] for k in ("nacht", "tag", "halten")}},
                 "test": {bp: {k: v["endwert"] for k, v in d.items()} for bp, d in test["kosten"].items()}, "breite": breite, "bootstrap": boot, "aktien": aktien},
        "hinweise": hinweise,
    }
