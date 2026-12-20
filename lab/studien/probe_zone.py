"""Datenkontrolle nach dem ersten Lauf: Sprünge, die am nächsten Tag zurückkommen, und große Sprünge der zwanzig in den letzten drei Monaten. Wird gelöscht."""
import numpy as np

from .. import zone as z
from . import zone as s


def rechnen() -> dict:
    d, _ = s.laden()
    v, r = z.rohvarianz(d.o, d.h, d.l, d.c)
    n, aus = r.shape[1], {"hin_und_zurueck": [], "zuletzt": []}
    for i in range(n):
        x = np.nan_to_num(r[:, i])
        for t in np.flatnonzero((np.abs(x[:-1]) > .12) & (np.abs(x[:-1] + x[1:]) < .3 * np.abs(x[:-1]))):
            aus["hin_und_zurueck"].append(f"{d.namen[i]} {d.tage[t].date()} {x[t]:+.3f} {x[t + 1]:+.3f} Spanne {np.log(d.h[t, i] / d.l[t, i]):.3f} {np.log(d.h[t + 1, i] / d.l[t + 1, i]):.3f} Nacht {np.log(d.o[t, i] / d.c[t - 1, i]):+.3f} {np.log(d.o[t + 1, i] / d.c[t, i]):+.3f} Termin {d.quartal[t, i]}")
        if i >= d.n_test:
            for t in range(len(d.tage) - 63, len(d.tage)):
                if abs(x[t]) > .1:
                    aus["zuletzt"].append(f"{d.namen[i]} {d.tage[t].date()} {x[t]:+.3f} Nacht {np.log(d.o[t, i] / d.c[t - 1, i]):+.3f} Spanne {np.log(d.h[t, i] / d.l[t, i]):.3f} Termin {d.quartal[t, i]}")
    roh = np.abs(np.diff(np.log(d.kurs), axis=0) - np.diff(np.log(d.c), axis=0))
    aus["kurs_gegen_bereinigt"] = [f"{d.namen[j]} {d.tage[i + 1].date()} {np.log(d.kurs[i + 1, j] / d.kurs[i, j]):+.3f} {np.log(d.c[i + 1, j] / d.c[i, j]):+.3f}" for i, j in zip(*np.nonzero(np.nan_to_num(roh) > .08))]
    return aus
