"""Vorprüfung zu Studie 14, ohne Renditen: Listen, Firmen, Termine, Abdeckung bei Yahoo. Wird vor der Rechnung gelöscht."""
import re
from collections import Counter

import numpy as np

from . import zone as s


def rechnen() -> dict:
    (g, gi), (k, ki) = s.liste_gross(), s.liste_klein()
    r = next(x for x in s.wiki("", "wiki_klein_1.json") if x["revid"] == ki["revision"])
    offen = [z[:160] for z in re.split(r"\n\s*\|-", s.text(r)) if not s._tabelle(z)]
    sp = s.wiki("", "wiki_klein_2.json")[0]
    aus = {"listen": [gi, ki], "gross_ohne_cik": sum(v[1] is None for v in g.values()), "klein_ohne_cik": sum(v[1] is None for v in k.values()), "klein_in_gross": sorted(set(k) & set(g)), "ungelesen": offen, "spaeter": (sp["revid"], sp["timestamp"]),
           "spaeter_zeile": s.text(sp)[s.text(sp).find("{{NyseSymbol"):][:500]}
    d, info = s.laden()
    aus |= {"fehlend": {t: " | ".join(str(v.get(x)) for x in ("ticker", "art", "name", "sec_name", "cik", "grund")) for t, v in info["fehlend"].items()}, "tage": (str(d.tage[0].date()), str(d.tage[-1].date()), len(d.tage)), "test": d.n_test, "seite": Counter(info["seite"])}
    aus["aktien"] = {t: " | ".join(str(v.get(x)) for x in ("ticker", "art", "name", "sec_name", "von", "bis", "zeilen", "gestrichen", "laengste_luecke", "mantel", "termine")) + f" | {v['eroeffnung_wie_gestern_vor2010'] or 0:.2f} {v['eroeffnung_wie_gestern_ab2010'] or 0:.2f}"
                     for t, v in info["aktien"].items()}
    aus["termine_je_jahr"] = {int(j): float(np.round(d.quartal[d.tage.year == j][:, : d.n_test].sum(0).mean(), 2)) for j in np.unique(d.tage.year)}
    return aus
