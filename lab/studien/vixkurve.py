"""Studie 21: Weiß die VIX-Kurve, wann man auf ruhige Märkte wetten darf? Regeln: REGELN.md, Nr. 21."""
from __future__ import annotations

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w
from lab.studien.flaeche import alpha, sharpe

AB, WECHSEL, LEIHE, KOSTEN = "2012-01-03", "2018-02-27", .03, 1e-3
VERZUG = [0, 1, 2, 3, 5]


def signal(vix: pd.Series, vix3m: pd.Series, tage: pd.DatetimeIndex) -> pd.Series:
    """An, wenn VIX3M über VIX schließt. Fehlt ein Wert, gilt der Vortag."""
    q = (vix3m / vix).dropna()
    return (q > 1).astype(float).reindex(tage.union(q.index)).ffill().reindex(tage)


def einsatz(tage: pd.DatetimeIndex, name: str) -> pd.Series:
    """SVXY: bis 27.2.2018 halbes Geld, danach ganzes. VIXM: immer halber Einsatz."""
    return pd.Series(np.where(tage <= WECHSEL, .5, 1.0) if name == "svxy" else .5, tage)


def ueber_cash(r: pd.Series, cash: pd.Series, name: str) -> pd.Series:
    """Tagesrendite über Cash je eingesetztem Dollar. VIXM wird leerverkauft und kostet Leihgebühr."""
    if name == "svxy":
        return r - cash
    tage = pd.Series(r.index, r.index).diff().dt.days.fillna(1)
    return -(r - cash) - LEIHE * tage / 365


def strategie(x: pd.Series, e: pd.Series, s: pd.Series | None, verzug: int = 1) -> pd.Series:
    """Rendite über Cash nach Kosten. Signal vom Schluss t, Handel zum Schluss t + verzug, Rendite ab dem Tag danach."""
    p = pd.Series(1.0, x.index) if s is None else s.shift(verzug + 1).fillna(0)
    return p * e * x - p.diff().abs().fillna(0) * e * KOSTEN


woche = lambda r: (1 + r).groupby(r.index.to_period("W-FRI")).prod() - 1


def kurz(r: pd.Series, cash: pd.Series) -> dict:
    """Kennzahlen aus Renditen über Cash, dazu der Verlauf mit Cash."""
    v = (1 + r + cash.reindex(r.index)).cumprod()
    jahre = (r.index[-1] - r.index[0]).days / 365.25
    dd = v / np.maximum(v.cummax(), 1) - 1
    return {"rendite": float(v.iloc[-1] ** (1 / jahre) - 1), "sharpe": sharpe(woche(r).to_numpy()), "schwankung": float(woche(r).std(ddof=1) * 52**.5), "verlust": float(dd.min()), "tief": str(dd.idxmin().date()), "schlechtester_tag": [str(r.idxmin().date()), float(r.min())]}


