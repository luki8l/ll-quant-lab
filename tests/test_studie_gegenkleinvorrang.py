"""Gegenrechnung Nr. 43, ohne Netz: Muster an erfundenen Sätzen."""
import datetime as dt

from lab.studien import gegenkleinvorrang_lesen as g

SPANNE = g.saeubern("Offer to Purchase for Cash by ACME CORP Up to 2,000,000 Shares of its Common Stock At a Purchase Price Not Greater Than $12.50 Nor Less Than $10.50 Per Share. "
          "We will pay a price not greater than $12.50 nor less than $10.50 per share, net to the seller in cash. The shares are listed on the New York Stock Exchange under the symbol \"ACM.\" "
          "On March 3, 2005, the last full trading day before the announcement, the last reported sale price of the shares on the NYSE was $10.11 per share. "
          "The offer will expire at 12:00 midnight, New York City time, on April 4, 2005, unless extended. "
          "Odd lots. We will first purchase shares from any person who owned beneficially or of record, as of the close of business on March 1, 2005, an aggregate of fewer than 100 shares and tenders all of them (odd lot priority). "
          "We will withhold U.S. federal income tax at a rate of 30% from the gross proceeds.").strip()


def test_spanne_kurs_frist():
    p = g.preis(SPANNE)
    assert (p["art"], p["min"], p["max"]) == ("spanne", 10.5, 12.5)
    assert g.kuerzel(SPANNE) == ["ACM"]
    assert g.genannt(SPANNE, dt.date(2005, 3, 4))[0] == (dt.date(2005, 3, 3), 10.11)
    assert g.frist(SPANNE, dt.date(2005, 3, 4)) == "2005-04-04"
    assert g.einbehalt(SPANNE) and g.kleinvorrang(SPANNE)["stich"]


def test_fest_und_bruch():
    t = "We are offering to purchase 100,000 shares at a purchase price of $11 1/4 per share, net to the seller in cash. The closing price on Nasdaq on January 5, 2001 was $9.50."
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
