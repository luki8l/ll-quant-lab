"""Gegenprüfung Nr. 35 Komplexität mit erfundenen Daten."""
import numpy as np
import pandas as pd

from lab.studien import gegenkomplex as g


def datei(n: int = 900, seed: int = 1, start: int = 1900) -> bytes:
    """Erfundene Goyal-Tabelle wie aus Google: alles in Anführungszeichen, Tausenderkommas, leere Zellen am Anfang."""
    z = np.random.default_rng(seed)
    idx = pd.period_range(f"{start}-01", periods=n, freq="M")
    r = z.normal(.006, .045, n)
    index = 1000 * np.exp(np.cumsum(r))
    d = pd.DataFrame({
        "yyyymm": [f"{p.year * 100 + p.month:,}" for p in idx],
        "Index": [f"{v:,.2f}" for v in index], "D12": index * .04, "E12": index * .07, "b/m": .6 + .1 * np.sin(np.arange(n) / 50),
        "tbl": .03 + .01 * np.sin(np.arange(n) / 40), "AAA": .05 + .002 * np.cos(np.arange(n) / 30), "BAA": .065 + .004 * np.cos(np.arange(n) / 30),
        "lty": .045 + .01 * np.sin(np.arange(n) / 70), "ntis": .02 * np.sin(np.arange(n) / 25), "Rfree": .0025 + z.normal(0, .0002, n),
        "infl": z.normal(.002, .004, n), "ltr": z.normal(.004, .02, n), "corpr": z.normal(.005, .02, n), "svar": z.gamma(2, .001, n), "CRSP_SPvw": r,
    })
    for c in ["D12", "E12", "b/m", "tbl", "AAA", "BAA", "lty", "ntis", "Rfree", "infl", "ltr", "corpr", "svar", "CRSP_SPvw"]:
        d[c] = [f"{v:,.6f}" for v in d[c]]
    d.loc[:5, "ntis"] = ""
    d.loc[:2, "corpr"] = "NaN"
    return ("\n".join([",".join(f'"{c}"' for c in d.columns)] + [",".join(f'"{v}"' for v in row) for row in d.itertuples(index=False)])).encode()


def test_lesen_und_praediktoren_von_hand():
    d, h = g.lesen(datei(120))
    assert h == [] and str(d.index[0]) == "1900-01" and str(d.index[-1]) == "1909-12" and len(d) == 120
    assert d["Index"].iloc[0] > 1000 and d["ntis"].isna().sum() == 6 and d["corpr"].isna().sum() == 3
    x, r = g.praediktoren(d)
    i = 50
    assert abs(r.iloc[i] - (d["CRSP_SPvw"].iloc[i] - d["Rfree"].iloc[i])) < 1e-12 and x["rvor"].iloc[i] == r.iloc[i]
    assert x["infl"].iloc[i] == d["infl"].iloc[i - 1]
    assert abs(x["dy"].iloc[i] - np.log(d["D12"].iloc[i] / d["Index"].iloc[i - 1])) < 1e-12
    assert abs(x["dp"].iloc[i] - np.log(d["D12"].iloc[i] / d["Index"].iloc[i])) < 1e-12
    assert abs(x["de"].iloc[i] - np.log(.04 / .07)) < 1e-4
    assert abs(x["tms"].iloc[i] - (d["lty"].iloc[i] - d["tbl"].iloc[i])) < 1e-12
    assert abs(x["dfr"].iloc[i] - (d["corpr"].iloc[i] - d["ltr"].iloc[i])) < 1e-12
    assert abs(x["dfy"].iloc[i] - (d["BAA"].iloc[i] - d["AAA"].iloc[i])) < 1e-12
    assert list(x.columns) == g.NAMEN and len(g.NAMEN) == 15


