"""Gegenrechnung Studie 22, offline: Laden, Auswahl, Simulation und Messung mit erfundenen Coins."""
import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from lab.studien import gegen22 as g

T = len(g.TAGE)
OHNE = np.zeros(T)
MO = g.TAGE.get_loc(pd.Timestamp("2020-07-06"))  # erster Handel


def tafel(namen: list[str], funding: float = 0.0, umsatz: float = 1e9) -> dict:
    """Coins mit festem Kurs 100 und gleichem Funding jeden Tag."""
    voll = lambda x: pd.DataFrame(x, g.TAGE, namen, dtype=float)
    return {"P": voll(100), "H": voll(100), "S": voll(100), "F": voll(funding), "UP": voll(umsatz), "US": voll(umsatz), "gilt": voll(1).astype(bool),
            "spot": pd.Series(namen, namen), "stueck": pd.Series(1.0, namen)}


def test_zuordnung():
    k = g.zuordnung(["BTCUSDT", "BTCUSDT_210326", "1000SHIBUSDT", "1000SATSUSDT", "1MBABYDOGEUSDT", "1000000MOGUSDT", "USDCUSDT", "DEFIUSDT", "ICPUSDT_SETTLED", "BTCBUSD", "1INCHUSDT"],
                    {"BTCUSDT", "SHIBUSDT", "1000SATSUSDT", "BABYDOGEUSDT", "MOGUSDT", "USDCUSDT", "ICPUSDT", "1INCHUSDT"})
    assert k == {"BTCUSDT": ("BTCUSDT", 1), "1000SHIBUSDT": ("SHIBUSDT", 1000), "1000SATSUSDT": ("1000SATSUSDT", 1), "1MBABYDOGEUSDT": ("BABYDOGEUSDT", 10**6),
                 "1000000MOGUSDT": ("MOGUSDT", 10**6), "ICPUSDT_SETTLED": ("ICPUSDT", 1), "1INCHUSDT": ("1INCHUSDT", 1)}


def packen(text: str) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("a.csv", text)
    return b.getvalue()


def test_dateien_lesen():
    tag = 20454  # 2026-01-01
    ohne = packen(f"{tag * 86400000},1,3,0.5,2,10,{tag * 86400000 + 86399999},77,5,1,1,0\n")
    mit = packen(f"open_time,open,high,low,close,volume,close_time,quote_volume,count,a,b,ignore\n{tag * 86400000000},1,3,0.5,2,10,0,77,5,1,1,0\n")
    assert g.kerzen(ohne) == g.kerzen(mit) == [(tag, 3.0, 2.0, 77.0)]
    f = g.zahlungen(packen(f"calc_time,funding_interval_hours,last_funding_rate\n{tag * 86400000 - 4},8,0.0001\n{tag * 86400000 + 28800007},8,-0.0002\n"))
    assert f == [(tag * 1440, .0001), (tag * 1440 + 480, -.0002)]  # wackelnder Zeitstempel um Mitternacht zählt zum neuen Tag


