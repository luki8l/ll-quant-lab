"""Gegenrechnung zu Nr. 44 (Zwillingsaktien), geschrieben nur nach REGELN.md, bevor Code und Ergebnis der Studie gelesen wurden.

Entscheidungen, wo die Regel etwas offen lässt (Wirkung wird unter "lesarten" gemessen):
- Gemeinsamer Handelstag = beide haben einen Schlusskurs. Der laufende Tag fehlt.
- Das Fenster braucht 250 gültige Tage vor heute, sonst kein Signal. Fehlertage zählen nicht hinein. Nach einem Bruch wieder 250 Tage warten, Stand zurück auf halb und halb (ohne Kosten).
- Handelbar: kleinerer der beiden Umsatz-Mediane der letzten 60 gemeinsamen Tage vor dem Monat. Eine handelbare Firma zählt auch dann (mit null), wenn noch kein Signal möglich ist.
- Fällt ein Paar heraus, kostet der Weg zurück auf halb und halb am letzten Tag des letzten handelbaren Monats.
- Signal wird jeden Tag neu geprüft. Fehlt Umsatz am Signaltag oder am Handelstag, zählt das nächste gültige Signal.
- Monatswert je Paar = Summe der täglichen Mehrerträge minus Kosten. Zwei Paare derselben Firma zählen zusammen als eine Firma. Jahr = Monatsmittel mal 12.
"""
from __future__ import annotations

import time
import traceback

import numpy as np
import pandas as pd

from .werkzeug import ORT, frisch

LISTE = {
    "CH": "RO.SW ROG.SW|LISN.SW LISP.SW|SCHN.SW SCHP.SW|UHR.SW UHRN.SW",
    "DE": "VOW.DE VOW3.DE|BMW.DE BMW3.DE|HEN.DE HEN3.DE|SIX2.DE SIX3.DE|FPE.DE FPE3.DE|SRT.DE SRT3.DE|DRW8.DE DRW3.DE|RWE.DE RWE3.DE|KSB.DE KSB3.DE|MEO.DE MEO3.DE|CEC.DE CEC1.DE|BIO.DE BIO3.DE|EUK2.DE EUK3.DE",
    "SE": "ATCO-A.ST ATCO-B.ST|VOLV-A.ST VOLV-B.ST|ERIC-A.ST ERIC-B.ST|INVE-A.ST INVE-B.ST|SEB-A.ST SEB-C.ST|SHB-A.ST SHB-B.ST|ESSITY-A.ST ESSITY-B.ST|SCA-A.ST SCA-B.ST|EPI-A.ST EPI-B.ST|SKF-A.ST SKF-B.ST|ELUX-A.ST ELUX-B.ST|INDU-A.ST INDU-C.ST|HUSQ-A.ST HUSQ-B.ST|SSAB-A.ST SSAB-B.ST|STE-A.ST STE-R.ST|KINV-A.ST KINV-B.ST|TEL2-A.ST TEL2-B.ST|MTG-A.ST MTG-B.ST|HOLM-A.ST HOLM-B.ST|RATO-A.ST RATO-B.ST|SWEC-A.ST SWEC-B.ST|NCC-A.ST NCC-B.ST|CORE-A.ST CORE-B.ST|SAGA-A.ST SAGA-B.ST|HUFV-A.ST HUFV-C.ST|VPLAY-A.ST VPLAY-B.ST|SVOL-A.ST SVOL-B.ST|MIDW-A.ST MIDW-B.ST|SKIS-A.ST SKIS-B.ST|ORTI-A.ST ORTI-B.ST|EPRO-A.ST EPRO-B.ST|NMAN-A.ST NMAN-B.ST",
    "DK": "MAERSK-A.CO MAERSK-B.CO|CARL-A.CO CARL-B.CO|ROCK-A.CO ROCK-B.CO",
    "NO": "SCHA.OL SCHB.OL|VENDA.OL VENDB.OL|WWI.OL WWIB.OL|ODF.OL ODFB.OL",
    "FI": "STEAV.HE STERV.HE|METSA.HE METSB.HE|KESKOA.HE KESKOB.HE|ORNAV.HE ORNBV.HE|ALBAV.HE ALBBV.HE|RAIKV.HE RAIVV.HE|ILKKA1.HE ILKKA2.HE",
    "IT": "TIT.MI TITR.MI|DAN.MI DANR.MI|BZU.MI BZUR.MI|ISP.MI ISPR.MI|SPM.MI SPMR.MI",
    "ES": "GRF.MC GRF-P.MC",
    "UK": "SDR.L SDRC.L|YNGA.L YNGN.L|RDSA.L RDSB.L",
    "US": "GOOG GOOGL|BRK-A BRK-B|FOXA FOX|NWSA NWS|LEN LEN-B|HEI HEI-A|BF-A BF-B|UAA UA|LBRDA LBRDK|LBTYA LBTYK|FWONA FWONK|LILA LILAK|MOG-A MOG-B|HVT HVT-A|GTN GTN-A|CWEN CWEN-A|RUSHA RUSHB|CENT CENTA|BIO BIO-B|MKC MKC-V|WLY WLYB|GEF GEF-B|CRD-A CRD-B|TAP TAP-A|UHAL UHAL-B|LGF-A LGF-B|ZG Z|BELFA BELFB|AGM AGM-A|BH BH-A|KELYA KELYB|SENEA SENEB|BATRA BATRK|QRTEA QRTEB|DGICA DGICB|WSO WSO-B|STZ STZ-B|DISCA DISCK|VIAC VIACA|PARA PARAA|LSXMA LSXMK|HUBB HUBA|CMCSA CMCSK|PBR PBR-A|BBD BBDO|EBR EBR-B|AKO-A AKO-B|CIG CIG-C|RDI RDIB|ARTNA ARTNB|GLIBA GLIBK|LLYVA LLYVK",
    "CA": "TECK-A.TO TECK-B.TO|RCI-A.TO RCI-B.TO|CTC.TO CTC-A.TO|BBD-A.TO BBD-B.TO|QBR-A.TO QBR-B.TO|TCL-A.TO TCL-B.TO|CCL-A.TO CCL-B.TO|ACO-X.TO ACO-Y.TO|CU.TO CU-X.TO|CSW-A.TO CSW-B.TO|DII-A.TO DII-B.TO|SJR-A.TO SJR-B.TO",
    "BR": "PETR3.SA PETR4.SA|ITUB3.SA ITUB4.SA|BBDC3.SA BBDC4.SA|ELET3.SA ELET6.SA|AXIA3.SA AXIA6.SA|CMIG3.SA CMIG4.SA|GGBR3.SA GGBR4.SA|GOAU3.SA GOAU4.SA|USIM3.SA USIM5.SA|ITSA3.SA ITSA4.SA|SANB3.SA SANB4.SA|CPLE3.SA CPLE6.SA|BRAP3.SA BRAP4.SA|TAEE3.SA TAEE4.SA|KLBN3.SA KLBN4.SA|ALUP3.SA ALUP4.SA|SAPR3.SA SAPR4.SA|BRKM3.SA BRKM5.SA|POMO3.SA POMO4.SA|LAME3.SA LAME4.SA|VALE3.SA VALE5.SA|BPAC3.SA BPAC5.SA|ISAE3.SA ISAE4.SA|UNIP3.SA UNIP6.SA|OIBR3.SA OIBR4.SA",
    "KR": "005930.KS 005935.KS|005380.KS 005385.KS|005380.KS 005387.KS|051910.KS 051915.KS|066570.KS 066575.KS|051900.KS 051905.KS|090430.KS 090435.KS|003550.KS 003555.KS|006400.KS 006405.KS|009150.KS 009155.KS|000810.KS 000815.KS|034730.KS 03473K.KS|000880.KS 000885.KS|071050.KS 071055.KS|005940.KS 005945.KS|006800.KS 006805.KS|097950.KS 097955.KS|001040.KS 001045.KS|003490.KS 003495.KS|096770.KS 096775.KS|010950.KS 010955.KS|078930.KS 078935.KS|002790.KS 002795.KS|000150.KS 000155.KS",
}
EURO = {"CH": 1, "DE": 1, "SE": .09, "DK": .134, "NO": .087, "FI": 1, "IT": 1, "ES": 1, "UK": .0118, "US": .9, "CA": .66, "BR": .17, "KR": .00065}
KONTROLLE = ("BR", "KR")
# Gleiche Firma unter zwei Paaren oder zwei Kürzeln: zählt als eine Firma.
GLEICH = {"005380.KS/005387.KS": "005380.KS/005385.KS", "AXIA3.SA/AXIA6.SA": "ELET3.SA/ELET6.SA", "PARA/PARAA": "VIAC/VIACA", "VENDA.OL/VENDB.OL": "SCHA.OL/SCHB.OL"}
BR_IN_US = ("PBR/PBR-A", "BBD/BBDO", "EBR/EBR-B", "CIG/CIG-C")
MONATE = pd.period_range("2011-01", "2026-11", freq="M")


