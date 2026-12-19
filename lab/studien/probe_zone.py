"""Vorprüfung zu Studie 14, ohne Renditen: Listen, Firmen, Termine, Abdeckung bei Yahoo. Wird vor der Rechnung gelöscht."""
from collections import Counter

import numpy as np

from . import zone as s


def rechnen() -> dict:
    aus = {"klein_vor": len(s.wiki(s.LISTEN["klein"], "wiki_klein_vor.json", rvstart=s.STICHTAG + "T00:00:00Z", rvdir="older", rvlimit="1"))}
    r = s.wiki(s.LISTEN["klein"], "wiki_klein_nach.json", rvstart=s.STICHTAG + "T00:00:00Z", rvdir="newer", rvlimit="20")
    aus["staende"] = [(x["revid"], x["timestamp"], len(x["slots"]["main"].get("content", "")), len(s.mitglieder(x["slots"]["main"].get("content", "")))) for x in r]
    t = max((x["slots"]["main"].get("content", "") for x in r), key=len)
    aus["tabelle"] = t[t.find("{|"):][:1500]
    for k in ("gross", "klein"):
        try:
            m, i = s.liste(k)
            aus[k] = i | {"ohne_cik": sum(v[1] is None for v in m.values()), "beispiele": list(m.items())[::60]}
        except RuntimeError as e:
            aus[k] = str(e)
    if isinstance(aus["klein"], str):
        return aus
    d, info = s.laden()
    aus |= {"listen": info["listen"], "fehlend": info["fehlend"], "tage": (str(d.tage[0].date()), str(d.tage[-1].date()), len(d.tage)), "test": d.n_test, "seite": Counter(info["seite"])}
    aus["aktien"] = {t: " | ".join(str(v.get(k)) for k in ("ticker", "art", "name", "sec_name", "von", "bis", "zeilen", "gestrichen", "laengste_luecke", "mantel", "termine")) + f" | {v['eroeffnung_wie_gestern_vor2010'] or 0:.2f} {v['eroeffnung_wie_gestern_ab2010'] or 0:.2f}"
                     for t, v in info["aktien"].items()}
    aus["termine_je_jahr"] = {int(j): float(np.round(d.quartal[d.tage.year == j][:, : d.n_test].sum(0).mean(), 2)) for j in np.unique(d.tage.year)}
    return aus
