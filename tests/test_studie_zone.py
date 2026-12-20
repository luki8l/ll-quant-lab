"""Studie 14, offline: Rechenkern von Hand nachgerechnet, kein Blick in die Zukunft, erfundene Welten."""
import numpy as np
import pandas as pd
import pytest

from lab import zone as z


def welt(seed: int, T: int = 2600, N: int = 40, test: int = 36, wechsel: float = 1.0, sprung: float = 3.0, schritte: int = 26) -> z.Daten:
    """Erfundene Kurse. wechsel = 0: immer gleiche Schwankung. sprung: Quartalstag in normalen Tagesschwankungen."""
    from scipy.signal import lfilter
    rng = np.random.default_rng(seed)

    def ar(n, halb, sd):
        p = .5 ** (1 / halb)
        return lfilter([1], [1, -p], rng.standard_normal((T, n)) * sd * np.sqrt(1 - p * p), axis=0)
    log = ar(1, 8, .3) + ar(1, 120, .35) + ar(N, 6, .25) + ar(N, 180, .35)
    s = np.exp(rng.uniform(np.log(.18), np.log(.9), N)) / 252**.5 * np.exp(wechsel * log)
    b = rng.uniform(.15, .5, N)
    e = rng.standard_t(5, (T, N + 1)) * (3 / 5) ** .5 if wechsel else rng.standard_normal((T, N + 1))
    tag = s * .85 * (np.sqrt(b) * e[:, :1] + np.sqrt(1 - b) * e[:, 1:])
    q = np.zeros((T, N), bool)
    for i in range(N):
        q[rng.integers(0, 63)::63, i] = True
    nacht = s * .52 * rng.standard_normal((T, N)) + s * sprung * rng.standard_normal((T, N)) * q
    w = rng.standard_normal((schritte, T, N)) / schritte**.5
    anteil = np.arange(1, schritte + 1)[:, None, None] / schritte
    pfad = .85 * s * (w.cumsum(0) - anteil * w.sum(0)) + tag * anteil
    lc = np.cumsum(nacht + tag, 0) + 4
    lo = lc - tag
    c, o = np.exp(lc), np.exp(lo)
    return z.Daten(z.kommende_tage(pd.Timestamp("2004-12-31"), T), [f"A{i}" for i in range(N)], test, o, np.exp(lo + np.maximum(pfad.max(0), 0)) * (1 + 1e-12), np.exp(lo + np.minimum(pfad.min(0), 0)) * (1 - 1e-12), c, c.copy(), q)


@pytest.fixture(scope="module")
def d():
    return welt(1)


@pytest.fixture(scope="module")
def e(d):
    return z.rechnen(d, eigene=(21,))


def test_varianz_von_hand():
    o, h, l, c = (np.array([[a], [b]]) for a, b in ((100, 102), (101, 105), (99, 101), (100, 104)))
    v, r = z.rohvarianz(*(x.astype(float) for x in (o, h, l, c)))
    assert np.isnan(v[0, 0]) and r[1, 0] == pytest.approx(np.log(1.04))
    assert v[1, 0] == pytest.approx(np.log(1.02) ** 2 + .5 * np.log(105 / 101) ** 2 - .38629436 * np.log(104 / 102) ** 2)


def test_unmoegliche_kerzen():
    ok = z.saeubern(*np.array([[10, 10, 10, 0, np.nan], [11, 9.9, 11, 11, 11], [9, 9, 10.2, 0, 9], [10.5, 10, 10.5, 10, 10]], float))
    assert ok.tolist() == [True, False, False, False, False]


def test_luecke_zaehlt_als_ein_tag():
    c = np.array([[100.0], [np.nan], [110.0]])
    v, r = z.rohvarianz(c, c, c, c)
    assert np.isnan(v[1, 0]) and r[2, 0] == pytest.approx(np.log(1.1)) and v[2, 0] == pytest.approx(np.log(1.1) ** 2)


