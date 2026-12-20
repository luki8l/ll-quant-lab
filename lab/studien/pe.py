"""Nr. 16, Stafford (2022): Kann man Private Equity mit billigen Aktien und Kredit nachbauen?

Festgelegt vor der ersten Rechnung, wo REGELN.md offen ist:
- Schulden und Guthaben stehen in einer Größe. Bei Schulden kommt der Aufschlag dazu, bei Guthaben nicht.
- Kosten: Wer für I kauft, zahlt I * (1 + c). Im Buch steht I. Beim Verkauf kommt Wert * (1 - c) an.
- Beta: Monatsrendite über T-Bills gegen Mkt-RF von Ken French. Größter Verlust aus Monatswerten, der Startwert zählt mit.
- Rendite über T-Bills im Originalzeitraum: Rendite mit Zinseszins minus T-Bills mit Zinseszins. Monatsmittel mal 12 zusätzlich.
- Bootstrap: Nachbau und S&P 500 ziehen dieselben Monate. Gezählt wird, wie oft der Nachbau die Rendite des S&P 500 plus 0,1 Punkte schafft.
- Open Source Asset Pricing dreht das Signal um: Port 10 ist das billigste Zehntel.

Nach dem ersten Lauf ergänzt, nur zur Ansicht: S&P 500 mit demselben Einsatz, Einsatz jeden Monat nachgestellt, Tagesverlust von B, B ohne Kosten und mit SLYV.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import werkzeug as w
from .depotkurven import abstand, ausschuettungen, datencheck
from .verfall import QUELLE

VON, BIS, KAUF_AB = "2016-01", "2025-12", "2011-12"
ALT, ALT_KAUF_AB = ("1986-04", "2015-06"), "1982-03"
TRANCHEN, EINSATZ, AUFSCHLAG, KOSTEN = 48, 2.0, .005, {"A": .005, "B": .001}
EINSAETZE, GRENZE_BROKER = (1.0, 1.25, 1.5, 1.75, 2.0, 2.5), 4.0
PE, PE_GLEICH, PE_RUSSELL, PE_HALBJAHR22 = .152, .151, .099, -.053  # Cambridge Associates, Stand 31.12.2025 und 30.06.2022
PAPER = {"rendite": .155, "arithmetisch": .209, "vola": .367, "maxdd": -.899, "beta": 1.91, "buch_vola": .122, "buch_maxdd": -.176, "buch_beta": -.02}
PORTS = [f"{i:02d}" for i in range(1, 11)]


# --- Rechenkern ---------------------------------------------------------------------------------------------------------

def depot(r: pd.Series, zins: pd.Series, einsatz: float, kosten: float, aufschlag: float, kauf_ab: str) -> pd.DataFrame:
    """48 Tranchen. r und zins sind Monatsrenditen. Zeilen sind Monatsenden: Eigenkapital zu Börsenkursen und zum Kaufpreis, dazu der Einsatz vor dem Kauf."""
    start = pd.Period(kauf_ab, "M")
    r, zins = r.loc[start + 1:], zins.reindex(r.loc[start + 1:].index)
    if r.isna().any() or zins.isna().any() or r.index[0] != start + 1 or (np.diff(r.index.asi8) != 1).any():
        raise RuntimeError("Monate fehlen")
    wert, buch, schulden = np.zeros(TRANCHEN), np.zeros(TRANCHEN), -1.0
    out, markt = [], 1.0
    for t, (x, z) in enumerate(zip([0.0, *r], [0.0, *zins])):
        wert = wert * (1 + x)
        schulden *= 1 + z + (aufschlag / 12 if schulden > 0 else 0)
        platz = t % TRANCHEN  # hier liegt die Tranche von vor 48 Monaten
        schulden -= wert[platz] * (1 - kosten)
        wert[platz] = buch[platz] = 0
        markt = wert.sum() - schulden
        if markt <= 0:
            out.append((0.0, np.nan, np.nan, 0.0, 0.0))
            break
        hebel = wert.sum() / markt
        kauf = markt * einsatz / TRANCHEN
        wert[platz] = buch[platz] = kauf
        schulden += kauf * (1 + kosten)
        out.append((wert.sum() - schulden, buch.sum() - schulden, hebel, wert.sum(), schulden))
    return pd.DataFrame(out, pd.period_range(start, periods=len(out), freq="M"), ["markt", "buch", "hebel", "wert", "schulden"])


def nachgestellt(r: pd.Series, zins: pd.Series, einsatz: float, kosten: float, aufschlag: float, kauf_ab: str) -> pd.Series:
    """Nur zur Ansicht: Der Einsatz wird jeden Monat zurückgestellt, statt mit den Kursen zu schwanken. Werte je Monatsende, Start 1."""
    start = pd.Period(kauf_ab, "M")
    r = r.loc[start + 1:]
    brutto = einsatz * r - (einsatz - 1) * (zins.reindex(r.index) + aufschlag / 12)
    handel = (einsatz - einsatz * (1 + r) / (1 + brutto)).abs()
    return pd.concat([pd.Series(1.0, [start]), (1 + brutto - kosten * handel).clip(lower=0).cumprod()])


def taeglich(d: pd.DataFrame, kurs: pd.Series, von: str, bis: str) -> dict:
    """Größter Verlust und höchster Einsatz aus Tageskursen. Innerhalb des Monats bleiben Stücke und Schulden, wie sie am Monatsende davor waren."""
    m = kurs.index.to_period("M")
    ende = kurs.groupby(m).last()
    vor = d[["wert", "schulden"]].set_axis(d.index + 1)
    ok = (m >= pd.Period(von, "M")) & (m <= pd.Period(bis, "M"))
    k, mo = kurs[ok], m[ok]
    wert = k.to_numpy() / ende.reindex(mo - 1).to_numpy() * vor["wert"].reindex(mo).to_numpy()
    ek = pd.Series(wert - vor["schulden"].reindex(mo).to_numpy(), k.index)
    dd, hebel = ek / np.maximum(ek.cummax(), d["markt"].loc[pd.Period(von, "M") - 1]) - 1, wert / ek
    return {"maxdd": float(dd.min()), "tief": str(dd.idxmin().date()), "einsatz_max": float(hebel.max()), "tage_ueber_4": int((hebel > GRENZE_BROKER).sum())}


def rendite(s: pd.Series) -> pd.Series:
    return s.pct_change().iloc[1:]


def mass(nav: pd.Series, von: str, bis: str, zins: pd.Series, markt: pd.Series) -> dict:
    """Kennzahlen aus Monatswerten. nav enthält den Monat vor von als Startwert."""
    n = nav.loc[pd.Period(von, "M") - 1: bis]
    r = rendite(n)
    if len(r) != len(pd.period_range(von, bis, freq="M")):
        return {"rendite": -1.0, "vola": None, "maxdd": -1.0, "beta": None, "pleite": str(nav.index[-1])}
    z, m = zins.loc[von:bis], markt.loc[von:bis]
    ex, jahre = r - z, len(r) / 12
    return {"rendite": float((n.iloc[-1] / n.iloc[0]) ** (1 / jahre) - 1), "vola": float(r.std(ddof=1) * 12**.5), "maxdd": float((n / n.cummax() - 1).min()), "beta": float(np.cov(ex, m)[0, 1] / m.var(ddof=1)),
            "ueber_tbill": float((n.iloc[-1] / n.iloc[0]) ** (1 / jahre) - (1 + z).prod() ** (1 / jahre)), "arithmetisch": float(ex.mean() * 12), "endwert": float(n.iloc[-1] / n.iloc[0]), "pleite": None}


def beide(d: pd.DataFrame, von: str, bis: str, zins: pd.Series, markt: pd.Series) -> dict:
    h = d["hebel"].loc[von:bis]
    return {"markt": mass(d["markt"], von, bis, zins, markt), "buch": mass(d["buch"], von, bis, zins, markt), "einsatz": {"mittel": float(h.mean()), "max": float(h.max()), "monate_ueber_4": int((h > GRENZE_BROKER).sum())}}


def geschafft(r: pd.Series, sp: pd.Series, vorsprung: float, zuege: int = 10_000) -> float:
    """Anteil der Block-Bootstraps, in denen der Nachbau den S&P 500 plus Vorsprung erreicht."""
    i, a, b = w.bloecke(len(r), 12, zuege), np.log1p(r.to_numpy()), np.log1p(sp.to_numpy())
    jahr = lambda x: np.expm1(x[i].mean(axis=1) * 12)
    return float((jahr(a) >= jahr(b) + vorsprung).mean())


def urteil(a: float, b: float, latte: float) -> str:
    return ["kippt", "teils", "haelt"][(a >= latte) + (b >= latte)]


# --- Daten --------------------------------------------------------------------------------------------------------------

def korb(d: pd.DataFrame, vorzeichen: float) -> tuple[pd.Series, dict]:
    """Mittel der drei billigsten Zehntel nach EntMult. Prüft Lücken und Richtung."""
    d = d[d["signalname"] == "EntMult"]
    d = d.assign(date=pd.PeriodIndex(pd.to_datetime(d["date"]), freq="M"))
    r = d.pivot(index="date", columns="port", values="ret").astype(float)[PORTS].loc[ALT_KAUF_AB:BIS] / 100
    if r.isna().any().any() or (np.diff(r.index.asi8) != 1).any() or str(r.index[-1]) != BIS:
        raise RuntimeError("EntMult hat Lücken")
    lage = d[d["port"].isin(PORTS) & (d["date"] >= pd.Period(ALT_KAUF_AB, "M"))].assign(s=lambda x: x["signallag"] * vorzeichen).groupby("port")["s"].median()
    if vorzeichen >= 0 or not lage[PORTS].is_monotonic_decreasing:
        raise RuntimeError("Port 10 ist nicht das billigste Zehntel")
    firmen = d[d["port"].isin(PORTS[7:]) & (d["date"] >= pd.Period(VON, "M"))].groupby("date")["Nlong"].sum().mean()
    je = lambda a, b: ((1 + r.loc[a:b]).prod() ** (12 / len(r.loc[a:b])) - 1).tolist()
    return r[PORTS[7:]].mean(axis=1), {"firmen": float(firmen), "multiple": lage.tolist(), "zehntel_original": je(*ALT), "zehntel_test": je(VON, BIS)}


def monatlich(s: pd.Series) -> pd.Series:
    """Monatsrenditen aus Tageskursen, letzter Kurs je Monat."""
    return s.groupby(s.index.to_period("M")).last().pct_change().iloc[1:]


def auswerten(ew: pd.DataFrame, vw: pd.DataFrame, doc: pd.DataFrame, b: pd.Series, sp: pd.Series, fakt: pd.DataFrame, kurs: pd.Series, schwester: pd.Series) -> dict:
    v = float(doc.set_index("Acronym").loc["EntMult", "Sign"])
    (a, infos), (a_vw, _) = korb(ew, v), korb(vw, v)
    zins, markt = fakt["RF"], fakt["Mkt-RF"]
    k = lambda r, L, c, auf=AUFSCHLAG, ab=KAUF_AB: depot(r.loc[:BIS], zins, L, c, auf, ab)
    d = {"A": k(a, EINSATZ, KOSTEN["A"]), "B": k(b, EINSATZ, KOSTEN["B"]), "SP": k(sp, 1.0, 0.0)}
    z = {n: beide(x, VON, BIS, zins, markt) for n, x in d.items()}
    halten = mass((1 + sp.loc[KAUF_AB:BIS]).cumprod(), VON, BIS, zins, markt)
    latte = halten["rendite"] + PE - PE_GLEICH
    ra, rb = z["A"]["markt"]["rendite"], z["B"]["markt"]["rendite"]
    regler = {n: [{"einsatz": L} | {x: y for x, y in beide(k(r, L, KOSTEN.get(n, 0.0)), VON, BIS, zins, markt)["markt"].items() if x in ("rendite", "vola", "maxdd", "beta", "pleite")} for L in EINSAETZE] for n, r in (("A", a), ("B", b), ("SP", sp))}
    alt = beide(depot(a.loc[:ALT[1]], zins, EINSATZ, 0.0, 0.0, ALT_KAUF_AB), *ALT, zins, markt)
    neu_gestellt = {n: mass(nachgestellt(r.loc[:BIS], zins, EINSATZ, KOSTEN[n], AUFSCHLAG, KAUF_AB), VON, BIS, zins, markt) for n, r in (("A", a), ("B", b))}
    alt["nachgestellt"] = mass(nachgestellt(a.loc[:ALT[1]], zins, EINSATZ, 0.0, 0.0, ALT_KAUF_AB), *ALT, zins, markt)
    lang = depot(a, zins, EINSATZ, KOSTEN["A"], AUFSCHLAG, ALT_KAUF_AB)
    halbjahr = lambda r: float((1 + r.loc["2022-01":"2022-06"]).prod() - 1)
    kurve = lambda s, von: (100 * s.loc[pd.Period(von, "M") - 1:] / s.loc[pd.Period(von, "M") - 1]).round(1).tolist()
    ohne = {n: mass((1 + r.loc[KAUF_AB:BIS]).cumprod(), VON, BIS, zins, markt) for n, r in (("A", a), ("B", b))}
    return {
        "urteil": urteil(ra, rb, latte), "von": VON, "bis": BIS, "quelle": QUELLE,
        "kriterien": [
            {"text": "Nah am Paper: billigste drei Zehntel auf Kredit, Rendite pro Jahr", "wert": ra, "grenze": latte, "erfuellt": ra >= latte},
            {"text": "Wirklich kaufbar: ETF IJS auf Kredit, Rendite pro Jahr", "wert": rb, "grenze": latte, "erfuellt": rb >= latte}],
        "kennzahlen": {
            "latte": latte, "nachgestellt": neu_gestellt, "taeglich_B": taeglich(d["B"], kurs, VON, BIS),
            "knapp": {"B_ohne_kosten": beide(k(b, EINSATZ, 0.0), VON, BIS, zins, markt)["markt"]["rendite"], "SLYV": beide(k(schwester, EINSATZ, KOSTEN["B"]), VON, BIS, zins, markt)["markt"]["rendite"]},
            "depots": z, "sp500": halten, "ohne_kredit": ohne, "regler": regler,
            "geschafft": {n: geschafft(rendite(d[n]["markt"]).loc[VON:BIS], sp.loc[VON:BIS], PE - PE_GLEICH) if not z[n]["markt"]["pleite"] else 0.0 for n in ("A", "B")},
            "boersenwert_gewichtet": beide(k(a_vw, EINSATZ, KOSTEN["A"]), VON, BIS, zins, markt)["markt"],
            "cambridge": {"zehn_jahre": PE, "sp500_gleiche_zahlungen": PE_GLEICH, "russell2000_gleiche_zahlungen": PE_RUSSELL, "halbjahr_2022": PE_HALBJAHR22},
            "halbjahr_2022": {"A": halbjahr(rendite(d["A"]["markt"])), "B": halbjahr(rendite(d["B"]["markt"])), "SP": halbjahr(sp), "B_ohne_kredit": halbjahr(b), "A_buch": halbjahr(rendite(d["A"]["buch"])), "B_buch": halbjahr(rendite(d["B"]["buch"]))},
            "original": {"von": ALT[0], "bis": ALT[1], "nachbau": alt, "paper": PAPER}, "korb": infos,
            "lang": beide(lang, ALT[0], BIS, zins, markt) | {"pleite": None if str(lang.index[-1]) == BIS else str(lang.index[-1])}},
        "bild": {"start": str(pd.Period(VON, "M") - 1), "kurven": {n: {b_: kurve(x[b_], VON) for b_ in ("markt", "buch")} for n, x in d.items()},
                 "lang": {"start": str(pd.Period(ALT[0], "M") - 1), "ende": str(lang.index[-1]), "markt": kurve(lang["markt"], ALT[0])}},
        "hinweise": [
            "Die 15,2 % sind ein interner Zinsfuß über alle Fonds, keine Kursreihe. Deshalb zählt nur der Abstand zum S&P 500 mit denselben Ein- und Auszahlungen.",
            "Die Fonds melden freiwillig an Cambridge Associates. Schlechte Fonds können fehlen.",
            "Jede Tranche läuft mit der Monatsrendite des aktuellen Korbs weiter. Im Paper bleibt jede gekaufte Aktie vier Jahre liegen.",
            "Gleich gewichtete Monatsportfolios aus Kleinstfirmen rechnen sich etwas zu schön. Das hilft dem Paper.",
            "Dividenden zählen beim Buchen zum Kaufpreis erst mit dem Verkauf."]}


def rechnen() -> dict:
    sp, ijs, roh, iwn = w.yahoo("^SP500TR")["Close"], w.yahoo("IJS")["Close"], w.yahoo("IJS", False)["Close"], w.yahoo("IWN")["Close"]
    schwester = w.yahoo("SLYV")["Close"]
    datencheck("IJS", ijs, sp.index)
    ausschuettungen("IJS", ijs, roh)
    abstand("IJS gegen IWN", ijs, iwn)
    abstand("IJS gegen SLYV, gleicher Index", ijs["2012":], schwester["2012":])
    fakt = next(iter(w.french("F-F_Research_Data_Factors_CSV.zip").values())) / 100
    fakt.index = fakt.index.to_period("M")
    ort = "Portfolios/Full Sets Alt/PredictorAltPorts_"
    return auswerten(w.osap(ort + "DecilesEW.parquet"), w.osap(ort + "DecilesVW.parquet"), w.osap("SignalDoc.csv"), monatlich(ijs), monatlich(sp), fakt, ijs, monatlich(schwester))
