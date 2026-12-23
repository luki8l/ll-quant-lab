"""Nr. 44, Zwillingsaktien: Bei zwei Aktien derselben Firma immer die gerade billigere halten. Regeln in REGELN.md, Nr. 44."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from . import werkzeug as w

LISTE = """
CH: RO.SW ROG.SW|LISN.SW LISP.SW|SCHN.SW SCHP.SW|UHR.SW UHRN.SW
DE: VOW.DE VOW3.DE|BMW.DE BMW3.DE|HEN.DE HEN3.DE|SIX2.DE SIX3.DE|FPE.DE FPE3.DE|SRT.DE SRT3.DE|DRW8.DE DRW3.DE|RWE.DE RWE3.DE|KSB.DE KSB3.DE|MEO.DE MEO3.DE|CEC.DE CEC1.DE|BIO.DE BIO3.DE|EUK2.DE EUK3.DE
SE: ATCO-A.ST ATCO-B.ST|VOLV-A.ST VOLV-B.ST|ERIC-A.ST ERIC-B.ST|INVE-A.ST INVE-B.ST|SEB-A.ST SEB-C.ST|SHB-A.ST SHB-B.ST|ESSITY-A.ST ESSITY-B.ST|SCA-A.ST SCA-B.ST|EPI-A.ST EPI-B.ST|SKF-A.ST SKF-B.ST|ELUX-A.ST ELUX-B.ST|INDU-A.ST INDU-C.ST|HUSQ-A.ST HUSQ-B.ST|SSAB-A.ST SSAB-B.ST|STE-A.ST STE-R.ST|KINV-A.ST KINV-B.ST|TEL2-A.ST TEL2-B.ST|MTG-A.ST MTG-B.ST|HOLM-A.ST HOLM-B.ST|RATO-A.ST RATO-B.ST|SWEC-A.ST SWEC-B.ST|NCC-A.ST NCC-B.ST|CORE-A.ST CORE-B.ST|SAGA-A.ST SAGA-B.ST|HUFV-A.ST HUFV-C.ST|VPLAY-A.ST VPLAY-B.ST|SVOL-A.ST SVOL-B.ST|MIDW-A.ST MIDW-B.ST|SKIS-A.ST SKIS-B.ST|ORTI-A.ST ORTI-B.ST|EPRO-A.ST EPRO-B.ST|NMAN-A.ST NMAN-B.ST
DK: MAERSK-A.CO MAERSK-B.CO|CARL-A.CO CARL-B.CO|ROCK-A.CO ROCK-B.CO
NO: SCHA.OL SCHB.OL|VENDA.OL VENDB.OL|WWI.OL WWIB.OL|ODF.OL ODFB.OL
FI: STEAV.HE STERV.HE|METSA.HE METSB.HE|KESKOA.HE KESKOB.HE|ORNAV.HE ORNBV.HE|ALBAV.HE ALBBV.HE|RAIKV.HE RAIVV.HE|ILKKA1.HE ILKKA2.HE
IT: TIT.MI TITR.MI|DAN.MI DANR.MI|BZU.MI BZUR.MI|ISP.MI ISPR.MI|SPM.MI SPMR.MI
ES: GRF.MC GRF-P.MC
UK: SDR.L SDRC.L|YNGA.L YNGN.L|RDSA.L RDSB.L
US: GOOG GOOGL|BRK-A BRK-B|FOXA FOX|NWSA NWS|LEN LEN-B|HEI HEI-A|BF-A BF-B|UAA UA|LBRDA LBRDK|LBTYA LBTYK|FWONA FWONK|LILA LILAK|MOG-A MOG-B|HVT HVT-A|GTN GTN-A|CWEN CWEN-A|RUSHA RUSHB|CENT CENTA|BIO BIO-B|MKC MKC-V|WLY WLYB|GEF GEF-B|CRD-A CRD-B|TAP TAP-A|UHAL UHAL-B|LGF-A LGF-B|ZG Z|BELFA BELFB|AGM AGM-A|BH BH-A|KELYA KELYB|SENEA SENEB|BATRA BATRK|QRTEA QRTEB|DGICA DGICB|WSO WSO-B|STZ STZ-B|DISCA DISCK|VIAC VIACA|PARA PARAA|LSXMA LSXMK|HUBB HUBA|CMCSA CMCSK|PBR PBR-A|BBD BBDO|EBR EBR-B|AKO-A AKO-B|CIG CIG-C|RDI RDIB|ARTNA ARTNB|GLIBA GLIBK|LLYVA LLYVK
CA: TECK-A.TO TECK-B.TO|RCI-A.TO RCI-B.TO|CTC.TO CTC-A.TO|BBD-A.TO BBD-B.TO|QBR-A.TO QBR-B.TO|TCL-A.TO TCL-B.TO|CCL-A.TO CCL-B.TO|ACO-X.TO ACO-Y.TO|CU.TO CU-X.TO|CSW-A.TO CSW-B.TO|DII-A.TO DII-B.TO|SJR-A.TO SJR-B.TO
BR: PETR3.SA PETR4.SA|ITUB3.SA ITUB4.SA|BBDC3.SA BBDC4.SA|ELET3.SA ELET6.SA|AXIA3.SA AXIA6.SA|CMIG3.SA CMIG4.SA|GGBR3.SA GGBR4.SA|GOAU3.SA GOAU4.SA|USIM3.SA USIM5.SA|ITSA3.SA ITSA4.SA|SANB3.SA SANB4.SA|CPLE3.SA CPLE6.SA|BRAP3.SA BRAP4.SA|TAEE3.SA TAEE4.SA|KLBN3.SA KLBN4.SA|ALUP3.SA ALUP4.SA|SAPR3.SA SAPR4.SA|BRKM3.SA BRKM5.SA|POMO3.SA POMO4.SA|LAME3.SA LAME4.SA|VALE3.SA VALE5.SA|BPAC3.SA BPAC5.SA|ISAE3.SA ISAE4.SA|UNIP3.SA UNIP6.SA|OIBR3.SA OIBR4.SA
KR: 005930.KS 005935.KS|005380.KS 005385.KS|005380.KS 005387.KS|051910.KS 051915.KS|066570.KS 066575.KS|051900.KS 051905.KS|090430.KS 090435.KS|003550.KS 003555.KS|006400.KS 006405.KS|009150.KS 009155.KS|000810.KS 000815.KS|034730.KS 03473K.KS|000880.KS 000885.KS|071050.KS 071055.KS|005940.KS 005945.KS|006800.KS 006805.KS|097950.KS 097955.KS|001040.KS 001045.KS|003490.KS 003495.KS|096770.KS 096775.KS|010950.KS 010955.KS|078930.KS 078935.KS|002790.KS 002795.KS|000150.KS 000155.KS
"""
EURO = {"CH": 1, "DE": 1, "SE": .09, "DK": .134, "NO": .087, "FI": 1, "IT": 1, "ES": 1, "UK": .0118, "US": .9, "CA": .66, "BR": .17, "KR": .00065}  # feste Kurse, nur für die Umsatzgrenze; London notiert in Pence
KONTROLLE = ("BR", "KR")
KOSTEN = {"haupt": 1e-3, "kontrolle": 2e-3}
FENSTER, SCHWELLE, UMSATZ, LEIHE = 250, .02, 1e6, .01
AB, BIS = "2011-01", "2026-11"
STUECK = {"LISN.SW/LISP.SW": 10}  # Lindt: Nennwert 100 gegen 10 Franken, Dividende 2025 1800 gegen 180 Franken


def paare() -> list[tuple[str, str, str]]:
    return [(z.split(": ")[0], *p.split()) for z in LISTE.strip().splitlines() for p in z.split(": ")[1].split("|")]


def kurse(t: str) -> pd.DataFrame | None:
    """Schluss, Schluss mit Dividenden und Stückzahl von Yahoo. None, wenn es nichts gibt."""
    p = w.ORT / f"zwilling_{t.replace('.', '_')}.csv"
    if not w.frisch(p, 5):
        import yfinance as yf

        for warten in (0, 6):
            time.sleep(warten)
            try:
                d = yf.Ticker(t).history(start="1990-01-01", auto_adjust=False)
            except Exception as e:  # noqa: BLE001
                print(t, str(e)[:80])
                continue
            if len(d):
                break
        else:
            return None
        d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
        d = d[~d.index.duplicated(keep="last")][["Close", "Adj Close", "Volume"]].dropna()
        d = d[d.index < pd.Timestamp.now("UTC").tz_localize(None).normalize()]
        p.parent.mkdir(parents=True, exist_ok=True)
        d.rename_axis("Date").to_csv(p)
    return pd.read_csv(p, parse_dates=["Date"], index_col="Date")


def putzen(q: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fehlertage (kein Signal), Tage ohne Ertrag und Brüche, an denen das Fenster neu beginnt."""
    n = len(q)
    fehler, leer, bruch = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    t = 1
    while t < n:
        s = q[t] - q[t - 1]
        if abs(s) > .08 and t + 1 < n:
            nah = np.abs(q[t + 1:t + 6] - q[t - 1]) < .3 * abs(s)
            if abs(np.median(q[t + 1:t + 6]) - q[t - 1]) < .3 * abs(s) and nah.any():
                z = t + 1 + int(np.argmax(nah))
                fehler[t:z] = True
                leer[t:z + 1] = True
                t = z + 1
                continue
        if abs(s) > .25:
            leer[t] = bruch[t] = True
        t += 1
    return fehler, leer, bruch


