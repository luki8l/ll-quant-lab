"""Daten für Nr. 53 (minifonds): Mitglieder des S&P 500, Kurse auch verschwundener Firmen, Bilanzen mit Einreichdatum.

Liste: fja05680/sp500 (MIT), Auszug in minifonds_liste.json. Kürzel zu SEC-Nummer: Insider-Meldungen der SEC, sie nennen beides zum damaligen Zeitpunkt.
Kurse: Yahoo mit Dividenden, geprüft gegen Minutenkurse aus einer offenen Kopie von mito0o852/OHLCV-1m (Herkunft laut Beschreibung: Finnhub). Wo Yahoo die Firma nicht mehr hat, gelten die Minutenkurse, ab April 2026 die Schlusskurse aus syncster-data.
Rohdaten bleiben im Zwischenspeicher von GitHub und kommen nie ins Repo."""
from __future__ import annotations

import io
import json
import tempfile
import threading
import time
import zipfile
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from . import werkzeug as w

LISTE = Path(__file__).with_name("minifonds_liste.json")
MINUTEN = "https://huggingface.co/datasets/DissidentAI/OHLCV-1m-PARQUET_1992_2026_MARKET_DATA/resolve/main/ohlcv_{}.parquet"  # offene Kopie von mito0o852/OHLCV-1m, das Original ist seit Ende Dezember 2026 nicht mehr öffentlich
FORM345 = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{}_form345.zip"
KURS_AB, ENDE, MITO_BIS = pd.Timestamp("2008-10-01"), pd.Timestamp("2026-11-30"), pd.Timestamp("2026-03-31")
FRISTEN = 200  # so alt darf der Stichtag einer Bilanz höchstens sein, in Tagen

GEWINN = ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"]
UMSATZ = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"]
WAREN = "SalesRevenueGoodsNet"
KOSTEN = ["CostOfRevenue", "CostOfGoodsAndServicesSold"]  # nur Gesamtposten: CostOfGoodsSold deckt oft nur einen Teil ab (C.H. Robinson)
DIVIDENDE = ["PaymentsOfDividendsCommonStock", "PaymentsOfDividends"]
JE_AKTIE = ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "EarningsPerShareBasic"]
AKTIEN = ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted", "WeightedAverageNumberOfSharesOutstandingBasic"]
STUECK = ["EntityCommonStockSharesOutstanding", "CommonStockSharesOutstanding"]
POSTEN = [*GEWINN, *UMSATZ, WAREN, "GrossProfit", *KOSTEN, *DIVIDENDE, *JE_AKTIE, *AKTIEN, *STUECK, "Assets"]

# Von Hand geprüfte Abspaltungen bei Firmen, die Yahoo nicht mehr hat: Der Kurs fällt, ohne dass jemand etwas verliert. Kürzel -> Tag -> Kurs danach durch Kurs davor, 0 heißt: Tag zählt als null.
HAND: dict[str, dict[str, float]] = {
    "CCE": {"2010-10-04": 0, "2016-05-31": 0}, "PLD": {"2011-06-03": 0}, "STR": {"2010-07-01": 0}, "CVC": {"2011-07-01": 0}, "MRO": {"2011-07-01": 0}, "BEAM": {"2011-10-04": 0}, "DF": {"2013-05-24": 0}, "WRK": {"2015-07-02": 0}, "CSC": {"2015-11-30": 0}, "TGNA": {"2017-06-01": 0}, "WIN": {"2015-04-27": 0},
    "TWX": {"2009-03-30": 0}, "TWC": {"2009-03-09": 0, "2009-03-13": 0}, "CZR": {"2020-07-21": 0}, "ETFC": {"2010-06-30": 10.0}, "EVHC": {"2016-12-02": 2.994},  # E-Trade legte zehn Aktien zu einer zusammen, Envision knapp drei
    # aus der Gegenrechnung, kleinere Abspaltungen
    "SWY": {"2014-04-15": 0}, "CTXS": {"2017-02-01": 0}, "GCI": {"2015-06-29": 0}, "NE": {"2014-08-04": 0}, "SUN": {"2012-01-18": 0}, "K": {"2023-10-02": 0}, "COV": {"2013-07-01": 0}, "HOT": {"2016-05-13": 0}, "NWSA": {"2013-07-01": 0}}
HAND["WRK"]["2016-05-16"] = 0
# Tage, an denen Yahoo eine Abspaltung falsch herausrechnet: Rendite über 15 Prozent und mehr als 8 Punkte neben den Minutenkursen. Der Tag zählt als null.
YAHOO_FALSCH = {"EXPE": "2011-12-21", "VTR": "2015-08-18", "DHR": "2016-07-05", "XRX": "2017-01-03"}
# Firmen, deren Insider unter einem anderen Kürzel melden. Signature Bank und First Republic berichten nicht an die SEC, sie bleiben ohne Bilanz
NUMMERN = {"CBS": 813828, "VIAC": 813828, "VIA.B": 1339947, "VIAB": 1339947, "TFCF": 1308161, "TFCFA": 1308161}
# Kürzel, die an einem Tag an eine andere Firma gingen, ohne dass die Mitgliederliste das zeigt. Kürzel -> Tag, SEC-Nummer davor
TEILEN = {"NWSA": ("2013-07-01", 1308161), "FOXA": ("2019-03-19", 1308161)}


