"""Studie 1, Verfall (McLean, Pontiff 2016): Was bleibt von einem Börsentrick, wenn ihn alle kennen?

Festgelegt vor der ersten Rechnung, wo REGELN.md offen ist:
- Rückgang = 1 - (Mittel über Signale der Testmittel) / (Mittel über Signale der Originalmittel), nicht das Mittel der einzelnen Verhältnisse.
- Die Daten kennen nur das Erscheinungsjahr. "Nach Veröffentlichung" beginnt deshalb im Januar danach.
- Zwischenfenster (nur Ansicht): Signale mit mindestens 12 Monaten darin, verglichen mit der Originalrendite derselben Signale.
- Bootstrap zieht ganze Kalendermonate für alle Signale gemeinsam. t-Werte nach Newey-West mit 6 Lags.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import werkzeug as w

VON, BIS, MIN, ZWISCHEN, BLOCK, ZUEGE = "2016-03", "2025-12", 60, 12, 12, 10_000
NAMEN = {"Asquith Pathak": "Asquith, Pathak", "Gou,": "Guo,", "Hirschleifer": "Hirshleifer"}  # Tippfehler in SignalDoc.csv
QUELLE = "Chen, Zimmermann (2022), Open Source Asset Pricing, Ausgabe Oktober 2026, CC BY 4.0"


def nr(monat: str) -> int:
    return pd.Period(monat, "M").ordinal


def jan(jahr) -> np.ndarray:
    return (np.asarray(jahr, int) - 1970) * 12


def monatlich(d: pd.DataFrame) -> pd.DataFrame:
    """Spalte date wird zum Monatsindex. Doppelte oder fehlende Monate sind ein Fehler."""
    d = d.set_axis(pd.PeriodIndex(pd.to_datetime(d["date"]), freq="M")).drop(columns="date").sort_index()
    if (np.diff(d.index.asi8) != 1).any():
        raise RuntimeError("Monate doppelt oder lückenhaft")
    return d.astype(float)


def teil(r: pd.DataFrame, von, bis) -> pd.DataFrame:
    """Nur die Monate von bis bis (Monatsnummern, eine für alle oder eine je Signal), der Rest wird leer."""
    t = r.index.asi8[:, None]
    return r.where(np.broadcast_to((t >= np.asarray(von)) & (t <= np.asarray(bis)), r.shape))


def auswahl(r: pd.DataFrame, doc: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Signale nach der Regel und die Gründe für alle, die fehlen."""
    p = doc[doc["Cat.Signal"] == "Predictor"].set_index("Acronym")
    d = p[(p["Year"] <= 2015) & p.index.isin(r.columns)]
    alt, neu = (teil(r[d.index], a, b).count() for a, b in ((jan(d["SampleStartYear"]), jan(d["SampleEndYear"]) + 11), (nr(VON), nr(BIS))))
    weg = {"nach 2015 erschienen": sorted(p.index[p["Year"] > 2015]), "nicht in den Daten": sorted(set(p.index[p["Year"] <= 2015]) - set(r.columns)),
           "Originalzeit unter 60 Monaten": sorted(d.index[alt < MIN]), "Testfenster unter 60 Monaten": sorted(d.index[(alt >= MIN) & (neu < MIN)])}
    return d[(alt >= MIN) & (neu >= MIN)], weg


def ziehen(x: pd.DataFrame, zuege: int, seed: int) -> np.ndarray:
    """Je Ziehung das Mittel über alle Signale, aus ganzen Kalendermonaten in Blöcken."""
    belegt = x.index[x.notna().any(axis=1)]
    x = x.loc[belegt[0]: belegt[-1]]
    v, n = x.to_numpy(), len(x)
    i = w.bloecke(n, BLOCK, zuege, seed)
    oft = np.bincount((i + np.arange(zuege)[:, None] * n).ravel(), minlength=zuege * n).reshape(zuege, n).astype(float)
    with np.errstate(invalid="ignore"):
        return np.nanmean((oft @ np.nan_to_num(v)) / (oft @ (~np.isnan(v)).astype(float)), axis=1)


def rueckgang(alt: pd.DataFrame, neu: pd.DataFrame, zuege: int) -> dict:
    """Mittel in Prozent pro Monat, jedes Signal zählt gleich. Originalzeit und Testfenster werden getrennt gezogen."""
    a, b = float(alt.mean().mean()), float(neu.mean().mean())
    z = 1 - ziehen(neu, zuege, 20261221) / ziehen(alt, zuege, 20261220)
    return {"signale": alt.shape[1], "original": a, "test": b, "rueckgang": 1 - b / a, "intervall": np.quantile(z, [.025, .975]).tolist()}


