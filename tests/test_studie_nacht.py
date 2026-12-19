"""Studie 3 mit erfundenen Kursen."""
import numpy as np
import pandas as pd
import pytest

from lab.studien import nacht as n
from lab.studien import werkzeug as w


def kurse(nacht: np.ndarray, tag: np.ndarray, start: str = "1993-01-29") -> pd.DataFrame:
    """Eröffnung und Schluss aus vorgegebenen Nacht- und Tagrenditen, davor ein Tag zum Kurs 100."""
    c = 100 * np.cumprod(np.r_[1, (1 + nacht) * (1 + tag)])
    o = np.r_[100, c[:-1] * (1 + nacht)]
    return pd.DataFrame({"Open": o, "High": np.maximum(o, c), "Low": np.minimum(o, c), "Close": c}, pd.bdate_range(start, periods=len(c), name="Date"))


def test_von_hand():
    d = kurse(np.array([.10, -.05]), np.array([-.10, .20]))
    x = n.teile(d)
    assert np.allclose(x["nacht"], [.10, -.05]) and np.allclose(x["tag"], [-.10, .20]) and np.allclose(x["halten"], [-.01, .14])
    y = n.nach_kosten(x, 10)
    assert np.isclose(y["nacht"].iloc[0], 1.1 * .999**2 - 1) and np.isclose(y["halten"].iloc[0], .99 * .999 - 1) and np.isclose(y["halten"].iloc[1], .14)
    d.iloc[1, 0] = 0  # keine Eröffnung: der Tag fällt weg
    assert len(n.teile(d)) == 1


def test_urteil_und_bootstrap():
    assert [n.urteil(a, b) for a, b in ((True, True), (True, False), (False, True), (False, False))] == ["haelt", "teils", "kippt", "kippt"]
    rng = np.random.default_rng(1)
    assert n.wahrscheinlich(rng.normal(.002, .01, 1100), zuege=2000)["p"] > .99
    p = [n.wahrscheinlich(rng.normal(0, .01, 1100), zuege=400)["p"] for _ in range(60)]
    assert .35 < np.mean(p) < .65 and np.std(p) > .2  # reiner Zufall: überall zwischen 0 und 1


@pytest.mark.parametrize("nachts, tags, soll", [(.0012, -.0006, "haelt"), (-.0006, .0012, "kippt"), (.0004, .0003, "teils")])
def test_ganzer_lauf(monkeypatch, nachts, tags, soll):
    rng, tage = np.random.default_rng(3), 8800
    z = rng.normal(0, 1, (2, tage))
    z = (z - z.mean(axis=1, keepdims=True)) * .006
    d = kurse(nachts + z[0], tags + z[1])
    for a, b in ((0, 7700), (7700, None)):  # Mittel in beiden Zeiträumen genau treffen
        d_ = n.teile(d).iloc[a:b]
        z[0, a:b] += nachts - d_["nacht"].mean()
        z[1, a:b] += tags - d_["tag"].mean()
    d = kurse(nachts + z[0], tags + z[1])
    zins = pd.DataFrame({"Close": 2.0}, d.index)
    monkeypatch.setattr(w, "yahoo", lambda t, b=True: zins)
    monkeypatch.setattr(n, "yahoo", lambda t, b=True: d)
    e = n.rechnen()
    assert e["urteil"] == soll and e["von"] == "2022-07-01" and len(e["bild"]["aktien"]) == 20 and e["bild"]["aktien"]["GEV"]["von"] == "2024-04-03"
    k = e["bild"]["kurve"]["reihen"]
    assert e["bild"]["kurve"]["start"] == "1993-01" and k["nacht"][0] == 100 and abs(k["nacht"][20] * k["tag"][20] / 100 - k["halten"][20]) < .5
    assert (e["bild"]["bootstrap"]["p"] > .5) == (nachts > tags)