# --- Mitglieder ---------------------------------------------------------------------------------------------------------

def zeitraeume(l: dict) -> list[tuple[str, pd.Timestamp, pd.Timestamp]]:
    """(Kürzel, erster Tag, erster Tag nicht mehr) für alle Mitglieder seit Ende 2009."""
    offen = {k: pd.Timestamp("2009-12-31") for k in l["start"]}
    aus = []
    for tag, neu, weg in l["wechsel"]:
        t = pd.Timestamp(tag)
        for k in weg:
            aus.append((k, offen.pop(k), t))
        for k in neu:
            offen[k] = t
    aus = sorted(aus + [(k, v, pd.Timestamp("2100-01-01")) for k, v in offen.items()])
    schnitt = {k: pd.Timestamp(t) for k, (t, _) in TEILEN.items()}
    return [z for k, a, b in aus for z in ([(k, a, schnitt[k]), (k, schnitt[k], b)] if k in schnitt and a < schnitt[k] < b else [(k, a, b)])]


glatt = lambda s: s.upper().replace("/", "").replace("-", "").replace(".", "").replace(" ", "")


def symbole() -> pd.DataFrame:
    """Je Kürzel, SEC-Nummer und Quartal: Zahl der Insider-Meldungen."""
    import requests

    p = w.ORT / "mf_symbole.parquet"
    if w.frisch(p, 40):
        return pd.read_parquet(p)

    def quartal(q: str) -> pd.DataFrame:
        for warten in (.3, 15, 40):
            time.sleep(warten)
            r = requests.get(FORM345.format(q), headers=w.sec_kopf(), timeout=300)
            if r.ok:
                break
        else:
            print(f"Insider {q}: HTTP {r.status_code}", flush=True)
            return pd.DataFrame(columns=["kuerzel", "cik", "n", "quartal"])
        s = pd.read_csv(zipfile.ZipFile(io.BytesIO(r.content)).open("SUBMISSION.tsv"), sep="\t", dtype=str, usecols=["ISSUERCIK", "ISSUERTRADINGSYMBOL"], quoting=3, on_bad_lines="skip").dropna()
        s = s.assign(kuerzel=s["ISSUERTRADINGSYMBOL"].map(glatt), cik=pd.to_numeric(s["ISSUERCIK"], errors="coerce")).dropna()
        return s.groupby(["kuerzel", "cik"]).size().rename("n").reset_index().assign(quartal=q)

    with ThreadPoolExecutor(2) as ex:
        a = pd.concat(ex.map(quartal, [f"{j}q{q}" for j in range(2009, 2027) for q in range(1, 5) if (j, q) <= (2026, 3)]), ignore_index=True)
    a["cik"] = a["cik"].astype("int64")
    p.parent.mkdir(parents=True, exist_ok=True)
    a.to_parquet(p)
    return a


def heute_kuerzel() -> dict[int, list[str]]:
    j = json.loads(w.holen("https://www.sec.gov/files/company_tickers.json", "mf_company_tickers.json", w.sec_kopf(), tage=7))
    aus: dict[int, list[str]] = {}
    for x in j.values():
        aus.setdefault(int(x["cik_str"]), []).append(x["ticker"])
    return aus


def stuecke(zeit: list[tuple], s: pd.DataFrame, heute: dict[int, list[str]]) -> list[dict]:
    """Jeden Zeitraum in Stücke mit derselben SEC-Nummer teilen. Maßgeblich ist je Quartal die Nummer mit den meisten Insider-Meldungen unter diesem Kürzel."""
    je = {k: g for k, g in s.groupby("kuerzel")}
    rueck = {glatt(t): c for c, ts in heute.items() for t in ts}
    aus = []
    for k, von, bis in zeit:
        if k in TEILEN and bis == pd.Timestamp(TEILEN[k][0]):
            aus.append({"kuerzel": k, "cik": TEILEN[k][1], "von": von, "bis": bis, "vorher": None})
            continue
        g = je.get(glatt(k))
        q = pd.period_range(von, min(bis - pd.Timedelta(days=1), ENDE + pd.Timedelta(days=31)), freq="Q")
        reihe = pd.Series(np.nan, q)
        if g is not None:
            m = g.sort_values(["n", "cik"]).drop_duplicates("quartal", keep="last").set_index("quartal")["cik"]
            m.index = pd.PeriodIndex([x.upper() for x in m.index], freq="Q")
            reihe = m.reindex(q).astype(float)
        if reihe.isna().all():
            c = NUMMERN.get(k) or rueck.get(glatt(k))
            aus.append({"kuerzel": k, "cik": c, "von": von, "bis": bis, "vorher": None})
            continue
        # Ausreißer von einem einzelnen Quartal zählen nicht, wenn davor und danach dieselbe andere Nummer steht
        r = reihe.dropna()
        for i in range(1, len(r) - 1):
            if r.iloc[i] != r.iloc[i - 1] and r.iloc[i - 1] == r.iloc[i + 1]:
                r.iloc[i] = r.iloc[i - 1]
        r = r.reindex(q).ffill().bfill()
        # Ein angebrochenes Quartal am Rand gehört zum Nachbarn: Nummern wechseln mitten im Quartal, unsere Zuordnung nicht
        if len(r) > 1 and r.iloc[0] != r.iloc[1] and (q[1].start_time - von).days < 85:
            r.iloc[0] = r.iloc[1]
        if len(r) > 1 and r.iloc[-1] != r.iloc[-2] and bis < ENDE and (bis - q[-1].start_time).days < 85:
            r.iloc[-1] = r.iloc[-2]
        anfang = [i for i in range(len(r)) if i == 0 or r.iloc[i] != r.iloc[i - 1]]
        for a, b in zip(anfang, anfang[1:] + [None]):
            aus.append({"kuerzel": k, "cik": int(r.iloc[a]), "von": von if a == 0 else q[a].start_time.normalize(), "bis": bis if b is None else q[b].start_time.normalize(), "vorher": None if a == 0 else int(r.iloc[a - 1])})
    return aus


