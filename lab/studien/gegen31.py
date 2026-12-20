"""Gegenrechnung zu Studie 31 (Insider): gezielte Insider-Käufe kaufen, gezielte Verkäufe leer verkaufen.

Nur nach REGELN.md, Nr. 31, die Split-Korrektur nach Nr. 29. Eigener Code, keine anderen Studien-Module.
"""
from __future__ import annotations

import io
import re
import zipfile

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w

SEC = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{j}q{q}_form345.zip"
KURSE = "https://huggingface.co/datasets/syncster-data/historical-market-data/resolve/main/data/other/market_cap/part-{i:04d}.parquet"
TEILE = 4
ERSTES, LETZTES = (2006, 1), (2026, 1)  # 2026q2 ist noch nicht veröffentlicht
BILDUNG = ("2016-01", "2026-06")  # Bildungsmonate laut Regel
HALB = "2021-05"  # erster Rendite-Monat der zweiten Hälfte
AB = pd.Timestamp("2016-01-01")  # früheste Meldung, die ins Depot kommt
KOSTEN, LEIHE = 1e-3, .01
MIN_KURS, MIN_WERT, GROSS, MIN_N = 5.0, 5e8, 2e9, 5
FAKTOREN = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"]
K = np.array([2, 3, 4, 5, 8, 10, 15, 20, 1.5])
K = np.r_[K, 1 / K]  # Splits und umgekehrte Splits
VON_TAG, BIS_TAG = int(np.datetime64("2015-12-01", "D").astype("int64")), int(np.datetime64("2026-12-31", "D").astype("int64"))
BEKANNT = {"AAPL": ("2020-08-31", 4), "TSLA": ("2020-08-31", 5), "NVDA": ("2024-06-10", 10), "AMZN": ("2022-06-06", 20), "GOOGL": ("2022-07-18", 20)}


# --- SEC-Meldungen -----------------------------------------------------------------------------------------------------

def quartale() -> list[tuple[int, int]]:
    (j, q), out = ERSTES, []
    while (j, q) <= LETZTES:
        out.append((j, q))
        j, q = (j + 1, 1) if q == 4 else (j, q + 1)
    return out


def tsv(z: zipfile.ZipFile, name: str, spalten: list[str]) -> tuple[pd.DataFrame, int]:
    """Tabelle aus dem SEC-Zip, alles als Text, Anführungszeichen nicht ausgewertet. Dazu die Zahl verlorener Zeilen."""
    datei = next(n for n in z.namelist() if n.upper().rsplit("/", 1)[-1] == name)
    roh = z.read(datei)
    d = pd.read_csv(io.BytesIO(roh), sep="\t", dtype=str, quoting=3, keep_default_na=False, encoding="latin1",
                    on_bad_lines="skip", usecols=lambda c: c.strip().upper() in spalten)
    d.columns = [c.strip().upper() for c in d.columns]
    if fehlt := set(spalten) - set(d.columns):
        raise RuntimeError(f"{name}: Spalten fehlen: {sorted(fehlt)}")
    zeilen = roh.count(b"\n") + (not roh.endswith(b"\n")) - 1
    return d.reset_index(drop=True), max(0, zeilen - len(d))


def mit_nummer(d: pd.DataFrame) -> pd.DataFrame:
    """Nur Zeilen mit gültiger Accession-Nummer, als ganze Zahl in Spalte acc."""
    s = d["ACCESSION_NUMBER"].str.strip()
    ok = s.str.fullmatch(r"\d{10}-\d{2}-\d{6}").to_numpy(bool)
    d = d[ok].copy()
    d["acc"] = s[ok].str.replace("-", "", regex=False).astype("int64").to_numpy()
    return d.reset_index(drop=True)


def datum(s: pd.Series) -> pd.Series:
    """SEC-Datum wie 31-MAR-2016, notfalls 2016-03-31."""
    s = s.str.strip()
    d = pd.to_datetime(s, format="%d-%b-%Y", errors="coerce")
    rest = d.isna() & s.ne("")
    if rest.any():
        d = d.where(~rest, pd.to_datetime(s.where(rest, ""), format="%Y-%m-%d", errors="coerce"))
        rest = d.isna() & s.ne("")
        if rest.any():
            d = d.where(~rest, pd.to_datetime(s.where(rest, ""), format="mixed", errors="coerce"))
    d = d.where((d.dt.year >= 1900) & (d.dt.year <= 2100))  # Tippfehler wie 13-NOV-0019 werden leer
    return d.astype("datetime64[ns]")


