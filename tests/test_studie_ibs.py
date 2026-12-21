"""Nr. 36 IBS mit erfundenen Kursen."""
import numpy as np
import pandas as pd

from lab.studien.ibs import halten, strategie, tafel


def kurse(o, h, l, c, start="2020-01-01"):
    i = pd.bdate_range(start, periods=len(c))
    return pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c}, index=i)


def test_ibs_und_leere_spanne():
    t = tafel({"A": kurse([10, 10, 10], [11, 10, 12], [9, 10, 10], [9.1, 10, 11])})
    assert abs(t["ibs"]["A"].iloc[0] - 0.05) < 1e-12 and np.isnan(t["ibs"]["A"].iloc[1]) and t["ibs"]["A"].iloc[2] == 0.5


def test_signal_heute_rendite_morgen():
    # Tag 0 schließt am Tief (IBS 0), Tag 1 steigt um 10 %: genau diese 10 % gehören zum Tag 1
    t = tafel({"A": kurse([10, 10, 11, 11], [11, 11.5, 12, 12], [10, 10, 10.5, 10.5], [10, 11, 11.5, 11])})
    s = strategie(t, "kauf", (0.1, 0.9), "schluss", 0.0)
    assert abs(s["r"].iloc[0] - 0.10) < 1e-12 and s["r"].iloc[1:].abs().sum() == 0


def test_kosten_nur_beim_wechsel():
    # Zwei Signaltage hintereinander: einmal rein, einmal raus
    t = tafel({"A": kurse([10] * 5, [11] * 5, [10] * 5, [10, 10, 10.5, 10.5, 10.5])})
    s = strategie(t, "kauf", (0.1, 0.9), "schluss", 0.001)
    ohne = strategie(t, "kauf", (0.1, 0.9), "schluss", 0.0)
    assert abs((ohne["r"] - s["r"]).sum() - 0.002) < 1e-12


def test_eroeffnung_nimmt_den_tag():
    t = tafel({"A": kurse([10, 10.5, 11], [11, 11.5, 12], [10, 10, 10.5], [10, 11, 11])})
    s = strategie(t, "kauf", (0.1, 0.9), "eroeffnung", 0.0)
    assert abs(s["r"].iloc[0] - (11 / 10.5 - 1)) < 1e-12


def test_gleiche_anteile_nur_fuer_vorhandene():
    a = kurse([10] * 4, [11] * 4, [10] * 4, [10, 11, 11, 11])
    b = kurse([10] * 2, [11] * 2, [10] * 2, [10.5, 10.5], start="2020-01-03")
    t = tafel({"A": a, "B": b})
    s = strategie(t, "kauf", (0.1, 0.9), "schluss", 0.0)
    assert abs(s["r"].iloc[0] - 0.10) < 1e-12  # B gibt es am ersten Tag noch nicht: A hat das ganze Depot
    assert abs(halten(t).iloc[0] - 0.10) < 1e-12


def test_verkauf_dreht_vorzeichen():
    t = tafel({"A": kurse([10, 10], [11, 11], [10, 10], [11, 10])})
    s = strategie(t, "verkauf", (0.1, 0.9), "schluss", 0.0)
    assert abs(s["r"].iloc[0] - (1 - 10 / 11)) < 1e-12


def test_ganzer_ablauf(monkeypatch):
    import lab.studien.ibs as m
    g = np.random.default_rng(1)

    def falsch(ticker, *a, **k):
        n = 4000
        c = 50 * np.exp(np.cumsum(g.normal(0, 0.01, n)))
        o = c * np.exp(g.normal(0, 0.003, n))
        h, l = np.maximum(o, c) * (1 + np.abs(g.normal(0, 0.005, n))), np.minimum(o, c) * (1 - np.abs(g.normal(0, 0.005, n)))
        return kurse(o, h, l, c, start="2008-01-01")
    monkeypatch.setattr(m, "yahoo", falsch)
    aus = m.rechnen()
    assert aus["urteil"] in ("haelt", "teils", "kippt") and aus["kennzahlen"]["varianten"]["kauf_schluss_ohne_kosten_haupt"]["nach"]["tage"] > 1000
