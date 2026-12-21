"""Nr. 37 Sektor-Zyklus mit erfundenen Renditen."""
import numpy as np
import pandas as pd

from lab.studien.sektorzyklus import ANZAHL, FENSTER, MARKT, gewichte, lauf, reihe, umschlag


def tafel(n=FENSTER + 80, k=8, seed=3, start="2020-01-01"):
    """k Anlagen mit festen Trends (Anlage 0 am stärksten) plus Rauschen, dazu ein Markt."""
    g = np.random.default_rng(seed)
    i = pd.bdate_range(start, periods=n)
    trend = np.linspace(0.002, -0.002, k)
    R = pd.DataFrame(trend + g.normal(0, 1e-4, (n, k)), index=i, columns=[f"A{j}" for j in range(k)])
    R[MARKT] = 0.0
    return R


def test_beine_sitzen_auf_den_richtigen_tagen():
    R = tafel()
    W = gewichte(R, "lv")
    m = R.index.to_period("M")
    enden = np.flatnonzero(m[:-1] != m[1:])
    i = next(e for e in enden if e >= FENSTER - 1)  # erste Rangliste mit 252 Tagen
    j = enden[list(enden).index(i) + 1]
    gew = [R.columns.get_loc(f"A{x}") for x in range(ANZAHL)]
    verl = [R.columns.get_loc(f"A{x}") for x in range(8 - ANZAHL, 8)]
    assert np.allclose(W["bein1"][i + 1, gew], 1 / 3) and np.allclose(W["bein1"][i + 1, verl], -1 / 3)
    for d in (2, 3):  # gedreht
        assert np.allclose(W["bein2"][i + d, gew], -1 / 3) and np.allclose(W["bein2"][i + d, verl], 1 / 3)
    assert np.abs(W["bein2"][i + 4]).sum() == 0 and np.abs(W["bein1"][i + 2]).sum() == 0
    tage3 = np.flatnonzero(np.abs(W["bein3"]).sum(axis=1) > 0)
    erste = tage3[tage3 > i]
    assert list(erste[:5]) == list(range(j - 9, j - 4))  # Einstieg beim Schluss D-10, Ausstieg beim Schluss D-5
    assert np.allclose(W["bein3"][j - 9, gew], 1 / 3)
    # vor der ersten Rangliste nichts
    assert np.abs(W["bein1"][: i + 1]).sum() == 0 and np.abs(W["bein3"][: i + 1]).sum() == 0


def test_gegen_markt_und_ungedreht():
    R = tafel()
    W = gewichte(R, "lm")
    im = R.columns.get_loc(MARKT)
    zeile = np.flatnonzero(np.abs(W["bein1"]).sum(axis=1) > 0)[0]
    assert W["bein1"][zeile, im] == -1.0 and abs(W["bein1"][zeile].sum()) < 1e-12
    g = gewichte(R, "lv", bein2_gedreht=False)["bein2"]
    assert np.allclose(g, -gewichte(R, "lv")["bein2"])


def test_rendite_und_kosten():
    R = tafel(n=FENSTER + 30)
    W = gewichte(R, "lv")
    z = W["bein1"] + W["bein2"] + W["bein3"]
    ohne, mit = reihe(R, z, 0.0), reihe(R, z, 0.001)
    assert abs((ohne - mit).sum() - 0.001 * umschlag(z).sum()) < 1e-12
    r = np.nan_to_num(R.to_numpy())
    assert abs(ohne.sum() - (z * r).sum()) < 1e-12


def test_zwoelf_einheiten_pro_monat():
    R = tafel(n=FENSTER + 120)
    W = gewichte(R, "lv")
    z = W["bein1"] + W["bein2"] + W["bein3"]
    u = umschlag(z)
    m = R.index.to_period("M")
    enden = np.flatnonzero(m[:-1] != m[1:])
    i, j, k = [e for e in enden if e >= FENSTER - 1][:3]
    # Von Bein 1 nach i bis zum Ausstieg aus Bein 3 vor j: 2 + 4 + 2 (Bein 1/2) + 2 + 2 (Bein 3)
    assert abs(u[i + 1: j - 3].sum() - 12) < 1e-9


def test_trend_bringt_geld():
    # Starke Anlagen bleiben stark: Bein 1 und 3 verdienen, das gedrehte Bein 2 verliert
    a = lauf(tafel(n=FENSTER + 400))
    assert a[("lv", "bein1", 0.0)].sum() > 0 and a[("lv", "bein3", 0.0)].sum() > 0 and a[("lv", "bein2", 0.0)].sum() < 0
    assert a[("lv", "bein2_gleich", 0.0)].sum() > 0


def test_ganzer_ablauf(monkeypatch):
    import lab.studien.sektorzyklus as m
    g = np.random.default_rng(7)
    tage = pd.bdate_range("1998-12-01", "2026-12-18")

    def yahoo(ticker, *a, **k):
        return pd.DataFrame({"Close": 50 * np.exp(np.cumsum(g.normal(0, 0.01, len(tage))))}, index=tage)

    ftage = pd.bdate_range("1926-07-01", "2026-10-30")

    def french(name):
        if "Industry" in name:
            cols = ["NoDur", "Durbl", "Manuf", "Enrgy", "Chems", "BusEq", "Telcm", "Utils", "Shops", "Hlth", "Money", "Other"]
            return {"Average Value Weighted Returns -- Daily": pd.DataFrame(g.normal(0.03, 1, (len(ftage), 12)), index=ftage, columns=cols),
                    "Average Equal Weighted Returns -- Daily": pd.DataFrame(0.0, index=ftage, columns=cols)}
        return {"Haupttabelle": pd.DataFrame({"Mkt-RF": g.normal(0.03, 1, len(ftage)), "RF": 0.01}, index=ftage)}

    monkeypatch.setattr(m, "yahoo", yahoo)
    monkeypatch.setattr(m, "french", french)
    out = m.rechnen()
    assert out["urteil"] in ("haelt", "teils", "kippt") and len(out["kriterien"]) == 2
    k = out["kennzahlen"]
    assert k["french_vor_etf"]["bis"] <= "1998-11-30" and k["french_vor_etf"]["von"].startswith("1927")
    assert k["etf_alles"]["von"].startswith("2000-01") and k["etf_alles"]["bis"] == "2026-12-18"
    assert 0.3 < k["etf_alles"]["lv_zusammen"]["dabei"] < 0.5
    assert set(k["korrelation_etf_french"]) == {"bein1", "bein2", "bein3", "zusammen"}
    assert "1920er" in out["bild"]["jahrzehnte_french"]
