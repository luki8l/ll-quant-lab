"""Gegenrechnung zu Studie 16 (Private Equity), blind nur nach REGELN.md geschrieben. Aus werkzeug kommen nur die Lader.

Zwei eigene Rechenwege: ein Kassenbuch mit einzelnen Tranchen (kassenbuch) und eine geschlossene Fassung über einen
Wertindex (schnell), die auch viele Pfade auf einmal rechnet. Beide müssen gleich sein.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import french, osap, yahoo

VON, BIS = pd.Period("2016-01", "M"), pd.Period("2025-12", "M")
START = pd.Period("2011-12", "M")
ALT_START, ALT_VON, ALT_BIS = pd.Period("1982-03", "M"), pd.Period("1986-04", "M"), pd.Period("2015-06", "M")
VORSPRUNG, N = .001, 48
EINSAETZE = (1.0, 1.25, 1.5, 1.75, 2.0, 2.5)


# --- Rechenwege --------------------------------------------------------------------------------------------------------

def kassenbuch(korb: pd.Series, rf: pd.Series, start: pd.Period, einsatz: float = 2.0, kosten: float = 0.0, aufschlag: float = .005,
               n: int = N, reihenfolge: str = "regel", kosten_darin: bool = False, zins: str = "einfach") -> pd.DataFrame:
    """Jede Tranche einzeln. Zeile = Monatsende nach allen Buchungen. reihenfolge: regel | vor_verkauf | vormonat."""
    monate = korb.loc[start:].index
    tranchen: list[dict] = []
    kasse, ek, zeilen = 1.0, 1.0, []
    for k, m in enumerate(monate):
        if k:
            satz = rf[m] + (0 if kasse >= 0 else aufschlag / 12 if zins == "einfach" else (1 + aufschlag) ** (1 / 12) - 1)
            kasse += kasse * satz
            for t in tranchen:
                t["wert"] *= 1 + korb[m]
        vorher = sum(t["wert"] for t in tranchen) + kasse
        for t in [t for t in tranchen if k - t["seit"] == n]:
            kasse += t["wert"] * (1 - kosten)
            tranchen.remove(t)
        messung = {"regel": sum(t["wert"] for t in tranchen) + kasse, "vor_verkauf": vorher, "vormonat": ek if k else 1.0}[reihenfolge]
        if messung <= 0:
            zeilen.append({"m": m, "ek": 0.0, "buch": np.nan, "hebel": np.inf, "kredit": -kasse, "pleite": True})
            break
        betrag = messung * einsatz / n
        if kosten_darin:
            tranchen.append({"wert": betrag * (1 - kosten), "preis": betrag * (1 - kosten), "seit": k})
            kasse -= betrag
        else:
            tranchen.append({"wert": betrag, "preis": betrag, "seit": k})
            kasse -= betrag * (1 + kosten)
        wert = sum(t["wert"] for t in tranchen)
        ek = wert + kasse
        zeilen.append({"m": m, "ek": ek, "buch": sum(t["preis"] for t in tranchen) + kasse, "hebel": wert / ek, "kredit": -kasse, "pleite": ek <= 0})
        if ek <= 0:
            break
    return pd.DataFrame(zeilen).set_index("m")


def schnell(korb: np.ndarray, rf: np.ndarray, einsatz: float, kosten: float, aufschlag: float, n: int = N) -> np.ndarray:
    """Eigenkapital je Monat, viele Pfade (Spalten) auf einmal. Zeile 0 ist der Startmonat ohne Rendite. Nach einer Pleite null."""
    index = np.cumprod(np.vstack([np.ones(korb.shape[1]), 1 + korb[1:]]), axis=0)
    t_max, z = korb.shape
    anteile = np.zeros((t_max, z))  # Stück je Tranche am Wertindex
    kasse, ek, lebt = np.ones(z), np.zeros((t_max, z)), np.ones(z, bool)
    for t in range(t_max):
        if t:
            kasse = kasse * (1 + rf[t] + np.where(kasse < 0, aufschlag / 12, 0))
        if t >= n:
            kasse = kasse + anteile[t - n] * index[t] * (1 - kosten)
        offen = anteile[max(0, t - n + 1): t].sum(0) * index[t]
        e = offen + kasse
        lebt &= e > 0
        kauf = np.where(lebt, e * einsatz / n, 0)
        anteile[t] = kauf / index[t]
        kasse = kasse - kauf * (1 + kosten)
        ek[t] = np.where(lebt, offen + kauf + kasse, 0)
        lebt &= ek[t] > 0
    return ek


# --- Kennzahlen --------------------------------------------------------------------------------------------------------

def monatsrenditen(wert: pd.Series, von: pd.Period, bis: pd.Period) -> pd.Series:
    x = wert.loc[von - 1: bis]
    return (x / x.shift(1) - 1).iloc[1:]


def pa(r: pd.Series) -> float:
    return float(np.exp(np.log1p(r).sum() * 12 / len(r)) - 1) if (r > -1).all() else -1.0


def tief(r: pd.Series) -> tuple[float, str]:
    """Größter Verlust auf Monatsbasis, der Startwert zählt als Hoch."""
    v = pd.concat([pd.Series([1.0]), (1 + r).cumprod().reset_index(drop=True)])
    d = (v / v.cummax() - 1).reset_index(drop=True)
    return float(d.min()), str(r.index[max(int(d.idxmin()) - 1, 0)])


def beta(r: pd.Series, markt: pd.Series, rf: pd.Series) -> float:
    y, x = (r - rf.reindex(r.index)), (markt - rf).reindex(r.index)
    return float(np.cov(y, x, ddof=1)[0, 1] / x.var(ddof=1))


def profil(r: pd.Series, maerkte: dict[str, pd.Series], rf: pd.Series) -> dict:
    d, wann = tief(r)
    return {"rendite": pa(r), "vola": float(r.std(ddof=1) * 12**.5), "maxdd": d, "tief": wann} | {f"beta_{k}": beta(r, m, rf) for k, m in maerkte.items()}


def depotprofil(b: pd.DataFrame, von: pd.Period, bis: pd.Period, maerkte: dict[str, pd.Series], rf: pd.Series) -> dict:
    if b["pleite"].any():
        return {"pleite": str(b.index[-1])}
    h = b["hebel"].loc[von - 1: bis]
    ganz = (b["ek"] / b["ek"].cummax() - 1).loc[von: bis]
    return {"markt": profil(monatsrenditen(b["ek"], von, bis), maerkte, rf), "kaufpreis": profil(monatsrenditen(b["buch"], von, bis), maerkte, rf),
            "maxdd_mit_anlauf": float(ganz.min()), "hebel": {"start": float(h.iloc[0]), "mittel": float(h.mean()), "min": float(h.min()), "max": float(h.max()), "max_am": str(h.idxmax()),
                                                          "ueber4": int((h.iloc[1:] > 4).sum()), "unter2": int((h.iloc[1:] < 2).sum()), "ueber4_ab_start": int((b["hebel"] > 4).sum())},
            "kaufpreis_unter_null": bool((b["buch"].loc[von - 1: bis] <= 0).any())}


# --- Daten -------------------------------------------------------------------------------------------------------------

def zehntel(datei: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    d = osap(datei)
    d = d[d["signalname"] == "EntMult"].copy()
    d["m"] = pd.PeriodIndex(pd.to_datetime(d["date"]), freq="M")
    d["p"] = pd.to_numeric(d["port"], errors="coerce")
    ls = d[d["p"].isna()]
    d = d[d["p"].notna()]
    assert not d.duplicated(["m", "p"]).any(), "doppelte Zeilen"
    print(datei, "Ports:", sorted(d["p"].unique()), "sonstige:", ls["port"].unique(), "Zeitraum:", d["m"].min(), d["m"].max(), "Tage:", sorted(pd.to_datetime(d["date"]).dt.day.unique()))
    breit = lambda s: d.pivot(index="m", columns="p", values=s).astype(float)
    return breit("ret") / 100, breit("signallag"), breit("Nlong")


def monatsweise(kurs: pd.Series) -> pd.Series:
    """Monatsrendite vom letzten Schluss eines Monats zum nächsten."""
    e = kurs.groupby(kurs.index.to_period("M")).last()
    luecken = e.index.to_timestamp().to_period("M").astype("int64")
    assert (np.diff(luecken) == 1).all(), "Monat fehlt"
    return e.pct_change().dropna()


def laden() -> dict:
    doc = osap("SignalDoc.csv").set_index("Acronym").loc["EntMult"]
    print(doc.dropna().astype(str).str.slice(0, 160).to_string())
    roh = next(iter(french("F-F_Research_Data_Factors_CSV.zip").values()))
    ff = roh[[len(str(i)) >= 10 for i in roh.index]] / 100
    ff.index = pd.PeriodIndex(pd.DatetimeIndex(ff.index), freq="M")
    ew, sig, zahl = zehntel("Portfolios/Full Sets Alt/PredictorAltPorts_DecilesEW.parquet")
    vw, _, _ = zehntel("Portfolios/Full Sets Alt/PredictorAltPorts_DecilesVW.parquet")
    ijs, spx = yahoo("IJS")["Close"], yahoo("^SP500TR")["Close"]
    print("IJS", ijs.index[0], ijs.index[-1], "SP500TR", spx.index[0], spx.index[-1], "FF", ff.index[0], ff.index[-1])
    for t in ("2015-12", "2025-12"):
        print(t, "letzter Tag IJS", ijs.loc[t].index[-1].date(), "SP500TR", spx.loc[t].index[-1].date())
    return {"vorzeichen": float(doc["Sign"]), "ff": ff, "ew": ew, "vw": vw, "sig": sig, "zahl": zahl, "ijs": monatsweise(ijs), "spx": monatsweise(spx)}


# --- Bootstrap ---------------------------------------------------------------------------------------------------------

def ziehung(n: int, zuege: int, laenge: int, fest: bool, rng: np.random.Generator) -> np.ndarray:
    """Zeilennummern n x zuege. fest: gleich lange Blöcke, sonst geometrisch verteilt (Politis, Romano). Im Kreis."""
    if fest:
        k = -(-n // laenge)
        s = rng.integers(0, n, (k, zuege))
        return ((s[:, None, :] + np.arange(laenge)[None, :, None]) % n).reshape(-1, zuege)[:n]
    neu = rng.random((n, zuege)) < 1 / laenge
    neu[0] = True
    zeit = np.arange(n)[:, None]
    letzter = np.maximum.accumulate(np.where(neu, zeit, 0), axis=0)
    s = rng.integers(0, n, (n, zuege))
    return (np.take_along_axis(s, letzter, 0) + zeit - letzter) % n


def anteil(r: pd.Series, s: pd.Series, i: np.ndarray) -> dict:
    j = 12 / len(r)
    g = lambda x: np.exp(np.log1p(x.to_numpy()[i]).sum(0) * j) - 1
    d = g(r) - g(s) - VORSPRUNG
    return {"geschafft": float((d >= 0).mean()), "median": float(np.median(d)), "p5": float(np.quantile(d, .05)), "p95": float(np.quantile(d, .95))}


# --- Rechnung ----------------------------------------------------------------------------------------------------------

def rechnen() -> dict:
    x = laden()
    rf, mkt = x["ff"]["RF"], x["ff"]["Mkt-RF"] + x["ff"]["RF"]
    spx = x["spx"]
    maerkte = {"sp500": spx, "crsp": mkt}

    # Welche Zehntel sind billig? Signal und Rendite getrennt zeigen
    tab = pd.DataFrame({"signal_median": x["sig"].median(), "signal_2016": x["sig"].loc[VON:BIS].median(), "ret_bis2009": x["ew"].loc[:"2009-12"].mean() * 12, "ret_fenster": x["ew"].loc[VON:BIS].mean() * 12,
                        "vw_fenster": x["vw"].loc[VON:BIS].mean() * 12, "firmen_fenster": x["zahl"].loc[VON:BIS].mean(), "firmen_alt": x["zahl"].loc[ALT_VON:ALT_BIS].mean()})
    print("Vorzeichen", x["vorzeichen"], "\n", tab.round(4).to_string(), flush=True)
    # OSAP sortiert nach Vorzeichen mal Signal: Das oberste Zehntel ist das mit der höheren erwarteten Rendite
    hoch = bool(x["ew"].loc[:"2009-12", 10].mean() > x["ew"].loc[:"2009-12", 1].mean())
    billig = [8, 9, 10] if hoch else [1, 2, 3]
    korb = {"A": x["ew"][billig].mean(axis=1, skipna=False).dropna(), "Avw": x["vw"][billig].mean(axis=1, skipna=False).dropna(), "B": x["ijs"]}
    kosten = {"A": .005, "Avw": .005, "B": .001}
    print("billig:", billig, {k: (str(v.index[0]), str(v.index[-1]), len(v)) for k, v in korb.items()})
    for k in ("A", "Avw", "B"):
        assert korb[k].loc[START:BIS].index.equals(pd.period_range(START, BIS, freq="M")), k
    assert rf.loc[ALT_START:BIS].notna().all()

    # Messlatte
    rs = monatsrenditen((1 + spx).cumprod(), VON, BIS)
    latte = pa(rs) + VORSPRUNG
    out: dict = {"sp500": pa(rs), "latte": latte, "tbill": pa(rf.loc[VON:BIS]), "crsp": pa(mkt.loc[VON:BIS])}

    # Hauptrechnung
    fahr = lambda k, **kw: kassenbuch(korb[k].loc[:kw.pop("bis", BIS)], rf, kw.pop("start", START), **({"kosten": kosten[k]} | kw))
    haupt = {k: fahr(k) for k in korb}
    out["haupt"] = {k: depotprofil(b, VON, BIS, maerkte, rf) for k, b in haupt.items()}
    for k, b in haupt.items():  # zweiter Rechenweg
        c = korb[k].loc[START:BIS].to_numpy()[:, None]
        e = schnell(c, rf.loc[START:BIS].to_numpy(), 2.0, kosten[k], .005)[:, 0]
        assert np.allclose(e[: len(b)], b["ek"].to_numpy(), rtol=1e-9), k
    ok = {k: not haupt[k]["pleite"].any() and out["haupt"][k]["markt"]["rendite"] >= latte for k in ("A", "B")}
    out["urteil"] = {2: "haelt", 1: "teils", 0: "kippt"}[sum(ok.values())]
    out["abstand"] = {k: out["haupt"][k]["markt"]["rendite"] - latte for k in korb}
    out["korb_ohne_kredit_monatlich"] = {k: profil(v.loc[VON:BIS], maerkte, rf) for k, v in korb.items()}
    sp = {f"{e}": kassenbuch(spx.loc[:BIS], rf, START, einsatz=e) for e in (1.0, 2.0)}
    out["sp500_tranchen"] = {k: depotprofil(b, VON, BIS, maerkte, rf) for k, b in sp.items()}
    out["sp500_halten"] = profil(rs, maerkte, rf)
    out["einsatz"] = {k: {f"{e}": depotprofil(fahr(k, einsatz=e), VON, BIS, maerkte, rf) for e in EINSAETZE} for k in korb}
    for k in out["einsatz"]:
        out["einsatz"][k] = {e: ({a: d["markt"][a] for a in ("rendite", "vola", "maxdd", "beta_sp500", "beta_crsp")} | {"kaufpreis_vola": d["kaufpreis"]["vola"], "kaufpreis_dd": d["kaufpreis"]["maxdd"], "ueber4": d["hebel"]["ueber4"]})
                                 if "markt" in d else d for e, d in out["einsatz"][k].items()}

    h1 = pd.period_range("2022-01", "2022-06", freq="M")
    halb = lambda v: float((1 + v.reindex(h1)).prod() - 1)
    out["halbjahr_2022"] = {k: {"markt": halb(monatsrenditen(b["ek"], VON, BIS)), "kaufpreis": halb(monatsrenditen(b["buch"], VON, BIS))} for k, b in haupt.items()} | {"sp500": halb(spx)}

    # Kalenderjahre, nur aus OSAP und Yahoo
    jahr = lambda s: {str(y): float((1 + g).prod() - 1) for y, g in s.groupby(s.index.year)}
    out["jahre"] = {k: jahr(monatsrenditen(b["ek"], VON, BIS)) for k, b in haupt.items()} | {"sp500": jahr(rs)}

    # Bootstrap: (1) Monatsrenditen des Depots, (2) ganze Maschine auf gezogenen Korbrenditen
    rng = np.random.default_rng(77)
    ziehungen = {"fest12": ziehung(120, 10000, 12, True, rng), "stationaer12": ziehung(120, 10000, 12, False, rng)}
    out["bootstrap"] = {k: {z: anteil(monatsrenditen(b["ek"], VON, BIS), rs, i) for z, i in ziehungen.items()} for k, b in haupt.items() if not b["pleite"].any()}
    lang = pd.period_range(START + 1, BIS, freq="M")
    i = ziehung(len(lang), 10000, 12, False, rng)
    rf_, sp_ = rf.reindex(lang).to_numpy(), spx.reindex(lang).to_numpy()
    for k in ("A", "B"):
        kr = np.vstack([np.zeros(10000), korb[k].reindex(lang).to_numpy()[i]])
        zi = np.vstack([np.zeros(10000), rf_[i]])
        e = schnell(kr, zi, 2.0, kosten[k], .005)
        g = np.where(e[-1] > 0, np.divide(e[-1], e[48], out=np.zeros(10000), where=e[48] > 0), 0) ** .1 - 1
        s = np.exp(np.log1p(sp_[i][48:]).sum(0) / 10) - 1
        out["bootstrap"][k]["maschine_neu"] = {"geschafft": float((g >= s + VORSPRUNG).mean()), "pleite": float((e[-1] <= 0).mean()), "median": float(np.median(g - s - VORSPRUNG))}

    # Andere Lesarten
    def zeile(b: pd.DataFrame, von: pd.Period = VON, bis: pd.Period = BIS) -> float:
        return -1.0 if b["pleite"].any() else pa(monatsrenditen(b["ek"], von, bis))

    les: dict = {}
    for k in ("A", "B"):
        c = korb[k]
        nur = lambda **kw: zeile(fahr(k, **kw))
        l: dict = {"regel": nur(), "eigenkapital_vor_verkauf": nur(reihenfolge="vor_verkauf"), "eigenkapital_vom_vormonat": nur(reihenfolge="vormonat"), "kosten_im_kaufbetrag": nur(kosten_darin=True),
                   "zins_mit_zinseszins": nur(zins="zz"), "ohne_kosten": nur(kosten=0.0), "ohne_kosten_und_aufschlag": nur(kosten=0.0, aufschlag=0.0), "47_monate": nur(n=47), "49_monate": nur(n=49),
                   "erster_kauf_nov2011": nur(start=START - 1), "erster_kauf_jan2012": nur(start=START + 1), "erster_kauf_dez2007": nur(start=pd.Period("2007-12", "M")) if k == "A" or c.index[0] <= pd.Period("2007-12", "M") else None}
        # Einsatz jeden Monat auf 2 zurück, Kosten auf den Umsatz vernachlässigt
        m = c.loc[VON:BIS]
        z = rf.reindex(m.index)
        l["immer_genau_2"] = pa(2 * m - (z + .005 / 12))
        # Start Ende 2015 mit frischem Eigenkapital und sofort vollem Einsatz (48 Tranchen gleich groß gekauft, gestaffelter Verkauf)
        l["sofort_voll"] = sofort(c.loc[:BIS], rf, kosten[k])
        les[k] = l
    e = x["ew"]
    les["A"] |= {"mittel_nach_firmenzahl": zeile(kassenbuch(((e[billig] * x["zahl"][billig]).sum(axis=1) / x["zahl"][billig].sum(axis=1)).loc[:BIS], rf, START, kosten=.005)),
                 "nur_billigstes_zehntel": zeile(kassenbuch(e[billig[-1] if hoch else billig[0]].loc[:BIS], rf, START, kosten=.005)),
                 "zwei_billigste": zeile(kassenbuch(e[billig[1:] if hoch else billig[:2]].mean(axis=1).loc[:BIS], rf, START, kosten=.005)),
                 "alle_zehntel": zeile(kassenbuch(e[list(range(1, 11))].mean(axis=1).loc[:BIS], rf, START, kosten=.005)),
                 "teuerste_drei": zeile(kassenbuch(e[[1, 2, 3] if hoch else [8, 9, 10]].mean(axis=1).loc[:BIS], rf, START, kosten=.005))}
    out["lesarten"] = les
    # Fenster verschieben: gleiche Maschine, andere zehn Jahre
    fen = {}
    for jahr_ in range(2005, 2017):
        v, b_ = pd.Period(f"{jahr_}-01", "M"), pd.Period(f"{jahr_ + 9}-12", "M")
        s = pa(spx.loc[v:b_])
        fen[f"{jahr_}-{jahr_ + 9}"] = {"sp500": s} | {k: zeile(kassenbuch(korb[k].loc[:b_], rf, v - 49, kosten=kosten[k]), v, b_) for k in ("A", "B") if korb[k].index[0] <= v - 49}
    out["fenster"] = fen

    # Gegenprobe am Original
    for name, k in (("A", "A"), ("Avw", "Avw")):
        b = kassenbuch(korb[k].loc[:ALT_BIS], rf, ALT_START, kosten=0.0, aufschlag=0.0)
        if b["pleite"].any():
            out[f"original_{name}"] = {"pleite": str(b.index[-1])}
            continue
        d = depotprofil(b, ALT_VON, ALT_BIS, {"crsp": mkt}, rf)
        for art, sp_alt in (("markt", "ek"), ("kaufpreis", "buch")):
            r = monatsrenditen(b[sp_alt], ALT_VON, ALT_BIS)
            z = rf.reindex(r.index)
            d[art] |= {"ueber_tbill_geometrisch": pa(r) - pa(z), "ueber_tbill_zinseszins": pa(r - z), "ueber_tbill_mittel12": float((r - z).mean() * 12), "vola_ueber": float((r - z).std(ddof=1) * 12**.5), "maxdd_ueber": tief(r - z)[0]}
        out[f"original_{name}"] = d
    b = kassenbuch(korb["A"].loc[:ALT_BIS], rf, ALT_START, einsatz=1.0, kosten=0.0, aufschlag=0.0)
    out["original_A_einsatz1"] = depotprofil(b, ALT_VON, ALT_BIS, {"crsp": mkt}, rf)
    out["original_korb"] = profil(korb["A"].loc[ALT_VON:ALT_BIS], {"crsp": mkt}, rf) | {"crsp_rendite": pa(mkt.loc[ALT_VON:ALT_BIS]), "tbill": pa(rf.loc[ALT_VON:ALT_BIS])}
    alt = korb["A"].loc[ALT_VON:ALT_BIS]
    out["passung"] = {"korr_A_B": float(korb["A"].loc[VON:BIS].corr(korb["B"].loc[VON:BIS])), "korr_A_sp500": {str(s): float(korb["A"].loc[VON:BIS].corr(spx.shift(s).loc[VON:BIS])) for s in (-1, 0, 1)},
                      "korr_A_crsp_alt": float(alt.corr(mkt)), "firmen_je_monat_2016_2025": float(x["zahl"][billig].loc[VON:BIS].sum(axis=1).mean()), "korr_sp500_crsp": float(spx.loc[VON:BIS].corr(mkt))}
    return out


def sofort(korb: pd.Series, rf: pd.Series, kosten: float) -> float:
    """Ohne Anlauf: Ende 2015 Einsatz 2 auf einen Schlag, 48 gleiche Tranchen, die gestaffelt auslaufen."""
    tr, kasse = [[2 / N, j] for j in range(1, N + 1)], 1 - 2 * (1 + kosten)
    ek = 1.0
    for k, m in enumerate(korb.loc[VON:BIS].index, 1):
        kasse *= 1 + rf[m] + (.005 / 12 if kasse < 0 else 0)
        tr = [[v * (1 + korb[m]), e] for v, e in tr]
        kasse += sum(v for v, e in tr if e == k) * (1 - kosten)
        tr = [[v, e] for v, e in tr if e != k]
        ek = sum(v for v, _ in tr) + kasse
        if ek <= 0:
            return -1.0
        kasse -= ek * 2 / N * (1 + kosten)
        tr.append([ek * 2 / N, k + N])
        ek = sum(v for v, _ in tr) + kasse
    return float(ek ** .1 - 1)
