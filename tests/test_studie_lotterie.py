"""Studie Lotterie mit erfundenen Zehnteln, ohne Netz."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import lotterie as l

MONATE = pd.period_range("1962-07", "2025-12", freq="M")
DOC = pd.DataFrame({"Acronym": ["MaxRet"], "Sign": [-1.0], "Return": [1.03], "T-Stat": [2.83]})


def datei(alt: float, neu: float, streuung: float = 0.0, seed: int = 0, gedreht: bool = False) -> pd.DataFrame:
    """Port 10 ist ruhig, Port 01 wild. alt und neu: Vorsprung von ruhig gegen wild in Prozent pro Monat."""
    g, n, out = np.random.default_rng(seed), len(MONATE), {}
    vorsprung = np.where(MONATE.year <= 2005, alt, neu)
    for i in range(1, 11):
        out[f"{i:02d}"] = 1 + vorsprung * (i - 1) / 9 + g.normal(0, streuung, n) if streuung else 1 + vorsprung * (i - 1) / 9
    out["LS"] = out["10"] - out["01"]
    tage = MONATE.to_timestamp(how="end").date
    return pd.concat([pd.DataFrame({"signalname": "MaxRet", "port": p, "date": tage, "ret": r, "signallag": np.nan if p == "LS" else (int(p) - 11) / 100 * (-1 if gedreht else 1), "Nlong": 50, "Nshort": 0}) for p, r in out.items()])


def test_von_hand_gerechnet():
    r, n = l.zehntel(datei(.9, .45), -1.0)
    assert r.loc["2012-01", 1] == pytest.approx(.0145) and r.loc["2012-01", 10] == pytest.approx(.01) and n == 50
    a = l.abstand(datei(.9, .45, 3).pipe(l.zehntel, -1.0)[0], l.VON, l.BIS)
    assert a["monate"] == 168 and a["pro_jahr"] == pytest.approx(12 * a["pro_monat"])


def test_effekt_wird_gefunden_und_zufall_nicht():
    e = l.auswerten(datei(1, 1, 2, 1), datei(1, 1, 2, 2), DOC)
    assert e["urteil"] == "haelt" and all(k["erfuellt"] for k in e["kriterien"])
    z, c = e["bild"]["zehntel"]["alle"], e["bild"]["kurve"]
    assert z[0] > z[9] and len(z) == 10 and c["start"] == "2011-12" and all(len(x) == 169 and x[0] == 100 for x in c["reihen"].values())
    assert c["reihen"]["ruhig"][-1] == pytest.approx(e["kennzahlen"]["aus_100_dollar"]["alle"]["ruhig"], abs=.06)
    leer = [l.auswerten(datei(1, 0, 3, 10 + 2 * s), datei(1, 0, 3, 11 + 2 * s), DOC)["urteil"] for s in range(20)]
    assert leer.count("kippt") >= 16 and "haelt" not in leer
    assert l.auswerten(datei(1, 1, 2, 1), datei(1, 0, 2, 4), DOC)["urteil"] == "teils"
    assert l.auswerten(datei(1, -1, 2, 1), datei(1, -1, 2, 2), DOC)["urteil"] == "kippt"  # falsche Richtung zählt nie als Beleg


def test_falsche_richtung_faellt_auf():
    with pytest.raises(RuntimeError, match="Vorzeichen"):
        l.auswerten(datei(-1, 1, 1), datei(-1, 1, 1), DOC)
    with pytest.raises(RuntimeError, match="Richtung"):
        l.zehntel(datei(1, 1, gedreht=True), -1.0)
    with pytest.raises(RuntimeError, match="Lücken"):
        l.zehntel(datei(1, 1)[lambda d: ~((d["port"] == "05") & (d["date"].astype(str).str[:7] == "2015-03"))], -1.0)
