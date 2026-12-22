"""Nr. 41 IBS ehrlich: Bleibt etwas übrig, wenn man sich vor dem Schluss entscheiden muss? Regeln in REGELN.md, Nr. 41, mit Nachtrag 1.

Fortsetzung von Nr. 36. Signal aus Minutenkursen (syncster-data, freie Sammlung auf Hugging Face), Renditen aus bereinigten
Tagesschlusskursen von Yahoo. Im Ergebnis nur Kennzahlen."""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from . import werkzeug as w
from .ibs import ETFS, KOSTEN, halten, tafel, werte
from .schlussdruck import KURZ, MINUTEN

ZEIT = 950  # 15:50 Uhr, Minuten seit Mitternacht
ZEITEN = {"15:00": 900, "15:30": 930, "15:45": 945, "15:50": 950, "15:55": 955}
MIN_KERZEN, ALT = 100, 10
SCHWELLE = (0.10, 0.90)
START, MIN_ETFS = pd.Timestamp("2016-01-01"), 10
HALB = set(KURZ) | {pd.Timestamp("2026-11-27"), pd.Timestamp("2026-12-24")}
KOSTEN_LISTE = {"k0": 0.0, "k1": 1e-4, "k2": 2e-4, "k5": KOSTEN}


def minuten(sym: str) -> pd.DataFrame:
    d = pd.read_parquet(io.BytesIO(w.holen(f"{MINUTEN}/{sym[0]}/{sym}.parquet", f"minuten_{sym}.parquet", tage=60)), columns=["ts", "open", "high", "low", "close"])
    t = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
    d["tag"], d["m"] = t.dt.tz_localize(None).dt.normalize(), t.dt.hour * 60 + t.dt.minute
    return d[(d["m"] >= 570) & (d["m"] < 960)].drop(columns="ts").sort_values(["tag", "m"]).reset_index(drop=True)


def ehrlich(d: pd.DataFrame, zeit: int) -> pd.Series:
    """IBS je Tag aus den Kerzen, die vor der Uhrzeit beginnen. Leer, wenn zu wenige Kerzen, letzte zu alt, halber Tag oder keine Spanne."""
    x = d[d["m"] < zeit]
    g = x.groupby("tag")
    k = pd.DataFrame({"kurs": g["close"].last(), "letzte": g["m"].last(), "n": g.size(), "h": g["high"].max(), "l": g["low"].min()})
    gut = (k["n"] >= MIN_KERZEN) & (k["letzte"] >= zeit - ALT) & (k["h"] > k["l"]) & ~k.index.isin(list(HALB))
    return ((k["kurs"] - k["l"]) / (k["h"] - k["l"])).clip(0, 1).where(gut)


def spaeter_kauf(d: pd.DataFrame, amtlich: pd.Series) -> pd.Series:
    """Schluss geteilt durch die Eröffnung der Kerze um 15:51 Uhr (oder der nächsten bis 15:55), minus eins. Schluss ist der amtliche von Yahoo,
    außer er liegt mehr als 1 % neben dem letzten Minutenkurs (Splits), dann der letzte Minutenkurs."""
    x = d[(d["m"] > ZEIT) & (d["m"] <= ZEIT + 5)].groupby("tag")["open"].first()
    letzter = d.groupby("tag")["close"].last()
    a = amtlich.reindex(letzter.index)
    ende = a.where((a / letzter - 1).abs() <= .01, letzter)
    return (ende / x - 1).dropna()


def zeitraum(ib: pd.DataFrame) -> tuple[pd.Timestamp, pd.Timestamp]:
    n = ib.notna().sum(axis=1)
    ok = n.index[(n >= MIN_ETFS) & (n.index >= START)]
    return ok[0], ok[-1]


