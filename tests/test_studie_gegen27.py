"""Gegenrechnung 27 und 28, offline mit erfundenen Daten: Fenster und Kosten von Hand, eingebauter Effekt wird gefunden, Zufall nicht."""
import json

import numpy as np
import pandas as pd
import pytest

from lab.studien import gegen27 as g


# ---------- 27: Auktionen ----------
def test_laufzeit_und_filter():
    assert g.laufzeit("10-Year") == 10 and g.laufzeit("9-Year 10-Month") == 10 and g.laufzeit("29-Year 9-Month") == 30 and g.laufzeit(None) is None
    roh = [
        {"cusip": "A", "competitiveAuctionCloseDate": "2020-02-12T00:00:00", "originalSecurityTerm": "10-Year", "securityTerm": "10-Year", "reopening": "No",
         "announcementDate": "2020-02-05T00:00:00", "type": "Note", "floatingRate": "No", "referenceCpiOnIssueDate": ""},
        {"cusip": "A", "competitiveAuctionCloseDate": "2020-02-12T00:00:00", "originalSecurityTerm": "10-Year", "reopening": "No", "type": "Note"},  # doppelt
        {"cusip": "B", "competitiveAuctionCloseDate": "2020-03-11T00:00:00", "originalSecurityTerm": "10-Year", "securityTerm": "9-Year 11-Month", "reopening": "Yes", "type": "Note"},
        {"cusip": "C", "competitiveAuctionCloseDate": "2020-01-16T00:00:00", "originalSecurityTerm": "10-Year", "reopening": "No", "type": "Note", "referenceCpiOnIssueDate": "257.1"},
        {"cusip": "D", "competitiveAuctionCloseDate": "2020-01-29T00:00:00", "originalSecurityTerm": "2-Year", "reopening": "No", "type": "Note", "floatingRate": "Yes"},
        {"cusip": "E", "competitiveAuctionCloseDate": "1990-01-29T00:00:00", "originalSecurityTerm": "4-Year", "reopening": "No", "type": "Note"},
        {"cusip": "F", "auctionDate": "2020-02-13T00:00:00", "originalSecurityTerm": "30-Year", "reopening": "No", "type": "Bond"},
    ]
    d, z = g.auktionen_tabelle(g.liste(json.dumps(roh).encode()))
    assert list(d["cusip"]) == ["A", "F", "B"] and list(d["jahre"]) == [10, 30, 10] and list(d["aufstockung"]) == [False, False, True]
    assert z["tips"] == 1 and z["frn"] == 1 and z["doppelt"] == 1 and z["andere_laufzeit"] == 1
    assert d.loc[0, "ankuendigung"] == pd.Timestamp("2020-02-05")


def ev(*zeilen):
    return pd.DataFrame([(a, d, c, pd.Timestamp("2020-01-01"), 10, False) for a, d, c in zeilen], columns=["a", "d", "spalte", "datum", "jahre", "aufstockung"])


def test_fenster_von_hand():
    p = g.positionen(30, ev((10, 10, 0)))[:, 0]
    assert list(np.flatnonzero(p == -1)) == [5, 6, 7, 8, 9, 10] and list(np.flatnonzero(p == 1)) == [11, 12, 13, 14, 15] and p.sum() == -1
    q = g.positionen(30, ev((10, 10, 0), (12, 12, 0)))[:, 0]  # überlappend: addiert und begrenzt
    assert list(q[5:18]) == [-1, -1, -1, -1, -1, -1, 0, 0, 1, 1, 1, 1, 1]
    r = g.positionen(30, ev((10, 8, 0)), ab_ankuendigung=True)[:, 0]  # angekündigt an Tag 8: leer erst ab Schluss 8
    assert list(np.flatnonzero(r == -1)) == [9, 10]
    assert list(np.flatnonzero(g.positionen(30, ev((10, 10, 0)), kurz=False)[:, 0])) == [11, 12, 13, 14, 15]
    assert list(np.flatnonzero(g.positionen(30, ev((10, 10, 0)), vor=4, nach=3)[:, 0] == -1)) == [7, 8, 9, 10]


