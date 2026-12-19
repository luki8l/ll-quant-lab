"""Nur Aufbau der Dateien ansehen (Tabellen, Spalten, Zeiträume), keine Renditen. Wird vor der Rechnung wieder gelöscht."""
import re

import requests

from .werkzeug import cboe, french, yahoo

SEITE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html"


def tabellen(name: str) -> dict:
    return {t: {"spalten": list(d.columns), "zeilen": len(d), "von": str(d.index[0])[:10], "bis": str(d.index[-1])[:10], "leer": int(d.isna().sum().sum())} for t, d in french(name).items()}


def rechnen() -> dict:
    links = sorted(set(re.findall(r'ftp/([^"\']*NI[^"\']*\.zip)', requests.get(SEITE, timeout=60, headers={"User-Agent": "Mozilla/5.0"}).text)))
    print(links)
    out = {"links": links, "einfach": tabellen("Portfolios_Formed_on_NI_CSV.zip"), "markt": tabellen("F-F_Research_Data_Factors_CSV.zip")}
    for n in [x for x in links if x.endswith("CSV.zip") and "ME" in x and "daily" not in x.lower()]:
        out[n] = tabellen(n)
    p, s, z = cboe("PPUT"), yahoo("^SP500TR")["Close"], yahoo("^IRX", False)["Close"]
    for a, x in {"pput": p, "sptr": s, "irx": z}.items():
        x = x[x.index >= "1990-01-01"]
        out[a] = {"tage": len(x), "von": str(x.index[0].date()), "bis": str(x.index[-1].date()), "doppelt": int(x.index.duplicated().sum()), "sortiert": bool(x.index.is_monotonic_increasing),
                  "leer": int(x.isna().sum()), "groesste_luecke": int(x.index.to_series().diff().dt.days.max()), "gleich_wie_vortag": int((x.diff() == 0).sum())}
    i, j = p.index[p.index >= "1990-01-01"], s.index[s.index >= "1990-01-01"]
    out["nur_pput"], out["nur_sptr"] = [str(x.date()) for x in i.difference(j)][:40], [str(x.date()) for x in j.difference(i)][:40]
    return out
