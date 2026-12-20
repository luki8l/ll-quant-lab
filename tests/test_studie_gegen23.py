"""Gegenrechnung Nr. 23 mit erfundenen Kursen, ohne Netz."""
import io
import zipfile
from urllib.parse import unquote

import numpy as np
import pandas as pd
import pytest

from lab.studien import gegen23 as s

NULL = {"dateien": 0}


def zippen(zeilen: list[str], kopf: str = "") -> bytes:
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("x.csv", "\n".join(([kopf] if kopf else []) + zeilen) + "\n")
    return z.getvalue()


def stueck(name: str, zu: np.ndarray, ab: int = 0, dollar: float | np.ndarray = 2e6, schnitt=None, fund=None) -> dict:
    """Ein Perp wie aus lade_symbol. Ohne Angabe ist der Durchschnitt der Stunde gleich dem Schluss."""
    h = np.arange(ab, ab + len(zu))
    f = np.zeros(s.std(s.ENDE), np.float32)
    for t, r in (fund or {}).items():
        f[t] = r
    q = zu if schnitt is None else schnitt
    return {"s": name, "h": h, "zu": zu, "hoch": np.maximum(zu, q) * 1.01, "schnitt": q, "dollar": np.full(len(zu), dollar, float), "fund": f, "info": dict(NULL)}


