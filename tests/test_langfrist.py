"""Rechenkern der Langfrist-Zone, ohne Netz und nur mit erfundenen Firmen."""
import numpy as np
import pytest

from lab import langfrist as l
from lab.aktien import GROESSEN, geschafft

ZUG = l.ziehungen()


def von_hand(umsatz, g, m0, normal, a, q, b, e2, ku, netto, r):
    """Dieselbe Rechnung noch einmal, Jahr für Jahr und vorwärts statt rückwärts abgezinst."""
    s, barwert, rest, s5 = umsatz, 0.0, 0.0, None
    for t in range(1, 11):
        neu = s * (1 + max(-.6, g * (2 - 2 * (t - 1) / 9) - .025 * (1 - 2 * (t - 1) / 9)))
        c = a + (1 - a) * q**t
        m = normal + c * (m0 - normal) + b * (1 - c * c) ** .5 * e2
        cf = neu * m - max(0.0, neu - s) / ku
        if t <= 5:
            barwert += cf / (1 + r) ** t
        else:
            rest += cf / (1 + r) ** (t - 5)
        s = neu
        s5 = s if t == 5 else s5
    rest += max(0.0, s * 1.025 * m - s * .025 / ku) / (r - .025) / (1 + r) ** 5
    return max(0.0, barwert + max(rest, .5 * s5 / ku) / (1 + r) ** 5 + netto)


@pytest.mark.parametrize("umsatz,g,m0,gross,normal,e2,ku,netto,r", [
    (30.0, .05, .11, True, .085, 0.0, 1.4, -12.0, .095), (.8, .06, .09, False, .049, 0.0, 1.2, 0.0, .115), (7.0, .33, .20, True, .149, 1.3, 1.5, 4.9, .095),
    (2.0, -.12, .03, False, .049, -.4, .5, 1.0, .115), (5.0, -.55, .20, True, .08, .2, 2.5, 0.0, .095)])
def test_wert_stimmt_mit_handrechnung(umsatz, g, m0, gross, normal, e2, ku, netto, r):
    a, q, b = (.624, .761, .043) if gross else (.422, .526, .083)
    v = l.werte(umsatz, l.jahre(np.array([g])), l.margen(m0, normal, gross, np.array([e2])), ku, netto, r)[0]
    assert v == pytest.approx(von_hand(umsatz, g, m0, normal, a, q, b, e2, ku, netto, r), abs=1e-6)


def test_mitte_der_grundrate_von_hand():
    # Über 50 Mrd. Dollar von 2015 schrumpfen 41,1 %, 37,8 % wachsen real 0 bis 5 %. Die Mitte liegt also bei (50 - 41,1) / 37,8 * 5 %.
    g = l.wachstum(400e9, .034, np.zeros(1))[0]
    assert g == pytest.approx((1 + (50 - 41.1) / 37.8 * .05) * 1.025 - 1, abs=1e-6)
    assert l.jahre(np.array([.10]))[0, [0, 9]] == pytest.approx([.175, .025]) and l.jahre(np.array([.10])).mean() == pytest.approx(.10)


def test_grundrate_passt_zur_aktienseite():
    for u in [*(x * 1.4e6 for x in GROESSEN), 1e8, 1e12]:
        p, kanten = l.grundrate(u)
        assert p[0] == 0 and p[-1] == pytest.approx(1) and (np.diff(p) >= 0).all()
        for real in (.0, .03, .12, .33, .449):
            assert 1 - np.interp(real, kanten, p) == pytest.approx(geschafft(u, (1 + real) * 1.025 - 1), abs=1.1e-3)  # die Quelle rundet, manche Zeile ergibt 100,1


def test_ziehungen():
    e1, e2 = ZUG
    assert len(e1) == 20_000 and abs(e1.sum()) < 1e-9 and abs(e2.sum()) < 1e-9 and (e1[:10_000] == -e1[10_000:]).all()
    assert e1.std() == pytest.approx(1, abs=.02) and np.abs(e2).mean() == pytest.approx(1, abs=.03) and (l.ziehungen()[0] == e1).all()


def test_eigene_vergangenheit_verschiebt_nur_wenig():
    g = lambda w, rho: np.median(l.wachstum(7e9, w, ZUG[0], rho))
    assert g(.33, 0) == g(-.2, 0) and g(-.2, .25) < g(.045, .25) < g(.33, .25) < g(.33, .45)
    assert l.auffaellig(7e9, 5.0) == 2.5 and g(.33, .25) == pytest.approx(.093, abs=.004)  # Beispiel aus dem Dossier