def test_kosten_von_hand():
    p = g.positionen(30, ev((10, 10, 0)))
    x = np.zeros((30, 4))
    x[:, 0] = .001
    n = g.strategie(x, p, np.ones(30), np.array([1.0, 0, 0, 0]))[:, 0]
    leihe = .005 / 365
    assert n[4] == pytest.approx(-1e-4)  # Einstieg zum Schluss von Tag 4
    assert n[5] == pytest.approx(-.001 - leihe)
    assert n[10] == pytest.approx(-.001 - leihe - 2e-4)  # Wechsel von -1 auf +1 kostet zwei Einheiten
    assert n[11] == pytest.approx(.001) and n[15] == pytest.approx(.001 - 1e-4) and n[16] == 0


def markt(effekt: float, seed: int = 1):
    idx = pd.bdate_range("2002-07-01", "2026-12-18")
    rng = np.random.default_rng(seed)
    x = pd.DataFrame(rng.normal(0, .003, (len(idx), 4)), idx, list(g.ETFS))
    x.loc[:"2006-12-31", "IEI"] = np.nan
    zeilen, i = [], 3
    for m in pd.period_range("1995-01", "2026-12", freq="M"):
        for k, j in enumerate((2, 3, 5, 7, 10, 30)):
            t = m.to_timestamp() + pd.offsets.BDay(3 + 3 * k)
            zeilen.append({"cusip": f"C{i}", "datum": t, "ankuendigung": t - pd.offsets.BDay(4), "jahre": j, "aufstockung": k % 2 == 1})
            i += 1
    au = pd.DataFrame(zeilen)
    if effekt:
        e = g.ereignisse(idx, au)
        for a, c in zip(e["a"], e["spalte"]):
            x.iloc[max(a - 5, 0):a + 1, c] -= effekt
            x.iloc[a + 1:a + 6, c] += effekt
    tage = pd.Series(idx, idx).diff().dt.days.fillna(1)
    kurve = pd.DataFrame(5 + np.cumsum(rng.normal(0, .03, (len(idx), 4)), 0), idx, [2, 5, 10, 30])
    return x, tage, au, kurve


def test_eingebauter_effekt_wird_gefunden():
    x, tage, au, kurve = markt(.0005)
    r = g.auktionen_auswerten(x, tage, au, kurve)
    assert r["urteil"] == "haelt" and all(k["erfuellt"] for k in r["kriterien"])
    e = r["kennzahlen"]["ereignis"]
    assert e["vor_bp"] < -15 and e["nach_bp"] > 15 and e["je_etf"]["TLT"]["nach_bp"] > 15
    assert set(r["bild"]["zinsweg"]["ab_2008"]) == {"2", "5", "10", "30"} and len(r["bild"]["zinsweg"]["ab_2008"]["10"]["weg_bp"]) == 21
    assert r["ansicht"]["nur_kaufen"]["gewinn"] > 0 and r["skeptiker"]["ohne_tlt"]["t"] > 3
    assert r["skeptiker"]["ab_ankuendigung"]["gewinn"] < r["kennzahlen"]["gewinn"]  # weniger Tage leer
    assert len(json.dumps(g.w.rund(r))) < 60000
    e = g.ereignisse(x.index, au)
    assert e["datum"].min() >= x.index[0] and r["ansicht"]["jahre"]["2002"] < r["ansicht"]["jahre"]["2010"]  # Auktionen vor Kursbeginn zählen nicht


def test_zufall_wird_nicht_gefunden():
    x, tage, au, kurve = markt(0.0)
    r = g.auktionen_auswerten(x, tage, au, kurve)
    assert r["urteil"] != "haelt" and abs(r["kennzahlen"]["ereignis"]["t"]) < 3
    assert r["kennzahlen"]["gewinn"] < 0  # nur Kosten und Leihgebühr


