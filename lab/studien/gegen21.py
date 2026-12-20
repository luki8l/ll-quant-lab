"""Unabhängige Gegenrechnung zu Studie 21 (VIX-Kurve), nur nach REGELN.md geschrieben.

Vor dem ersten Lauf entschieden, wo die Regel Spielraum lässt:
- Kalender: Handelstage von SPY. Fehlt VIX oder VIX3M, bleibt das Signal (an oder aus) vom Vortag stehen.
- Halbes Geld heißt: Gewicht 0,5 an jedem Tag, der Rest in Cash. Kosten fallen nur an, wenn sich das Gewicht ändert
  (Signalwechsel, Einstieg am Anfang, Aufstocken von 0,5 auf 1 nach dem 27.2.2018), gebucht am ersten Tag der neuen Position.
- Leerverkauf: Der Erlös liegt in Cash. Über Cash bleibt also minus Gewicht mal (VIXM minus Cash), weniger 3 % Leihe nach Kalendertagen.
- Woche: Samstag bis Freitag zusammengesetzt, Überrendite ist Woche der Strategie minus Woche in Cash. Unvollständige letzte Woche fällt weg.
- Alpha: Strategie über Cash gegen SPY über Cash, Newey-West mit 8 Wochen ohne Korrektur für kleine Stichproben, mal 52.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .werkzeug import bloecke, geldmarkt, yahoo

START, HALB_BIS = pd.Timestamp("2012-01-03"), pd.Timestamp("2018-02-27")
KOSTEN, LEIHE, VERZUG, ZUEGE, BLOCK, LAGS = 10e-4, .03, 1, 10_000, 13, 8
CRASH = pd.DatetimeIndex(["2018-02-05", "2018-02-06"])


# --- Signal und Positionen --------------------------------------------------------------------------------------------

def signal(vix: pd.Series, vix3m: pd.Series, kal: pd.DatetimeIndex, werte_fort: bool = False) -> pd.Series:
    """1, wenn VIX3M über VIX schließt, sonst 0. Fehlt ein Wert, gilt das Signal vom Vortag (werte_fort: der Wert vom Vortag)."""
    a, b = vix.reindex(kal), vix3m.reindex(kal)
    if werte_fort:
        a, b = a.ffill(), b.ffill()
    return (b > a).astype(float).where(a.notna() & b.notna()).ffill().fillna(0.0)


def wirksam(s: pd.Series, verzug: int = VERZUG) -> pd.Series:
    """Signal, das die Rendite des Tages verdient: Schluss t, Handel zum Schluss t + verzug, erste Rendite t + verzug + 1."""
    return s.shift(verzug + 1).fillna(0.0)


def svxy_gewicht(kal: pd.DatetimeIndex) -> pd.Series:
    return pd.Series(np.where(kal <= HALB_BIS, .5, 1.0), kal)


def fahren(w: pd.Series, r: pd.Series, cash: pd.Series, kosten: float = KOSTEN, leihe: float = LEIHE, erloes_verzinst: bool = True, nachstellen: bool = False) -> pd.Series:
    """Tagesrendite nach Kosten. w: Gewicht für die Rendite des Tages (negativ = leerverkauft), Rest in Cash.

    nachstellen=True: auch das tägliche Zurückstellen auf das Zielgewicht kostet.
    """
    tage = pd.Series(w.index, w.index).diff().dt.days.fillna(1)
    kurz = (-w).clip(lower=0)
    brutto = cash + w * (r - cash) - kurz * leihe * tage / 365
    if not erloes_verzinst:
        brutto = brutto - kurz * cash
    vorher = w.shift(1).fillna(0.0)
    if nachstellen:
        vorher = (w * (1 + r) / (1 + brutto)).shift(1).fillna(0.0)
    return (1 + brutto) * (1 - kosten * (w - vorher).abs()) - 1


# --- Messen -----------------------------------------------------------------------------------------------------------

def wochen(r: pd.Series, ende: str = "FRI") -> pd.Series:
    """Zusammengesetzte Wochenrenditen. Die letzte Woche zählt nur, wenn sie zu Ende ist."""
    p = r.index.to_period(f"W-{ende}")
    x = (1 + r).groupby(p).prod() - 1
    return x if r.index[-1] >= p[-1].end_time.normalize() else x.iloc[:-1]


def ueber(r: pd.Series, cash: pd.Series, ende: str = "FRI") -> pd.Series:
    return wochen(r, ende) - wochen(cash.reindex(r.index), ende)


def sharpe(x, achse: int = -1):
    x = np.asarray(x, float)
    s = x.std(axis=achse, ddof=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(s > 1e-12, x.mean(axis=achse) / s, 0.0) * 52**.5


def ziehen(a: np.ndarray, b: np.ndarray, block: float = BLOCK, zuege: int = ZUEGE, **kw) -> dict:
    """Beide Reihen mit denselben Zügen: Intervall für a und b, Anteil der Züge mit a besser als b."""
    z = bloecke(len(a), block, zuege, **kw)
    sa, sb = sharpe(a[z]), sharpe(b[z])
    q = lambda x: [float(v) for v in np.quantile(x, [.025, .975])]
    return {"intervall": q(sa), "intervall_immer": q(sb), "anteil_besser": float((sa > sb).mean()), "intervall_abstand": q(sa - sb), "anteil_ueber_null": float((sa > 0).mean())}


def regression(y: np.ndarray, x: np.ndarray, lags: int = LAGS) -> dict:
    """Kleinste Quadrate mit Konstante, Standardfehler nach Newey und West (Bartlett)."""
    X = np.column_stack([np.ones(len(y)), x])
    inv = np.linalg.inv(X.T @ X)
    b = inv @ X.T @ y
    u = X * (y - X @ b)[:, None]
    S = u.T @ u
    for k in range(1, lags + 1):
        g = u[k:].T @ u[:-k]
        S += (1 - k / (lags + 1)) * (g + g.T)
    t = b / np.sqrt(np.diag(inv @ S @ inv))
    return {"alpha": float(b[0] * 52), "t": float(t[0]), "beta": [float(v) for v in b[1:]], "t_beta": [float(v) for v in t[1:]]}


def tagesbild(r: pd.Series, cash: pd.Series, w: pd.Series | None = None) -> dict:
    nav = (1 + r).cumprod()
    dd = nav / np.maximum(nav.cummax(), 1) - 1
    jahre = ((r.index[-1] - r.index[0]).days + 1) / 365.25
    out = {"rendite": float(nav.iloc[-1] ** (1 / jahre) - 1), "cash": float((1 + cash.reindex(r.index)).prod() ** (1 / jahre) - 1), "maxdd": float(dd.min()), "maxdd_tag": str(dd.idxmin().date()),
           "schlechtester_tag": float(r.min()), "schlechtester_tag_am": str(r.idxmin().date()), "vola": float(ueber(r, cash).std(ddof=1) * 52**.5), "sharpe": float(sharpe(ueber(r, cash)))}
    if w is not None:
        out |= {"anteil_im_markt": float((w != 0).mean()), "wechsel": int(((w != 0).astype(int).diff().fillna(0) != 0).sum())}
    return out


def urteil(k: list[bool], sv: tuple[float, float], vm: tuple[float, float]) -> str:
    """sv und vm: Sharpe Ratio mit Signal und immer."""
    if all(k):
        return "haelt"
    return "teils" if all(a > 0 and a > b for a, b in (sv, vm)) else "kippt"


# --- Daten prüfen -----------------------------------------------------------------------------------------------------

def datenpruefung(vix: pd.DataFrame, v3: pd.DataFrame, kurse: dict[str, pd.Series], kal: pd.DatetimeIndex, svxy_roh: pd.Series) -> dict:
    """Lücken, stehende oder verschobene Werte, Splits. Nur Kennzahlen und Daten, keine Indexstände."""
    tag = lambda i: [str(d.date()) for d in i]
    a, b = vix["Close"].reindex(kal), v3["Close"].reindex(kal)
    da, db = np.log(a).diff(), np.log(b).diff()
    steht = (db == 0) & (da.abs() > .03)
    kor = lambda x, y: float(x.corr(y))
    je_jahr = {int(j): [round(kor(da[m], db.shift(v)[m]), 3) for v in (-1, 0, 1)] for j in sorted(set(kal.year)) for m in [kal.year == j]}
    q = b / a
    r = {t: s.reindex(kal).ffill().pct_change().fillna(0) for t, s in kurse.items()}
    rest = r["SVXY"] - np.where(kal <= HALB_BIS, -1, -.5) * r["VIXY"]
    gross = rest.abs().sort_values(ascending=False).index[:8]
    roh = svxy_roh.reindex(kal).ffill().pct_change().fillna(0)
    aussen = lambda d: int(((d["Close"] > d["High"] * 1.0001) | (d["Close"] < d["Low"] * .9999)).reindex(kal).fillna(False).astype(bool).sum())
    return {
        "erster_und_letzter_tag": {n: [str(x.index[0].date()), str(x.index[-1].date())] for n, x in {"VIX": vix, "VIX3M": v3, **kurse}.items()},
        "handelstage": len(kal), "vix_fehlt": tag(kal[a.isna()])[:20], "vix3m_fehlt_anzahl": int(b.isna().sum()), "vix3m_fehlt": tag(kal[b.isna()])[:40],
        "vix_steht": int((da == 0).sum()), "vix3m_steht": int((db == 0).sum()), "vix3m_steht_obwohl_vix_springt": tag(kal[steht])[:40],
        "gleichlauf_je_jahr_vortag_heute_folgetag": je_jahr, "gleichlauf_gesamt": [round(kor(da, db.shift(v)), 3) for v in (-1, 0, 1)],
        "schluss_ausserhalb_spanne": {"VIX": aussen(vix), "VIX3M": aussen(v3)}, "verhaeltnis_unter_0.65_oder_ueber_1.5": tag(kal[(q < .65) | (q > 1.5)])[:40],
        "anteil_tage_naeher_als_1_prozent_an_der_schwelle": float((q - 1).abs().lt(.01).mean()), "anteil_gleichstand": float((a == b).mean()),
        "fondstage_fehlen": {t: tag(kal[s.reindex(kal).isna()])[:10] for t, s in kurse.items()},
        "svxy_gegen_vixy": {"gleichlauf_bis_27_2_2018": kor(r["SVXY"][kal <= HALB_BIS], r["VIXY"][kal <= HALB_BIS]), "gleichlauf_danach": kor(r["SVXY"][kal > HALB_BIS], r["VIXY"][kal > HALB_BIS]),
                            "hebel_bis_27_2_2018": _steigung(r["SVXY"][kal <= HALB_BIS], r["VIXY"][kal <= HALB_BIS]), "hebel_danach": _steigung(r["SVXY"][kal > HALB_BIS], r["VIXY"][kal > HALB_BIS]),
                            "groesste_abweichung": {str(d.date()): [float(r["SVXY"][d]), float(r["VIXY"][d])] for d in gross}},
        "svxy_bereinigt_gegen_nur_splits": {"groesster_abstand": float((r["SVXY"] - roh).abs().max()), "tage_ueber_5bp": int(((r["SVXY"] - roh).abs() > 5e-4).sum())},
        "groesster_tag": {t: {str(x.abs().idxmax().date()): float(x[x.abs().idxmax()])} for t, x in r.items()},
    }


def _steigung(y: pd.Series, x: pd.Series) -> float:
    """Median-nahe Steigung: ohne das eine Prozent der größten Bewegungen, damit ein einzelner Tag nicht entscheidet."""
    m = x.abs() <= x.abs().quantile(.99)
    return float(np.polyfit(x[m], y[m], 1)[0])


# --- Rechnen ----------------------------------------------------------------------------------------------------------

def rechnen() -> dict:
    vix, v3 = yahoo("^VIX", False), yahoo("^VIX3M", False)
    kurse = {t: yahoo(t)["Close"] for t in ("SVXY", "VIXM", "VIXY", "SPY")}
    ganz = kurse["SPY"].index
    ganz = ganz[(ganz >= "2011-06-01") & (ganz <= min(s.index[-1] for s in kurse.values()))]
    cash_g = geldmarkt(ganz)
    r_g = {t: s.reindex(ganz).ffill().pct_change().fillna(0) for t, s in kurse.items()}
    s = signal(vix["Close"], v3["Close"], ganz)
    kal = ganz[ganz >= START]
    r, cash, g, eins = {t: x[kal] for t, x in r_g.items()}, cash_g[kal], svxy_gewicht(kal), pd.Series(1.0, kal)
    p = wirksam(s)[kal]

    reihen = {"SVXY": (fahren(p * g, r["SVXY"], cash), fahren(g, r["SVXY"], cash), p * g, g),
              "VIXM": (fahren(-.5 * p, r["VIXM"], cash), fahren(-.5 * eins, r["VIXM"], cash), -.5 * p, -.5 * eins)}
    spy = ueber(r["SPY"], cash).to_numpy()
    produkte = {}
    for t, (mit, immer, w_mit, w_immer) in reihen.items():
        a, b = ueber(mit, cash).to_numpy(), ueber(immer, cash).to_numpy()
        produkte[t] = {"signal": tagesbild(mit, cash, w_mit), "immer": tagesbild(immer, cash, w_immer), **ziehen(a, b), "alpha_signal": regression(a, spy), "alpha_immer": regression(b, spy)}
    sv, vm = produkte["SVXY"], produkte["VIXM"]
    sh = lambda d: (d["signal"]["sharpe"], d["immer"]["sharpe"])
    al = sv["alpha_signal"]
    k = [sv["signal"]["sharpe"] > 0 and sv["intervall"][0] > 0, sv["anteil_besser"] >= .95, al["alpha"] > 0 and al["t"] >= 2]

    mit, immer = reihen["SVXY"][:2]
    ab26 = kal >= "2026-01-01"
    feb = kal[(kal >= "2018-02-02") & (kal <= "2018-02-07")]
    q = (v3["Close"].reindex(ganz) / vix["Close"].reindex(ganz))[kal]
    fuenftel = pd.qcut(q.dropna(), 5, labels=False)
    danach = {v: ((svxy_gewicht(ganz) * (r_g["SVXY"] - cash_g)).shift(-v))[fuenftel.index] for v in (1, 2)}
    gegen = fahren(1 - p, r["VIXY"], cash)
    mischung = .9 * r["SPY"] + .1 * mit
    ansicht = {
        "jahr_2026": {t: {"signal": tagesbild(m[ab26], cash, w[ab26]), "immer": tagesbild(i[ab26], cash)} for t, (m, i, w, _) in reihen.items()},
        "verzoegerung": {t: {str(v): tagesbild(fahren(f * wirksam(s, v)[kal], r[t], cash), cash) for v in (0, 1, 2, 3, 5)} for t, f in (("SVXY", g), ("VIXM", -.5 * eins))},
        "februar_2018": [{"tag": str(d.date()), "signal_zum_schluss": int(s[d]), "gewicht_im_fonds": float((p * g)[d]), "svxy": float(r["SVXY"][d]), "wir": float(mit[d]), "immer": float(immer[d]), "vixm": float(r["VIXM"][d]), "vixm_wir": float(reihen["VIXM"][0][d])} for d in feb],
        "fuenftel": [{"grenzen": [float(q[fuenftel.index][fuenftel == f].min()), float(q[fuenftel.index][fuenftel == f].max())], "mittel_bp_hausregel": float(danach[2][fuenftel == f].mean() * 1e4), "mittel_bp_naechster_tag": float(danach[1][fuenftel == f].mean() * 1e4),
                      "streuung_bp": float(danach[2][fuenftel == f].std() * 1e4)} for f in range(5)],
        "vixy_gegenstueck": tagesbild(gegen, cash, 1 - p),
        "aktien": {"spy": tagesbild(r["SPY"], cash), "90_10": tagesbild(mischung, cash)},
    }
    return {
        "urteil": urteil(k, sh(sv), sh(vm)), "von": str(kal[0].date()), "bis": str(kal[-1].date()),
        "kriterien": [
            {"text": "SVXY mit Signal: untere Grenze des 95-%-Intervalls der Sharpe Ratio", "wert": sv["intervall"][0], "grenze": 0, "erfuellt": k[0]},
            {"text": "Anteil der Züge, in denen das Signal besser ist als immer", "wert": sv["anteil_besser"], "grenze": .95, "erfuellt": k[1]},
            {"text": "t-Wert des Alphas gegen SPY", "wert": al["t"], "grenze": 2, "erfuellt": k[2]},
        ],
        "kennzahlen": {"wochen": len(spy), "produkte": produkte, "ansicht": ansicht, "skeptiker": skeptiker(s, r, cash, g, vix["Close"], v3["Close"], ganz, spy),
                       "nachpruefung": nachpruefung(s, r, cash, g, vix["Close"], v3["Close"], ganz, spy),
                       "daten": datenpruefung(vix, v3, kurse, kal, yahoo("SVXY", False)["Close"])},
        "bild": kurven({"signal": mit, "immer": immer, "vixm_signal": reihen["VIXM"][0], "vixm_immer": reihen["VIXM"][1]}),
    }


def skeptiker(s: pd.Series, r: dict[str, pd.Series], cash: pd.Series, g: pd.Series, vix: pd.Series, v3: pd.Series, ganz: pd.DatetimeIndex, spy: np.ndarray) -> dict:
    """Alles, was das Urteil kippen könnte. Vor dem ersten Lauf festgelegt, zählt nicht fürs Urteil."""
    kal, x = cash.index, r["SVXY"]
    p = wirksam(s)[kal]
    mit, immer = fahren(p * g, x, cash), fahren(g, x, cash)
    a, b = ueber(mit, cash), ueber(immer, cash)

    def kurz(m: pd.Series, i: pd.Series, zug: bool = True, ende: str = "FRI") -> dict:
        y, z = ueber(m, cash.reindex(m.index), ende), ueber(i, cash.reindex(i.index), ende)
        o = {"signal": float(sharpe(y)), "immer": float(sharpe(z))}
        if zug:
            d = ziehen(y.to_numpy(), z.to_numpy())
            e = regression(y.to_numpy(), ueber(r["SPY"][m.index], cash.reindex(m.index), ende).to_numpy())
            o |= {"intervall": d["intervall"], "anteil_besser": d["anteil_besser"], "alpha": e["alpha"], "t": e["t"], "beta": e["beta"][0]}
        return o

    ohne = kal[~kal.isin(CRASH)]
    teil = lambda von, bis: (kal >= von) & (kal <= bis)
    stuecke = {"2012_2017": teil("2012", "2017-12-31"), "2018_heute": teil("2018-01-01", "2100"), "2019_heute": teil("2019-01-01", "2100")}
    # Scheinsignal: dasselbe Signal im Kreis verschoben, gleiche Zeit im Markt und gleich viele Wechsel, aber falscher Zeitpunkt
    ps, schein = p.to_numpy(), []
    for k in range(60, len(ps) - 60, 5):
        schein.append(float(sharpe(ueber(fahren(pd.Series(np.roll(ps, k), kal) * g, x, cash), cash))))
    schein_a, y = np.array(schein), a.to_numpy()
    fort = wirksam(signal(vix, v3, ganz, werte_fort=True))[kal]
    schwach = np.column_stack([spy, np.minimum(spy, 0)])
    alt = np.column_stack([spy[1:], spy[:-1]])
    p0 = wirksam(s, 0)[kal]
    null = fahren(p0 * g, x, cash)
    vm = lambda q: fahren(-.5 * q, r["VIXM"], cash, erloes_verzinst=False)
    e1 = pd.Series(1.0, kal)
    return {
        "ohne_5_und_6_2_2018": kurz(mit[ohne], immer[ohne]), "abschnitte": {n: kurz(mit[m], immer[m]) for n, m in stuecke.items()},
        "kosten_bp": {str(c): float(sharpe(ueber(fahren(p * g, x, cash, kosten=c * 1e-4), cash))) for c in (0, 10, 30, 50)},
        "bloecke_wochen": {str(n): {k: v for k, v in ziehen(y, b.to_numpy(), n).items() if k in ("intervall", "anteil_besser")} for n in (1, 4, 13, 26, 52)},
        "andere_startzahl": {str(n): {k: v for k, v in ziehen(y, b.to_numpy(), seed=n).items() if k in ("intervall", "anteil_besser")} for n in (1, 2, 3)},
        "andere_wochentage": {e: kurz(mit, immer, ende=e) for e in ("MON", "TUE", "WED", "THU")},
        "scheinsignal": {"zahl": len(schein), "mittel": float(schein_a.mean()), "median": float(np.median(schein_a)), "bereich_5_95": [float(v) for v in np.quantile(schein_a, [.05, .95])], "anteil_mindestens_so_gut": float((schein_a >= sharpe(y)).mean())},
        "alpha_mit_absturzbeta": regression(y, schwach), "alpha_mit_vorwoche": regression(y[1:], alt), "alpha_gegen_immer": regression(y, b.to_numpy()), "alpha_gegen_immer_und_spy": regression(y, np.column_stack([b.to_numpy(), spy])),
        "t_mit_anderen_lags": {str(n): regression(y, spy, n)["t"] for n in (0, 4, 13, 26)},
        "fehlender_wert_statt_signal_fortgeschrieben": {"tage_anders": int((fort != p).sum()), "sharpe": float(sharpe(ueber(fahren(fort * g, x, cash), cash)))},
        "zurueckstellen_kostet": {"signal": float(sharpe(ueber(fahren(p * g, x, cash, nachstellen=True), cash))), "immer": float(sharpe(ueber(fahren(g, x, cash, nachstellen=True), cash)))},
        "halbes_geld_ohne_taegliches_zurueckstellen": {"signal": float(sharpe(ueber(treiben(p * g, x, cash), cash))), "immer": float(sharpe(ueber(treiben(g, x, cash), cash)))},
        "vixm_erloes_ohne_zins": {"signal": float(sharpe(ueber(vm(p), cash))), "immer": float(sharpe(ueber(vm(e1), cash)))},
        "verzug_0_ohne_crash": float(sharpe(ueber(null[ohne], cash[ohne]))), "verzug_1_ohne_crash": float(sharpe(ueber(mit[ohne], cash[ohne]))),
        "verzug_0_am_crash": {str(d.date()): float(null[d]) for d in CRASH if d in null.index},
        "uhrzeit": uhrzeit(x, vix.reindex(ganz)), "schlechteste_tage": {str(d.date()): [float(mit[d]), float(x[d])] for d in mit.sort_values().index[:8]},
        "schlechteste_wochen": {str(d.end_time.date()): float(v) for d, v in a.sort_values().iloc[:5].items()}, "schiefe": [float(a.skew()), float(b.skew())], "kurtosis": [float(a.kurt()), float(b.kurt())],
        "je_jahr": {str(j): [float((1 + mit[kal.year == j]).prod() - 1), float((1 + immer[kal.year == j]).prod() - 1)] for j in sorted(set(kal.year))},
    }


def nachpruefung(s: pd.Series, r: dict[str, pd.Series], cash: pd.Series, g: pd.Series, vix: pd.Series, v3: pd.Series, ganz: pd.DatetimeIndex, spy: np.ndarray) -> dict:
    """Erst nach dem ersten Lauf ergänzt, um Auffälligkeiten zu messen. Ändert nichts am Urteil."""
    kal, eins = cash.index, pd.Series(1.0, cash.index)
    sh = lambda m: float(sharpe(ueber(m, cash)))
    q, p = (v3.reindex(ganz) / vix.reindex(ganz)), wirksam(s)[kal]
    sv = lambda x, **k: fahren(x * g, r["SVXY"], cash, **k)
    vm = lambda x, **k: fahren(-.5 * x, r["VIXM"], cash, **k)
    immer = ueber(sv(eins), cash).to_numpy()
    # 5.2.2018: Wie knapp war der Ausstieg, und was, wenn die Kurve am Freitag davor noch gestiegen wäre?
    s2 = s.copy()
    s2[pd.Timestamp("2018-02-02")] = 1.0
    knapp = sv(wirksam(s2)[kal])
    # Verzug 0 mit voller Prüfung, mit und ohne Absturz
    null = {}
    for v in (0, 2):
        m = sv(wirksam(s, v)[kal])
        y = ueber(m, cash).to_numpy()
        z = ziehen(y, immer)
        null[str(v)] = {"intervall": z["intervall"], "anteil_besser": z["anteil_besser"], **{k: w for k, w in regression(y, spy).items() if k in ("alpha", "t")}}
    ohne = kal[~kal.isin(CRASH)]
    y0, yi = (ueber(sv(x)[ohne], cash[ohne]).to_numpy() for x in (wirksam(s, 0)[kal], eins))
    null["0_ohne_crash"] = {"signal": float(sharpe(y0)), "immer": float(sharpe(yi)), "anteil_besser": ziehen(y0, yi)["anteil_besser"]}
    # Teils oder Kippt: Wie knapp, und hängt es an einer Lesart?
    mon = lambda x: (1 + x).groupby(x.index.to_period("M")).prod() - 1
    msh = lambda x: float((lambda e: e.mean() / e.std(ddof=1) * 12**.5)(mon(x) - mon(cash)))
    dsh = lambda x: float((x - cash).mean() / (x - cash).std(ddof=1) * 252**.5)
    paar = lambda f, **k: {"svxy": [f(sv(p, **k)), f(sv(eins, **k))], "vixm": [f(vm(p, **k)), f(vm(eins, **k))]}
    lesarten = {"regel": paar(sh), "monate": paar(msh), "tage": paar(dsh), "zurueckstellen_kostet": paar(sh, nachstellen=True), "vixm_ohne_leihe": paar(sh, leihe=0.0)} | {f"kosten_{c}bp": paar(sh, kosten=c * 1e-4) for c in (0, 2, 5, 8)}
    lang = {}
    for seed in range(101, 111):
        lang[seed] = ziehen(ueber(sv(p), cash).to_numpy(), immer, seed=seed)["intervall"][0]
    # Stehende Werte von VIX3M und einzelne Fondstage
    a3, a1 = v3.reindex(ganz), vix.reindex(ganz)
    steht = (a3.diff() == 0) & (a1.diff() != 0)
    s3 = s.where(~steht).ffill().fillna(0)
    dv = np.log(a1).diff()[kal]
    vx, rest = r["VIXY"], r["VIXM"] - np.polyval(np.polyfit(r["VIXY"], r["VIXM"], 1), r["VIXY"])
    zeile = lambda d: {"svxy": float(r["SVXY"][d]), "vixy": float(vx[d]), "vixm": float(r["VIXM"][d]), "spy": float(r["SPY"][d]), "vix_passt": bool(dv[d] * r["SVXY"][d] < 0)}
    return {
        "verhaeltnis_am_2_2_2018": float(q.get(pd.Timestamp("2018-02-02"), np.nan)), "ein_tag_spaeter_raus": {"sharpe": sh(knapp), "maxdd": tagesbild(knapp, cash)["maxdd"], "am_6_2_2018": float(knapp.get(CRASH[1], np.nan)), "rendite": tagesbild(knapp, cash)["rendite"]},
        "verzug": null, "lesarten": lesarten, "untere_grenze_zehn_startzahlen": [float(min(lang.values())), float(np.mean(list(lang.values()))), float(max(lang.values()))],
        "vix3m_steht_vix_nicht": {"tage": int(steht[kal].sum()), "davon_naeher_als_3_prozent": int((steht & ((q - 1).abs() < .03))[kal].sum()), "signal_anders": int((s3 != s)[kal].sum()), "sharpe_mit_vortagssignal": sh(sv(wirksam(s3)[kal]))},
        "grosse_tage": {str(d.date()): zeile(d) for d in r["SVXY"].abs().sort_values(ascending=False).index[:14]}, "tage_2026": {str(d.date()): zeile(d) for d in r["SVXY"][kal >= "2026-01-01"].abs().sort_values(ascending=False).index[:6]},
        "vixm_passt_nicht_zu_vixy": {str(d.date()): zeile(d) for d in rest.abs().sort_values(ascending=False).index[:8]},
        "verlust_durch_aussetzen": {"tage_aus": int((p == 0).sum()), "mittel_bp_svxy_an": float((g * (r["SVXY"] - cash))[p == 1].mean() * 1e4), "mittel_bp_svxy_aus": float((g * (r["SVXY"] - cash))[p == 0].mean() * 1e4), "mittel_bp_aus_ohne_6_2_2018": float((g * (r["SVXY"] - cash))[(p == 0) & (kal != CRASH[1])].mean() * 1e4)},
    }


def uhrzeit(x: pd.Series, vix: pd.Series) -> dict:
    """Holt der Fonds am Folgetag nach, was der VIX heute nach 16 Uhr noch machte? Vor und nach der Umstellung der Futures auf 16 Uhr (26.10.2020)."""
    d = np.log(vix).diff().reindex(x.index)
    k = {}
    for n, m in (("bis_23_10_2020", x.index < "2020-10-26"), ("ab_26_10_2020", x.index >= "2020-10-26")):
        k[n] = {"heute": float(x[m].corr(d[m])), "folgetag": float(x.shift(-1)[m].corr(d[m]))}
    return k


def treiben(w: pd.Series, r: pd.Series, cash: pd.Series, kosten: float = KOSTEN) -> pd.Series:
    """Wie fahren, aber das Gewicht wird nur gesetzt, wenn sich das Zielgewicht ändert, und läuft dazwischen mit dem Kurs mit."""
    ziel, x, c = w.to_numpy(), r.to_numpy(), cash.to_numpy()
    out, h, vor = np.empty(len(ziel)), 0.0, 0.0
    for t in range(len(ziel)):
        kost = 0.0
        if ziel[t] != vor:
            kost, h, vor = kosten * abs(ziel[t] - h), ziel[t], ziel[t]
        brutto = h * x[t] + (1 - h) * c[t]
        out[t] = (1 + brutto) * (1 - kost) - 1
        h = h * (1 + x[t]) / (1 + brutto)
    return pd.Series(out, w.index)


def kurven(reihen: dict[str, pd.Series]) -> dict:
    """Monatsenden, Start 100 am Ende des Vormonats."""
    erste = next(iter(reihen.values())).index[0].to_period("M") - 1
    return {"start": str(erste), "reihen": {n: [100.0] + [round(float(v), 1) for v in 100 * (1 + x).cumprod().groupby(x.index.to_period("M")).last()] for n, x in reihen.items()}}
