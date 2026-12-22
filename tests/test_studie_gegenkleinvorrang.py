"""Gegenrechnung Nr. 43, ohne Netz: Muster an erfundenen Sätzen."""
import datetime as dt

import numpy as np
import pandas as pd

from lab.studien import gegenkleinvorrang as s
from lab.studien import gegenkleinvorrang_lesen as g

SPANNE = g.saeubern("Offer to Purchase for Cash by ACME CORP Up to 2,000,000 Shares of its Common Stock At a Purchase Price Not Greater Than $12.50 Nor Less Than $10.50 Per Share. "
          "We will pay a price not greater than $12.50 nor less than $10.50 per share, net to the seller in cash. The shares are listed on the New York Stock Exchange under the symbol \"ACM.\" "
          "On March 3, 2005, the last full trading day before the announcement, the last reported sale price of the shares on the NYSE was $10.11 per share. "
          "The purchase price will not be greater than $12.50 nor less than $10.50 per share. The offer will expire at 12:00 midnight, New York City time, on April 4, 2005, unless extended. "
          "Odd lots. We will first purchase shares from any person who owned beneficially or of record, as of the close of business on March 1, 2005, an aggregate of fewer than 100 shares and tenders all of them (odd lot priority). "
          "We will withhold U.S. federal income tax at a rate of 30% from the gross proceeds.").strip()


def test_spanne_kurs_frist():
    p = g.preis(SPANNE)
    assert (p["art"], p["min"], p["max"]) == ("spanne", 10.5, 12.5)
    assert g.kuerzel(SPANNE) == ["ACM"]
    assert g.genannt(SPANNE, dt.date(2005, 3, 4))[0] == (dt.date(2005, 3, 3), 10.11)
    assert g.frist(SPANNE, dt.date(2005, 3, 4)) == "2005-04-04"
    assert g.einbehalt(SPANNE)


def test_fest_und_bruch():
    t = "We are offering to purchase 100,000 shares at a purchase price of $11 1/4 per share, net to the seller in cash. The closing price on Nasdaq on January 5, 2001 was $9.50. The purchase price is $11 1/4 per share. You will receive $11 1/4 per share in cash."
    p = g.preis(t)
    assert (p["art"], p["min"]) == ("fest", 11.25)
    assert g.genannt(t, dt.date(2001, 1, 9)) == [(dt.date(2001, 1, 5), 9.5)]


def test_ausgang():
    p = g.preis(SPANNE)
    a = g.ausgang("Acme has accepted for purchase 1,234,567 shares at a purchase price of $11.25 per share, for a total cost of $13.9 million. The offer was to buy at a price not greater than $12.50 nor less than $10.50 per share.", p)
    assert a["zahlt"][0][0] == 11.25 and not a["ab"]
    b = g.ausgang("Acme announced today that it has terminated its tender offer because a condition was not satisfied. No shares were purchased.", p)
    assert b["ab"] and not b["zahlt"]
    c = g.ausgang("We may terminate the offer if a condition is not met.", p)
    assert not c["ab"] and not c["zahlt"]


def test_saeubern():
    assert g.saeubern("<p>at $ 10<b>.</b>50&nbsp;per&#160;share</p><td>U.S. $9½</td>").strip() == "at $10.50 per share $9 1/2"


def test_tagesschluss_nur_bis_16_uhr():
    t = pd.DataFrame({"timestamp": pd.to_datetime(["2005-03-07 14:29", "2005-03-07 14:30", "2005-03-07 20:59", "2005-03-07 21:00", "2005-07-07 19:59", "2005-07-07 20:00"], utc=True), "close": [1., 2, 3, 4, 5, 6], "volume": 1., "ticker": "ACM"})
    d = s.tagesschluss(t)
    assert list(d["schluss"]) == [3, 5] and list(d["tag"]) == ["2005-03-07", "2005-07-07"]