# ---------- 28: Währungs-Carry ----------
def test_gewichte_und_gleichstaende():
    z = np.array([2, 3, 1, 2, np.nan, 5, 0, 2, 4, 1.0])
    assert list(g.gewichte(z) * 9) == [1, -1, 0, 0, 1, -1, 0, 1, -1]
    o = g.gewichte(np.array([9, 5, 4, 3, 3, 3, 1, 0, 0, -1.0]), "ohne") * 8
    assert o == pytest.approx([1, 1, 2 / 3, 2 / 3, 2 / 3, -1, -1, -1, -1])
    d = g.gewichte(np.array([9, 5, 4, 3, 2, 2, 1, 0, 0, -1.0]), "drei") * 6  # Dollar ist unter den drei höchsten: sein Platz bleibt leer
    assert d == pytest.approx([1, 1, 0, 0, 0, 0, -1, -1, -1]) and g.gewichte(np.r_[np.nan, np.ones(9)]).sum() == 0


def test_ezb_und_bis_lesen():
    csv = "KEY,CURRENCY,CURRENCY_DENOM,TIME_PERIOD,OBS_VALUE\n" + "".join(
        f"x,{c},EUR,2020-01-0{d},{v}\n" for d in (2, 3) for c, v in {"USD": 1.1, "JPY": 130, "GBP": .85, "CHF": 1.08, "AUD": 1.6, "NZD": 1.7, "CAD": 1.45, "NOK": 9.9, "SEK": 10.5}.items())
    k, hin = g.ezb_kurse(csv.encode())
    assert k.loc["2020-01-02", "JPY"] == pytest.approx(1.1 / 130) and k.loc["2020-01-03", "EUR"] == 1.1 and list(k) == list(g.WAEHR) and not hin
    b = "FREQ:Frequency,REF_AREA:Reference area,TIME_PERIOD:Time period,OBS_VALUE:Value\nD: Daily,US: United States,2020-01-02,1.625\nD: Daily,XM: Euro area,2020-01-02,0\n"
    z = g.bis_zinsen(b.encode())
    assert z.loc["2020-01-02", "USD"] == 1.625 and z.loc["2020-01-02", "EUR"] == 0 and list(z) == list(g.ALLE)


def fx(n_jahre_bis="2026-12-18", zinsen=None, vola=.003, uip=False, seed=3):
    idx = pd.bdate_range("1999-01-04", n_jahre_bis)
    zinsen = zinsen or {"USD": 2, "EUR": 4, "JPY": 0, "GBP": 5, "CHF": 0, "AUD": 6, "NZD": 7, "CAD": 3, "NOK": 4.5, "SEK": 1}
    tag = pd.DataFrame(zinsen, pd.date_range("1998-01-01", n_jahre_bis))[list(g.ALLE)]
    rng = np.random.default_rng(seed)
    r = rng.normal(0, vola, (len(idx), 9))
    if uip:  # Hochzinswährungen werten genau um die Zinsdifferenz ab: kein Vorteil
        tage = np.r_[1, np.diff(idx).astype("timedelta64[D]").astype(int)]
        r -= np.outer(tage, [zinsen[c] - zinsen["USD"] for c in g.WAEHR]) / 36500
    kurse = pd.DataFrame(np.exp(np.cumsum(r, 0)), idx, list(g.WAEHR))
    m = pd.period_range("1999-01", "2026-11", freq="M")
    spy = pd.Series(rng.normal(.005, .04, len(m)), m)
    mix = pd.DataFrame({"spy": spy, "ief": rng.normal(.002, .015, len(m)), "zins": .001}, m)
    return kurse, tag, spy - .001, mix


def test_carry_von_hand():
    kurse, tag, spy, mix = fx(zinsen={"USD": 1, "EUR": 3, **{c: 1 for c in g.WAEHR[1:]}}, vola=0)
    m, nav = g.carry(kurse, g.zinsstand(tag, kurse.index[-1]), g.signal_tag(kurse, tag))
    f = kurse.index[g.w.monatsenden(kurse.index)]
    tage = (f[1] - f[0]).days
    assert m["lang"].iloc[0] == 1 and m["kurz"].iloc[0] == 0
    assert m["brutto"].iloc[0] == pytest.approx(.02 * tage / 365 / 9)
    assert m["netto"].iloc[0] == pytest.approx(.02 * tage / 365 / 9 - 4e-4 / 9)  # 3 bp Einstieg, 1 bp Verlängerung
    assert m["kosten"].iloc[1] == pytest.approx(1e-4 / 9)
    assert m.index[0] == pd.Period("1999-02", "M") and nav.index[0] > f[0]
    k2 = kurse.copy()
    k2.loc[k2.index > f[0], "EUR"] *= 1.01  # Euro steigt gleich nach dem Bilden um 1 %
    m2, _ = g.carry(k2, g.zinsstand(tag, kurse.index[-1]), g.signal_tag(kurse, tag))
    assert m2["kurs"].iloc[0] == pytest.approx(.01 / 9) and m2["kurs"].iloc[1] == pytest.approx(0, abs=1e-12)


