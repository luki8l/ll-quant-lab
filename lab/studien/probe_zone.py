"""Vorprüfung zu Studie 14, ohne Renditen: Listen, Firmen, Termine, Abdeckung bei Yahoo. Wird vor der Rechnung gelöscht."""
import re
from collections import Counter

import numpy as np

from . import zone as s


def rechnen() -> dict:
    (g, gi), (k, ki) = s.liste_gross(), s.liste_klein()
    aus = {"listen": [gi, ki], "klein_ohne_cik": sum(v[1] is None for v in k.values()), "klein_ohne_name": sorted(t for t, v in k.items() if not v[0]), "klein_in_gross": sorted(set(k) & set(g)), "ohne": sorted((t, v[0]) for t, v in k.items() if not v[1])[:60], "beispiele": sorted(k.items())[::40]}
    d, info = s.laden()
    aus |= {"fehlend": {t: " | ".join(str(v.get(x)) for x in ("ticker", "art", "name", "sec_name", "cik", "grund")) for t, v in info["fehlend"].items()}, "tage": (str(d.tage[0].date()), str(d.tage[-1].date()), len(d.tage)), "test": d.n_test, "seite": Counter(info["seite"])}
    aus["aktien"] = {t: " | ".join(str(v.get(x)) for x in ("ticker", "art", "name", "sec_name", "von", "bis", "zeilen", "gestrichen", "laengste_luecke", "mantel", "termine")) + f" | {v['eroeffnung_wie_gestern_vor2010'] or 0:.2f} {v['eroeffnung_wie_gestern_ab2010'] or 0:.2f}"
                     for t, v in info["aktien"].items()}
    aus["termine_je_jahr"] = {int(j): float(np.round(d.quartal[d.tage.year == j][:, : d.n_test].sum(0).mean(), 2)) for j in np.unique(d.tage.year)}
    return aus
