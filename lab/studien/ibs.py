"""Nr. 36 IBS: kaufen, wenn der Tag ganz unten schließt. Regeln in REGELN.md, Nr. 36, mit Nachtrag 1.

Pagonidis (2013), Nachtest von Quantpedia (Dezember 2026), Gegenstimme Kinlay (2019). Daten: bereinigte Tageskurse von Yahoo,
im Ergebnis nur Kennzahlen."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import t_wert, yahoo

ETFS = ["QQQ", "IWM", "EWJ", "EWH", "FXI", "EWU", "EWG", "EWQ", "EWP", "EWA", "EPI", "EWD", "EWS", "EWI", "EWY"]
SCHNITT = pd.Timestamp("2013-05-12")  # letzter Tag bei Pagonidis
QP_ENDE = pd.Timestamp("2026-10-16")  # letzter Tag im Nachtest von Quantpedia
KOSTEN = 0.0005  # pro Weg
SCHWELLEN = {"haupt": (0.10, 0.90), "pagonidis": (0.20, 0.80)}


def tafel(daten: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Eröffnung, Schluss und IBS aller ETFs auf einem Kalender (Vereinigung der Handelstage). IBS leer, wenn Hoch gleich Tief."""
    o = pd.DataFrame({t: d["Open"] for t, d in daten.items()}).sort_index()
    c = pd.DataFrame({t: d["Close"] for t, d in daten.items()}).reindex(o.index)
    h = pd.DataFrame({t: d["High"] for t, d in daten.items()}).reindex(o.index)
    l = pd.DataFrame({t: d["Low"] for t, d in daten.items()}).reindex(o.index)
    spanne = h - l
    ibs = ((c - l) / spanne.where(spanne > 0)).clip(0, 1)
    return {"o": o, "c": c, "ibs": ibs}


def strategie(t: dict[str, pd.DataFrame], seite: str, schwellen: tuple[float, float], art: str, kosten: float) -> pd.DataFrame:
    """Tägliche Rendite des Depots (Index = Tag t+1) und Einsatz. seite: kauf oder verkauf, art: schluss oder eroeffnung."""
    c, o, ibs = t["c"], t["o"], t["ibs"]
    r_schluss = c.shift(-1) / c - 1  # von Schluss t bis Schluss t+1, steht bei t
    r_tag = (c / o - 1).shift(-1)  # von Eröffnung t+1 bis Schluss t+1, steht bei t
    dabei = c.notna() & c.shift(-1).notna() & ibs.notna()  # Schluss an t und t+1, und an t ist ein Signal möglich (Nachtrag 1)
    signal = (ibs < schwellen[0]) if seite == "kauf" else (ibs > schwellen[1])
    pos = (signal & dabei).astype(float) * (1.0 if seite == "kauf" else -1.0)
    n = dabei.sum(axis=1).replace(0, np.nan)
    w = dabei.astype(float).div(n, axis=0)
    r = (r_schluss if art == "schluss" else r_tag).where(dabei, 0.0).fillna(0.0)
    brutto = (w * pos * r).sum(axis=1)
    if art == "schluss":
        wechsel = (pos - pos.shift(1).fillna(0.0)).abs()  # Bleibt ein ETF im Signal, wird nicht gehandelt
        kosten_tag = (w * wechsel).sum(axis=1) * kosten
    else:
        kosten_tag = (w * pos.abs()).sum(axis=1) * 2 * kosten  # jeden Tag rein und raus
    aus = pd.DataFrame({"r": brutto - kosten_tag, "einsatz": (w * pos.abs()).sum(axis=1), "aktiv": n.notna()})
    aus.index = list(c.index[1:]) + [pd.NaT]  # Rendite gehört zum Tag t+1
    aus = aus[aus.index.notna() & aus["aktiv"]]
    trades = (pos != 0) & dabei
    je_trade = (pos * r)[trades].stack().dropna()  # stack behält sonst die Lücken (neues pandas)
    tag = pd.Series(list(c.index[1:]) + [pd.NaT], index=c.index)  # Rendite-Tag t+1, wie oben
    je_trade.index = tag.reindex(je_trade.index.get_level_values(0)).to_numpy()
    aus.attrs["je_trade"] = je_trade
    aus.attrs["trades"] = int(trades.values.sum())
    return aus.drop(columns="aktiv")


def halten(t: dict[str, pd.DataFrame]) -> pd.Series:
    """Alle ETFs zu gleichen Teilen, täglich zurückgestellt."""
    c = t["c"]
    r = (c.shift(-1) / c - 1)
    dabei = c.notna() & c.shift(-1).notna()
    x = r.where(dabei).mean(axis=1)
    x.index = list(c.index[1:]) + [pd.NaT]
    return x[x.index.notna()].dropna()


def werte(r: pd.Series) -> dict:
    r = r.dropna()
    if len(r) < 20:
        return {"tage": int(len(r))}
    wert = (1 + r).cumprod()
    return {"tage": int(len(r)), "rendite": float(wert.iloc[-1] ** (252 / len(r)) - 1), "schwankung": float(r.std(ddof=1) * np.sqrt(252)),
            "sharpe": float(r.mean() / r.std(ddof=1) * np.sqrt(252)) if r.std() > 0 else 0.0, "max_verlust": float((wert / wert.cummax() - 1).min()),
            "t": t_wert(r.to_numpy()), "mittel_bp": float(r.mean() * 1e4)}


