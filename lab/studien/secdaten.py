"""Jahreszahlen aller US-Firmen mit Jahresbericht, für die Studien 12 (ausdauer), 13 (margen) und 15 (langfrist).

jahresdaten() gibt eine Zeile je Firma und Geschäftsjahr. Vor dem ersten Lauf mit echten Daten festgelegt:

Quelle     companyfacts.zip der SEC: jede Zahl aus jedem Bericht mit Einreichungsdatum, auch von Firmen, die es nicht mehr gibt. Besser als die Quartalsdateien
           (Financial Statement Data Sets), weil dort 70 Dateien und 35 GB Text nötig wären. Aus diesen kommt nur der Branchencode (sub.txt, je erstes Quartal 2011 bis 2026).
Formulare  10-K und 10-K/A, Beträge in Dollar, ohne Aufteilung nach Sparten. Zeiträume von 350 bis 380 Tagen.
jahr       Kalenderjahr, in dem das Geschäftsjahr endet. Enden im Januar bis Mai zählen zum Vorjahr, mit sieben Tagen Spielraum für Firmen, die am Wochentag abschließen
           (2. Januar 2016 ist 2015, 3. Juni 2017 ist 2016). Bei zwei Enden im selben Jahr zählt das mit Umsatz, dann das zuerst eingereichte, dann das spätere.
Werte      Immer aus dem Bericht, der das Jahr zuerst nennt. Die elektronische Pflicht kam für kleinere Firmen erst Mitte 2011: 2009 und 2010 stehen bei ihnen im Bericht für 2011.
umsatz     Größter der vier Gesamtumsatz-Posten aus diesem Bericht, sonst SalesRevenueGoodsNet. Null und Minus zählen als fehlend.
op         OperatingIncomeLoss. Fehlt bei Firmen, die keine solche Zwischensumme zeigen.
schulden   Größte verfügbare Summe: lang + kurz, LongTermDebt + kurz, Gesamtposten. Leer heißt: kein Posten gemeldet, oft schuldenfrei. Ohne Mietverträge.
cash       Kasse plus kurzfristige Anlagen. eigenkapital: ohne Minderheiten, wenn getrennt gemeldet.
eingereicht  Datum des Berichts, aus dem der Umsatz stammt.
sic        Branchencode aus der letzten Quartalsdatei vor der Einreichung, sonst aus der ersten danach.
Nachfolger Bekommt eine Firma eine neue SEC-Nummer (Google, Alphabet), wird sie verbunden: erster Bericht der neuen 0 bis 550 Tage nach dem letzten der alten, und mindestens
           ein gemeinsames Jahr ab 100 Mio. Dollar mit demselben Ende, demselben Umsatz und demselben Gewinn oder op auf den Dollar. cik ist dann die neue Nummer.
Doppelte   Zwei Nummern mit gleichem Ende, Umsatz und op in mindestens drei Jahren (Mutter und Tochter): Die mit mehr Jahren bleibt.
Datenfehler  Weicht ein Umsatz um mehr als Faktor 20 je Jahr vom Nachbarjahr ab und ist einer von beiden ab 100 Mio. Dollar, gilt er als Sprung. Ein Wert, der von allen
           Nachbarn in dieselbe Richtung abspringt, wird samt op gelöscht (ab drei Jahren Historie, erst innen, dann am Rand). Bleibt danach ein Sprung, steht sprung = True im späteren Jahr:
           Beide Studien lassen Firmen mit so einem Sprung im Fenster weg (ohne_bruch).
"""
from __future__ import annotations

import json
import os
import tempfile
import time
import zipfile
from datetime import date
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

from .werkzeug import ORT, sec_kopf

