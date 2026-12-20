"""SEC-Lader ohne Netz: erfundene Firmen als companyfacts-Zip."""
import json
import zipfile

import pandas as pd
import pytest

from lab.studien import secdaten as s

M = 1e6


def wert(ende, val, filed, form="10-K", start=None, tage=365):
    start = start or str((pd.Timestamp(ende) - pd.Timedelta(days=tage - 1)).date())
    return {"start": start, "end": ende, "val": val, "filed": filed, "form": form}


def firma(cik, name, posten):
    return {"cik": cik, "entityName": name, "facts": {"us-gaap": {p: {"units": {"USD": w}} for p, w in posten.items()}}}


def jahre(werte, ab=2010, monat="12-31"):
    """Ein Bericht je Jahr, im Februar danach."""
    return [wert(f"{ab + i}-{monat}", v, f"{ab + i + 1}-02-20") for i, v in enumerate(werte)]


@pytest.fixture
def daten(tmp_path):
    alt, neu = firma(100, "Alt Inc", {"Revenues": jahre([200 * M, 210 * M, 220 * M]), "NetIncomeLoss": jahre([1, 2, 3])}), None
    neu = firma(200, "Neu AG", {"Revenues": [wert("2012-12-31", 220 * M, "2014-02-20"), *jahre([230 * M, 240 * M], 2013)], "NetIncomeLoss": [wert("2012-12-31", 3, "2014-02-20"), *jahre([4, 5], 2013)]})
    firmen = [
        firma(1, "Viele Posten", {
            "SalesRevenueNet": [wert("2015-12-31", 500 * M, "2016-02-20"), wert("2015-12-31", 900 * M, "2017-02-20"), wert("2015-12-31", 130 * M, "2016-02-01", tage=92), wert("2014-12-31", 1 * M, "2015-02-01", form="10-Q")],
            "Revenues": [wert("2015-12-31", 510 * M, "2016-02-20"), wert("2016-01-02", 1 * M, "2015-06-01")],
            "SalesRevenueGoodsNet": [wert("2015-12-31", 600 * M, "2016-02-20"), wert("2016-12-31", 70 * M, "2017-02-20")],
            "OperatingIncomeLoss": [wert("2015-12-31", -5 * M, "2016-02-20"), wert("2015-12-31", 9 * M, "2016-05-20", form="10-K/A")],
            "StockholdersEquity": [{"end": "2015-12-31", "val": 40 * M, "filed": "2016-02-20", "form": "10-K"}],
            "LongTermDebtNoncurrent": [{"end": "2015-12-31", "val": 10 * M, "filed": "2016-02-20", "form": "10-K"}],
            "LongTermDebtCurrent": [{"end": "2015-12-31", "val": 2 * M, "filed": "2016-02-20", "form": "10-K"}],
            "CashAndCashEquivalentsAtCarryingValue": [{"end": "2015-12-31", "val": 3 * M, "filed": "2016-02-20", "form": "10-K"}],
            "ShortTermInvestments": [{"end": "2015-12-31", "val": 4 * M, "filed": "2016-02-20", "form": "10-K"}]}),
        firma(2, "Januar", {"Revenues": [wert("2016-01-31", 300 * M, "2016-03-20"), wert("2017-06-03", 310 * M, "2017-08-01", tage=371)]}),
        alt, neu,
        firma(3, "Mutter", {"Revenues": jahre([300 * M, 310 * M, 320 * M]), "OperatingIncomeLoss": jahre([30, 31, 32])}),
        firma(4, "Tochter", {"Revenues": jahre([300 * M, 310 * M, 320 * M]), "OperatingIncomeLoss": jahre([30, 31, 32])}),
        firma(5, "Tippfehler", {"Revenues": jahre([400 * M, 410 * 1e3, 420 * M, 430 * M])}),
        firma(6, "Springer", {"Revenues": jahre([1 * M, 1 * M, 500 * M, 500 * M])}),
        *[firma(c, "Einmal gemeinsam", {"Revenues": jahre([150 * M]), "NetIncomeLoss": jahre([7])}) for c in (9, 10)],
        firma(7, "Winzling", {"Revenues": jahre([1e3, 1 * M, 50 * M])}),
        {"cik": 8, "facts": {}},
    ]
    z = tmp_path / "f.zip"
    with zipfile.ZipFile(z, "w") as f:
        for x in firmen:
            f.writestr(f"CIK{x.pop('cik'):010d}.json", json.dumps(x))  # manche Dateien nennen die Nummer nur im Namen
    branchen = []
    for jahr, zeilen in {2012: [(100, 7370), (3, 2000), (5, 2000), (6, 2000)], 2015: [(1, 3570)], 2016: [(2, 4911)], 2017: [(1, 6020)]}.items():
        with zipfile.ZipFile(q := tmp_path / f"{jahr}.zip", "w") as f:
            f.writestr("sub.txt", "adsh\tcik\tname\tsic\tform\tfiled\n" + "".join(f"a\t{c}\tx\t{b}\t10-K\t{jahr}0215\n" for c, b in zeilen))
        branchen.append(s.branchen({jahr: q}))
    return s.aufbereiten(s.rohdaten(z), pd.concat(branchen, ignore_index=True))


