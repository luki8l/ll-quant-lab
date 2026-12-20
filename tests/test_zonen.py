"""Zielzonen einfrieren und nachkontrollieren, ohne Netz."""
import json

import numpy as np
import pandas as pd
import pytest

from lab import zone as z
from lab import zonen


def tafel(kurs: np.ndarray, n_test: int = 1) -> z.Daten:
    tage = pd.bdate_range("2026-01-05", periods=len(kurs))
    return z.Daten(tage, ["TEST", "AAA", "BBB"][: kurs.shape[1]], n_test, kurs, kurs, kurs, kurs, kurs, np.zeros(kurs.shape, bool))


def kurz(unten: float, oben: float) -> dict:
    return {k: {str(n): [unten, oben] for n in z.HORIZONTE} for k in ("zone", "taschenrechner")}


def test_kontrolle_zaehlt_nur_abgelaufene_fenster(tmp_path):
    kurs = np.full((30, 3), 100.0)
    kurs[5:, 1] = 104  # AAA plus 4 % nach fünf Tagen
    kurs[5:, 2] = 120  # BBB plus 20 %
    d = tafel(kurs)
    assert zonen.einfrieren(str(d.tage[0].date()), {"AAA": kurz(-.05, .05), "BBB": kurz(-.05, .05)}, {}, tmp_path)
    k = zonen.kontrolle(d, tmp_path)
    assert k["5"] == {"faellig": 2, "zone": 1, "taschenrechner": 1}
    assert k["21"]["faellig"] == 2 and k["63"]["faellig"] == 0


def test_split_stoert_nicht(tmp_path):
    """Kurse kommen rückwirkend um Splits bereinigt, deshalb zählt nur das Verhältnis."""
    d = tafel(np.full((10, 2), 10.0))  # beim Einfrieren standen 100 im Markt, heute nach 10:1-Split 10
    zonen.einfrieren(str(d.tage[0].date()), {"AAA": kurz(-.05, .05)}, {}, tmp_path)
    assert zonen.kontrolle(d, tmp_path)["5"]["zone"] == 1


def test_eingefroren_bleibt_eingefroren(tmp_path):
    assert zonen.einfrieren("2026-12-18", {"AAA": kurz(-.1, .1)}, {}, tmp_path)
    vorher = (tmp_path / "2026-12-18.json").read_text()
    assert not zonen.einfrieren("2026-12-18", {"AAA": kurz(-.5, .5)}, {}, tmp_path)
    assert (tmp_path / "2026-12-18.json").read_text() == vorher
    assert json.loads(vorher)["kurz"]["AAA"]["zone"]["21"] == [-.1, .1]


def test_fehlender_letzter_tag_bricht_ab():
    kurs = np.full((10, 2), 10.0)
    kurs[-1, 1] = np.nan
    with pytest.raises(RuntimeError, match="AAA"):
        zonen.pruefe(tafel(kurs))


def test_vergessener_split_bricht_ab(monkeypatch):
    kurs = np.full((10, 2), 100.0)
    kurs[8:, 1] = 25  # 4:1-Split, den die Quelle noch nicht eingerechnet hat
    d = tafel(kurs)
    with pytest.raises(RuntimeError, match=f"AAA {d.tage[8].date()}"):
        zonen.pruefe(d)
    monkeypatch.setattr(zonen, "BESTAETIGT", {f"AAA {d.tage[8].date()}"})
    zonen.pruefe(d)