def test_skalierung_und_ziel():
    x = pd.DataFrame({"a": np.arange(1.0, 61.0)})
    s = g.skalieren(x)["a"]
    assert s.iloc[:35].isna().all() and abs(s.iloc[35] - 36 / np.std(np.arange(1, 37), ddof=1)) < 1e-12
    r = pd.Series([.02] * 12 + [.04, -.02])
    z = g.standardisiert(r)
    assert z.iloc[:12].isna().all() and abs(z.iloc[12] - 2) < 1e-12
    assert abs(z.iloc[13] - (-.02 / np.sqrt((11 * .02 ** 2 + .04 ** 2) / 12))) < 1e-12


def test_dual_gleich_primal():
    z = np.random.default_rng(3)
    f, y = z.normal(size=(30, 40)), z.normal(size=30)
    st = np.array([12, 20, 28])
    K, k = g.gram(f, st)
    for lam in (1e-3, 1.0, 1e3):
        dual = g.ridge(K, k, np.stack([y[t - 11:t + 1] for t in st]), lam)
        for j, t in enumerate(st):
            sd = f[t - 12:t].std(0)
            S, s = f[t - 12:t] / sd, f[t] / sd
            beta = np.linalg.solve(S.T @ S + lam * np.eye(40), S.T @ y[t - 11:t + 1])
            assert abs(s @ beta - dual[j]) < 1e-8 * max(1, abs(dual[j]))


def test_momentum_gewichte():
    n = 50
    gg = np.column_stack([np.where(np.arange(n) % 2, 1.0, -1.0)] * 15)  # Varianz 1 in jedem Fenster
    y = np.zeros(n)
    y[30] = 1.0
    m = g.momentum(gg, y, np.array([30, 35, 41, 42]))
    assert abs(m[0] - 12 / 78) < 1e-12 and abs(m[1] - 7 / 78) < 1e-12 and abs(m[2] - 1 / 78) < 1e-12 and m[3] == 0
    m2 = g.momentum(2 * gg, y, np.array([30]))  # doppelt so unruhige Prädiktoren: Wette ein Viertel
    assert abs(m2[0] - m[0] / 4) < 1e-12


def test_kein_blick_in_die_zukunft():
    z = np.random.default_rng(4)
    gg, y = z.normal(size=(80, 15)), z.normal(size=80)
    st = g.stellen(gg, [y])
    a = g.kmz(gg, {"y": y}, st, {"l": 12.0}, richtungen=30, ziehungen=2)["y", "l"]
    t = 50
    g2, y2 = gg.copy(), y.copy()
    g2[t + 1:], y2[t + 1:] = z.normal(5, 3, g2[t + 1:].shape), -5.0
    b = g.kmz(g2, {"y": y2}, st, {"l": 12.0}, richtungen=30, ziehungen=2)["y", "l"]
    j = int(np.where(st == t)[0][0])
    assert np.allclose(a[:j + 1], b[:j + 1]) and not np.allclose(a[j + 1:], b[j + 1:])
    assert st[0] == 12 and st[-1] == 78


def test_newey_west_von_hand():
    z = np.random.default_rng(5)
    y = z.normal(.1, 1, 500)
    b, t, e = g.nw(y, np.zeros((500, 0)), lags=0)
    assert abs(b[0] - y.mean()) < 1e-12 and abs(t[0] - y.mean() / (y.std() / np.sqrt(500))) < 1e-9
    ts = [g.nw(np.random.default_rng(i).normal(0, 1, 400), np.random.default_rng(i + 1000).normal(0, 1, 400))[1][0] for i in range(300)]
    assert .85 < np.std(ts) < 1.2


def test_alpha_eingebaut_und_momentum_erklaert():
    z = np.random.default_rng(6)
    y, m = z.normal(.1, 1, 1000), z.normal(0, 1, 1000)
    s = .3 * y + .1 + .25 * m + z.normal(0, .5, 1000)
    b1, t1, _ = g.nw(s, y)
    b2, t2, _ = g.nw(s, np.column_stack([y, m]))
    assert t1[0] > 2 and t2[0] > 2 and abs(b2[2] - .25) < .05
    s2 = .3 * y + .5 * m + z.normal(0, .3, 1000) + .05
    assert g.nw(s2, np.column_stack([y, m]))[1][0] > 2
    s3 = .3 * y + m * (1 + z.normal(0, .1, 1000))
    assert abs(g.nw(s3, np.column_stack([y, m]))[1][0]) < 2.5


