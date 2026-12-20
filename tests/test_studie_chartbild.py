"""Studie 18, offline: Bilder von Hand geprüft, Depot nachgerechnet, kein Blick in die Zukunft. Das Netz wird nur geprüft, wenn torch da ist."""
import numpy as np
import pandas as pd
import pytest

from lab import chartbild as cb, zone as z
from lab.studien import chartbild as s


def ein_bild(o, h, l, c, m, v):
    return cb.bilder(*(np.array([x], float) for x in (o, h, l, c, m, v)))[0]


def test_bild_von_hand():
    b = ein_bild([0, 12, 12, 12, 24], [24, 12, 12, 12, 24], [0, 12, 12, 12, 24], [24, 12, 12, 12, 24], [99] * 5, [6, 3, 0, 0, 1])
    assert b.shape == (32, 15) and set(np.unique(b)) == {0, 1}
    assert b[:25, 1].all() and b[24, 0] and b[:24, 0].sum() == 0 and b[0, 2] and b[1:25, 2].sum() == 0  # Tag 1: Spanne über alles, Eröffnung unten, Schluss oben
    assert b[:25, 3:6].sum() == 3 and b[12, 3:6].all()  # Tag 2: ein Strich in der Mitte
    assert b[25].sum() == 0 and b[26:, 1].sum() == 6 and b[26:, 4].sum() == 3 and b[29:, 4].all() and b[26:, 7].sum() == 0 and b[26:, 13].sum() == 1


def test_schnitt_als_linie():
    b = ein_bild([0] * 5, [24] + [0] * 4, [0] * 5, [0] * 5, [0, 3, 6, 9, 12], [0] * 5)
    assert [int(np.flatnonzero(b[:24, k])[-1]) if b[:24, k].any() else 24 for k in range(4, 14)] == [21, 20, 19, 18, 17, 16, 15, 14, 13, 12]
    assert ein_bild([0] * 5, [24] + [0] * 4, [0] * 5, [0] * 5, [-9] * 5, [0] * 5)[:24, 2:].sum() == 0  # außerhalb: nicht gemalt


def test_bild_kennt_keine_hoehe_und_keine_masseinheit():
    rng = np.random.default_rng(1)
    c = 50 + rng.standard_normal((20, 5)).cumsum(1)
    o, h, l, m, v = c + .2, c + 1, c - 1, c + .1, rng.random((20, 5))
    assert (cb.bilder(o, h, l, c, m, v) == cb.bilder(*(x * 7 for x in (o, h, l, c, m)), v * 1e6)).all()


def welt(T=900, N=60, umkehr=0.0, seed=3):
    rng = np.random.default_rng(seed)
    tage = z.kommende_tage(pd.Timestamp("2016-01-04"), T)
    tafeln = {}
    for i in range(N):
        r = rng.standard_normal(T) * .02
        for t in range(5, T):
            r[t] -= umkehr * r[t - 5:t].sum() / 5
        c = np.exp(4 + r.cumsum())
        o = c * np.exp(rng.standard_normal(T) * .005)
        tafeln[f"A{i}"] = pd.DataFrame({"Open": o, "High": np.maximum(o, c) * 1.004, "Low": np.minimum(o, c) * .996, "Close": c, "Volume": rng.random(T) * 1e6}, index=tage)
    return tage, tafeln, {t: "gross" if i % 2 else "klein" for i, t in enumerate(tafeln)}


def test_faelle_von_hand():
    tage, tafeln, seite = welt(T=400, N=3)
    tafeln["A2"] = tafeln["A2"].iloc[:330]  # Handel endet mitten im Zeitraum
    f, bild, zahl = s.faelle(tage, tafeln, seite)
    assert len(f) == len(bild) == len(zahl) and zahl.shape[1] == 30
    x = f[(f.aktie == 1)].iloc[60]
    c = tafeln["A1"].Close
    e, n = tage.get_loc(x.tag), tage.get_loc(x.naechster)
    assert x.tag.weekday() in (3, 4) and 3 <= n - e <= 5
    assert x.rendite == pytest.approx(c.iloc[n] / c.iloc[e] - 1) and x.spaeter == pytest.approx(c.iloc[n + 1] / c.iloc[e + 1] - 1)
    assert x.monat == pytest.approx(-(c.iloc[e] / c.iloc[e - 21] - 1)) and x.momentum == pytest.approx(c.iloc[e - 21] / c.iloc[e - 252] - 1)
    assert x.woche == pytest.approx(-(c.iloc[e] / c[f[(f.aktie == 1)].iloc[59].tag] - 1))
    letzte = f[f.aktie == 2].iloc[-1]
    assert letzte.tag < tage[330] and letzte.rendite == pytest.approx(tafeln["A2"].Close.iloc[-1] / tafeln["A2"].Close[letzte.tag] - 1)


def test_kein_blick_in_die_zukunft():
    tage, tafeln, seite = welt(T=400, N=3)
    f, bild, _ = s.faelle(tage, tafeln, seite)
    neu = {t: d.copy() for t, d in tafeln.items()}
    for d in neu.values():
        d.iloc[350:] = d.iloc[350:] * 3
    g, bild2, _ = s.faelle(tage, neu, seite)
    vor = (f.tag < tage[350]).to_numpy()
    assert (bild[vor] == bild2[vor]).all() and f.loc[vor, ["woche", "monat", "momentum"]].equals(g.loc[vor, ["woche", "monat", "momentum"]])