def vorbereiten(a: pd.DataFrame, b: pd.DataFrame, euro: float) -> pd.DataFrame:
    i = a.index.intersection(b.index)
    a, b = a.loc[i], b.loc[i]
    q = np.log(a["Close"] / b["Close"]).to_numpy()
    fehler, leer, bruch = putzen(q)
    d = pd.DataFrame({"q": q, "diff": (a["Adj Close"].pct_change() - b["Adj Close"].pct_change()).fillna(0), "preis": (a["Close"].pct_change() - b["Close"].pct_change()).fillna(0),
                      "voll": (a["Volume"] > 0) & (b["Volume"] > 0), "fehler": fehler, "bruch": bruch, "leer": leer}, index=i)
    d.loc[leer, ["diff", "preis"]] = 0.0
    d["umsatz"] = pd.concat([(x["Close"] * x["Volume"]).rolling(60).median() for x in (a, b)], axis=1).min(axis=1) * euro
    return d


def abweichung(d: pd.DataFrame, fenster: int) -> np.ndarray:
    """Abstand vom Median der letzten Handelstage vor heute. Leer ohne vollen Vorlauf, nach einem Bruch und an Fehlertagen."""
    q = d["q"].where(~d["fehler"])
    teil = d["bruch"].cumsum()
    m = q.groupby(teil).transform(lambda x: x.shift(1).rolling(fenster, min_periods=int(fenster * .9)).median())
    vorlauf = q.groupby(teil).cumcount() >= fenster
    return (q - m).where(vorlauf).to_numpy()


