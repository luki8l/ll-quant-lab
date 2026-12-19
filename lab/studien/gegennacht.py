"""Gegenprüfung Nr. 3: Nacht gegen Tag bei SPY."""
import numpy as np
import pandas as pd

from .gegenhilfe import daten, geldmarkt, nw_t
from .werkzeug import yahoo

ALLE = ["SPY", "QQQ", "IWM", "DIA", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]


def sharpe(r: pd.Series, c: pd.Series | float, monat: bool) -> float:
    if monat:
        g = r.index.to_period("M")
        e = (1 + r).groupby(g).prod() - ((1 + c).groupby(g).prod() if isinstance(c, pd.Series) else 1)
        return float(e.mean() / e.std() * 12**.5)
    e = r - c
    return float(e.mean() / e.std() * 252**.5)


def fenster(t: str, von: str, bis: str | None) -> dict:
    d = yahoo(t)
    n = d["Open"] / d["Close"].shift() - 1
    g = d["Close"] / d["Open"] - 1
    h = d["Close"].pct_change()
    c = geldmarkt(d.index)
    w = slice(von, bis)
    h = h.loc[w].dropna()
    n, g, c = (x.reindex(h.index) for x in (n, g, c))
    assert np.allclose((1 + n) * (1 + g), 1 + h)
    jahre = len(h) / 252
    out = {"n": len(h), "von": str(h.index[0].date()), "bis": str(h.index[-1].date()), "nacht_bp": n.mean() * 1e4, "tag_bp": g.mean() * 1e4, "diff_t": nw_t((n - g).to_numpy()),
           "nacht_summe": (1 + n).prod() - 1, "tag_summe": (1 + g).prod() - 1, "halten_summe": (1 + h).prod() - 1, "halten_pa": (1 + h).prod() ** (1 / jahre) - 1,
           "halten_sharpe_m": sharpe(h, c, True), "halten_sharpe_t": sharpe(h, c, False), "halten_sharpe_t_ohne_zins": sharpe(h, 0., False), "tag_sharpe_t": sharpe(g, c, False)}
    for bp in (0, 1, 10):
        x = (1 + n) * (1 - bp * 1e-4) ** 2 - 1
        dd = (1 + x).cumprod()
        out[f"nacht_{bp}bp"] = {"pa": (1 + x).prod() ** (1 / jahre) - 1, "summe": (1 + x).prod() - 1, "sharpe_m": sharpe(x, c, True), "sharpe_t": sharpe(x, c, False), "sharpe_t_ohne_zins": sharpe(x, 0., False),
                                "sharpe_m_mit_zins_am_tag": sharpe((1 + x) * (1 + c) - 1, c, True), "verlust": float((dd / dd.cummax().clip(lower=1) - 1).min())}
    return out


def rechnen() -> dict:
    neu = {t: fenster(t, "2022-07-01", None) for t in ALLE}
    alt = {t: fenster(t, "1993-01-01", "2022-06-30") for t in ALLE}
    s = neu["SPY"]
    a, b = s["nacht_bp"] > s["tag_bp"], s["nacht_1bp"]["sharpe_m"] > s["halten_sharpe_m"]
    jahre = {str(y): {k: v for k, v in fenster("SPY", f"{y}-01-01", f"{y}-12-31").items() if k in ("nacht_bp", "tag_bp", "nacht_summe", "tag_summe")} for y in range(1994, 2027)}
    d = yahoo("SPY")
    r = yahoo("SPY", False)
    return {"urteil": "kippt" if not a else "haelt" if b else "teils", "A": a, "B": b, "spy_neu": s, "spy_alt": alt["SPY"], "daten": daten(ALLE), "jahre": jahre,
            "andere_neu": {t: {k: neu[t][k] for k in ("nacht_bp", "tag_bp", "diff_t", "halten_sharpe_m", "halten_sharpe_t")} | {"nacht1_m": neu[t]["nacht_1bp"]["sharpe_m"], "nacht1_t": neu[t]["nacht_1bp"]["sharpe_t"]} for t in ALLE},
            "andere_alt": {t: {k: alt[t][k] for k in ("von", "nacht_bp", "tag_bp", "diff_t", "halten_sharpe_m")} | {"nacht1_m": alt[t]["nacht_1bp"]["sharpe_m"], "nacht10_pa": alt[t]["nacht_10bp"]["pa"]} for t in ALLE},
            "pruefung_kurse": {"open_gleich_vortagsschluss": int((r["Open"] == r["Close"].shift()).sum()), "open_gleich_close": int((r["Open"] == r["Close"]).sum()), "open_ausserhalb_high_low": int(((r["Open"] > r["High"] + .005) | (r["Open"] < r["Low"] - .005)).sum()),
                               "faktor_gleich": float(((d["Open"] / r["Open"]) / (d["Close"] / r["Close"]) - 1).abs().max())}}