def test_laden_mit_falschem_server(monkeypatch, tmp_path):
    def ordner(*n):
        return "<r><IsTruncated>false</IsTruncated>" + "".join(f"<CommonPrefixes><Prefix>{x}/</Prefix></CommonPrefixes>" for x in n) + "</r>"

    tag = lambda s: int(pd.Timestamp(s).timestamp() // 86400)
    def abruf(url, params=None):
        if params is None:
            sym, mon = url.split("/")[-1].split("-")[0], url[-11:-4]
            tage = pd.date_range(mon + "-01", periods=pd.Period(mon).days_in_month)
            if "fundingRate" in url:
                return packen("calc_time,funding_interval_hours,last_funding_rate\n" + "".join(f"{tag(d) * 86400000 + h * 3600000 + 3},8,0.0001\n" for d in tage for h in (0, 8, 16)))
            kurs = 5.0 if "1000AAA" in sym else .005 if sym == "AAAUSDT" else 100.0
            um = 1e6 if sym == "KLEINUSDT" else 3e7
            return packen("".join(f"{tag(d) * 86400000},{kurs},{kurs},{kurs},{kurs},1,0,{um},0,0,0,0\n" for d in tage))
        p = params["prefix"]
        if p == g.PERP:
            if not params["marker"]:  # zwei Seiten
                return ordner(p + "1000AAAUSDT", p + "BTCUSDT").replace("false", "true").encode()
            assert params["marker"] == p + "BTCUSDT/"
            return ordner(p + "KLEINUSDT", p + "OHNEUSDT").encode()
        if p == g.SPOT:
            return ordner(p + "AAAUSDT", p + "BTCUSDT", p + "KLEINUSDT").encode()
        sym, art = p.removeprefix(g.PERP).removeprefix(g.SPOT).removeprefix(g.FUND).split("/")[0], "fundingRate" if p.startswith(g.FUND) else "1d"
        assert sym != "KLEINUSDT" or p.startswith(g.PERP)  # zu klein: Spot und Funding werden nicht geladen
        mon = ["2019-12", "2020-01", "2020-02", "2020-04"]
        return ("<r><IsTruncated>false</IsTruncated>" + "".join(f"<Contents><Key>{p}{sym}-{art}-{x}.zip{c}</Key></Contents>" for x in mon for c in ("", ".CHECKSUM")) + "</r>").encode()

    monkeypatch.setattr(g, "abruf", abruf)
    monkeypatch.setattr(g, "ORT", tmp_path)
    t = g.laden()
    assert list(t["P"].columns) == ["1000AAAUSDT", "BTCUSDT"] and t["P"].iloc[0].tolist() == pytest.approx([.005, 100]) and t["S"].iloc[0, 0] == .005
    assert t["F"].iloc[0, 0] == pytest.approx(.0003) and t["gilt"].iloc[:, 0].sum() == 31 + 29 + 30 and not t["gilt"].loc["2020-03-15", "BTCUSDT"]
    monkeypatch.setattr(g, "abruf", None)  # zweites Mal nur aus dem Zwischenspeicher
    assert g.laden()["P"].equals(t["P"])


def test_btceth_von_hand():
    t = tafel(["BTCUSDT", "ETHUSDT"], .0003)
    s = g.simulieren(g.vorbereiten(t), g.VARIANTEN[0], np.full(T, .0001))
    r = s["tag"]["netto"]
    assert r.iloc[:5].tolist() == pytest.approx([.0001] * 5)  # vor dem ersten Handel nur Zins
    assert 1 + r["2020-07-06"] == pytest.approx(1.0001 * (1 - 2 / 3 * .0025))
    v = 1.0001 * (1 - 2 / 3 * .0025)
    bar = v - 1.0001  # Kosten gehen vom freien Geld ab
    assert r["2020-07-07"] == pytest.approx((2 / 3 * 1.0001 * .0003 + bar / 1.0001 * 1.0001 * .0001) / v, rel=1e-3)
    assert s["belegt"].iloc[-1] == 1 and s["tag"]["funding"].iloc[-1] == pytest.approx(.0002, rel=2e-3)


def test_kein_kursrisiko_und_basis():
    t = tafel(["BTCUSDT", "ETHUSDT"])
    t["S"].iloc[MO + 1:] = t["P"].iloc[MO + 1:] = t["H"].iloc[MO + 1:] = 110
    t["P"].iloc[MO + 2:] = 111  # Perp läuft 1 Dollar davon: Verlust 1 % der Stückzahl
    s = g.simulieren(g.vorbereiten(t), g.VARIANTEN[0], OHNE, g.Annahmen(0, 0))["tag"]["netto"]
    assert s.iloc[:7].abs().max() < 1e-12 and s["2020-07-08"] == pytest.approx(-2 / 3 * .01)


def test_zwangsschliessung():
    t = tafel(["BTCUSDT", "ETHUSDT"])
    t["H"].iloc[MO + 1, 0] = 150  # nur Bitcoin, Docht bis 150, Schluss wieder 100
    s = g.simulieren(g.vorbereiten(t), g.VARIANTEN[0], OHNE)
    q, v = 1 / 3 / 100, 1 - 2 / 3 * .0025
    verlust = q * 45 + q * 145 * (.01 + .001) + q * 100 * .0015
    assert s["tag"]["netto"]["2020-07-07"] == pytest.approx(-verlust / v)
    assert s["belegt"]["2020-07-07"] == .5 and s["belegt"]["2020-07-13"] == 1  # am nächsten Montag wieder drin
    assert [e[1] for e in s["ereignis"]] == ["zwang"]
    assert not g.simulieren(g.vorbereiten(t), g.VARIANTEN[0], OHNE, g.Annahmen(pfand=True))["ereignis"]
    t["H"].iloc[MO + 1, 0], t["H"].iloc[MO + 7, 0] = 100, 150  # am Handelstag selbst: Platz bleibt bis zur nächsten Woche leer
    b = g.simulieren(g.vorbereiten(t), g.VARIANTEN[0], OHNE)["belegt"]
    assert b["2020-07-13"] == .5 and b["2020-07-20"] == 1


def test_zurueckstellen_bei_20_prozent():
    t = tafel(["BTCUSDT", "ETHUSDT"])
    for k in "PHS":
        t[k].iloc[MO + 1:, 0] = 120
    for k in "PHS":
        t[k].iloc[MO + 2:, 0] = 160  # plus 33 % gegen die neue Anpassung, ohne sie wäre es über 45 %
    s = g.simulieren(g.vorbereiten(t), g.VARIANTEN[0], OHNE)
    assert [e[1] for e in s["ereignis"]] == ["zurueck", "zurueck"]
    v, d = 1 - 2 / 3 * .0025, 1 / 3
    assert s["tag"]["netto"]["2020-07-07"] == pytest.approx(-(d / 100 - d / 120) * 120 * .0025 / v)
    assert s["tag"]["netto"]["2020-07-08"] == pytest.approx(-(d / 120 - d / 160) * 160 * .0025 / v, rel=1e-3)


def test_ende_eines_coins():
    t = tafel(["BTCUSDT", "ETHUSDT"], .0003)
    t["gilt"].iloc[MO + 3:, 1] = False
    t["S"].iloc[MO + 3:, 1] = np.nan
    s = g.simulieren(g.vorbereiten(t), g.VARIANTEN[0], OHNE)
    assert s["belegt"]["2020-07-07"] == 1 and s["belegt"].iloc[7:].eq(.5).all() and np.isfinite(s["tag"].to_numpy()).all()
    assert s["tag"]["kosten"]["2020-07-08"] == pytest.approx(1 / 3 * .0025, rel=3e-3)


def test_auswahl_und_halteregel():
    namen = [f"C{i}USDT" for i in range(12)]
    t = tafel(namen)
    t["F"].iloc[:] = np.arange(12, 0, -1) * .06 / 365  # C0 72 % ... C11 6 % pro Jahr
    t["US"]["C1USDT"] = 4e6  # Spot zu klein
    t["S"]["C2USDT"] = 79.0  # Abstand über 20 %
    m, v, an = g.vorbereiten(t), g.Variante("x", 3, 7, .20), g.Annahmen()
    d = g.TAGE.get_loc(pd.Timestamp("2021-01-03"))
    assert g.wahl(m, v, d, set(), an) == [0, 3, 4]
    assert g.wahl(m, v, d, {6, 7, 8}, an) == [6, 7, 0]  # Rang 5 und 6 von höchstens 6 bleiben, Rang 7 fliegt, ein Platz frei
    assert g.wahl(m, g.Variante("x", 10, 7, .20), d, set(), an) == [0, 3, 4, 5, 6, 7, 8]  # unter 20 % kommt keiner rein (C9: 18 %)
    assert 11 in g.wahl(m, g.Variante("x", 10, 7, .20), d, {11}, an)  # drin reicht über 5 %
    assert g.wahl(m, v, 58, set(), an) == [] and g.wahl(m, v, 59, set(), an) == [0, 3, 4]  # 60 Tage Kurse
    t["F"].iloc[:] = .11 / 365  # alle gleich: der größere Umsatz zählt
    t["UP"]["C9USDT"] = 2e9
    assert g.wahl(g.vorbereiten(t), g.Variante("x", 1, 7, .10), d, set(), an) == [9]


def test_kein_blick_in_die_zukunft():
    rng = np.random.default_rng(1)
    t = tafel(["BTCUSDT", "ETHUSDT"] + [f"C{i}USDT" for i in range(8)])
    t["F"].iloc[:] = rng.normal(.0004, .0006, t["F"].shape)
    d = g.TAGE.get_loc(pd.Timestamp("2022-03-06"))
    a = g.simulieren(g.vorbereiten(t), g.VARIANTEN[2], OHNE)["tag"]["netto"]
    t["F"].iloc[d + 1:] = 0  # ab Montag kein Funding mehr, die Auswahl am Sonntag darf es nicht wissen
    b = g.simulieren(g.vorbereiten(t), g.VARIANTEN[2], OHNE)
    assert a[: g.TAGE[d]].equals(b["tag"]["netto"][: g.TAGE[d]]) and b["belegt"].iloc[g.TAGE.get_loc(g.TAGE[d]) - g.TAGE.get_loc(g.START) + 1] > 0


def test_fenster_und_alpha():
    x = g.wochen(pd.Series(0.0, g.TAGE)[g.START:])
    assert len(g.fenster(x, g.TEST_AB, g.TAGE[-1])) == 204 and g.fenster(x, g.START, g.SUCHE_BIS).index[[0, -1]].strftime("%F").tolist() == ["2020-07-06", "2022-12-26"]
    rng = np.random.default_rng(0)
    b = rng.normal(0, .07, 2000)
    a = g.alpha(.001 + .1 * b + rng.normal(0, .005, 2000), b)
    assert a["alpha"] == pytest.approx(.001 * g.JAHR, abs=.015) and a["beta"] == pytest.approx(.1, abs=.005) and 6 < a["t"] < 12


@pytest.mark.parametrize("gewinn,urteil", [(.0008, "haelt"), (0.0, "kippt")])
def test_ganzer_durchgang(gewinn, urteil, monkeypatch):
    """Eingebautes Funding wird gefunden, reines Rauschen nicht."""
    rng = np.random.default_rng(7)
    t = tafel(["BTCUSDT", "ETHUSDT"] + [f"C{i}USDT" for i in range(28)])
    s = 100 * np.exp(np.cumsum(rng.normal(0, .03, t["S"].shape), axis=0))
    t["S"].iloc[:] = s
    t["P"].iloc[:] = s * np.exp(rng.normal(0, .0005, s.shape))
    t["H"].iloc[:] = t["P"] * 1.02
    t["F"].iloc[:] = gewinn + rng.normal(0, .0003, s.shape)
    monkeypatch.setattr(g, "laden", lambda: t)
    monkeypatch.setattr(g, "geldmarkt", lambda i: pd.Series(.03 / 365, i))
    monkeypatch.setattr(g, "abruf", lambda url: None)
    d = g.rechnen()
    z = d["kennzahlen"]["zusatz"]["messung"]
    assert z["Wochen Montag bis Montag"] == pytest.approx(d["kennzahlen"]["varianten"]["btceth ueber 5"]["vorsprung"]) and max(z.values()) - min(z.values()) < .03  # Zinseszins macht bei 16 % rund 2 Punkte aus
    assert d["urteil"] == urteil and len(d["kriterien"]) == 3 and len(d["kennzahlen"]["varianten"]) == 14
    from lab.studien.werkzeug import rund
    import json
    assert len(json.dumps(rund(d))) < 60_000


def test_schalter():
    t = tafel(["BTCUSDT", "ETHUSDT"])
    t["F"]["BTCUSDT"], t["F"]["ETHUSDT"] = .04 / 365, .07 / 365
    m = g.vorbereiten(t) | {"zins": np.full(T, .045)}
    w = lambda s: g.wahl(m, g.Variante("x", 2, 30, .05, False, s), 400, set(), g.Annahmen())
    assert w("einzeln") == [1] and w("gemeinsam") == [0, 1] and w("huerde") == [1]
    m["zins"][:] = .05  # 7,5 % Hürde
    assert w("huerde") == []


def test_loecher_fuellen(monkeypatch):
    t = tafel(["BTCUSDT", "1000AUSDT"])
    t["stueck"]["1000AUSDT"], t["spot"]["1000AUSDT"] = 1000, "AUSDT"
    for k in ("P", "H", "UP"):
        t[k].iloc[300:305, 1] = np.nan
    t["S"].iloc[500:530, 0] = np.nan  # zu lang, bleibt leer
    t["gilt"] = (t["UP"] > 0) & t["S"].gt(0) & t["P"].gt(0)
    l = g.loecher(t)
    assert len(l) == 5 and set(l["coin"]) == {"1000AUSDT"} and set(l["seite"]) == {"P"}
    monkeypatch.setattr(g, "abruf", lambda url: None if url.endswith(f"{g.TAGE[304]:%Y-%m-%d}.zip") else packen("86400000,1,120000,1,110000,1,0,5e7,0,0,0,0\n"))
    v, n = g.gefuellt(t, l)
    assert n == 4 and v["P"].iloc[300:304, 1].eq(110).all() and v["H"].iloc[300, 1] == 120 and v["gilt"].iloc[300:305, 1].tolist() == [True] * 4 + [False] and not t["gilt"].iloc[300, 1]
