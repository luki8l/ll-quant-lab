"""Studie 19: Hielten die Inflations-Tipps von 2021, als die Inflation wirklich kam? Regeln: REGELN.md, Nr. 19."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from lab.data import ROOT
from lab.studien import werkzeug as w

AB, STICHTAG = "2007-04-30", "2021-01-31"
KOERBE = {"rohstoffe": ["GSG", "DBC", "DJP"], "trend": ["AQMIX", "ASFYX", "PQTIX", "RYMFX", "WTMF", "DBMF"]}
EINZELN = {"aktien": "SPY", "staat": "IEF", "firmen": "LQD", "hochzins": "HYG", "energie": "XLE", "gold": "GLD", "tips": "TIP"}
PAPER = {"aktien": -.07, "staat": -.05, "depot": -.06, "firmen": -.07, "hochzins": -.07, "rohstoffe": .14, "trend": .25, "energie": .01, "gold": .13, "tips": .02}
VERLIERER, GEWINNER = ("aktien", "staat", "depot", "firmen", "hochzins"), ("rohstoffe", "trend", "energie", "gold", "tips")
ALTE_PHASEN = [("1941-04", "1942-05"), ("1946-03", "1947-03"), ("1950-08", "1951-02"), ("1966-02", "1970-01"), ("1972-07", "1974-12"), ("1977-02", "1980-03"), ("1987-02", "1990-11"), ("2007-09", "2008-07")]
MISCHUNG, ZIEL, SCHWELLE = range(0, 41, 5), .02, .05


# --- Daten --------------------------------------------------------------------------------------------------------------

def preise() -> pd.Series:
    """US-Verbraucherpreise am Monatsende, ohne Saisonbereinigung (CUUR0000SA0, bei FRED heißt die Reihe CPIAUCNS). Direkt vom Statistikamt BLS, je Abfrage zehn Jahre. Fehlende Monate gleichmäßig aufgefüllt."""
    s, heute = {}, pd.Timestamp.now().year
    for j in range(heute - heute % 10, 1919, -10):
        name = f"bls_cpi_{j}.json"
        d = json.loads(w.holen(f"https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0?startyear={j}&endyear={min(j + 9, heute)}", name, tage=5))
        if d.get("status") != "REQUEST_SUCCEEDED":
            (w.ORT / name).unlink()  # eine Absage nicht aufheben
            raise RuntimeError(f"BLS {j}: {d.get('message')}")
        for x in d["Results"]["series"][0]["data"]:
            if x["period"] != "M13" and x["value"] not in ("-", ""):
                s[pd.Timestamp(int(x["year"]), int(x["period"][1:]), 1) + pd.offsets.MonthEnd(0)] = float(x["value"])
    return np.exp(np.log(pd.Series(s).sort_index()).asfreq("ME").interpolate()).dropna()


def monatsrenditen(ticker: str, ende: pd.Timestamp) -> pd.Series:
    """Monatsrendite mit Ausschüttungen. Angefangene Monate am Anfang und am Ende fehlen."""
    c = w.yahoo(ticker)["Close"]
    m = c.resample("ME").last()
    return m.pct_change(fill_method=None)[1:].loc[:ende]


def laden() -> tuple[pd.DataFrame, pd.Series, dict]:
    cpi = preise()
    ende = min(cpi.index[-1], w.yahoo("SPY").index[-1] + pd.offsets.MonthEnd(-1) if not w.yahoo("SPY").index[-1].is_month_end else w.yahoo("SPY").index[-1])
    r = pd.DataFrame({k: monatsrenditen(t, ende) for k, t in (EINZELN | {"immobilien": "VNQ", "bitcoin": "BTC-USD"}).items()})
    koerbe, fehlt = {}, []
    for k, liste in KOERBE.items():
        teile = {}
        for t in liste:
            try:
                teile[t] = monatsrenditen(t, ende)
            except RuntimeError as e:
                fehlt.append(t)
                print(e)
        koerbe[k] = pd.DataFrame(teile)
        r[k] = koerbe[k].mean(axis=1)
    r["depot"] = .6 * r["aktien"] + .4 * r["staat"]
    r = r.loc[pd.Timestamp(AB) + pd.Timedelta(days=1):ende]
    return r, cpi, {"koerbe": koerbe, "fehlt": fehlt}


# --- Phasen und reale Renditen ------------------------------------------------------------------------------------------

def phasen(cpi: pd.Series) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Vom ersten Monat über 2 % bis zum Höhepunkt, wenn dazwischen 5 % erreicht werden, bevor die Rate wieder auf 2 % fällt."""
    j, aus, start = (cpi / cpi.shift(12) - 1).dropna(), [], None
    for t, x in pd.concat([j, pd.Series([-1.0], [j.index[-1] + pd.offsets.MonthEnd(1)])]).items():
        if x > ZIEL:
            start = start or t
        elif start is not None:
            teil = j[start:t]
            if teil.max() >= SCHWELLE:
                aus.append((start, teil.idxmax()))
            start = None
    return aus