def gewichte(x: np.ndarray, voll: np.ndarray, handelbar: np.ndarray, schwelle: float, warten: int) -> np.ndarray:
    """Anteil in A nach dem Schluss jedes Tages. Signal von Tag t wird am Schluss von Tag t + warten gehandelt."""
    n, g, akt = len(x), np.empty(len(x)), .5
    for t in range(n):
        if not handelbar[t]:
            akt = .5
        elif t >= warten and voll[t] and voll[t - warten] and handelbar[t - warten]:
            s = x[t - warten]
            if s > schwelle:
                akt = 0.0
            elif s < -schwelle:
                akt = 1.0
        g[t] = akt
    return g


def firma(d: pd.DataFrame, kosten: float, schwelle: float = SCHWELLE, fenster: int = FENSTER, warten: int = 1, umsatz: float = UMSATZ, spalte: str = "diff") -> pd.DataFrame:
    """Mehrertrag je Monat gegen halb und halb, brutto und netto, dazu gehandelte Menge. Nur Monate, in denen das Paar handelbar ist."""
    x = abweichung(d, fenster)
    m = d.index.to_period("M")
    erster = ~m.duplicated()
    reif = pd.Series(np.isfinite(pd.Series(x).ffill().to_numpy()), d.index)
    ok = ((d["umsatz"].shift(1) >= umsatz) & reif.shift(1, fill_value=False))[erster]
    handelbar = pd.Series(m, d.index).map(dict(zip(m[erster], ok))).to_numpy(bool)
    g = gewichte(x, d["voll"].to_numpy(), handelbar, schwelle, warten)
    vor = np.r_[.5, g[:-1]]
    menge = 2 * np.abs(g - vor)
    # Fällt das Paar aus der Liste, zahlt der letzte handelbare Tag den Rückwechsel
    raus = np.flatnonzero(~handelbar & (menge > 0))
    menge[raus - 1] += menge[raus]
    brutto = (vor - .5) * d[spalte].to_numpy()
    t = pd.DataFrame({"brutto": brutto, "menge": menge, "netto": brutto - menge * kosten, "aktiv": g != .5, "wechsel": (np.abs(g - vor) > .4) & handelbar, "tage": 1}, index=m)[handelbar]
    return t.groupby(level=0).sum()