# Tabelle „Probelauf mit erfundenen Firmen“ aus METHODE.md, gerechnet noch mit den Branchenwerten vor Steuern. Kapitalumschlag und Nettocash je Dollar Umsatz stehen dort nicht, die letzten beiden Spalten sind passend gewählt.
@pytest.mark.parametrize("umsatz,w3,m,preis,branche,zins,soll,chance,null,ku,netto", [
    (400, .08, .25, 8, "IT", .095, [1.9, 2.5, 3.4, 4.5, 5.9], 3, 0, 2.1, 0), (9, .02, .14, 4, "Industrie", .095, [.3, .8, 1.2, 1.8, 2.6], 3, 2, .9, -.2),
    (7, .33, .20, 20, "IT", .095, [2.7, 3.4, 4.4, 5.9, 8.5], 1, 0, 1.5, .7), (.8, .06, .09, 1.5, "Industrie", .115, [0, .1, .4, 1.3, 2.7], 21, 23, 1.2, 0),
    (30, .05, .11, 3, "Industrie", .095, [.1, .5, .9, 1.5, 2.3], 5, 8, 1.4, -.4)])
def test_probelauf_kommt_heraus(umsatz, w3, m, preis, branche, zins, soll, chance, null, ku, netto):
    gross = umsatz * 1e9 >= l.GROSS_AB
    v = l.werte(1.0, l.jahre(l.wachstum(umsatz * 1e9, w3, ZUG[0])), l.margen(m, l.VOR_STEUER[branche] if gross else l.KLEIN_NORMAL, gross, ZUG[1]), ku, netto, zins)
    assert np.quantile(v, l.QUANTILE) == pytest.approx(soll, abs=.14)
    assert 100 * (v >= preis).mean() == pytest.approx(chance, abs=1) and 100 * (v == 0).mean() == pytest.approx(null, abs=2)


FIRMA = {"umsatz": 30e9, "wachstum3": .05, "op_marge": .14, "op_jahre": [.14, .13, .15, .20], "branche": "Industrials", "cash": 2e9, "schulden": 14e9, "eigenkapital": 10e9, "boersenwert": 40e9, "aktien_wachstum": .07}


def test_firma_und_zone():
    x = l.firma(FIRMA, .095, *ZUG)
    assert x["marge0"] == pytest.approx(.14 * .79) and x["kapitalumschlag"] == pytest.approx(30 / 22) and x["verwaesserung"] and x["gross"]
    assert x["zone"] == l.zone(x["chance"]) and x["wert"] == sorted(x["wert"]) and x["umsatz_jahr1"][0] < 30e9 < x["umsatz_jahr1"][1]
    assert (x["wert"][2] >= 1) == (x["chance"] >= .5) == (x["rendite"][2] >= .095)
    billig, teuer = (l.firma(FIRMA | {"boersenwert": b}, .095, *ZUG) for b in (4e9, 400e9))
    assert billig["zone"] == "guenstig" and teuer["zone"] == "hoffnung" and teuer["chance"] < x["chance"] < billig["chance"]
    assert l.firma(FIRMA | {"umsatz": 9e7}, .095, *ZUG)["zone"] is None and l.firma(FIRMA | {"op_marge": -.1, "op_jahre": [-.1, -.2, .1]}, .095, *ZUG)["grund"].startswith("in den letzten Jahren")
    assert l.umschlag(10, -3) == 2.5 and l.umschlag(10, 100) == .5
    assert [l.zone(c) for c in (.75, .5, .25, .2)] == ["guenstig", "fair", "ambitioniert", "hoffnung"]


def test_branchenwerte_nach_steuern():
    """Fehler in 1.0: Die Firma stand nach Steuern in der Rechnung, der Branchenwert davor. Eine Firma genau auf dem Branchenwert muss dort bleiben."""
    assert l.NORMAL["IT"] == pytest.approx(.149 * .79)
    x = l.firma(FIRMA | {"op_marge": .085, "op_jahre": [.085] * 4}, .095, *ZUG)
    assert x["marge"][2] == pytest.approx(x["marge0"], abs=1e-3)