def real(r: pd.Series | pd.DataFrame, cpi: pd.Series, von: pd.Timestamp, bis: pd.Timestamp):
    """Reale Gesamtrendite vom Ende des Vormonats von `von` bis Ende `bis`. Leer, wenn ein Monat fehlt."""
    t = r.loc[von:bis]
    n = (bis.year - von.year) * 12 + bis.month - von.month + 1
    teuer = cpi[bis] / cpi[von - pd.offsets.MonthEnd(1)]
    x = (1 + t).prod(min_count=n) / teuer - 1
    return x if len(t) == n else x * np.nan


def je_jahr(x, monate: int):
    return (1 + x) ** (12 / monate) - 1


def treffer(x: pd.Series) -> int:
    return int((x[list(VERLIERER)] < 0).sum() + (x[list(GEWINNER)] > 0).sum())


def rang(x: pd.Series) -> float:
    k = list(PAPER)
    return float(x[k].rank().corr(pd.Series(PAPER)[k].rank()))


def fenster(r: pd.DataFrame, cpi: pd.Series, n: int, ohne: tuple[pd.Timestamp, pd.Timestamp]) -> pd.DataFrame:
    """Alle Fenster mit n Monaten, die die Phase nicht berühren: Treffer und Rangkorrelation."""
    aus = []
    for i in range(len(r) - n + 1):
        von, bis = r.index[i], r.index[i + n - 1]
        if bis < ohne[0] or von > ohne[1]:
            x = real(r[list(PAPER)], cpi, von, bis)
            if x.notna().all():
                aus.append({"von": von, "treffer": treffer(x), "rang": rang(x)})
    return pd.DataFrame(aus)


def urteilen(retter: bool, opfer: bool, liste: bool) -> str:
    return "haelt" if retter and opfer and liste else "kippt" if not retter or not (opfer or liste) else "teils"


# --- Nur zur Ansicht ----------------------------------------------------------------------------------------------------

def versicherung(r: pd.DataFrame, cpi: pd.Series, phase: dict[str, tuple[pd.Timestamp, pd.Timestamp]]) -> list[dict]:
    """60/40, davon x % getauscht in halb Rohstoffe, halb Trendfolge. Real pro Jahr, ohne Kosten."""
    aus, teuer = [], (cpi / cpi.shift(1)).reindex(r.index)
    drin = pd.Series(False, r.index)
    for von, bis in phase.values():
        drin[von:bis] = True
    for p in MISCHUNG:
        x = (1 - p / 100) * r["depot"] + p / 200 * (r["rohstoffe"] + r["trend"])
        echt = (1 + x) / teuer
        rate = lambda m: float(echt[m].prod() ** (12 / m.sum()) - 1)
        stand = np.r_[1, (1 + x).cumprod()]
        aus.append({"anteil": p / 100, "ruhig": rate(~drin), "gesamt": rate(drin | ~drin), "schwankung": float(x.std(ddof=1) * 12**.5), "verlust": float((stand / np.maximum.accumulate(stand) - 1).min())}
                   | {k: float(real(x, cpi, *v)) for k, v in phase.items()})
    return aus


