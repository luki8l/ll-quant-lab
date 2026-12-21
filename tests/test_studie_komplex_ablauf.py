"""Nr. 35: der ganze Ablauf mit einer erfundenen Monatsdatei, klein gerechnet."""
import numpy as np

import lab.studien.komplex as k


def test_ganzer_ablauf(monkeypatch):
    g = np.random.default_rng(11)
    n = 160
    zeilen = ["yyyymm,Index,D12,E12,b/m,tbl,AAA,BAA,lty,ntis,Rfree,infl,ltr,corpr,svar,csp,CRSP_SPvw,CRSP_SPvwx"]
    preis = 100.0
    for i in range(n):
        j, m = 1926 + i // 12, i % 12 + 1
        r = g.normal(0.008, 0.05)
        preis *= 1 + r
        w = [preis, 3 + g.normal(0, .1), 6 + g.normal(0, .2), .6 + g.normal(0, .02), .03 + g.normal(0, .002), .04 + g.normal(0, .001), .05 + g.normal(0, .002), .045 + g.normal(0, .002),
             g.normal(0, .01), .002, g.normal(0, .003), g.normal(0, .02), g.normal(0, .02), abs(g.normal(.002, .001)), "", r + .002, r]
        zeilen.append(f"{j}{m:02d}," + ",".join(str(x) for x in w))
    monkeypatch.setattr(k, "holen", lambda *a, **kw: "\n".join(zeilen).encode())
    monkeypatch.setattr(k, "P", 60)
    monkeypatch.setattr(k, "ZIEHUNGEN", 2)
    monkeypatch.setattr(k, "ABSCHNITTE", {"frueh": (192601, 193512), "spaet": (193601, 999912)})
    aus = k.rechnen()
    assert aus["urteil"] in ("haelt", "teils", "kippt") and aus["kennzahlen"]["haupt"]["alles"]["monate"] > 80
    assert len(aus["bild"]["gewichte"]["z1e3"]) == k.T and aus["kennzahlen"]["kontrolle"]["alles"] is not None