def test_korrektur_und_quartalstag(d, e):
    i, t = 3, 900
    v, r = z.rohvarianz(d.o, d.h, d.l, d.c)
    frei = ~d.quartal[1:t + 1, i]
    k = (r[1:t + 1, i][frei] ** 2).sum() / v[1:t + 1, i][frei].sum()
    assert not d.quartal[t, i] and e.v[t, i] == pytest.approx(v[t, i] * k)
    q = np.flatnonzero(d.quartal[:t + 1, i])
    q = q[q >= 6]
    assert e.v[q[-1], i] == pytest.approx(e.v[q[-1] - 5:q[-1], i].mean())
    eigen = [min(r[a, i] ** 2 / e.v[a - 5:a, i].mean(), 50) for a in q]
    alle = [min(r[a, j] ** 2 / e.v[a - 5:a, j].mean(), 50) for j in range(d.n_test) for a in np.flatnonzero(d.quartal[:t + 1, j]) if a >= 6]
    assert e.faktor[t, i] == pytest.approx((sum(eigen) + 8 * np.mean(alle)) / (len(eigen) + 8))
    assert e.lr[t, i] == pytest.approx(e.v[1:t + 1, i].mean())


def test_glattes_mittel_hat_den_schwerpunkt():
    x = np.zeros((4000, 1))
    x[0] = 1
    g = np.array([(1 / 26) * (25 / 26) ** k for k in range(4000)])
    assert (g * np.arange(4000)).sum() == pytest.approx(25, abs=.01)
    y = np.random.default_rng(0).random((4000, 1))
    assert z.glatt(y, 25)[-1, 0] == pytest.approx((g * y[::-1, 0]).sum(), rel=1e-9)


def test_quartalstermin_aus_dem_vorjahr():
    tage = pd.bdate_range("2023-01-02", periods=400)
    q = np.zeros((400, 1), bool)
    q[20] = True
    w = z.erwartete_termine(q, tage, tage)
    mitte = tage.get_loc(tage[20] + pd.Timedelta(days=364))
    assert np.flatnonzero(w[:, 0]).tolist() == list(range(mitte - 3, mitte + 4)) and w.sum() == pytest.approx(1)


def test_reaktionstag():
    k = pd.DatetimeIndex(["2024-03-27", "2024-03-28", "2024-04-01", "2024-04-02"])  # Karfreitag fehlt
    f = lambda s: str(k[z.reaktionstag(pd.Timestamp(s, tz="America/New_York"), k)].date())
    assert f("2024-03-27 07:00") == "2024-03-27" and f("2024-03-27 16:00") == "2024-03-27" and f("2024-03-27 16:05") == "2024-03-28"
    assert f("2024-03-28 16:30") == "2024-04-01" and f("2024-03-30 12:00") == "2024-04-01"
    assert z.reaktionstag(pd.Timestamp("2024-04-02 17:00", tz="America/New_York"), k) == 4


def test_kalender():
    k = z.kommende_tage(pd.Timestamp("2026-12-18"), 70).strftime("%Y-%m-%d")
    assert k[0] == "2026-12-21" and not set(k) & {"2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26"} and {"2026-12-24", "2026-12-31", "2027-03-25"} <= set(k)
    t = pd.DatetimeIndex(["2024-03-27", "2024-03-28", "2024-04-01", "2024-04-05"])
    assert z.wochenschluesse(t, "2024-03-29").tolist() == [1, 3]


def test_formel_ist_kleinste_quadrate(d, e):
    """Die laufend mitgezählten Summen ergeben dieselbe Regression wie ein frischer Fit mit beendeten Fenstern."""
    n, t0 = 21, 2 * z.MINDEST + 63 + 40 * z.NEU
    X, Y = [], []
    for t in range(t0 - n + 1):
        for i in range(d.n_test):
            ziel = np.log(e.v[t + 1:t + n + 1, i].mean() / e.lr[t, i])
            if np.isfinite(e.x[t, i]).all():
                X.append([1, *e.x[t, i]])
                Y.append(ziel)
    b = np.linalg.lstsq(np.array(X), np.array(Y), rcond=None)[0]
    for t in (t0, t0 + z.NEU - 1):
        assert e.prognose[n][t, 5] == pytest.approx(b @ [1, *e.x[t, 5]], rel=1e-6)
    eins = [k for k in range(len(X)) if k % d.n_test == 5]
    b = np.linalg.lstsq(np.array(X)[eins], np.array(Y)[eins], rcond=None)[0]
    assert e.eigene[n][t0, 5] == pytest.approx(b @ [1, *e.x[t0, 5]], rel=1e-5)