def test_kein_blick_in_die_zukunft():
    kurse, tag, *_ = fx(zinsen={c: 1 for c in g.ALLE}, vola=0)
    f = kurse.index[g.w.monatsenden(kurse.index)]
    tag.loc[f[5]:, "EUR"] = 5.0  # Zinserhöhung erst am Tag des Fixings
    s = g.signal_tag(kurse, tag)
    assert s.loc[f[5], "EUR"] == 1 and s.loc[f[6], "EUR"] == 5
    m, _ = g.carry(kurse, g.zinsstand(tag, kurse.index[-1]), s)
    assert m["lang"].iloc[4] == 0 and m["lang"].iloc[5] == 0 and m["lang"].iloc[6] == 1


def test_carry_effekt_und_zufall():
    kurse, tag, spy, mix = fx()
    r = g.waehrung_auswerten(kurse, tag, spy, mix)
    assert r["urteil"] == "haelt" and r["kennzahlen"]["t"] > 3
    t = r["skeptiker"]["teile_pruefzeit"]
    assert t["zins_pro_jahr"] == pytest.approx(22.5 / 9 / 100, rel=.02) and abs(t["kurs_pro_jahr"]) < .01
    assert r["skeptiker"]["dollarzins_ueber_schnitt"]["pruefzeit"] == 0  # 2 % liegt unter dem Schnitt der anderen
    assert len(json.dumps(g.w.rund(r))) < 60000
    kurse, tag, spy, mix = fx(uip=True)
    r = g.waehrung_auswerten(kurse, tag, spy, mix)
    assert r["urteil"] != "haelt" and abs(r["kennzahlen"]["t"]) < 3


def test_oecd_ansicht():
    kurse, tag, spy, mix = fx()
    o = pd.DataFrame({"USD": 2.0, "EUR": 4.0, "JPY": 0.0, "GBP": 5.0, "CHF": 0.0, "AUD": 6.0, "NZD": 7.0, "CAD": 3.0, "NOK": 4.5, "SEK": np.nan}, pd.period_range("1998-01", "2026-11", freq="M"))
    r = g.waehrung_auswerten(kurse, tag, spy, mix, o)
    assert r["ansicht"]["oecd"]["gleiche_richtung"] == 1 and r["ansicht"]["oecd"]["korrelation_mit_leitzins"] > .9