FAKTEN = "https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip"
QUARTALE = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{}q1.zip"
GESAMT = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"]
WAREN, OP, GEWINN = "SalesRevenueGoodsNet", "OperatingIncomeLoss", ["NetIncomeLoss", "ProfitLoss"]
FLUSS = [*GESAMT, WAREN, OP, *GEWINN]
EIGEN = ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]
KASSE, ANLAGEN, KASSE_ALLES = "CashAndCashEquivalentsAtCarryingValue", ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"], "CashCashEquivalentsAndShortTermInvestments"
LANG, LANG_FAELLIG, LEIHE = ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"], ["LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"], ["ShortTermBorrowings", "CommercialPaper"]
KURZ, LANG_ALLES, SCHULD_ALLES = "DebtCurrent", "LongTermDebt", "DebtLongtermAndShorttermCombinedAmount"
BESTAND = [*EIGEN, KASSE, *ANLAGEN, KASSE_ALLES, *LANG, *LANG_FAELLIG, *LEIHE, KURZ, LANG_ALLES, SCHULD_ALLES]
AB, SPRUNG = 100e6, 20
# Nachschlagewerte aus den Jahresberichten: Nummer, Name, Jahr, Umsatz und operatives Ergebnis in Mrd. Dollar
BEKANNT = [(320193, "Apple", 2015, 233.715, 71.230), (104169, "Walmart", 2015, 482.130, 24.105), (909832, "Costco", 2025, 275.235, 10.383), (789019, "Microsoft", 2020, 143.015, 52.959),
           (1018724, "Amazon", 2019, 280.522, 14.541), (1652044, "Alphabet", 2010, 29.321, 10.381), (1418091, "Twitter", 2021, 5.077, None), (865436, "Whole Foods", 2016, 15.724, None), (1271024, "LinkedIn", 2015, 2.991, None)]


# --- Laden: nur auf GitHub, Zips werden nach dem Lesen gelöscht -------------------------------------------------------

def _strom(url: str, ziel: Path) -> None:
    import requests

    for warten in (.2, 20, 60):
        time.sleep(warten)
        with requests.get(url, headers=sec_kopf(), stream=True, timeout=180) as r:
            stand = r.status_code
            if r.ok:
                with ziel.open("wb") as f:
                    for stueck in r.iter_content(1 << 20):
                        f.write(stueck)
                if zipfile.is_zipfile(ziel):
                    return
    raise RuntimeError(f"{url}: HTTP {stand}")


def auszug(cik: int, j: dict) -> list[tuple]:
    """Aus der Datei einer Firma je Posten und Enddatum den zuerst und den zuletzt eingereichten Wert."""
    us, out = (j.get("facts") or {}).get("us-gaap") or {}, []
    for p in FLUSS + BESTAND:
        werte: dict[str, list] = {}
        for e in us.get(p, {}).get("units", {}).get("USD", []):
            if e.get("form") not in ("10-K", "10-K/A") or e.get("val") is None or e["filed"] <= e["end"]:
                continue
            if p in FLUSS and ("start" not in e or not 350 <= (date.fromisoformat(e["end"]) - date.fromisoformat(e["start"])).days + 1 <= 380):
                continue
            werte.setdefault(e["end"], []).append((e["filed"], float(e["val"])))
        for ende, w in werte.items():
            a, b = min(w)[0], max(w)[0]
            out.append((cik, j.get("entityName") or "", p, ende, a, max(v for f, v in w if f == a), b, max(v for f, v in w if f == b)))
    return out


def _lesen(auftrag: tuple[str, list[str]]) -> list[tuple]:
    with zipfile.ZipFile(auftrag[0]) as z:
        return [t for n in auftrag[1] for t in auszug(int(n.rsplit("CIK", 1)[1][:10]), json.loads(z.read(n)))]  # die Nummer steht nicht in jeder Datei, aber in jedem Dateinamen