def test_falsche_tageskurse():
    c = np.array([100, 101, 16, 16, 107, 107, 55, 42, 67, 70, 147, 72, 72, 600, 73, 10, 10, 10, 10, 72.0])
    assert np.flatnonzero(s.falsche_tage(c)).tolist() == [2, 3, 13]  # zwei Tage falsch, ein Tag falsch. Echte Sprünge und lange Abstürze bleiben


def test_letzte_woche_hat_noch_keinen_tag_danach():
    tage, tafeln, seite = welt(T=400, N=3)
    f, _, _ = s.faelle(tage, tafeln, seite)
    assert f.danach[f.naechster < tage[-1]].all() and not f.danach[f.naechster == tage[-1]].any()


def test_zehntel_und_umschlag_von_hand():
    f = pd.DataFrame({"w": np.repeat([0, 1], 50), "aktie": np.tile(np.arange(50), 2), "rendite": np.tile(np.arange(50) / 1000, 2)})
    d = s.zehntel(f, np.tile(np.arange(50.0), 2))
    assert d.oben.iloc[0] == pytest.approx(.047) and d.unten.iloc[0] == pytest.approx(.002)
    assert d.umschlag.iloc[0] == pytest.approx(2) and d.umschlag.iloc[1] < .02  # dieselben Aktien: nur die Verschiebung durch Kurse
    e = s.zehntel(f, np.r_[np.arange(50.0), -np.arange(50.0)])
    assert e.umschlag.iloc[1] == pytest.approx(4)


def test_urteil():
    assert [s.urteilen(*x) for x in ((1, 1, 1), (1, 1, 0), (1, 0, 1), (1, 0, 0), (0, 1, 1))] == ["haelt", "teils", "teils", "teils", "kippt"]


def test_gerade_findet_eine_gerade():
    rng = np.random.default_rng(2)
    x = rng.standard_normal((20000, 30))
    y = x[:, 3] * .3 + rng.standard_normal(20000) > 0
    p = s.gerade(x[:15000], y[:15000], x[15000:])
    assert np.corrcoef(p, x[15000:, 3])[0, 1] > .95 and s.flaeche(p, y[15000:]) > .55


def test_netz_hat_die_gewichte_aus_dem_paper():
    pytest.importorskip("torch")
    assert sum(p.numel() for p in cb.netz(1).parameters()) == 155_138


def test_netz_lernt_umkehr_und_passt_in_den_browser():
    torch = pytest.importorskip("torch")
    import base64
    tage, tafeln, seite = welt(T=1200, N=60, umkehr=.6)
    f, bild, _ = s.faelle(tage, tafeln, seite)
    y = f.rendite.to_numpy() > 0
    tr, te = (f.w < 170).to_numpy(), (f.w >= 180).to_numpy()
    n, info = cb.trainieren(bild[tr], y[tr], bild[te][:1500], y[te][:1500], 1, lernrate=3e-4, runde=6400, hoechstens=3, leise=True)
    p = cb.vorhersagen(n, bild[te], info["mitte"], info["streuung"])
    assert s.flaeche(p, y[te]) > .55
    v = s.verpacken(n, info)  # acht Bit, Batch-Norm eingerechnet: fast dieselbe Antwort
    auf = lambda g: torch.from_numpy(np.frombuffer(base64.b64decode(g["daten"]), np.int8).reshape(g["form"]).astype(np.float32) * np.float32(g["skala"]))
    x = ((torch.from_numpy(bild[te][:400]).float() - v["mitte"]) / v["streuung"])[:, None]
    for t in v["filter"]:
        x = torch.nn.functional.max_pool2d(torch.nn.functional.leaky_relu(torch.nn.functional.conv2d(x, auf(t["gewicht"]), torch.tensor(t["versatz"]), padding=(2, 1)), .01), (2, 1))
    q = torch.sigmoid(x.flatten(1) @ auf(v["ende"]["gewicht"]) + v["ende"]["versatz"]).numpy()
    assert np.abs(q - p[:400]).max() < .03


def test_auswerten_laeuft_durch(tmp_path):
    pytest.importorskip("torch")
    tage, tafeln, seite = welt(T=1300, N=120, umkehr=.5)
    a = s.auswerten(*s.faelle(tage, tafeln, seite), netze=2, ablage=tmp_path, lernrate=3e-4, runde=3200, hoechstens=2, leise=True)
    b = s.auswerten(*s.faelle(tage, tafeln, seite), netze=2, ablage=tmp_path, lernrate=3e-4, runde=3200, hoechstens=2, leise=True)  # zweites Mal aus der Ablage
    assert len(list(tmp_path.glob("*.pt"))) == 2 and a["bild"]["signale"] == b["bild"]["signale"]
    assert a["kennzahlen"]["wochen"] > 80 and set(a["bild"]["signale"]) == {"ki", "gerade", "momentum", "monat", "woche"} and len(a["bild"]["spiel"]) == 60
    assert a["bild"]["signale"]["woche"]["sharpe"] > 1 and a["urteil"] in ("haelt", "teils", "kippt")