def lauf(t: dict, ib: pd.DataFrame, von, bis, kosten: float, erster_tag: pd.DataFrame | None = None) -> pd.DataFrame:
    """Depot mit gegebenem IBS, von und bis sind der erste und letzte Signaltag. Der Verkauf kostet auch dann, wenn es für den ETF an diesem Tag
    kein Signal geben kann (Nachtrag 1). erster_tag: Rendite vom späteren Kauf bis zum Schluss desselben Tages, nur beim Einstieg."""
    c = t["c"][ETFS]
    i = c.index
    ib = ib.loc[von:bis].reindex(index=i, columns=ETFS)
    r = c.shift(-1) / c - 1
    dabei = r.notna() & ib.notna()
    if erster_tag is not None:
        dabei &= erster_tag.reindex_like(c).notna()
    pos = ((ib < SCHWELLE[0]) & dabei).astype(float)
    n = dabei.sum(axis=1)
    g = dabei.div(n.replace(0, np.nan), axis=0).fillna(0.0)
    vorher, g_vorher = pos.shift(1).fillna(0.0), g.shift(1).fillna(0.0)
    ein, aus = (pos - vorher).clip(lower=0), (vorher - pos).clip(lower=0)
    r = r.fillna(0.0)
    if erster_tag is not None:
        r = (1 + r) * (1 + (erster_tag.reindex_like(c).fillna(0.0) * ein)) - 1
    x = pd.DataFrame({"r": (g * pos * r).sum(axis=1) - kosten * ((g * ein).sum(axis=1) + (g_vorher * aus).sum(axis=1)), "einsatz": (g * pos).sum(axis=1)})
    x.index = list(i[1:]) + [pd.NaT]
    return x[x.index.notna() & (n > 0).to_numpy()]


def vergleich(t: dict, a: pd.DataFrame, b: pd.DataFrame, von, bis) -> dict:
    """a: perfekter IBS, b: ehrlicher IBS. Mittlere Rendite bis zum nächsten Schluss (Basispunkte), je nachdem, wer anschlägt."""
    r = (t["c"].shift(-1) / t["c"] - 1).loc[von:bis]
    a, b = a.reindex_like(r), b.reindex_like(r)
    ok = r.notna() & a.notna() & b.notna()
    sa, sb = (a < SCHWELLE[0]) & ok, (b < SCHWELLE[0]) & ok
    aus = {}
    for n, m in (("beide", sa & sb), ("nur_perfekt", sa & ~sb), ("nur_ehrlich", sb & ~sa), ("keiner", ok & ~sa & ~sb)):
        x = r.where(m).stack().dropna()
        aus[n] = {"tage": int(len(x)), "bp": float(x.mean() * 1e4) if len(x) else float("nan")}
    aus["treffer_ehrlich"] = float((sa & sb).values.sum() / max(sb.values.sum(), 1))
    aus["treffer_perfekt"] = float((sa & sb).values.sum() / max(sa.values.sum(), 1))
    return aus