def urteil(rueck: float, unten: float) -> str:
    return "kippt" if rueck < .25 else "haelt" if rueck >= .5 and unten > 0 else "teils"


def glas(x: pd.DataFrame, alt: pd.DataFrame) -> dict:
    ok = x.count() >= ZWISCHEN
    return {"anteil": float(x.loc[:, ok].mean().mean() / alt.loc[:, ok].mean().mean()) if ok.any() else None, "signale": int(ok.sum())}


def wie_im_paper(r: pd.DataFrame, d: pd.DataFrame, bis: str = "2013-12") -> dict:
    """Regression des Papers mit Daten bis 2013: feste Effekte je Signal, je ein Schalter nach der Stichprobe und nach der Veröffentlichung."""
    d = d[d["Year"] <= 2013]
    x = teil(r[d.index], jan(d["SampleStartYear"]), nr(bis))
    t, ende, pub = x.index.asi8[:, None], jan(d["SampleEndYear"]) + 11, jan(d["Year"]) + 11
    da, v = x.notna().to_numpy(), x.to_numpy()
    schalter = [np.where(da, s, np.nan) for s in ((t > ende) & (t <= pub), t > pub)]
    ohne_mittel = lambda q: (q - np.nanmean(q, axis=0))[da]
    b = np.linalg.lstsq(np.column_stack([ohne_mittel(s) for s in schalter]), ohne_mittel(v), rcond=None)[0]
    a = float(np.nanmean(np.where(t <= ende, v, np.nan), axis=0).mean())
    return {"bis": bis, "signale": len(d), "original": a, "rueckgang_nach_stichprobe": float(-b[0] / a), "rueckgang_nach_veroeffentlichung": float(-b[1] / a),
            "paper": {"signale": 97, "original": .582, "rueckgang_nach_stichprobe": .26, "rueckgang_nach_veroeffentlichung": .58}}


def komma(x: float, stellen: int) -> str:
    return f"{x:.{stellen}f}".replace(".", ",")


def kurz(autoren: str) -> str:
    for falsch, richtig in NAMEN.items():
        autoren = autoren.replace(falsch, richtig)
    n = [a for a in re.split(r",\s*and\s+|,\s*|\s+and\s+", re.sub(r"\s+et al\.?", ", et al", autoren.strip())) if a]
    return n[0] if len(n) == 1 else f"{n[0]}, {n[1]}" if len(n) == 2 and n[1] != "et al" else f"{n[0]} u. a."


