"""Gegenprüfung zu Nr. 1 und 9: Welche Papiere stecken in den Portfolios von Open Source Asset Pricing? Nur Zählungen und Kennzahlen."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .gegenhelfer import einfach_t, hac_t
from .gegenverfall import auswahl, breit
from .werkzeug import OSAP, french, holen, osap, yahoo

JAHRE = [1965, 1975, 1985, 1995, 2000, 2005, 2010, 2012, 2016, 2020, 2024, 2025]


def firmen(d: pd.DataFrame) -> pd.DataFrame:
    """Papiere je Signal und Monat, Summe über alle nummerierten Gruppen."""
    d = d[d["port"].astype(str) != "LS"]
    d = d.assign(m=pd.to_datetime(d["date"]).dt.to_period("M"), n=d[["Nlong", "Nshort"]].fillna(0).max(axis=1))
    return d.pivot_table(index="m", columns="signalname", values="n", aggfunc="sum")


def je_jahr(x: pd.DataFrame | pd.Series):
    return x.groupby(x.index.year).mean().reindex(JAHRE).round(0)


def kurz(x: pd.Series) -> dict:
    x = x.dropna()
    return {"monate": len(x), "mittel": float(x.mean()), "t": hac_t(x), "t_einfach": einfach_t(x)}


def notizen() -> None:
    for name in ("Release%20Notes%202026.10.md", "README.md"):
        try:
            t = holen(OSAP + name, "osap_" + name.replace("%20", "_")).decode("utf8", "replace")
        except Exception as e:  # noqa: BLE001
            print(name, str(e)[:80])
            continue
        for z in t.splitlines():
            if re.search(r"shrcd|share code|common stock|ETF|CIZ|universe|securit", z, re.I):
                print(name, "|", z.strip()[:260])


def rechnen() -> dict:
    notizen()
    aus: dict = {"urteil": "-"}
    a, b = (osap(f"Portfolios/Full Sets Alt/PredictorAltPorts_{n}.parquet") for n in ("DecilesVW", "LiqScreen_ME_gt_NYSE20pct"))
    na, nb = firmen(a), firmen(b)
    ni = french("Portfolios_Formed_on_NI_CSV.zip")["Number of Firms in Portfolios"][["< 0", "ZERO", "Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"]].sum(axis=1)
    ni.index = ni.index.to_period("M")
    tab = pd.DataFrame({"MaxRet A": je_jahr(na["MaxRet"]), "MaxRet B": je_jahr(nb["MaxRet"]), **{s: je_jahr(na[s]) for s in ("BM", "Mom12m", "IdioVol3F", "IdioRisk", "Size", "BetaTailRisk", "AssetGrowth") if s in na}, "French NI": je_jahr(ni)})
    print(tab.to_string())
    aus["firmen_maxret"] = {str(k): v for k, v in tab[["MaxRet A", "MaxRet B", "French NI"]].T.to_dict().items()}

    # Woran hängt das ruhigste Zehntel?
    anl = pd.DataFrame({t: yahoo(t)["Close"].resample("ME").last().pct_change() * 100 for t in ("SPY", "IEF", "LQD", "TIP", "BIL")})
    anl.index = anl.index.to_period("M")
    f = french("Portfolios_Formed_on_VAR_CSV.zip"), french("Portfolios_Formed_on_RESVAR_CSV.zip")
    fr = {}
    for n, t in zip(("VAR", "RESVAR"), f):
        w = next(v for k, v in t.items() if "value" in k.lower() and "month" in k.lower())
        w.index = w.index.to_period("M")
        fr[n] = w
        print(n, list(w.columns), w.index[0], w.index[-1])
    for name, d in (("A", a), ("B", b)):
        p = d[d["signalname"] == "MaxRet"].assign(m=lambda z: pd.to_datetime(z["date"]).dt.to_period("M")).pivot(index="m", columns="port", values="ret").astype(float)
        for fenster in (("1990-01", "2005-12"), ("2012-01", "2025-12")):
            x = p["10"][fenster[0]:fenster[1]]
            e = {"ruhig_vola_jahr": float(x.std() * 12**.5), "wild_vola_jahr": float(p["01"][fenster[0]:fenster[1]].std() * 12**.5)}
            g = pd.concat([x.rename("x"), anl], axis=1).dropna()
            if len(g) > 60:
                e |= {"korrelation": {t: float(g["x"].corr(g[t])) for t in anl}}
                z = np.column_stack([np.ones(len(g)), g[["SPY", "LQD"]]])
                q = np.linalg.lstsq(z, g["x"], rcond=None)[0]
                e |= {"beta_SPY": float(q[1]), "beta_LQD": float(q[2]), "r2": float(1 - ((g["x"] - z @ q)**2).sum() / ((g["x"] - g["x"].mean())**2).sum())}
            aus[f"{name}_{fenster[0][:4]}"] = e
    for n, w in fr.items():
        lo, hi = (next(c for c in w.columns if c.replace(" ", "").lower() == s) for s in ("lo10", "hi10"))
        d = w[lo] - w[hi]
        x = w[lo]["2012-01":"2025-12"]
        g = pd.concat([x.rename("x"), anl], axis=1).dropna()
        aus[f"french_{n}"] = {"test": kurz(d["2012-01":"2025-12"]), "original": kurz(d["1963-07":"2005-12"]), "ruhig_vola_jahr": float(x.std() * 12**.5), "korrelation": {t: float(g["x"].corr(g[t])) for t in anl}}

    for datei in ("LiqScreen_NYSEonly", "LiqScreen_Price_gt_5"):
        try:
            d = osap(f"Portfolios/Full Sets Alt/PredictorAltPorts_{datei}.parquet")
            p = d[d["signalname"] == "MaxRet"].assign(m=lambda z: pd.to_datetime(z["date"]).dt.to_period("M")).pivot(index="m", columns="port", values="ret").astype(float)
            aus[datei] = {"firmen": {str(k): v for k, v in je_jahr(firmen(d)["MaxRet"]).items()}, "test": kurz(p["LS"]["2012-01":"2025-12"]), "original": kurz(p["LS"]["1962-07":"2005-12"]), "ruhig_vola_jahr": float(p["10"]["2012-01":"2025-12"].std() * 12**.5)}
        except Exception as e:  # noqa: BLE001
            print(datei, str(e)[:100])

    # Nr. 1: Wie viele der 199 Signale sortieren mehr Papiere, als es US-Stammaktien gibt?
    voll = osap("Portfolios/Full Sets OP/PredictorPortsFull.parquet")
    print(list(voll.columns))
    n = firmen(voll)["2016-03":"2025-12"].mean()
    doc = osap("SignalDoc.csv").drop_duplicates("Acronym").set_index("Acronym")
    doc = doc[(doc["Cat.Signal"] == "Predictor") & (pd.to_numeric(doc["Year"]) <= 2015)]
    o, t, dd = auswahl(breit(osap("Portfolios/Full Sets OP/PredictorLSretWide.parquet")), doc)
    n = n.reindex(o.columns)
    grenze = float(ni["2016-03":"2025-12"].mean() * 1.25)
    viel = n > grenze
    print("Papiere je Signal im Testfenster:", n.describe().round(0).to_dict(), "Grenze", grenze)
    print("darüber:", n[viel].round(0).astype(int).sort_values(ascending=False).to_dict())
    r = lambda s: {"signale": int(s.sum()), "original": float(o.loc[:, s].mean().mean()), "test": float(t.loc[:, s].mean().mean()), "rueckgang": float(1 - t.loc[:, s].mean().mean() / o.loc[:, s].mean().mean())}
    aus["verfall_viele_papiere"], aus["verfall_rest"] = r(viel), r(~viel)
    ohne = o.columns != "IO_ShortInterest"
    aus["verfall_ohne_io_short"] = r(pd.Series(ohne, o.columns))
    aus["verfall_median_je_signal"] = float((1 - t.mean() / o.mean()).median())
    return aus
