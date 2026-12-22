"""Nr. 43 Vorrang für Kleine mit erfundenen Angeboten."""
import numpy as np
import pandas as pd

from lab.studien import kleinvorrang as s
from lab.studien import kleinvorrang_daten as da
from lab.studien import kleinvorrang_text as t

DECK = ('Offer to Purchase for Cash up to 1,000,000 shares of its common stock, par value $0.01 per share, at a price {preis}, net to the seller in cash. The Offer will expire on Friday, June 28, 2019. '
        'The Shares are listed on the Nasdaq under the symbol "ABCD." On May 30, 2019, the last full trading day before the announcement, the last reported sale price of the Shares was $9.50 per Share. '
        'Holders of fewer than 100 shares have priority. The Depositary will withhold U.S. federal income taxes equal to 30% of the gross proceeds.')


def test_spanne_und_fester_preis():
    assert t.preis(DECK.format(preis="not greater than $12.00 nor less than $10.00 per share")) == (10, 12)
    assert t.preis(DECK.format(preis="of not less than $10.00 and not more than $12.00 per share")) == (10, 12)
    assert t.preis(DECK.format(preis="of $11.00 per share")) == (11, 11)


def test_ganzes_dokument():
    na = [("2019-07-02", "on the final count, the Company has accepted for purchase 1,000,000 shares at a purchase price of $11.25 per share. The proration factor is approximately 61.5%.")]
    d = t.lesen(DECK.format(preis="not greater than $12.00 nor less than $10.00 per share"), na, "2019-05-31")
    assert (d["unten"], d["oben"], d["symbol"], d["kurs"], d["kurs_tag"]) == (10, 12, "ABCD", 9.5, "2019-05-30")
    assert d["art"] == "bezahlt" and d["bezahlt"] == 11.25 and d["quote"] == 61.5 and d["steuer30"] and d["vorrang"]


def test_gebuehrentabelle_ist_kein_ergebnis_und_abbruch():
    g = "* Calculated solely for purposes of determining the filing fee, based on the purchase of 1,000,000 shares at the maximum tender offer price of $12.00 per share."
    assert t.ausgang([("2019-07-02", g)], 10, 12)["art"] == "unklar"
    assert t.ausgang([("2019-07-02", g + " On June 20, 2019 the Company announced that it has terminated the Offer because of market conditions.")], 10, 12)["art"] == "abbruch"


def test_nachtraeglich_gesenkt():
    x = t.ausgang([("2008-07-01", "The Company accepted for payment a total of 7,374,179 shares of Common Stock at a purchase price of $17.50 per share.")], 18.65, 21.15)
    assert x["art"] == "darunter" and x["bezahlt"] == 17.5


def test_stichtag_vor_dem_kauf():
    e = pd.Timestamp("2003-02-07")
    a = "tendered by any shareholder who owned beneficially as of the close of business on January 30, 2003, and who continues to own beneficially as of the expiration date, an aggregate of fewer than 100 shares"
    assert t.stichtag(a, e) == pd.Timestamp("2003-01-30")
    assert t.stichtag(a.replace("January 30, 2003", "March 14, 2003"), e) is None  # Ablauf des Angebots, kein Problem
    assert t.stichtag("As of January 30, 2003, there were 41,084,731 shares outstanding. Odd lots of fewer than 100 shares owned by holders are bought first.", e) is None
    assert not t.lesen("Tenders of less than 100 shares or that are not multiples of 100 will be rejected.", [], "2003-02-07")["vorrang"]
    assert not t.lesen('Such proration will apply to all shareholders without priority, including "odd lot" holders (e.g., shareholders who own less than 100 shares).', [], "2022-11-22")["vorrang"]


def test_doppelte_und_verpasste():
    d = s.doppelte(pd.DataFrame([fall(), fall(tag=pd.Timestamp("2019-06-05")), fall(tag=pd.Timestamp("2019-09-02")), fall(firma="B", vorrang=False), fall(firma="C", stichtag=pd.Timestamp("2019-05-31")), fall(firma="D", stichtag=pd.Timestamp("2019-06-04"))]))
    i = pd.bdate_range("2019-05-20", "2019-12-20")
    x = s.pruefen(d, {"ABCD": pd.Series(9.0, index=i)})
    assert list(x["verpasst"]) == ["", "doppelt eingereicht", "", "kein Vorrang für Kleine", "Aktien schon vor dem Kauf nötig", ""]


def test_tagesschluss_nur_boersenzeit():
    d = pd.DataFrame({"timestamp": pd.to_datetime(["2019-06-03 13:30", "2019-06-03 19:59", "2019-06-03 20:00", "2019-06-04 12:00"]), "ticker": "ABCD", "close": [1.0, 2.0, 3.0, 4.0]})
    x = s.tagesschluss(d)
    assert len(x) == 1 and x["close"].iloc[0] == 2.0  # 16:00 Uhr und Vorbörse zählen nicht


