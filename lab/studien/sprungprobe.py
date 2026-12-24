"""Hilfslauf: Gebühren der Signale aus den letzten Wochen. Keine Renditen."""
import pandas as pd

from lab import spruenge as s


def rechnen() -> dict:
    l, st = s.leihliste()
    print("Leihliste", len(l), st, flush=True)
    a = s.kleine()
    print("heute mit genug Umsatz", len(a), flush=True)
    k = s.kleine(3e5, "avgdailyvol3m")
    print("breite Liste", len(k), flush=True)
    d = s.tageskurse(sorted(k), "2026-10-01")
    print("mit Kursen", len(d), flush=True)
    z = []
    for q, x in d.items():
        m = s.merkmale(x)
        for t in m.index[s.signal(m)]:
            z.append((str(t.date()), q, round(m.at[t, "luecke"], 3), round(m.at[t, "umsatz"], 1), round(k[q] / 1e6), l["gebuehr"].get(q), l["frei"].get(q)))
    z = pd.DataFrame(z, columns=["tag", "sym", "luecke", "umsatz", "wert", "gebuehr", "frei"]).sort_values("tag")
    print(z.to_string(), flush=True)
    for n, y in (("alle", z), ("letzte 20 Handelstage", z[z["tag"] >= "2026-11-24"])):
        print(n, len(y), "in der Leihliste", int(y["gebuehr"].notna().sum()), "leihbar ab 1000 Stück", int((y["frei"] >= 1000).sum()), y["gebuehr"].describe(percentiles=[.25, .5, .75, .9]).round(1).to_dict(), flush=True)
    kl = l[l.index.isin(set(k))]
    print("alle kleinen", kl["gebuehr"].describe(percentiles=[.25, .5, .75, .9]).round(1).to_dict(), flush=True)
    return {"urteil": "teils"}
