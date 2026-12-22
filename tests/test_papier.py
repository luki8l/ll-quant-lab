"""Papierdepot mit erfundenen Kursen und fester Uhr."""
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from lab import papier as p

T = pd.Timestamp
uhr = lambda s: datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def test_kalender_kennt_echte_feiertage():
    assert [str(x) for x in sorted(p.feiertage(2024))] == ["2024-01-01", "2024-01-15", "2024-02-19", "2024-03-29", "2024-05-27", "2024-06-19", "2024-07-04", "2024-09-02", "2024-11-28", "2024-12-25"]
    assert T("2021-12-31") in p.boersentage(T("2021-12-01"), T("2021-12-31"))  # Neujahr am Samstag wird nicht vorgezogen


def test_monatsende_drei_tage():
    halten = [str(t.date()) for t in p.boersentage(T("2026-12-01"), T("2026-12-31")) if p.anleihe_halten(t)]
    assert halten == ["2026-12-28", "2026-12-29", "2026-12-30"]  # Kauf am 28. zum Schluss, Verkauf am 31. zum Schluss


def test_nur_zwischen_schluss_und_eroeffnung():
    assert p.entscheidungstag(uhr("2026-12-22T12:10")) == T("2026-12-21")
    assert p.entscheidungstag(uhr("2026-12-22T14:30")) is None and p.entscheidungstag(uhr("2026-12-22T21:00")) is None
    assert p.entscheidungstag(uhr("2026-12-22T21:05")) == T("2026-12-22")
    assert p.entscheidungstag(uhr("2026-12-26T12:00")) == T("2026-12-24")
    assert p.entscheidungstag(uhr("2026-07-06T13:29")) == T("2026-07-02")  # Sommerzeit, 3. Juli ist zu


def test_eintrag_und_deckel():
    ib = pd.Series(.5, index=p.ETFS)
    ib[["QQQ", "EWJ"]], ib["EWY"] = [.02, .0999], np.nan
    e = p.eintrag(T("2026-12-28"), ib)
    assert set(e["ibs"]) == {"QQQ", "EWJ"} and abs(e["ibs"]["QQQ"] - 1 / 14) < 1e-6
    assert abs(sum(e["zusammen"].values()) - 1) < 1e-6 and e["monatsende"] == {"IEF": 1.0}
    alle = p.eintrag(T("2026-12-28"), pd.Series(.01, index=p.ETFS))
    assert "IEF" not in alle["zusammen"] and abs(sum(alle["zusammen"].values()) - 1) < 1e-6
    assert p.eintrag(T("2026-12-22"), ib.where(ib.index.isin(p.ETFS[:9])))["ibs"] == {}  # unter zehn ETFs
    assert "hinweis" in p.eintrag(T("2026-12-24"), pd.Series(dtype=float), kurz=True)


def kurse(tage):
    c = pd.DataFrame(100.0, index=tage, columns=[*p.ETFS, p.ANLEIHE])
    return c


def test_depot_von_hand():
    i = pd.DatetimeIndex(["2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"])
    c = kurse(i)
    c.loc["2026-12-22":, "QQQ"] = 110.0
    c.loc["2026-12-23":, "QQQ"] = 99.0
    z = pd.Series(1e-4, index=i)
    e = [{"tag": "2026-12-21", "ibs": {"QQQ": .1}, "monatsende": {}, "zusammen": {"QQQ": .1, "IEF": .9}}, {"tag": "2026-12-22", "ibs": {"QQQ": .1}, "monatsende": {}, "zusammen": {"QQQ": .1}}]
    x = p.depot(e, c, z)
    assert list(x.index) == list(i[1:])
    assert abs(x["ibs"].iloc[0] - (.1 * (.1 - 1e-4) - .1 * 2e-4)) < 1e-12
    assert abs(x["ibs"].iloc[1] - .1 * (-.1 - 1e-4)) < 1e-12  # Signal gilt weiter, kein Handel
    assert abs(x["ibs"].iloc[2] + .1 * 2e-4) < 1e-12  # kein Eintrag: Verkauf, nur Kosten
    assert abs(x["zusammen"].iloc[0] - (.1 * (.1 - 1e-4) - .9 * 1e-4 - .1 * 2e-4 - .9 * 1e-4)) < 1e-12