def unsere_fonds(cpi: pd.Series, von: pd.Timestamp, bis: pd.Timestamp) -> dict[str, float]:
    """Rücktest der Hauptversionen, Wochenstand, der dem jeweiligen Monatsende am nächsten liegt."""
    d = json.loads((ROOT / "app/public/live.json").read_text())
    tage, aus = pd.DatetimeIndex(d["wochen"]), {}
    for f, v in d["haupt"].items():
        s = pd.Series(d["fonds"][f][v]["nav"], tage, dtype=float).dropna()
        a, b = (s.iloc[s.index.get_indexer([t], method="nearest")[0]] for t in (von - pd.offsets.MonthEnd(1), bis))
        aus[f] = float(b / a / (cpi[bis] / cpi[von - pd.offsets.MonthEnd(1)]) - 1)
    return aus


def original(cpi: pd.Series) -> dict:
    """Gegenprobe mit Ken French: Aktienmarkt, Momentum und Energie in den acht alten Phasen und in der übrigen Zeit, real pro Jahr."""
    monat = lambda t: next(x for x in t.values() if len(x.index) and isinstance(x.index, pd.DatetimeIndex) and len(x) > 600) / 100
    f, m, i = (monat(w.french(n)) for n in ("F-F_Research_Data_Factors_CSV.zip", "F-F_Momentum_Factor_CSV.zip", "12_Industry_Portfolios_CSV.zip"))
    r = pd.DataFrame({"aktien": f["Mkt-RF"] + f["RF"], "momentum": m.iloc[:, 0] + f["RF"] - .02 / 12, "energie": i["Enrgy"]}).loc["1927-01-31":"2020-12-31"]
    teuer, drin = (cpi / cpi.shift(1)).reindex(r.index), pd.Series(False, r.index)
    for von, bis in ALTE_PHASEN:
        drin[von:bis] = True
    echt = (1 + r).div(teuer, axis=0)
    aus = {}
    for k in r:
        e = echt[k].dropna()
        d = drin[e.index]
        je = [float(e[von:bis].prod() - 1) for von, bis in ALTE_PHASEN]
        aus[k] = {"phasen": float(e[d].prod() ** (12 / d.sum()) - 1), "sonst": float(e[~d].prod() ** (12 / (~d).sum()) - 1), "treffer": float(np.mean(np.array(je) > 0)), "je_phase": je}
    return aus


