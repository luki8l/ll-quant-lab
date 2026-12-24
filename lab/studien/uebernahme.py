"""Nr. 50, Übernahme-Prämie: Wird man dafür bezahlt, die letzten Prozent einer Übernahme abzuwarten? Regeln in REGELN.md, Nr. 50.

Mitchell und Pulvino (2001), Gegenstimme Jetley und Ji (2010). Verträge: SEC (DEFM14A und SC TO-T). Kurse, auch von verschwundenen Firmen:
Minutenkurse aus der freien Sammlung mito0o852/OHLCV-1m. Im Ergebnis stehen nur Kennzahlen, Abstände und Renditen, keine Kurse."""
from __future__ import annotations

import json
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import werkzeug as w
from .kleinvorrang import MINUTEN
from .uebernahme_daten import grund, lesen, sammeln

UNTEN, OBEN = .01, .20  # Abstand zum Barpreis nach Kosten
KOSTEN, UMSATZ, HALTEN, PLAETZE, PASST = .0015, 5e5, 252, 20, .03
AB, FRISCH = pd.Timestamp("2002-01-01"), pd.Timestamp("2016-01-01")


# --- Kurse --------------------------------------------------------------------------------------------------------------

def monat(m: str, kuerzel: list[str], ordner: str = "ue_kurse") -> pd.DataFrame:
    """Schluss und Umsatz in Dollar je Tag, aus Minutenkerzen zwischen 9:30 und 16:00 Uhr New York."""
    import pyarrow.parquet as pq
    import requests

    p = w.ORT / ordner / f"{m}.parquet"
    if p.exists() and set(kuerzel) <= set(json.loads(p.with_suffix(".json").read_text())):
        return pd.read_parquet(p)
    with tempfile.NamedTemporaryFile(suffix=".parquet") as f:
        for _ in range(3):
            with requests.get(MINUTEN.format(m), stream=True, timeout=600) as r:
                if r.status_code == 404:
                    return pd.DataFrame(columns=["tag", "ticker", "close", "dollar"])
                if not r.ok:
                    continue
                f.seek(0)
                f.truncate()
                for c in r.iter_content(2**20):
                    f.write(c)
                f.flush()
                break
        d = pq.read_table(f.name, columns=["timestamp", "ticker", "close", "volume"], filters=[("ticker", "in", kuerzel)]).to_pandas()
    d = tage(d)
    p.parent.mkdir(parents=True, exist_ok=True)
    d.to_parquet(p)
    p.with_suffix(".json").write_text(json.dumps(sorted(kuerzel)))
    return d


def tage(d: pd.DataFrame) -> pd.DataFrame:
    if d.empty:
        return pd.DataFrame(columns=["tag", "ticker", "close", "dollar"])
    z = pd.to_datetime(d["timestamp"], utc=True).dt.tz_convert("America/New_York")
    mi = z.dt.hour * 60 + z.dt.minute
    d = d.assign(tag=z.dt.tz_localize(None).dt.normalize(), z=z, dollar=d["close"].astype(float) * d["volume"].astype(float))[(mi >= 570) & (mi < 960)].sort_values("z")
    return d.groupby(["ticker", "tag"], as_index=False, observed=True).agg(close=("close", "last"), dollar=("dollar", "sum"))[["tag", "ticker", "close", "dollar"]]


def kurse(v: pd.DataFrame, bis: pd.Timestamp) -> dict[str, pd.DataFrame]:
    """Je Kürzel die Tage rund um seine Verträge, dazu SPY als Kalender."""
    je: dict[str, set] = {}
    for x in v.itertuples():
        a, b = min([pd.Timestamp(k[0]) for k in x.kurse] + [x.tag - pd.Timedelta(days=45)]), min(x.tag + pd.Timedelta(days=400), bis)
        for m in pd.period_range(a, b, freq="M"):
            je.setdefault(str(m), {"SPY"}).update(x.kuerzel)
    with ThreadPoolExecutor(3) as ex:
        a = pd.concat(ex.map(lambda m: monat(m, sorted(je[m])), sorted(je)), ignore_index=True)
    a["tag"] = pd.to_datetime(a["tag"])
    return {k: x.drop_duplicates("tag").set_index("tag")[["close", "dollar"]].sort_index() for k, x in a.groupby("ticker")}


