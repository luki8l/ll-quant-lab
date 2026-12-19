"""Studie Verfall mit erfundenen Signalen, ohne Netz."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import verfall as v

MONATE = pd.period_range("1960-01", "2025-12", freq="M")


def doku(n: int, **neu) -> pd.DataFrame:
    return pd.DataFrame({"Acronym": [f"S{i}" for i in range(n)], "Cat.Signal": "Predictor", "Authors": "Xie", "Year": 2000, "SampleStartYear": 1970, "SampleEndYear": 1995, "Return": 1.0} | neu)


def reihe(original: float, zwischen: float, danach: float, test: float, start: int = 1970, ende: int = 1995, jahr: int = 2000) -> np.ndarray:
    """Außerhalb der erlaubten Monate steht 1000, damit jeder falsche Monat auffällt."""
    y, m = MONATE.year, MONATE
    return np.select([y < start, y <= ende, y <= jahr, m < pd.Period("2016-03", "M")], [1000.0, original, zwischen, danach], test)


def zufall(n: int, original: float, test: float, seed: int) -> pd.DataFrame:
    """Signale mit gemeinsamer und eigener Schwankung."""
    g = np.random.default_rng(seed)
    x = g.normal(0, 1, (len(MONATE), 1)) + g.normal(0, 3, (len(MONATE), n))
    return pd.DataFrame(x + np.where(MONATE.year <= 2000, original, test)[:, None], MONATE, [f"S{i}" for i in range(n)])


def test_von_hand_gerechnet():
    r = pd.DataFrame({"S0": reihe(1.0, .8, .4, .25), "S1": reihe(.5, .4, .2, .5)}, MONATE)
    e = v.auswerten(r, doku(2), r, zuege=200)
    k = e["kennzahlen"]
    assert k["original"] == pytest.approx(.75) and k["test"] == pytest.approx(.375) and k["rueckgang"] == pytest.approx(.5)  # nicht .375, das Mittel der Verhältnisse
    assert k["intervall"] == pytest.approx([.5, .5]) and e["urteil"] == "haelt" and all(x["erfuellt"] for x in e["kriterien"])
    assert e["bild"]["glaeser"] == pytest.approx([1, .8, .4, .5])
    assert k["wie_im_paper"]["rueckgang_nach_stichprobe"] == pytest.approx(.2) and k["wie_im_paper"]["rueckgang_nach_veroeffentlichung"] == pytest.approx(.6)
    c = e["bild"]["kurve"]
    assert c["start"] == "2016-02" and len(c["reihen"]["alle"]) == 119 and c["reihen"]["alle"][-1] == pytest.approx(100 * 1.00375**118, abs=.06)
    assert e["bild"]["signale"][0] == {"name": "S0", "autor": "Xie", "jahr": 2000, "original": 1.0, "test": .25}


def test_auswahl():
    r = pd.DataFrame({f"S{i}": reihe(1, 1, 1, 1) for i in range(6)}, MONATE)
    r.loc[:"1991-01", "S3"] = np.nan  # 59 Monate in der Originalzeit
    r.loc["2021-03":, "S4"] = np.nan  # genau 60 Monate im Testfenster
    r.loc["2021-02":, "S5"] = np.nan  # 59
    d = doku(7, **{"Cat.Signal": ["Predictor", "Placebo"] + ["Predictor"] * 5, "Year": [2015, 2000, 2016, 2000, 2000, 2000, 2000]})
    a, weg = v.auswahl(r, d)
    assert list(a.index) == ["S0", "S4"]
    assert weg == {"nach 2015 erschienen": ["S2"], "nicht in den Daten": ["S6"], "Originalzeit unter 60 Monaten": ["S3"], "Testfenster unter 60 Monaten": ["S5"]}


def test_echter_verfall_und_kein_verfall():
    d, u = doku(150), lambda o, t, s: v.auswerten(zufall(150, o, t, s), d, zufall(150, o, t, s), zuege=500)
    e = u(.7, .15, 1)
    assert e["urteil"] == "haelt" and e["kennzahlen"]["rueckgang"] == pytest.approx(1 - .15 / .7, abs=.35)
    assert [u(.7, .7, s)["urteil"] for s in range(5)].count("haelt") == 0


def test_intervall_trifft():
    """95-%-Intervall: Der wahre Rückgang von 50 % liegt in den meisten erfundenen Welten darin."""
    treffer = []
    for s in range(40):
        x = zufall(40, .8, .4, 100 + s)
        lo, hi = v.rueckgang(v.teil(x, v.jan(1970), v.jan(1995) + 11), v.teil(x, v.nr(v.VON), v.nr(v.BIS)), 400)["intervall"]
        treffer.append(lo <= .5 <= hi)
    assert np.mean(treffer) >= .8


def test_urteil_und_namen():
    assert [v.urteil(*x) for x in ((.5, .01), (.5, -.01), (.49, .2), (.25, .1), (.249, .1), (-.3, -1))] == ["haelt", "teils", "teils", "teils", "kippt", "kippt"]
    assert [v.kurz(a) for a in ("Xie", "Fama and French", "Bali, Cakici, and Whitelaw", "Ang et al.", "Avramov et al", "Hirshleifer, Hou, Teoh, Zhang", "Anderson and Garcia-Feijoo", "Asquith Pathak and Ritter")] == [
        "Xie", "Fama, French", "Bali u. a.", "Ang u. a.", "Avramov u. a.", "Hirshleifer u. a.", "Anderson, Garcia-Feijoo", "Asquith u. a."]
    with pytest.raises(RuntimeError):
        v.monatlich(pd.DataFrame({"date": ["2020-01-31", "2020-03-31"], "a": [1.0, 2.0]}))