def test_gruppen_gleich_gross(d, e):
    g = e.gruppe[21][2000, :d.n_test]
    assert np.bincount(g).tolist() == [12, 12, 12]
    s = e.s[21][2000, :d.n_test]
    assert s[g == 0].max() < s[g == 1].min() and s[g == 1].max() < s[g == 2].min()


def test_quantile_von_hand(d, e):
    n, t = 21, 2300
    for j in range(3):
        fehler = []
        for tag in range(0, t - n + 1):
            s_heute = e.s[n][tag, :d.n_test]
            if np.isfinite(s_heute).all():
                fehler += [np.log(d.kurs[tag + n, i] / d.kurs[tag, i]) / s_heute[i] for i in np.argsort(s_heute)[12 * j:12 * (j + 1)]]
        assert z.quantile(e, n, t)[j] == pytest.approx(np.quantile(fehler, [.1, .9]))


def test_kein_blick_in_die_zukunft(d, e):
    """Alles nach dem Stichtag verfälschen, auch Termine: Zonen, Vergleiche und Prognosen bis dahin bleiben gleich."""
    t = 2001
    rng = np.random.default_rng(9)
    f = z.Daten(d.tage, d.namen, d.n_test, *(x.copy() for x in (d.o, d.h, d.l, d.c, d.kurs)), d.quartal.copy())
    lauf = np.exp(np.cumsum(rng.normal(.01, .1, (len(d.tage) - t - 1, d.c.shape[1])), 0))
    for x in (f.o, f.h, f.l, f.c, f.kurs):
        x[t + 1:] *= lauf
    f.h[t + 1:] *= 1.2
    f.quartal[t + 1:] = rng.random(f.quartal[t + 1:].shape) < .05
    g = z.rechnen(f, eigene=(21,))
    for n in z.HORIZONTE:
        for tag in (1300, 1990, t):
            for a, b in ((z.zone(e, n, tag), z.zone(g, n, tag)), (z.eigene_historie(e, n, tag), z.eigene_historie(g, n, tag)), ((z.taschenrechner(e, n, tag),), (z.taschenrechner(g, n, tag),))):
                assert np.array_equal(np.array(a), np.array(b), equal_nan=True) and np.isfinite(a[0]).all()
    assert np.array_equal(e.eigene[21][:t + 1], g.eigene[21][:t + 1], equal_nan=True)
    assert not np.allclose(z.zone(e, 5, t + 30)[0], z.zone(g, 5, t + 30)[0])


def test_mitlaeufer_aendern_nichts(d, e):
    f = z.Daten(d.tage, d.namen, d.n_test, *(x.copy() for x in (d.o, d.h, d.l, d.c, d.kurs)), d.quartal.copy())
    k = np.exp(np.cumsum(np.random.default_rng(3).normal(0, .2, (len(d.tage), d.c.shape[1] - d.n_test)), 0))
    for x in (f.o, f.h, f.l, f.c, f.kurs):
        x[:, d.n_test:] *= k
    g = z.rechnen(f, eigene=(21,))
    for n in z.HORIZONTE:
        a, b = z.zone(e, n, 2400), z.zone(g, n, 2400)
        assert np.array_equal(a[0][:d.n_test], b[0][:d.n_test]) and np.array_equal(a[1][:d.n_test], b[1][:d.n_test])


def test_heute_wie_im_test(d, e):
    """Die Zone am letzten Tag ist dieselbe, die der Test später an diesem Tag sieht."""
    t = 2200
    g = z.rechnen(z.Daten(d.tage[:t + 1], d.namen, d.n_test, *(x[:t + 1] for x in (d.o, d.h, d.l, d.c, d.kurs)), d.quartal[:t + 1]))
    for n in z.HORIZONTE:
        assert np.allclose(z.zone(e, n, t), z.zone(g, n, t), rtol=1e-12)