# --- Zuordnen und handeln -----------------------------------------------------------------------------------------------

def zuordnen(x, k: dict[str, pd.DataFrame]) -> tuple[str | None, str]:
    """Das Kürzel, dessen Kurse zu den im Vertrag genannten Schlusskursen passen: mindestens einer, und mindestens die Hälfte der prüfbaren."""
    bester, da = None, False
    for s in x.kuerzel:
        c = k.get(s)
        if c is None:
            continue
        p = [(c["close"].get(pd.Timestamp(t)), q) for t, q in x.kurse]
        p = [abs(a / b - 1) <= PASST for a, b in p if a is not None and b > 0]
        da |= bool(p)
        if p and sum(p) >= max(1, len(p) / 2) and (bester is None or sum(p) > bester[1]):
            bester = s, sum(p)
    return (bester[0], "") if bester else (None, "Börsenkurs passt nicht zum Text" if da else "keine Kurse gefunden")


def saubern(c: pd.Series) -> pd.Series:
    """Ein Tag, der mehr als 25 % daneben liegt und am nächsten Tag zurückspringt, ist ein Datenfehler und bekommt den Kurs des Vortags."""
    a, b = c.shift(1), c.shift(-1)
    return c.mask(((c / a - 1).abs() > .25) & ((b / a - 1).abs() < .05), a)


def weg(c: pd.DataFrame, kal: pd.DatetimeIndex, ab: pd.Timestamp) -> tuple[pd.Series | None, str]:
    """Schlusskurse vom Kauftag bis zum Ende: der letzte Kurs vor dem Verschwinden (zehn Handelstage ohne Kurs), spätestens nach 252 Handelstagen."""
    t = kal[kal > ab][: HALTEN + 1]
    if not len(t) or t[0] not in c.index:
        return None, "kein Kurs am Kauftag"
    s = c["close"].reindex(t)
    da = np.flatnonzero(s.notna().to_numpy())
    luecke = np.flatnonzero(np.diff(da) > 10)
    letzter = da[luecke[0]] if len(luecke) else da[-1]
    if letzter == len(t) - 1:
        art = "Zeit um" if len(t) == HALTEN + 1 else "läuft"
    elif len(kal[kal > t[letzter]]) >= 10:
        art = "verschwunden"
    else:
        art = "läuft"
    return saubern(s.iloc[: letzter + 1].ffill()), art


def handeln(v: pd.DataFrame, k: dict[str, pd.DataFrame], kal: pd.DatetimeIndex) -> pd.DataFrame:
    """Alle Verträge mit Kurs am Kauftag. Ob gekauft wird, entscheidet danach `gewaehlt`."""
    z = []
    for x in v.sort_values(["tag", "pfad"]).itertuples():
        s, g = zuordnen(x, k)
        if s is None:
            z.append({"pfad": x.pfad, "tag": x.tag, "grund": g})
            continue
        c = k[s]
        p, art = weg(c, kal, x.tag)
        if p is None:
            z.append({"pfad": x.pfad, "tag": x.tag, "grund": art})
            continue
        vor = c["dollar"][(c.index <= x.tag)].tail(20)
        z.append({"pfad": x.pfad, "tag": x.tag, "grund": "", "sym": s, "firma": x.ziel if isinstance(x.ziel, str) and x.ziel else x.firma, "form": x.art, "preis": x.preis, "wertrecht": x.wertrecht >= 3, "kauf": p.index[0], "ende": p.index[-1], "art": art, "tage": len(p) - 1,
                  "abstand": x.preis / (p.iloc[0] * (1 + KOSTEN)) - 1, "umsatz": float(vor.median()) if len(vor) >= 10 else 0.0, "brutto": float(p.iloc[-1] / p.iloc[0] - 1),
                  "netto": float(p.iloc[-1] * (1 if art != "Zeit um" else 1 - KOSTEN) / (p.iloc[0] * (1 + KOSTEN)) - 1), "bezahlt": bool(art == "verschwunden" and p.iloc[-1] >= .97 * x.preis), "weg": p})
    h = pd.DataFrame(z)
    for c in ("bezahlt", "wertrecht"):
        h[c] = h[c].eq(True)  # sonst macht pandas aus den Lücken Objekte
    return h