# --- Laden ------------------------------------------------------------------------------------------------------------

def kurs(t: str) -> pd.DataFrame | None:
    p = ORT / f"g44_{t.replace('.', '_')}.csv"
    if not frisch(p, 1.5):
        import yfinance as yf

        d = pd.DataFrame()
        for warten in (0, 6, 45):
            time.sleep(warten)
            try:
                d = yf.Ticker(t).history(start="1990-01-01", auto_adjust=False)
            except Exception as e:  # noqa: BLE001
                print(f"{t}: {type(e).__name__} {str(e)[:80]}", flush=True)
                if "Rate" not in type(e).__name__ and warten == 6:
                    break
                continue
            if len(d) or warten == 6:
                break
        p.parent.mkdir(parents=True, exist_ok=True)
        if len(d):
            d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
            d = d[~d.index.duplicated(keep="last")]
            d = d[d.index < pd.Timestamp.now("UTC").tz_localize(None).normalize()]
            d = d[["Close", "Adj Close", "Volume", "Dividends", "Stock Splits"]]
        else:
            d = pd.DataFrame(columns=["Close", "Adj Close", "Volume", "Dividends", "Stock Splits"])
        d.rename_axis("Date").to_csv(p)
    d = pd.read_csv(p, parse_dates=["Date"], index_col="Date")
    d = d[(d["Close"] > 0) & (d["Adj Close"] > 0)]
    return d if len(d) else None


def paardaten(a: str, b: str, euro: float) -> pd.DataFrame | None:
    x, y = kurs(a), kurs(b)
    if x is None or y is None:
        return None
    i = x.index.intersection(y.index)
    if len(i) < 61:
        return None
    x, y = x.loc[i], y.loc[i]
    f = pd.DataFrame(index=i)
    f["q"] = np.log(x["Close"] / y["Close"])
    f["d"] = x["Adj Close"].pct_change() - y["Adj Close"].pct_change()
    f["dk"] = x["Close"].pct_change() - y["Close"].pct_change()
    f["ra"], f["rb"] = x["Adj Close"].pct_change(), y["Adj Close"].pct_change()
    f["ka"], f["kb"] = x["Close"].diff(), y["Close"].diff()
    f["ua"], f["ub"] = x["Close"] * x["Volume"].fillna(0) * euro, y["Close"] * y["Volume"].fillna(0) * euro
    f["ya"], f["yb"] = x["Dividends"].fillna(0) / x["Close"].shift(), y["Dividends"].fillna(0) / y["Close"].shift()
    f["sa"], f["sb"] = x["Stock Splits"].fillna(0), y["Stock Splits"].fillna(0)
    f["m"] = i.to_period("M")
    return f


# --- Regel ------------------------------------------------------------------------------------------------------------

