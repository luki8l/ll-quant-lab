"""Nr. 46, WM-Trade: Fällt die Börse, wenn die Nationalmannschaft rausfliegt? Regeln in REGELN.md, Nr. 46."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from . import werkzeug as w
from .steuerfonds import kurse

QUELLE = "https://raw.githubusercontent.com/martj42/international_results/master/"
INDEX = {
    "Europa": {"Germany": "^GDAXI", "France": "^FCHI", "England": "^FTSE", "Spain": "^IBEX", "Italy": "FTSEMIB.MI", "Netherlands": "^AEX", "Belgium": "^BFX", "Portugal": "PSI20.LS", "Switzerland": "^SSMI", "Austria": "^ATX", "Denmark": "^OMXC25", "Sweden": "^OMX", "Norway": "OBX.OL", "Turkey": "XU100.IS", "Greece": "GD.AT", "Republic of Ireland": "^ISEQ", "South Africa": "^J203.JO"},
    "Amerika": {"Brazil": "^BVSP", "Mexico": "^MXX", "United States": "^GSPC", "Canada": "^GSPTSE", "Argentina": "ARGT", "Chile": "ECH", "Peru": "EPU"},
    "Asien": {"Japan": "^N225", "South Korea": "^KS11", "Australia": "^AXJO"},
}
OHNE = ("United States", "Canada")
KO = {("FIFA World Cup", 2026): 32, ("UEFA Euro", 2008): 7, ("UEFA Euro", 2012): 7}
STANDARD = {"FIFA World Cup": 16, "UEFA Euro": 15, "Copa América": 8}
KOSTEN = .001


def spiele(r: pd.DataFrame, e: pd.DataFrame) -> pd.DataFrame:
    """Alle Spiele der drei Turniere mit Sieger, Verlierer und der Angabe, ob es ein K.-o.-Spiel war. Platz drei fällt weg."""
    r = r[r["tournament"].isin(STANDARD) & (r["date"] >= "2006") & r["home_score"].notna()].copy()
    r["jahr"] = r["date"].str[:4].astype(int)
    elf = {(x.date, x.home_team, x.away_team): x.winner for x in e.itertuples()}
    aus = []
    for (t, j), g in r.groupby(["tournament", "jahr"]):
        g = g.sort_values("date", kind="stable").reset_index(drop=True)
        n = KO.get((t, j), STANDARD[t])
        for i, x in enumerate(g.itertuples()):
            ko, dritter = i >= len(g) - n, t != "UEFA Euro" and i == len(g) - 2
            if dritter:
                continue
            a, b = float(x.home_score), float(x.away_score)
            sieger = x.home_team if a > b else x.away_team if b > a else elf.get((x.date, x.home_team, x.away_team)) if ko else None
            aus.append({"turnier": t, "jahr": j, "tag": pd.Timestamp(x.date), "a": x.home_team, "b": x.away_team, "ko": ko, "sieger": sieger, "verlierer": None if sieger is None else (x.away_team if sieger == x.home_team else x.home_team), "abstand": abs(a - b), "elfmeter": ko and a == b})
    return pd.DataFrame(aus)


def abnormal(r: dict[str, dict[str, pd.Series]], land: str, tag: pd.Timestamp, gegner: str) -> tuple[pd.Timestamp, float] | None:
    """Rendite des Landes am ersten Handelstag nach dem Spiel minus Mittel der unbeteiligten Länder derselben Weltgegend am selben Tag.
    Länder zählen ab ihrem ersten Kurs. Mindestens zwei Vergleichsländer müssen an dem Tag gehandelt haben."""
    for gegend, l in r.items():
        if land in l:
            s = l[land]
            i = int(s.index.searchsorted(tag, "right"))
            if i == 0 or i >= len(s) or (s.index[i] - tag).days > 6:
                return None
            t = s.index[i]
            andere = [x.loc[t] for n, x in l.items() if n not in (land, gegner) and t in x.index]
            return (t, float(s.iloc[i] - np.mean(andere))) if len(andere) >= 2 else None
    return None


def kenn(x: pd.DataFrame, spalte: str = "wert") -> dict:
    """Mittel mit t-Wert, Fehler nach Handelstag gebündelt."""
    if len(x) < 3:
        return {"mittel": float(x[spalte].mean()) if len(x) else None, "t": None, "n": int(len(x))}
    m, e = x[spalte].mean(), x[spalte] - x[spalte].mean()
    g = e.groupby(x["handelstag"]).sum()
    se = (float((g ** 2).sum()) * len(g) / (len(g) - 1)) ** .5 / len(x)
    return {"mittel": float(m), "t": float(m / se), "n": int(len(x)), "tage": int(len(g)), "minus": float((x[spalte] < 0).mean()), "median": float(x[spalte].median())}


def auswerten(sp: pd.DataFrame, r: dict) -> dict[str, pd.DataFrame]:
    verl, gew, beide = [], [], []
    for x in sp.itertuples():
        w_ = {l: abnormal(r, l, x.tag, g) for l, g in ((x.a, x.b), (x.b, x.a))}
        grund = {"turnier": x.turnier, "jahr": x.jahr, "tag": x.tag, "ko": x.ko, "elfmeter": x.elfmeter, "abstand": x.abstand}
        for l, liste in ((x.verlierer, verl), (x.sieger, gew)):
            if l and w_.get(l):
                liste.append({**grund, "land": l, "gegner": x.b if l == x.a else x.a, "handelstag": w_[l][0], "wert": w_[l][1]})
        if x.ko and all(w_.values()) and x.a not in OHNE and x.b not in OHNE:
            beide.append({**grund, "a": x.a, "b": x.b, "verlierer": x.verlierer, "handelstag": max(v[0] for v in w_.values()), "wert": -(w_[x.a][1] + w_[x.b][1]) / 2 - KOSTEN})
    return {"verlierer": pd.DataFrame(verl), "sieger": pd.DataFrame(gew), "beide": pd.DataFrame(beide)}


def rechnen() -> dict:
    lies = lambda n: pd.read_csv(io.BytesIO(w.holen(QUELLE + n, "fussball_" + n, tage=1)))
    sp = spiele(lies("results.csv"), lies("shootouts.csv"))
    r = {}
    for gegend, l in INDEX.items():
        for land, t in l.items():
            d = kurse(t)
            r.setdefault(gegend, {})[land] = d["Adj Close"].dropna().pct_change().dropna()
            print(land, t, d.index[0].date(), len(d), flush=True)
    a = auswerten(sp, r)
    v, s, b = a["verlierer"], a["sieger"], a["beide"]
    papier = lambda x: x[~x["land"].isin(OHNE)]
    ko = papier(v[v["ko"]])
    kz = {"verlierer": kenn(ko), "beide": kenn(b), "sieger": kenn(papier(s[s["ko"]])), "nur_wm": kenn(ko[ko["turnier"] == "FIFA World Cup"]), "ohne_wm": kenn(ko[ko["turnier"] != "FIFA World Cup"]), "elfmeter": kenn(ko[ko["elfmeter"]]), "hoechstens_ein_tor": kenn(ko[ko["abstand"] <= 1]), "gruppe_verlierer": kenn(papier(v[~v["ko"]])), "gruppe_sieger": kenn(papier(s[~s["ko"]])), "mit_usa_kanada": kenn(v[v["ko"]]), "ohne_brexit": kenn(ko[ko["handelstag"] != pd.Timestamp("2016-06-27")]), "europa": kenn(ko[ko["land"].isin(INDEX["Europa"])])}
    kz["turniere"] = [{"turnier": t, "jahr": int(j), **kenn(g)} for (t, j), g in ko.groupby(["turnier", "jahr"])]
    spx, fenster = kurse("^GSPC")["Close"], []
    for j, g in sp[sp["turnier"] == "FIFA World Cup"].groupby("jahr"):
        i0, i1 = int(spx.index.searchsorted(g["tag"].min(), "left")) - 1, int(spx.index.searchsorted(g["tag"].max(), "right")) - 1
        fenster.append({"jahr": int(j), "von": str(spx.index[i0].date()), "bis": str(spx.index[i1].date()), "rendite": float(spx.iloc[i1] / spx.iloc[i0] - 1)})
    kz["sp500_waehrend_wm"] = fenster
    for n, x in kz.items():
        print(n, x, flush=True)
    ja = [bool(kz["verlierer"]["mittel"] < 0 and kz["verlierer"]["t"] <= -2), bool(kz["beide"]["mittel"] > 0 and kz["beide"]["t"] >= 2)]
    zeile = lambda x: [{"turnier": z["turnier"], "tag": str(z["tag"].date()), "land": z["land"], "gegner": z["gegner"], "elfmeter": bool(z["elfmeter"]), "wert": float(z["wert"])} for z in x.to_dict("records")]
    return {"urteil": "haelt" if all(ja) else "teils" if any(ja) else "kippt", "kriterien": [{"text": "verlierer", "wert": kz["verlierer"]["t"], "grenze": -2, "erfuellt": ja[0]}, {"text": "beide", "wert": kz["beide"]["t"], "grenze": 2, "erfuellt": ja[1]}], "kennzahlen": kz, "bild": {"verlierer": zeile(v[v["ko"]]), "sieger": zeile(s[s["ko"]])}, "spiele": {"ko": int(sp["ko"].sum()), "alle": int(len(sp))}}
