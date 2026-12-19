"""Gegenprüfung Nr. 2: 93 % VFINX, 62 % VFITX, Kredit 55 % gegen 100 % VFINX."""
import numpy as np

from .gegenhilfe import boot_index, daten, geldmarkt, kenn, konto, kurse


def rechnen() -> dict:
    p = kurse(["VFINX", "VFITX"])
    c = geldmarkt(p.index)
    bp = {"VFINX": 10, "VFITX": 10}
    start = str(p.index[p.index < "1997-01-01"][-1].date())  # Kauf zum letzten Schluss 1996, erster Ertrag am ersten Handelstag 1997
    q = {"VFINX": .93, "VFITX": .62}
    depots = {"A": konto(p, c, {"VFINX": 1, "VFITX": 0}, start, bp), "K": konto(p, c, q, start, bp), "K_ohne_aufschlag": konto(p, c, q, start, bp, aufschlag=0.),
              "K_1.0": konto(p, c, q, start, bp, aufschlag=.01), "K_1.5": konto(p, c, q, start, bp, aufschlag=.015), "K_2.0": konto(p, c, q, start, bp, aufschlag=.02),
              "K_3.0": konto(p, c, q, start, bp, aufschlag=.03), "K_sofort": konto(p, c, q, start, bp, verzug=0), "60/40": konto(p, c, {"VFINX": .6, "VFITX": .4}, start, bp)}
    f1 = {k: kenn(w, c) for k, w in depots.items()}
    f2 = {k: kenn(w, c, "2021-06-01") for k, w in depots.items()}
    f0 = {k: kenn(w[w.index < "2021-06-01"], c) for k, w in depots.items()}
    neu = {k: kenn(konto(p, c, x, "2021-06-01", bp), c) for k, x in {"A": {"VFINX": 1, "VFITX": 0}, "K": q}.items()}
    m = {k: np.log(depots[k]).groupby(depots[k].index.to_period("M")).last().diff().dropna().to_numpy() for k in ("A", "K", "K_1.5", "K_2.0")}
    j = boot_index(len(m["A"]), 12, 10_000, 7)
    vorn = {k: float((m[k][j].sum(1) > m["A"][j].sum(1)).mean()) for k in ("K", "K_1.5", "K_2.0")}
    jahre = {str(y): {k: float(np.expm1(np.log(depots[k]).groupby(depots[k].index.year).last().diff().get(y, np.nan))) for k in ("A", "K")} for y in (2008, 2021, 2022, 2023, 2024, 2025, 2026)}
    # gleitende 10 Jahre: wie oft K vorne
    md = {k: depots[k].groupby(depots[k].index.to_period("M")).last() for k in ("A", "K")}
    g = (md["K"] / md["K"].shift(120)) > (md["A"] / md["A"].shift(120))
    a, k1, k2 = f1["A"], f1["K"], (f2["A"], f2["K"])
    mehr, sicher, spaet = k1["rendite"] > a["rendite"], k1["verlust"] > a["verlust"], k2[1]["rendite"] > k2[0]["rendite"]
    return {"urteil": "kippt" if not mehr else "haelt" if sicher and spaet else "teils", "kriterien": [mehr, sicher, spaet], "daten": daten(["VFINX", "VFITX", "^IRX"]),
            "haupt": f1, "zweites": f2, "zweites_neu_gestartet": neu, "bis_mai_2021": f0, "bootstrap_K_vorne": vorn, "jahre": jahre,
            "zehn_jahre_vorne": float(g[md["K"].shift(120).notna()].mean()), "korrelation_ab_2021_06": float(p.pct_change()["2021-06-01":].corr().iloc[0, 1]),
            "cash_pa": float(c["1997":].sum() / ((c.index[-1] - c.index[c.index < "1997"][-1]).days / 365.25))}