def putzen(q: np.ndarray, art: str = "regel") -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """gültig (Signal erlaubt), zählt (Mehrertrag erlaubt), bruch (Fenster neu)."""
    n = len(q)
    gut, zaehlt, bruch = np.ones(n, bool), np.ones(n, bool), np.zeros(n, bool)
    if art == "nichts":
        return gut, zaehlt, bruch
    if art == "ohne_zukunft":  # nur, was man abends wusste: nach jedem Sprung über 8 % fünf Tage kein Signal, jeder Ertrag zählt
        for i in np.flatnonzero(np.abs(np.diff(q)) > .08) + 1:
            gut[i:i + 6] = False
        return gut, zaehlt, bruch
    i = 1
    while i < n:
        s, alt = q[i] - q[i - 1], q[i - 1]
        if abs(s) > .08:
            danach = q[i + 1:i + 6]
            if len(danach) and abs(np.median(danach) - alt) < .3 * abs(s):
                j = i
                while j < n and abs(q[j] - alt) >= .3 * abs(s):
                    gut[j] = zaehlt[j] = False
                    j += 1
                if j < n:
                    zaehlt[j] = False  # Rückkehrtag: Rendite gegen den falschen Vortag
                i = j + 1
                continue
            if abs(s) > .25:
                bruch[i], zaehlt[i] = True, False
        i += 1
    return gut, zaehlt, bruch


def rechne(f: pd.DataFrame, bp: float, schwelle: float = .02, fenster: int = 250, mindest: int | None = None, verzug: int = 1, umsatz: float = 1e6,
           putz: str = "regel", ertrag: str = "d", bruch_halb: bool = True, liq: str = "min_median", nur_umsatztage: bool = False, bestellung: bool = False, frisch_: bool = False, bewegt: bool = False, wie_lab: str = "") -> pd.DataFrame:
    """Ein Paar, täglich: Mehrertrag brutto, Kosten, Wechsel, Stand am Vortag, handelbar."""
    q = f["q"].to_numpy()
    gut, zaehlt, bruch = putzen(q, putz)
    teil = np.cumsum(bruch)
    nutz = gut & ((f["ua"].to_numpy() > 0) & (f["ub"].to_numpy() > 0) if nur_umsatztage else True)
    qs = pd.Series(q, f.index)[nutz]
    normal = qs.groupby(teil[nutz]).transform(lambda s: s.rolling(fenster, min_periods=mindest or fenster).median().shift(1))
    ab = (qs - normal).reindex(f.index).to_numpy()
    if "zeilen" in wie_lab:  # Abgleich: Fenster = 250 Zeilen, Fehlertage darin leer, statt 250 gültige Tage
        ql = pd.Series(np.where(gut, q, np.nan), f.index)
        nl = ql.groupby(teil).transform(lambda s: s.shift(1).rolling(fenster, min_periods=int(.9 * fenster)).median())
        ab = (ql - nl).where(ql.groupby(teil).cumcount() >= fenster).to_numpy()
    ziel = np.where(ab > schwelle, 0.0, np.where(ab < -schwelle, 1.0, np.nan))  # Anteil A
    ziel[~nutz] = np.nan

    # Handelbar je Monat: 60 gemeinsame Tage davor
    um = f[["ua", "ub"]]
    med = um.rolling(60).median().min(axis=1) if liq == "min_median" else um.min(axis=1).rolling(60).median()
    med = med.shift(1)
    alt = pd.Series(f.index, f.index).shift(60)
    med[(pd.Series(f.index, f.index) - alt).dt.days > 130] = np.nan  # Lücke im Datensatz: 60 Tage sind nicht mehr "davor"
    erster = ~f["m"].duplicated()
    hm = pd.Series(med[erster].to_numpy(), f["m"][erster])
    stufe = f["m"].map(hm).to_numpy(float)
    h = stufe >= umsatz
    if "reif" in wie_lab:  # Abgleich: handelbar erst, wenn vor Monatsbeginn schon ein Signal möglich war
        reif = pd.Series(np.isfinite(pd.Series(ab).ffill().to_numpy()), f.index).shift(1, fill_value=False)
        h = h & f["m"].map(pd.Series(reif[erster].to_numpy(), f["m"][erster])).to_numpy(bool)

    u = (um.min(axis=1) > 0).to_numpy(copy=True)
    if bewegt:  # beide Schlusskurse haben sich an beiden Tagen bewegt, also kein stehengebliebener Kurs
        u &= ((f["ka"] != 0) & (f["kb"] != 0)).to_numpy()
    if frisch_:  # beide Aktien an beiden Tagen wirklich gehandelt: mindestens 30 % des üblichen Umsatzes und 300.000 Euro
        ueblich = um.rolling(60).median().shift(1)
        u &= ((um >= .3 * ueblich) & (um >= 3e5)).all(axis=1).to_numpy()
    n = len(f)
    auftrag = np.full(n, np.nan)
    if verzug == 0:
        geht = u & gut & h
        auftrag[geht] = ziel[geht]
    else:
        geht = np.zeros(n, bool)
        geht[verzug:] = u[verzug:] & u[:-verzug] & (gut[verzug:] | ("fehlertag" in wie_lab)) & h[verzug:]
        z = np.full(n, np.nan)
        z[verzug:] = ziel[:-verzug]
        if bestellung:  # Lesart: ein Signal bleibt stehen, bis es ausgeführt werden kann
            z = pd.Series(z).ffill(limit=10).to_numpy()
            geht[verzug:] = u[verzug:] & gut[verzug:] & h[verzug:]
        auftrag[geht] = z[geht]
    # Zurück auf halb: nicht handelbar, letzter Tag vor einem nicht handelbaren Monat, Bruch
    naechster = np.append(h[1:], h[-1])
    auftrag[~h if "ende" in wie_lab else ~h | ~naechster] = .5
    if "start" in wie_lab:  # Abgleich: Signal zählt erst, wenn schon der Signaltag im handelbaren Monat liegt
        auftrag[h & ~np.append(False, h[:-1])] = np.nan
    if bruch_halb:
        auftrag[np.flatnonzero(bruch)] = .5
    auftrag[0] = .5
    stand = pd.Series(auftrag).ffill().to_numpy()
    vor = np.append(.5, stand[:-1])
    weg = np.abs(stand - vor) * 2
    if bruch_halb:
        weg[bruch] = 0
    if "ende" in wie_lab:  # Rückweg zahlt der letzte handelbare Tag
        raus = np.flatnonzero(~h & (weg > 0))
        weg[raus - 1] += weg[raus]
        weg[raus] = 0
    roh = np.nan_to_num(f[ertrag].to_numpy())
    r = np.where(zaehlt, roh, 0.0)
    return pd.DataFrame({"m": f["m"].to_numpy(), "h": h, "e": np.where(h, (vor - .5) * r, 0), "k": weg * bp * 1e-4, "wechsel": weg > 0, "voll": weg > 1.5, "vor": vor, "stand": stand,
                         "r": np.where(h, r, 0), "ab": ab, "stufe": stufe, "bruch": bruch, "fehler": ~gut, "verpasst": np.where(h & ~zaehlt, (vor - .5) * roh, 0), "bereit": np.isfinite(ab)}, f.index)