def test_taschenrechner_und_winkler(e):
    r = np.diff(e.lp[2000 - 63:2001, 4])
    assert len(r) == 63 and z.taschenrechner(e, 5, 2000)[4] == pytest.approx(1.2816 * r.std(ddof=1) * 5**.5)
    u, o = z.eigene_historie(e, 63, 2000)
    punkte = e.lp[[2000 - 63 * k for k in range(20)], 4]
    assert [u[4], o[4]] == pytest.approx(np.quantile(punkte[:-1] - punkte[1:], [.1, .9]).tolist())
    assert z.winkler(np.array([.0, .2, -.15]), np.full(3, -.1), np.full(3, .1)).tolist() == pytest.approx([.2, 1.2, .7])
    assert z.qlike(np.array([1.0, 2.0]), np.array([1.0, 1.0])).tolist() == pytest.approx([0, 1 - np.log(2)])


# --- Daten und Urteil ---------------------------------------------------------------------------------------------------

from lab.studien import zone as s  # noqa: E402


def test_mitgliederliste_und_namen(monkeypatch):
    text = """x {| class
|-
| Closing || 11,967.03
|}
{| class="wikitable sortable"
|-
! [[Ticker symbol]] !! Security
|-
|\t{{NyseSymbol|MMM}}\t||\t[[3M|3M Company]]\t||\t[https://www.sec.gov/cgi-bin/browse-edgar?CIK=MMM&action=getcompany reports]\t||\tIndustrials || || 0000066740 || 1902
|-
| {{NasdaqSymbol|BRK.B}}
| Foo Inc
|-
| {NyseSymbol |ADC}} || Agree Realty Corp || [https://www.sec.gov/cgi-bin/browse-edgar?CIK=0000917251&action=getcompany view]
|-
| {{NasdaqSymbol|ACHC}} || [[Acadia Healthcare]] || Health Care || Health Care Facilities ||  [https://www.sec.gov/cgi-bin/browse-edgar?CIK=ACHC&action=getcompany view]
|-
|{{NyseSymbol|AVA}}
|-
|{{NyseSymbol|ATU}} || || || || [https://www.sec.gov/cgi-bin/browse-edgar?CIK=ATU&action=getcompany view]
|-
|[[Atlas Air|Atlas Air Worldwide Holdings]]
| {{NasdaqSymbol|AAWW}}
|Industrials
|Air Freight & Logistics
|[https://www.sec.gov/cgi-bin/browse-edgar?CIK=AAWW&action=getcompany view]
|0001135185
|}"""
    assert s.mitglieder(text) == {"MMM": ("3M Company", 66740), "BRK.B": ("Foo Inc", None), "ADC": ("Agree Realty Corp", 917251), "ACHC": ("Acadia Healthcare", None), "AVA": ("", None), "ATU": ("", None),
                                  "AAWW": ("Atlas Air Worldwide Holdings", 1135185)}
    assert s.gleich("Walt Disney Co.", "Walt Disney Co") and s.gleich("BB&T", "BB&T CORP") and not s.gleich("BB&T", "Beacon Financial Corp") and not s.gleich("First Horizon", "First Solar")
    akten = {1: {"name": "ALT CORP", "tickers": ["NEU-PA", "NEU"], "formerNames": []}, 2: {"name": "WEG INC", "tickers": [], "formerNames": []}, 3: {"name": "ANDERE CO", "tickers": ["WEG"], "formerNames": []}, 4: {"name": "DACH INC", "tickers": [], "formerNames": []}}
    monkeypatch.setattr(s, "akte", lambda c: akten[c])
    boerse = {"NEU": {"cik_str": 1, "title": "Alt Corp"}, "WEG": {"cik_str": 3, "title": "Andere Co"}, "DCH": {"cik_str": 5, "title": "Dach Inc."}}
    assert s.firma("ALT", "Alt", 1, boerse) | {} == {"ticker": "NEU", "cik": [1], "art": "umbenannt", "name": "Alt", "sec_name": "ALT CORP"}
    assert s.firma("WEG", "Weg Inc", 2, boerse)["art"].startswith("Ticker gehört") and s.firma("WEG", "Weg Inc", None, boerse)["art"].startswith("Ticker gehört")
    assert s.firma("WEG", "Andere", None, boerse)["cik"] == [3] and s.firma("DCH", "Dach", 4, boerse)["cik"] == [4, 5]