def verbinden(st: list[dict], um: list[list[str]]) -> None:
    """Umbenennungen: Das neue Stück bekommt die Nummer des alten als Vorgänger, falls sie anders ist."""
    for tag, alt, neu in um:
        t = pd.Timestamp(tag)
        a = [x for x in st if x["kuerzel"] == alt and x["bis"] == t]
        b = [x for x in st if x["kuerzel"] == neu and x["von"] <= t < x["bis"]]
        if a and b and a[0]["cik"] != b[0]["cik"] and b[0]["vorher"] is None:
            b[0]["vorher"] = a[0]["cik"]
    for x in st:  # die neue Fox ist eine andere Firma als 21st Century Fox, ihre Berichte dürfen sich nicht mischen
        if x["kuerzel"] in ("FOX", "FOXA") and x["vorher"] == TEILEN["FOXA"][1]:
            x["vorher"] = None


# --- Bilanzen -----------------------------------------------------------------------------------------------------------

_schloss, _letzte = threading.Lock(), [0.0]


def _sec(url: str):
    import requests

    for warten in (0, 5, 30, 60):
        time.sleep(warten)
        with _schloss:  # höchstens rund sieben Anfragen in der Sekunde, erlaubt sind zehn
            time.sleep(max(0.0, _letzte[0] + .14 - time.time()))
            _letzte[0] = time.time()
        try:
            r = requests.get(url, headers=w.sec_kopf(), timeout=120)
        except requests.RequestException:
            continue
        if r.ok:
            return r.json()
        if r.status_code == 404:
            return None
    raise RuntimeError(f"SEC {url[-24:]}: keine Antwort")


def auszug(cik: int, j: dict | None) -> list[tuple]:
    out = []
    for raum in ("us-gaap", "dei"):
        f = ((j or {}).get("facts") or {}).get(raum) or {}
        for p in POSTEN:
            for einheit, werte in f.get(p, {}).get("units", {}).items():
                for e in werte if einheit in ("USD", "USD/shares", "shares") else []:
                    if e.get("form", "").startswith("10-") and e.get("val") is not None and e["filed"] >= e["end"]:
                        out.append((cik, p, e.get("start"), e["end"], e["filed"], float(e["val"])))
    return out


