"""Gegenrechnung zu Papierdepot, Teil 3 (kleine Aktien nach einem Sprung), nur nach REGELN.md geschrieben, ohne Blick in lab/spruenge.py.

Stufe 1 macht aus Minuten Tageswerte und legt sie ab. Stufe 2 sucht die Signale und führt das Depot Tag für Tag."""
from __future__ import annotations

import io
import json
import os
import re
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w
from lab.studien.ausbruch import FONDS, HALB
from lab.studien.eindeckung import KUERZEL, teile
from lab.studien.endspurt import DATEN, dateien

ABLAGE = w.ORT / "gegenspruenge_v1.parquet"
TAGE, PLAETZE, ANTEIL = 20, 20, 1 / 40
KOSTEN_AKTIE, KOSTEN_IWM = .0025, .0001
SEIT = pd.Timestamp("2022-01-01")


# --- Stufe 1 ---------------------------------------------------------------------------------------------------------

def tageswerte(d: pd.DataFrame) -> pd.DataFrame:
    """Minuten (ts in UTC) zu Tagen: erste Eröffnung, letzter Schluss, Umsatz im Hauptgeschäft und im ganzen Tag, erste und letzte Minute."""
    t = pd.to_datetime(d["ts"], utc=True).dt.tz_convert("America/New_York")
    m = (t.dt.hour * 60 + t.dt.minute).to_numpy()
    x = pd.DataFrame({"tag": t.dt.tz_localize(None).dt.normalize().to_numpy(), "m": m, "o": d["open"].to_numpy(float), "c": d["close"].to_numpy(float), "v": np.nan_to_num(d["volume"].to_numpy(float))})
    x = x.drop_duplicates(["tag", "m"]).sort_values(["tag", "m"], kind="stable")
    alle = x.groupby("tag")["v"].sum()
    # An halben Tagen endet das Hauptgeschäft um 13 Uhr
    zu = np.where(x["tag"].isin(HALB), 780, 960)
    x = x[(x["m"] >= 570) & (x["m"] < zu) & (x["o"] > 0) & (x["c"] > 0)]
    g = x.groupby("tag")
    aus = pd.DataFrame({"o": g["o"].first(), "c": g["c"].last(), "v": g["v"].sum(), "m0": g["m"].first(), "m1": g["m"].last()})
    aus["v_alle"] = alle.reindex(aus.index)
    return aus


def laden(auf: tuple[str, str]) -> pd.DataFrame:
    import requests

    sym, pfad = auf
    for versuch in range(7):
        try:
            r = requests.get(f"{DATEN}/resolve/main/{pfad}", timeout=300)
            r.raise_for_status()
            break
        except Exception:  # noqa: BLE001
            if versuch == 6:
                raise
            time.sleep(5 * 2**versuch)
    x = tageswerte(pd.read_parquet(io.BytesIO(r.content), columns=["ts", "open", "close", "volume"]))
    x = x[x.index >= "2015-12-01"].astype(np.float32).reset_index()
    x.insert(0, "sym", sym)
    return x


def stufe1() -> pd.DataFrame:
    if w.frisch(ABLAGE, 30):
        return pd.read_parquet(ABLAGE)
    mc = teile("market_cap", 4, ["date", "close", "market_cap", "symbol"])
    mc["date"] = pd.to_datetime(mc["date"])
    mc = mc.drop_duplicates(["date", "symbol"], keep="last")
    da = dateien()
    syms = [s for s in sorted(mc["symbol"].unique()) if re.match(KUERZEL, s) and s in da and s not in FONDS and s != "IWM"]
    t0, z = time.time(), []
    with ProcessPoolExecutor(max_workers=(os.cpu_count() or 2) + 1) as p:
        for i, x in enumerate(p.map(laden, [(s, da[s]) for s in ["IWM"] + syms], chunksize=4)):
            if len(x):
                z.append(x)
            if i % 400 == 0:
                print(i, "von", len(syms), round(time.time() - t0), "s", flush=True)
    x = pd.concat(z, ignore_index=True)
    x = x.merge(mc.rename(columns={"date": "tag", "symbol": "sym", "close": "roh", "market_cap": "wert"})[["tag", "sym", "roh", "wert"]], on=["tag", "sym"], how="left")
    x["roh"], x["wert"] = x["roh"].astype(np.float32), x["wert"].astype(np.float64)
    ABLAGE.parent.mkdir(parents=True, exist_ok=True)
    x.to_parquet(ABLAGE)
    return x