def quartal(b: bytes) -> dict:
    """Ein Quartals-Zip: Geschäfte je Meldung (ab AB), Melder je Meldung, Handelsmonate je Melder und Zählungen."""
    z = zipfile.ZipFile(io.BytesIO(b))
    sub, v1 = tsv(z, "SUBMISSION.TSV", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERTRADINGSYMBOL"])
    own, v2 = tsv(z, "REPORTINGOWNER.TSV", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP"])
    tr, v3 = tsv(z, "NONDERIV_TRANS.TSV", ["ACCESSION_NUMBER", "NONDERIV_TRANS_SK", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES",
                                         "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"])
    oft = lambda x: x.str.strip().value_counts().head(6).to_dict()
    proben = {"formular": oft(sub["DOCUMENT_TYPE"]), "rolle": oft(own["RPTOWNER_RELATIONSHIP"]), "code": oft(tr["TRANS_CODE"]),
              "meldetag": sub["FILING_DATE"].head(3).tolist(), "handelstag": tr["TRANS_DATE"].head(3).tolist()}
    n0 = len(sub) + len(own) + len(tr)
    sub, own, tr = mit_nummer(sub), mit_nummer(own), mit_nummer(tr)
    ungueltig = n0 - len(sub) - len(own) - len(tr)
    sub = sub[sub["DOCUMENT_TYPE"].str.strip().eq("4").to_numpy(bool)]
    sub = pd.DataFrame({"acc": sub["acc"], "fdatum": datum(sub["FILING_DATE"]), "symbol": sub["ISSUERTRADINGSYMBOL"].str.strip().str.upper()})
    sub = sub.dropna(subset=["fdatum"]).drop_duplicates("acc")

    rel = own["RPTOWNER_RELATIONSHIP"].str.lower().str.replace(" ", "", regex=False)
    hat = {r: rel.str.contains(r, regex=False).to_numpy(bool) for r in ("director", "officer", "tenpercent", "10%", "10percent", "other")}
    hat["tenpercent"] = hat.pop("tenpercent") | hat.pop("10%") | hat.pop("10percent")
    ok = hat["director"] | hat["officer"] | hat["tenpercent"]
    cik = pd.to_numeric(own["RPTOWNERCIK"].str.strip(), errors="coerce").to_numpy()
    own = pd.DataFrame({"acc": own["acc"].to_numpy()[ok & ~np.isnan(cik)], "cik": cik[ok & ~np.isnan(cik)].astype("int64")})
    own = own[own["acc"].isin(sub["acc"])].drop_duplicates()

    code = tr["TRANS_CODE"].str.strip().str.upper()
    preis = pd.to_numeric(tr["TRANS_PRICEPERSHARE"].str.strip(), errors="coerce")
    stueck = pd.to_numeric(tr["TRANS_SHARES"].str.strip(), errors="coerce")
    m = (code.isin(["P", "S"]) & (preis > 0) & tr["acc"].isin(sub["acc"]) & tr["acc"].isin(own["acc"])).to_numpy(bool)
    ad = tr["TRANS_ACQUIRED_DISP_CD"].str.strip().str.upper()
    widerspruch = int(((code.eq("P") & ad.eq("D")) | (code.eq("S") & ad.eq("A"))).to_numpy(bool)[m].sum())
    g = pd.DataFrame({"acc": tr["acc"].to_numpy()[m], "sk": tr["NONDERIV_TRANS_SK"].str.strip().to_numpy()[m], "kauf": code.eq("P").to_numpy(bool)[m],
                      "tdatum": datum(tr["TRANS_DATE"][m]).to_numpy(), "usd": (stueck * preis).fillna(0).to_numpy()[m]})
    g = g.drop_duplicates(["acc", "sk"]).merge(sub, on="acc")

    gut = g["tdatum"].notna() & (g["tdatum"] <= g["fdatum"]) & (g["tdatum"] >= pd.Timestamp("1990-01-01"))
    h = g.loc[gut, ["acc", "tdatum", "fdatum"]].merge(own, on="acc")
    h = pd.DataFrame({"cik": h["cik"], "ym": h["tdatum"].dt.year * 12 + h["tdatum"].dt.month - 1, "fdatum": h["fdatum"]})
    hist = h.groupby(["cik", "ym"], as_index=False)["fdatum"].min()

    ab = (g["fdatum"] >= AB).to_numpy(bool)
    g = g[ab]
    a = g.assign(kauf_usd=np.where(g["kauf"], g["usd"], 0.0), verk_usd=np.where(g["kauf"], 0.0, g["usd"])).groupby("acc", as_index=False).agg(
        fdatum=("fdatum", "first"), symbol=("symbol", "first"), kauf=("kauf_usd", "sum"), verk=("verk_usd", "sum"))
    zahl = {"form4": len(sub), "geschaefte": len(g) + int((~ab).sum()), "kaeufe": int(g["kauf"].sum()), "widerspruch_code": widerspruch,
            "verlorene_zeilen": v1 + v2 + v3 + ungueltig, "ohne_handelstag": int((~gut).sum()), "melder_zeilen": int(len(ok)),
            "director": int(hat["director"].sum()), "officer": int(hat["officer"].sum()), "zehn_prozent": int(hat["tenpercent"].sum()),
            "nur_other": int((hat["other"] & ~ok).sum())}
    zahl["handelstag_gelesen"] = int(gut.sum())
    zahl["ohne_betrag"] = int((g["usd"] <= 0).sum())
    return {"gesch": a, "melder": own[own["acc"].isin(a["acc"])], "hist": hist, "zahl": zahl, "proben": proben}


def insider() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict, list[str]]:
    teile, fehlend, zahl, kopf = [], [], {}, w.sec_kopf()
    for j, q in quartale():
        if len(fehlend) > 4:
            raise RuntimeError(f"SEC: zu viele Quartale fehlen: {fehlend}")
        try:
            b = w.holen(SEC.format(j=j, q=q), f"sec_insider_{j}q{q}.zip", kopf, tage=60)
        except Exception as e:  # noqa: BLE001
            print(f"SEC {j}q{q}: {str(e)[:100]}", flush=True)
            fehlend.append(f"{j}q{q}")
            continue
        x = quartal(b)
        del b
        if not teile:  # früh abbrechen, wenn das Format nicht passt
            z = x["zahl"]
            print(f"SEC {j}q{q}: {x['proben']} {z}", flush=True)
            if not (z["form4"] > 0 and z["director"] + z["officer"] + z["zehn_prozent"] > 0 and z["geschaefte"] > 0 and z["handelstag_gelesen"] > .9 * z["geschaefte"]):
                raise RuntimeError(f"SEC-Format unerwartet: {z}")
        teile.append(x)
        for k, v in x["zahl"].items():
            zahl[k] = zahl.get(k, 0) + v
        if q == 4 or (j, q) == LETZTES:
            print(f"SEC bis {j}q{q}: {zahl['geschaefte']} Geschäfte, {zahl['verlorene_zeilen']} verlorene Zeilen", flush=True)
    gesch = pd.concat([x["gesch"] for x in teile], ignore_index=True).drop_duplicates("acc")
    melder = pd.concat([x["melder"] for x in teile], ignore_index=True).drop_duplicates()
    hist = pd.concat([x["hist"] for x in teile], ignore_index=True).groupby(["cik", "ym"], as_index=False)["fdatum"].min()
    return gesch, melder, hist, zahl, fehlend


def einteilung(hist: pd.DataFrame, jahre: list[int]) -> pd.DataFrame:
    """Je Jahr Y und Melder: st 1 = gezielt, 2 = Routine. Handelstag in Y−3 bis Y−1, gemeldet vor dem 1. Februar Y."""
    out = []
    for Y in jahre:
        s = hist[(hist["ym"] // 12 >= Y - 3) & (hist["ym"] // 12 <= Y - 1) & (hist["fdatum"] < pd.Timestamp(Y, 2, 1))]
        x = pd.DataFrame({"cik": s["cik"].to_numpy(), "j": (s["ym"] // 12).to_numpy(), "m": (s["ym"] % 12).to_numpy()}).drop_duplicates()
        jahre_n = x.groupby("cik")["j"].nunique()
        drei = jahre_n.index[jahre_n == 3].to_numpy()
        mon = x.groupby(["cik", "m"])["j"].nunique()
        routine = np.unique(mon[mon == 3].index.get_level_values(0).to_numpy())
        out.append(pd.DataFrame({"jahr": Y, "cik": drei, "st": np.where(np.isin(drei, routine), 2, 1)}))
    return pd.concat(out, ignore_index=True)


def signale(gesch: pd.DataFrame, melder: pd.DataFrame, status: pd.DataFrame, art: str) -> pd.DataFrame:
    """Je Meldemonat und Kürzel: gekaufte minus verkaufte Dollar, aus gezielten, Routine- oder allen Meldungen.

    Mehrere Melder: gezielt, wenn mindestens einer gezielt ist und keiner Routine (Routine spiegelbildlich).
    """
    g = gesch
    if art != "alle":
        m = melder.merge(g[["acc", "fdatum"]], on="acc")
        m["jahr"] = m["fdatum"].dt.year
        m = m.merge(status, on=["jahr", "cik"], how="left")
        f = m.assign(gz=m["st"].eq(1), rt=m["st"].eq(2)).groupby("acc")[["gz", "rt"]].any()
        wahl = f.index[f["gz"] & ~f["rt"]] if art == "gezielt" else f.index[f["rt"] & ~f["gz"]]
        g = g[g["acc"].isin(wahl)]
    g = g.assign(monat=g["fdatum"].dt.to_period("M"), netto=g["kauf"] - g["verk"])
    return g.groupby(["monat", "symbol"], as_index=False)["netto"].sum()


# --- Kurse -------------------------------------------------------------------------------------------------------------

def stammaktie(s: str) -> bool:
    """Kürzel aus 1 bis 5 Buchstaben, ohne Optionsscheine, Rechte und Einheiten (fünfter Buchstabe W, R, U)."""
    return bool(re.fullmatch(r"[A-Z]{1,5}", s)) and not (len(s) == 5 and s[-1] in "WRU")


def tage(spalte) -> np.ndarray:
    """Datumsspalte aus Parquet als Tage seit 1970."""
    import pyarrow as pa

    if pa.types.is_dictionary(spalte.type):
        spalte = spalte.cast(spalte.type.value_type)
    if pa.types.is_date(spalte.type):
        return spalte.cast(pa.date32()).to_numpy().astype("datetime64[D]").astype("int64")
    s = spalte.to_pandas()
    if not pd.api.types.is_datetime64_any_dtype(s):
        s = pd.to_datetime(s.astype(str).str[:10], format="%Y-%m-%d", errors="coerce")
    if getattr(s.dt, "tz", None) is not None:
        s = s.dt.tz_convert(None)
    return s.astype("datetime64[ns]").to_numpy().astype("datetime64[D]").astype("int64")


class Kurse:
    """Tageskurse je Kürzel, sortiert nach Kürzel und Tag, mit Split-Korrektur nach Nr. 29. Sparsam mit Speicher (rund 25 Mio. Zeilen)."""

    def __init__(self, namen: np.ndarray, g: np.ndarray, tag: np.ndarray, close: np.ndarray, shares: np.ndarray, mcap: np.ndarray):
        g, tag = g.astype("int32"), tag.astype("int32")
        o = np.lexsort((tag, g))  # stabil: bei doppelten Zeilen bleibt die spätere
        gs, ts = g[o], tag[o]
        doppelt = np.r_[(gs[1:] == gs[:-1]) & (ts[1:] == ts[:-1]), False]
        del gs, ts
        self.doppelt = int(doppelt.sum())
        o = o[~doppelt]
        del doppelt
        self.namen, self.nummer = namen, {n: i for i, n in enumerate(namen)}
        self.g, self.tag, self.close, self.shares, self.mcap = g[o], tag[o], close[o].astype(float), shares[o].astype("float32"), mcap[o].astype(float)
        del o
        n = len(self.g)
        neu = np.empty(n, bool)
        neu[:1], neu[1:] = True, self.g[1:] != self.g[:-1]
        self.start = np.flatnonzero(neu)
        self.ende = np.r_[self.start[1:], n] - 1
        self.r, self.splits, self.spruenge = self.renditen(neu)
        lg = np.log1p(self.r)
        np.cumsum(lg, out=lg)
        lg -= np.repeat(lg[self.start], np.diff(np.r_[self.start, n]))
        self.idx = np.exp(lg)
        del lg, neu
        self.key = self.g.astype("int64") * 100_000 + self.tag
        self.letzter = np.full(len(namen), -1, "int64")
        self.letzter[self.g[self.ende]] = self.tag[self.ende]
        t0 = int(self.tag.min())
        zahl = np.bincount(self.tag - t0)
        tage_ = np.flatnonzero(zahl) + t0
        zahl = zahl[zahl > 0]
        self.handelstage = tage_[zahl >= .5 * pd.Series(zahl).rolling(21, center=True, min_periods=1).median().to_numpy()]

    def renditen(self, neu: np.ndarray) -> tuple[np.ndarray, list, int]:
        """Tagesrenditen aus Schlusskursen. Sprung ab 30 % mit üblichem Verhältnis (3 %) und passender Aktienzahl in 130 Tagen (15 %) ist ein Split."""
        c, sh, n = self.close, self.shares, len(self.close)
        r = np.empty(n)
        r[0] = 1.0
        np.divide(c[1:], c[:-1], out=r[1:])
        r[neu] = 1.0
        kand = np.flatnonzero((r <= .7) | (r >= 1.3))
        r -= 1
        pos = np.where(np.isfinite(sh) | neu, np.arange(n), 0)
        np.maximum.accumulate(pos, out=pos)
        basis_alle = sh[pos[np.maximum(kand - 1, 0)]].astype(float)
        del pos
        ende = self.ende[np.searchsorted(self.start, kand, side="right") - 1]
        splits = []
        for i, basis, e in zip(kand, basis_alle, ende):
            q = r[i] + 1
            f = np.abs(q * K - 1)
            k = K[f.argmin()]
            if f.min() > .03 or not basis > 0:
                continue
            fenster = sh[i: min(i + 130, e + 1)].astype(float)
            if np.any(np.abs(fenster / (basis * k) - 1) <= .15):
                r[i] = q * k - 1
                splits.append((int(self.g[i]), int(self.tag[i]), float(k)))
        return r, splits, len(kand)

    def wert(self, g: np.ndarray, tag: int) -> np.ndarray:
        """Split-bereinigter Kursindex am letzten Tag bis tag (nach dem Ende des Handels bleibt der letzte Kurs)."""
        p = np.searchsorted(self.key, g.astype("int64") * 100_000 + tag, side="right") - 1
        ok = (p >= 0) & (self.g[np.maximum(p, 0)] == g)
        return np.where(ok, self.idx[np.maximum(p, 0)], np.nan)

    def stand(self, tag: int) -> pd.DataFrame:
        """Alle Kürzel mit Kurs an diesem Tag."""
        i = np.flatnonzero(self.tag == tag)
        return pd.DataFrame({"g": self.g[i].astype("int64"), "close": self.close[i], "mcap": self.mcap[i]})


def kurse_laden() -> tuple[Kurse, list[str]]:
    import pyarrow as pa
    import pyarrow.parquet as pq

    teile, hinweise, schlecht = [], [], 0
    for i in range(TEILE):
        b = w.holen(KURSE.format(i=i), f"syncster_market_cap_{i}.parquet", tage=30)
        t = pq.read_table(io.BytesIO(b), columns=["date", "close", "shares", "market_cap", "symbol"])
        del b
        col = t.column("symbol")
        if pa.types.is_dictionary(col.type):
            col = col.cast(col.type.value_type)
        sym = pd.Series(col.combine_chunks().dictionary_encode().to_pandas())
        del col
        norm = pd.Index(sym.cat.categories.astype(str)).str.strip().str.upper().to_numpy(dtype=object)
        uniq, inv = np.unique(norm, return_inverse=True)
        ok_cat = np.array([stammaktie(x) for x in uniq], bool)[inv]
        codes = sym.cat.codes.to_numpy()
        del sym
        tg = tage(t.column("date"))
        close = t.column("close").cast(pa.float64()).to_numpy()
        ok = (codes >= 0) & ok_cat[np.maximum(codes, 0)] & (tg >= VON_TAG) & (tg <= BIS_TAG)
        gut = np.isfinite(close) & (close > 0)
        schlecht += int((ok & ~gut).sum())
        ok &= gut
        teile.append((uniq, inv[codes[ok]].astype("int32"), tg[ok].astype("int32"), close[ok], t.column("shares").cast(pa.float64()).to_numpy()[ok].astype("float32"),
                      t.column("market_cap").cast(pa.float64()).to_numpy()[ok]))
        print(f"Kurse Teil {i}: {t.num_rows} Zeilen, {int(ok.sum())} Stammaktien-Zeilen", flush=True)
        del t, tg, close, codes, ok, gut
    namen = np.unique(np.concatenate([x[0] for x in teile]))
    g = np.concatenate([np.searchsorted(namen, x[0]).astype("int32")[x[1]] for x in teile])
    tg, close, shares, mcap = (np.concatenate([x[j] for x in teile]) for j in range(2, 6))
    del teile
    if schlecht:
        hinweise.append(f"{schlecht} Kurszeilen ohne gültigen Schlusskurs weggelassen.")
    v = np.isfinite(shares) & np.isfinite(mcap) & (mcap > 0)
    faktor = 10.0 ** np.round(np.log10(np.median(close[v] * shares[v] / mcap[v]))) if v.any() else 1.0
    del v
    if faktor != 1:
        mcap *= faktor
        hinweise.append(f"Börsenwert in den Kursdaten mit {faktor:g} multipliziert, damit er Kurs mal Aktienzahl entspricht.")
    # Nur Kürzel, die an irgendeinem Tag Kurs ab 5 Dollar und Börsenwert ab 500 Mio. hatten: Die anderen können nie zugelassen sein, das spart Speicher.
    n_alle, n_kuerzel = len(g), len(np.unique(g))
    gross = np.zeros(len(namen), bool)
    gross[np.unique(g[(close >= MIN_KURS) & (mcap >= MIN_WERT)])] = True
    b = gross[g]
    g, tg, close, shares, mcap = g[b], tg[b], close[b], shares[b], mcap[b]
    del b
    k = Kurse(namen, g, tg, close, shares, mcap)
    del g, tg, close, shares, mcap
    tag = lambda x: str(np.datetime64(int(x), "D"))
    hinweise.append(f"Kurse: {n_alle} Zeilen mit {n_kuerzel} Kürzeln aus 1 bis 5 Buchstaben, davon {len(k.start)} Kürzel mit {len(k.close)} Zeilen je einmal ab 5 Dollar und 500 Mio. "
                    f"{len(k.handelstage)} Handelstage von {tag(k.handelstage[0])} bis {tag(k.handelstage[-1])}, Börsenwert fehlt in {np.mean(~np.isfinite(k.mcap)):.1%} dieser Zeilen.")
    print(hinweise[-1], flush=True)
    return k, hinweise


# --- Depot und Statistik -----------------------------------------------------------------------------------------------

def gewichte(x: pd.DataFrame, gleich: bool) -> pd.Series:
    return pd.Series(1 / len(x) if gleich else (x["mcap"] / x["mcap"].sum()).to_numpy(), index=x["g"].to_numpy(), dtype=float)


def depot(ziele: dict, ren: dict, kosten: tuple[float, float] = (KOSTEN, KOSTEN), leihe: float = LEIHE) -> pd.DataFrame:
    """ziele: Bildungsmonat -> (Kaufseite, Verkaufsseite) als Gewichte je Seite, leer = Cash. Gehalten bis zum nächsten Bildungsmonat.

    Je Rendite-Monat: Rendite vor und nach Kosten, Umsatz (beide Seiten, Anteil am Depot), Rendite der Kauf- und der Verkaufsseite.
    """
    leer = pd.Series(dtype=float)
    alt_l = alt_s = leer
    zeilen = []
    for t, (L, S) in ziele.items():
        um_l, um_s = float(L.sub(alt_l, fill_value=0).abs().sum()), float(S.sub(alt_s, fill_value=0).abs().sum())
        r = ren[t]
        rl_i, rs_i = r.reindex(L.index).fillna(0), r.reindex(S.index).fillna(0)
        rl, rs = float(L @ rl_i), float(S @ rs_i)
        lf = leihe / 12 * float(S.sum())
        nav = 1 + rl - rs - lf
        zeilen.append((t + 1, rl - rs, rl - rs - lf - kosten[0] * um_l - kosten[1] * um_s, um_l + um_s, rl if len(L) else np.nan, rs if len(S) else np.nan))
        alt_l, alt_s = L * (1 + rl_i) / nav, S * (1 + rs_i) / nav
    return pd.DataFrame(zeilen, columns=["monat", "brutto", "netto", "umsatz", "kauf", "verk"]).set_index("monat")


def nw_t(x, lags: int = 3) -> float:
    """t-Wert des Mittels, Standardfehler nach Newey-West (Bartlett)."""
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    n, e = len(x), x - x.mean()
    s = e @ e / n + 2 * sum((1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, lags + 1))
    return float(x.mean() / np.sqrt(s / n)) if s > 0 else float("nan")


def alpha(y: pd.Series, f: pd.DataFrame, lags: int = 3) -> dict:
    """Alpha je Monat gegen die Faktoren, t-Wert nach Newey-West."""
    d = pd.concat([y.rename("y"), f[FAKTOREN]], axis=1, join="inner").dropna()
    if len(d) < len(FAKTOREN) + 3:
        return {"alpha": float("nan"), "t": float("nan"), "monate": len(d)}
    X, v = np.c_[np.ones(len(d)), d[FAKTOREN].to_numpy()], d["y"].to_numpy()
    b = np.linalg.lstsq(X, v, rcond=None)[0]
    xu = X * (v - X @ b)[:, None]
    s = xu.T @ xu
    for k in range(1, lags + 1):
        gk = xu[k:].T @ xu[:-k]
        s += (1 - k / (lags + 1)) * (gk + gk.T)
    a = np.linalg.inv(X.T @ X)
    vc = a @ s @ a
    return {"alpha": float(b[0]), "t": float(b[0] / np.sqrt(vc[0, 0])), "monate": len(d), "beta": dict(zip(FAKTOREN, map(float, b[1:])))}


def mass(x: pd.Series, f: pd.DataFrame | None = None) -> dict:
    x = x.dropna()
    out = {"mittel": float(x.mean()), "t": nw_t(x), "monate": len(x), "jahr": float((1 + x).prod() ** (12 / len(x)) - 1),
           "sharpe": float(x.mean() / x.std(ddof=1) * 12 ** .5), "positiv": float((x > 0).mean())}
    if f is not None:
        a = alpha(x, f)
        out |= {"alpha": a["alpha"], "alpha_t": a["t"]}
    return out


def faktoren() -> pd.DataFrame:
    def tabelle(name: str, spalte: str) -> pd.DataFrame:
        for t in w.french(name).values():
            t = t.rename(columns=lambda c: "Mom" if str(c).strip().lower() == "mom" else str(c).strip())
            if isinstance(t.index, pd.DatetimeIndex) and spalte in t.columns:
                return t
        raise RuntimeError(f"{name}: keine Monatstabelle mit {spalte}")

    f = tabelle("F-F_Research_Data_5_Factors_2x3_CSV.zip", "Mkt-RF").join(tabelle("F-F_Momentum_Factor_CSV.zip", "Mom")[["Mom"]], how="inner")
    f = f[FAKTOREN] / 100
    f.index = f.index.to_period("M")
    return f


def kurve(x: pd.Series) -> list:
    return [100.0] + [round(float(v), 1) for v in 100 * (1 + x.fillna(0)).cumprod()]


# --- Rechnung ----------------------------------------------------------------------------------------------------------

def rechnen() -> dict:
    f = faktoren()
    gesch, melder, hist, zahl, fehlend = insider()
    hinweise = [f"SEC-Quartale {ERSTES[0]}q{ERSTES[1]} bis {LETZTES[0]}q{LETZTES[1]}. Das zweite Quartal 2026 ist noch nicht veröffentlicht, deshalb enden die Bildungsmonate im März 2026 statt im Juni, die Renditen im April 2026 statt im Juli."]
    if fehlend:
        hinweise.append(f"SEC-Quartale nicht erreichbar: {', '.join(fehlend)}. Diese Monate bleiben in Cash.")
    k, h2 = kurse_laden()
    hinweise += h2
    erster = pd.Period(BILDUNG[0], "M")
    letzter = min(pd.Period(BILDUNG[1], "M"), pd.Period(f"{LETZTES[0]}-{LETZTES[1] * 3:02d}", "M"))
    jahre = list(range(erster.year, letzter.year + 1))
    status = einteilung(hist, jahre)
    sig = {a: signale(gesch, melder, status, a) for a in ("gezielt", "routine", "alle")}
    fehl_m = {pd.Period(f"{q[:4]}-{int(q[-1]) * 3 - i:02d}", "M") for q in fehlend for i in range(3)}

    # Kalender: letzter Handelstag je Monat, gehandelt wird zum Schluss des nächsten Handelstags
    ht = k.handelstage
    hm = pd.PeriodIndex(pd.to_datetime(ht, unit="D"), freq="M")
    monate = [m for m in pd.period_range(erster, letzter, freq="M")]
    ende = {m: int(ht[np.flatnonzero(hm == m)[-1]]) for m in pd.period_range(erster, letzter + 1, freq="M") if (hm == m).any()}
    nach = lambda tag: int(ht[np.searchsorted(ht, tag, side="right")])
    monate = [m for m in monate if m in ende and m + 1 in ende and np.searchsorted(ht, ende[m + 1], side="right") < len(ht)]

    zul, ren, treffer = {}, {}, []
    for m in monate:
        s = k.stand(ende[m])
        s["name"] = k.namen[s["g"].to_numpy()]
        z = s[(s["close"] >= MIN_KURS) & (s["mcap"] >= MIN_WERT)]
        zul[m] = z
        e, x = nach(ende[m]), nach(ende[m + 1])
        ren[m] = pd.Series(k.wert(z["g"].to_numpy(), x) / k.wert(z["g"].to_numpy(), e) - 1, index=z["g"].to_numpy())
        sm = sig["gezielt"][sig["gezielt"]["monat"] == m]
        sm = sm[sm["netto"] != 0]
        treffer.append((len(sm), int(sm["symbol"].isin(s["name"]).sum()), int(sm["symbol"].isin(z["name"]).sum())))
    markt = pd.Series({m + 1: float(gewichte(zul[m], False) @ ren[m].fillna(0)) for m in monate})  # alle zugelassenen nach Börsenwert

    def ziele(art: str = "gezielt", gleich: bool = False, min_wert: float = MIN_WERT, ohne_top: int = 0, seite: str = "beide") -> tuple[dict, pd.DataFrame]:
        out, n = {}, []
        for m in monate:
            z = zul[m][zul[m]["mcap"] >= min_wert]
            s = sig[art][sig[art]["monat"] == m].merge(z, left_on="symbol", right_on="name")
            kauf, verk = s[s["netto"] > 0], s[s["netto"] < 0]
            if ohne_top:
                verk = verk.sort_values("mcap", ascending=False).iloc[ohne_top:]
            n.append((m, len(kauf), len(verk), len(z), float(verk["mcap"].nlargest(10).sum() / verk["mcap"].sum()) if len(verk) else np.nan))
            leer = pd.Series(dtype=float)
            if m in fehl_m:
                out[m] = (leer, leer)
            elif seite == "kauf":
                out[m] = (gewichte(kauf, gleich), gewichte(z, gleich)) if len(kauf) >= MIN_N else (leer, leer)
            elif seite == "verk":
                out[m] = (gewichte(z, gleich), gewichte(verk, gleich)) if len(verk) >= MIN_N else (leer, leer)
            else:
                out[m] = (gewichte(kauf, gleich), gewichte(verk, gleich)) if len(kauf) >= MIN_N and len(verk) >= MIN_N else (leer, leer)
        return out, pd.DataFrame(n, columns=["monat", "kauf", "verk", "zugelassen", "top10_verk"]).set_index("monat")

    zh, anzahl = ziele()
    haupt = depot(zh, ren)
    halb = pd.Period(HALB, "M")
    netto, brutto = haupt["netto"], haupt["brutto"]
    m_all, m1, m2 = mass(netto, f), mass(netto[netto.index < halb]), mass(netto[netto.index >= halb])
    vor = mass(brutto, f)
    kriterien = [
        {"text": "Monatsgewinn nach Kosten positiv, t-Wert ab 3 (Newey-West, 3 Monate)", "wert": m_all["t"], "grenze": 3, "erfuellt": m_all["mittel"] > 0 and m_all["t"] >= 3},
        {"text": f"Plus nach Kosten in beiden Hälften ({netto.index[0]} bis {halb - 1} und {halb} bis {netto.index[-1]}), kleinerer Monatsgewinn", "wert": min(m1["mittel"], m2["mittel"]), "grenze": 0, "erfuellt": m1["mittel"] > 0 and m2["mittel"] > 0},
        {"text": "Alpha nach Kosten gegen fünf Faktoren und Momentum positiv (je Monat)", "wert": m_all["alpha"], "grenze": 0, "erfuellt": m_all["alpha"] > 0},
    ]
    urteil = "haelt" if all(x["erfuellt"] for x in kriterien) else "teils" if m_all["mittel"] > 0 and m_all["t"] >= 2 else "kippt"

    # Nur zur Ansicht
    zk, _ = ziele(seite="kauf")
    kauf_alle = depot(zk, ren, kosten=(KOSTEN, 0), leihe=0)
    zv, _ = ziele(seite="verk")
    verk_alle = depot(zv, ren, kosten=(0, KOSTEN))
    varianten = {"gleich gewichtet": depot(ziele(gleich=True)[0], ren), "ohne die 10 größten der Verkaufsseite": depot(ziele(ohne_top=10)[0], ren),
                 "Routine statt gezielt": depot(ziele("routine")[0], ren), "alle Geschäfte ohne Einteilung": depot(ziele("alle")[0], ren),
                 "nur Firmen ab 2 Mrd.": depot(ziele(min_wert=GROSS)[0], ren), "gleich gewichtet ohne die 10 größten der Verkaufsseite": depot(ziele(gleich=True, ohne_top=10)[0], ren)}
    ansicht = {n: mass(d["netto"], f) | {"brutto": float(d["brutto"].mean()), "cash_monate": int(d["kauf"].isna().sum())} for n, d in varianten.items()}
    ansicht["Kaufgruppe gegen alle zugelassenen (nach Kosten der Kaufseite)"] = mass(kauf_alle["netto"], f) | {"brutto": float(kauf_alle["brutto"].mean())}
    ansicht["alle zugelassenen gegen Verkaufsgruppe (nach Kosten und Leihe)"] = mass(verk_alle["netto"], f) | {"brutto": float(verk_alle["brutto"].mean())}
    ansicht["Kaufgruppe gleich gewichtet gegen alle gleich gewichtet"] = mass(depot(ziele(seite="kauf", gleich=True)[0], ren, kosten=(KOSTEN, 0), leihe=0)["netto"], f)
    ohne24, nur24 = netto[netto.index.year != 2024], netto[netto.index.year == 2024]
    jahr = {str(j): float((1 + x).prod() - 1) for j, x in netto.groupby(netto.index.year)}

    # Beiträge einzelner Aktien (Summe der Monatsbeiträge)
    beitrag_k, beitrag_v = {}, {}
    for m, (L, S) in zh.items():
        for seite, gew, ziel in ((1, L, beitrag_k), (-1, S, beitrag_v)):
            for g_, b_ in (seite * gew * ren[m].reindex(gew.index).fillna(0)).items():
                ziel[k.namen[g_]] = ziel.get(k.namen[g_], 0) + b_
    top = lambda d: {a: float(b) for a, b in sorted(d.items(), key=lambda x: -x[1])[:5]}
    flop = lambda d: {a: float(b) for a, b in sorted(d.items(), key=lambda x: x[1])[:5]}

    # Prüfungen
    aktiv = anzahl[(anzahl["kauf"] >= MIN_N) & (anzahl["verk"] >= MIN_N)]
    ext = []
    for m, (L, S) in zh.items():
        for g_ in list(L.index) + list(S.index):
            ext.append((float(ren[m][g_]), str(m + 1), k.namen[g_]))
    ext.sort(key=lambda x: -abs(x[0]))
    weg = sum(int((k.letzter[np.r_[L.index, S.index].astype(int)] < nach(ende[m + 1])).sum()) for m, (L, S) in zh.items())
    gefunden = {}
    for s_, (tg_, kk) in BEKANNT.items():
        if s_ in k.nummer:
            gi, soll = k.nummer[s_], int(np.datetime64(tg_, "D").astype("int64"))
            gefunden[s_] = any(gs == gi and abs(ts - soll) <= 3 and abs(ks - kk) < 1e-9 for gs, ts, ks in k.splits)
    tr = np.array(treffer)
    bekannt = ", ".join(f"{a} {'ja' if b else 'nein'}" for a, b in gefunden.items()) or "keine im Datensatz"
    st_j = status.groupby("jahr")["st"].agg(gezielt=lambda s: int((s == 1).sum()), routine=lambda s: int((s == 2).sum()))

    if haupt["kauf"].isna().any():
        hinweise.append(f"{int(haupt['kauf'].isna().sum())} Monate in Cash, weil eine Seite weniger als fünf Aktien hatte.")
    hinweise += [
        f"Kurse: {k.doppelt} doppelte Zeilen entfernt, {len(k.splits)} Splits erkannt bei {k.spruenge} Sprüngen ab 30 %. Bekannte Splits gefunden: {bekannt}.",
        f"Von den Firmen mit gezielten Meldungen fanden sich {tr[:, 1].sum() / max(tr[:, 0].sum(), 1):.0%} unter demselben Kürzel in den Kursen, {tr[:, 2].sum() / max(tr[:, 0].sum(), 1):.0%} waren zugelassen.",
        f"SEC: {zahl['verlorene_zeilen']} Zeilen nicht lesbar, {zahl['ohne_handelstag']} Geschäfte ohne gültigen Handelstag (zählen nur fürs Depot), {zahl['widerspruch_code']} mit Code und Richtung im Widerspruch (nach Code gezählt), {zahl['ohne_betrag']} ab 2016 ohne Stückzahl.",
        f"{weg} Positionen endeten vor dem Monatsende im Handel, danach galt der letzte Kurs.",
        "Rendite-Monate laufen vom Schluss des ersten Handelstags nach dem Bildungstag bis zum Schluss des ersten Handelstags im Folgemonat, die Faktoren von Ken French nach Kalendermonat.",
        "Dividenden und Pleiten fehlen in den Kursen.",
    ]
    jm = f.index.intersection(netto.index)
    if len(jm) < len(netto):
        hinweise.append(f"Faktoren von Ken French nur für {len(jm)} von {len(netto)} Monaten.")

    kenn = {
        "nach_kosten": m_all, "vor_kosten": vor, "haelfte1": m1, "haelfte2": m2,
        "kosten_je_monat": float((brutto - netto).mean()), "umsatz_je_monat": float(haupt["umsatz"].mean()),
        "kaufseite_minus_alle": float((haupt["kauf"] - markt).mean()), "alle_minus_verkaufsseite": float((markt - haupt["verk"]).mean()),
        "beta": alpha(netto, f).get("beta"), "ohne_2024": mass(ohne24), "nur_2024": mass(nur24) if len(nur24) > 2 else None, "jahr": jahr,
        "anzahl": {f"{a}_{b}": float(getattr(aktiv[a], b)()) if len(aktiv) else None for a in ("kauf", "verk") for b in ("median", "min", "max")}
                  | {"aktive_monate": len(aktiv), "zugelassen_median": float(anzahl["zugelassen"].median()), "top10_anteil_verk": float(anzahl["top10_verk"].mean())},
        "ansicht": ansicht,
        "beitraege": {"kauf_beste": top(beitrag_k), "verk_beste": top(beitrag_v), "verk_schlechteste": flop(beitrag_v),
                      "verkaufsseite_summe": float(sum(beitrag_v.values()))},
        "extreme": [{"r": a, "monat": b, "kuerzel": c} for a, b, c in ext[:3]],
        "melder_je_jahr": {str(j): {"gezielt": int(r["gezielt"]), "routine": int(r["routine"])} for j, r in st_j.iterrows()},
        "sec": zahl,
    }
    bild = {"start": str(netto.index[0] - 1), "reihen": {"Kauf minus Verkauf nach Kosten": kurve(netto), "vor Kosten": kurve(brutto),
                                                         "Kaufgruppe": kurve(haupt["kauf"]), "Verkaufsgruppe": kurve(haupt["verk"]), "alle zugelassenen": kurve(markt)},
            "anzahl": {"kauf": anzahl["kauf"].tolist(), "verk": anzahl["verk"].tolist()}}
    return {"urteil": urteil, "von": str(netto.index[0]), "bis": str(netto.index[-1]), "kriterien": kriterien, "kennzahlen": kenn, "bild": bild, "hinweise": hinweise}