def fakten(ciks: list[int]) -> tuple[pd.DataFrame, dict[int, int]]:
    """Alle gebrauchten Posten je Firma und der Branchencode."""
    p, q = w.ORT / "mf_fakten.parquet", w.ORT / "mf_sic.json"
    if w.frisch(p, 40) and q.exists() and set(map(str, ciks)) <= set(json.loads(q.read_text())):
        return pd.read_parquet(p), {int(k): v for k, v in json.loads(q.read_text()).items()}

    def eine(c: int):
        s = _sec(f"https://data.sec.gov/submissions/CIK{c:010d}.json") or {}
        return c, int(s.get("sic") or 0), auszug(c, _sec(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c:010d}.json"))

    with ThreadPoolExecutor(6) as ex:
        alle = list(ex.map(eine, ciks))
    f = pd.DataFrame([t for _, _, x in alle for t in x], columns=["cik", "posten", "start", "ende", "eingereicht", "wert"]).drop_duplicates()
    for k in ("start", "ende", "eingereicht"):
        f[k] = pd.to_datetime(f[k], errors="coerce").astype("datetime64[ns]")
    p.parent.mkdir(parents=True, exist_ok=True)
    f.to_parquet(p)
    q.write_text(json.dumps({str(c): s for c, s, _ in alle}))
    return f, {c: s for c, s, _ in alle}


def zwoelf(d: dict[tuple[int, int], float]) -> tuple[float, int] | None:
    """Zwölf Monate aus Zeiträumen (Anfang, Ende) in Tagen: ein ganzes Jahr, sonst letztes Geschäftsjahr plus laufendes Jahr minus dieselben Monate im Vorjahr, sonst vier Quartale."""
    dauer = lambda k: k[1] - k[0] + 1
    for ende in sorted({k[1] for k in d if dauer(k) >= 80}, reverse=True)[:2]:
        hier = sorted((k for k in d if k[1] == ende and dauer(k) >= 80), key=dauer, reverse=True)
        for k in hier:
            if 350 <= dauer(k) <= 380:
                return d[k], ende
        for k in hier:
            if dauer(k) > 290:
                continue
            jahr = [x for x in d if abs(x[1] - (k[0] - 1)) <= 6 and 350 <= dauer(x) <= 380]
            davor = [x for x in d if abs(x[1] - (ende - 365)) <= 10 and abs(dauer(x) - dauer(k)) <= 12 and abs(x[0] - (k[0] - 365)) <= 14]
            if jahr and davor:
                a, b = max(jahr, key=lambda x: x[1]), min(davor, key=lambda x: abs(x[1] - (ende - 365)))
                return d[a] + d[k] - d[b], ende
        kette, e = [], ende
        for _ in range(4):
            x = [k for k in d if abs(k[1] - e) <= 4 and 80 <= dauer(k) <= 100]
            if not x:
                break
            kette.append(x[0])
            e = x[0][0] - 1
        if len(kette) == 4:
            return sum(d[k] for k in kette), ende
    return None


def _erste(t: dict, namen: list[str], seit: int) -> dict:
    aus: dict = {}
    for n in reversed(namen):
        aus.update({k: v for k, v in t.get(n, {}).items() if k[1] >= seit})
    return aus


def staende(f: pd.DataFrame) -> list[dict]:
    """Nach jeder Einreichung einer Firma: was man an diesem Tag über die letzten zwölf Monate wusste. f: Zeilen aus fakten() für eine Firma."""
    f = f.sort_values("eingereicht")
    tag = lambda s: (s - pd.Timestamp("1970-01-01")).dt.days
    a, e = tag(f["start"]).fillna(-1).astype(int).to_numpy(), tag(f["ende"]).astype(int).to_numpy()
    zeilen = list(zip(f["eingereicht"].to_numpy(), f["posten"], a, e, f["wert"]))
    t: dict[str, dict] = {}
    aus, i = [], 0
    while i < len(zeilen):
        heute = zeilen[i][0]
        while i < len(zeilen) and zeilen[i][0] == heute:
            _, p, s, z, v = zeilen[i]
            t.setdefault(p, {})[(int(s), int(z))] = v
            i += 1
        jetzt = int((pd.Timestamp(heute) - pd.Timestamp("1970-01-01")).days)
        seit = jetzt - 900
        gesamt: dict = {}
        for n in UMSATZ:
            for k, v in t.get(n, {}).items():
                if k[1] >= seit:
                    gesamt[k] = max(v, gesamt.get(k, v))
        umsatz = _erste(t, [WAREN], seit) | gesamt
        kosten = _erste(t, KOSTEN, seit)
        gemeldet = _erste(t, ["GrossProfit"], seit)
        roh = {k: umsatz[k] - v for k, v in kosten.items() if k in umsatz} | gemeldet
        g, r, dv = zwoelf(_erste(t, GEWINN, seit)), zwoelf(roh), zwoelf(_erste(t, DIVIDENDE, seit))
        verm = {k: v for k, v in t.get("Assets", {}).items() if k[1] >= seit}
        ak = _erste(t, AKTIEN, seit)
        if ak:
            neu = max(k[1] for k in ak)
            aktien = ak[max((k for k in ak if k[1] == neu), key=lambda k: k[0])]
        else:
            st = _erste(t, STUECK, seit)
            aktien = st[max(st, key=lambda k: k[1])] if st else np.nan
        # Gegenprobe: Gewinn je Aktie im Bericht gegen Gewinn durch Aktienzahl, beides im selben Zeitraum
        ge, je = _erste(t, GEWINN, seit), _erste(t, JE_AKTIE, seit)
        gemeinsam = [k for k in je if g and k[1] == g[1] and k in ge and k in ak and abs(je[k]) >= .05]  # nur der neueste Zeitraum: bei AIG passte ein altes Jahr nicht und sperrte die Aktie zwei Jahre lang
        passt = True
        if gemeinsam:
            k = max(gemeinsam, key=lambda k: (k[1], k[0]))
            passt = .5 < ge[k] / ak[k] / je[k] < 2 if ak[k] else False
        aus.append({"eingereicht": pd.Timestamp(heute), "gewinn": g[0] if g else np.nan, "stichtag": g[1] if g else -1, "roh": r[0] if r else np.nan, "stichtag_roh": r[1] if r else -1,
                    "vermoegen": verm[max(verm, key=lambda k: k[1])] if verm else np.nan, "stichtag_verm": max(k[1] for k in verm) if verm else -1, "aktien": aktien, "dividende": dv[0] if dv else 0.0, "passt": bool(passt), "selbst": bool(r and any(k[1] == r[1] for k in gemeldet))})
    return aus


# --- Kurse --------------------------------------------------------------------------------------------------------------

def yahoo(symbole_: list[str]) -> pd.DataFrame:
    """Eröffnung und Schluss (nur Splits), dazu bereinigter Schluss und Splits, lange Form."""
    import yfinance as yf

    p = w.ORT / "mf_yahoo.parquet"
    q = p.with_suffix(".json")
    if w.frisch(p, 25) and q.exists() and set(symbole_) <= set(json.loads(q.read_text())):
        return pd.read_parquet(p)
    teile = []

    def hole(liste: list[str]) -> set[str]:
        d = yf.download(liste, start=str(KURS_AB.date()), end=str((ENDE + pd.Timedelta(days=30)).date()), auto_adjust=False, actions=True, progress=False, threads=4, group_by="ticker")
        da = set()
        for k in liste:
            if k in d.columns.get_level_values(0):
                x = d[k].dropna(subset=["Close"])
                if len(x):
                    teile.append(pd.DataFrame({"tag": pd.DatetimeIndex(x.index).tz_localize(None).normalize(), "symbol": k, "o": x["Open"].to_numpy(float), "c": x["Close"].to_numpy(float), "a": x["Adj Close"].to_numpy(float), "split": x["Stock Splits"].fillna(0).to_numpy(float)}))
                    da.add(k)
        return da

    fehlt = set(symbole_)
    for runde in range(2):
        rest = sorted(fehlt)
        for i in range(0, len(rest), 60):
            fehlt -= hole(rest[i: i + 60])
            time.sleep(2)
        print(f"Yahoo Runde {runde + 1}: {len(symbole_) - len(fehlt)} von {len(symbole_)}", flush=True)
        if not fehlt:
            break
        time.sleep(20)
    a = pd.concat(teile, ignore_index=True)
    p.parent.mkdir(parents=True, exist_ok=True)
    a.to_parquet(p)
    q.write_text(json.dumps(sorted(symbole_)))
    return a


FORMEN = lambda k: {k, k.replace(".", "/"), k.replace(".", "-"), k.replace(".", ""), k.replace(".", " ")} if "." in k else {k}


def minuten(m: str, kuerzel: list[str]) -> pd.DataFrame:
    """Eröffnung, Schluss und Umsatz in Dollar je Tag, aus Minutenkerzen zwischen 9:30 und 16:00 Uhr New York."""
    import pyarrow.parquet as pq
    import requests

    p = w.ORT / "mf_kurse" / f"{m}.parquet"
    if p.exists() and set(kuerzel) <= set(json.loads(p.with_suffix(".json").read_text())):
        return pd.read_parquet(p)
    formen = {f: k for k in kuerzel for f in FORMEN(k)}
    with tempfile.NamedTemporaryFile(suffix=".parquet") as f:
        for versuch in range(4):
            time.sleep(8 * versuch)
            try:
                with requests.get(MINUTEN.format(m), stream=True, timeout=600) as r:
                    if r.status_code == 404:
                        return pd.DataFrame(columns=["tag", "kuerzel", "o", "c", "dollar"])
                    if not r.ok:
                        print(f"{m}: HTTP {r.status_code} {r.text[:120]!r}", flush=True)
                        continue
                    f.seek(0)
                    f.truncate()
                    for c in r.iter_content(2**20):
                        f.write(c)
                    f.flush()
                d = pq.read_table(f.name, columns=["timestamp", "ticker", "open", "close", "volume"], filters=[("ticker", "in", sorted(formen))]).to_pandas()
                break
            except (requests.RequestException, OSError) as e:
                print(f"{m}: {str(e)[:100]}", flush=True)
        else:
            raise RuntimeError(f"Minutenkurse {m} nicht geladen")
    z = pd.to_datetime(d["timestamp"], utc=True).dt.tz_convert("America/New_York")
    mi = z.dt.hour * 60 + z.dt.minute
    d = d.assign(tag=z.dt.tz_localize(None).dt.normalize(), z=z, kuerzel=d["ticker"].astype(str).map(formen), dollar=d["close"].astype(float) * d["volume"].astype(float))[(mi >= 570) & (mi < 960)].sort_values("z")
    d = d.groupby(["kuerzel", "tag"], as_index=False, observed=True).agg(o=("open", "first"), c=("close", "last"), dollar=("dollar", "sum"))[["tag", "kuerzel", "o", "c", "dollar"]]
    p.parent.mkdir(parents=True, exist_ok=True)
    d.to_parquet(p)
    p.with_suffix(".json").write_text(json.dumps(sorted(kuerzel)))
    return d


def rohkurse(zeit: list[tuple]) -> dict[str, pd.DataFrame]:
    """Unbereinigte Tageskurse aller Mitglieder rund um ihre Zeit im Index, auch der verschwundenen."""
    je: dict[str, set] = {}
    for k, von, bis in zeit:
        for m in pd.period_range(max(von - pd.Timedelta(days=430), KURS_AB), min(bis + pd.Timedelta(days=70), MITO_BIS), freq="M"):
            je.setdefault(str(m), set()).add(k)
    with ThreadPoolExecutor(3) as ex:
        a = pd.concat(ex.map(lambda m: minuten(m, sorted(je[m])), sorted(je)), ignore_index=True)
    a["tag"] = pd.to_datetime(a["tag"])
    # ab April 2026 nur noch Schlusskurse, für Firmen, die danach verschwunden sind
    spaet = sorted({k for k, _, bis in zeit if MITO_BIS < bis < pd.Timestamp("2100-01-01")})
    from .eindeckung import teile

    mc = teile("market_cap", 4, ["date", "close", "symbol"])
    mc = mc[mc["symbol"].isin(spaet)].assign(tag=lambda d: pd.to_datetime(d["date"])).query("tag > @MITO_BIS").drop_duplicates(["symbol", "tag"], keep="last")
    mc = pd.DataFrame({"tag": mc["tag"], "kuerzel": mc["symbol"], "o": np.nan, "c": mc["close"].astype(float), "dollar": np.nan})
    a = pd.concat([a, mc], ignore_index=True)
    return {k: x.drop_duplicates("tag").set_index("tag")[["o", "c", "dollar"]].sort_index() for k, x in a.groupby("kuerzel")}


VERHAELTNIS = np.array([1.5, 2, 3, 4, 5, 6, 7, 8, 10, 15, 20])


def splits_roh(c: pd.Series, st: list[dict], hand: dict[str, float]) -> tuple[pd.Series, list, list]:
    """Faktoren je Tag, mit denen der Kurs von gestern auf die Stückzahl von heute kommt. Ein Sprung ist nur dann ein Split, wenn die Aktienzahl in den Berichten mitgeht."""
    f, funde, offen = pd.Series(1.0, c.index), [], []
    q = c / c.shift(1)
    for tag, x in q[((q - 1).abs() > .2) | (q.notna() & q.index.isin(pd.DatetimeIndex(list(hand))))].items():
        s = str(tag.date())
        if s in hand:
            f[tag] = x if hand[s] == 0 else hand[s]
            funde.append((s, round(float(f[tag]), 4), "Hand"))
            continue
        vor = [z["aktien"] for z in st if z["eingereicht"] < tag and z["aktien"] > 0]
        nach = [z["aktien"] for z in st if z["eingereicht"] >= tag and z["aktien"] > 0][:3]
        k = min(np.r_[VERHAELTNIS, 1 / VERHAELTNIS], key=lambda k: abs(np.log(k * x)))
        if vor and nach and abs(np.log(k * x)) <= np.log(1.08 if max(k, 1 / k) < 2 else 1.15) and any(abs(np.log(n / vor[-1] / k)) <= np.log(1.15) for n in nach):
            f[tag] = 1 / k
            funde.append((s, round(float(1 / k), 4), "Split"))
        elif abs(x - 1) > .2:
            offen.append((s, round(float(x - 1), 3)))
    return f, funde, offen


def echt(v: float) -> bool:
    """Ein wirklicher Aktiensplit hat ein einfaches Verhältnis. Yahoo trägt auch Abspaltungen als Split ein, mit krummen Zahlen."""
    return any(abs(v * n - round(v * n)) < 1e-3 * n for n in (1, 2, 3, 4, 5, 10, 20)) or abs(1 / v - round(1 / v)) < 2e-3


def null_am(d: pd.DataFrame, tag: pd.Timestamp) -> pd.DataFrame:
    """Den bereinigten Kurs vor einem Tag so verschieben, dass dieser Tag null bringt."""
    i = d.index.get_loc(tag)
    a = d["a"].copy()
    a.iloc[:i] *= a.iloc[i] / a.iloc[i - 1]
    return d.assign(a=a)


class Kurse:
    """Bereinigte Kurse je Aktie auf einem Kalender. o, c: Eröffnung und Schluss mit Dividenden. rk: Kurs auf der heutigen Stückzahl. fak(tag): Splits nach diesem Tag."""

    def __init__(self, kal: pd.DatetimeIndex):
        self.kal, self.o, self.c, self.rk, self.sp, self.quelle, self.ende = kal, {}, {}, {}, {}, {}, {}

    def dazu(self, name: str, o: pd.Series, c: pd.Series, rk: pd.Series, sp: list[tuple], quelle: str) -> None:
        self.o[name], self.c[name], self.rk[name] = (x.reindex(self.kal).to_numpy(float) for x in (o, c, rk))
        self.sp[name] = sp  # Tag, Faktor auf die Aktienzahl, ob es ein wirklicher Split war
        self.quelle[name] = quelle
        da = np.flatnonzero(np.isfinite(self.c[name]))
        self.ende[name] = int(da[-1]) if len(da) else -1

    def stueckzahl(self, name: str, gemeldet: pd.Timestamp, heute: pd.Timestamp) -> float:
        """Faktor, der eine am Tag `gemeldet` gemeldete Aktienzahl auf die Stückzahl bringt, in der rk gerechnet ist."""
        f = 1.0
        for t, v, wirklich in self.sp[name]:
            if t > gemeldet and (t > heute or wirklich):
                f *= v
        return f


def passt_zusammen(y: pd.Series, r: pd.Series, von: pd.Timestamp, bis: pd.Timestamp) -> tuple[float, int]:
    """Gleichlauf der Tagesrenditen in der Zeit im Index. Einzelne Tage mit großem Abstand sind Splits und Abspaltungen, die nur Yahoo herausrechnet. Sie dürfen höchstens zwei Prozent der Tage sein."""
    x = pd.concat([y.pct_change(fill_method=None), r.pct_change(fill_method=None)], axis=1).loc[: min(bis, MITO_BIS)].dropna()
    drin = x.loc[von:]
    x = drin if len(drin) >= 40 else x.loc[von - pd.Timedelta(days=400):]
    gut = (x.iloc[:, 0] - x.iloc[:, 1]).abs() < .08
    if len(x) < 40 or gut.mean() < .98:
        return (np.nan if len(x) < 40 else 0.0), len(x)
    return float(x[gut].corr().iloc[0, 1]), len(x)


def laden() -> dict:
    """Alles zusammen. Gibt Kalender, Stücke mit Kursname, Kurse, Bilanzstände, Branchen und einen Bericht zur Datenlage."""
    l = json.loads(LISTE.read_text())
    zeit = zeitraeume(l)
    s, heute = symbole(), heute_kuerzel()
    st = stuecke(zeit, s, heute)
    verbinden(st, l["umbenannt"])
    bericht: dict = {"zeitraeume": len(zeit), "stuecke": len(st), "ohne_cik": sorted({x["kuerzel"] for x in st if x["cik"] is None})}
    ciks = sorted({c for x in st for c in (x["cik"], x["vorher"]) if c})
    f, sic = fakten(ciks)
    je = {c: g for c, g in f.groupby("cik")}
    stand = {c: staende(g) for c, g in je.items()}
    print(f"{len(zeit)} Zeiträume, {len(st)} Stücke, {len(ciks)} Firmen, {len(f)} Bilanzwerte", flush=True)

    roh = rohkurse(zeit)
    neu = {alt: (n, pd.Timestamp(t)) for t, alt, n in l["umbenannt"]}
    kandidaten = {}
    for i, x in enumerate(st):
        k = [t for t in heute.get(x["cik"], [])] if x["cik"] else []
        letzter, schritte = x["kuerzel"], 0
        while letzter in neu and schritte < 6:
            letzter, schritte = neu[letzter][0], schritte + 1
        kandidaten[i] = list(dict.fromkeys(k + [x["kuerzel"].replace(".", "-"), letzter.replace(".", "-")]))
    y = yahoo(sorted({k for v in kandidaten.values() for k in v} | {"SPY"}))
    yj = {k: g.drop_duplicates("tag").set_index("tag").sort_index() for k, g in y.groupby("symbol")}
    kal = yj["SPY"].index
    K = Kurse(kal)

    def rein_yahoo(sym: str) -> str:
        if sym not in K.c:
            d = yj[sym]
            if sym in YAHOO_FALSCH:
                d = null_am(d, pd.Timestamp(YAHOO_FALSCH[sym]))
            K.dazu(sym, d["o"] * d["a"] / d["c"], d["a"], d["c"], [(t, float(v), echt(float(v))) for t, v in d["split"].items() if v not in (0, 1)], "yahoo")
        return sym

    rein_yahoo("SPY")
    fremd, geprueft, ungeprueft, abgelehnt = [], 0, [], []
    for i, x in enumerate(st):
        r, best = roh.get(x["kuerzel"]), None
        for sym in kandidaten[i]:
            if sym not in yj:
                continue
            c, n = passt_zusammen(yj[sym]["a"], r["c"], x["von"], x["bis"]) if r is not None else (np.nan, 0)
            hier = yj[sym]["a"].loc[x["von"]: min(x["bis"] - pd.Timedelta(days=1), ENDE)]
            soll = kal[(kal >= x["von"]) & (kal < min(x["bis"], ENDE + pd.Timedelta(days=1)))]
            if len(soll) and len(hier) < .95 * len(soll):
                continue
            if np.isfinite(c) and c < .95:
                abgelehnt.append((x["kuerzel"], sym, round(c, 3), n))
            if np.isfinite(c) and c >= .95 and (best is None or c > best[1]):
                best = (sym, c)
            elif not np.isfinite(c) and best is None and x["cik"] and sym in heute.get(x["cik"], []):
                best = (sym, 0.0)
        if best:
            x["name"] = rein_yahoo(best[0])
            geprueft += best[1] > 0
            if best[1] == 0:
                ungeprueft.append(x["kuerzel"])
        else:
            fremd.append(i)

    # Umbenannt nach dem Ende der Minutenkurse: Was der Vorgänger unter demselben Namen schon bestanden hat, gilt weiter
    for tag, alt, n_ in l["umbenannt"]:
        t = pd.Timestamp(tag)
        a = [x for x in st if x["kuerzel"] == alt and x["bis"] == t and x.get("name")]
        b = [i for i in fremd if st[i]["kuerzel"] == n_ and st[i]["von"] == t and t > MITO_BIS]
        if a and b and len(yj[a[0]["name"]]["a"].loc[t: min(st[b[0]]["bis"], ENDE)]) > 0:
            st[b[0]]["name"] = a[0]["name"]
            fremd.remove(b[0])

    # Was Yahoo nicht hat: Minutenkurse, über Umbenennungen hinweg aneinandergehängt
    gruppe: dict[int, int] = {i: i for i in fremd}

    def wurzel(i: int) -> int:
        while gruppe[i] != i:
            i = gruppe[i]
        return i

    vergeben: set[int] = set()
    for b in fremd:
        for a in fremd:  # jeder Vorgänger und jeder Nachfolger nur einmal, sonst liefen zwei Aktiengattungen (DISCA, DISCK) in eine Reihe
            xa, xb = st[a], st[b]
            if a != b and a not in vergeben and xa["bis"] == xb["von"] and ((xa["cik"] == xb["cik"] and xa["cik"]) or [str(xa["bis"].date()), xa["kuerzel"], xb["kuerzel"]] in l["umbenannt"] or (xa["kuerzel"] == xb["kuerzel"] and xb["vorher"] == xa["cik"])):
                gruppe[wurzel(b)] = wurzel(a)
                vergeben.add(a)
                break
    spruenge, splits, leer = {}, {}, []
    for w0 in sorted({wurzel(i) for i in fremd}):
        glieder = sorted((st[i] for i in fremd if wurzel(i) == w0), key=lambda x: x["von"])
        teile = []
        for j, x in enumerate(glieder):
            r = roh.get(x["kuerzel"])
            if r is None:
                continue
            a = pd.Timestamp("1900-01-01") if j == 0 else x["von"]
            b = glieder[j + 1]["von"] if j < len(glieder) - 1 else min((z["von"] for z in st if z["kuerzel"] == x["kuerzel"] and z["cik"] != x["cik"] and 0 <= (z["von"] - x["bis"]).days <= 40), default=pd.Timestamp("2100-01-01"))  # danach gehört das Kürzel einer anderen Firma
            teile.append(r[(r.index >= a) & (r.index < b)])
        d = pd.concat(teile) if teile else pd.DataFrame(columns=["o", "c", "dollar"], index=pd.DatetimeIndex([]), dtype=float)
        # nur das zusammenhängende Stück rund um die Zeit im Index, danach kann das Kürzel einer anderen Firma gehören
        da = d.index[d["c"].notna()]
        drin = da[(da >= glieder[0]["von"] - pd.Timedelta(days=7)) & (da < glieder[-1]["bis"])]
        if not len(drin):
            leer += [x["kuerzel"] for x in glieder]
            continue
        lage = pd.Series(np.searchsorted(kal, da), da)
        bruch = [t for t, n in lage.diff().items() if n > 10]
        a = max([t for t in bruch if t <= drin[0]], default=da[0])
        b = min([t for t in bruch if t > drin[-1]], default=pd.Timestamp("2100-01-01"))
        d = d[(d.index >= a) & (d.index < b)]
        name = "~" + glieder[-1]["kuerzel"]
        while name in K.c:
            name += "'"
        alle = sorted((z for x in glieder for z in stand.get(x["cik"], [])), key=lambda z: z["eingereicht"])
        hand = {t: v for x in glieder for t, v in HAND.get(x["kuerzel"], {}).items()}
        fak, funde, offen = splits_roh(d["c"], alle, hand)
        # auf die letzte Stückzahl bringen, dann Dividenden schätzen: gezahlte Dividenden der letzten zwölf Monate durch Börsenwert, jeden Tag ein kleines Stück
        spaeter = fak[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
        rk = d["c"] * spaeter
        o = (d["o"].where(d["o"].notna(), d["c"].shift(1) * fak)) * spaeter
        von_hand = {t for t, _, art in funde if art == "Hand"}
        sp = [(t, 1 / float(v), str(t.date()) not in von_hand) for t, v in fak.items() if v != 1]
        gem = [z["eingereicht"] for z in alle]
        rendite = np.zeros(len(d))
        for n, t in enumerate(d.index):
            z = alle[bisect_right(gem, t) - 1] if gem and gem[0] <= t else None
            if z and z["passt"] and np.isfinite(z["aktien"]) and z["aktien"] > 0 and z["dividende"] > 0:
                an = z["aktien"] * float(np.prod([v for u, v, wirklich in sp if u > z["eingereicht"] and (u > t or wirklich)]))
                if an * rk.iloc[n] >= 5e8:  # darunter ist die Aktienzahl meist in Tausend gemeldet
                    rendite[n] = min(.12, z["dividende"] / (an * rk.iloc[n])) / 252
        zu = np.cumprod(1 + rendite)
        K.dazu(name, o * np.r_[1.0, zu[:-1]], rk * zu, rk, sp, "minuten")
        for x in glieder:
            x["name"] = name
        if funde:
            splits[name] = funde
        if offen:
            spruenge[name] = offen
    for x in st:
        x.setdefault("name", None)
    bericht |= {"yahoo_geprueft": int(geprueft), "yahoo_ungeprueft": sorted(set(ungeprueft)), "minuten": sorted(k for k, q in K.quelle.items() if q == "minuten"), "ohne_kurs": sorted(set(leer)), "splits": splits, "spruenge": spruenge, "abgelehnt": abgelehnt}
    return {"liste": l, "zeit": zeit, "stuecke": st, "kurse": K, "stand": stand, "sic": sic, "kal": kal, "bericht": bericht, "roh": roh}


# --- Branchen nach Fama und French (12) ---------------------------------------------------------------------------------

FF12 = [("Verbrauch", [(100, 999), (2000, 2399), (2700, 2749), (2770, 2799), (3100, 3199), (3940, 3989)]), ("Gebrauch", [(2500, 2519), (2590, 2599), (3630, 3659), (3710, 3711), (3714, 3714), (3716, 3716), (3750, 3751), (3792, 3792), (3900, 3939), (3990, 3999)]),
        ("Industrie", [(2520, 2589), (2600, 2699), (2750, 2769), (3000, 3099), (3200, 3569), (3580, 3629), (3700, 3709), (3712, 3713), (3715, 3715), (3717, 3749), (3752, 3791), (3793, 3799), (3830, 3839), (3860, 3899)]), ("Energie", [(1200, 1399), (2900, 2999)]),
        ("Chemie", [(2800, 2829), (2840, 2899)]), ("Technik", [(3570, 3579), (3660, 3692), (3694, 3699), (3810, 3829), (7370, 7379)]), ("Telekom", [(4800, 4899)]), ("Versorger", [(4900, 4949)]), ("Handel", [(5000, 5999), (7200, 7299), (7600, 7699)]),
        ("Gesundheit", [(2830, 2839), (3693, 3693), (3840, 3859), (8000, 8099)]), ("Finanzen", [(6000, 6999)])]


def branche(sic: int) -> str:
    return next((n for n, r in FF12 if any(a <= sic <= b for a, b in r)), "Übrige")