def zeitraeume(x: pd.Series) -> dict:
    return {"vor": werte(x[x.index <= SCHNITT]), "nach": werte(x[x.index > SCHNITT]), "nach_quantpedia": werte(x[x.index > QP_ENDE]), "alles": werte(x),
            "wie_quantpedia": werte(x[(x.index > SCHNITT) & (x.index <= QP_ENDE)])}


def rechnen() -> dict:
    daten = {e: yahoo(e) for e in ETFS}
    t = tafel(daten)
    bh = halten(t)
    varianten = {}
    for sn, sw in SCHWELLEN.items():
        for seite in ("kauf", "verkauf"):
            for art in ("schluss", "eroeffnung"):
                for kn, k in (("ohne", 0.0), ("mit", KOSTEN)):
                    if art == "eroeffnung" and kn == "ohne" and sn != "haupt":
                        continue
                    s = strategie(t, seite, sw, art, k)
                    name = f"{seite}_{art}_{kn}_kosten_{sn}"
                    jt, e_ = s.attrs["je_trade"], s["einsatz"]
                    varianten[name] = {**zeitraeume(s["r"]), "einsatz": float(e_.mean()), "tage_dabei": float((e_ > 0).mean()),
                                       "je_trade_bp": float(jt.mean() * 1e4), "trades": s.attrs["trades"],
                                       "je_zeitraum": {z: {"einsatz": float(e_[m_].mean()), "tage_dabei": float((e_[m_] > 0).mean()),
                                                           "je_trade_bp": float(jt[jt.index <= SCHNITT].mean() * 1e4) if z == "vor" else float(jt[jt.index > SCHNITT].mean() * 1e4),
                                                           "signale": int((jt.index <= SCHNITT).sum()) if z == "vor" else int((jt.index > SCHNITT).sum())}
                                                       for z, m_ in (("vor", e_.index <= SCHNITT), ("nach", e_.index > SCHNITT))}}
    massstab = zeitraeume(bh)
    k0, k1 = varianten["kauf_schluss_ohne_kosten_haupt"]["nach"], varianten["kauf_schluss_mit_kosten_haupt"]["nach"]
    b = massstab["nach"]
    f1 = bool(k0["sharpe"] > b["sharpe"] and k0["t"] >= 2)
    f2 = bool(k1["sharpe"] > b["sharpe"] and k1["t"] >= 2)
    urteil = ("haelt" if f2 else "teils") if f1 else "kippt"
    haupt = strategie(t, "kauf", SCHWELLEN["haupt"], "schluss", 0.0)
    mitk = strategie(t, "kauf", SCHWELLEN["haupt"], "schluss", KOSTEN)
    jahre = {str(j): {"ohne": float(haupt["r"][haupt.index.year == j].mean() * 252), "mit": float(mitk["r"][mitk.index.year == j].mean() * 252),
                      "halten": float(bh[bh.index.year == j].mean() * 252)} for j in sorted(set(haupt.index.year))}
    je_etf = {}
    for e in ETFS:
        s = strategie({k: v[[e]] for k, v in t.items()}, "kauf", SCHWELLEN["haupt"], "schluss", 0.0)
        x = s["r"][s.index > SCHNITT]
        je_etf[e] = {"sharpe": float(x.mean() / x.std(ddof=1) * np.sqrt(252)) if x.std() > 0 else 0.0, "erster": str(daten[e].index[0].date())}
    letzter = str(haupt.index[-1].date())
    ohne20 = mitk["r"][(mitk.index > SCHNITT) & (mitk.index.year != 2020)]  # Nachtrag 1, Hinweis der Nachrechnung
    bh20 = bh[(bh.index > SCHNITT) & (bh.index.year != 2020)]
    return {
        "urteil": urteil, "von": str(haupt.index[0].date()), "bis": letzter,
        "kriterien": [
            {"text": f"Kaufseite nach 2013 ohne Kosten: höheres Sharpe-Verhältnis als Halten und t ≥ 2 (t = {k0['t']:.2f})".replace(".", ","), "wert": k0["sharpe"], "grenze": b["sharpe"], "erfuellt": f1},
            {"text": f"Dasselbe mit 5 Basispunkten pro Weg (t = {k1['t']:.2f})".replace(".", ","), "wert": k1["sharpe"], "grenze": b["sharpe"], "erfuellt": f2},
        ],
        "kennzahlen": {"varianten": varianten, "halten": massstab, "kosten_bp": KOSTEN * 1e4, "schnitt": str(SCHNITT.date()), "quantpedia_ende": str(QP_ENDE.date()), "je_etf": je_etf,
                       "ohne_2020": {"mit_kosten": werte(ohne20), "halten": werte(bh20)}},
        "bild": {"jahre": jahre},
        "hinweise": ["Nur Kennzahlen, keine Kurse.", "Einstieg zum Schluss setzt voraus, dass man den Schlusskurs kennt, bevor der Handel endet."],
    }