def test_rechnen_mit_falschen_quellen(monkeypatch):
    """Ganze Kette mit erfundenen Antworten in den beschriebenen Formaten, ohne Netz."""
    rng = np.random.default_rng(7)
    tage = pd.bdate_range("1993-01-04", "2026-12-18")

    def td(typ):
        laufz = (2, 3, 5, 7, 10) if typ == "Note" else (30,)
        z = []
        for m in pd.period_range("1990-01", "2026-12", freq="M"):
            for k, j in enumerate(laufz):
                t = m.to_timestamp() + pd.offsets.BDay(2 + 3 * k)
                z.append({"cusip": f"{typ}{m}{j}", "type": typ, "securityTerm": f"{j}-Year", "originalSecurityTerm": f"{j}-Year", "reopening": "No",
                          "competitiveAuctionCloseDate": f"{t:%Y-%m-%d}T00:00:00", "announcementDate": f"{t - pd.offsets.BDay(5):%Y-%m-%d}T00:00:00",
                          "floatingRate": "No", "referenceCpiOnIssueDate": "", "offeringAmount": "1000"})
            if typ == "Note":
                z.append({"cusip": f"T{m}", "type": "Note", "originalSecurityTerm": "10-Year", "reopening": "No", "competitiveAuctionCloseDate": f"{m.to_timestamp():%Y-%m-%d}T00:00:00",
                          "floatingRate": "No", "referenceCpiOnIssueDate": "250.5"})
        return json.dumps(z).encode()

    def holen(url, name, kopf=None, tage_=7, **kw):
        if "treasurydirect" in url:
            return td("Note" if "type=Note" in url else "Bond")
        if "home.treasury.gov" in url:
            j = int(name.split("_")[1][:4])
            d = pd.bdate_range(f"{j}-01-01", f"{j}-12-31")
            return ("Date,1 Mo,2 Yr,5 Yr,10 Yr,30 Yr\n" + "".join(f"{t:%m/%d/%Y},1,2,3,4,5\n" for t in d[::-1])).encode()
        if "ecb.europa" in url:
            d = pd.bdate_range("1999-01-04", "2026-12-18")
            basis = {"USD": 1.1, "JPY": 130, "GBP": .85, "CHF": 1.1, "AUD": 1.6, "NZD": 1.8, "CAD": 1.5, "NOK": 9.5, "SEK": 10.0}
            zeilen = ["KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE"]
            for c, v in basis.items():
                p = v * np.exp(np.cumsum(rng.normal(0, .005, len(d))))
                zeilen += [f"EXR.D.{c}.EUR.SP00.A,D,{c},EUR,SP00,A,{t:%Y-%m-%d},{x:.4f}" for t, x in zip(d, p)]
            return ("\n".join(zeilen) + "\n").encode()
        if "bis.org" in url:
            z = ["FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE"]
            for i, l in enumerate(g.LAND):
                z += [f"D,{l},{t:%Y-%m-%d},{(i * .7 + np.sin(t.month + i)) % 6:.2f}" for t in pd.date_range("1998-01-01", "2026-12-18", freq="MS")]
            return ("\n".join(z) + "\n").encode()
        if "oecd" in url:
            z = ["STRUCTURE,REF_AREA,FREQ,MEASURE,UNIT_MEASURE,TIME_PERIOD,OBS_VALUE"]
            for i, l in enumerate(g.OLAND):
                z += [f"DATAFLOW,{l},M,IR3TIB,PA,{m},{(i * .7 + 1) % 6:.2f}" for m in pd.period_range("1998-01", "2026-11", freq="M")]
            return ("\n".join(z) + "\n").encode()
        raise AssertionError(url)

    start = {"SHY": "2002-07-30", "IEF": "2002-07-30", "TLT": "2002-07-30", "IEI": "2007-01-11", "SPY": "1993-01-29", "^IRX": "1993-01-04"}

    def yahoo(t, bereinigt=True, ab="1980-01-01"):
        i = tage[tage >= start[t]]
        c = np.full(len(i), 2.0) if t == "^IRX" else 100 * np.exp(np.cumsum(rng.normal(.0002, .005, len(i))))
        return pd.DataFrame({"Open": c, "High": c, "Low": c, "Close": c}, pd.DatetimeIndex(i, name="Date"))

    monkeypatch.setattr(g.w, "holen", holen)
    monkeypatch.setattr(g.w, "yahoo", yahoo)
    r = g.rechnen()
    assert "fehler" not in r and "fehler" not in r["waehrung"], (r.get("fehler"), r["waehrung"].get("fehler"))
    assert r["urteil"] in ("haelt", "teils", "kippt") and r["waehrung"]["urteil"] in ("haelt", "teils", "kippt")
    z = r["plausibel"]["zaehlung"]
    assert z["tips"] == 444 and z["passend"] == 444 * 6 and r["plausibel"]["erste_auktion"].startswith("1990")
    assert r["plausibel"]["tage_mit_allen_etfs_ab"].startswith("2007-01")
    assert "oecd" in r["waehrung"]["ansicht"] and "zinsweg" in r["bild"] and r["waehrung"]["plausibel"]["letzter_fixing"] == "2026-12-18"
    assert r["waehrung"]["kennzahlen"]["monate"] == 159 and abs(r["kennzahlen"]["ereignis"]["t"]) < 4
    assert len(json.dumps(g.w.rund(r), ensure_ascii=False)) < 60000
