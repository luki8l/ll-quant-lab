"""Nr. 50 mit erfundenen Verträgen und Kursen."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import uebernahme as u
from lab.studien.uebernahme_daten import auszug, grund, lesen

KAL = pd.bdate_range("2014-01-01", "2020-12-31")
T = pd.Timestamp


def reihe(ab: str, bis: str, p: float = 24.5, faktor: dict | None = None) -> pd.DataFrame:
    i = KAL[(KAL >= ab) & (KAL <= bis)]
    c = pd.Series(p, i)
    for t, f in (faktor or {}).items():
        c[c.index >= t] *= f
    return pd.DataFrame({"close": c, "dollar": 2e6})


def vertrag(**a) -> dict:
    return {"art": "DEFM14A", "firma": "ACME", "ziel": None, "cik": "1", "tag": T("2015-04-14"), "pfad": "x", "preis": 25.0, "wertrecht": 0, "kuerzel": ["ACME"], "kurse": [("2015-04-10", 24.5)]} | a


TEXT = """STANDARD INDUSTRIAL CLASSIFICATION: SOFTWARE [7372]
<p>Dear Stockholder: you will be entitled to receive $25.50 in cash, without interest, for each share of Acme common stock. This is a premium of approximately 31% over the closing price of $19.47 on March 3, 2015,
the last trading day before the announcement. The initial proposal was $20.00 in cash. Our stock trades on NASDAQ under the symbol "ACME". On April 10, 2015, the closing price was $25.05. {}
Each share will be converted into the right to receive $25.50 in cash, without interest. The termination fee is $12.5 million in cash. Par value $0.01 per share.</p>"""


def test_vertrag_lesen():
    lies = lambda zusatz, art="DEFM14A": lesen(auszug(TEXT.format(zusatz)) | {"art": art, "firma": "ACME", "cik": "1", "tag": "2015-04-14", "pfad": "x"})
    x = lies("")
    assert x["preis"] == 25.5 and x["kuerzel"] == ["ACME"] and set(x["kurse"]) == {("2015-03-03", 19.47), ("2015-04-10", 25.05)} and grund(x) == ""
    assert grund(lies("The exchange ratio. " * 16)) == "auch Aktien als Bezahlung"
    assert grund(lies("trust account " * 6)) == "Börsenmantel (SPAC)"
    assert grund(lies("", "SC TO-T")) == "Angebot nur für einen Teil"
    assert grund(lies("Offer to purchase all of the outstanding shares.", "SC TO-T")) == ""
    assert grund(lies("Offer to purchase up to 20,000,000 shares. All of the outstanding shares.", "SC TO-T")) == "Angebot nur für einen Teil"
    assert grund(lies("Offer to purchase up to 30% of the outstanding shares. All of the outstanding shares.", "SC TO-T")) == "Angebot nur für einen Teil"


def test_kuerzel_weit_hinten_im_text():
    x = auszug("<p>" + "Wort " * 9000 + 'The shares trade on Nasdaq under the symbol "ARIA". On January 6, 2017, the closing price was $13.77.</p>') | {"art": "SC TO-T", "firma": "A", "cik": "1", "tag": "2017-01-19", "pfad": "x"}
    assert lesen(x)["kuerzel"] == ["ARIA"]


def test_kuerzel_muss_zum_text_passen():
    k = {"ACME": reihe("2015-01-01", "2015-06-30"), "ALT": reihe("2015-01-01", "2015-06-30", 80)}
    x = pd.DataFrame([vertrag(kuerzel=["ALT", "ACME"])]).itertuples().__next__()
    assert u.zuordnen(x, k) == ("ACME", "")
    x = pd.DataFrame([vertrag(kuerzel=["ALT"])]).itertuples().__next__()
    assert u.zuordnen(x, k) == (None, "Börsenkurs passt nicht zum Text")
    x = pd.DataFrame([vertrag(kuerzel=["ACME"], kurse=[("2015-04-10", 24.5), ("2015-03-02", 10.0), ("2015-03-03", 11.0)])]).itertuples().__next__()
    assert u.zuordnen(x, k)[0] is None


def test_wege():
    fertig, art = u.weg(reihe("2015-01-01", "2015-06-30"), KAL, T("2015-04-14"))
    assert art == "verschwunden" and fertig.index[0] == T("2015-04-15") and fertig.index[-1] == T("2015-06-30")
    lang, art = u.weg(reihe("2015-01-01", "2020-12-31"), KAL, T("2015-04-14"))
    assert art == "Zeit um" and len(lang) == 253
    kurz = KAL[KAL <= "2015-07-03"]
    assert u.weg(reihe("2015-01-01", "2015-06-30"), kurz, T("2015-04-14"))[1] == "läuft"
    # Das Kürzel gehört später einer anderen Firma
    neu = pd.concat([reihe("2015-01-01", "2015-06-30"), reihe("2015-09-01", "2016-12-30", 300)])
    w, art = u.weg(neu, KAL, T("2015-04-14"))
    assert art == "verschwunden" and w.max() < 30
    # Ein einzelner falscher Tag zählt nicht, ein echter Absturz schon
    x = reihe("2015-01-01", "2015-06-30")
    x.loc[T("2015-05-05"), "close"] = 245
    assert u.weg(x, KAL, T("2015-04-14"))[0].max() < 30
    assert np.isclose(u.weg(reihe("2015-01-01", "2015-06-30", faktor={"2015-05-05": .6}), KAL, T("2015-04-14"))[0].min(), 14.7)


def test_handeln_und_depot():
    k = {"ACME": reihe("2015-01-01", "2015-06-30", faktor={"2015-06-30": 25 / 24.5}), "PLOP": reihe("2015-01-01", "2020-12-31", faktor={"2015-05-05": .6}), "ENG": reihe("2015-01-01", "2015-06-30", 24.9), "SPY": reihe("2014-01-01", "2020-12-31")}
    v = pd.DataFrame([vertrag(pfad="a"), vertrag(pfad="b", kuerzel=["PLOP"]), vertrag(pfad="c", kuerzel=["ENG"], kurse=[("2015-04-10", 24.9)]), vertrag(pfad="d", tag=T("2015-05-20"))])
    h = u.handeln(v, k, KAL).set_index("pfad")
    assert h.at["d", "grund"] == ""
    b = u.aufgebessert(h)
    assert np.isclose(b.at["a", "weg"].iloc[-1], 25 * 1.015 ** (h.at["a", "tage"] / 252)) and h.at["a", "weg"].iloc[-1] < 25.01
    assert u.deals(u.gewaehlt(h))["geplatzt"] < .51
    assert np.isclose(h.at["a", "netto"], 25 / (24.5 * 1.0015) - 1) and h.at["a", "bezahlt"] and np.isclose(h.at["a", "abstand"], h.at["a", "netto"])
    assert h.at["b", "art"] == "Zeit um" and not h.at["b", "bezahlt"] and np.isclose(h.at["b", "netto"], .6 * .9985 / 1.0015 - 1)
    g = u.gewaehlt(h.reset_index())
    assert set(g["pfad"]) == {"a", "b", "d"}  # c liegt unter einem Prozent
    d, drin = u.depot(g, KAL, pd.Series(0.0, KAL))
    assert len(drin) == 2 and np.isclose(d["kapital"].iloc[-1], 1 + (h.at["a", "netto"] + h.at["b", "netto"]) / 20)
    assert d["offen"].max() == 2 and np.isclose(d["quote"].max(), .10, atol=.002)
    # Mit Ausstieg nach dem Bruch: am Tag danach verkauft, derselbe Verlust ohne ein Jahr Warten
    d2, _ = u.depot(g, KAL, pd.Series(0.0, KAL), abbruch=.1)
    assert np.isclose(d2["kapital"].iloc[-1], d["kapital"].iloc[-1]) and d2["offen"][T("2015-05-07")] == 1


def test_plaetze_groesster_abstand_zuerst():
    k = {f"S{i}": reihe("2015-01-01", "2015-06-30", 24 + i / 100) for i in range(30)}
    v = pd.DataFrame([vertrag(pfad=str(i), kuerzel=[f"S{i}"], kurse=[("2015-04-10", 24 + i / 100)]) for i in range(30)])
    h = u.handeln(v, k, KAL)
    d, drin = u.depot(u.gewaehlt(h), KAL, pd.Series(0.0, KAL))
    assert d["offen"].max() == 20 and set(drin["sym"]) == {f"S{i}" for i in range(20)}


def test_zufall_ist_null_und_vorteil_wird_erkannt(monkeypatch):
    rng = np.random.default_rng(5)
    mon = pd.period_range("2002-01", "2026-10", freq="M")
    f = pd.DataFrame({"mkt": rng.normal(.007, .045, len(mon)), "rf": .001}, mon)
    f["put"] = .5 * f["mkt"] + rng.normal(.002, .01, len(mon))
    a = u.kennzahlen(pd.Series(.001 + .1 * f["mkt"] + rng.normal(0, .01, len(mon)), mon), f)
    b = u.kennzahlen(pd.Series(.001 + .1 * f["mkt"] + rng.normal(.004, .01, len(mon)), mon), f)
    assert abs(a["t"]) < 2.5 and b["t"] > 4 and np.isclose(b["beta"], .1, atol=.03) and np.isclose(b["alpha"], .048, atol=.015)
    assert np.isclose(a["beta"], u.regression((pd.Series(0, mon) + .1 * f["mkt"]).to_numpy(), f[["mkt"]].to_numpy())["beta"][0], atol=.03)


def test_ganzer_lauf():
    rng = np.random.default_rng(1)
    kal = pd.bdate_range("2001-01-01", "2026-10-30")
    h = []
    for n, t in enumerate(kal[20:-300:12]):
        lang = int(rng.integers(20, 120))
        i = kal[kal.get_loc(t): kal.get_loc(t) + lang]
        ziel, start = 100, 100 / 1.035
        p = pd.Series(np.linspace(start, ziel * .999, len(i)), i)
        if rng.random() < .05:
            p.iloc[len(p) // 2:] *= .75
        h.append({"pfad": str(n), "tag": t, "grund": "", "sym": f"S{n}", "firma": "X", "form": "DEFM14A", "preis": 100., "wertrecht": False, "kauf": i[0], "ende": i[-1], "art": "verschwunden", "tage": len(i) - 1, "abstand": 100 / (start * 1.0015) - 1,
                  "umsatz": float(rng.integers(1, 9)) * 1e6, "brutto": p.iloc[-1] / p.iloc[0] - 1, "netto": p.iloc[-1] / (p.iloc[0] * 1.0015) - 1, "bezahlt": bool(p.iloc[-1] > 97), "weg": p})
    mon = pd.period_range("2001-01", "2026-10", freq="M")
    f = pd.DataFrame({"mkt": rng.normal(.007, .045, len(mon)), "rf": .001}, mon)
    f["put"] = .5 * f["mkt"] + rng.normal(.002, .01, len(mon))
    e = u.auswerten(pd.DataFrame(h), kal, pd.Series(.001 / 21, kal), f, fonds=lambda m, n: None)
    assert e["urteil"] in ("haelt", "teils", "kippt") and e["deals"]["n"] > 400 and .02 < e["deals"]["geplatzt"] < .09
    assert sum(n for _, n in (e["haeufig"] or {}).items()) == e["deals"]["n"]
    from lab.studien.werkzeug import rund
    import json
    json.dumps(rund(e))
