"""Studie 31: Wird man bezahlt, wenn man den Käufen der Chefs folgt, die nur selten kaufen? Regeln: REGELN.md, Nr. 31."""
from __future__ import annotations

import io
import zipfile

import pandas as pd

from lab.studien import werkzeug as w
from lab.studien.eindeckung import KUERZEL, faktoren, kenn, monat, monatsenden, tagesrenditen, teile
from lab.studien.rueckprall import nw

SEC = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{}_form345.zip"
QUARTALE = [f"{j}q{q}" for j in range(2006, 2027) for q in range(1, 5) if (j, q) <= (2026, 2)]
VON, HALB, BIS = "2016-02-01", "2021-05-01", "2026-07-31"
HANDEL, LEIHE = 1e-3, .01
ROLLEN = ("Director", "Officer", "TenPercentOwner")
datum = lambda s: pd.to_datetime(s, format="%d-%b-%Y", errors="coerce")


def quartal(q: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Geschäfte (P und S) und Melder eines Quartals."""
    z = zipfile.ZipFile(io.BytesIO(w.holen(SEC.format(q), f"sec_insider_{q}.zip", w.sec_kopf(), tage=60)))
    lies = lambda n, c: pd.read_csv(z.open(n), sep="\t", dtype=str, usecols=c, quoting=3, on_bad_lines="skip")
    sub = lies("SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERTRADINGSYMBOL"])
    sub = sub[sub["DOCUMENT_TYPE"] == "4"]
    tr = lies("NONDERIV_TRANS.tsv", ["ACCESSION_NUMBER", "NONDERIV_TRANS_SK", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES", "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"])
    tr = tr[((tr["TRANS_CODE"] == "P") & (tr["TRANS_ACQUIRED_DISP_CD"] == "A")) | ((tr["TRANS_CODE"] == "S") & (tr["TRANS_ACQUIRED_DISP_CD"] == "D"))]
    tr = tr.merge(sub, on="ACCESSION_NUMBER")
    wert = pd.to_numeric(tr["TRANS_SHARES"], errors="coerce") * pd.to_numeric(tr["TRANS_PRICEPERSHARE"], errors="coerce")
    g = pd.DataFrame({"acc": tr["ACCESSION_NUMBER"], "sk": tr["NONDERIV_TRANS_SK"], "gemeldet": datum(tr["FILING_DATE"]), "tag": datum(tr["TRANS_DATE"]), "kauf": tr["TRANS_CODE"].eq("P"),
                      "wert": wert, "symbol": tr["ISSUERTRADINGSYMBOL"].fillna("").str.strip().str.upper()})
    g = g[(g["wert"] > 0) & g["tag"].notna() & g["gemeldet"].notna()]
    ow = lies("REPORTINGOWNER.tsv", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP"])
    ow = ow[ow["ACCESSION_NUMBER"].isin(set(g["acc"])) & ow["RPTOWNER_RELATIONSHIP"].fillna("").str.contains("|".join(ROLLEN))]
    return g.drop_duplicates("sk"), ow.rename(columns={"ACCESSION_NUMBER": "acc", "RPTOWNERCIK": "cik"})[["acc", "cik"]].drop_duplicates()


def einteilen(g: pd.DataFrame, ow: pd.DataFrame) -> pd.DataFrame:
    """Je Melder und Jahr Y: 'routine', 'gezielt' oder nichts. Nach Handelstagen der Jahre Y−1 bis Y−3."""
    x = ow.merge(g[["acc", "tag"]], on="acc").drop_duplicates(["cik", "tag"])
    x["j"], x["m"] = x["tag"].dt.year, x["tag"].dt.month
    monate = x.groupby(["cik", "j"])["m"].agg(lambda s: frozenset(s))
    zeilen = []
    for cik, je in monate.groupby(level=0):
        je = je.droplevel(0).to_dict()
        for Y in range(min(je) + 3, 2027):
            if all(Y - k in je for k in (1, 2, 3)):
                zeilen.append((cik, Y, "routine" if je[Y - 1] & je[Y - 2] & je[Y - 3] else "gezielt"))
    return pd.DataFrame(zeilen, columns=["cik", "j", "art"])


def meldungen(g: pd.DataFrame, ow: pd.DataFrame, art: pd.DataFrame) -> pd.DataFrame:
    """Je Meldung: Art aus Sicht des Depots ('gezielt', 'routine' oder ''), Monat der Meldung, Symbol, Kauf- und Verkaufswert."""
    x = ow.merge(g[["acc", "tag"]].drop_duplicates("acc"), on="acc")
    x["j"] = x["tag"].dt.year
    x = x.merge(art, on=["cik", "j"], how="left")
    je = x.groupby("acc")["art"].agg(lambda s: "routine" if (s == "routine").any() else "gezielt" if (s == "gezielt").any() else "")
    v = g.assign(kw=g["wert"].where(g["kauf"], 0), vw=g["wert"].where(~g["kauf"], 0)).groupby("acc").agg(symbol=("symbol", "first"), gemeldet=("gemeldet", "first"), kauf=("kw", "sum"), verkauf=("vw", "sum"))
    v["art"] = je.reindex(v.index).fillna("")
    v = v[v.index.isin(ow["acc"])]
    return v


def gruppen(m: pd.DataFrame, enden: pd.DatetimeIndex, close: pd.DataFrame, cap: pd.DataFrame, art: str = "gezielt", mindest: float = 5e8) -> dict:
    """Je Monatsende: Kauf- und Verkaufsgruppe mit Börsenwert."""
    x = m[m["art"] == art] if art != "alle" else m
    x = x.assign(monat=x["gemeldet"].dt.to_period("M"))
    netto = x.groupby(["monat", "symbol"])[["kauf", "verkauf"]].sum()
    aus = {}
    for e in enden:
        try:
            n = netto.loc[e.to_period("M")]
        except KeyError:
            continue
        n = n[n.index.isin(close.columns)]
        p, c = close.loc[e].reindex(n.index), cap.loc[e].reindex(n.index)
        ok = (p >= 5) & (c >= mindest)
        n, c = n[ok], c[ok]
        d = n["kauf"] - n["verkauf"]
        if art == "alle":
            d = n["kauf"]
        aus[e] = (c[d > 0], c[d < 0])
    return aus


def depot(r: pd.DataFrame, grp: dict, gleich: bool = False, handel: float = HANDEL, leihe: float = LEIHE, nur_kauf: bool = False, markt: dict | None = None) -> pd.DataFrame:
    enden = sorted(grp)
    zeilen, alt = [], pd.Series(dtype=float)
    for a, b in zip(enden[:-1], enden[1:]):
        kauf, verk = grp[a]
        if len(kauf) < 5 or (len(verk) < 5 and not nur_kauf):
            zeilen.append((b, 0.0, 0.0, len(kauf), len(verk)))
            alt = pd.Series(dtype=float)
            continue
        wk = (pd.Series(1.0, kauf.index) if gleich else kauf) / (len(kauf) if gleich else kauf.sum())
        if nur_kauf:
            mk = markt[a]
            wv = mk / mk.sum()
        else:
            wv = (pd.Series(1.0, verk.index) if gleich else verk) / (len(verk) if gleich else verk.sum())
        gw = wk.sub(wv, fill_value=0)
        m = monat(r, a, b).reindex(gw.index).fillna(0)
        brutto = float((gw * m).sum())
        dreh = float(gw.sub(alt, fill_value=0).abs().sum())
        netto = brutto - dreh * handel - (0 if nur_kauf else leihe / 12)
        zeilen.append((b, brutto, netto, len(kauf), len(verk)))
        alt = gw
    return pd.DataFrame(zeilen, columns=["monat", "brutto", "netto", "kauf", "verkauf"]).set_index("monat")


def auswerten(r: pd.DataFrame, grp: dict, fak: pd.DataFrame | None, extra: dict | None = None) -> dict:
    d = depot(r, grp)
    p = d.loc[VON:BIS]
    g = p["netto"]
    h = kenn(g)
    haelften = [float(g.loc[:HALB].iloc[:-1].mean() * 12), float(g.loc[HALB:].mean() * 12)]
    alpha, t_alpha = float("nan"), float("nan")
    if fak is not None:
        f = fak.reindex(g.index.to_period("M"))
        ok = f.notna().all(axis=1).to_numpy()
        b, t = nw(g.to_numpy()[ok], f.drop(columns=["RF"], errors="ignore").to_numpy()[ok], lags=3)
        alpha, t_alpha = float(b[0] * 12), float(t[0])
    kriterien = [
        {"text": "Monatsgewinn nach Kosten, t-Wert", "wert": h["t"], "grenze": 3, "erfuellt": bool(h["pro_jahr"] > 0 and h["t"] >= 3)},
        {"text": "Plus in beiden Hälften, schwächere Hälfte pro Jahr", "wert": min(haelften), "grenze": 0, "erfuellt": bool(min(haelften) > 0)},
        {"text": "Alpha gegen sechs Faktoren pro Jahr", "wert": alpha, "grenze": 0, "erfuellt": bool(alpha > 0)},
    ]
    urteil = "haelt" if all(k["erfuellt"] for k in kriterien) else "teils" if h["pro_jahr"] > 0 and h["t"] >= 2 else "kippt"
    k = {"haupt": h, "haelften": haelften, "alpha": alpha, "t_alpha": t_alpha, "vor_kosten": kenn(p["brutto"]), "gleich": kenn(depot(r, grp, gleich=True).loc[VON:BIS, "netto"]),
         "kauf_je_monat": float(p["kauf"].mean()), "verkauf_je_monat": float(p["verkauf"].mean()), "cash_monate": int(((p["kauf"] < 5) | (p["verkauf"] < 5)).sum()),
         "jahre": {str(j): float((1 + x).prod() - 1) for j, x in g.groupby(g.index.year)}}
    for name, (gr, kw) in (extra or {}).items():
        k[name] = kenn(depot(r, gr, **kw).loc[VON:BIS, "netto"])
    kurve = lambda x: [round(float(v), 2) for v in (1 + x).cumprod() * 100]
    return {"urteil": urteil, "von": str(g.index[0].date()), "bis": str(g.index[-1].date()), "kriterien": kriterien, "kennzahlen": k,
            "bild": {"start": g.index[0].strftime("%Y-%m"), "netto": kurve(g), "kauf": p["kauf"].astype(int).tolist(), "verkauf": p["verkauf"].astype(int).tolist()}}


def rechnen() -> dict:
    gs, os_, letztes = [], [], None
    for q in QUARTALE:
        try:
            g, o = quartal(q)
        except RuntimeError as e:  # die neuesten Quartale stellt die SEC erst später bereit
            if q < "2025q4":
                raise
            print("Quartal fehlt, Daten enden davor:", q, str(e)[:80], flush=True)
            break
        gs.append(g)
        os_.append(o)
        letztes = q
    global BIS
    j, n = int(letztes[:4]), int(letztes[-1])
    BIS = str((pd.Period(f"{j}-{3 * n:02d}", "M") + 1).to_timestamp(how="end").date())
    g, ow = pd.concat(gs, ignore_index=True).drop_duplicates("sk"), pd.concat(os_, ignore_index=True).drop_duplicates()
    art = einteilen(g, ow)
    m = meldungen(g, ow, art)
    print("Geschäfte", len(g), "Meldungen", len(m), "Melder eingeteilt", art.groupby("art").size().to_dict(), "Meldungen je Art", m["art"].value_counts().to_dict(), flush=True)
    mc = teile("market_cap", 4, ["date", "close", "shares", "market_cap", "symbol"])
    mc["date"] = pd.to_datetime(mc["date"])
    mc = mc[mc["symbol"].str.match(KUERZEL)].drop_duplicates(["date", "symbol"], keep="last")
    close = mc.pivot(index="date", columns="symbol", values="close").sort_index()
    shares = mc.pivot(index="date", columns="symbol", values="shares").reindex_like(close).ffill()
    cap = mc.pivot(index="date", columns="symbol", values="market_cap").reindex_like(close)
    del mc
    r, n_split = tagesrenditen(close, shares)
    enden = monatsenden(close.index)
    grp = gruppen(m, enden, close, cap)
    markt = {e: cap.loc[e][(close.loc[e] >= 5) & (cap.loc[e] >= 5e8)] for e in enden}
    extra = {"nur_kauf": (grp, {"nur_kauf": True, "markt": markt}), "routine": (gruppen(m, enden, close, cap, "routine"), {}),
             "alle_kaeufe": (gruppen(m, enden, close, cap, "alle"), {"nur_kauf": True, "markt": markt}), "ab_2_mrd": (gruppen(m, enden, close, cap, mindest=2e9), {})}
    aus = auswerten(r, grp, faktoren(enden), extra)
    gez = m[(m["art"] == "gezielt") & (m["kauf"] > 0)]
    zahl = gez.groupby(gez["gemeldet"].dt.to_period("M")).size()
    aus["bild"]["kaeufe_monat"] = {"start": "2016-01", "zahl": [int(zahl.get(p, 0)) for p in pd.period_range("2016-01", f"{j}-{3 * n:02d}", freq="M")]}
    aus["kennzahlen"]["letztes_quartal"] = letztes
    aus["kennzahlen"]["splits"] = n_split
    aus["kennzahlen"]["meldungen"] = int(len(m))
    return aus
