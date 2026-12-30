"""Hilfslauf zur Gegenrechnung von Nr. 53: Warum hat eine Firma in einer der beiden Rechnungen keinen Rang? Öffentliche SEC-Zahlen, keine Kurse."""
import numpy as np
import pandas as pd

from . import gegen53 as g
from . import minifonds_daten as md
from . import werkzeug as w

FRAGEN = {"AIG": (5272, ["2011-08-31", "2012-02-29", "2012-04-30", "2012-06-29", "2022-10-31", "2022-12-30"]), "APA": (1841666, ["2024-06-28", "2025-08-29", "2025-12-31"]), "GM": (1467858, ["2024-02-29", "2024-03-28"]), "INTU": (896878, ["2015-11-30", "2017-11-30", "2019-09-30"]), "FDO": (34408, ["2011-10-31", "2013-10-31"]),
          "NRG": (1013871, ["2021-11-30", "2022-04-29"]), "FOX": (1754301, ["2019-05-31", "2019-07-31"]), "PARA": (813828, ["2019-12-31", "2022-10-31"]), "TER": (97210, ["2011-06-30"]), "NLOK": (849399, ["2020-02-28"]), "HIG": (874766, ["2011-06-30"]), "CMCSA": (1166691, ["2025-11-28"]), "CHTR": (1091667, ["2025-11-28"]), "AVP": (8868, ["2014-05-30"])}


def rechnen() -> dict:
    f = pd.read_parquet(w.ORT / "mf_fakten.parquet")
    aus = {}
    for k, (c, tage) in FRAGEN.items():
        x = f[f["cik"] == c]
        a, b = md.staende(x), g.staende(g.berichte({c: x}, [c], {}))
        for t in tage:
            u = [z for z in a if z["eingereicht"] < pd.Timestamp(t)][-1:]
            v = [z for z in b if z["f"] < g.tag(t)][-1:]
            letzte = x[(x["eingereicht"] < t) & (x["ende"] > pd.Timestamp(t) - pd.Timedelta(days=420))].sort_values(["posten", "ende", "start"])
            letzte = letzte[letzte["eingereicht"] >= letzte["eingereicht"].max() - pd.Timedelta(days=5)]
            aus[f"{k} {t}"] = {"unser": {n: (str(q.date()) if isinstance(q, pd.Timestamp) else q) for n, q in u[0].items()} if u else None, "gegen": {n: [float(y) if np.isscalar(y) else y for y in q] if isinstance(q, tuple) else q for n, q in v[0].items()} if v else None,
                               "bericht": [[p.posten[:34], str(p.start)[:10], str(p.ende)[:10], str(p.eingereicht)[:10], p.wert] for p in letzte.itertuples() if (p.ende - pd.Timestamp(t)).days > -220]}
    return aus