def rechnen() -> dict:
    kurse = {t: w.yahoo(t)["Close"] for t in ("SVXY", "VIXM", "VIXY", "SPY")}
    tage = kurse["SVXY"].index
    r = pd.DataFrame({t.lower(): k.reindex(tage).pct_change(fill_method=None) for t, k in kurse.items()})
    cash = w.geldmarkt(tage)
    v1, v3 = w.yahoo("^VIX", False)["Close"], w.yahoo("^VIX3M", False)["Close"]
    s = signal(v1, v3, tage)
    print("SVXY ab", tage[0].date(), "bis", tage[-1].date(), "VIX3M ab", v3.index[0].date(), "fehlend", int(v3.reindex(tage).isna().sum()), "VIX", int(v1.reindex(tage).isna().sum()), "Renditen leer", r.loc[AB:].isna().sum().to_dict(), flush=True)
    assert r.loc[AB:].notna().all().all() and s.loc[AB:].notna().all()
    e, x = {n: einsatz(tage, n) for n in ("svxy", "vixm")}, {n: ueber_cash(r[n], cash, n) for n in ("svxy", "vixm")}
    reihe = {(n, a): strategie(x[n], e[n], s if a == "signal" else None).loc[AB:] for n in e for a in ("signal", "immer")}
    wo, spy = {k: woche(y).to_numpy() for k, y in reihe.items()}, woche((r["spy"] - cash).loc[AB:]).to_numpy()
    i = w.bloecke(len(spy), 13, 10000)
    bs = {k: y[i].mean(1) / y[i].std(1, ddof=1) * 52**.5 for k, y in wo.items()}
    erg = {}
    for n in e:
        a, t, b = alpha(wo[n, "signal"], spy)
        erg[n] = {"signal": kurz(reihe[n, "signal"], cash), "immer": kurz(reihe[n, "immer"], cash), "intervall": np.quantile(bs[n, "signal"], [.025, .975]).tolist(), "besser": float((bs[n, "signal"] > bs[n, "immer"]).mean()),
                  "abstand": np.quantile(bs[n, "signal"] - bs[n, "immer"], [.025, .975]).tolist(), "alpha": a, "t": t, "beta": b}
    h = erg["svxy"]
    punkte = [h["signal"]["sharpe"] > 0 and h["intervall"][0] > 0, h["besser"] >= .95, h["alpha"] > 0 and h["t"] >= 2]
    teils = all(erg[n]["signal"]["sharpe"] > max(0, erg[n]["immer"]["sharpe"]) for n in e)
    urteil = "haelt" if all(punkte) else "teils" if teils else "kippt"

    # nur zur Ansicht
    pos = s.shift(2).loc[AB:]
    verzug = [{"tage": v, "sharpe": sharpe(woche(strategie(x["svxy"], e["svxy"], s, v).loc[AB:]).to_numpy()), "verlust": kurz(strategie(x["svxy"], e["svxy"], s, v).loc[AB:], cash)["verlust"]} for v in VERZUG]
    crash = [{"tag": str(t.date()), "fonds": float(r["svxy"][t]), "an": bool(s[t]), "investiert": bool(s.shift(2)[t]), "wir": float(reihe["svxy", "signal"][t]), "immer": float(reihe["svxy", "immer"][t])} for t in tage[(tage >= "2018-02-01") & (tage <= "2018-02-12")]]
    roh = x["svxy"].loc[AB:] * np.where(x["svxy"].loc[AB:].index <= WECHSEL, .5, 1)
    tagesschnitt = {"an": float(roh[pos == 1].mean()), "aus": float(roh[pos == 0].mean()), "aus_tage": int((pos == 0).sum())}
    # Scheinsignale: dasselbe Muster aus An und Aus, im Kreis um 5, 10, 15 ... Tage verschoben
    ziel, feld, ee, xx = h["signal"]["sharpe"], pos.to_numpy(), e["svxy"].loc[AB:], x["svxy"].loc[AB:]
    def schein(k):
        p = pd.Series(np.roll(feld, k), pos.index)
        return sharpe(woche(p * ee * xx - p.diff().abs().fillna(0) * ee * KOSTEN).to_numpy())
    zufall = float(np.mean([schein(k) >= ziel for k in range(21, len(feld) - 20, 5)]))
    q = (v3 / v1).reindex(tage).loc[AB:]
    danach = x["svxy"].mul(e["svxy"]).shift(-2).loc[AB:]
    f = pd.qcut(q, 5, labels=False)
    fuenftel = [{"fuenftel": k + 1, "von": float(q[f == k].min()), "bis": float(q[f == k].max()), "rendite": float(danach[f == k].mean() * 252), "schwankung": float(danach[f == k].std() * 252**.5)} for k in range(5)]
    lang = ((1 - s).shift(2) * (r["vixy"] - cash) - (1 - s).shift(2).diff().abs() * KOSTEN).loc[AB:]
    immer_lang = (r["vixy"] - cash).loc[AB:]
    aktien, misch = (r["spy"] - cash).loc[AB:], (.9 * (r["spy"] - cash) + .1 * reihe["svxy", "signal"]).loc[AB:]
    neu = {a: kurz(reihe["svxy", a].loc["2026":], cash) for a in ("signal", "immer")}
    je_jahr = [{"jahr": int(j), **{a: float((1 + reihe["svxy", a].loc[str(j)]).prod() - 1) for a in ("signal", "immer")}} for j in sorted(set(reihe["svxy", "signal"].index.year))]
    ende = lambda y: (100 * (1 + y + cash.reindex(y.index)).cumprod()).groupby(y.index.to_period("M")).last()
    kv = {a: ende(reihe["svxy", a]) for a in ("signal", "immer")}
    bis = str(reihe["svxy", "signal"].index[-1].date())
    return {"urteil": urteil, "von": AB, "bis": bis,
            "kriterien": [{"text": "SVXY mit Signal: untere Grenze der 95-%-Spanne der Sharpe Ratio über null", "wert": h["intervall"][0], "grenze": 0, "erfuellt": punkte[0]},
                          {"text": "Mit Signal besser als immer, Anteil der Züge", "wert": h["besser"], "grenze": .95, "erfuellt": punkte[1]},
                          {"text": "Alpha gegen SPY, t-Wert ab 2", "wert": h["t"], "grenze": 2, "erfuellt": punkte[2]}],
            "kennzahlen": {**erg, "im_markt": float(pos.mean()), "wechsel": int(pos.diff().abs().sum()), "tage": len(pos), "heute": {"tag": str(s.index[-1].date()), "an": bool(s.iloc[-1])}},
            "bild": {"neu": neu, "tagesschnitt": tagesschnitt, "schein": zufall, "verzug": verzug, "crash": crash, "fuenftel": fuenftel, "lang": {"signal": kurz(lang, cash), "immer": kurz(immer_lang, cash)}, "depot": {"aktien": kurz(aktien, cash), "misch": kurz(misch, cash)}, "jahre": je_jahr,
                     "kurve": {"start": str(kv["signal"].index[0]), "reihen": {a: y.round(1).tolist() for a, y in kv.items()}}}}