def test_ziehung_ist_fest_und_ohne_unsere():
    g, k = {f"G{i}": 0 for i in range(500)} | {"AAPL": 0}, {f"K{i}": 0 for i in range(600)} | {"POWI": 0}
    a = s.ziehen(g, k)
    assert a == s.ziehen(dict(reversed(g.items())), k) and len(set(a)) == 120 and [x for x, _ in a].count("gross") == 60 and not {t for _, t in a} & set(s.ZWANZIG)


def test_urteil():
    gut = {n: {"zone": 1.0, "taschenrechner": 1.1, "historie": 1.2} for n in z.HORIZONTE}
    t = {5: .8, 21: .8, 63: .8}
    assert s.urteilen(t, .99, gut) == "haelt" and s.urteilen(t, .94, gut) == "teils" and s.urteilen(t | {63: .74}, 1, gut) == "teils" and s.urteilen(t | {21: .765}, 1, gut) == "kippt"
    assert s.urteilen(t, 1, gut | {5: {"zone": 1.15, "taschenrechner": 1.1, "historie": 1.2}}) == "teils" and s.urteilen(t, 1, gut | {21: {"zone": 1.15, "taschenrechner": 1.1, "historie": 1.2}}) == "kippt"
    assert [s.urteilen_paper({"gemeinsam": .3, "je_aktie": a, "tage63": b}) for a, b in ((.4, .4), (.2, .4), (.2, .2))] == ["haelt", "teils", "kippt"]


@pytest.mark.parametrize("wechsel,sprung", [(1.0, 3.0), (0.0, 0.0)])
def test_ganze_studie_mit_erfundenen_kursen(wechsel, sprung):
    """Eingebaute Schwankungswechsel und Quartalssprünge werden gefunden, bei immer gleicher Schwankung bleibt kaum Vorsprung."""
    r = s.auswerten(welt(5, T=4600, N=46, test=40, wechsel=wechsel, sprung=sprung, schritte=13), ["gross"] * 20 + ["klein"] * 20 + ["zwanzig"] * 6)
    t, v = r["bild"]["treffer"], {n: 1 - x["zone"] / x["taschenrechner"] for n, x in r["bild"]["winkler"].items()}
    assert all(abs(t[n]["zone"] + t[n]["unten"] + t[n]["oben"] - 1) < 1e-9 for n in t) and .77 < t["5"]["zone"] < .83
    q = r["bild"]["quartal"]
    if wechsel:
        assert v["5"] > .04 and v["21"] > .02 and q["mit"]["zone"] > q["mit"]["taschenrechner"] + .05
    else:
        assert -.01 < v["5"] < .02 and abs(q["mit"]["zone"] - q["ohne"]["zone"]) < .03 and r["kennzahlen"]["paper"]["r2_bis_2014"]["gemeinsam"] < .1
    live = r["live"]["aktien"]["A45"]
    assert live["zone"]["21"][0] < 0 < live["zone"]["21"][1] and live["gruppe"] in ("ruhig", "mittel", "wild")


def test_messen_ohne_zukunft():
    """Trefferquote und Winkler-Score einer Woche von Hand."""
    d = welt(7, T=3700, N=20, test=18, schritte=13)
    e = z.rechnen(d, (5,))
    m = s.messen(e, 5)
    i, a = 12, 4
    t = m["t"][i]
    u, o = z.zone(e, 5, t)
    x = np.log(d.kurs[t + 5, a] / d.kurs[t, a])
    assert d.tage[t].dayofweek == 4 and m["zone_treffer"][i, a] == (u[a] <= x <= o[a])
    assert m["zone_winkler"][i, a] == pytest.approx((o[a] - u[a] + 10 * max(0, u[a] - x, x - o[a])) / (e.lr[t, a] * 5) ** .5)
    assert m["t"][-1] + 5 < len(d.tage)