def gewaehlt(h: pd.DataFrame, unten: float = UNTEN, oben: float = OBEN, umsatz: float = UMSATZ) -> pd.DataFrame:
    return h[(h["grund"] == "") & (h["abstand"] >= unten) & (h["abstand"] <= oben) & (h["umsatz"] >= umsatz)]


def aufgebessert(h: pd.DataFrame, dividende: float = .015) -> pd.DataFrame:
    """Nur für eine Variante (Nachtrag 3): 1,5 % Dividende im Jahr, und beim Abschluss gibt es den ganzen Barpreis statt des letzten Börsenkurses."""
    def eins(x) -> pd.Series:
        p = x["weg"] * (1 + dividende) ** (np.arange(len(x["weg"])) / 252)
        if x["bezahlt"] and x["weg"].iloc[-1] < x["preis"]:
            p.iloc[-1] *= x["preis"] / x["weg"].iloc[-1]
        return p

    ok = h["grund"] == ""
    neu = h.copy()
    neu.loc[ok, "weg"] = pd.Series([eins(x) for _, x in h[ok].iterrows()], index=h.index[ok], dtype=object)
    return neu


def depot(g: pd.DataFrame, kal: pd.DatetimeIndex, cash: pd.Series, plaetze: int = PLAETZE, kosten: float = KOSTEN, abbruch: float | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tagesrenditen des ganzen Kapitals. Je Deal ein Zwanzigstel des Kapitals vom Kauftag, der Rest liegt in T-Bills. Bei zu vielen Deals am selben Tag zählt der größere Abstand.
    abbruch: Variante, die nach einem Tagesverlust in dieser Höhe zum Schluss des nächsten Tages verkauft."""
    platz = {t: i for i, t in enumerate(kal)}
    neu: dict[int, list] = {}
    for x in g.sort_values("abstand", ascending=False).itertuples():
        p, ende, art = x.weg.to_numpy(float), len(x.weg) - 1, x.art
        if abbruch is not None:
            fall = np.flatnonzero(p[1:] / p[:-1] - 1 <= -abbruch)
            if len(fall) and fall[0] + 2 <= ende:
                ende, art = int(fall[0]) + 2, "Zeit um"
        if ende > 0:
            a = platz[x.kauf]
            neu.setdefault(a, []).append((x.Index, x.sym, a, a + ende, p, 1 - kosten if art == "Zeit um" else 1.0))
    if not neu:
        return pd.DataFrame({"kapital": [], "offen": [], "drin": [], "r": [], "quote": []}, index=pd.DatetimeIndex([])), g.iloc[:0]
    offen, wert_cash, z, genommen, zins, start = [], 1.0, [], [], cash.reindex(kal).fillna(0.0).to_numpy(), min(neu)
    for i in range(start, len(kal)):  # offen: (Kauftag, Ende, Kurse, Abzug beim Verkauf, Stück, Kürzel)
        wert_cash *= 1 + zins[i]
        wert_cash += sum(st * p[i - a] * ab for a, e, p, ab, st, _ in offen if i == e)
        offen = [o for o in offen if i < o[1]]
        kapital = wert_cash + sum(st * p[i - a] for a, e, p, ab, st, _ in offen)
        for nr, sym, a, e, p, ab in neu.get(i, []):
            einsatz = min(kapital / plaetze, wert_cash)
            if len(offen) >= plaetze or einsatz < .5 * kapital / plaetze or any(o[5] == sym for o in offen):  # dieselbe Aktie nur einmal
                continue
            wert_cash -= einsatz
            offen.append((a, e, p, ab, einsatz / (p[0] * (1 + kosten)), sym))
            genommen.append(nr)
        drin = sum(st * p[i - a] for a, e, p, ab, st, _ in offen)
        z.append((wert_cash + drin, len(offen), drin))
    d = pd.DataFrame(z, columns=["kapital", "offen", "drin"], index=kal[start:])
    d["r"] = d["kapital"] / d["kapital"].shift(1).fillna(1.0) - 1
    d["quote"] = d["drin"] / d["kapital"]
    return d, g.loc[genommen]


# --- Auswerten ----------------------------------------------------------------------------------------------------------

def regression(y: np.ndarray, X: np.ndarray, lags: int = 6) -> dict:
    """Kleinste Quadrate mit Newey-West-Fehlern. X ohne Konstante."""
    A = np.column_stack([np.ones(len(y)), X])
    b = np.linalg.lstsq(A, y, rcond=None)[0]
    u = (y - A @ b)[:, None] * A
    S = u.T @ u
    for l in range(1, lags + 1):
        G = u[l:].T @ u[:-l]
        S += (1 - l / (lags + 1)) * (G + G.T)
    Q = np.linalg.inv(A.T @ A)
    se = np.sqrt(np.diag(Q @ S @ Q))
    return {"alpha": float(b[0]), "t": float(b[0] / se[0]), "beta": [float(x) for x in b[1:]], "t_beta": [float(x) for x in b[1:] / se[1:]], "n": int(len(y))}


def monatlich(r: pd.Series) -> pd.Series:
    return (1 + r).groupby(r.index.to_period("M")).prod() - 1


def kennzahlen(m: pd.Series, f: pd.DataFrame) -> dict:
    """m: Monatsrenditen des Depots. f: Markt über Zins (mkt), Zins (rf), Put-Verkauf über Zins (put)."""
    d = pd.concat([m.rename("r"), f], axis=1).dropna(subset=["r", "mkt", "rf"])
    x = d["r"] - d["rf"]
    k = regression(x.to_numpy(), d[["mkt"]].to_numpy())
    tief = d["mkt"] <= -.04
    kum = (1 + d["r"]).cumprod()
    aus = {"von": str(d.index[0]), "bis": str(d.index[-1]), "monate": int(len(d)), "pro_jahr": float(kum.iloc[-1] ** (12 / len(d)) - 1), "zins": float((1 + d["rf"]).prod() ** (12 / len(d)) - 1), "ueber_zins": float(x.mean() * 12),
           "schwankung": float(x.std() * 12 ** .5), "sharpe": float(x.mean() / x.std() * 12 ** .5), "alpha": k["alpha"] * 12, "t": k["t"], "beta": k["beta"][0], "rueckgang": float((kum / kum.cummax().clip(lower=1) - 1).min()),
           "schlimmster": float(d["r"].min()), "schlimmster_monat": str(d["r"].idxmin()), "plus": float((d["r"] > 0).mean()), "markt_sharpe": float(d["mkt"].mean() / d["mkt"].std() * 12 ** .5), "in_krisen": float(x[tief].mean()), "sonst": float(x[~tief].mean()), "krisenmonate": int(tief.sum())}
    if "put" in d and d["put"].notna().sum() > 60:
        e = d.dropna(subset=["put"])
        q = regression((e["r"] - e["rf"]).to_numpy(), e[["mkt", "put"]].to_numpy())
        aus["mit_put"] = {"von": str(e.index[0]), "alpha": q["alpha"] * 12, "t": q["t"], "beta": q["beta"][0], "beta_put": q["beta"][1]}
    return aus


def deals(g: pd.DataFrame) -> dict:
    f = g[g["art"] != "läuft"]
    if not len(f):
        return {"n": 0}
    n = f["netto"]
    return {"n": int(len(f)), "mittel": float(n.mean()), "median": float(n.median()), "gewonnen": float((n > 0).mean()), "abstand": float(f["abstand"].median()), "tage": float(f["tage"].median()), "geplatzt": float((~f["bezahlt"]).mean()), "mittel_bezahlt": float(n[f["bezahlt"]].mean()),
            "mittel_geplatzt": float(n[~f["bezahlt"]].mean()) if (~f["bezahlt"]).any() else None, "schlimmster": float(n.min()), "bester": float(n.max())}


def haeufig(x: pd.Series) -> dict:
    """Wie viele Deals in welcher Renditestufe von zwei Punkten enden, die Ränder zusammengefasst."""
    r = np.round(np.arange(-.6, .301, .02), 2)
    n, _ = np.histogram(x.clip(-.599, .299), bins=r)
    return {f"{a:.2f}": int(b) for a, b in zip(r, n)}


def vergleich(m: pd.Series, name: str) -> dict | None:
    """Echte Fonds, die dasselbe tun. Laufen wir mit ihnen, misst der Rückblick wirklich Übernahmen."""
    try:
        y = w.yahoo(name)["Close"].pct_change().dropna()
    except RuntimeError:
        return None
    y = monatlich(y).iloc[1:]
    d = pd.concat([m, y], axis=1).dropna()
    return {"von": str(d.index[0]), "monate": int(len(d)), "gleichlauf": float(d.corr().iloc[0, 1]), "wir": float((1 + d.iloc[:, 0]).prod() ** (12 / len(d)) - 1), "fonds": float((1 + d.iloc[:, 1]).prod() ** (12 / len(d)) - 1)}


def auswerten(h: pd.DataFrame, kal: pd.DatetimeIndex, cash: pd.Series, f: pd.DataFrame, fonds=vergleich) -> dict:
    g = gewaehlt(h)
    d, drin = depot(g, kal, cash)
    m = monatlich(d["r"])
    m = m[(m.index >= AB.to_period("M")) & (m.index <= f.dropna(subset=["mkt"]).index[-1])]
    alle, neu = kennzahlen(m, f), kennzahlen(m[m.index >= FRISCH.to_period("M")], f)
    fragen = [alle["alpha"] > 0 and alle["t"] >= 2, neu["alpha"] > 0 and neu["t"] >= 2, alle["mit_put"]["alpha"] > 0 and alle["mit_put"]["t"] >= 2]
    urteil = "haelt" if all(fragen) else "teils" if fragen[0] else "kippt"

    def eins(**a) -> dict:
        basis = aufgebessert(h) if a.pop("besser", False) else h
        ohne = a.pop("ohne", None)  # Sigma Designs zahlte beim Auflösen Geld aus, das in reinen Kursen fehlt (Nachtrag 2)
        auswahl = gewaehlt(basis[basis["sym"] != ohne], **{k: v for k, v in a.items() if k in ("unten", "oben", "umsatz")})
        if len(auswahl) < 50:
            return {"deals": int(len(auswahl))}
        dd, gg = depot(auswahl, kal, cash, **{k: v for k, v in a.items() if k not in ("unten", "oben", "umsatz")})
        mm = monatlich(dd["r"])
        mm = mm[(mm.index >= AB.to_period("M")) & (mm.index <= m.index[-1])]
        a1, a2 = kennzahlen(mm, f), kennzahlen(mm[mm.index >= FRISCH.to_period("M")], f)
        return {"deals": int(len(gg)), "quote": float(dd["quote"].mean()), "alle": {k: a1[k] for k in ("ueber_zins", "sharpe", "alpha", "t", "rueckgang")}, "seit_2016": {k: a2[k] for k in ("ueber_zins", "sharpe", "alpha", "t", "rueckgang")}}

    varianten = {"Regel": eins()} | {f"Abstand ab {100 * u:g} %": eins(unten=u) for u in (0, .005, .02, .03, .05)} | {"Abstand ohne Obergrenze": eins(oben=9.), "Verkauf nach 10 % Tagesverlust": eins(abbruch=.10)} | {
        f"{p} Plätze": eins(plaetze=p) for p in (10, 40)} | {f"Kosten {100 * k:g} %": eins(kosten=k) for k in (0, .003, .005)} | {f"Umsatz ab {u / 1e6:g} Mio. $": eins(umsatz=u) for u in (0, 2e6, 1e7)} | {"Ohne Sigma Designs": eins(ohne="SIGM"), "Mit geschätzten Auszahlungen": eins(ohne="SIGM", besser=True)}
    q = drin.copy()
    q["klein"] = q["umsatz"] < q.groupby(q["kauf"].dt.year)["umsatz"].transform("median")
    je = {}
    for n, s in (("klein", q[q["klein"]]), ("gross", q[~q["klein"]])):
        dd, _ = depot(s, kal, cash)
        mm = monatlich(dd["r"])
        je[n] = deals(s) | {"kurve": mm[(mm.index >= AB.to_period("M")) & (mm.index <= m.index[-1])]}
    diff = (je["klein"].pop("kurve") - je["gross"].pop("kurve")).dropna()
    je["unterschied"] = {"pro_jahr": float(diff.mean() * 12), "t": w.t_wert(diff.to_numpy())}
    jahre = {str(y): {"rendite": float((1 + x).prod() - 1), "zins": float((1 + f["rf"].reindex(x.index)).prod() - 1)} for y, x in m.groupby(m.index.year)}
    for y, x in drin.groupby(drin["kauf"].dt.year):
        if str(y) in jahre:
            jahre[str(y)] |= {"deals": int(len(x)), "geplatzt": int((~x["bezahlt"] & (x["art"] != "läuft")).sum())}
    kum = (1 + m).cumprod()
    zins = (1 + f["rf"].reindex(m.index)).cumprod()
    fertig = drin[drin["art"] != "läuft"]
    spalten = ["firma", "kauf", "ende", "tage", "abstand", "netto", "art", "form", "sym"]
    zeigen = lambda x: [{**r, "kauf": str(r["kauf"].date()), "ende": str(r["ende"].date())} for r in x[spalten].to_dict("records")]
    return {"urteil": urteil, "von": str(m.index[0]), "bis": str(m.index[-1]), "fragen": fragen, "alle": alle, "seit_2016": neu, "bis_2015": kennzahlen(m[m.index < FRISCH.to_period("M")], f), "deals": deals(drin), "deals_seit_2016": deals(drin[drin["kauf"] >= FRISCH]),
            "form": {a: deals(x) for a, x in drin.groupby("form")}, "groesse": je, "quote": float(d["quote"].mean()), "offen": float(d["offen"].mean()), "voll": float((d["offen"] >= PLAETZE).mean()), "varianten": varianten, "jahre": jahre,
            "kurve": {"monate": [str(x) for x in m.index], "depot": kum.tolist(), "zins": zins.tolist()}, "fonds": {n: fonds(m, n) for n in ("MNA", "MERFX", "ARBFX")}, "haeufig": haeufig(fertig["netto"]),
            "schlimmste": zeigen(fertig.nsmallest(12, "netto")), "beste": zeigen(fertig.nlargest(12, "netto")), "laufend": zeigen(drin[drin["art"] == "läuft"])}


def faktoren() -> pd.DataFrame:
    f = next(iter(w.french("F-F_Research_Data_Factors_CSV.zip").values()))
    d = pd.DataFrame({"mkt": f["Mkt-RF"] / 100, "rf": f["RF"] / 100})
    d.index = d.index.to_period("M")
    p = w.cboe("PUT").sort_index()
    je = p.groupby(p.index.to_period("M"))
    voll = je.last()[je.size() >= 15]  # vor 2007 stehen nur einzelne Tage in der Datei
    r = voll.pct_change()[voll.index.to_series().diff().map(lambda x: getattr(x, "n", 0) == 1).to_numpy()]
    return d.assign(put=r - d["rf"])


def alles() -> tuple[pd.DataFrame, dict, pd.DatetimeIndex, dict]:
    """Verträge, Kurse und Wege. Nr. 51 (`geplatzt`) rechnet mit denselben."""
    roh = [z for z in sammeln() if not z.get("leer")]
    x = [lesen(z) for z in roh]
    g = [grund(z) for z in x]
    v = pd.DataFrame([z for z, y in zip(x, g) if not y])
    v["tag"] = pd.to_datetime(v["tag"])
    k = kurse(v, pd.Timestamp.now().normalize())
    kal = k["SPY"].index
    h = handeln(v, k, kal)
    print("Text:", Counter(g).most_common(), "\nKurse:", Counter(h["grund"]).most_common(), flush=True)
    nur_teil = [z["ziel"] or z["firma"] for z in x if z["art"] == "SC TO-T" and z["alle"] and z["teil"] and grund(z | {"teil": 0}) == ""]
    return h, k, kal, {"gelesen": {"dokumente": len(roh), **Counter(y or "Text vollständig" for y in g)}, "zugeordnet": dict(Counter(y or "Kurs passt" for y in h["grund"])),
                                               "kursdaten_bis": str(kal[-1].date()), "nur_teil": sorted(nur_teil), "je_jahr": {str(y): int(n) for y, n in h[h["grund"] == ""].groupby(h["tag"].dt.year).size().items()}}


def nr50_rechnen() -> dict:
    h, _, kal, zahlen = alles()
    return auswerten(h, kal, w.geldmarkt(kal), faktoren()) | zahlen