def test_depot_gleich_nr41_und_nr42():
    """Ohne Zins und mit gleichen Kosten muss dasselbe herauskommen wie in den Studien."""
    from lab.studien.ibsschluss import lauf
    from lab.studien.monatsende import fenster
    g = np.random.default_rng(3)
    i = p.boersentage(T("2024-01-01"), T("2024-12-31"))
    c = pd.DataFrame(100 * np.cumprod(1 + g.normal(0, .01, (len(i), 16)), axis=0), index=i, columns=[*p.ETFS, p.ANLEIHE])
    ib = pd.DataFrame(g.random((len(i), 15)), index=i, columns=p.ETFS)
    x = p.depot([p.eintrag(t, ib.loc[t]) for t in i], c, pd.Series(0.0, index=i))
    s = lauf({"c": c}, ib, i[0], i[-1], 2e-4)["r"]
    gleich = x["ibs"].reindex(s.index)
    assert np.allclose(gleich.to_numpy(), s.to_numpy(), atol=1e-9)
    a, b = p.monatswerte(x["monatsende"]), fenster(c[p.ANLEIHE].pct_change().dropna(), 3, 0.0)
    # Kauf und Verkauf kosten je 1 Basispunkt. Der Verkauf am letzten Tag wird erst am nächsten Börsentag gebucht, also im Folgemonat.
    assert np.allclose(a.to_numpy()[1:11] + 2e-4, b.to_numpy()[1:11], atol=1e-9)


def test_beweis_haelt_an():
    ja = p.beweis(np.full(5000, .001), .001, .01)
    assert ja[-1] == p.GRENZE and p.stand(ja[-1]) == "belegt" and (np.diff(ja) >= 0).all()
    rauf_runter = p.beweis(np.r_[np.full(1000, .002), np.full(9000, -.01)], .001, .01)
    assert rauf_runter[-1] == p.GRENZE  # einmal entschieden, bleibt entschieden
    assert p.stand(p.beweis(np.full(5000, -.001), .001, .01)[-1]) == "widerlegt" and p.stand(0.0) == "offen"


def test_nie_ueberschreiben(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "ORT", tmp_path)
    k = pd.DataFrame({"tag": T("2026-12-21"), "m": range(570, 960), "high": 101.0, "low": 99.0, "close": 99.1})
    assert p.aufschreiben(uhr("2026-12-22T12:00"), False, lambda: {e: k for e in p.ETFS}) == "2026-12-21.json"
    vorher = (tmp_path / "2026-12-21.json").read_text()
    assert len(json.loads(vorher)["ibs"]) == 15
    assert p.aufschreiben(uhr("2026-12-22T13:00"), False, lambda: {e: k.assign(close=100.9) for e in p.ETFS}) is None and (tmp_path / "2026-12-21.json").read_text() == vorher
    assert p.aufschreiben(uhr("2026-12-22T15:00"), False, lambda: {}) is None
    with pytest.raises(RuntimeError):
        p.aufschreiben(uhr("2026-12-22T22:00"), False, lambda: {})
    p.aufschreiben(uhr("2026-12-23T08:00"), True, lambda: {})
    assert json.loads((tmp_path / "2026-12-22.json").read_text())["ibs"] == {}


def test_halber_tag(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "ORT", tmp_path)
    k = pd.DataFrame({"tag": T("2026-12-24"), "m": range(570, 780), "high": 101.0, "low": 99.0, "close": 99.1})
    p.aufschreiben(uhr("2026-12-24T22:00"), False, lambda: {e: k for e in p.ETFS})
    assert "Halber" in json.loads((tmp_path / "2026-12-24.json").read_text())["hinweis"]


def test_bericht():
    i = p.boersentage(T("2026-12-21"), T("2027-01-08"))
    c = kurse(i)
    liste = [p.eintrag(t, pd.Series(.05, index=p.ETFS)) for t in i]
    b = {"teile": {t: {"mu": 1e-3, "sigma": 1e-2} for t in p.TEILE}}
    r = p.bericht(liste, p.depot(liste, c, pd.Series(0.0, index=i)), b, uhr("2027-01-09T08:00"))
    assert r["teile"]["monatsende"]["n"] == 1 and r["fenster"] == {"kauf": "2027-01-26", "verkauf": "2027-01-29"}
    assert 0 < r["teile"]["ibs"]["fuellung"] < .5 and r["letzte"][0]["ergebnis"] is None and r["letzte"][1]["ergebnis"] is not None
    erster = p.bericht(liste[:1], p.depot(liste[:1], c.iloc[:1], pd.Series(0.0, index=i[:1])), b, uhr("2026-12-22T12:00"))
    assert erster["heute"]["tag"] == "2026-12-21" and erster["teile"]["ibs"]["n"] == 0 and erster["verkauf_am"] == "2026-12-22"
    leer = p.bericht([], p.depot([], c, None), b, uhr("2026-12-22T12:00"))
    assert leer["heute"] is None and leer["fenster"]["kauf"] == "2026-12-28" and leer["teile"]["ibs"]["fuellung"] == .5