def rechnen() -> dict:
    daten = {e: w.yahoo(e) for e in ETFS}
    t = tafel(daten)
    ib, spaet = {z: {} for z in ZEITEN}, {}
    for e in ETFS:
        d = minuten(e)
        for z, m in ZEITEN.items():
            ib[z][e] = ehrlich(d, m)
        spaet[e] = spaeter_kauf(d, w.yahoo(e, bereinigt=False)["Close"])
        print(e, d["tag"].min().date(), d["tag"].max().date(), int(ib["15:50"][e].notna().sum()), flush=True)
    ib = {z: pd.DataFrame(x)[ETFS] for z, x in ib.items()}
    haupt = ib["15:50"].where(t["c"].reindex(ib["15:50"].index)[ETFS].notna())
    von, bis = zeitraum(haupt)
    laeufe = {k: lauf(t, haupt, von, bis, kk) for k, kk in KOSTEN_LISTE.items()}
    tage = laeufe["k0"].index
    perfekt_ib = t["ibs"][ETFS].where(haupt.reindex(t["ibs"].index).notna())
    perfekt = {k: lauf(t, perfekt_ib, von, bis, kk) for k, kk in KOSTEN_LISTE.items()}
    bh = halten({"c": t["c"]}).reindex(tage).dropna()
    b = werte(bh)
    e0, e5 = werte(laeufe["k0"]["r"]), werte(laeufe["k5"]["r"])
    f1 = bool(e0["sharpe"] > b["sharpe"] and e0["t"] >= 2)
    f2 = bool(e5["sharpe"] > b["sharpe"] and e5["t"] >= 2)
    urteil = "haelt" if f1 and f2 else ("teils" if f1 else "kippt")
    umschlag = float((laeufe["k0"]["r"] - laeufe["k1"]["r"]).mean() / 1e-4)
    zeiten = {}
    for z in ZEITEN:
        zeiten[z] = {k: werte(lauf(t, ib[z], von, bis, KOSTEN_LISTE[k])["r"]) for k in ("k0", "k5")}
    # Kauf um 15:51 Uhr: beim Einstieg kommt die Rendite bis zum Schluss desselben Tages dazu
    sp = pd.DataFrame(spaet).reindex(index=t["c"].index, columns=ETFS)
    k1551 = {k: werte(lauf(t, haupt, von, bis, kk, sp)["r"]) for k, kk in KOSTEN_LISTE.items()}
    ohne20 = lambda x: x[x.index.year != 2020]
    jahre = {str(j): {"ehrlich": float((1 + laeufe["k0"]["r"][tage.year == j]).prod() - 1), "ehrlich_kosten": float((1 + laeufe["k5"]["r"][tage.year == j]).prod() - 1),
                      "perfekt": float((1 + perfekt["k0"]["r"][perfekt["k0"].index.year == j]).prod() - 1), "halten": float((1 + bh[bh.index.year == j]).prod() - 1)} for j in sorted(set(tage.year))}
    return {
        "urteil": urteil, "von": str(tage[0].date()), "bis": str(tage[-1].date()),
        "kriterien": [
            {"text": f"Ehrlich um 15:50 Uhr, ohne Kosten: höheres Sharpe-Verhältnis als Halten und t ≥ 2 (t = {e0['t']:.2f})".replace(".", ","), "wert": e0["sharpe"], "grenze": b["sharpe"], "erfuellt": f1},
            {"text": f"Dasselbe mit 5 Basispunkten pro Weg (t = {e5['t']:.2f})".replace(".", ","), "wert": e5["sharpe"], "grenze": b["sharpe"], "erfuellt": f2},
        ],
        "kennzahlen": {"ehrlich": {k: werte(x["r"]) for k, x in laeufe.items()}, "perfekt": {k: werte(x["r"]) for k, x in perfekt.items()}, "halten": b,
                       "anteil_gewinn": float(laeufe["k0"]["r"].mean() / perfekt["k0"]["r"].mean()), "schwelle_bp": float(laeufe["k0"]["r"].mean() / umschlag * 1e4) if umschlag else None,
                       "umschlag_jahr": umschlag * 252, "einsatz": float(laeufe["k0"]["einsatz"].mean()), "tage_dabei": float((laeufe["k0"]["einsatz"] > 0).mean()),
                       "vergleich": vergleich(t, perfekt_ib, haupt, von, bis), "zeiten": zeiten, "kauf_1551": k1551,
                       "ohne_2020": {"ehrlich": {k: werte(ohne20(x["r"])) for k, x in laeufe.items()}, "halten": werte(ohne20(bh))},
                       "etfs_mittel": float(haupt.loc[von:bis].notna().sum(axis=1).replace(0, np.nan).mean())},
        "bild": {"jahre": jahre},
        "hinweise": ["Nur Kennzahlen, keine Kurse oder Reihen.", "Die Schlussauktion kann vom letzten Minutenkurs abweichen. Gerechnet wird mit dem amtlichen Schluss von Yahoo."],
    }