def auswerten(r: pd.DataFrame, doc: pd.DataFrame, vw: pd.DataFrame, zuege: int = ZUEGE) -> dict:
    """r und vw: Long-Short-Renditen in Prozent, Monat mal Signal."""
    d, weg = auswahl(r, doc)
    r = r[d.index]
    ende, pub = jan(d["SampleEndYear"]) + 11, jan(d["Year"]) + 11
    if (ende >= nr(VON)).any() or (pub >= nr(VON)).any():
        raise RuntimeError("Originalzeit oder Veröffentlichung reicht ins Testfenster")
    alt, neu = teil(r, jan(d["SampleStartYear"]), ende), teil(r, nr(VON), nr(BIS))
    k = rueckgang(alt, neu, zuege)
    g = [glas(teil(r, ende + 1, pub), alt), glas(teil(r, pub + 1, nr(VON) - 1), alt)]
    ma, mn, t = alt.mean(), neu.mean(), neu.apply(lambda s: w.t_wert(s.to_numpy()))
    mittel = neu.loc[VON:BIS].mean(axis=1)
    berichtet = d["Return"].abs()[lambda s: s > 0]

    dv, _ = auswahl(vw, doc[doc["Acronym"].isin(d.index)])
    va, vn = teil(vw[dv.index], jan(dv["SampleStartYear"]), jan(dv["SampleEndYear"]) + 11), teil(vw[dv.index], nr(VON), nr(BIS))
    endet = neu.apply(lambda s: s.last_valid_index())
    frueh = endet[endet < pd.Period(BIS, "M")]
    top = mn.idxmax()
    stufen = [.1, .25, .5, .75, .9]
    return {
        "urteil": urteil(k["rueckgang"], k["intervall"][0]), "von": VON, "bis": BIS, "quelle": QUELLE,
        "kriterien": [
            {"text": "Die Rendite ist im Testfenster um mindestens 50 % kleiner als in der Originalzeit (unter 25 % wäre Kippt).", "wert": k["rueckgang"], "grenze": .5, "erfuellt": k["rueckgang"] >= .5},
            {"text": "Auch das untere Ende des 95-%-Intervalls für den Rückgang liegt über null.", "wert": k["intervall"][0], "grenze": 0.0, "erfuellt": k["intervall"][0] > 0}],
        "kennzahlen": {
            "einheit": "original und test: Prozent pro Monat, ohne Handelskosten", **k, "t_mittel_test": w.t_wert(mittel.to_numpy()),
            "ueberlebt": float((t >= 2).mean()), "positiv": float((mn > 0).mean()), "besser_als_original": float((mn > ma).mean()),
            "zwischenfenster": {"nach_stichprobe": g[0], "nach_veroeffentlichung": g[1]},
            "verteilung": {"stufen": stufen, "original": ma.quantile(stufen).tolist(), "test": mn.quantile(stufen).tolist()},
            "wertgewichtete_zehntel": rueckgang(va, vn, zuege) | {"original_bauweise_gleiche_signale": 1 - float(mn[dv.index].mean() / ma[dv.index].mean())},
            "wie_im_paper": wie_im_paper(r, d),
            "nachbau": {"positiv_im_original": float((ma > 0).mean()), "signale_mit_angabe": len(berichtet), "median_nachbau_zu_paper": float((ma[berichtet.index] / berichtet).median()),
                        "korrelation": float(np.corrcoef(ma[berichtet.index], berichtet)[0, 1]) if len(berichtet) > 2 else None}},
        "bild": {
            "glaeser": [1.0, g[0]["anteil"], g[1]["anteil"], 1 - k["rueckgang"]],
            "signale": [{"name": s, "autor": kurz(str(d.at[s, "Authors"])), "jahr": int(d.at[s, "Year"]), "original": round(ma[s], 3), "test": round(mn[s], 3)} for s in ma.sort_values(ascending=False).index],
            "kurve": {"start": str(pd.Period(VON, "M") - 1), "reihen": {"alle": [100.0, *(100 * (1 + mittel / 100).cumprod()).round(1)]}},
            "ueberlebt": float((t >= 2).mean()), "positiv": float((mn > 0).mean())},
        "hinweise": [
            "Die Daten nennen nur das Erscheinungsjahr. Nach der Veröffentlichung heißt deshalb: ab Januar des Folgejahres.",
            f"Zwischenfenster: nur Signale mit mindestens {ZWISCHEN} Monaten darin ({g[0]['signale']} und {g[1]['signale']} von {len(d)}), verglichen mit ihrer eigenen Originalrendite.",
            *(f"Nicht dabei, {grund}: {', '.join(namen)}." for grund, namen in weg.items() if namen),
            f"{len(frueh)} Signale enden vor Dezember 2025: " + ", ".join(f"{s} ({e})" for s, e in frueh.items()) + "." if len(frueh) else "Alle Signale laufen bis Dezember 2025.",
            f"Wertgewichtete Zehntel: {len(dv)} von {len(d)} Signalen. {len(set(d.index) - set(vw.columns))} haben nur wenige Stufen, etwa Ja und Nein, und lassen sich nicht in Zehntel teilen.",
            f"Ausreißer: {top} bringt im Testfenster {komma(mn[top], 1)} % pro Monat. Ohne dieses Signal wäre der Rückgang {100 * (1 - mn.drop(top).mean() / ma.drop(top).mean()):.0f} %." + (" Dort stehen im typischen Monat nur 4 Firmen auf jeder Seite." if top == "IO_ShortInterest" else ""),
            "Alles Papierrenditen: Kauf und Leerverkauf ohne Handelskosten und ohne Leihgebühr.",
            "Die Kurve startet Ende Februar 2016 bei 100. Der erste Testmonat ist März 2016."]}


def rechnen() -> dict:
    zehntel = w.osap("Portfolios/Full Sets Alt/PredictorAltPorts_DecilesVW.parquet")
    vw = zehntel[zehntel["port"] == "LS"].pivot(index="date", columns="signalname", values="ret").rename_axis(columns=None).reset_index()
    return auswerten(monatlich(w.osap("Portfolios/Full Sets OP/PredictorLSretWide.parquet")), w.osap("SignalDoc.csv"), monatlich(vw))