# --- Stufe 2: Signale ------------------------------------------------------------------------------------------------

def matrizen(x: pd.DataFrame) -> dict:
    """Tage mal Aktien. Handelstage sind die Tage, an denen der IWM gehandelt wurde."""
    iwm = x[x["sym"] == "IWM"].set_index("tag").sort_index()
    x = x[x["sym"] != "IWM"]
    tage = pd.DatetimeIndex(iwm.index)
    syms = np.array(sorted(x["sym"].unique()))
    x = x[x["tag"].isin(tage)]
    i, j = tage.get_indexer(x["tag"]), np.searchsorted(syms, x["sym"].to_numpy(str))
    m = {"tage": tage, "syms": syms, "iwm_o": iwm["o"].to_numpy(float), "iwm_c": iwm["c"].to_numpy(float)}
    for k in ("o", "c", "v", "v_alle", "m0", "roh", "wert"):
        a = np.full((len(tage), len(syms)), np.nan)
        a[i, j] = x[k].to_numpy(float)
        m[k] = a
    return m


def renditen(c: np.ndarray, roh: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Schluss zu Schluss seit dem letzten Tag mit Kurs. Laufen bereinigter und unbereinigter Kurs auseinander, war es ein Split
    (dann springt der unbereinigte) oder ein Datenfehler (dann springt der bereinigte). Es gilt der kleinere Sprung.
    Gibt log. Rendite, Split und Fehler zurück."""
    vor = pd.DataFrame(c).ffill().shift(1).to_numpy()
    # unbereinigter Kurs nur von denselben Tagen wie der bereinigte
    r2 = np.where(np.isfinite(c), roh, np.nan)
    vor2 = pd.DataFrame(np.where(np.isfinite(c), np.where(np.isfinite(roh), roh, -1.0), np.nan)).ffill().shift(1).to_numpy()
    with np.errstate(all="ignore"):
        a, b = np.log(c / vor), np.log(r2 / np.where(vor2 > 0, vor2, np.nan))
        anders = np.abs(a - b) > .03
        split = anders & (np.abs(b) > np.abs(a))
        fehler = anders & ~split
    return np.where(fehler, b, a), split, fehler


def signale(m: dict, umsatz: str = "v", halbe: bool = True, punkt: bool = False, luecke: float = .05, vielfach: float = 3, streng: bool = True, mindest: float = 5e5) -> pd.DataFrame:
    """Alle Zeilen (Tag, Aktie), die die Regel erfüllen, mit Umsatz im Vergleich zum Schnitt."""
    lr, split, fehler = m["lr"], m["split"], m["fehler"]
    v = m[umsatz]
    da = np.isfinite(m["c"])
    # Fenster über die letzten 14 Handelstage der Börse. Fehlt die Aktie an einem davon, gibt es kein Signal.
    schnitt = pd.DataFrame(np.where(da, v, np.nan)).rolling(14, min_periods=14).mean().shift(1).to_numpy()
    stoer = (split | fehler) if streng else split
    ruhig = pd.DataFrame(stoer.astype(float)).rolling(15, min_periods=15).max().to_numpy() == 0
    with np.errstate(all="ignore"):
        lue = m["o"] / m["c"] * np.exp(lr) - 1
        rel = v / schnitt
        ok = da & ruhig & (m["wert"] > 0) & (m["wert"] < 1e9) & (m["roh"] > 5) & (schnitt >= mindest) & (lue >= luecke) & (rel >= vielfach)
    if not halbe:
        ok &= ~m["tage"].isin(HALB)[:, None]
    if punkt:
        ok &= m["m0"] == 570
    t, j = np.nonzero(ok)
    return pd.DataFrame({"t": t, "j": j, "rel": rel[t, j], "luecke": lue[t, j]}).sort_values(["t", "rel"], ascending=[True, False], ignore_index=True)


# --- Stufe 2: Depot --------------------------------------------------------------------------------------------------

def depot(s: pd.DataFrame, m: dict, bremse: bool = True, wachsen: bool = True, plaetze: int = PLAETZE, gebuehr: float = 0.0) -> tuple[np.ndarray, pd.DataFrame, dict]:
    """Tag für Tag. Jede Position wird im Verhältnis zum Einstieg geführt: a für die Aktie, b für den IWM.
    gebuehr: Leihgebühr im Jahr, auf 102 % des Werts je Kalendertag durch 360."""
    T = len(m["tage"])
    kal = np.r_[np.diff(m["tage"].to_numpy()).astype("timedelta64[D]").astype(int), 1]
    je_tag = {t: g for t, g in s.groupby("t")}
    offen: list[dict] = []
    fertig, tag, kapital, zahl = [], np.zeros(T), 1.0, {"kein_platz": 0, "laeuft_schon": 0, "keine_eroeffnung": 0}

    def zu(p: dict, a: float, b: float, d: int, grund: str) -> float:
        g = -(a - p["a"]) + (b - p["b"]) - KOSTEN_AKTIE * a - KOSTEN_IWM * b
        p["summe"] += g
        fertig.append({"t": p["t"], "j": p["j"], "bis": d, "ergebnis": p["summe"], "aktie": a - 1, "iwm": b - 1, "hoechst": p["hoechst"], "grund": grund})
        return g * p["groesse"]

    for d in range(1, T):
        gewinn = 0.0
        # 1. Eröffnung: Notbremsen von gestern
        rest = []
        for p in offen:
            if p["raus"] and np.isfinite(m["c"][d, p["j"]]):
                j = p["j"]
                a = p["a"] * np.exp(m["lr"][d, j]) * m["o"][d, j] / m["c"][d, j]
                gewinn += zu(p, a, p["b"] * m["iwm_o"][d] / m["iwm_c"][d - 1], d, "bremse")
            else:
                rest.append(p)
        offen = rest
        # 2. Eröffnung: neue Trades aus den Signalen von gestern
        if d - 1 in je_tag:
            laeuft = {p["j"] for p in offen}
            for r in je_tag[d - 1].itertuples():
                if r.j in laeuft:
                    zahl["laeuft_schon"] += 1
                elif not np.isfinite(m["c"][d, r.j]):
                    zahl["keine_eroeffnung"] += 1
                elif len(offen) >= plaetze:
                    zahl["kein_platz"] += 1
                else:
                    offen.append({"t": d - 1, "j": r.j, "a": 1.0, "b": 1.0, "neu": True, "raus": False, "hoechst": 1.0, "summe": -KOSTEN_AKTIE - KOSTEN_IWM, "groesse": ANTEIL * (kapital if wachsen else 1.0)})
                    gewinn -= (KOSTEN_AKTIE + KOSTEN_IWM) * offen[-1]["groesse"]
        # 3. Schluss
        rest = []
        for p in offen:
            j = p["j"]
            c, da = m["c"][d, j], np.isfinite(m["c"][d, j])
            if p["neu"]:
                a, b = c / m["o"][d, j], m["iwm_c"][d] / m["iwm_o"][d]
                p["neu"] = False
            else:
                a, b = p["a"] * np.exp(m["lr"][d, j]) if da else p["a"], p["b"] * m["iwm_c"][d] / m["iwm_c"][d - 1]
            p["hoechst"] = max(p["hoechst"], a)
            if d >= p["t"] + TAGE:
                gewinn += zu(p, a, b, d, "zeit" if da else "zeit_ohne_kurs")
                continue
            g = -(a - p["a"]) + (b - p["b"]) - gebuehr * 1.02 * a * kal[d] / 360
            p["a"], p["b"], p["summe"] = a, b, p["summe"] + g
            p["raus"] = bremse and a >= 2
            gewinn += g * p["groesse"]
            rest.append(p)
        offen = rest
        tag[d] = gewinn / (kapital if wachsen else 1.0)
        kapital += gewinn
    tr = pd.DataFrame(fertig)
    return tag, tr, zahl | {"offen_am_ende": len(offen)}


def nw(x: np.ndarray, lags: int) -> tuple[float, float]:
    x = np.asarray(x, float)
    n, e = len(x), x - x.mean()
    s = e @ e / n
    for k in range(1, min(lags, n - 1) + 1):
        s += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / n
    return float(x.mean()), float(x.mean() / (s / n) ** .5) if s > 0 else float("nan")


def wald(mittel: float, schwankung: float, odds: float = 9, laeufe: int = 20000, seed: int = 3) -> dict:
    """Mittlere Dauer des Folgetests in Jahren: Formel von Wald und ausgewürfelt, wenn der Vorteil echt ist und wenn nichts da ist."""
    a = np.log(odds)
    schritt = mittel**2 / schwankung**2 / 2  # mittlerer Zuwachs je Tag, wenn der Vorteil echt ist
    irrtum = 1 / (1 + odds)
    aus = {"formel_jahre": float((1 - 2 * irrtum) * a / schritt / 252)}
    g = np.random.default_rng(seed)
    for n, wahr in (("echt", mittel), ("nichts", 0.0)):
        stand, dauer, ende = np.zeros(laeufe), np.zeros(laeufe), np.zeros(laeufe)
        lebt = np.ones(laeufe, bool)
        for k in range(1, 252 * 60):
            z = wahr + schwankung * g.standard_normal(int(lebt.sum()))
            stand[lebt] += (z * mittel - mittel**2 / 2) / schwankung**2
            raus = lebt & (np.abs(stand) >= a)
            dauer[raus], ende[raus] = k, np.sign(stand[raus])
            lebt &= ~raus
            if not lebt.any():
                break
        dauer[lebt] = 252 * 60
        aus[n] = {"mittel_jahre": float(dauer.mean() / 252), "median_jahre": float(np.median(dauer) / 252), "q90_jahre": float(np.quantile(dauer, .9) / 252), "belegt": float((ende > 0).mean())}
    return aus


def kennzahlen(tag: np.ndarray, tr: pd.DataFrame, m: dict, ab: pd.Timestamp, bis: pd.Timestamp | None = None) -> dict:
    tage = m["tage"]
    maske = (tage >= ab) & ((tage <= bis) if bis is not None else True) & (np.arange(len(tage)) >= 15)
    q = tag[maske]
    z = tr[maske[tr["t"].to_numpy()]] if len(tr) else tr
    e = z["ergebnis"].to_numpy(float)
    k = np.cumprod(1 + q)
    return {"von": str(tage[maske][0].date()), "bis": str(tage[maske][-1].date()), "tage": int(len(q)), "trades": int(len(z)), "je_trade": float(e.mean()), "median": float(np.median(e)), "treffer": float((e > 0).mean()), "schlimmster": float(e.min()),
            "bremsen": int((z["grund"] == "bremse").sum()), "tag_mittel_bp": float(q.mean() * 1e4), "tag_schwankung_bp": float(q.std(ddof=1) * 1e4), "jahr": float(q.mean() * 252), "jahr_schwankung": float(q.std(ddof=1) * 252**.5),
            "t": float(q.mean() / q.std(ddof=1) * len(q) ** .5), "t_nw40": nw(q, 40)[1], "rueckgang": float((k / np.maximum.accumulate(k) - 1).min())}


def auswerten(m: dict) -> dict:
    m["lr"], m["split"], m["fehler"] = renditen(m["c"], m["roh"])
    tage = m["tage"]
    ende21 = pd.Timestamp("2021-12-31")
    lesarten = {
        "haupt": ({}, {}), "festes_kapital": ({}, {"wachsen": False}), "ohne_bremse": ({}, {"bremse": False}), "ohne_halbe_tage": ({"halbe": False}, {}), "eroeffnung_930": ({"punkt": True}, {}),
        "umsatz_ganzer_tag": ({"umsatz": "v_alle"}, {}), "nur_split_sperrt": ({"streng": False}, {}), "ohne_platzgrenze": ({}, {"plaetze": 10**6}), "gebuehr_10": ({}, {"gebuehr": .10}), "gebuehr_20": ({}, {"gebuehr": .20}), "gebuehr_40": ({}, {"gebuehr": .40}),
        # Nach dem ersten Lauf ergänzt: Der Umsatz dieser Quelle liegt seit 2022 bei rund 70 % des Umsatzes aller Börsen (Gegenrechnung Nr. 49). Yahoo zählt alles.
        "mindestumsatz_350": ({"mindest": 3.5e5}, {}),
    }
    aus = {"lesarten": {}}
    for n, (a, b) in lesarten.items():
        s = signale(m, **a)
        tag, tr, zahl = depot(s, m, **b)
        aus["lesarten"][n] = {"signale": int(len(s)), "zahl": zahl, "seit2022": kennzahlen(tag, tr, m, SEIT), "bis2021": kennzahlen(tag, tr, m, tage[0], ende21),
                              "jahre": {str(y): {"summe": float(tag[tage.year == y].sum()), "gesamt": float(np.prod(1 + tag[tage.year == y]) - 1), "trades": int((tage[tr["t"]].year == y).sum())} for y in sorted(set(tage.year))}}
        if n == "haupt":
            haupt, th, sh = tr, tag, s
    k = aus["lesarten"]["haupt"]["seit2022"]
    aus["wald"] = wald(k["tag_mittel_bp"], k["tag_schwankung_bp"])
    # Wie oft kommt vor, was im laufenden Betrieb schwierig ist?
    neu = haupt[tage[haupt["t"]] >= SEIT]
    lauf = lambda x, was: sum(bool(m[was][r.t + 1:r.bis + 1, r.j].any()) for r in x.itertuples())
    fehlt = lambda x: sum(bool((~np.isfinite(m["c"][r.t + 1:r.bis + 1, r.j])).any()) for r in x.itertuples())
    aus["betrieb"] = {n: {"split_im_trade": lauf(x, "split"), "fehler_im_trade": lauf(x, "fehler"), "tag_ohne_kurs": fehlt(x), "ende_ohne_kurs": int((x["grund"] == "zeit_ohne_kurs").sum()), "ueber_verdoppelt": int((x["hoechst"] >= 2).sum())} for n, x in (("alle", haupt), ("seit2022", neu))}
    aus["betrieb"]["signaltage_seit2022"] = int(neu["t"].nunique())
    # Hängt es an wenigen Trades?
    e = np.sort(neu["ergebnis"].to_numpy(float))
    aus["wenige_trades"] = {"ohne_beste_5": float(e[:-5].mean()), "ohne_beste_20": float(e[:-20].mean()), "ohne_schlechteste_5": float(e[5:].mean()), "gestutzt_5": float(e[len(e) // 20:-(len(e) // 20)].mean()) if len(e) > 40 else None}
    rng, q = np.random.default_rng(1), th[tage >= SEIT]
    n, block = len(q), 40
    if n > 2 * block:
        a = rng.integers(0, n - block, (5000, n // block + 1))
        cs = np.r_[0, np.cumsum(q)]
        mm = (cs[a + block] - cs[a]).sum(axis=1) / (a.shape[1] * block)
        aus["blockwurf"] = {"anteil_ueber_null": float((mm > 0).mean()), "jahr_5": float(np.quantile(mm, .05) * 252), "jahr_95": float(np.quantile(mm, .95) * 252)}
    # Aktien und ihr Umsatz: Ist der Umsatz hier vergleichbar mit dem der Börsen?
    aus["trades"] = [[str(m["syms"][r.j]), str(tage[r.t].date()), round(float(r.ergebnis), 4), {"zeit": "z", "bremse": "b"}.get(r.grund, "o")] for r in haupt.itertuples()]
    aus["signale"] = [[str(m["syms"][r.j]), str(tage[r.t].date()), round(float(r.rel), 2), round(float(r.luecke), 4)] for r in sh.itertuples()]
    return aus


def vergleich(m: dict, meine: list) -> dict:
    """Erst nach dem ersten Lauf geschrieben: die Trades der Studie mit ihrem eigenen Code nachholen und Trade für Trade abgleichen.
    Dazu dieselbe Rechnung, ohne die Trades wegzulassen, in deren Laufzeit die Studie einen Datenfehler vermutet."""
    from lab import spruenge as sp
    from lab import sprungbasis as sb

    d, iwm = sb.alle()

    def lauf(d: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
        liste, wege = sb.rueckblick(d, iwm)
        x, trades = sp.depot(liste, wege, iwm.index[-1])
        return {(t["sym"], t["signal"]): t for t in trades if t["stand"] == "fertig"}, x[x.index <= iwm.index[-1]]

    a, xa = lauf(d)
    b, xb = lauf(d.assign(fehler=0.0))
    werte = lambda t, x: {n: {"trades": len(e), "je_trade": float(np.mean(e)), "schlimmster": float(np.min(e)), "tag_bp": float(q.mean() * 1e4), "schwankung_bp": float(q.std(ddof=1) * 1e4), "jahr": float(q.mean() * 252), "t": float(q.mean() / q.std(ddof=1) * len(q) ** .5), "bremsen": sum("bremse" in z for k, z in t.items() if (k[1] >= "2022") == (n == "seit2022"))}
                          for n, e, q in (("seit2022", [z["netto"] for k, z in t.items() if k[1] >= "2022"], x["netto"][x.index >= "2022-01-01"]), ("bis2021", [z["netto"] for k, z in t.items() if k[1] < "2022"], x["netto"][x.index < "2022-01-01"]))}
    aus = {"studie": werte(a, xa), "studie_ohne_weglassen": werte(b, xb), "jahre_ohne_weglassen": {str(j): float(q.sum()) for j, q in xb["netto"].groupby(xb.index.year)}}
    ich = {(t[0], t[1]): t[2] for t in meine}
    # Warum weggelassen: unbereinigter Kurs fehlt, zwei Kursniveaus, oder Kurs in einer Minute verdoppelt oder halbiert
    ti, ji = {str(x.date()): i for i, x in enumerate(m["tage"])}, {x: i for i, x in enumerate(m["syms"])}
    zeilen = {k: g.set_index("tag") for k, g in d[d["sym"].isin({k[0] for k in b} | {k[0] for k in ich})].groupby("sym", observed=True)}

    def grund(sym: str, tag: str) -> str:
        i, j = ti[tag], ji[sym]
        q = zeilen[sym].loc[m["tage"][i]:m["tage"][min(i + TAGE, len(m["tage"]) - 1)]]
        art = set()
        for t in q.index[1:][np.diff(q["fehler"].to_numpy()) > 0]:
            z = ti[str(t.date())]
            fehlt = ~np.isfinite(m["roh"][max(z - 1, 0):z + 1, j]).all()
            sprung = abs(np.log(q["f"][t] / q["f"].shift(1)[t]))
            art.add("minute" if not sprung > .03 else "roh_fehlt" if fehlt else "niveau")
        return "+".join(sorted(art)) or "keiner"

    weg = [(k, z["netto"], ich.get(k), grund(*k)) for k, z in b.items() if grund(*k) != "keiner"]
    aus["weggelassen"] = [[*k, round(x, 4), None if y is None else round(y, 4), g] for k, x, y, g in weg]
    beide = sorted(set(a) & set(ich))
    ab = np.array([a[k]["netto"] - ich[k] for k in beide])
    aus["abgleich"] = {"beide": len(beide), "nur_studie": len(set(a) - set(ich)), "nur_ich": len(set(ich) - set(a)), "abstand_mittel": float(ab.mean()), "abstand_median": float(np.median(np.abs(ab))), "ueber_2_prozent": int((np.abs(ab) > .02).sum()),
                       "groesste": [[*beide[i], round(a[beide[i]]["netto"], 4), round(ich[beide[i]], 4)] for i in np.argsort(-np.abs(ab))[:15]]}
    aus["nur_studie"] = [[*k, round(a[k]["netto"], 4)] for k in sorted(set(a) - set(ich), key=lambda k: k[1])]
    aus["nur_ich"] = [[*k, round(ich[k], 4), grund(*k)] for k in sorted(set(ich) - set(a), key=lambda k: k[1])]
    # Schlimmste Trades: Bestätigt der unbereinigte Kurs den Weg?
    aus["probe_wege"] = []
    for k in sorted(ich, key=lambda k: ich[k])[:14] + [x[0] for x in weg if x[2] is None][:6]:
        if k[0] not in ji:
            continue
        i, j = ti[k[1]], ji[k[0]]
        e = m["c"][i, j]
        s = slice(i, min(i + TAGE + 1, len(m["tage"])))
        aus["probe_wege"].append({"sym": k[0], "signal": k[1], "minuten": [round(float(v), 2) for v in m["c"][s, j] / e], "unbereinigt": [None if not np.isfinite(v) else round(float(v), 2) for v in m["roh"][s, j] / m["roh"][i, j]]})
    return aus


def rechnen() -> dict:
    m = matrizen(stufe1())
    print("Tage", m["tage"][0].date(), m["tage"][-1].date(), len(m["tage"]), "Aktien", len(m["syms"]), flush=True)
    voll = np.isfinite(m["c"]).sum(axis=1)
    gut = voll >= 500
    print("Tage mit unter 500 Aktien", [str(x.date()) for x in m["tage"][~gut]][:20], int((~gut).sum()), flush=True)
    for k in ("o", "c", "v", "v_alle", "m0", "roh", "wert"):
        m[k] = m[k][gut]
    m["iwm_o"], m["iwm_c"], m["tage"] = m["iwm_o"][gut], m["iwm_c"][gut], m["tage"][gut]
    with np.errstate(all="ignore"):
        print("Kurs ohne unbereinigten Schluss", float((np.isfinite(m["c"]) & ~np.isfinite(m["roh"])).sum() / np.isfinite(m["c"]).sum()), "letzter Tag mit Börsenwert", m["tage"][np.isfinite(m["wert"]).sum(axis=1) > 500][-1].date(), flush=True)
    aus = auswerten(m)
    aus["vergleich"] = vergleich(m, aus["trades"])
    print(json.dumps(w.rund({k: v for k, v in aus.items() if k not in ("trades", "signale")}, 6), ensure_ascii=False), flush=True)
    return {"urteil": None, "von": str(m["tage"][0].date()), "bis": str(m["tage"][-1].date()), "kriterien": [], "kennzahlen": aus, "bild": {}, "hinweise": ["Gegenrechnung, kein Urteil."]}