def einzeln(d: pd.DataFrame, kosten: float) -> dict:
    """Zustand der Hauptregel je Tag: Abweichung, Anteil in A, handelbare Tage. Grundlage für Wechsel, Beispielrechnung und Zufallstest."""
    x = abweichung(d, FENSTER)
    m = d.index.to_period("M")
    hb = pd.Series(m, d.index).isin(firma(d, kosten).index).to_numpy()
    return {"x": x, "hb": hb, "g": gewichte(x, d["voll"].to_numpy(), hb, SCHWELLE, 1)}


def wechsel(d: pd.DataFrame, e: dict, ab: str, a: str, b: str) -> list[dict]:
    """Jeder Wechsel mit dem Mehrertrag gegen halb und halb, solange er gehalten wird, vor Kosten. Endet auch, wenn das Paar nicht mehr handelbar ist."""
    g, hb = e["g"], e["hb"]
    s = [t for t in range(1, len(g)) if abs(g[t] - g[t - 1]) > .4 and hb[t]]
    aus = []
    anders = np.flatnonzero(np.diff(g) != 0) + 1
    for t in s:
        if str(d.index[t].date()) < ab:
            continue
        ende = anders[anders > t]
        z = int(ende[0]) if len(ende) else len(g) - 1
        aus.append({"tag": str(d.index[t].date()), "in": a if g[t] == 1 else b, "luecke": abs(float(e["x"][t - 1])), "tage": int((d.index[z] - d.index[t]).days), "mehr": float(((g[t] - .5) * d["diff"].iloc[t + 1:z + 1]).sum()), "offen": not len(ende)})
    return aus


def aufschlag(d: pd.DataFrame, e: dict, stueck: float, ab: str) -> list[list]:
    """Je Woche: Aufschlag der teuren Aktie auf so viele Zwillinge, wie ihr nach Nennwert und Dividende entsprechen, das Übliche dazu und der Anteil in A. Ein Verhältnis, kein Kurs."""
    y = pd.DataFrame({"jetzt": np.exp(d["q"]) / stueck - 1, "normal": np.exp(d["q"] - e["x"]) / stueck - 1, "g": e["g"]}, index=d.index).dropna()
    y = y[y.index >= ab]
    y = y[~y.index.to_period("W").duplicated(keep="last")]
    return [[str(i.date()), round(float(v.jetzt), 5), round(float(v.normal), 5), float(v.g)] for i, v in y.iterrows()]


