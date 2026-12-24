"""Nr. 51 mit erfundenen Kursen."""
import json

import numpy as np
import pandas as pd

from lab.studien import geplatzt as g
from lab.studien.werkzeug import rund

KAL = pd.bdate_range("2014-01-01", "2020-12-31")
T = pd.Timestamp


def aktie(faktor: dict, bis: str = "2016-04-29", umsatz: dict | None = None) -> pd.DataFrame:
    i = KAL[(KAL >= "2015-01-01") & (KAL <= bis)]
    c, d = pd.Series(24.5, i), pd.Series(1e6, i)
    for t, f in faktor.items():
        c[c.index >= t] *= f
    for t, u in (umsatz or {}).items():
        d[T(t)] = u
    return pd.DataFrame({"close": c, "dollar": d})


def deals(*sym) -> pd.DataFrame:
    return pd.DataFrame([{"grund": "", "tag": T("2015-04-14"), "sym": s, "firma": s, "form": "DEFM14A", "preis": 25.0, "kauf": T("2015-04-15"), "ende": T("2016-04-13")} for s in sym])


IWM = pd.Series(100.0, KAL)
STURZ = {"2015-05-05": .7}
VIEL = {"2015-05-05": 2e7}


def test_ereignis_und_handel():
    k = {"PLOP": aktie(STURZ | {"2015-05-12": 1.1}, umsatz=VIEL), "OHNE": aktie(STURZ), "KURZ": aktie(STURZ | {"2015-05-06": 1.4}, umsatz=VIEL), "TOT": aktie({"2015-04-20": .7} | STURZ, umsatz=VIEL)}
    e = g.sammeln(deals(*k), k, KAL, IWM)
    assert list(e["sym"]) == ["PLOP"]  # ohne Umsatz, am nächsten Tag zurück, vorher schon tot: zählt nicht
    x = e.iloc[0]
    assert x["sturztag"] == T("2015-05-05") and np.isclose(x["sturz"], -.3) and np.isclose(x["faktor"], 20)
    d = g.handeln(e).iloc[0]
    assert np.isclose(d["rendite"], 1.1 * .9975 / 1.0025 - 1) and np.isclose(d["mehr"], d["rendite"])
    assert np.isclose(g.handeln(e, halten=3).iloc[0]["rendite"], .9975 / 1.0025 - 1)  # vor der Erholung
    m = pd.Series(np.linspace(100, 200, len(KAL)), KAL)
    d = g.handeln(g.sammeln(deals("PLOP"), k, KAL, m)).iloc[0]
    i = KAL.get_loc(T("2015-05-06"))
    assert np.isclose(d["iwm"], m.iloc[i + 20] / m.iloc[i] - 1)


def test_fremde_aktie_und_alter_vertrag_zaehlen_nicht():
    k = {"X": aktie(STURZ, umsatz=VIEL)}
    d = deals("X")
    assert len(g.sammeln(d, k, KAL, IWM)) == 1
    assert len(g.sammeln(d.assign(ende=T("2015-04-30")), k, KAL, IWM)) == 0 and len(g.sammeln(d.assign(preis=20.0), k, KAL, IWM)) == 0


def test_verschwunden_gegen_datenende():
    k = {"WEG": aktie(STURZ | {"2015-05-12": 1.1}, bis="2015-05-15", umsatz=VIEL)}
    assert np.isclose(g.handeln(g.sammeln(deals("WEG"), k, KAL, IWM)).iloc[0]["rendite"], 1.1 * .9975 / 1.0025 - 1)
    kal = KAL[KAL <= "2015-05-15"]
    assert len(g.handeln(g.sammeln(deals("WEG"), k, kal, IWM))) == 0


def test_kauf_erst_am_tag_danach():
    """Wer den Sturz selbst mitnimmt oder in die Zukunft schaut, fällt hier auf."""
    k = {"X": aktie(STURZ | {"2015-05-06": 1.2}, umsatz=VIEL)}
    e = g.sammeln(deals("X"), k, KAL, IWM)
    assert np.isclose(g.handeln(e).iloc[0]["rendite"], .9975 / 1.0025 - 1) and g.handeln(e, verzug=0).iloc[0]["rendite"] > .19


def test_gruppen_t_und_zufall():
    rng = np.random.default_rng(0)
    x, m = pd.Series(rng.normal(0, .2, 400)), pd.Series(np.repeat(np.arange(200), 2).astype(str))
    assert abs(g.gruppen_t(x, m)) < 2.5
    doppelt = pd.concat([x, x], ignore_index=True)
    a, b = g.gruppen_t(x, pd.Series(np.arange(400).astype(str))), g.gruppen_t(doppelt, pd.Series(np.r_[np.arange(400), np.arange(400)].astype(str)))
    assert np.isclose(a, b, rtol=.01)  # dieselben Trades zweimal machen den Beweis nicht stärker


def test_ganzer_lauf():
    rng = np.random.default_rng(2)
    k, h = {}, []
    for n in range(80):
        s, t = f"S{n}", KAL[int(rng.integers(30, 1300))]
        i = KAL[KAL.get_loc(t) - 25: KAL.get_loc(t) + 280]
        c = pd.Series(24.5 * np.exp(np.cumsum(rng.normal(0, .002, len(i)))), i)
        j = 25 + int(rng.integers(5, 200))
        c.iloc[j:] *= .7 * np.exp(np.cumsum(rng.normal(.002, .03, len(c) - j)))
        d = pd.Series(1e6, i)
        d.iloc[j] = 2e7
        k[s] = pd.DataFrame({"close": c, "dollar": d})
        h.append({"grund": "", "tag": KAL[KAL.get_loc(t) - 1], "sym": s, "firma": s, "form": "DEFM14A", "preis": 25.0, "kauf": t, "ende": KAL[-1]})
    h, iwm = pd.DataFrame(h), pd.Series(100 * np.exp(np.cumsum(rng.normal(0, .01, len(KAL)))), KAL)
    mach = lambda s: g.sammeln(h, k, KAL, iwm, s)
    a = g.auswerten(mach(.1), mach)
    assert a["alle"]["n"] > 70 and a["urteil"] in ("haelt", "teils", "kippt") and np.isclose(a["pfad"]["alle"]["aktie"][g.VOR - 1], 0) and a["pfad"]["alle"]["aktie"][g.VOR] < -.25
    json.dumps(rund(a))