# --- Zusammenfassen ----------------------------------------------------------------------------------------------------

def nw(x: pd.Series, lags: int = 6) -> float:
    x = pd.Series(x).dropna()
    n, e = len(x), x - x.mean()
    if n < 24 or e.abs().sum() == 0:
        return float("nan")
    lrv = (e**2).sum() / n
    for k in range(1, lags + 1):
        lrv += 2 * (1 - k / (lags + 1)) * (e * e.shift(k)).sum() / n
    return float(x.mean() / (lrv / n) ** .5)


def monatlich(t: pd.DataFrame, spalte: str = "netto") -> pd.Series:
    t = t[t["h"]]
    w = t["e"] - (t["k"] if spalte == "netto" else 0)
    return w.groupby(t["m"]).sum()


def firmen(tafel: dict[str, pd.Series]) -> pd.DataFrame:
    """Paare -> Firmen (Mittel je Firma), Zeilen Monate."""
    x = pd.DataFrame(tafel)
    if x.empty:
        return x
    return x.T.groupby([GLEICH.get(c, c) for c in x.columns]).mean().T.sort_index()


def ergebnis(p: pd.DataFrame, von: str = "2011-01", bis: str = "2026-11") -> dict:
    p = p.loc[pd.Period(von):pd.Period(bis)].dropna(axis=1, how="all") if len(p) else p
    if p.empty:
        return {"jahr": None, "t": None, "monate": 0, "firmen": 0}
    s = p.mean(axis=1).dropna()
    return {"jahr": s.mean() * 12, "t": nw(s), "monate": len(s), "firmen": p.shape[1], "firmen_mittel": float(p.notna().sum(axis=1).mean()), "anteil_monate_plus": float((s > 0).mean())}


def beide(tage: dict[str, pd.DataFrame], land: dict[str, str], spalte: str = "netto", wahl=None) -> dict:
    out = {}
    for name, drin in (("haupt", lambda l: l not in KONTROLLE), ("kontrolle", lambda l: l in KONTROLLE)):
        t = {p: monatlich(x, spalte) for p, x in tage.items() if drin(land[p]) and (wahl is None or wahl(p))}
        out[name] = ergebnis(firmen({p: s for p, s in t.items() if len(s)}))
    return out