def test_kmz_findet_eingebautes_momentum():
    """Renditen mit langsam wanderndem Mittel, Prädiktoren ohne Information, aber träge: KMZ wird zu Momentum."""
    z = np.random.default_rng(7)
    n = 1200
    mu = np.zeros(n)
    for i in range(1, n):
        mu[i] = .97 * mu[i - 1] + z.normal(0, .25 * np.sqrt(1 - .97 ** 2))
    y = mu + z.normal(0, 1, n)
    gg = np.cumsum(z.normal(0, .05, (n, 15)), 0)
    st = g.stellen(gg, [y])
    p = g.kmz(gg, {"y": y}, st, {"l": 12e3}, richtungen=150, ziehungen=3)["y", "l"]
    mom = g.momentum(gg, y, st)
    b = g.block(p, mom, y[st + 1])
    assert b["alpha_t_markt"] > 2 and b["korr_mom"] > .5 and b["alpha_t_markt_mom"] < b["alpha_t_markt"]


def test_reiner_zufall_wird_nicht_gefunden():
    z = np.random.default_rng(8)
    n = 900
    y, gg = z.normal(0, 1, n), z.normal(0, 1, (n, 15))
    st = g.stellen(gg, [y])
    p = g.kmz(gg, {"y": y}, st, {"l": 12e3}, richtungen=150, ziehungen=3)["y", "l"]
    b = g.block(p, g.momentum(gg, y, st), y[st + 1])
    assert abs(b["alpha_t_markt"]) < 2 and abs(b["alpha_t_markt_mom"]) < 2


def test_urteil():
    assert g.urteil(1.9, 3) == "kippt" and g.urteil(2.0, 1.99) == "teils" and g.urteil(2.5, 2.0) == "haelt"


def test_rechnen_ganz_mit_erfundener_datei(monkeypatch):
    monkeypatch.setattr(g, "holen", lambda *a, **k: datei(900, start=1900))
    e = g.rechnen(richtungen=20, ziehungen=2)
    assert e["urteil"] in ("haelt", "teils", "kippt") and len(e["kriterien"]) == 2
    k = e["kennzahlen"]
    # erster Monat mit allen Prädiktoren: corpr ab Zeile 3, infl verschoben ab Zeile 1, ntis ab Zeile 6 -> 1900-07
    assert k["datei"]["erster_mit_allen_praediktoren"] == "1900-07"
    # 36 Monate für die Skalierung ab 1900-07 -> erstes G 1903-06, dazu 12 Trainingsmonate -> Signal 1904-06, Rendite 1904-07
    assert e["von"] == "1904-07" and e["bis"] == "1974-12"
    assert set(k["haupt"]) == {"ganz", "1930-2020", "1930-1974"} and k["haupt"]["ganz"]["monate"] == k["test"]["monate"]
    assert all(v == 0 for v in k["pruef"]["fehlend_im_test"].values())


def test_diagnose_wie_lab_und_ab_1926():
    # Mit vollständigen Prädiktoren ab Zeile 0 ist "ab 1926" dasselbe wie die Hauptzeile; wie_lab zieht dieselben Zahlen anders geordnet
    z = np.random.default_rng(9)
    gg, y = z.normal(size=(60, 3)), z.normal(size=60)
    st = g.stellen(gg, [y])
    a = g.kmz(gg, {"y": y}, st, {"l": 12.0}, richtungen=10, ziehungen=1, wie_lab=True)["y", "l"]
    W = np.random.default_rng(g.SEED).standard_normal((10, 3))
    A = g.GAMMA * gg @ W.T
    K, k = g.gram(np.hstack([np.sin(A), np.cos(A)]), st)
    assert np.allclose(a, g.ridge(K, k, np.stack([y[t - 11:t + 1] for t in st]), 12.0))
