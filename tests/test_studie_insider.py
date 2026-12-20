import numpy as np
import pandas as pd
import pytest

from lab.studien import insider as I


def geschaefte(zeilen):
    g = pd.DataFrame(zeilen, columns=["acc", "cik", "tag", "kauf", "wert", "symbol"])
    g["tag"] = pd.to_datetime(g["tag"])
    g["gemeldet"] = g["tag"] + pd.Timedelta(days=2)
    g["sk"] = range(len(g))
    return g.drop(columns="cik"), g[["acc", "cik"]].drop_duplicates()


def test_einteilung_routine_und_gezielt():
    z = []
    for j in (2013, 2014, 2015):
        z.append((f"r{j}", "R", f"{j}-03-10", False, 1e5, "AAA"))  # jedes Jahr im März
        z.append((f"g{j}", "G", f"{j}-{2 + j - 2013:02d}-10", True, 1e5, "BBB"))  # jedes Jahr, aber anderer Monat
    z.append(("n2015", "N", "2015-05-01", True, 1e5, "CCC"))  # zu kurze Geschichte
    g, ow = geschaefte(z)
    a = I.einteilen(g, ow).set_index(["cik", "j"])["art"]
    assert a[("R", 2016)] == "routine" and a[("G", 2016)] == "gezielt" and ("N", 2016) not in a.index and ("R", 2015) not in a.index


def test_meldung_routine_schlaegt_gezielt():
    g, ow = geschaefte([("x", "A", "2016-05-02", True, 2e5, "AAA")])
    ow = pd.concat([ow, pd.DataFrame({"acc": ["x"], "cik": ["B"]})])
    art = pd.DataFrame({"cik": ["A", "B"], "j": [2016, 2016], "art": ["gezielt", "routine"]})
    assert I.meldungen(g, ow, art).loc["x", "art"] == "routine"
    art.loc[1, "art"] = "gezielt"
    m = I.meldungen(g, ow, art)
    assert m.loc["x", "art"] == "gezielt" and m.loc["x", "kauf"] == 2e5 and m.loc["x", "verkauf"] == 0


def test_gruppen_netto_und_filter():
    t = pd.bdate_range("2016-01-01", "2016-03-31")
    close = pd.DataFrame({"AAA": 10.0, "BBB": 10.0, "CCC": 3.0}, t)
    cap = pd.DataFrame({"AAA": 1e9, "BBB": 1e9, "CCC": 1e9}, t)
    m = pd.DataFrame({"symbol": ["AAA", "AAA", "BBB", "CCC"], "gemeldet": pd.to_datetime(["2016-02-03", "2016-02-10", "2016-02-11", "2016-02-12"]), "kauf": [1e5, 0, 0, 1e5], "verkauf": [0, 5e4, 9e4, 0], "art": "gezielt"})
    gr = I.gruppen(m, I.monatsenden(t), close, cap)
    kauf, verk = gr[pd.Timestamp("2016-02-29")]
    assert list(kauf.index) == ["AAA"] and list(verk.index) == ["BBB"]


def welt(effekt, seed=0):
    rng = np.random.default_rng(seed)
    t = pd.bdate_range("2016-01-01", "2026-08-31")
    n = 200
    namen = [f"S{i}" for i in range(n)]
    enden = I.monatsenden(t)
    r = pd.DataFrame(rng.normal(.0003, .015, (len(t), n)), t, namen)
    grp = {}
    for a, b in zip(enden[:-1], enden[1:]):
        k = rng.choice(n, 40, replace=False)
        kauf, verk = pd.Series(1e9, [namen[i] for i in k[:20]]), pd.Series(1e9, [namen[i] for i in k[20:]])
        tage = (r.index > a) & (r.index <= b)
        r.loc[tage, kauf.index] += effekt * .001
        r.loc[tage, verk.index] -= effekt * .001
        grp[a] = (kauf, verk)
    return r, grp


def fak():
    i = pd.period_range("2015-01", "2026-12", freq="M")
    return pd.DataFrame(np.random.default_rng(4).normal(0, .03, (len(i), 7)), i, ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF", "Mom"])


def test_vorteil_gefunden_zufall_nicht():
    assert I.auswerten(*welt(1.0), fak())["urteil"] == "haelt"
    assert I.auswerten(*welt(0.0, 5), fak())["urteil"] == "kippt"


def test_wenig_aktien_heisst_cash():
    t = pd.bdate_range("2016-01-01", "2016-04-30")
    e = I.monatsenden(t)
    r = pd.DataFrame({"A": .01, "B": -.01}, t)
    grp = {x: (pd.Series(1e9, ["A"]), pd.Series(1e9, ["B"])) for x in e}
    assert (I.depot(r, grp)["netto"] == 0).all()