def rechnen() -> dict:
    daten, land, fehlt = {}, {}, []
    for l, zeile in LISTE.items():
        for paar in zeile.split("|"):
            a, b = paar.split()
            f = paardaten(a, b, EURO[l])
            if f is None:
                fehlt.append(f"{a}/{b}")
            else:
                daten[f"{a}/{b}"], land[f"{a}/{b}"] = f, l
        print(l, "geladen", flush=True)
    kosten = {p: 20 if land[p] in KONTROLLE else 10 for p in daten}
    haupt = [p for p in daten if land[p] not in KONTROLLE]
    kontr = [p for p in daten if land[p] in KONTROLLE]

    def alle(**k) -> dict[str, pd.DataFrame]:
        return {p: rechne(f, kosten[p], **k) for p, f in daten.items()}

    basis = alle()
    out: dict = {"von": "2011-01", "bis": "2026-11", "fehlt": fehlt, "paare_geladen": len(daten)}
    netto, brutto = beide(basis, land), beide(basis, land, "brutto")
    out["hauptzahlen"] = {"netto": netto, "brutto": brutto}
    ja = [netto[g]["jahr"] > 0 and netto[g]["t"] >= 2 for g in ("haupt", "kontrolle")]
    out["urteil"] = ["kippt", "teils", "haelt"][sum(ja)]
    out["ja"] = ja
    tafel_n = {g: firmen({p: monatlich(basis[p]) for p in ps if basis[p]["h"].any()}) for g, ps in (("haupt", haupt), ("kontrolle", kontr))}
    tafel_b = {g: firmen({p: monatlich(basis[p], "brutto") for p in ps if basis[p]["h"].any()}) for g, ps in (("haupt", haupt), ("kontrolle", kontr))}

    def teil(name: str, fn) -> None:
        try:
            out[name] = fn()
        except Exception:  # noqa: BLE001
            out[name] = traceback.format_exc()[-900:]
        print(name, "fertig", flush=True)

    fenster = lambda t: t.loc[MONATE[0]:MONATE[-1]]

    # Je Land, je Jahr, Hälften, davor
    teil("je_land", lambda: {l: {"netto": ergebnis(firmen({p: monatlich(basis[p]) for p in daten if land[p] == l and basis[p]["h"].any()})),
                                 "brutto_jahr": ergebnis(firmen({p: monatlich(basis[p], "brutto") for p in daten if land[p] == l and basis[p]["h"].any()}))["jahr"]} for l in LISTE})
    teil("je_jahr", lambda: {g: {str(j): [float(s.mean() * 12), int(len(s)), float(n)] for j, s, n in ((j, s, fenster(t).notna().sum(axis=1)[s.index].mean()) for j, s in fenster(t).mean(axis=1).groupby(fenster(t).index.year))} for g, t in tafel_n.items()})
    teil("haelften", lambda: {g: {"2011-2018": ergebnis(t, "2011-01", "2018-12"), "2019-2026": ergebnis(t, "2019-01", "2026-11"), "vor_2011": ergebnis(t, "1990-01", "2010-12")} for g, t in tafel_n.items()})

    # Ausreißer: Firmen-Monate
    def ausreisser() -> dict:
        r = {}
        for g, t in tafel_n.items():
            t = fenster(t)
            s = t.stack().dropna().sort_values()
            for name, weg in (("ohne_10_beste", s.index[-10:]), ("ohne_10_schlechteste", s.index[:10]), ("ohne_beide", s.index[:10].append(s.index[-10:])), ("ohne_50_beste", s.index[-50:])):
                x = t.copy()
                for m, c in weg:
                    x.loc[m, c] = np.nan
                r[f"{g}_{name}"] = ergebnis(x)
            r[f"{g}_beste10"] = [[str(m), c, float(v)] for (m, c), v in s[-10:].items()]
            r[f"{g}_schlechteste10"] = [[str(m), c, float(v)] for (m, c), v in s[:10].items()]
            r[f"{g}_firmenmonate"] = int(len(s))
            r[f"{g}_gestutzt_1_99"] = ergebnis(t.clip(s.quantile(.01), s.quantile(.99)))
        return r
    teil("ausreisser", ausreisser)

    # Ausreißer: einzelne Firmen-Tage
    def tage_aus() -> dict:
        r = {}
        for g, ps in (("haupt", haupt), ("kontrolle", kontr)):
            e = pd.concat({p: basis[p].loc[(basis[p]["h"]) & (basis[p]["m"] >= MONATE[0]) & (basis[p]["m"] <= MONATE[-1]), "e"] for p in ps if basis[p]["h"].any()})
            s = e.sort_values()
            r[g] = {"tage": int((e != 0).sum()), "summe": float(e.sum()), "beste50_summe": float(s[-50:].sum()), "schlechteste50_summe": float(s[:50].sum()),
                    "beste": [[p, str(d.date()), float(v)] for (p, d), v in s[-15:].items()], "schlechteste": [[p, str(d.date()), float(v)] for (p, d), v in s[:15].items()]}
        for grenze in (.03, .05):
            k = {}
            for p, t in basis.items():
                k[p] = t.assign(e=(t["vor"] - .5) * t["r"].clip(-grenze, grenze))
            r[f"tagesabstand_gekappt_{grenze}"] = beide(k, land)
        return r
    teil("ausreisser_tage", tage_aus)

    # Einzelne Firmen und Länder
    def einzelne() -> dict:
        r = {}
        for g, t in tafel_n.items():
            t = fenster(t).dropna(axis=1, how="all")
            beitrag = (t.div(t.notna().sum(axis=1), axis=0)).sum().sort_values(ascending=False) / t.notna().any(axis=1).sum() * 12
            r[g] = {"beitrag_top10": [[p, float(v)] for p, v in beitrag[:10].items()], "beitrag_unten10": [[p, float(v)] for p, v in beitrag[-10:].items()],
                    **{f"ohne_top_{k}": ergebnis(t.drop(columns=beitrag.index[:k])) for k in (1, 3, 5, 10)}, "ohne_unterste_10": ergebnis(t.drop(columns=beitrag.index[-10:]))}
            mittel = t.mean()[t.notna().sum() >= 24] * 12
            r[g]["firmen_ab_24_monaten"] = {"zahl": int(len(mittel)), "median": float(mittel.median()), "anteil_plus": float((mittel > 0).mean()), "mittel": float(mittel.mean()), "t_quer": float(mittel.mean() / mittel.std() * len(mittel)**.5)}
        for l in LISTE:
            if l not in KONTROLLE:
                r[f"haupt_ohne_{l}"] = ergebnis(firmen({p: monatlich(basis[p]) for p in haupt if land[p] != l and basis[p]["h"].any()}))
        r["haupt_ohne_brasilianische_adr"] = ergebnis(firmen({p: monatlich(basis[p]) for p in haupt if p not in BR_IN_US and basis[p]["h"].any()}))
        r["nur_brasilianische_adr"] = ergebnis(firmen({p: monatlich(basis[p]) for p in BR_IN_US if p in basis and basis[p]["h"].any()}))
        return r
    teil("einzelne", einzelne)

    # Verzug, Regelvarianten, Lesarten
    varianten: dict = {}
    for name, k in {"verzug_0": {"verzug": 0}, "verzug_2": {"verzug": 2}, "verzug_3": {"verzug": 3}, "verzug_5": {"verzug": 5}, "verzug_10": {"verzug": 10}, "nur_kurse": {"ertrag": "dk"}, "nur_kurse_verzug_2": {"ertrag": "dk", "verzug": 2},
                    "schwelle_1": {"schwelle": .01}, "schwelle_3": {"schwelle": .03}, "schwelle_5": {"schwelle": .05}, "fenster_125": {"fenster": 125}, "fenster_500": {"fenster": 500}, "umsatz_10mio": {"umsatz": 1e7}, "umsatz_3mio": {"umsatz": 3e6}, "umsatz_5mio": {"umsatz": 5e6},
                    "wirklich_gehandelt": {"frisch_": True}, "wirklich_gehandelt_verzug_2": {"frisch_": True, "verzug": 2}, "beide_kurse_bewegt": {"bewegt": True}, "beide_kurse_bewegt_10mio": {"bewegt": True, "umsatz": 1e7},
                    "abgleich_nur_start": {"wie_lab": "start"}, "abgleich_nur_ende": {"wie_lab": "ende"}, "abgleich_nur_reif": {"wie_lab": "reif"}, "abgleich_alles": {"wie_lab": "start ende reif", "bruch_halb": False},
                    "lesart_putzen_ohne_zukunft": {"putz": "ohne_zukunft"}, "lesart_nichts_geputzt": {"putz": "nichts"}, "lesart_bruch_stand_bleibt": {"bruch_halb": False}, "lesart_fenster_ab_60_tagen": {"mindest": 60},
                    "lesart_median_des_kleineren": {"liq": "median_min"}, "lesart_nur_umsatztage_im_fenster": {"nur_umsatztage": True}, "lesart_auftrag_bleibt_stehen": {"bestellung": True}}.items():
        def eine(k=k) -> dict:
            t = alle(**k)
            n, b = beide(t, land), beide(t, land, "brutto")
            return {g: [n[g]["jahr"], n[g]["t"], b[g]["jahr"], b[g]["t"], n[g]["firmen"]] for g in n}
        try:
            varianten[name] = eine()
        except Exception:  # noqa: BLE001
            varianten[name] = traceback.format_exc()[-500:]
        print(name, flush=True)
    out["varianten_netto_t_brutto_t_firmen"] = varianten

    def lesarten() -> dict:
        r = {}
        bereit = {p: t.assign(h=t["h"] & (t.groupby("m")["bereit"].transform("any"))) for p, t in basis.items()}
        r["nur_paare_mit_vollem_fenster"] = beide(bereit, land)
        ohne = {p: t.assign(k=np.where(t["voll"] | (t["stand"] != .5), t["k"], 0)) for p, t in basis.items()}
        r["rueckweg_auf_halb_kostenlos"] = beide(ohne, land)
        for g, ps in (("haupt", haupt), ("kontrolle", kontr)):
            x = pd.DataFrame({p: monatlich(basis[p]) for p in ps if basis[p]["h"].any()})
            r[f"{g}_paare_einzeln_gezaehlt"] = ergebnis(x)
            tag = pd.DataFrame({p: (basis[p]["e"] - basis[p]["k"])[basis[p]["h"]] for p in ps if basis[p]["h"].any()}).mean(axis=1)
            r[f"{g}_taeglich_gemittelt"] = ergebnis(tag.groupby(tag.index.to_period("M")).sum().to_frame("x"))
            z = {}
            for p in ps:
                t, f = basis[p], daten[p]
                if not t["h"].any():
                    continue
                gut = t["r"].to_numpy() != 0
                bench = np.where(gut, (f["ra"] + f["rb"]).fillna(0) / 2, 0)
                ich = pd.Series((1 + bench + t["e"]) * (1 - t["k"]), t.index)[t["h"]]
                z[p] = ich.groupby(t["m"][t["h"]]).prod() - pd.Series(1 + bench, t.index)[t["h"]].groupby(t["m"][t["h"]]).prod()
            r[f"{g}_aufgezinst"] = ergebnis(firmen(z))
        return r
    teil("lesarten", lesarten)

    def abgleich() -> dict:
        t = alle(wie_lab="start ende reif fehlertag zeilen", bruch_halb=False)
        r = {g: ergebnis(pd.DataFrame({p: monatlich(t[p]) for p in ps if t[p]["h"].any()})) for g, ps in (("haupt", haupt), ("kontrolle", kontr))}
        r["je_paar"] = {p: [int(len(s)), float(s.mean() * 12)] for p, s in ((p, monatlich(x).loc[MONATE[0]:MONATE[-1]]) for p, x in t.items()) if len(s)}
        return r
    teil("abgleich", abgleich)

    def je_wechsel() -> dict:
        """Mehrertrag je Wechsel vor Kosten bis zum nächsten Wechsel, einmal nur solange das Paar handelbar ist, einmal bis zum nächsten Wechsel auch durch nicht handelbare Zeiten."""
        t = alle(wie_lab="start ende reif fehlertag zeilen", bruch_halb=False)
        r = {}
        for g, ps in (("haupt", haupt), ("kontrolle", kontr)):
            echt, durch, tage_e, tage_d, betroffen = [], [], [], [], 0
            for p in ps:
                x, f = t[p], daten[p]
                if (x["h"] & (x["m"] >= MONATE[0]) & (x["m"] <= MONATE[-1])).sum() == 0 or monatlich(x).loc[MONATE[0]:MONATE[-1]].size < 12:
                    continue
                st, h = x["stand"].to_numpy(), x["h"].to_numpy()
                roh = np.where(putzen(f["q"].to_numpy())[1], np.nan_to_num(f["d"].to_numpy()), 0)
                s = [i for i in range(1, len(st)) if abs(st[i] - st[i - 1]) > .4 and h[i]]
                for k, i in enumerate(s):
                    if x.index[i] < pd.Timestamp("2011-01-01"):
                        continue
                    z = s[k + 1] if k + 1 < len(s) else len(st) - 1
                    raus = next((j for j in range(i + 1, z + 1) if not h[j]), None)
                    ende = z if raus is None else raus - 1
                    betroffen += raus is not None
                    echt.append((st[i] - .5) * roh[i + 1:ende + 1].sum())
                    durch.append((st[i] - .5) * roh[i + 1:z + 1].sum())
                    tage_e.append((x.index[ende] - x.index[i]).days)
                    tage_d.append((x.index[z] - x.index[i]).days)
            e, d = np.array(echt), np.array(durch)
            r[g] = {"wechsel": len(e), "davon_mit_unhandelbarer_zeit": int(betroffen), "nur_handelbar": {"besser": int((e > 0).sum()), "mittel": float(e.mean()), "median": float(np.median(e)), "tage": float(np.median(tage_e)), "schlechtester": float(e.min())},
                    "durchgezaehlt": {"besser": int((d > 0).sum()), "mittel": float(d.mean()), "median": float(np.median(d)), "tage": float(np.median(tage_d)), "schlechtester": float(d.min())}}
        return r
    teil("je_wechsel", je_wechsel)

    def kosten_hoeher() -> dict:
        sp = out["spanne"]
        r = {f"{bp}_bp": beide({p: x.assign(k=x["k"] * bp / kosten[p]) for p, x in basis.items()}, land) for bp in (20, 30, 40)}
        r["10_bp_plus_geschaetzte_spanne"] = beide({p: x.assign(k=x["k"] * (kosten[p] + (sp["haupt"]["je_paar"] | sp["kontrolle"]["je_paar"]).get(p, 0)) / kosten[p]) for p, x in basis.items()}, land)
        return r

    def kurse_je_paar() -> dict:
        t = alle(ertrag="dk")
        return {p: float(monatlich(x).loc[MONATE[0]:MONATE[-1]].mean() * 12) for p, x in t.items() if len(monatlich(x).loc[MONATE[0]:MONATE[-1]]) >= 12}
    teil("nur_kurse_je_paar", kurse_je_paar)

    def spanne() -> dict:
        """Grobe Schätzung der halben Geld-Brief-Spanne je Aktie nach Roll: aus dem Hin und Her des Verhältnisses von Tag zu Tag."""
        r = {}
        for g, ps in (("haupt", haupt), ("kontrolle", kontr)):
            z = {}
            for p in ps:
                t, f = basis[p], daten[p]
                dq = f["q"].diff().where(t["h"] & (t["m"] >= MONATE[0]) & ~t["fehler"] & ~t["bruch"] & (f["q"].diff().abs() < .05))
                if dq.notna().sum() > 250:
                    z[p] = (max(0.0, -float(dq.cov(dq.shift()))) / 2)**.5 * 1e4
            v = pd.Series(z)
            r[g] = {"median_bp": float(v.median()), "oberes_viertel_bp": float(v.quantile(.75)), "je_paar": {p: round(x, 1) for p, x in v.sort_values().items()}}
        return r
    teil("spanne", spanne)
    teil("kosten_hoeher", kosten_hoeher)

    def liquide() -> dict:
        t = alle(umsatz=1e7)
        x = firmen({p: monatlich(t[p]) for p in haupt if t[p]["h"].any()})
        return {"2011-2018": ergebnis(x, "2011-01", "2018-12"), "2019-2026": ergebnis(x, "2019-01", "2026-11"), "vor_2011": ergebnis(x, "1990-01", "2010-12")}
    teil("haupt_ab_10_mio_haelften", liquide)

    # Woher kommt der Ertrag: Alter seit dem Wechsel, Umsatzklasse, Größe der Lücke, Kurse gegen Dividenden
    def herkunft() -> dict:
        r = {}
        kurse = alle(ertrag="dk")
        for g, ps in (("haupt", haupt), ("kontrolle", kontr)):
            teile = []
            for p in ps:
                t = basis[p]
                idx = pd.Series(np.arange(len(t)), t.index)
                seit = (idx - idx.where(t["wechsel"]).shift().ffill())
                tr = t["ab"].shift(1).abs().where(t["wechsel"]).ffill().shift()
                teile.append(pd.DataFrame({"p": p, "e": t["e"], "k": t["k"], "alter": seit, "luecke": tr, "stufe": t["stufe"], "div": t["e"] - kurse[p]["e"], "drin": t["vor"] != .5})[t["h"] & (t["m"] >= MONATE[0]) & (t["m"] <= MONATE[-1])])
            x = pd.concat(teile)
            x["bp"] = x["e"] * 1e4
            a = x[x["drin"]]
            r[g] = {"je_tag_bp_nach_alter": {str(k): [float(v["bp"].mean()), int(len(v)), float(v["e"].sum())] for k, v in a.groupby(pd.cut(a["alter"], [0, 1, 2, 5, 10, 20, 60, 120, 250, 1e5]), observed=True)},
                    "je_tag_bp_nach_luecke": {str(k): [float(v["bp"].mean()), int(len(v)), float(v["e"].sum())] for k, v in a.groupby(pd.cut(a["luecke"], [0, .025, .03, .04, .06, .1, 9]), observed=True)},
                    "je_tag_bp_nach_umsatz_mio": {str(k): [float(v["bp"].mean()), int(len(v)), float(v["e"].sum())] for k, v in a.groupby(pd.cut(a["stufe"] / 1e6, [1, 2, 3, 5, 10, 30, 1e6]), observed=True)},
                    "summe_ertrag": float(x["e"].sum()), "summe_dividendenteil": float(x["div"].sum()), "summe_kosten": float(x["k"].sum()), "anteil_tage_in_einer_klasse": float(x["drin"].mean())}
            dv = x.groupby("p")["div"].sum().sort_values()
            r[g]["dividendenteil_unten"] = [[p, float(v)] for p, v in dv[:6].items()]
            r[g]["dividendenteil_oben"] = [[p, float(v)] for p, v in dv[-10:].items()]
        return r
    teil("herkunft", herkunft)

    # Datenprüfung: Dividenden und Splits nur bei einer Klasse, Brüche, Fehlertage, Gleichlauf
    def datenpruefung() -> dict:
        einseitig, jahre_weg, splits, bruch, bonus = [], {}, [], [], []
        fehlertage = {"haupt": [0, 0.0], "kontrolle": [0, 0.0]}
        for p, f in daten.items():
            t = basis[p]
            imf = t["h"] & (t["m"] >= MONATE[0]) & (t["m"] <= MONATE[-1])
            if not imf.any():
                continue
            j = f.groupby(f.index.year)[["ya", "yb"]].sum()
            aktiv = set(f.index[imf].year)
            for jahr, z in j.iterrows():
                if jahr not in aktiv:
                    continue
                hoch, tief = max(z), min(z)
                if (tief == 0 and hoch > .003) or (tief > 0 and hoch / tief > 3 and hoch - tief > .01):
                    einseitig.append([p, int(jahr), float(z["ya"]), float(z["yb"]), float(t.loc[imf & (f.index.year == jahr), "e"].sum())])
                    jahre_weg.setdefault(p, set()).add(int(jahr))
            for d in f.index[imf & ((f["sa"] > 0) != (f["sb"] > 0))]:
                splits.append([p, str(d.date()), float(f.at[d, "sa"]), float(f.at[d, "sb"]), float(f["q"].diff()[d])])
            for d in f.index[imf & t["bruch"]]:
                bruch.append([p, str(d.date()), float(f["q"].diff()[d]), float(t.at[d, "verpasst"])])
            g = "kontrolle" if land[p] in KONTROLLE else "haupt"
            fehlertage[g][0] += int((imf & t["fehler"]).sum())
            fehlertage[g][1] += float(t.loc[imf & ~t["bruch"], "verpasst"].sum())
            sprung = (f["d"] - f["dk"]).abs()
            for d in f.index[imf & (sprung > .04)]:
                bonus.append([p, str(d.date()), float(f.at[d, "ya"]), float(f.at[d, "yb"]), float(f.at[d, "dk"]), float(f.at[d, "d"]), float(t.at[d, "e"])])
        ohne = {p: t[~pd.Series(t.index.year, t.index).isin(jahre_weg.get(p, set()))] for p, t in basis.items()}
        eigen = {p: f.assign(d=(f["dk"] + f["ya"] - f["yb"])) for p, f in daten.items()}
        gleich = {p: float(f.loc["2011":, ["ra", "rb"]].corr().iloc[0, 1]) for p, f in daten.items() if len(f.loc["2011":]) > 60}
        return {"einseitige_dividendenjahre": len(einseitig), "liste": sorted(einseitig, key=lambda z: -abs(z[4]))[:60], "ohne_diese_paarjahre": beide(ohne, land), "dividenden_selbst_addiert": beide({p: rechne(f, kosten[p]) for p, f in eigen.items()}, land),
                "einseitige_splits": splits[:60], "brueche": bruch, "brueche_verpasst_haupt": float(sum(z[3] for z in bruch if land[z[0]] not in KONTROLLE)), "brueche_verpasst_kontrolle": float(sum(z[3] for z in bruch if land[z[0]] in KONTROLLE)), "fehlertage_zahl_und_verpasst": fehlertage,
                "grosse_dividendentage": sorted(bonus, key=lambda z: -abs(z[6]))[:40], "niedriger_gleichlauf": sorted([[p, v] for p, v in gleich.items() if v < .5], key=lambda z: z[1])}
    teil("datenpruefung", datenpruefung)

    # Zufall: Stand je Paar um mindestens 60 Tage verschoben, 500 Ziehungen
    def zufall(zuege: int = 500) -> dict:
        rng, r = np.random.default_rng(4444), {}
        for g, ps in (("haupt", haupt), ("kontrolle", kontr)):
            bau = {}
            for p in ps:
                t = basis[p]
                t = t[t["h"] & (t["m"] >= MONATE[0]) & (t["m"] <= MONATE[-1])]
                if len(t) >= 130:
                    m = pd.PeriodIndex(t["m"]).asi8 - MONATE.asi8[0]
                    bau[p] = (t["vor"].to_numpy() - .5, t["r"].to_numpy(), t["k"].to_numpy(), m, np.bincount(m, minlength=len(MONATE)) > 0)
            gruppen: dict = {}
            for p in bau:
                gruppen.setdefault(GLEICH.get(p, p), []).append(p)

            def einmal(wurf) -> tuple[pd.Series, pd.Series]:
                sb = np.full((len(gruppen), len(MONATE)), np.nan)
                sn = sb.copy()
                for i, (_, teile) in enumerate(gruppen.items()):
                    mb, mn = [], []
                    for p in teile:
                        w, d, k, m, da = bau[p]
                        s = wurf(len(w))
                        e = np.roll(w, s) * d
                        b, c = np.bincount(m, e, len(MONATE)), np.bincount(m, np.roll(k, s), len(MONATE))
                        mb.append(np.where(da, b, np.nan))
                        mn.append(np.where(da, b - c, np.nan))
                    sb[i], sn[i] = (mb[0], mn[0]) if len(mb) == 1 else (pd.DataFrame(mb).mean().to_numpy(), pd.DataFrame(mn).mean().to_numpy())
                return pd.Series(np.nanmean(sb, axis=0)), pd.Series(np.nanmean(sn, axis=0))

            eb, en = einmal(lambda n: 0)
            z = [einmal(lambda n: int(rng.integers(60, n - 59))) for _ in range(zuege)]
            jb, jn, tn = np.array([b.mean() * 12 for b, _ in z]), np.array([n.mean() * 12 for _, n in z]), np.array([nw(n) for _, n in z])
            r[g] = {"paare": len(bau), "echt_brutto": float(eb.mean() * 12), "echt_netto": float(en.mean() * 12), "echt_t_netto": nw(en), "zufall_brutto_mittel": float(jb.mean()), "zufall_brutto_streuung": float(jb.std(ddof=1)), "zufall_brutto_max": float(jb.max()),
                    "zufall_netto_mittel": float(jn.mean()), "zufall_netto_max": float(jn.max()), "zufall_t_max": float(tn.max()), "anteil_zufall_besser": float((jn >= en.mean() * 12).mean()), "abstand_in_streuungen": float((eb.mean() * 12 - jb.mean()) / jb.std(ddof=1)), "ziehungen": zuege}
        return r
    teil("zufall", zufall)

    # Kosten, bei denen nichts bleibt, und Zahl der Wechsel
    def kosten_null() -> dict:
        r = {}
        for g, bp in (("haupt", 10), ("kontrolle", 20)):
            b, n = brutto[g]["jahr"], netto[g]["jahr"]
            t = [basis[p][basis[p]["h"] & (basis[p]["m"] >= MONATE[0]) & (basis[p]["m"] <= MONATE[-1])] for p in (haupt if g == "haupt" else kontr)]
            r[g] = {"bp_je_handel": bp, "bp_bis_null": bp * b / (b - n), "wechsel": int(sum(x["wechsel"].sum() for x in t)), "volle_wechsel": int(sum(x["voll"].sum() for x in t)), "paarjahre": sum(len(x) for x in t) / 252}
        return r
    teil("kosten_null", kosten_null)

    # Je Paar
    paare = []
    for p, t in basis.items():
        im = t[t["h"] & (t["m"] >= MONATE[0]) & (t["m"] <= MONATE[-1])]
        if not len(im):
            paare.append({"paar": p, "land": land[p], "monate": 0, "ab": str(t.index[0].date()), "bis": str(t.index[-1].date())})
            continue
        n, b = monatlich(im), monatlich(im, "brutto")
        paare.append({"paar": p, "land": land[p], "monate": int(len(n)), "netto_jahr": float(n.mean() * 12), "brutto_jahr": float(b.mean() * 12), "wechsel": int(im["wechsel"].sum()), "volle": int(im["voll"].sum()), "t": nw(n), "ab": str(t.index[0].date()), "bis": str(t.index[-1].date()), "fehlertage": int(im["fehler"].sum()), "brueche": int(im["bruch"].sum())})
    out["je_paar"] = paare
    out["wechsel"] = {p: " ".join(f"{d:%y%m%d}{'A' if s == 1 else 'B' if s == 0 else 'h'}" for d, s in t.loc[t["wechsel"] & t["h"] & (t["m"] >= MONATE[0]) & (t["m"] <= MONATE[-1]), "stand"].items()) for p, t in basis.items() if t["h"].any()}
    out["monate_netto_bp10"] = {p: {"ab": str(s.index[0]), "x": [None if np.isnan(v) else int(round(v * 1e5)) for v in s.reindex(pd.period_range(s.index[0], s.index[-1], freq="M"))]} for p, s in ((p, monatlich(t).loc[MONATE[0]:MONATE[-1]]) for p, t in basis.items()) if len(s)}
    return out
