"""Kauf- und Verkaufszonen einfrieren und nachkontrollieren, ohne Netz."""
import json

import numpy as np
import pandas as pd
import pytest

from lab import technik as k, technik_zonen as tz, zone as z
from lab.studien import technik as s


def tafel(c: np.ndarray, rand: float = 0) -> z.Daten:
    c = np.column_stack([c, c])
    return z.Daten(pd.bdate_range("2023-01-02", periods=len(c)), ["TEST", "AAA"], 1, c, c * (1 + rand), c * (1 - rand), c, c, np.zeros(c.shape, bool))


TEST = {"app": {"erreichen": {q: [{"abstand": .25, "p": .9, "spanne90": [.8, 1.0]}, {"abstand": 3.0, "p": .1, "spanne90": [.0, .2]}] for q in ("kauf", "verkauf")},
                "drehen": {a: {q: {"zufall": .5, "aktien": {}, "ohne_geschichte": {"p": .51, "spanne90": [.4, .6]}} for q in ("kauf", "verkauf")} for a in ("elliott", "halt", "schwankung")}, "blase": {"grenze_oben": .5, "grenze_unten": .2}}}


def test_runden():
    assert tz.runden(183.37, 6) == 183 and tz.runden(1043, 30) == 1045 and tz.runden(4.7312, .12) == 4.74 and tz.runden(62.31, 2.5) == 62.5


def test_chance_liegt_zwischen_den_stuetzen():
    x = tz.chance(TEST["app"]["erreichen"]["kauf"], 1.625)
    assert x["p"] == pytest.approx(.5) and x["spanne90"] == pytest.approx([.4, .6])


def einfrieren(ordner, stand, nah, seite="kauf", d=.1):
    (ordner / f"{stand}.json").write_text(json.dumps({"stand": stand, "aktien": {"AAA": {"d": d, "zonen": [{"verfahren": "halt", "seite": seite, "nah": nah, "fern": nah * 1.3}]}}}))


@pytest.mark.parametrize("danach, soll", [([100] * 5, "offen"), ([100] * 70, "nicht erreicht"), ([94, 95], "berührt"), ([94, 100, 106], "gedreht"), ([94, 85], "gebrochen"), ([94] + [96] * 63, "gedreht"), ([94] + [94.9] * 70, "gebrochen")])
def test_kontrolle(tmp_path, danach, soll):
    d = tafel(np.array([100.0] * 3 + danach))
    einfrieren(tmp_path, str(d.tage[2].date()), -.05)
    zaehlung, laeuft = tz.kontrolle(d, tmp_path)
    assert zaehlung["halt"][soll] == 1 and sum(zaehlung["halt"].values()) == 1 and sum(zaehlung["elliott"].values()) == 0
    assert len(laeuft) == (soll == "berührt")


def test_split_stoert_nicht(tmp_path):
    """Nach einem Split kommen alle Kurse umgerechnet, die Zone bleibt am selben Fleck."""
    for teiler in (1, 10):
        d = tafel(np.array([100.0] * 3 + [94, 95]) / teiler)
        einfrieren(tmp_path, str(d.tage[2].date()), -.05)
        x = tz.kontrolle(d, tmp_path)[1][0]
        assert x["dollar"][1] == pytest.approx(95 / teiler, rel=.01) and x["am"] == str(d.tage[3].date())


def test_heute_passt_zum_rechenkern(tmp_path):
    rng = np.random.default_rng(11)
    d = tafel(np.exp(4 + np.cumsum(rng.standard_normal(900) * .02)), .01)
    a = tz.heute(d, TEST)["AAA"]
    x = s.reihen(d)[1]
    kern = k.zonen(x["h"], x["l"], x["c"], 899)
    assert sum(y["verfahren"] != "schwankung" for y in a["zonen"]) == len(kern["elliott"]) + len(kern["halt"]) > 0
    for y in a["zonen"]:
        kurs = d.c[-1, 1]
        rand = kurs * (1 + y["nah"])
        assert (rand < kurs) == (y["seite"] == "kauf") and y["dollar"][0] < y["dollar"][1] and min(abs(v - rand) for v in y["dollar"]) < rand * .01
        assert (y["gebrochen"] < rand < y["gedreht"]) if y["seite"] == "kauf" else (y["gedreht"] < rand < y["gebrochen"])
    assert all(j <= 0 for j, _ in a["wellen"]["linie"]) and tz.einfrieren("2026-01-01", {"AAA": a}, tmp_path) and not tz.einfrieren("2026-01-01", {}, tmp_path)


def test_jede_aktie_bekommt_beide_seiten():
    """Ohne Elliott- und Haltezone steht dort die Schwankungsmarke, genau eine Monatsbewegung entfernt."""
    d = tafel(np.exp(4 + np.arange(400) * .01 + np.tile([0, .004], 200)), .001)  # steigt immer nur: keine Wendepunkte
    a = tz.heute(d, TEST)["AAA"]
    assert [(y["verfahren"], y["seite"], y["abstand_d"]) for y in a["zonen"]] == [("schwankung", "kauf", pytest.approx(1)), ("schwankung", "verkauf", pytest.approx(1))]
