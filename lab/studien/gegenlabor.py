"""Gegenrechnung zu Nr. 10, Teil B: eigener PBO auf den 45 Renditereihen, die die Studie erzeugt."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import v3
from . import glueck
from .gegenglueck import WAHL, pbo


def rechnen() -> dict:
    glueck.laden()
    h = v3.make("equity")
    navs, cash = glueck.gitter(h), h.px["CASH"]
    r = pd.DataFrame({f"{''.join(map(str, k))}_{n}": v for (k, n), v in navs.items()}).pct_change().iloc[1:]
    ueber = r.sub(cash.pct_change().reindex(r.index), axis=0)
    eins = ueber.loc[:, ~ueber.round(10).T.duplicated()]
    monat = lambda x: (1 + x).groupby(x.index.to_period("M")).prod() - 1
    sr = (monat(r).sub(monat(cash.pct_change().reindex(r.index)), axis=0)).pipe(lambda m: m.mean() / m.std() * 12**.5)
    aus = {"urteil": "-", "tage": len(r), "von": str(r.index[0].date()), "bis": str(r.index[-1].date()), "spalten": r.shape[1], "verschieden": eins.shape[1], "ueber_cash": pbo(ueber.to_numpy()), "ohne_cash_abzug": pbo(r.to_numpy()), "nur_verschiedene": pbo(eins.to_numpy()),
           "sharpe_min": float(sr.min()), "sharpe_max": float(sr.max()), "sharpe_end": float(sr["0123_6"]), "platz": int((sr > sr["0123_6"]).sum() + 1), "markt": float(glueck.stats(h.run_bench().nav, cash)["sharpe"])}
    # Wie gut ist der Sieger außerhalb, gemessen in Sharpe Ratio statt im Rang?
    l = len(ueber) // 16
    b = ueber.to_numpy()[len(ueber) - 16 * l:].reshape(16, l, -1)
    s1, s2 = b.sum(1), (b**2).sum(1)
    f = lambda w: (w @ s1 / (8 * l)) / np.sqrt(w @ s2 / (8 * l) - (w @ s1 / (8 * l))**2) * 252**.5
    drin, raus = f(WAHL), f(1 - WAHL)
    i = np.arange(len(WAHL)), drin.argmax(1)
    aus["sieger_draussen_minus_median"] = float((raus[i] - np.median(raus, axis=1)).mean())
    aus["sieger_drin_minus_draussen"] = float((drin[i] - raus[i]).mean())
    aus["wer_gewinnt"] = pd.Series(ueber.columns[i[1]]).value_counts(normalize=True).head(5).round(3).to_dict()
    end = list(ueber.columns).index("0123_6")
    aus["endversion_draussen_unter_median"] = float((raus[:, end] < np.median(raus, axis=1)).mean())
    return aus