def auswerten(r: pd.DataFrame, cpi: pd.Series, info: dict) -> dict:
    alle = phasen(cpi)
    von, bis = next(p for p in alle if p[0] > pd.Timestamp(STICHTAG))
    alt = next(p for p in alle if p[0] == pd.Timestamp("2007-09-30"))
    n = (bis.year - von.year) * 12 + bis.month - von.month + 1
    k = list(PAPER)
    x = real(r, cpi, von, bis)
    trend = info["koerbe"]["trend"]
    dabei = [t for t in trend if trend.loc[von:bis, t].notna().all()]
    assert x[k].notna().all() and len(dabei) >= 3, (x, dabei)
    f = fenster(r, cpi, n, (von, bis))
    tr, rk = treffer(x), rang(x)
    anteil = float((f.treffer >= tr).mean())
    retter, opfer, liste = bool(x["rohstoffe"] > 0 and x["trend"] > 0), bool((x[list(VERLIERER)] < 0).all()), bool(tr >= 8 and anteil <= .1)
    ohne_alt = f[f.von > alt[1]]  # die alte Phase kannte das Paper schon
    # 5 % erstmals veröffentlicht (auf eine Stelle gerundet): Die Zahl eines Monats kommt Mitte des nächsten, gekauft wird an dessen Ende
    jahr = (cpi / cpi.shift(12) - 1)
    bekannt = jahr[von:bis][lambda s: s.round(3) >= SCHWELLE].index[0] + pd.offsets.MonthEnd(1)
    spaet = real(r, cpi, bekannt + pd.offsets.MonthEnd(1), bis)
    danach = real(r, cpi, bis + pd.offsets.MonthEnd(1), bis + pd.offsets.MonthEnd(12))
    tab = {a: {"paper": PAPER.get(a), "real": float(x[a]), "pro_jahr": float(je_jahr(x[a], n)), "nominal": float((1 + x[a]) * cpi[bis] / cpi[von - pd.offsets.MonthEnd(1)] - 1), "alt": float(real(r[a], cpi, *alt)), "ab_bekannt": float(spaet[a]), "danach": float(danach[a])} for a in [*k, "immobilien", "bitcoin"]}
    return {
        "urteil": urteilen(retter, opfer, liste), "von": str(von.date())[:7], "bis": str(bis.date())[:7],
        "kriterien": [{"text": "Die Retter: Rohstoffe und Trendfolge schlagen die Inflation (schwächerer der beiden)", "wert": float(min(x["rohstoffe"], x["trend"])), "grenze": 0, "erfuellt": retter},
                      {"text": "Die Opfer: Alle fünf Verlierer liegen real im Minus (bester der fünf)", "wert": float(x[list(VERLIERER)].max()), "grenze": 0, "erfuellt": opfer},
                      {"text": "Mindestens acht von zehn Tipps stimmen, und höchstens 10 % aller anderen Fenster schaffen das auch", "wert": tr, "grenze": 8, "erfuellt": liste}],
        "kennzahlen": {"monate": n, "preise": float(cpi[bis] / cpi[von - pd.offsets.MonthEnd(1)] - 1), "spitze": float(jahr[bis]), "treffer": tr, "fenster": len(f), "fenster_so_gut": anteil, "fenster_ohne_alt": len(ohne_alt), "so_gut_ohne_alt": int((ohne_alt.treffer >= tr).sum()), "fenster_mittel": float(f.treffer.mean()), "rang": rk, "rang_so_gut": float((f.rang >= rk).mean()),
                       "bekannt": str(bekannt.date()), "alt": {"von": str(alt[0].date())[:7], "bis": str(alt[1].date())[:7], "monate": (alt[1].year - alt[0].year) * 12 + alt[1].month - alt[0].month + 1, "treffer": treffer(real(r, cpi, *alt)) if real(r[k], cpi, *alt).notna().all() else None},
                       "trendfonds": dabei, "rohstofffonds": list(info["koerbe"]["rohstoffe"].columns), "phasen": [[str(a.date())[:7], str(b.date())[:7]] for a, b in alle], "kurse_bis": str(r.index[-1].date())},
        "bild": {"anlagen": tab, "verteilung": f.treffer.value_counts().sort_index().to_dict(), "versicherung": versicherung(r, cpi, {"alt": alt, "neu": (von, bis)}), "fonds": unsere_fonds(cpi, von, bis), "original": original(cpi),
                 "einzelne": {t: float(real(d[t], cpi, von, bis)) for d in info["koerbe"].values() for t in d if d.loc[von:bis, t].notna().all()}, "rate": {"start": "2019-01", "werte": (jahr["2019-01":"2024-12"]).tolist()}},
        "hinweise": ([f"Yahoo liefert keine Kurse für {', '.join(info['fehlt'])}."] if info["fehlt"] else []) + ["Im Korb der Trendfolge stecken nur Fonds, die es heute noch gibt. Das macht die Zahl etwas zu schön."]}


def rechnen() -> dict:
    r, cpi, info = laden()
    print("Monate", len(r), r.index[0].date(), r.index[-1].date(), "erste Monate", {k: str(r[k].first_valid_index().date()) for k in r}, {t: str(v.first_valid_index().date()) for d in info["koerbe"].values() for t, v in d.items()})
    return auswerten(r, cpi, info)