def daten(*st: dict, zins: float = 0.0) -> s.Daten:
    T = s.std(s.ENDE)
    alle = [stueck("BTCUSDT", np.full(T, 100.0)), *st] if st[0]["s"] != "BTCUSDT" else list(st)
    return s.zusammenbauen(alle, np.full(T // 24, zins), len(alle))


def treppe(n: int, sprung: dict[int, float], p: float = 100.0) -> np.ndarray:
    f = np.ones(n)
    for t, r in sprung.items():
        f[t] = 1 + r
    return p * np.cumprod(f)


def test_auswahl_der_perps():
    spot = {"SHIB", "PEPE", "1000SATS", "LUNA", "EUR", "USDC", "1MBABYDOGE", "ICP", "BTC"}
    g = lambda x: s.grundcoin(x, spot)
    assert g("1000SHIBUSDT") == "SHIB" and g("1000SATSUSDT") == "1000SATS" and g("LUNA2USDT") == "LUNA" and g("1MBABYDOGEUSDT") == "1MBABYDOGE"
    assert g("ICPUSDTSETTLED") == "ICP" and g("ICPUSDT_SETTLED1") == "ICP"
    assert all(g(x) is None for x in ("EURUSDT", "USDCUSDT", "TSLAUSDT", "BTCUSDT_210326", "BTCBUSD", "BTCDOMUSDT"))


def test_zeitstempel_und_kopfzeile():
    ms = int(pd.Timestamp("2025-02-01 05:00").timestamp() * 1000)
    assert s.stunde(np.array([ms, ms + 7, ms * 1000])).tolist() == [s.std(pd.Timestamp("2025-02-01 05:00"))] * 3
    z = f"{ms},1,2,3,4,5,0,20,1,1,1,0"
    a, b = s.tabelle(zippen([z]), [0, 4, 7]), s.tabelle(zippen([z], "open_time,open,high,low,close,volume,close_time,quote_volume,count,a,b,c"), [0, 4, 7])
    assert a.tolist() == b.tolist() == [[ms, 4, 20]]
    assert len(s.tabelle(zippen([], "open_time,open"), [0, 1])) == 0


def test_zulassung_kennt_nur_den_vortag():
    n = 24 * 60
    u = np.full(n, 1e6)           # 24 Mio. am Tag
    u[: 24 * 20] = 1e5            # die ersten 20 Tage zu wenig
    zu = treppe(n, {24 * 10 + 5: -.2, 24 * 35 + 5: -.2, 24 * 36 + 5: -.2, 24 * 45: -.2})
    e = s.abstuerze(np.arange(n), zu, u, s.std(s.ENDE)).set_index("t")
    assert np.isnan(e.med[245]) and e.med7[245] == pytest.approx(24e5)
    # Tag 35: Fenster Tag 5 bis 34, 15 von 30 Tagen hoch, Median dazwischen. Tag 36: 16 Tage hoch.
    assert e.med[24 * 35 + 5] == pytest.approx((24e5 + 24e6) / 2) and e.med[24 * 36 + 5] == pytest.approx(24e6)
    u2 = u.copy()
    u2[24 * 45:] = 1e9            # Umsatz am Ereignistag selbst darf die Zulassung nicht ändern
    e2 = s.abstuerze(np.arange(n), zu, u2, s.std(s.ENDE)).set_index("t")
    assert e2.med[24 * 45] == e.med[24 * 45] and e2.faktor[24 * 45] == pytest.approx(1000) and e.faktor[24 * 45] == pytest.approx(1)


def test_datenloch_ist_kein_absturz():
    h = np.r_[np.arange(1000), np.arange(1010, 2000)]
    zu = np.r_[np.full(1000, 100.0), np.full(990, 10.0)]
    assert len(s.abstuerze(h, zu, np.full(len(h), 1e6), s.std(s.ENDE))) == 0


def test_gewinn_von_hand():
    n, t = 2000, 1500
    zu = treppe(n, {t: -.1, t + 2: .05, t + 5: .1})
    q = zu.copy()
    q[t + 1], q[t + 5] = 92.0, 101.2
    btc = stueck("BTCUSDT", treppe(s.std(s.ENDE), {t + 3: .02}), fund={t + 4: .002})
    # Funding in der Kaufstunde (Beginn der Stunde) zählt nicht, zu Beginn der Verkaufsstunde schon
    d = daten(btc, stueck("AUSDT", zu, schnitt=q, fund={t + 1: .5, t + 4: -.01, t + 5: .003, t + 6: .5}), zins=.0876)
    for h in (4,):
        k = s.auswaehlen(d, s.Variante(.1, False, h, False))
        assert k[["t", "c", "e", "x"]].values.tolist() == [[t, 1, t + 1, t + 5]]
    w = 101.2 / 92
    fund = (-.01 * zu[t + 3] + .003 * zu[t + 4]) / 92
    ohne = w - 1 - .0015 * (1 + w) - fund - .0876 * 4 / 8760
    assert s.gewinn(d, k, False)[0] == pytest.approx(ohne, abs=1e-6)
    assert s.gewinn(d, k, True)[0] == pytest.approx(ohne - .02 - .0006 * 2.02 + .002 * 1.02, abs=1e-6)
    assert s.gewinn(d, k, False, kosten=2)[0] == pytest.approx(ohne - .0015 * (1 + w), abs=1e-6)
    ph = d.hoch[t + 1, 1]
    assert s.gewinn(d, k, False, kaufpreis="hoch")[0] == pytest.approx(101.2 / ph - 1 - .0015 * (1 + 101.2 / ph) - fund * 92 / ph - .0876 * 4 / 8760, abs=1e-6)
    assert s.gewinn(d, k, False, kaufpreis="absturz")[0] == pytest.approx(101.2 / 90 - 1 - .0015 * (1 + 101.2 / 90) - fund * 92 / 90 - .0876 * 4 / 8760, abs=1e-6)


def test_toter_coin_zum_letzten_schluss():
    t = 1500
    d = daten(stueck("AUSDT", treppe(t + 10, {t: -.2, t + 5: -.5})))
    k = s.auswaehlen(d, s.Variante(.15, False, 24, False))
    assert s.gewinn(d, k, False)[0] == pytest.approx(.5 - 1 - .0015 * 1.5, abs=1e-6) and not d.lebt[1]


def test_sperre_und_haltezeit():
    t, n = 1500, 2500
    st = stueck("AUSDT", treppe(n, {t: -.1, t + 10: -.1, t + 23: -.1, t + 24: -.1, t + 48: -.1}))
    v = lambda h, x=.1: s.auswaehlen(daten(st), s.Variante(x, False, h, False)).t.tolist()
    assert v(4) == [t, t + 24, t + 48]
    assert v(24) == [t, t + 48]          # bei t+24 wird noch gehalten, verkauft wird in Stunde t+25
    assert v(72) == [t]


def test_umsatzfilter_und_gegenlesart():
    t, n = 1500, 2500
    u = np.full(n, 2e6)
    u[t + 5] = 2e7
    st = stueck("AUSDT", treppe(n, {t: -.1, t + 5: -.1}), dollar=u)
    v = s.Variante(.1, True, 4, False)
    assert s.auswaehlen(daten(st), v).t.tolist() == [t + 5]
    assert s.auswaehlen(daten(st), v, sperre_preis=True).t.tolist() == []


def test_plaetze_die_groessten_zuerst():
    t, n = 1500, 2500
    st = [stueck(f"C{i}USDT", treppe(n, {t: -.1 - i / 100, t + 4 + i % 2: -.1})) for i in range(6)]
    spaet = stueck("ZUSDT", treppe(n, {t + 4: -.1, t + 30: -.1}))
    d = daten(*st, spaet)
    k = s.auswaehlen(d, s.Variante(.1, False, 4, False), plaetze=3)
    assert [d.namen[c] for c in k.c] == ["C5USDT", "C4USDT", "C3USDT", "ZUSDT"] and k.t.tolist() == [t, t, t, t + 30]
    k = s.auswaehlen(d, s.Variante(.1, False, 4, False), plaetze=3, gleich_frei=True)  # Z kauft in Stunde t+5, in der die anderen verkaufen
    assert k.t.tolist() == [t, t, t, t + 4, t + 30]


def test_wochen_summieren_sich_zum_gewinn():
    so = s.std(pd.Timestamp("2024-05-05 20:00"))  # Sonntagabend
    ende = s.std(pd.Timestamp("2026-11-29 20:00"))  # Sonntag, danach der einzelne Montag
    n = s.std(s.ENDE)
    d = daten(stueck("AUSDT", treppe(n, {so: -.1, so + 2: .03, so + 10: .04, ende: -.1, ende + 8: .1, ende + 40: .05}), fund={so + 12: .001, ende + 20: .002}), zins=.04)
    k = s.auswaehlen(d, s.Variante(.1, False, 72, True))
    g = s.gewinn(d, k, True)
    y, G = s.wochengewinne(d, k, .05, g, btc=True), s.grenzen()
    assert len(k) == 2 and y.sum() == pytest.approx(.05 * g.sum(), abs=1e-12) and (y != 0).sum() == 5
    i = np.searchsorted(G, so)
    assert y[i] == pytest.approx(.05 * (.03 - .0015 - .0006 - .04 * 3 / 8760), abs=1e-7)
    assert str(s.START + pd.Timedelta(hours=int(G[(G >= s.std(s.PRUEF))][0]) + 1)) == "2023-01-09 00:00:00" and ((G >= s.std(s.PRUEF)) & (G < s.std(s.SCHLUSS))).sum() == 205


def test_alpha_und_t_wert():
    rng = np.random.default_rng(1)
    m = rng.normal(0, .05, 300)
    a, t, b = s.alpha(.01 + .5 * m, m)
    assert a == pytest.approx(.01) and b == pytest.approx(.5)
    ts = []
    for _ in range(400):                       # reiner Zufall mit schwankender Streuung: t-Wert streut um eins
        ts.append(s.alpha(rng.normal(0, 1, 300) * (1 + 20 * np.abs(m)), m)[1])
    assert .9 < np.std(ts) < 1.2 and abs(np.mean(ts)) < .15
    y = rng.normal(.1, 1, 50)                  # gegen die ausgeschriebene Formel
    x = np.c_[np.ones(50), m[:50]]
    u = y - x @ np.linalg.solve(x.T @ x, x.T @ y)
    S = sum((1 - abs(i - j) / 9) * u[i] * u[j] * np.outer(x[i], x[j]) for i in range(50) for j in range(50) if abs(i - j) <= 8)
    V = np.linalg.inv(x.T @ x) @ S @ np.linalg.inv(x.T @ x)
    assert s.alpha(y, m[:50])[1] == pytest.approx(np.linalg.solve(x.T @ x, x.T @ y)[0] / V[0, 0]**.5)


def test_bestes_hundertstel():
    assert s.ohne_beste(np.r_[np.full(99, -1.0), 1000]) == -1 and s.ohne_beste(np.r_[np.zeros(101), 5, 5]) == 0


def markt(rueckprall: float, n: int = 25, seed: int = 3) -> s.Daten:
    """Zufallsmarkt mit Abstürzen, nach denen der Kurs in 24 Stunden um einen Teil zurückkommt."""
    rng, T = np.random.default_rng(seed), s.std(s.ENDE)
    st = [stueck("BTCUSDT", 100 * np.exp(np.cumsum(rng.normal(0, .004, T))))]
    for i in range(n):
        r = rng.normal(0, .004, T)
        t = rng.choice(np.arange(800, T - 200), 60, replace=False)
        r[t] = -rng.uniform(.055, .2, 60)
        for q in t:
            r[q + 2:q + 26] += rueckprall * .1 / 24
        st.append(stueck(f"C{i}USDT", 100 * np.exp(np.cumsum(r - r.mean()))))
    return daten(*st)


def test_eingebauter_effekt_wird_gefunden_und_zufall_nicht():
    v, alle = s.suchen(markt(.5))
    assert s.urteil(alle[v.name])[0] == "haelt" and v.h == 24 and alle[v.name]["pruefung"]["mittel"] == pytest.approx(.047, abs=.01)
    v, alle = s.suchen(markt(0.0, seed=4))
    assert s.urteil(alle[v.name])[0] == "kippt"


def test_ganzer_lauf_mit_erfundenem_archiv(monkeypatch):
    """Listen in Seiten, Kopfzeilen, Löcher, toter Coin, Tagesdateien: alles über eine nachgebaute Adresse."""
    rng, T = np.random.default_rng(5), s.std(s.ENDE)
    ab = s.std(pd.Timestamp("2022-06-01"))
    kurse = {}
    for i, name in enumerate(["BTCUSDT", "ETHUSDT", "1000SHIBUSDT", "TOTUSDT", "AKTIEUSDT"]):
        r = rng.normal(0, .003, T)
        if i:
            r[rng.choice(np.arange(ab + 800, T - 100), 150, replace=False)] = -.07
        kurse[name] = 100 * np.exp(np.cumsum(r - r.mean()))
    tot = s.std(pd.Timestamp("2024-03-12 09:00"))
    loch = pd.Timestamp("2023-02-26"), pd.Timestamp("2023-03-01")
    ms = int(s.START.timestamp() * 1000)
    abrufe = []

    def zeilen(name, a, b):
        ende = tot if name == "TOTUSDT" else T
        return [f"{ms + h * s.STUNDE},1,{p * 1.01},{p * .99},{p},{3e6 / p},0,3e6,1,1,1,0" for h in range(max(a, ab), min(b, ende)) for p in [kurse[name][h]]]

    def seite(eintraege, ordner, url):
        marke = unquote(url.split("&marker=")[1]) if "&marker=" in url else ""
        e = sorted(x for x in eintraege if x > marke)
        teil = "".join(f"<CommonPrefixes><Prefix>{x}</Prefix></CommonPrefixes>" if ordner else f"<Contents><Key>{x}</Key></Contents>" for x in e[:40])
        naechste = f"<NextMarker>{e[39]}</NextMarker>" if len(e) > 40 and ordner else ""
        return f'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>{str(len(e) > 40).lower()}</IsTruncated>{naechste}{teil}</ListBucketResult>'.encode()

    monate = [str(m) for m in pd.period_range("2022-06", "2026-11", freq="M")]

    def netz(url):
        abrufe.append(url)
        if url.startswith(s.LISTE):
            p = unquote(url[len(s.LISTE):].split("&marker=")[0])
            if p == s.PERP:
                return seite([f"{p}{n}/" for n in [*kurse, "BTCUSDT_230331", "ETHBUSD", "EURUSDT"]] + [f"{p}ALT{i}BUSD/" for i in range(60)], True, url)
            if p == s.SPOT:
                return seite([f"{p}{n}/" for n in ("BTCUSDT", "ETHUSDT", "SHIBUSDT", "TOTUSDT", "EURUSDT", "ETHBTC")], True, url)
            name = p.split("/")[-3] if p.endswith("/1h/") else p.split("/")[-2]
            art = "1h" if p.endswith("/1h/") else "fundingRate"
            m = [x for x in monate if name != "TOTUSDT" or x <= "2024-03"]
            return seite([f"{p}{name}-{art}-{x}.zip{e}" for x in m for e in ("", ".CHECKSUM")], False, url)
        teile = url.rsplit("/", 1)[1][:-4].split("-")
        if "/daily/" in url:
            a = s.std(pd.Timestamp("-".join(teile[2:])))
            z = zeilen(teile[0], a, a + 24)
            return zippen(z) if z else None
        m = pd.Period("-".join(teile[2:]), "M")
        a, b = s.std(m.start_time), s.std((m + 1).start_time)
        if "fundingRate" in url:
            return zippen([f"{ms + h * s.STUNDE + 3},8,0.0001" for h in range(a, b, 8)], "calc_time,funding_interval_hours,last_funding_rate")
        z = [x for x in zeilen(teile[0], a, b) if not loch[0] <= s.START + pd.Timedelta(hours=int(s.stunde(np.array([float(x.split(",")[0])]))[0])) < loch[1]]
        return zippen(z, "open_time,open,high,low,close,volume,close_time,quote_volume,count,x,y,ignore" if m.year > 2023 else "")

    monkeypatch.setattr(s, "netz", netz)
    monkeypatch.setattr(s, "zins_je_tag", lambda: np.full(T // 24, .04))
    monkeypatch.setattr(s, "MIN_UMSATZ", 2e6)
    d = s.laden()
    assert sorted(d.namen) == ["1000SHIBUSDT", "BTCUSDT", "ETHUSDT", "TOTUSDT"]
    e = d.namen.index("ETHUSDT")
    assert np.allclose(d.zu[ab:, e], kurse["ETHUSDT"][ab:], rtol=1e-5) and np.isfinite(d.schnitt[ab:, e]).all()  # Loch und Dezember gefüllt
    assert d.lebt.sum() == 3 and d.info["tage_ergaenzt"] == 4 * 3 + 3 * 19 + 1 and d.info["tage_fehlen"] == 19
    assert not np.isfinite(d.schnitt[tot:, d.namen.index("TOTUSDT")]).any()
    out = s.auswerten(d)
    from lab.studien.werkzeug import rund
    import json

    assert out["urteil"] == "kippt" and len(out["bild"]["varianten"]) == 36 and len(json.dumps(rund(out))) < 60000
