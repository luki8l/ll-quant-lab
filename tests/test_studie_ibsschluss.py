"""Nr. 41 IBS ehrlich mit erfundenen Minutenkursen."""
import numpy as np
import pandas as pd

from lab.studien import ibsschluss as s


def kerzen(tag, preise, start=570):
    p = np.asarray(preise, float)
    return pd.DataFrame({"tag": pd.Timestamp(tag), "m": np.arange(start, start + len(p)), "open": p, "high": p + .01, "low": p - .01, "close": p})


def test_ibs_nur_aus_kerzen_vor_der_uhrzeit():
    p = np.linspace(100, 90, 380)  # fällt bis 15:50 Uhr
    d = kerzen("2024-03-04", np.r_[p, np.full(10, 200.0)])  # danach Sprung: darf nichts ändern
    x = s.ehrlich(d, 950)
    assert abs(x.iloc[0] - .01 / (100.01 - 89.99)) < 1e-9


def test_leer_bei_wenigen_alten_oder_halben_tagen():
    assert s.ehrlich(kerzen("2024-03-04", np.linspace(100, 90, 90), 860), 950).isna().all()  # zu wenige
    assert s.ehrlich(kerzen("2024-03-04", np.linspace(100, 90, 300)), 950).isna().all()  # letzte Kerze um 14:29
    assert s.ehrlich(kerzen("2024-11-29", np.linspace(100, 90, 390)), 950).isna().all()  # halber Tag


def test_spaeter_kauf():
    p = np.r_[np.full(381, 100.0), np.full(9, 102.0)]
    d = kerzen("2024-03-04", p)  # 15:51 ist Kerze 381
    assert abs(s.spaeter_kauf(d).iloc[0] - 0) < 1e-9
    p[381] = 100.0
    assert abs(s.spaeter_kauf(kerzen("2024-03-04", p)).iloc[0] - .02) < 1e-9


def test_ganzer_ablauf(monkeypatch):
    g = np.random.default_rng(3)
    tage = pd.bdate_range("2015-12-01", "2018-06-29")

    def bau(e):
        teile, zeilen, kurs = [], [], 100.0
        dreh = 0.0
        for t in tage:
            r = g.normal(0, .0006, 390)
            r[0] += dreh
            p = kurs * np.exp(np.cumsum(r))
            teile.append(pd.DataFrame({"tag": t, "m": np.arange(570, 960), "open": p, "high": p, "low": p, "close": p}))
            ib = (p[-1] - p.min()) / (p.max() - p.min())
            dreh = .01 if ib < .1 else 0.0  # eingebauter Rückprall
            zeilen.append((t, p[0], p.max(), p.min(), p[-1]))
            kurs = p[-1]
        return pd.concat(teile, ignore_index=True), pd.DataFrame(zeilen, columns=["Date", "Open", "High", "Low", "Close"]).set_index("Date")

    lager = {e: bau(e) for e in s.ETFS}
    monkeypatch.setattr(s, "minuten", lambda e: lager[e][0])
    monkeypatch.setattr(s.w, "yahoo", lambda e, *a, **k: lager[e][1])
    d = s.rechnen()
    k = d["kennzahlen"]
    assert d["von"] >= "2016-01-04" and d["urteil"] == "haelt"
    assert 0 < k["anteil_gewinn"] < 1 and k["perfekt"]["k0"]["sharpe"] > k["ehrlich"]["k0"]["sharpe"] > k["ehrlich"]["k5"]["sharpe"]
    v = k["vergleich"]
    assert v["beide"]["bp"] > 50 and v["nur_perfekt"]["bp"] > 50 and abs(v["nur_ehrlich"]["bp"]) < 40
    assert 50 < v["treffer_ehrlich"] * 100 < 100
    assert k["schwelle_bp"] > 5 and set(k["zeiten"]) == set(s.ZEITEN)