def rohdaten(zip_: Path) -> pd.DataFrame:
    with zipfile.ZipFile(zip_) as z:
        namen = [n for n in z.namelist() if "CIK" in n and n.endswith(".json")]
    with Pool(os.cpu_count()) as pool:
        zeilen = [t for teil in pool.imap_unordered(_lesen, [(str(zip_), namen[i::400]) for i in range(min(400, len(namen)))]) for t in teil]
    r = pd.DataFrame(zeilen, columns=["cik", "name", "posten", "ende", "erst", "wert", "letzt", "wert_letzt"])
    for k in ("ende", "erst", "letzt"):
        r[k] = pd.to_datetime(r[k], errors="coerce").astype("datetime64[ns]")
    print(f"companyfacts: {len(namen)} Dateien, {r.cik.nunique()} Firmen mit 10-K, {len(r)} Werte", flush=True)
    return r.dropna(subset=["ende", "erst", "letzt"]).sort_values(["cik", "posten", "ende"], ignore_index=True)


def branchen(zips: dict[int, Path]) -> pd.DataFrame:
    """Branchencodes aus den Quartalsdateien, dazu ob die Firma in dem Quartal einen Jahresbericht eingereicht hat."""
    out = []
    for jahr, p in zips.items():
        with zipfile.ZipFile(p) as z:
            s = pd.read_csv(z.open("sub.txt"), sep="\t", usecols=["cik", "sic", "form", "filed"], dtype={"form": str}, encoding="latin1")
        s["filed"] = pd.to_datetime(s["filed"].astype(str), format="%Y%m%d").astype("datetime64[ns]")
        out.append(s.groupby("cik").agg(sic=("sic", "last"), filed=("filed", "min"), jahresbericht=("form", lambda f: f.eq("10-K").any())).reset_index().assign(quartal=jahr))
    return pd.concat(out, ignore_index=True)


def jahresdaten() -> pd.DataFrame:
    """Eine Zeile je Firma und Geschäftsjahr. Beim ersten Mal rund 3 GB Download, danach aus dem Zwischenspeicher. Zählungen zu den Daten stehen in .attrs["bericht"]."""
    p, q = ORT / "sec_roh_v1.parquet", ORT / "sec_branchen_v1.parquet"
    ORT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        if not q.exists():
            zips = {}
            for jahr in range(2011, 2027):
                try:
                    _strom(QUARTALE.format(jahr), z := Path(tmp) / "quartal.zip")
                except RuntimeError as e:  # einzelne fehlende Quartale sind verschmerzbar, der Code ändert sich selten
                    print(e, flush=True)
                    continue
                zips[jahr] = branchen({jahr: z})
                z.unlink()
            if len(zips) < 14:
                raise RuntimeError("Zu viele Quartalsdateien fehlen")
            pd.concat(zips.values(), ignore_index=True).to_parquet(q)
        if not p.exists():
            _strom(FAKTEN, z := Path(tmp) / "fakten.zip")
            rohdaten(z).to_parquet(p)
    return aufbereiten(pd.read_parquet(p), pd.read_parquet(q))


# --- Aufbereiten: reine Funktionen ------------------------------------------------------------------------------------

def geschaeftsjahr(ende: pd.Series) -> pd.Series:
    x = ende - pd.Timedelta(days=7)
    return x.dt.year - (x.dt.month <= 5)


def _umsatz(r: pd.DataFrame, datum: str, wert: str, erster: bool) -> pd.DataFrame:
    """Umsatz je Firma und Ende aus dem ersten oder letzten Bericht: größter Gesamtposten, sonst Warenumsatz."""
    u = r[r.posten.isin([*GESAMT, WAREN])]
    u = u[u[datum] == u.groupby(["cik", "ende"])[datum].transform("min" if erster else "max")]
    u = u.assign(gesamt=u.posten != WAREN).sort_values(["gesamt", wert], ascending=False).drop_duplicates(["cik", "ende"])
    return u.set_index(["cik", "ende"])[[wert, datum]].set_axis(["umsatz", "datum"], axis=1)


def _tabelle(r: pd.DataFrame, wert: str) -> pd.DataFrame:
    return r.pivot(index=["cik", "ende"], columns="posten", values=wert).reindex(columns=FLUSS + BESTAND)


