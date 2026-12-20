"""Gegenrechnung Insider (Nr. 31) mit erfundenen Meldungen und Kursen, ohne Netz."""
import io
import zipfile

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from lab.studien import gegen31 as g

SUB = ["ACCESSION_NUMBER", "FILING_DATE", "PERIOD_OF_REPORT", "DOCUMENT_TYPE", "ISSUERCIK", "ISSUERTRADINGSYMBOL", "REMARKS"]
OWN = ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNERNAME", "RPTOWNER_RELATIONSHIP"]
TR = ["ACCESSION_NUMBER", "NONDERIV_TRANS_SK", "SECURITY_TITLE", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES", "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"]


def sec_datum(t) -> str:
    return pd.Timestamp(t).strftime("%d-%b-%Y").upper()


def sec_zip(sub: list, own: list, tr: list, kaputt: bool = False) -> bytes:
    text = lambda kopf, zeilen: "\t".join(kopf) + "\n" + "".join("\t".join(map(str, z)) + "\n" for z in zeilen)
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("SUBMISSION.tsv", text(SUB, sub))
        z.writestr("REPORTINGOWNER.tsv", text(OWN, own))
        z.writestr("NONDERIV_TRANS.tsv", text(TR, tr) + ("kaputt\tzeile\tmit\tzu\tvielen\tfeldern\tx\ty\tz\tw\n" if kaputt else ""))
    return b.getvalue()


def acc(i: int, j: int = 16) -> str:
    return f"{i:010d}-{j:02d}-{i % 1000000:06d}"


# --- Meldungen lesen und einteilen ---------------------------------------------------------------------------------------

def test_quartal_filtert_formular_rollen_und_codes():
    f = sec_datum("2016-03-31")
    sub = [(acc(1), f, "", "4", 1, "abc ", '"Bemerkung'), (acc(2), f, "", "4/A", 1, "ABC", ""), (acc(3), f, "", "4", 1, "ABC", ""),
           (acc(4), f, "", "4", 2, "XYZ", ""), (acc(5), f, "", "5", 2, "XYZ", "")]
    own = [(acc(1), 11, "A", "Director"), (acc(2), 11, "A", "Director"), (acc(3), 12, "B", "Other"),
           (acc(4), 13, "C", "Officer"), (acc(4), 14, "D", "Other"), (acc(5), 13, "C", "Officer")]
    t = sec_datum("2016-03-29")
    tr = [(acc(1), 1, "Common", t, "P", 100, 10, "A"), (acc(1), 2, "Common", t, "S", 50, 0, "D"), (acc(1), 3, "Common", t, "A", 50, 0, "A"),
          (acc(2), 1, "Common", t, "P", 100, 10, "A"), (acc(3), 1, "Common", t, "P", 100, 10, "A"),
          (acc(4), 1, "Common", t, "S", 10, 20, "D"), (acc(4), 2, "Common", sec_datum("2014-06-02"), "S", 5, 20, "D"), (acc(4), 2, "Common", t, "S", 5, 20, "D"),
          (acc(5), 1, "Common", t, "P", 100, 10, "A")]
    x = g.quartal(sec_zip(sub, own, tr, kaputt=True))
    a = x["gesch"].set_index("acc")
    assert sorted(a.index) == [116000001, 416000004]
    assert a.loc[116000001, "symbol"] == "ABC" and a.loc[116000001, "kauf"] == 1000 and a.loc[116000001, "verk"] == 0
    assert a.loc[416000004, "verk"] == 200 + 100  # doppelte Zeile (gleiche SK) zählt einmal
    assert sorted(x["melder"]["cik"]) == [11, 13]
    h = x["hist"].set_index(["cik", "ym"])
    assert (13, 2014 * 12 + 5) in h.index and (11, 2016 * 12 + 2) in h.index and len(h) == 3
    assert x["zahl"]["geschaefte"] == 3 and x["zahl"]["verlorene_zeilen"] == 1 and x["zahl"]["nur_other"] == 2


def hist(zeilen):
    """(cik, Jahr, Monat 1-12, Meldetag)"""
    return pd.DataFrame({"cik": [z[0] for z in zeilen], "ym": [z[1] * 12 + z[2] - 1 for z in zeilen], "fdatum": pd.to_datetime([z[3] for z in zeilen])})


def test_einteilung_routine_gezielt_und_meldefrist():
    h = hist([(1, 2013, 3, "2013-03-05"), (1, 2014, 3, "2014-03-05"), (1, 2015, 3, "2015-03-05"), (1, 2015, 7, "2015-07-05"),
              (2, 2013, 1, "2013-01-05"), (2, 2014, 2, "2014-02-05"), (2, 2015, 3, "2015-03-05"),
              (3, 2013, 1, "2013-01-05"), (3, 2015, 1, "2015-01-05"),
              (4, 2013, 5, "2013-05-05"), (4, 2014, 5, "2014-05-05"), (4, 2015, 12, "2016-02-03"),
              (5, 2013, 5, "2013-05-05"), (5, 2014, 5, "2014-05-05"), (5, 2015, 5, "2016-01-20")])
    s = g.einteilung(h, [2016, 2017]).set_index(["jahr", "cik"])["st"]
    assert s[(2016, 1)] == 2 and s[(2016, 2)] == 1 and s[(2016, 5)] == 2
    assert (2016, 3) not in s.index and (2016, 4) not in s.index  # Lücke im Jahr, Meldung nach Ende Januar
    assert (2017, 1) not in s.index  # 2016 nicht gehandelt


def test_mehrere_melder_auf_einer_meldung():
    gesch = pd.DataFrame({"acc": [1, 2, 3, 4], "fdatum": pd.to_datetime(["2016-05-02"] * 4), "symbol": ["A", "B", "C", "D"], "kauf": [10.0, 10, 10, 0], "verk": [0.0, 0, 0, 7]})
    melder = pd.DataFrame({"acc": [1, 1, 2, 2, 3, 4], "cik": [7, 9, 7, 8, 8, 7]})
    status = pd.DataFrame({"jahr": [2016, 2016], "cik": [7, 8], "st": [1, 2]})  # 7 gezielt, 8 Routine, 9 nicht eingeteilt
    gz = g.signale(gesch, melder, status, "gezielt").set_index("symbol")["netto"]
    rt = g.signale(gesch, melder, status, "routine").set_index("symbol")["netto"]
    assert gz.to_dict() == {"A": 10, "D": -7} and rt.to_dict() == {"C": 10}
    assert len(g.signale(gesch, melder, status, "alle")) == 4


def test_datum_mit_tippfehlern():
    d = g.datum(pd.Series(["31-MAR-2016", "13-NOV-0019", "", "2016-03-31", "01-jan-2006"], dtype=str))
    assert list(d.isna()) == [False, True, True, False, False] and d.iloc[3] == pd.Timestamp("2016-03-31") and d.dtype == "datetime64[ns]"


def test_kuerzel_stammaktien():
    assert all(map(g.stammaktie, ["A", "AAPL", "GOOGL", "BRKB"])) and not any(map(g.stammaktie, ["ABCDW", "ABCDU", "ABCDR", "BRK.B", "AB1", ""]))


# --- Kurse und Splits ----------------------------------------------------------------------------------------------------

def kurse(reihen: dict) -> g.Kurse:
    """reihen: Name -> (Schlusskurse, Aktienzahlen), Tage ab 1.6.2020 durchgezählt."""
    namen = np.array(sorted(reihen))
    teile = [(np.full(len(c), i), 18414 + np.arange(len(c)), np.asarray(c, float), np.asarray(s, float)) for i, n in enumerate(namen) for c, s in [reihen[n]]]
    gg, t, c, s = (np.concatenate([x[j] for x in teile]) for j in range(4))
    o = np.random.default_rng(0).permutation(len(gg))  # unsortiert hineingeben
    return g.Kurse(namen, gg[o], t[o], c[o], s[o], (c * s)[o])


def test_split_korrektur_nach_regel_29():
    n = 200
    eins = np.ones(n)
    def stufe(i, a, b):
        return np.where(np.arange(n) < i, a, b)
    k = kurse({"A": (stufe(50, 100, 50) * (1 + .001 * np.arange(n)), stufe(60, 1e6, 2e6)),  # 2:1, Aktienzahl 10 Tage später
               "B": (stufe(50, 100, 50), eins * 1e6),  # Absturz ohne neue Aktien
               "C": (stufe(50, 2, 20), stufe(50, 1e7, 1e6)),  # umgekehrt 1:10
               "D": (stufe(50, 90, 60), stufe(70, 1e6, 1.5e6)),  # 3:2
               "E": (stufe(50, 100, 52), stufe(55, 1e6, 2e6)),  # passt nicht zum Verhältnis (3 % Spielraum)
               "F": (stufe(50, 100, 50), stufe(185, 1e6, 2e6))})  # Aktienzahl erst nach 130 Tagen
    r = pd.Series(k.r, [k.namen[i] + str(t - 18414) for i, t in zip(k.g, k.tag)])
    assert r["A50"] == pytest.approx(50 * 1.05 * 2 / (100 * 1.049) - 1) and abs(r["A50"]) < .002
    assert r["B50"] == pytest.approx(-.5) and r["C50"] == pytest.approx(0) and r["D50"] == pytest.approx(0)
    assert r["E50"] == pytest.approx(-.48) and r["F50"] == pytest.approx(-.5)
    assert len(k.splits) == 3 and k.spruenge == 6
    i = k.nummer["A"]
    assert k.wert(np.array([i]), 18414 + 199)[0] / k.wert(np.array([i]), 18414)[0] == pytest.approx(1.199 * 2 / 2, rel=1e-9)


def test_letzter_kurs_nach_dem_ende_und_doppelte_zeilen():
    namen = np.array(["A", "B"])
    k = g.Kurse(namen, np.array([0, 0, 0, 1, 1, 1]), np.array([10, 11, 11, 10, 11, 12]), np.array([10, 11, 12, 5, 5, 6.0]), np.ones(6), np.ones(6))
    assert k.doppelt == 1
    a = k.wert(np.array([0, 0, 1, 1]), 20)
    assert a[0] == pytest.approx(1.2) and a[2] == pytest.approx(1.2)
    assert np.isnan(k.wert(np.array([1]), 9)[0]) and list(k.letzter) == [11, 12]


def test_datumsspalten():
    t = pd.to_datetime(["2016-01-04", "2026-10-21"])
    want = t.to_numpy().astype("datetime64[D]").astype("int64")
    for a in (pa.array(t.date, pa.date32()), pa.array(t, pa.timestamp("ns", tz="UTC")), pa.array(["2016-01-04", "2026-10-21T00:00:00"]), pa.array(t, pa.timestamp("ms"))):
        assert list(g.tage(pa.chunked_array([a]))) == list(want)


# --- Depot und Statistik -------------------------------------------------------------------------------------------------

def test_depot_von_hand():
    p = pd.Period("2016-01", "M")
    s = lambda d: pd.Series(d, dtype=float)
    ziele = {p: (s({1: .5, 2: .5}), s({3: .5, 4: .5})), p + 1: (s({1: .5, 2: .5}), s({3: .5, 4: .5})), p + 2: (s({}), s({}))}
    ren = {p: s({1: .1, 2: 0, 3: .05, 4: -.05}), p + 1: s({1: 0, 2: 0, 3: 0, 4: 0}), p + 2: s({})}
    d = g.depot(ziele, ren)
    lf = .01 / 12
    assert d.loc[p + 1, "netto"] == pytest.approx(.05 - lf - .002) and d.loc[p + 1, "umsatz"] == pytest.approx(2)
    nav = 1 + .05 - lf
    um = abs(.5 - .55 / nav) + abs(.5 - .5 / nav) + abs(.5 - .525 / nav) + abs(.5 - .475 / nav)
    assert d.loc[p + 2, "netto"] == pytest.approx(-lf - .001 * um) and d.loc[p + 2, "brutto"] == 0
    assert d.loc[p + 3, "umsatz"] == pytest.approx(2 / (1 - lf)) and d.loc[p + 3, "netto"] == pytest.approx(-.002 / (1 - lf)) and np.isnan(d.loc[p + 3, "kauf"])
    o = g.depot(ziele, ren, kosten=(1e-3, 0), leihe=0)
    assert o.loc[p + 1, "netto"] == pytest.approx(.05 - .001)


def test_newey_west_und_alpha():
    rng = np.random.default_rng(5)
    x = rng.normal(.01, .02, 500)
    assert g.nw_t(x, 0) == pytest.approx(x.mean() / np.sqrt(x.var() / len(x)))
    i = pd.period_range("2000-01", periods=400, freq="M")
    f = pd.DataFrame(rng.normal(0, .04, (400, 6)), i, g.FAKTOREN)
    y = pd.Series(.004 + .8 * f["Mkt-RF"] - .5 * f["Mom"] + rng.normal(0, .002, 400), i)
    a = g.alpha(y, f)
    assert a["alpha"] == pytest.approx(.004, abs=3e-4) and a["t"] > 20 and a["beta"]["Mom"] == pytest.approx(-.5, abs=.02)
    t = [g.nw_t(np.random.default_rng(s).normal(0, 1, 120)) for s in range(300)]
    assert .85 < np.std(t) < 1.25


# --- Ganze Rechnung mit erfundener Welt ----------------------------------------------------------------------------------

def welt(monkeypatch, effekt: float, seed: int = 3):
    """56 Firmen, je drei Melder, Geschäfte in zufälligen Monaten. Netto-Käufe steigen im Folgemonat um effekt, Verkäufe fallen."""
    rng = np.random.default_rng(seed)
    for a, b in {"ERSTES": (2013, 1), "LETZTES": (2017, 4), "BILDUNG": ("2016-01", "2017-12"), "HALB": "2017-01", "TEILE": 2}.items():
        monkeypatch.setattr(g, a, b)
    namen = [a + b + "X" for a in "ABCDEFGH" for b in "KLMNOPQ"]
    n = len(namen)
    zeilen, nummer = {}, 0
    richtung = {}
    for f in range(n):
        for j in range(3):
            cik = 1000 + 10 * f + j
            for m in pd.period_range("2013-01", "2017-12", freq="M"):
                if rng.random() < .35:
                    nummer += 1
                    t = m.start_time + pd.Timedelta(days=int(rng.integers(0, 25)))
                    fd = t + pd.Timedelta(days=1)
                    kauf = rng.random() < .5
                    q = (fd.year, (fd.month - 1) // 3 + 1)
                    s, o, r = zeilen.setdefault(q, ([], [], []))
                    a = acc(nummer, fd.year % 100)
                    s.append((a, sec_datum(fd), "", "4", f, namen[f], ""))
                    o.append((a, cik, "X", "Director,Officer" if j else "TenPercentOwner"))
                    r.append((a, 1, "Common", sec_datum(t), "P" if kauf else "S", 1000, 50, "A" if kauf else "D"))
                    richtung[(f, fd.to_period("M"))] = richtung.get((f, fd.to_period("M")), 0) + (1 if kauf else -1)
    daten = {g.SEC.format(j=j, q=q): sec_zip(*zeilen.get((j, q), ([], [], []))) for j, q in g.quartale()}

    tage = pd.bdate_range("2016-01-01", "2018-03-30")
    monat = tage.to_period("M")
    letzte = pd.Series(np.arange(len(tage)), tage).groupby(monat).max()
    r = rng.normal(0, .01, (len(tage), n))
    for m in pd.period_range("2016-01", "2017-12", freq="M"):
        e, x = letzte[m] + 1, letzte[m + 1] + 1  # Schluss des ersten Handelstags nach dem Monatsende
        for f in range(n):
            r[e + 1: x + 1, f] += effekt * np.sign(richtung.get((f, m), 0)) / (x - e)
    close = 50 * np.cumprod(1 + r, axis=0)
    shares = np.tile(2e7 * (1 + np.arange(n)), (len(tage), 1))
    close[100:, 0] /= 2  # Split 2:1 bei der ersten Firma, Aktienzahl fünf Tage später
    shares[105:, 0] *= 2
    lang = pd.DataFrame({"date": np.repeat(tage, n), "symbol": np.tile(namen, len(tage)), "close": close.ravel(), "shares": shares.ravel()})
    lang["market_cap"] = lang["close"] * lang["shares"]
    for i, (typ, teil) in enumerate([(pa.timestamp("ns"), lang[lang["symbol"] < "E"]), (pa.date32(), lang[lang["symbol"] >= "E"])]):
        b = io.BytesIO()
        tab = pa.table({"date": pa.array(teil["date"].dt.date if typ == pa.date32() else teil["date"], typ), "close": teil["close"], "shares": teil["shares"].astype("int64"),
                        "market_cap": teil["market_cap"], "symbol": teil["symbol"]})
        pq.write_table(tab, b)
        daten[g.KURSE.format(i=i)] = b.getvalue()

    fi = pd.date_range("2015-01-31", "2018-12-31", freq="ME")
    fak = pd.DataFrame(rng.normal(0, 2, (len(fi), 6)), fi, ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"])
    mom = pd.DataFrame({"Mom": rng.normal(0, 2, len(fi))}, fi)
    monkeypatch.setattr(g.w, "holen", lambda url, name, kopf=None, tage=7: daten[url])
    monkeypatch.setattr(g.w, "sec_kopf", lambda: {})
    monkeypatch.setattr(g.w, "french", lambda name: {"Jahr": pd.DataFrame({"Mom": [1.0]}, ["2016"]), "Monat": mom} if "Momentum" in name else {"Monat": fak})


def test_eingebauter_effekt_wird_gefunden(monkeypatch):
    welt(monkeypatch, .03)
    x = g.rechnen()
    k = x["kennzahlen"]
    assert x["urteil"] == "haelt" and all(c["erfuellt"] for c in x["kriterien"])
    assert x["von"] == "2016-02" and x["bis"] == "2018-01" and k["nach_kosten"]["monate"] == 24
    assert k["nach_kosten"]["mittel"] > .02 and k["vor_kosten"]["mittel"] > k["nach_kosten"]["mittel"]
    assert k["anzahl"]["kauf_min"] >= 5 and k["anzahl"]["verk_min"] >= 5
    assert k["kaufseite_minus_alle"] > 0 and k["alle_minus_verkaufsseite"] > 0
    assert any("1 Splits erkannt" in h for h in x["hinweise"])
    assert abs(k["extreme"][0]["r"]) < .4  # der Split erscheint nicht als Rendite
    assert len(x["bild"]["reihen"]["vor Kosten"]) == 25 and x["bild"]["start"] == "2016-01"
    assert k["melder_je_jahr"]["2016"]["gezielt"] > k["melder_je_jahr"]["2016"]["routine"] > 0


def test_reiner_zufall_wird_nicht_gefunden(monkeypatch):
    welt(monkeypatch, 0.0, seed=4)
    x = g.rechnen()
    assert x["urteil"] != "haelt" and not x["kriterien"][0]["erfuellt"]
    assert abs(x["kennzahlen"]["vor_kosten"]["t"]) < 2.5
