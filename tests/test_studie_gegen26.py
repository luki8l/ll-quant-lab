"""Gegenrechnung Studie 26 (Endspurt) mit erfundenen Daten, ohne Netz."""
import io
import math

import numpy as np
import pandas as pd
import pytest

from lab.studien import gegen26 as g


def utc_ms(tag: str, minute: int) -> int:
    """New Yorker Ortszeit (Tag, Minute nach Mitternacht) -> Millisekunden UTC."""
    t = pd.Timestamp(tag) + pd.Timedelta(minutes=minute)
    return int(t.tz_localize("America/New_York").tz_convert("UTC").value // 10**6)


def kerzen(tage: list[str], preis, kurztage=(), vor=True, nach=True) -> pd.DataFrame:
    """Minutenkerzen: preis(tag_nr, minute) gibt den Schluss. Vor- und nachbörslich dünn, an kurzen Tagen regulär bis 13 Uhr."""
    zeilen = []
    for i, d in enumerate(tage):
        ende = 780 if d in kurztage else 960
        minuten = (list(range(540, 570, 3)) if vor else []) + list(range(570, ende)) + (list(range(ende, 1200, 9)) if nach else [])
        for mi in minuten:
            c = preis(i, mi)
            v = 1000.0 if 570 <= mi < ende else 3.0
            zeilen.append((utc_ms(d, mi), "X", c * .999, c * 1.001, c * .998, c, v))
    return pd.DataFrame(zeilen, columns=["ts", "symbol", "open", "high", "low", "close", "volume"])


# --- von Hand nachrechenbar --------------------------------------------------------------------------------------------

def test_verdichten_rechnet_von_hand_nach():
    # 8.3.2024 Winterzeit, 11.3.2024 Sommerzeit: dieselbe Ortszeit muss dieselben Werte geben
    df = kerzen(["2024-03-08", "2024-03-11"], lambda i, m: 100 + i + m / 1000)
    dup = df[df["ts"] == utc_ms("2024-03-11", 959)].assign(close=555.0)  # doppelte Minute, die letzte Zeile gilt
    t, doppelt = g.verdichten(pd.concat([df, dup], ignore_index=True))
    assert doppelt == 1 and list(t.index) == [g.tagnummer("2024-03-08"), g.tagnummer("2024-03-11")]
    a, b = t.iloc[0], t.iloc[1]
    assert a["auf"] == pytest.approx((100 + .570) * .999)  # Eröffnung der Kerze 9:30, nicht vorbörslich
    assert a["p900"] == pytest.approx(100 + .899)  # letzter Schluss vor 15 Uhr ist die Kerze 14:59
    assert a["p930"] == pytest.approx(100 + .929) and a["p945"] == pytest.approx(100 + .944)
    assert a["e930"] == pytest.approx(100 + np.mean([.930, .931, .932, .933, .934]))  # Mittel 15:30 bis 15:34
    assert a["p960"] == pytest.approx(100 + .959)  # nicht die nachbörsliche Kerze 16:00
    assert a["s13"] == pytest.approx(100 + .779) and a["n955"] == 5
    assert b["p960"] == 555.0 and b["p900"] == pytest.approx(101 + .899)
    assert a["uv"] == pytest.approx(sum((100 + m / 1000) * 1000 for m in range(570, 960)))
    # gleiche Werte, wenn ts als Text oder als Zeitstempel kommt
    df2 = df.assign(ts=pd.to_datetime(df["ts"], unit="ms", utc=True))
    df3 = df.assign(ts=df2["ts"].astype(str))
    pd.testing.assert_frame_equal(g.verdichten(df)[0], g.verdichten(df2)[0])
    pd.testing.assert_frame_equal(g.verdichten(df)[0], g.verdichten(df3)[0])
    df4 = df.assign(ts=df2["ts"].dt.tz_localize(None))  # Zeitstempel ohne Zone gelten als UTC
    pd.testing.assert_frame_equal(g.verdichten(df)[0], g.verdichten(df4)[0])
    df5 = df.assign(ts=df["ts"] // 1000)  # Sekunden statt Millisekunden
    pd.testing.assert_frame_equal(g.verdichten(df)[0], g.verdichten(df5)[0])


def test_symbol_und_lesen():
    s = {"BRKB", "AAPL", "MSFT", "BFB"}
    assert g.symbol("data/stocks/1m/BRK.B.parquet", s) == "BRKB"
    assert g.symbol("data/stocks/1m/AAPL.parquet", s) == "AAPL"
    assert g.symbol("data/stocks/1m/symbol=MSFT/part-0.parquet", s) == "MSFT"
    assert g.symbol("data/stocks/1m/BF-B.csv.gz", s) == "BFB"
    assert g.symbol("data/stocks/1m/ZZZZ.parquet", s) is None
    assert g.symbol("data/stocks/1m/AAPL-L.parquet", s) is None and g.symbol("data/stocks/1m/A/AAPLW.parquet", s | {"A"}) is None  # Vorzugsaktie, Ordner nach Buchstaben
    assert g.symbol("data/stocks/1m/AAPL/2016.parquet", s) == "AAPL" and g.symbol("data/stocks/1m/MSFT_2016.csv", s) == "MSFT"
    d = kerzen(["2024-03-08"], lambda i, m: 50.0)
    b = io.BytesIO()
    d.to_parquet(b)
    assert len(g.lesen(b.getvalue(), "x/AAPL.parquet")) == len(d)
    assert list(g.lesen(d.rename(columns={"ts": "timestamp"}).to_csv(index=False).encode(), "x/AAPL.csv").columns)[:2] == ["ts", "symbol"]


def test_seiten_und_kosten_von_hand():
    datum = pd.DatetimeIndex(["2024-01-02"])
    sr = np.array([[-.05, -.04, -.03, -.02, -.01, .01, .02, .03, .04, .05, np.nan]])
    r = np.array([[.010, .008, 0, 0, 0, 0, 0, 0, -.002, -.004, .5]])
    ok = np.isfinite(sr)
    d = g.seiten(sr, r, ok, .2, datum)  # 10 gültige, 2 je Seite
    assert d["n"].iloc[0] == 2 and d["lang"].iloc[0] == pytest.approx(.009) and d["kurz"].iloc[0] == pytest.approx(-.003)
    assert d["brutto"].iloc[0] == pytest.approx(.5 * .009 + .5 * .003)
    assert d["alle"].iloc[0] == pytest.approx(.012 / 10)
    x = pd.Series(np.full(300, 5e-4), pd.bdate_range("2020-01-02", periods=300))
    x.iloc[::2] = 7e-4
    assert g.masse(x)["mittel_bp"] == pytest.approx(6 - 3) and g.masse(x, 1)["mittel_bp"] == pytest.approx(5)
    # zu wenig gültige Aktien: kein Handel
    assert len(g.seiten(sr[:, :8], r[:, :8], ok[:, :8], .1, datum)) == 0


def test_kriterien_von_hand():
    tage = pd.bdate_range("2020-01-02", "2026-10-23")
    x = pd.Series(1e-4, tage)
    x.iloc[1::3] = -1e-4
    u, k, extra = g.kriterien(x)
    assert extra["kriterium"][1] and extra["kriterium"][2]
    # ein Plus nur durch die besten Tage: ohne das beste Hundertstel negativ
    y = pd.Series(-1e-4, tage)
    y.iloc[::150] = .05
    u, k, extra = g.kriterien(y)
    assert k[0]["wert"] > 0 and not extra["kriterium"][2] and k[4]["wert"] < 0 and u != "haelt"
    assert k[4]["text"].startswith(f"Tagesgewinn ohne die besten {math.ceil(len(y) / 100)} Tage")


# --- Tageswerte direkt erfunden: Effekt wird gefunden, Zufall nicht -------------------------------------------------------

def erfunden(beta: float, seed: int, n: int = 40) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tageswerte wie aus verdichten. Nach der Uhrzeit dreht die Aktie um beta mal ihre Tagesrendite bis dahin."""
    rng = np.random.default_rng(seed)
    tage = [t for t in pd.bdate_range("2016-01-04", "2026-10-23")]
    nr = np.array([g.tagnummer(t) for t in tage])
    zeilen = []
    for s in range(n):
        schluss = 20.0 + 3 * s if s != n - 1 else 3.0  # letzte Aktie unter 5 Dollar
        for i, t in enumerate(nr):
            auf = schluss * np.exp(rng.normal(0, .01))
            p = {900: auf * np.exp(rng.normal(0, .015))}
            p[930] = p[900] * np.exp(rng.normal(0, .004))
            p[945] = p[930] * np.exp(rng.normal(0, .003))
            e = {z: p[z] * np.exp(rng.normal(0, .0005)) for z in (900, 930, 945)}
            tag_r = p[930] / schluss - 1
            ende = e[945] * np.exp(-beta * tag_r + rng.normal(0, .004))  # am letzten Punkt verankert, sonst dreht 15:45 künstlich
            pfad = {f"p{m}": np.interp(m, [900, 930, 945, 960], [p[900], p[930], p[945], ende]) for m in g.PFAD}
            zeilen.append({"tag": t, "sym": f"S{s}", "auf": auf, "s13": p[900], **pfad, "e900": e[900], "e930": e[930], "e945": e[945],
                           "n955": 5.0, "uv": 1e6 * (s + 1), "uv_frueh": 5e5, "uv_spaet": 5e5})
            schluss = ende
    lang = pd.DataFrame(zeilen)
    m = pd.DataFrame({"kurz": [f"S{s}" for s in range(n)], "start": pd.Timestamp("2010-01-01"), "ende": pd.NaT})
    m.loc[0, "start"] = pd.Timestamp("2021-06-01")  # S0 kommt erst später in den Index
    return lang, m


@pytest.fixture(scope="module")
def effekt():
    return g.auswerten(*erfunden(.08, 1), [])


def test_eingebauter_effekt_wird_gefunden(effekt):
    e = effekt
    assert e["urteil"] == "haelt", e["kriterien"]
    k = e["kennzahlen"]
    assert "_vortag_" in k["sieger"]  # das Modell dreht die Rendite seit dem Vortag
    assert k["pruefung"][k["sieger"]]["verlierer_bp"] > 0 > k["pruefung"][k["sieger"]]["gewinner_bp"]
    assert len(k["suche"]) == 12 and len(k["pruefung"]) == 12
    s = k["skeptiker"]["pruefung"]
    assert s["kosten_1bp"]["mittel_bp"] == pytest.approx(s["kosten_3bp"]["mittel_bp"] + 2)
    assert s["vor_kosten"]["mittel_bp"] == pytest.approx(s["kosten_3bp"]["vor_kosten_bp"])
    assert s["top100_umsatz"]["aktien_je_seite"] <= 8 and e["von"] == "2020-01-02"
    assert len(e["bild"]["letzte_stunde"]["verlierer"]) == 13
    assert not [h for h in e["hinweise"] if "nicht gerechnet" in h]


def test_mitglieder_und_preisgrenze(effekt):
    lang, m = erfunden(0, 3, n=12)
    T = g.tafel(lang, m)
    sr, r, ok = g.grundlage(T, "1530", "vortag")
    preis, j = T["F"]["p930"], T["syms"].index("S11")
    assert not ok[preis < 5].any() and (preis[:, j] < 5).sum() > 100  # unter 5 Dollar zählt nicht
    assert not ok[T["datum"] < "2021-06-01", 0].any() and ok[T["datum"] >= "2021-06-02", 0].mean() > .98
    assert not ok[0].any()  # erster Tag ohne Vortag
    sr2, _, ok2 = g.grundlage(T, "1530", "eroeffnung")
    assert (ok2[0] == (T["mit"][0] & (preis[0] >= 5))).all() and ok2[0].sum() >= 9  # seit der Eröffnung geht schon am ersten Tag
    assert T["kurztag"].sum() == len(g.KURZ)  # Liste gilt, auch wenn die Daten nichts zeigen


def test_zufall_wird_nicht_gefunden():
    e = g.auswerten(*erfunden(0, 2), [])
    k = e["kennzahlen"]
    assert e["urteil"] != "haelt"
    assert abs(k["skeptiker"]["pruefung"]["vor_kosten"]["t"]) < 3
    assert k["pruefung"][k["sieger"]]["mittel_bp"] < 0  # ohne Effekt fressen die Kosten den Gewinn


def test_split_tag_faellt_weg():
    lang, m = erfunden(0, 4, n=12)
    tag = g.tagnummer("2022-03-01")
    vor = lang[(lang["sym"] == "S3") & (lang["tag"] == g.tagnummer("2022-02-28"))]["p960"].iloc[0]
    for s, faktor in (("S3", .5), ("S4", .6)):  # 2:1-Split, und ein echter Einbruch um 40 %
        z = (lang["sym"] == s) & (lang["tag"] >= tag)
        spalten = [c for c in lang.columns if c not in ("tag", "sym", "n955", "uv", "uv_frueh", "uv_spaet")]
        lang.loc[z, spalten] *= faktor
    T = g.tafel(lang, m)
    i = T["datum"].get_loc(pd.Timestamp("2022-03-01"))
    j3, j4 = T["syms"].index("S3"), T["syms"].index("S4")
    assert T["split"][i, j3] and not T["split"][i, j4] and T["split"].sum() == 1
    assert T["vortag"][i, j3] == pytest.approx(vor)


# --- ganzer Weg mit gefälschtem Netz: Liste seitenweise, Parquet, verkürzter Tag, Sommerzeit, SPY -----------------------

class Antwort:
    def __init__(self, inhalt=None, json_=None, weiter=None):
        self.content, self._json, self.links = inhalt, json_, ({"next": {"url": weiter}} if weiter else {})

    def json(self):
        return self._json


def test_ganzer_weg_offline(tmp_path, monkeypatch):
    tage = [str(t.date()) for t in pd.bdate_range("2023-10-30", "2023-12-08") if str(t.date()) != "2023-11-23"]
    syms = [f"T{i}" for i in range(13)] + ["BRK.B", "SPY"]
    rng = np.random.default_rng(5)
    dateien = {}
    for s in syms:
        stufen = 30 + rng.random() * 50 + np.cumsum(rng.normal(0, .05, (len(tage), 1440)), axis=1)
        d = kerzen(tage, lambda i, mi: float(stufen[i, mi]), kurztage=("2023-11-24",)).assign(symbol=s)
        b = io.BytesIO()
        d.to_parquet(b)
        dateien[f"data/stocks/1m/{s}.parquet"] = b.getvalue()
    liste = [{"type": "file", "path": p, "size": len(b)} for p, b in dateien.items()] + [{"type": "file", "path": "data/stocks/1m/NOPE.parquet", "size": 1}]

    def get(url):
        if "/api/" in url and "cursor" not in url:
            return Antwort(json_=liste[:7], weiter=url + "&cursor=2")
        if "/api/" in url:
            return Antwort(json_=liste[7:])
        return Antwort(inhalt=dateien[url.split("/resolve/main/")[1]])

    m = "ticker,name,start_date,end_date\n" + "".join(f"{s},x,2015-01-01,\n" for s in syms if s != "SPY") + "T1,x,2010-01-01,2012-01-01\n"
    monkeypatch.setattr(g, "_get", get)
    monkeypatch.setattr(g, "holen", lambda *a, **k: m.encode())
    monkeypatch.setattr(g, "ORT", tmp_path)
    for k, v in {"VON": "2023-10-30", "SUCHE_BIS": "2023-11-17", "PRUEF_VON": "2023-11-20", "BIS": "2023-12-08"}.items():
        monkeypatch.setattr(g, k, v)
    lang, mm, hinweise = g.laden()
    assert set(lang["sym"]) == {g.kurz(s) for s in syms} and (tmp_path / g.ZWISCHEN).exists()
    T = g.tafel(lang, mm)
    i = T["datum"].get_loc(pd.Timestamp("2023-11-24"))
    assert T["kurztag"][i] and T["daten_k"][i] and T["liste_k"][i] and T["kurztag"].sum() == 1
    j = T["syms"].index("T2")
    assert T["vortag"][i + 1, j] == pytest.approx(T["F"]["s13"][i, j])  # Montag nach dem kurzen Tag: Schluss um 13 Uhr
    assert T["spy"] is not None and "SPY" not in T["syms"]
    e = g.auswerten(lang, mm, hinweise)
    assert e["kennzahlen"]["absicherung"]["gegen"] == "SPY" and e["von"] == "2023-11-20" and e["bis"] == "2023-12-08"
    assert len(e["kennzahlen"]["suche"]) == 12 and not [h for h in e["hinweise"] if "nicht gerechnet" in h]
    # zweiter Aufruf liest den Zwischenspeicher
    monkeypatch.setattr(g, "_get", lambda url: (_ for _ in ()).throw(RuntimeError("kein Netz")))
    lang2, _, h2 = g.laden()
    assert len(lang2) == len(lang) and h2[:-1] == hinweise