def fall(**k):
    return {"firma": "A", "tag": pd.Timestamp("2019-06-03"), "pfad": "p", "unten": 10.0, "oben": 10.0, "symbol": "ABCD", "kurs_tag": pd.Timestamp("2019-05-31"), "kurs": 9.0, "steuer30": True, "vorrang": True, "stichtag": pd.NaT, "doppelt": False, "anteil": 1.0, "art": "bezahlt", "bezahlt": 10.0, "quote": None,
            "am": pd.Timestamp("2019-07-02")} | k


def test_handel_von_hand():
    i = pd.bdate_range("2019-05-20", "2019-07-20")
    c = pd.Series(9.0, index=i)
    c["2019-06-04":] = 9.5
    c["2019-07-03":] = 8.0
    d = s.pruefen(pd.DataFrame([fall(), fall(art="abbruch", bezahlt=None), fall(kurs=8.0), fall(unten=9.5, oben=9.5, bezahlt=9.5), fall(art="unklar", bezahlt=None)]), {"ABCD": c})
    assert list(d["grund"]) == ["zählt", "zählt", "Börsenkurs passt nicht zum Text", "zählt", "Ausgang unklar"]
    h = s.handeln(d, {"ABCD": c}, pd.Series(100.0, index=i))
    assert len(h) == 4 and h["kauf"].iloc[0] == pd.Timestamp("2019-06-04")
    assert abs(h["netto"].iloc[0] - (10 / 9.5 - 1 - .005)) < 1e-12 and h["sicher"].iloc[0] and abs(h["dollar"].iloc[0] - 99 * (10 - 9.5 * 1.005)) < 1e-9
    assert abs(h["netto"].iloc[1] - (8 / 9.5 - 1 - .005)) < 1e-12  # Abbruch: Verkauf am ersten Handelstag nach dem Nachtrag
    assert not h["sicher"].iloc[2]  # kein Abstand
    h = s.handeln(s.pruefen(pd.DataFrame([fall(anteil=.1)]), {"ABCD": c}), {"ABCD": c}, pd.Series(100.0, index=i))
    assert abs(h["netto"].iloc[0] - ((.1 * 10 + .9 * 8) / 9.5 - 1 - .005)) < 1e-12  # Vorrang nachträglich gestrichen


def test_auswerten():
    g = np.random.default_rng(1)
    n = 120
    tage = pd.to_datetime(g.choice(pd.date_range("2002-01-01", "2026-06-30"), n))
    p0 = g.uniform(8, 9.9, n)
    h = pd.DataFrame({"firma": "A", "tag": tage, "kauf": tage + pd.Timedelta(days=1), "ende": tage + pd.Timedelta(days=30), "art": "bezahlt", "fest": True, "unten": 10.0, "oben": 10.0, "bezahlt": 10.0, "p0": p0, "boerse": p0, "sicher": True,
                      "brutto": 10 / p0 - 1, "netto": 10 / p0 - 1.005, "spy": 0.0, "ueber": 10 / p0 - 1.005, "dollar": 99 * (10 - p0 * 1.005), "einsatz": 99 * p0, "quote": 50.0, "steuer30": True, "verpasst": "", "anteil": 1.0})
    h.loc[0, ["verpasst", "netto", "ueber"]] = ["doppelt eingereicht", 9.0, 9.0]  # darf im Ergebnis nicht auftauchen
    d = pd.DataFrame({"grund": ["zählt"] * n, "art": "bezahlt", "steuer30": True, "verpasst": h["verpasst"]})
    a = s.auswerten(d, h)
    assert a["urteil"] == "haelt" and a["kennzahlen"]["grosse"]["gross"] < a["kennzahlen"]["grosse"]["klein"]
    assert a["kennzahlen"]["steuer"]["rendite_nach"]["30"] < 0 and len(a["bild"]["beispiele"]) == n - 1
    assert a["kennzahlen"]["sicher"]["alle"]["bester"] < 1 and a["kennzahlen"]["gruende"]["doppelt eingereicht"] == 1 and a["kennzahlen"]["gruende"]["zählt"] == n - 1


def test_nachtraege_gehoeren_zum_richtigen_angebot():
    v = pd.DataFrame([("SC TO-I", "2009-11-10", "a"), ("SC TO-I/A", "2009-12-11", "b"), ("SC TO-I", "2010-03-11", "c"), ("SC TO-I/A", "2010-04-05", "d")], columns=["art", "tag", "pfad"]).assign(cik="1")
    l = da.zuordnen([{"cik": "1", "tag": "2009-11-10", "nachtraege": []}, {"cik": "1", "tag": "2010-03-11", "nachtraege": []}], v)
    assert l[0]["nachtraege"] == [["2009-12-11", "b"]] and l[1]["nachtraege"] == [["2010-04-05", "d"]]