def test_rechnen_von_hand():
    tage = pd.bdate_range("2005-03-01", "2005-05-31")
    kurse = {"ACM": pd.DataFrame({"schluss": 10.11, "stueck": 1000.}, index=tage)}
    kurse["ACM"].loc["2005-03-07":, "schluss"] = 10.2
    spy = pd.Series(np.linspace(100, 110, len(tage)), tage)
    a = {"firma": "ACME", "tag": "2005-03-04", "nachtraege": [["2005-04-06", "x"]]}
    e = {"da": True, "kuerzel": ["ACM"], "preis": g.preis(SPANNE), "kurs": g.genannt(SPANNE, dt.date(2005, 3, 4)), "klein": g.kleinvorrang(SPANNE, dt.date(2005, 3, 5)), "tausch": 0, "kanada": False, "frist": "2005-04-04", "aus": [["2005-04-06", g.ausgang("On April 6, 2005 Acme has accepted for purchase 1,234,567 shares at a purchase price of $11.25 per share.", {})]]}
    r = s.rechnen_ein(a, e, kurse, spy)
    assert r["kauf"] == "2005-03-07" and r["regel"] and r["was"] == "gezahlt"
    assert abs(r["rendite"] - (11.25 / 10.2 - 1.005)) < 1e-12
    assert abs(r["spy"] - (spy["2005-04-06"] / spy["2005-03-07"] - 1)) < 1e-12
    e["aus"] = [["2005-04-06", g.ausgang("Acme has terminated its tender offer. The Company will not accept for payment any shares.", {})]]
    kurse["ACM"].loc["2005-04-07", "schluss"] = 5.1
    assert abs(s.rechnen_ein(a, e, kurse, spy)["rendite"] - (-.505)) < 1e-12
    kurse["ACM"].loc["2005-03-07", "schluss"] = 10.46
    assert not s.rechnen_ein(a, e, kurse, spy)["regel"]


def test_gebuehrentabelle_zaehlt_nicht():
    t = "CALCULATION OF FILING FEE Transaction value $12,500 This amount assumes the purchase of 1,000,000 shares at the maximum price of $12.50 per share. Check the box if any part of the fee is offset. " + "x " * 400 + "Acme will purchase 900,000 shares at a purchase price of $11.00 per share in the offer."
    assert g.ausgang(t, {})["zahlt"][0][0] == 11.0


def test_stichtag():
    k = g.kleinvorrang(SPANNE, dt.date(2005, 3, 5))
    assert k["stich"] == [("2005-03-01", 1)] and k["dafuer"]
    ohne = "The term odd lots means all shares tendered by any person who beneficially owns fewer than 100 shares and so certifies. The offer expires on April 4, 2005."
    assert not g.kleinvorrang(ohne, dt.date(2005, 3, 5))["stich"]


def test_kennzahlen():
    d = s.zahlen([{"mehr": .1}, {"mehr": .3}, {"mehr": -.1}])
    assert abs(d["mittel"] - .1) < 1e-12 and abs(d["t"] - .1 / (.2 / 3 ** .5)) < 1e-9 and abs(d["gewinner"] - 2 / 3) < 1e-12


def test_fehler_aus_dem_ersten_lauf():
    ohne = "Such proration will apply to all shareholders without priority, including \"odd lot\" holders (shareholders who own less than 100 shares)."
    assert g.kleinvorrang(ohne, dt.date(2020, 1, 1))["ohne"] == 1 and not g.kleinvorrang(SPANNE, dt.date(2005, 3, 5))["ohne"]
    assert g.kanada("at a price not less than C$78.50 per share", 78.5) and g.kanada("All dollar amounts in this offer are in Canadian dollars.", 78.5)
    assert not g.kanada("All references to dollars or $ are to US dollars and references to C$ are to Canadian dollars. Price $9.00", 9.0)
    frueh = g.ausgang("The offer is scheduled to expire on March 23, 2001. As of March 6, 2001 approximately 628,049 shares had been validly tendered at $8.00 per share.", {})
    assert not frueh["ja"]
    zahl = g.preis("Dutch auction. dutch auction. dutch auction. " + "a purchase price of $26.00 per share. " * 5 + "a purchase price of $24.50 per share. " * 3)
    assert (zahl["art"], zahl["min"], zahl["max"]) == ("spanne", 24.5, 26.0)


def test_nachtraege_des_naechsten_angebots_zaehlen_nicht():
    liste, doppelt = s.angebote()
    webmd = next(a for a in liste if a["firma"].startswith("WebMD") and a["tag"] == "2009-11-10")
    assert webmd["fremde"] == 3 and not webmd["nachtraege"]
    assert len({(a["cik"], a["tag"]) for a in liste}) == len(liste) == 828 - doppelt
