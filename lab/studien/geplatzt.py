"""Nr. 51, Geplatzter Deal: Wird man bezahlt, wenn man kauft, was Übernahme-Fonds loswerden müssen? Regeln in REGELN.md, Nr. 51.

Mitchell, Pedersen, Pulvino (2007), Gegenstimme Malmendier, Opp, Saidi (2016). Verträge und Kurse wie in Nr. 50 (`uebernahme`)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import werkzeug as w
from .uebernahme import FRISCH, UMSATZ, alles, saubern

STURZ, LEBT, STURZUMSATZ, ZURUECK, FENSTER = .10, .75, 3, .05, 230
HOECHSTENS = 1.10  # weit über dem Barpreis gehört der Vertrag nicht zu dieser Aktie oder ist längst überholt (Nachtrag 1)
HALTEN, KOSTEN, VOR, NACH = 20, .0025, 10, 60


def ereignis(c: pd.DataFrame, kal: pd.DatetimeIndex, kauf: pd.Timestamp, preis: float, sturz: float = STURZ, bis: pd.Timestamp | None = None) -> int | None:
    """Platz im Kalender: der erste Tag mit einem Sturz, der zählt. c: Schluss und Umsatz der Aktie."""
    a = kal.get_loc(kauf)
    t = kal[max(0, a - 25): a + FENSTER + 2]
    p, d = c["close"].reindex(t).to_numpy(float), c["dollar"].reindex(t).to_numpy(float)
    s = a - max(0, a - 25)
    for i in range(s + 1, min(s + FENSTER + 1, len(t) - 1)):
        if bis is not None and t[i] > bis:  # die Aktie ist verschwunden, das Kürzel gehört jemand anderem (Nachtrag 1)
            return None
        if not (p[i] <= (1 - sturz) * p[i - 1] and LEBT * preis <= p[i - 1] <= HOECHSTENS * preis):
            continue
        u = np.nanmedian(d[max(0, i - 20): i]) if np.isfinite(d[max(0, i - 20): i]).sum() >= 5 else np.nan
        if not (u >= UMSATZ and d[i] >= STURZUMSATZ * u):
            continue
        if p[i + 1] >= (1 - ZURUECK) * p[i - 1]:  # am nächsten Tag wieder da
            continue
        return a - s + i
    return None


def weg(c: pd.DataFrame, kal: pd.DatetimeIndex, i: int, bis: pd.Timestamp) -> np.ndarray:
    """Schlusskurse von zehn Tagen vor bis 61 Tage nach dem Sturz. Verschwindet die Aktie, gilt ihr letzter Kurs. Enden nur unsere Daten, bleibt es leer."""
    t = kal[max(0, i - VOR): i + NACH + 2]
    s = c["close"].reindex(t)
    da = np.flatnonzero(s.notna().to_numpy())
    p = s.ffill().to_numpy(float, copy=True)
    letzter = t[da[-1]]
    if letzter >= bis - pd.Timedelta(days=20):
        p[da[-1] + 1:] = np.nan
    aus = np.full(VOR + NACH + 2, np.nan)
    v = VOR - min(VOR, i)
    aus[v: v + len(p)] = p
    return aus


def sammeln(h: pd.DataFrame, k: dict[str, pd.DataFrame], kal: pd.DatetimeIndex, iwm: pd.Series, sturz: float = STURZ) -> pd.DataFrame:
    z, gesehen, m = [], set(), iwm.reindex(kal).ffill().to_numpy(float)
    for x in h[h["grund"] == ""].sort_values("tag").itertuples():
        c = k[x.sym]
        c = c.assign(close=saubern(c["close"]))
        i = ereignis(c, kal, x.kauf, x.preis, sturz, x.ende)
        if i is None or (x.sym, i) in gesehen:
            continue
        gesehen.add((x.sym, i))
        bis = min((x.tag + pd.Timedelta(days=400)).to_period("M").end_time.normalize(), kal[-1])
        p = weg(c, kal, i, bis)
        j = np.arange(i - VOR, i + NACH + 2)
        q = np.where((j >= 0) & (j < len(m)), m[np.clip(j, 0, len(m) - 1)], np.nan)
        u = c["dollar"].reindex(kal[max(0, i - 20): i])
        z.append({"sym": x.sym, "firma": x.firma, "form": x.form, "sturztag": kal[i], "sturz": float(p[VOR] / p[VOR - 1] - 1), "zum_preis": float(p[VOR] / x.preis), "umsatz": float(u.median()), "faktor": float(c["dollar"].get(kal[i], np.nan) / u.median()), "p": p, "m": q})
    return pd.DataFrame(z)


def handeln(e: pd.DataFrame, halten: int = HALTEN, verzug: int = 1, kosten: float = KOSTEN) -> pd.DataFrame:
    """Je Ereignis: Rendite nach Kosten, die des IWM und der Unterschied. Trades, für die unsere Daten nicht reichen, fallen heraus."""
    a, b = VOR + verzug, VOR + verzug + halten
    p, m = np.stack(e["p"].to_list()), np.stack(e["m"].to_list())
    r = p[:, b] * (1 - kosten) / (p[:, a] * (1 + kosten)) - 1
    f = m[:, b] / m[:, a] - 1
    d = e.drop(columns=["p", "m"]).assign(rendite=r, iwm=f, mehr=r - f)
    return d.dropna(subset=["mehr"])


def gruppen_t(x: pd.Series, gruppe: pd.Series) -> float:
    """t-Wert des Mittels, Trades derselben Gruppe dürfen zusammenhängen."""
    e = (x - x.mean()).groupby(gruppe.to_numpy()).sum()
    g = len(e)
    return float(x.mean() / (np.sqrt((e**2).sum() * g / (g - 1)) / len(x))) if g > 2 else float("nan")


def kenn(d: pd.DataFrame, spalte: str = "mehr") -> dict:
    x = d[spalte]
    if len(x) < 5:
        return {"n": int(len(x))}
    return {"n": int(len(x)), "mittel": float(x.mean()), "median": float(x.median()), "t": gruppen_t(x, d["sturztag"].dt.to_period("M").astype(str)), "besser": float((x > 0).mean()), "schwankung": float(x.std()), "bester": float(x.max()), "schlechtester": float(x.min())}


def auswerten(e: pd.DataFrame, mach=None) -> dict:
    d = handeln(e)
    alle, neu = kenn(d), kenn(d[d["sturztag"] >= FRISCH])
    eins, zwei = alle["mittel"] > 0 and alle["t"] >= 3, neu["mittel"] > 0 and neu["besser"] > .5
    urteil = "haelt" if eins and zwei else "teils" if alle["mittel"] > 0 and alle["t"] >= 2 else "kippt"
    varianten = {"Regel": alle} | {f"{h} Tage halten": kenn(handeln(e, halten=h)) for h in (1, 3, 5, 10, 40, 60)} | {
        {0: "Kauf am Tag des Sturzes", 3: "Kauf drei Tage danach", 5: "Kauf fünf Tage danach"}[v]: kenn(handeln(e, verzug=v)) for v in (0, 3, 5)} | {"Doppelte Kosten": kenn(handeln(e, kosten=2 * KOSTEN)), "Ohne Vergleich": kenn(d, "rendite"), "Ohne die fünf besten": kenn(d.drop(d["mehr"].nlargest(5).index))}
    for s in (.075, .15, .20):
        if mach is not None:
            varianten[f"Sturz ab {100 * s:g} %".replace(".", ",")] = kenn(handeln(mach(s)))
    klein = d["umsatz"] < d.groupby(d["sturztag"].dt.year)["umsatz"].transform("median")
    p, m = np.stack(e["p"].to_list()), np.stack(e["m"].to_list())
    rel, mrel = p / p[:, [VOR - 1]], m / m[:, [VOR - 1]]
    pfad = lambda s: {"aktie": np.nanmean(rel[s] - 1, axis=0).tolist(), "mehr": np.nanmean(rel[s] - mrel[s], axis=0).tolist(), "median": np.nanmedian(rel[s] - mrel[s], axis=0).tolist()}
    zeig = lambda x: [{**r, "sturztag": str(r["sturztag"].date())} for r in x[["sym", "firma", "sturztag", "sturz", "faktor", "zum_preis", "rendite", "mehr"]].to_dict("records")]
    frisch = (e["sturztag"] >= FRISCH).to_numpy()
    return {"urteil": urteil, "von": str(e["sturztag"].min().date()), "bis": str(e["sturztag"].max().date()), "fragen": [bool(eins), bool(zwei)], "alle": alle, "seit_2016": neu, "bis_2015": kenn(d[d["sturztag"] < FRISCH]), "varianten": varianten, "klein": kenn(d[klein]), "gross": kenn(d[~klein]),
            "sturz_median": float(e["sturz"].median()), "faktor_median": float(e["faktor"].median()), "zum_preis_median": float(e["zum_preis"].median()), "jahre": {str(j): {"n": int(len(x)), "mehr": float(x["mehr"].mean())} for j, x in d.groupby(d["sturztag"].dt.year)},
            "pfad": {"tage": list(range(-VOR, NACH + 2)), "alle": pfad(np.ones(len(e), bool)), "seit_2016": pfad(frisch), "bis_2015": pfad(~frisch)}, "trades": zeig(d.sort_values("sturztag"))}


def rechnen() -> dict:
    h, k, kal, zahlen = alles()
    iwm = w.yahoo("IWM")["Close"]
    mach = lambda s: sammeln(h, k, kal, iwm, s)
    return auswerten(mach(STURZ), mach) | {"deals": int((h["grund"] == "").sum()), "kursdaten_bis": zahlen["kursdaten_bis"]}