def vermoegen(a: pd.DataFrame, b: pd.DataFrame, d: pd.DataFrame, e: dict, kosten: float, ab: str, bis: str) -> dict:
    """Aus 1 wurde: nur A, nur B, halb und halb (täglich ausgeglichen) und die Wechselregel nach Kosten, alles mit Dividenden."""
    i = d.index
    ra, rb = (x["Adj Close"].reindex(i).pct_change().fillna(0).to_numpy() for x in (a, b))
    vor = np.r_[.5, e["g"][:-1]]
    menge = 2 * np.abs(e["g"] - vor)
    da = (i >= ab) & (i < pd.Timestamp(bis) + pd.offsets.MonthEnd(1) + pd.Timedelta(days=1))
    w_ = lambda r: float(np.prod(1 + r[da]))
    jahre = (i[da][-1] - i[da][0]).days / 365.25
    aus = {"nur_a": w_(ra), "nur_b": w_(rb), "halb": w_(.5 * ra + .5 * rb), "regel": w_(vor * ra + (1 - vor) * rb - menge * kosten)}
    return {**aus, "jahre": jahre, "pro_jahr": {k: v ** (1 / jahre) - 1 for k, v in aus.items()}}


def zufall(d: dict, namen: list[str], kosten: float, ab: str, echt: float, zuege: int = 500) -> dict:
    """Dieselben Haltemuster, aber je Paar um zufällig viele Tage (mindestens 60) verschoben. Kosten wie in echt, gleichmäßig verteilt. Wie oft kommt dabei so viel heraus?"""
    rng, teile = np.random.default_rng(20261223), []
    for n in namen:
        x, e = d[n][1], d[n][2]
        da = np.flatnonzero((x.index >= ab) & e["hb"])
        if len(da) >= 250:
            teile.append((np.r_[.5, e["g"][:-1]][da] - .5, x["diff"].to_numpy()[da], 2 * np.abs(np.diff(np.r_[.5, e["g"]]))[da].sum() * kosten, x.index[da].to_period("M")))
    monate = sorted(set().union(*(set(t[3]) for t in teile)))
    nr = {m: i for i, m in enumerate(monate)}
    wert = np.empty(zuege)
    for z in range(zuege):
        s, k = np.zeros(len(monate)), np.zeros(len(monate))
        for g, r, c, m in teile:
            v = np.roll(g, int(rng.integers(60, len(g) - 60))) * r - c / len(g)
            j = np.fromiter((nr[q] for q in m), int, len(m)) if len(m) else m
            s += np.bincount(j, v, len(monate))
            k[np.unique(j)] += 1
        wert[z] = (s / np.maximum(k, 1)).mean() * 12
    return {"zuege": zuege, "mittel": float(wert.mean()), "p95": float(np.quantile(wert, .95)), "max": float(wert.max()), "anteil_besser": float((wert >= echt).mean())}


def gemeinsam(teile: dict[str, pd.DataFrame], ab: str, bis: str) -> pd.DataFrame:
    """Jede handelbare Firma zählt gleich viel. Hat eine Firma zwei Paare (Hyundai), zählt deren Mittel."""
    x = pd.concat(teile, names=["firma", "monat"]) if teile else pd.DataFrame(columns=["brutto", "menge", "netto", "aktiv", "wechsel", "tage"])
    if not len(x):
        return pd.DataFrame(columns=["brutto", "menge", "netto", "n"])
    x = x[["brutto", "menge", "netto"]].groupby([x.index.get_level_values("firma").str.split("/").str[0], x.index.get_level_values("monat")]).mean()
    y = x.groupby(level="monat").mean().assign(n=x.groupby(level="monat").size())
    return y[(y.index >= pd.Period(ab)) & (y.index <= pd.Period(bis))]


def kenn(y: pd.DataFrame) -> dict:
    if len(y) < 24:
        return {"monate": int(len(y))}
    v = y["netto"]
    ls = 2 * v - LEIHE / 12
    return {"monate": int(len(y)), "firmen": float(y["n"].mean()), "brutto": float(y["brutto"].mean() * 12), "netto": float(v.mean() * 12), "t": w.t_wert(v.to_numpy()), "t_brutto": w.t_wert(y["brutto"].to_numpy()), "schwankung": float(v.std() * 12**.5),
            "sharpe": float(v.mean() / v.std() * 12**.5), "plusmonate": float((v > 0).mean()), "menge": float(y["menge"].mean() * 12), "grenze": float(y["brutto"].mean() / y["menge"].mean()) if y["menge"].mean() else None,
            "schlimmster": float((v.cumsum() - v.cumsum().cummax().clip(lower=0)).min()), "paarhandel": {"pro_jahr": float(ls.mean() * 12), "t": w.t_wert(ls.to_numpy()), "sharpe": float(ls.mean() / ls.std() * 12**.5)}}