def _nachfolger(r: pd.DataFrame) -> dict[int, int]:
    """Alte SEC-Nummer -> neue SEC-Nummer, wenn Vergleichszahlen im ersten Bericht der neuen genau zum letzten Bericht der alten passen."""
    def seite(datum, wert, erster):
        t = _tabelle(r, wert)
        x = _umsatz(r, datum, wert, erster)[["umsatz"]].assign(gewinn=t[GEWINN[0]].fillna(t[GEWINN[1]]), op=t[OP])
        return x[x.umsatz >= AB].reset_index()

    alt, neu = seite("letzt", "wert_letzt", False), seite("erst", "wert", True)
    m = pd.concat([alt.dropna(subset=[p]).merge(neu, on=["ende", "umsatz", p], suffixes=("_alt", "_neu"))[["cik_alt", "cik_neu"]] for p in ("gewinn", "op")]).drop_duplicates()
    beginn = r.groupby("cik").erst.min()
    m["letzter"], m["erster"] = m.cik_alt.map(r.groupby("cik").letzt.max()), m.cik_neu.map(beginn)
    tage = (m.erster - m.letzter).dt.days
    m = m[(m.cik_alt.map(beginn) < m.erster) & tage.between(0, 550)]  # die alte fängt früher an, sonst könnten sich zwei am selben Tag im Kreis verbinden.sort_values(["erster", "cik_neu", "cik_alt"]).drop_duplicates("cik_alt").drop_duplicates("cik_neu")
    kette = dict(zip(m.cik_alt.tolist(), m.cik_neu.tolist()))
    for a in kette:
        while kette[a] in kette:
            kette[a] = kette[kette[a]]
    return kette


def _doppelte(d: pd.DataFrame) -> set[int]:
    x = d.loc[(d.umsatz >= AB) & d.op.notna(), ["cik", "ende", "umsatz", "op"]]
    m = x.merge(x, on=["ende", "umsatz", "op"]).query("cik_x < cik_y").groupby(["cik_x", "cik_y"]).size()
    n, weg = d.groupby("cik").umsatz.count(), set()
    for a, b in m[m >= 3].index:
        if not {a, b} & weg:
            weg.add(a if n[b] > n[a] else b)
    return weg


def _abstand(d: pd.DataFrame, richtung: int) -> pd.Series:
    """Logarithmus des Umsatzes gegen das vorige (1) oder nächste (-1) vorhandene Jahr, je Jahr Abstand. Null, wenn beide Werte klein sind, leer ohne Nachbar."""
    u, j = d.groupby("cik").umsatz.shift(richtung), d.groupby("cik").jahr.shift(richtung)
    return (np.log(d.umsatz / u) / (d.jahr - j).abs()).where(u.isna() | (np.maximum(d.umsatz, u) >= AB), 0.0)


