"""Nr. 38 Korrelation mit erfundenen Renditen."""
import numpy as np
import pandas as pd

from lab.studien.korrelation import MARKT, alpha, anteil, auswerten, depot, mittlere_korrelation


def test_korrelation_von_hand():
    g = np.random.default_rng(1)
    i = pd.bdate_range("2020-01-01", periods=30)
    a = g.normal(size=30)
    R = pd.DataFrame({"A": a, "B": a * 2 + 1, "C": -a, MARKT: 0.0}, index=i)
    k = mittlere_korrelation(R, 20)
    assert k.iloc[:19].isna().all()
    assert abs(k.iloc[19] - (1 - 1 - 1) / 3) < 1e-9  # A-B 1, A-C -1, B-C -1
    b = g.normal(size=30)
    R2 = pd.DataFrame({"A": a, "B": b, MARKT: 0.0}, index=i)
    assert abs(mittlere_korrelation(R2, 20).iloc[-1] - np.corrcoef(a[-20:], b[-20:])[0, 1]) < 1e-9


def test_signal_gilt_am_naechsten_tag():
    i = pd.bdate_range("2020-01-01", periods=4)
    kurz, lang = pd.Series([0.5, 0.9, 0.5, 0.5], index=i), pd.Series([0.5] * 4, index=i)
    h = anteil(kurz, lang, (1.12, 1.5, 2.0))
    assert np.isnan(h.iloc[0]) and h.iloc[1] == 0 and abs(h.iloc[2] - 2 / 3) < 1e-12 and h.iloc[3] == 0


def test_depot_flach_und_kosten():
    i = pd.bdate_range("2020-01-01", periods=4)
    m = pd.Series([0.01, -0.02, 0.03, 0.01], index=i)
    h = pd.Series([0.0, 1.0, 0.5, 0.0], index=i)
    p = depot(m, h, 0.001)
    assert np.allclose(p.to_numpy(), [0.01, 0 - 0.001, 0.015 - 0.0005, 0.01 - 0.0005])


def test_weniger_markt_ist_kein_alpha():
    g = np.random.default_rng(2)
    m = pd.Series(g.normal(0.0005, 0.01, 3000), index=pd.bdate_range("2000-01-01", periods=3000))
    a = alpha(0.6 * m, m)
    assert abs(a["beta"] - 0.6) < 1e-9 and abs(a["alpha_jahr"]) < 1e-12


def daten(n=3000, effekt=0.0, seed=4):
    """Neun Sektoren aus Markt plus eigenem Rauschen. Manche Wochen laufen alle gleich; mit effekt fällt der Markt danach."""
    g = np.random.default_rng(seed)
    i = pd.bdate_range("1990-01-01", periods=n)
    gleich = np.zeros(n, bool)
    for s in g.choice(np.arange(100, n - 30), 40, replace=False):
        gleich[s: s + 10] = True
    m = g.normal(0.0004, 0.01, n)
    eigen = np.where(gleich[:, None], 0.1, 1.5) * g.normal(0, 0.01, (n, 9))
    nach = np.r_[False, gleich[:-1]]
    m = m - effekt * nach
    R = pd.DataFrame(m[:, None] + eigen, index=i, columns=[f"S{j}" for j in range(9)])
    R[MARKT] = m
    return R


def test_eingebauter_effekt_wird_gefunden():
    a = auswerten(daten(effekt=0.01))
    assert a["bereich_k0"]["alpha_jahr"] > 0 and a["bereich_k0"]["t"] > 2
    assert a["markt_nach_signal"]["mit_bp"] < a["markt_nach_signal"]["ohne_bp"]


def test_zufall_wird_nicht_gefunden():
    ts = [auswerten(daten(effekt=0.0, seed=s))["bereich_k0"]["t"] for s in range(5)]
    assert max(abs(t) for t in ts) < 3


def test_ganzer_ablauf(monkeypatch):
    import lab.studien.korrelation as k
    g = np.random.default_rng(7)
    tage = pd.bdate_range("1998-12-01", "2026-12-18")

    def yahoo(ticker, *a, **kw):
        return pd.DataFrame({"Close": 50 * np.exp(np.cumsum(g.normal(0, 0.01, len(tage))))}, index=tage)

    ftage = pd.bdate_range("1926-07-01", "2026-10-30")

    def french(name):
        if "Industry" in name:
            cols = ["NoDur", "Durbl", "Manuf", "Enrgy", "Chems", "BusEq", "Telcm", "Utils", "Shops", "Hlth", "Money", "Other"]
            x = g.normal(0.03, 1, (len(ftage), 1)) + g.normal(0, 1, (len(ftage), 12))
            return {"Average Value Weighted Returns -- Daily": pd.DataFrame(x, index=ftage, columns=cols)}
        return {"Haupttabelle": pd.DataFrame({"Mkt-RF": g.normal(0.03, 1, len(ftage)), "RF": 0.01}, index=ftage)}

    monkeypatch.setattr(k, "yahoo", yahoo)
    monkeypatch.setattr(k, "french", french)
    out = k.rechnen()
    assert out["urteil"] in ("haelt", "teils", "kippt") and len(out["kriterien"]) == 2
    kz = out["kennzahlen"]
    assert kz["french_vor_etf"]["bis"] <= "1998-11-30" and kz["french_vor_etf"]["von"].startswith("1926")
    assert kz["etf_alles"]["bis"] == "2026-12-18" and len(kz["etf_alles"]["je_x"]) == 26
    assert "_h" not in kz["etf_alles"] and kz["etf_nach_veroeffentlichung"]["von"] >= "2026-11-07"