def rechnen() -> dict:
    d, fehlt = {}, []
    for land, a, b in paare():
        x, y = kurse(a), kurse(b)
        if x is None or y is None:
            fehlt.append(f"{a}/{b}")
            continue
        z = vorbereiten(x, y, EURO[land])
        if len(z) > 300:
            d[f"{a}/{b}"] = (land, z, einzeln(z, KOSTEN["kontrolle" if land in KONTROLLE else "haupt"]), x, y)
    gruppe = lambda land: "kontrolle" if land in KONTROLLE else "haupt"

    def lauf(g: str, ab: str = AB, bis: str = BIS, nur=None, ohne: str | None = None, **k) -> tuple[pd.DataFrame, dict]:
        t = {n: firma(z, KOSTEN[g], **k) for n, (land, z, *_) in d.items() if gruppe(land) == g and n != ohne and (nur is None or land in nur)}
        t = {n: x for n, x in t.items() if len(x)}
        return gemeinsam(t, ab, bis), t

    kz, jahre, je, varianten = {}, {}, {}, {}
    for g in ("haupt", "kontrolle"):
        y, teile = lauf(g)
        kz[g] = kenn(y)
        jahre[g] = {str(j): float(v) for j, v in y["netto"].groupby(y.index.year).sum().items()}
        zeilen = []
        for n, x in teile.items():
            x = x[(x.index >= pd.Period(AB)) & (x.index <= pd.Period(BIS))]
            if len(x) < 12:
                continue
            roh = d[n][1]
            r = roh[(roh.index >= AB)]
            zeilen.append({"paar": n, "land": d[n][0], "monate": int(len(x)), "netto": float(x["netto"].mean() * 12), "brutto": float(x["brutto"].mean() * 12), "summe": float(x["netto"].sum()), "grenze": float(x["brutto"].sum() / x["menge"].sum()) if x["menge"].sum() else None, "t": w.t_wert(x["netto"].to_numpy()) if len(x) >= 24 else None,
                           "wechsel": int(x["wechsel"].sum()), "aktiv": float(x["aktiv"].sum() / x["tage"].sum()), "dividenden": float((r["diff"] - r["preis"]).mean() * 252), "fehlertage": int(r["fehler"].sum()), "brueche": int(r["bruch"].sum())})
        je[g] = sorted(zeilen, key=lambda z: -z["netto"])
        beste = max(zeilen, key=lambda z: z["summe"])["paar"] if zeilen else None
        varianten[g] = {"frueher": kenn(lauf(g, "1996-01", "2010-12")[0]), "schwelle_1": kenn(lauf(g, schwelle=.01)[0]), "schwelle_3": kenn(lauf(g, schwelle=.03)[0]), "schwelle_5": kenn(lauf(g, schwelle=.05)[0]), "fenster_125": kenn(lauf(g, fenster=125)[0]),
                        "fenster_500": kenn(lauf(g, fenster=500)[0]), "gleicher_tag": kenn(lauf(g, warten=0)[0]), "zwei_tage": kenn(lauf(g, warten=2)[0]), "ab_10_mio": kenn(lauf(g, umsatz=1e7)[0]), "ohne_beste": {**kenn(lauf(g, ohne=beste)[0]), "firma": beste},
                        "nur_kurse": kenn(lauf(g, spalte="preis")[0]), "ab_2019": kenn(lauf(g, "2019-01")[0]), "ab_2022": kenn(lauf(g, "2022-01")[0]), **{f"land_{x}": kenn(lauf(g, nur=(x,))[0]) for x in EURO if gruppe(x) == g}}
        print(g, kz[g], flush=True)
        for n, v in varianten[g].items():
            print("  ", n, {a: round(b, 4) for a, b in v.items() if isinstance(b, float)}, flush=True)
    # Beschreibung der Hauptgruppe: jeder Wechsel, Verlauf, Beispiele, heutiger Stand
    kopf = {z["paar"]: z for z in je["haupt"]}
    alle, heute, beispiele = [], [], {}
    for n in kopf:
        land, z, e, x, y = d[n]
        a, b = n.split("/")
        ws = wechsel(z, e, AB, a, b)
        kopf[n].update(besser=sum(v["mehr"] > 0 for v in ws), gezaehlt=len(ws))
        alle += [{**v, "paar": n, "land": land} for v in ws]
        if e["hb"][-1] and np.isfinite(e["x"][-1]):
            heute.append({"paar": n, "land": land, "tag": str(z.index[-1].date()), "abweichung": float(e["x"][-1]), "haelt": "halb" if e["g"][-1] == .5 else (a if e["g"][-1] == 1 else b)})
        if land == "CH":
            beispiele[n] = {**vermoegen(x, y, z, e, KOSTEN["haupt"], AB, BIS), "wechsel": ws, "aufschlag": aufschlag(z, e, STUECK[n], AB) if n in STUECK else None}
    zahl = lambda l: {"zahl": len(l), "besser": int(sum(v["mehr"] > 0 for v in l)), "luecke": float(np.median([v["luecke"] for v in l])), "mehr_mittel": float(np.mean([v["mehr"] for v in l])), "mehr_median": float(np.median([v["mehr"] for v in l])), "tage": float(np.median([v["tage"] for v in l])), "schlechtester": min(l, key=lambda v: v["mehr"])}
    linie = {}
    for name, nur in (("alle", None), ("CH", ("CH",))):
        y, _ = lauf("haupt", nur=nur)
        linie[name] = [[str(m), float(v)] for m, v in y["netto"].cumsum().items()]
        jahre[name if nur else "haupt"] = {str(j): float(v) for j, v in y["netto"].groupby(y.index.year).sum().items()}
    kz["wechsel_haupt"], kz["wechsel_ch"] = zahl(alle), zahl([v for v in alle if v["land"] == "CH"])
    kz["zufall"] = zufall(d, list(kopf), KOSTEN["haupt"], AB, kz["haupt"]["netto"])
    kz["zufall_ch"] = zufall(d, [n for n in kopf if kopf[n]["land"] == "CH"], KOSTEN["haupt"], AB, varianten["haupt"]["land_CH"]["netto"])
    print(kz["wechsel_haupt"], kz["wechsel_ch"], kz["zufall"], kz["zufall_ch"], {n: {k: v for k, v in b.items() if k not in ("wechsel", "aufschlag")} for n, b in beispiele.items()}, flush=True)
    frage = lambda g: {"text": g, "wert": kz[g].get("t"), "grenze": 2, "erfuellt": bool(kz[g].get("netto", 0) > 0 and (kz[g].get("t") or 0) >= 2)}
    kriterien = [frage("haupt"), frage("kontrolle")]
    n = sum(k["erfuellt"] for k in kriterien)
    haeufig = {g: {"je_firma_und_jahr": float(np.sum([z["wechsel"] for z in je[g]]) / np.sum([z["monate"] for z in je[g]]) * 12) if je[g] else None, "firmen_im_plus": int(sum(z["netto"] > 0 for z in je[g])), "firmen": len(je[g])} for g in je}
    return {"id": "zwillinge", "von": AB, "bis": BIS, "urteil": "haelt" if n == 2 else ("teils" if n else "kippt"), "kriterien": kriterien,
            "kennzahlen": {**kz, "varianten": varianten, "wechsel": haeufig, "paare_mit_daten": len(d), "ohne_daten": fehlt}, "bild": {"jahre": jahre, "firmen": je, "linie": linie, "beispiele": beispiele, "heute": sorted(heute, key=lambda v: -abs(v["abweichung"]))}}
