"""Gegenrechnung zu Nr. 46 (wmtrade), nur nach REGELN.md geschrieben."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from .gegensteuer import NAMEN, laden
from .werkzeug import holen

INDEX = {
    "Europa": {"Germany": "^GDAXI", "France": "^FCHI", "England": "^FTSE", "Spain": "^IBEX", "Italy": "FTSEMIB.MI", "Netherlands": "^AEX", "Belgium": "^BFX", "Portugal": "PSI20.LS", "Switzerland": "^SSMI", "Austria": "^ATX", "Denmark": "^OMXC25", "Sweden": "^OMX", "Norway": "OBX.OL", "Turkey": "XU100.IS", "Greece": "GD.AT", "Republic of Ireland": "^ISEQ", "South Africa": "^J203.JO"},
    "Amerika": {"Brazil": "^BVSP", "Mexico": "^MXX", "United States": "^GSPC", "Canada": "^GSPTSE", "Argentina": "ARGT", "Chile": "ECH", "Peru": "EPU"},
    "Asien": {"Japan": "^N225", "South Korea": "^KS11", "Australia": "^AXJO"},
}
RAUS = {"United States", "Canada"}
QUELLE = "https://raw.githubusercontent.com/martj42/international_results/master/"
TURNIERE = {"FIFA World Cup": "WM", "UEFA Euro": "EM", "Copa América": "Copa"}


def anzahl(art: str, jahr: int) -> int:
    return (32 if jahr >= 2026 else 16) if art == "WM" else (7 if jahr <= 2012 else 15) if art == "EM" else 8


def spiele() -> tuple[pd.DataFrame, pd.DataFrame]:
    """(K.-o.-Spiele, Gruppenspiele) mit Sieger und Verlierer."""
    d = pd.read_csv(io.BytesIO(holen(QUELLE + "results.csv", "gegen_results.csv")), parse_dates=["date"])
    s = pd.read_csv(io.BytesIO(holen(QUELLE + "shootouts.csv", "gegen_shootouts.csv")), parse_dates=["date"])
    d = d[d.tournament.isin(TURNIERE) & (d.date >= "2006-01-01")].dropna(subset=["home_score", "away_score"]).copy()
    d["art"], d["jahr"] = d.tournament.map(TURNIERE), d.date.dt.year
    elf = {(r.date, frozenset((r.home_team, r.away_team))): r.winner for r in s.itertuples()}
    d["elfer"] = [(r.date, frozenset((r.home_team, r.away_team))) in elf for r in d.itertuples()]
    d["sieger"] = [r.home_team if r.home_score > r.away_score else r.away_team if r.home_score < r.away_score else elf.get((r.date, frozenset((r.home_team, r.away_team)))) for r in d.itertuples()]
    d["verlierer"] = [None if pd.isna(r.sieger) else r.away_team if r.sieger == r.home_team else r.home_team for r in d.itertuples()]
    ko, gr = [], []
    for (art, jahr), g in d.groupby(["art", "jahr"]):
        g = g.sort_values("date", kind="stable")
        n = anzahl(art, jahr)
        k = g.tail(n).copy()
        gr.append(g.iloc[:-n])
        if art != "EM":  # Platz drei: beide Gegner haben in diesen letzten Spielen schon einmal verloren
            for i, r in k.iterrows():
                frueher = set(k[k.date < r.date].verlierer)
                if r.home_team in frueher and r.away_team in frueher:
                    k = k.drop(i)
        k["erwartet"] = n - (art != "EM")
        ko.append(k)
    return pd.concat(ko), pd.concat(gr)


def t_tag(x: pd.Series, tag: pd.Series, klein: bool = True) -> float:
    """t-Wert des Mittels, Fehler nach Handelstag gebündelt."""
    e = (x - x.mean()).groupby(tag.to_numpy()).sum()
    g, n = len(e), len(x)
    v = (e**2).sum() / n**2 * (g / (g - 1) if klein else 1)
    return float(x.mean() / v**.5)


def rechnen() -> dict:
    import traceback
    try:
        return _rechnen()
    except Exception:  # noqa: BLE001  sonst geht der Zwischenspeicher verloren und alles lädt neu
        return {"gegen": 46, "absturz": traceback.format_exc()}


def _rechnen() -> dict:
    ko, gr = spiele()
    region = {l: g for g, x in INDEX.items() for l in x}
    r, daten = {}, {}
    for g, x in INDEX.items():
        for l, tk in x.items():
            d = laden(tk)
            if d is None or len(d) < 500:
                daten[l] = {"ticker": tk, "von": None}
                continue
            s = d.TR.iloc[1:]
            s = s[s.index >= "2005-06-01"]
            daten[l] = {"ticker": tk, "name": NAMEN[tk].get("longName"), "von": str(d.index[0].date()), "bis": str(d.index[-1].date()), "tage_ab_2006": int((d.index >= "2006-01-01").sum()),
                        "groesste": float(s.abs().max()), "nulltage": int((s == 0).sum()), "luecke": int(pd.Series(d.index[d.index >= "2006-01-01"]).diff().dt.days.max())}
            r[l] = s
    R = pd.DataFrame(r)

    def ar(land: str, gegner: str, tag: pd.Timestamp) -> tuple[float, int]:
        z = R.loc[tag, [l for l in INDEX[region[land]] if l in R and l not in (land, gegner)]].dropna()
        return (float(R.at[tag, land] - z.mean()), len(z)) if len(z) else (np.nan, 0)

    def beob(k: pd.DataFrame, schieb=range(-5, 6)) -> pd.DataFrame:
        out = []
        for i, s in enumerate(k.itertuples()):
            for land, gegner in ((s.home_team, s.away_team), (s.away_team, s.home_team)):
                if land not in r or land in RAUS:
                    continue
                h = r[land].index
                p = h.searchsorted(s.date, side="right")
                if p >= len(h) or p < 1 or h[p] - s.date > pd.Timedelta(days=12):
                    continue
                a = {v_: ar(land, gegner, h[p + v_]) if 0 <= p + v_ < len(h) else (np.nan, 0) for v_ in schieb}
                out.append({"spiel": i, "datum": str(s.date.date()), "art": s.art, "jahr": s.jahr, "land": land, "gegner": gegner, "tag": str(h[p].date()), "elfer": s.elfer,
                            "diff": abs(s.home_score - s.away_score), "stand": f"{int(s.home_score)}:{int(s.away_score)}", "aus": "v" if s.verlierer == land else "s" if s.sieger == land else "u",
                            "roh": float(r[land].iloc[p]), "n": a[0][1] if 0 in a else 0, **{f"a{v}": a[v][0] for v in schieb}})
        x = pd.DataFrame(out)
        return x.dropna(subset=["a0"]) if "a0" in x else x

    b = beob(ko)
    v, s = b[b.aus == "v"], b[b.aus == "s"]
    paar = b.groupby("spiel").filter(lambda x: len(x) == 2)
    h = paar.groupby("spiel").agg(tag=("tag", "min"), a=("a0", "mean"), art=("art", "first"), jahr=("jahr", "first"))
    h["netto"] = -h.a - .001
    kurz = lambda x: {"n": len(x), "tage": int(x.tag.nunique()), "mittel": float(x.a0.mean()), "median": float(x.a0.median()), "t": t_tag(x.a0, x.tag), "t_ohne_korrektur": t_tag(x.a0, x.tag, False), "t_einfach": float(x.a0.mean() / x.a0.std() * len(x) ** .5)}

    # Falsche Tage: jeder echte Handelstag bekommt einen zufälligen Ersatz, 6 bis 60 Handelstage davor oder danach
    versatz = [k for k in range(-60, 61) if abs(k) > 5]
    f = beob(ko[ko.verlierer.isin(list(r))], versatz)
    f = f[f.aus == "v"]
    A, tage = f[[f"a{k}" for k in versatz]].to_numpy(), pd.factorize(f.tag)[0]
    rng = np.random.default_rng(45)
    zieh = rng.integers(0, len(versatz), (20000, tage.max() + 1))
    falsch = np.array([np.nanmean(A[np.arange(len(A)), z[tage]]) for z in zieh])
    hp = beob(ko, versatz)
    hp = hp[hp.spiel.isin(h.index)]
    H, ht = hp[[f"a{k}" for k in versatz]].to_numpy(), pd.factorize(hp.tag)[0]
    zieh = rng.integers(0, len(versatz), (20000, ht.max() + 1))
    falsch2 = np.array([-np.nanmean(H[np.arange(len(H)), z[ht]]) for z in zieh]) - .001

    sp = laden("^GSPC").Close
    alle = pd.concat([ko, gr])
    wm = {}
    for j in (2010, 2014, 2018, 2022, 2026):
        x = alle[(alle.art == "WM") & (alle.jahr == j)]
        wm[j] = float(sp[sp.index <= x.date.max()].iloc[-1] / sp[sp.index < x.date.min()].iloc[-1] - 1)
    bg = beob(gr, (0,))
    out = {"gegen": 46, "daten": daten, "spiele": {f"{a} {j}": [len(g), int(g.erwartet.iloc[0]), str(g.date.min().date()), str(g.date.max().date())] for (a, j), g in ko.groupby(["art", "jahr"])},
           "verlierer": kurz(v), "sieger": kurz(s), "handel": {"n": len(h), "mittel": float(h.netto.mean()), "median": float(h.netto.median()), "t": t_tag(h.netto, h.tag), "t_einfach": float(h.netto.mean() / h.netto.std() * len(h) ** .5)},
           "schieb_verlierer": {k: kurz(v.assign(a0=v[f"a{k}"]).dropna(subset=["a0"])) for k in range(-5, 6)}, "gruppe": {k: kurz(bg[bg.aus == k]) for k in "vsu"},
           "zufall": {"verlierer_mittel": float(falsch.mean()), "verlierer_sd": float(falsch.std()), "verlierer_p": float((falsch <= v.a0.mean()).mean()), "handel_mittel": float(falsch2.mean()), "handel_sd": float(falsch2.std()), "handel_p": float((falsch2 >= h.netto.mean()).mean())},
           "sp500": wm, "beob": b.assign(datum=b.datum).to_dict("records")}
    print({k: out[k] for k in ("spiele", "verlierer", "sieger", "handel", "zufall", "sp500")})
    return out
