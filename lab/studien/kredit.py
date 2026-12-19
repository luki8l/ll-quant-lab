"""Studie 2, Kredit: Schlägt ein gemischtes Depot auf Kredit 100 % Aktien? Regeln: REGELN.md."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .depotkurven import abstand, ausschuettungen, datencheck, kurve, kurz, monate, signale, verlust
from .werkzeug import BP, KREDIT, bloecke, depot, geldmarkt, kennzahlen, yahoo

MIX, EINSATZ = np.array([.6, .4]), 1.55  # 93 % Aktien, 62 % Anleihen, -55 % Cash
HAUPT, ZWEIT = "1997-01-01", "2021-06-01"
KRISEN = {"Dotcom-Crash 2000 bis 2002": ("2000-03-31", "2002-10-31"), "Finanzkrise 2007 bis 2009": ("2007-10-31", "2009-03-31"), "Corona 2020": ("2020-01-31", "2020-04-30"), "Zinsschock 2022": ("2021-12-31", "2022-10-31")}


def laden() -> tuple[pd.DataFrame, pd.Series, list[str]]:
    """Tagesrenditen beider Fonds bis zum letzten Tag, an dem beide einen echten Kurs haben."""
    a, b, spy, ief = (yahoo(t)["Close"] for t in ("VFINX", "VFITX", "SPY", "IEF"))
    hinweise = []
    for n, s in (("VFINX", a), ("VFITX", b)):
        fehlt = datencheck(n, s["1993-02-01":], spy.index)["fehlt"]
        if fehlt:
            hinweise.append(f"{n}: {fehlt} Handelstage ohne Kurs seit 1993.")
        ausschuettungen(n, s["1994-01-01":], yahoo(n, False)["Close"]["1994-01-01":])
    abstand("VFINX gegen SPY", a, spy)
    abstand("VFITX gegen IEF", b, ief)
    ende = min(a.index[-1], b.index[-1])
    if ende < spy.index[-1]:
        hinweise.append(f"Yahoo liefert einen der beiden Fonds nur bis {ende:%d.%m.%Y}. Dort endet die Rechnung.")
    px = pd.DataFrame({"aktien": a, "anleihen": b.reindex(a.index.union(b.index)).ffill()}).reindex(a.index)[b.index[0]:ende]
    return px.pct_change(fill_method=None).fillna(0), geldmarkt(px.index), hinweise


def lauf(r: pd.DataFrame, cash: pd.Series, ziel: np.ndarray, ab: str = HAUPT, kredit: float = KREDIT, kosten: float = 10 * BP) -> pd.Series:
    return depot(r, cash, {i: ziel for i in signale(r.index, ab)}, kosten, kredit=kredit)["netto"]


def vorne(a: pd.Series, b: pd.Series, zuege: int = 10_000) -> float:
    """Anteil der Block-Bootstraps, in denen a mehr Rendite bringt als b."""
    x = (np.log1p(monate(a)) - np.log1p(monate(b))).to_numpy()
    return float((x[bloecke(len(x), 12, zuege)].sum(axis=1) > 0).mean())


def urteil(haupt: dict, zweit: dict) -> tuple[str, list[dict]]:
    k = [{"text": "Mehr Rendite pro Jahr als 100 % Aktien seit 1997", "wert": haupt["kredit"]["rendite"], "grenze": haupt["aktien"]["rendite"]},
         {"text": "Kleinerer größter Verlust als 100 % Aktien seit 1997", "wert": haupt["kredit"]["maxdd"], "grenze": haupt["aktien"]["maxdd"]},
         {"text": "Mehr Rendite pro Jahr als 100 % Aktien seit Juni 2021", "wert": zweit["kredit"]["rendite"], "grenze": zweit["aktien"]["rendite"]}]
    for x in k:
        x["erfuellt"] = bool(x["wert"] > x["grenze"])
    return "haelt" if all(x["erfuellt"] for x in k) else "teils" if k[0]["erfuellt"] else "kippt", k


def auswerten(r: pd.DataFrame, cash: pd.Series) -> dict:
    nur_aktien = np.array([1.0, 0.0])
    d = {"kredit": lauf(r, cash, EINSATZ * MIX), "aktien": lauf(r, cash, nur_aktien), "gemischt": lauf(r, cash, MIX)}
    haupt, zweit = ({k: kennzahlen(x[ab:], cash) for k, x in d.items()} for ab in (HAUPT, ZWEIT))
    u, kriterien = urteil(haupt, zweit)
    # Nachbau der Zahl von WisdomTree: 1994 bis April 2021, ohne Aufschlag und ohne Handelskosten
    alt = [kennzahlen(lauf(r, cash, z, "1994-01-01", 0, 0)[:"2021-04-30"], cash) for z in (EINSATZ * MIX, nur_aktien)]
    regler = [{"aufschlag": a} | kurz(kennzahlen(lauf(r, cash, EINSATZ * MIX, kredit=a), cash)) for a in (0, .005, .01, .02, .03, .04, .06)]
    einsatz = [{"einsatz": e} | kurz(kennzahlen(lauf(r, cash, e * MIX), cash)) for e in (1, 1.25, 1.55, 1.75, 2)]
    krisen = [{"name": n, "von": v, "bis": b, "kredit": verlust(d["kredit"], v, b), "aktien": verlust(d["aktien"], v, b)} for n, (v, b) in KRISEN.items()]
    return {"urteil": u, "von": haupt["kredit"]["von"], "bis": haupt["kredit"]["bis"], "kriterien": kriterien,
            "kennzahlen": {"haupt": haupt, "zweit": zweit, "bootstrap_mehr_rendite": vorne(d["kredit"], d["aktien"]), "bootstrap_zweit": vorne(d["kredit"][ZWEIT:], d["aktien"][ZWEIT:]),
                           "nachbau": {"von": alt[0]["von"], "bis": alt[0]["bis"], "kredit": alt[0]["rendite"], "aktien": alt[1]["rendite"], "vorsprung": alt[0]["rendite"] - alt[1]["rendite"], "vorsprung_quelle": .027}},
            "bild": {"kurve": kurve(d), "regler": regler, "einsatz": einsatz, "krisen": krisen}}


def rechnen() -> dict:
    r, cash, hinweise = laden()
    return auswerten(r, cash) | {"hinweise": hinweise + ["VFINX und VFITX sind echte Fonds mit laufender Gebühr. Im alten Paper waren es lange Firmenanleihen, hier mittlere US-Staatsanleihen."]}