def zeile(d, cik, jahr):
    return d[(d.cik == cik) & (d.jahr == jahr)].iloc[0]


def test_zuerst_eingereicht_und_groesster_gesamtposten(daten):
    x = zeile(daten, 1, 2015)
    assert (x.umsatz, x.op, x.eigenkapital, x.schulden, x.cash) == (510 * M, -5 * M, 40 * M, 12 * M, 7 * M)
    assert str(x.eingereicht.date()) == "2016-02-20" and x.sic == 3570
    assert zeile(daten, 1, 2016).umsatz == 70 * M  # nur Warenumsatz gemeldet
    assert len(daten[daten.cik == 1]) == 2 and not daten.duplicated(["cik", "jahr"]).any()


def test_geschaeftsjahr():
    e = pd.Series(pd.to_datetime(["2016-01-02", "2016-01-31", "2016-05-31", "2017-06-03", "2016-06-30", "2016-12-31"]))
    assert s.geschaeftsjahr(e).tolist() == [2015, 2015, 2015, 2016, 2016, 2016]


def test_nachfolger_doppelte_und_spruenge(daten):
    n = daten[daten.cik == 200]
    assert n.jahr.tolist() == [2010, 2011, 2012, 2013, 2014] and set(n.name) == {"Neu AG"} and 100 not in set(daten.cik) and n.sic.eq(7370).all()
    assert 3 in set(daten.cik) and 4 not in set(daten.cik)
    assert pd.isna(zeile(daten, 5, 2011).umsatz) and daten[daten.cik == 5].umsatz.count() == 3 and not daten[daten.cik == 5].sprung.any()
    assert daten[daten.cik == 6].sprung.tolist() == [False, False, True, False]
    assert daten[daten.cik == 7].umsatz.count() == 3 and not daten[daten.cik == 7].sprung.any()
    b = daten.attrs["bericht"]
    assert (b["nachfolger"], b["doppelte"], b["ausreisser_geloescht"], b["sprung_bleibt"]) == (1, 1, 1, 1)


def test_auswahl(daten, monkeypatch):
    monkeypatch.setattr(s, "BEKANNT", [(1, "Viele Posten", 2015, .51, -.005)])
    assert set(s.auswahl(daten, 2015)) == {1} and set(s.auswahl(daten, 2012)) == {3, 5, 6, 200}
    assert set(s.ohne_bruch(daten, s.auswahl(daten, 2012), 2011, 2016)) == {3, 5, 200}
    assert s.pruefen(daten)["je_jahr"][2012]["auswahl"] == 4
    assert daten[s.zacken(daten)].empty
    monkeypatch.setattr(s, "BEKANNT", [(1, "Viele Posten", 2015, .9, None)])
    with pytest.raises(RuntimeError):
        s.pruefen(daten)


def test_kette_nimmt_den_fruehesten_nachfolger():
    """Passen zwei neue Nummern zur selben alten, gilt die mit dem früheren ersten Bericht, egal in welcher Reihenfolge sie stehen."""
    r = pd.DataFrame([
        (1, "Alt", "Revenues", "2011-12-31", "2012-02-20", 300 * M, "2012-02-20", 300 * M), (1, "Alt", "NetIncomeLoss", "2011-12-31", "2012-02-20", 7, "2012-02-20", 7),
        (2, "Früh", "Revenues", "2011-12-31", "2013-02-20", 300 * M, "2014-02-20", 300 * M), (2, "Früh", "NetIncomeLoss", "2011-12-31", "2013-02-20", 7, "2014-02-20", 7),
        (3, "Spät", "Revenues", "2011-12-31", "2013-03-20", 300 * M, "2013-03-20", 300 * M), (3, "Spät", "NetIncomeLoss", "2011-12-31", "2013-03-20", 7, "2013-03-20", 7),
    ], columns=["cik", "name", "posten", "ende", "erst", "wert", "letzt", "wert_letzt"])
    for k in ("ende", "erst", "letzt"):
        r[k] = pd.to_datetime(r[k])
    assert s._nachfolger(r)[1] == 2
