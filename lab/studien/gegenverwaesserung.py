"""Gegenrechnung zu Nr. 8 (Verwässerung), nur nach REGELN.md. Nur Kennzahlen, keine Reihen."""
from __future__ import annotations

import pandas as pd

from .gegenhelfer import einfach_t, hac_t
from .werkzeug import french


def zeig(name: str) -> dict[str, pd.DataFrame]:
    t = french(name)
    for k, v in t.items():
        print(name, "|", k, "|", v.shape, v.index[0], v.index[-1], list(v.columns))
    return t


def kurz(x: pd.Series) -> dict:
    x = x.dropna()
    return {"monate": len(x), "von": str(x.index[0].date()), "bis": str(x.index[-1].date()), "mittel": float(x.mean()), "t_nw6": hac_t(x), "t_einfach": einfach_t(x), "pro_jahr": float(x.mean() * 12), "summe": float(x.sum())}


def rechnen() -> dict:
    a, b = zeig("Portfolios_Formed_on_NI_CSV.zip"), zeig("25_Portfolios_ME_NI_5x5_CSV.zip")
    w = next(v for k, v in a.items() if "value" in k.lower() and "month" in k.lower())
    g = next(v for k, v in b.items() if "value" in k.lower() and "month" in k.lower())
    neg, hoch = next(c for c in w.columns if "<" in c or "neg" in c.lower()), next(c for c in w.columns if c.lower().replace(" ", "") in ("hi20", "high20", "qnt5", "quintile5"))
    print("Spalten:", neg, "|", hoch)
    d = w[neg] - w[hoch]
    aus = {"urteil": "-", "spalten": [neg, hoch], "test": kurz(d["2008-07":"2026-10"]), "original_1970_2003": kurz(d["1970-01":"2003-12"]), "vor_2008": kurz(d[:"2008-06"]), "alles": kurz(d)}
    sp = list(g.columns)
    je = len(sp) // 5
    aus["je_groesse"], aus["spalten_groesse"] = je, sp
    teil = {}
    for i in range(5):
        block = sp[i * je:(i + 1) * je]
        n, h = [c for c in block if "<" in c or "neg" in c.lower() or "NI1" in c.replace(" ", "")], block[-1]
        teil[i + 1] = g[n[0]] - g[h]
        print("Größe", i + 1, n[0], "minus", h)
    aus["groesse"] = {str(i): kurz(v["2008-07":"2026-10"]) for i, v in teil.items()}
    aus["gross"], klein = aus["groesse"]["5"], (teil[2] + teil[3]) / 2
    aus["klein"] = kurz(klein["2008-07":"2026-10"])
    halb = d["2008-07":"2026-10"]
    aus["haelften"] = [kurz(halb.iloc[:len(halb) // 2]), kurz(halb.iloc[len(halb) // 2:])]
    t = aus["test"]
    aus["urteil"] = "kippt" if t["mittel"] <= 0 or t["t_nw6"] < 1 else "haelt" if t["t_nw6"] >= 2 and aus["gross"]["mittel"] > 0 and aus["klein"]["mittel"] > 0 else "teils"
    aus["wert_100"] = {k: float(100 * (1 + w[c]["2008-07":"2026-10"] / 100).prod()) for k, c in (("neg", neg), ("hoch", hoch))}
    return aus