def spruenge(d: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Einzelne Ausreißer (löschen) und bleibende Sprünge (kennzeichnen), Regel siehe oben. Beide mit dem Index von d."""
    x, g = d[d.umsatz.notna()].sort_values(["cik", "jahr"]), np.log(SPRUNG)
    for rand in (False, True):  # erst Werte zwischen zwei Nachbarn, sonst gilt der Randwert neben einem Tippfehler selbst als Fehler
        v, n, viele = _abstand(x, 1), _abstand(x, -1), x.groupby("cik").umsatz.transform("size") >= 3
        allein = (v.isna() & (n.abs() > g)) | (n.isna() & (v.abs() > g)) if rand else (v > g) & (n > g) | (v < -g) & (n < -g)
        x = x[~(allein & viele)]
    weg = d.umsatz.notna() & ~d.index.isin(x.index)
    return weg, (_abstand(x, 1).abs() > g).reindex(d.index, fill_value=False)


def aufbereiten(roh: pd.DataFrame, sub: pd.DataFrame) -> pd.DataFrame:
    r = roh.assign(jahr=geschaeftsjahr(roh.ende))
    namen = r.sort_values("letzt").groupby("cik").name.last()
    kette = _nachfolger(r)
    # Ein Ende je Firma und Jahr
    f = r[r.posten.isin(FLUSS)].assign(hat=lambda x: x.posten.isin([*GESAMT, WAREN]))
    k = f.groupby(["cik", "jahr", "ende"]).agg(hat=("hat", "max"), zuerst=("erst", "min")).reset_index()
    k = k.sort_values(["cik", "jahr", "hat", "zuerst", "ende"], ascending=[True, True, False, True, False]).drop_duplicates(["cik", "jahr"])
    r = r.drop(columns="jahr").merge(k[["cik", "ende", "jahr"]], on=["cik", "ende"])
    t, u = _tabelle(r, "wert"), _umsatz(r, "erst", "wert", True)
    d = k.set_index(["cik", "ende"])[["jahr", "zuerst"]].join(u)
    d["op"] = t[OP]
    d["eigenkapital"] = t[EIGEN[0]].fillna(t[EIGEN[1]])
    kurz = t[KURZ].fillna(t[LANG_FAELLIG].max(axis=1).fillna(0) + t[LEIHE].max(axis=1).fillna(0))
    d["schulden"] = pd.concat([t[LANG].max(axis=1) + kurz, t[LANG_ALLES] + t[LEIHE].max(axis=1).fillna(0), t[SCHULD_ALLES]], axis=1).max(axis=1)
    d["cash"] = pd.concat([t[KASSE] + t[ANLAGEN].max(axis=1).fillna(0), t[KASSE_ALLES]], axis=1).max(axis=1)
    d = d.reset_index()
    d["eingereicht"] = d.datum.fillna(d.zuerst)
    bericht = {"umsatz_null_oder_minus": int((d.umsatz <= 0).sum()), "nachfolger": len(kette)}
    d["umsatz"] = d.umsatz.where(d.umsatz > 0)
    # Neue Nummern verbinden, dann Doppelte und Datenfehler
    d["cik"] = d.cik.replace(kette)
    d = d.assign(leer=d.umsatz.isna()).sort_values(["cik", "jahr", "leer", "eingereicht"]).drop_duplicates(["cik", "jahr"], ignore_index=True)
    weg = _doppelte(d)
    d = d[~d.cik.isin(weg)].reset_index(drop=True)
    fehler, d["sprung"] = spruenge(d)
    bericht |= {"doppelte": len(weg), "ausreisser_geloescht": int(fehler.sum())}
    v = d.assign(vor=d.groupby("cik").umsatz.shift(), nach=d.groupby("cik").umsatz.shift(-1), art=np.where(fehler, "gelöscht", "Sprung"))[fehler | d.sprung]
    for z in v.assign(m=v[["vor", "umsatz", "nach"]].max(axis=1)).nlargest(40, "m").itertuples():
        print(f"{z.art} {namen[z.cik]} {z.jahr}: davor {z.vor / 1e6:.1f}, Jahr {z.umsatz / 1e6:.1f}, danach {z.nach / 1e6:.1f} Mio.")
    for j in range(2011, 2025):
        a, b = (d[(d.jahr == j + k) & (d.umsatz >= AB)].cik for k in (-1, 1))
        z = d[(d.jahr == j) & d.cik.isin(set(a) & set(b))]
        print(f"{j}: {len(set(a) & set(b))} Firmen mit Vor- und Folgejahr, ohne Zeile {len(set(a) & set(b)) - len(z)}, ohne Umsatz {int(z.umsatz.isna().sum())}")
    d.loc[fehler, ["umsatz", "op"]] = np.nan
    bericht["sprung_bleibt"] = int(d.sprung.sum())
    # Branche
    s = sub.assign(cik=sub.cik.replace(kette)).dropna(subset=["sic"]).sort_values("filed")
    d = pd.merge_asof(d.sort_values("eingereicht"), s[["cik", "filed", "sic"]], left_on="eingereicht", right_on="filed", by="cik").drop(columns="filed")
    d["sic"] = d.sic.fillna(d.cik.map(s.groupby("cik").sic.first()))
    d["name"] = d.cik.map(namen)
    d = d[["cik", "name", "sic", "jahr", "ende", "umsatz", "op", "eigenkapital", "schulden", "cash", "eingereicht", "sprung"]].sort_values(["cik", "jahr"], ignore_index=True)
    alt = d[d.umsatz.notna()].groupby("cik").umsatz.max()
    bericht["nachfolger_groesste"] = [[namen[a], namen[b]] for a, b in sorted(kette.items(), key=lambda x: -alt.get(x[1], 0))[:25]]
    da = set(d.cik[d.umsatz.notna()])
    bericht["abdeckung_jahresberichte"] = {int(j): float(g.cik.replace(kette).isin(da | weg).mean()) for j, g in sub[sub.jahresbericht & ~sub.sic.between(6000, 6999)].groupby("quartal")}
    d.attrs["bericht"] = bericht
    return d


# --- Für die Studien --------------------------------------------------------------------------------------------------

def auswahl(d: pd.DataFrame, jahr: int, ab: float = AB) -> pd.Index:
    """Firmen mit mindestens ab Dollar Umsatz in diesem Jahr, ohne Finanz, Immobilien und Versorger. Ohne Branchencode auch nicht."""
    x = d[(d.jahr == jahr) & (d.umsatz >= ab) & d.sic.notna()]
    return pd.Index(x.cik[~x.sic.between(4900, 4999) & ~x.sic.between(6000, 6999)])


def ohne_bruch(d: pd.DataFrame, firmen: pd.Index, von: int, bis: int) -> pd.Index:
    """Lässt Firmen weg, deren Umsatz zwischen von und bis um mehr als Faktor 20 springt."""
    return firmen.difference(d.cik[d.sprung & (d.jahr > von) & (d.jahr <= bis)])


def breit(d: pd.DataFrame, posten: str) -> pd.DataFrame:
    """Firmen in Zeilen, Jahre 2009 bis 2025 in Spalten."""
    return d.pivot(index="cik", columns="jahr", values=posten).reindex(columns=range(2009, 2026))


def pruefen(d: pd.DataFrame) -> dict:
    """Plausibilität ohne Blick auf Wachstum und Margen: Zahl der Firmen, bekannte Werte, Abdeckung."""
    x = d[d.jahr.between(2009, 2025)]
    gross, frei = x[x.umsatz >= AB], {j: auswahl(d, j) for j in range(2009, 2026)}
    op = x[x.op.notna()].groupby("jahr").cik.agg(set)
    spaet = gross.assign(s=(gross.eingereicht - gross.ende).dt.days > 270).groupby("jahr").s.mean()
    werte = []
    for cik, name, jahr, u, o in BEKANNT:
        z = d[(d.cik == cik) & (d.jahr == jahr)]
        ist = [None if z.empty or v != v else v / 1e9 for v in (z[["umsatz", "op"]].iloc[0] if len(z) else (0, 0))]
        werte.append({"name": name, "jahr": jahr, "umsatz": ist[0], "soll": u, "op": ist[1], "op_soll": o, "letztes_jahr": None if d[d.cik == cik].empty else int(d.jahr[d.cik == cik].max()),
                      "stimmt": all(b is None or a is not None and abs(a / b - 1) < .01 for a, b in zip(ist, (u, o)))})
    return {"je_jahr": {int(j): {"mit_umsatz": int((x.umsatz.notna() & (x.jahr == j)).sum()), "ab_100_mio": int((gross.jahr == j).sum()), "auswahl": len(f), "davon_mit_op": float(np.mean([c in op.get(j, ()) for c in f])) if len(f) else None,
                                 "erst_im_folgebericht": float(spaet.get(j, np.nan))} for j, f in frei.items()},
            "ohne_branche": float(gross.sic.isna().mean()), "op_ueber_umsatz": int((gross.op > gross.umsatz).sum()), "bekannt": werte} | d.attrs["bericht"]


def rechnen() -> dict:
    """Nur für die Datenprüfung auf dem Zweig, verschwindet mit den Studien wieder."""
    return pruefen(jahresdaten())
