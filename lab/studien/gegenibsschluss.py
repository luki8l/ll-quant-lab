"""Gegenrechnung zu Nr. 41 (`ibsschluss`), nur nach REGELN.md. Aus dem Werkzeug kommen nur die Lader, alles andere ist hier neu geschrieben.

Vorab entschieden, wo die Regel offen ist:
- Handelstage sind die Tage, an denen QQQ bei Yahoo einen Schluss hat. „Nächster Handelstag“ ist der nächste Tag dieser Liste, nichts wird aufgefüllt.
- Halbe Tage stehen als Börsenkalender im Code, weil es nachbörslich auch nach 13 Uhr noch Kerzen geben kann.
- Hoch gleich Tief bis zur Entscheidung: kein Signal möglich, der ETF zählt an dem Tag nicht mit (wie im Nachtrag zu Nr. 36).
- Kosten: Kauf und Verkauf werden beide in dem Zeitraum gebucht, in dem die Position gehalten wird. Fällt das Signal am halben Tag weg, wird dort verkauft.
- Tage ohne einen einzigen möglichen ETF fehlen in der Reihe, auch beim Kaufen und Halten.
- Jahre und „ohne 2020“ nach dem Tag, an dem die Rendite anfällt (Tag t+1).
- Kurs um 15:51 Uhr: Schluss der letzten Kerze, die vor 15:51 Uhr beginnt. Er gilt nur für neue Käufe, der Verkauf bleibt beim Schluss.
"""
from __future__ import annotations

import io

import numpy as np
import pandas as pd

from .werkzeug import holen, yahoo

ETFS = "QQQ IWM EWJ EWH FXI EWU EWG EWQ EWP EWA EPI EWD EWS EWI EWY".split()
URL = "https://huggingface.co/datasets/syncster-data/historical-market-data/resolve/main/data/stocks/1m/{}/{}.parquet"
AUF, ZU, WAHL = 570, 960, 950  # Minuten seit Mitternacht in New York
ZEITEN = {"15:00": 900, "15:30": 930, "15:45": 945, "15:50": WAHL, "15:55": 955}
MIND = 10
SPLITS = np.array([.1, .125, .2, .25, 1 / 3, .5, 1, 2, 3, 4, 5, 8, 10])


# --- Kalender ----------------------------------------------------------------------------------------------------------

def halbe_tage(von: int = 2015, bis: int = 2027) -> pd.DatetimeIndex:
    """NYSE schließt um 13 Uhr: Freitag nach Thanksgiving, 24.12. (Mo bis Do), 3.7. (Mo bis Do)."""
    out = []
    for j in range(von, bis + 1):
        nov = pd.date_range(f"{j}-11-01", f"{j}-11-30")
        out.append(nov[nov.dayofweek == 3][3] + pd.Timedelta(days=1))
        out += [d for d in (pd.Timestamp(j, 7, 3), pd.Timestamp(j, 12, 24)) if d.dayofweek < 4]
    return pd.DatetimeIndex(sorted(out))


def jahreszeit(tage: pd.DatetimeIndex) -> np.ndarray:
    """Sommer, Winter oder die Wochen, in denen die USA und Europa verschieden umgestellt haben."""
    mittag = tage + pd.Timedelta(hours=12)
    us = np.array([t.utcoffset().total_seconds() / 3600 for t in mittag.tz_localize("America/New_York")]) == -4
    eu = np.array([t.utcoffset().total_seconds() / 3600 for t in mittag.tz_localize("Europe/London")]) == 1
    return np.where(us & eu, "sommer", np.where(us | eu, "dazwischen", "winter"))


# --- Minutenkurse ------------------------------------------------------------------------------------------------------

def minuten(roh: bytes) -> pd.DataFrame:
    """Kerzen mit New Yorker Tag und Minute. Vor- und Nachbörse bleiben hier noch drin."""
    m = pd.read_parquet(io.BytesIO(roh), columns=["ts", "open", "high", "low", "close"])
    typ = str(m["ts"].dtype)
    m["ts"] = pd.to_datetime(m["ts"], utc=True)
    n0 = len(m)
    m = m.dropna().drop_duplicates("ts", keep="last").sort_values("ts")
    ny = m["ts"].dt.tz_convert("America/New_York").dt.tz_localize(None)
    m["tag"], m["min"] = ny.dt.normalize(), ny.dt.hour * 60 + ny.dt.minute
    m.attrs = {"typ": typ, "zeilen": n0, "weg": n0 - len(m)}
    return m.drop(columns="ts")


def stand(k: pd.DataFrame, uhr: int) -> pd.DataFrame:
    """Was man um `uhr` weiß: nur Kerzen ab 9:30, die vor `uhr` beginnen."""
    g = k[(k["min"] >= AUF) & (k["min"] < uhr)].groupby("tag")
    s = g.agg(n=("close", "size"), hoch=("high", "max"), tief=("low", "min"), zuletzt=("min", "last"), kurs=("close", "last"))
    spanne = s["hoch"] - s["tief"]
    s["ibs"] = ((s["kurs"] - s["tief"]) / spanne).where(spanne > 0)
    s["ok"] = (s["n"] >= 100) & (s["zuletzt"] >= uhr - 10) & s["ibs"].notna()
    return s


# --- Depot und Kennzahlen ----------------------------------------------------------------------------------------------

def reihe(ok: pd.DataFrame, sig: pd.DataFrame, r: pd.DataFrame, bp: float, r_neu: pd.DataFrame | None = None, spaeter: bool = False) -> pd.DataFrame:
    """Zeile = Signaltag t, Rendite von Schluss t bis Schluss t+1. Alle Tafeln liegen auf dem vollen Handelskalender.

    r_neu: Rendite für neu gekaufte ETFs, wenn der Kauf nicht zum Schluss kommt. spaeter: Verkaufskosten erst am Tag nach dem Verkauf.
    """
    o, s = ok.to_numpy(bool), ok.to_numpy(bool) & sig.to_numpy(bool)
    x = np.where(o, r.to_numpy(float), 0.0)
    n = o.sum(1)
    anteil = np.divide(1.0, n, out=np.zeros(len(n)), where=n > 0)
    leer = np.zeros((1, s.shape[1]), bool)
    kauf, verkauf = s & ~np.vstack([leer, s[:-1]]), s & ~np.vstack([s[1:], leer])
    if r_neu is not None:
        x = np.where(kauf, r_neu.to_numpy(float), x)
    brutto = (s * x).sum(1) * anteil
    ku, vu = kauf.sum(1) * anteil, verkauf.sum(1) * anteil
    if spaeter:
        offen, neu = 0.0, np.zeros(len(vu))
        for t in range(1, len(vu)):
            offen += vu[t - 1]
            if n[t]:
                neu[t], offen = offen, 0.0
        vu = neu
    d = pd.DataFrame({"r": brutto - bp / 1e4 * (ku + vu), "umsatz": ku + vu, "einsatz": s.sum(1) * anteil, "n": n}, ok.index)
    return d[n > 0]


def nw_t(x: np.ndarray, lags: int = 6) -> float:
    """Newey-West über die Autokovarianzen aus einer Faltung."""
    x = np.asarray(x, float)
    e, n = x - x.mean(), len(x)
    g = np.correlate(e, e, "full")[n - 1 - lags:n + lags] / n
    kern = 1 - np.abs(np.arange(-lags, lags + 1)) / (lags + 1)
    return float(x.mean() / np.sqrt(kern @ g / n))


def zahlen(x: pd.Series) -> dict:
    x = x.to_numpy(float)
    nav = np.concatenate([[1.0], np.cumprod(1 + x)])
    return {"sharpe": float(np.mean(x) / np.std(x, ddof=1) * np.sqrt(252)), "t": nw_t(x), "rendite": float(nav[-1] ** (252 / len(x)) - 1),
            "mittel_bp": float(np.mean(x) * 1e4), "maxverlust": float((nav / np.maximum.accumulate(nav) - 1).min()), "tage": len(x)}


def zelle(r: pd.DataFrame, maske: np.ndarray) -> dict:
    """Mittlere Rendite der ETF-Tage in der Maske, Fehler nach Tagen gebündelt."""
    x, tag = r.to_numpy(float)[maske], np.nonzero(maske)[0]
    if len(x) < 2:
        return {"n": len(x), "mittel_bp": float(x.mean() * 1e4) if len(x) else None}
    b = pd.Series(x - x.mean()).groupby(tag).sum().to_numpy()
    return {"n": len(x), "mittel_bp": float(x.mean() * 1e4), "t": float(x.mean() / (np.sqrt((b**2).sum()) / len(x)))}


# --- Datenprüfung ------------------------------------------------------------------------------------------------------

def bp_median(a: pd.Series, b: pd.Series) -> float:
    return float(((a / b - 1).abs() * 1e4).median())


def pruefen(k: pd.DataFrame, roh: pd.DataFrame, f: pd.Series) -> dict:
    """Passen Uhrzeit und Kurse der Kerzen zu den unbereinigten Tageskursen von Yahoo? roh ist schon auf die Skala der Minuten gebracht."""
    halb = halbe_tage()
    tage = roh.index.intersection(k["tag"].unique()).difference(halb)
    tage = tage[tage >= "2016-01-01"]
    zeit = pd.Series(jahreszeit(tage), tage)
    aus: dict = {"auf": {}, "zu": {}}
    for was, spalte, minutenliste in (("auf", "open", (510, 569, 570, 571, 630)), ("zu", "close", (899, 958, 959, 960, 1019))):
        soll = roh["Open" if was == "auf" else "Close"]
        for m in minutenliste:
            s = k[k["min"] == m].set_index("tag")[spalte].reindex(tage)
            aus[was][f"{m // 60}:{m % 60:02d}"] = {z: bp_median(s[zeit == z], soll.reindex(tage)[zeit == z]) for z in ("sommer", "winter", "dazwischen")}
    s = stand(k, ZU).reindex(tage)
    q = roh.reindex(tage)
    for a, b in (("hoch", "High"), ("tief", "Low"), ("kurs", "Close")):
        d = (s[a] / q[b] - 1) * 1e4
        aus[a] = {"median_bp": float(d.abs().median()), "bis5bp": float((d.abs().dropna() <= 5).mean()), "ueber50bp": float((d.abs().dropna() > 50).mean()), "schief_bp": float(d.median())}
    aus["hoch_zu_hoch"] = float((s["hoch"] > q["High"] * 1.0005).mean())
    aus["tief_zu_tief"] = float((s["tief"] < q["Low"] * .9995).mean())
    vor = k["min"].lt(AUF).mean(), k["min"].ge(ZU).mean()
    aus |= {"vorboerse": float(vor[0]), "nachboerse": float(vor[1]), "skalen": {str(round(float(a), 3)): int(b) for a, b in f.reindex(tage).value_counts(dropna=False).items()}}
    h = k[k["tag"].isin(halb) & (k["tag"] >= "2016-01-01") & k["min"].between(AUF, ZU - 1)].groupby("tag")["min"].agg(["max", "size"])
    aus["halbe"] = {"tage": len(h), "kerze_nach_13": int((h["max"] >= 780).sum()), "waeren_um_1550_dabei": int(stand(k[k["tag"].isin(halb)], WAHL)["ok"].sum())}
    return aus


def skala(minute: pd.Series, y: pd.Series) -> pd.Series:
    """Ganzer Splitfaktor zwischen Minuten- und Tageskurs, leer, wenn keiner auf 3 % passt."""
    q = (minute / y).dropna()
    nah = SPLITS[np.abs(np.log(q.to_numpy()[:, None] / SPLITS)).argmin(1)]
    return pd.Series(np.where(np.abs(q / nah - 1) < .03, nah, np.nan), q.index)


# --- Abgleich mit dem Lab, erst nach dem ersten Lauf ergänzt. Die Zahlen oben ändern sich dadurch nicht. ---------------------

def kosten_verloren(ok: np.ndarray, s: np.ndarray, r: np.ndarray, bp: float) -> tuple[np.ndarray, int]:
    """Wie im Lab: gehandelt wird am Tag t mit dem Anteil von t. Fehlt der ETF an t, kostet sein Verkauf nichts. Dazu die Zahl dieser Verkäufe."""
    n = ok.sum(1)
    w = ok / np.maximum(n, 1)[:, None]
    vor = np.vstack([np.zeros((1, s.shape[1]), bool), s[:-1]])
    x = (w * np.where(s, r, 0)).sum(1) - bp / 1e4 * (w * (s != vor)).sum(1)
    return x[n > 0], int((vor & ~ok).sum())


def abgleich(ok: pd.DataFrame, sig: pd.DataFrame, r: pd.DataFrame, danach: pd.Series, r_auf: pd.DataFrame, halten: pd.Series) -> dict:
    """Jede Abweichung einzeln mit den Annahmen des Labs nachgestellt."""
    o, x = ok.to_numpy(bool), r.to_numpy(float)
    s = o & sig.to_numpy(bool)
    tag = pd.DatetimeIndex(danach.loc[ok.index[o.any(1)]])
    aus: dict = {}
    for b in (1, 5):
        y, n = kosten_verloren(o, s, x, b)
        aus[f"kosten_wie_lab_{b}"] = zahlen(pd.Series(y, tag)) | {"verkaeufe_ohne_kosten": n}
    alle = r.loc[o.any(1)].mean(axis=1).set_axis(tag)
    aus["halten_alle_etfs"] = zahlen(alle)
    aus["halten_alle_etfs_ohne2020"] = zahlen(alle[alle.index.year != 2020])
    # Kauf 15:51 wie im Lab: täglich rein und raus, Eröffnung der Kerze ab 15:51, Weg bis zur letzten Minutenkerze
    o2 = o & r_auf.notna().to_numpy()
    n2 = o2.sum(1)
    for b in (0, 5):
        y = np.where(s & o2, r_auf.fillna(0).to_numpy() - 2 * b / 1e4, 0).sum(1)[n2 > 0] / n2[n2 > 0]
        aus[f"kauf1551_wie_lab_{b}"] = zahlen(pd.Series(y))
    vor = np.vstack([np.zeros((1, s.shape[1]), bool), s[:-1]])
    aus["signale_mit_signal_am_vortag"] = float((s & vor).sum() / s.sum())
    # Dünne Tage
    n = o.sum(1)
    d = pd.DataFrame({"etfs": n, "signale": s.sum(1), "r_bp": np.where(s, x, 0).sum(1) / np.maximum(n, 1) * 1e4, "halten_bp": np.where(o, x, 0).sum(1) / np.maximum(n, 1) * 1e4}, ok.index)
    d = d[(n > 0) & (n < MIND)]
    aus["duenne_tage"] = {str(i.date()): {k: float(v) for k, v in z.items()} for i, z in d.iterrows()}
    dick = ok & (n >= MIND)[:, None]
    for b in (0, 5):
        aus[f"ohne_duenne_tage_{b}"] = zahlen(reihe(dick, sig, r, b)["r"])
    aus["halten_ohne_duenne_tage"] = zahlen(reihe(dick, sig | True, r, 0)["r"])
    # Bis zu welchen Kosten gilt „höheres Sharpe-Verhältnis als Halten und t >= 2“?
    for name, h in (("gleiche_etf_tage", zahlen(halten)["sharpe"]), ("alle_etfs", zahlen(alle)["sharpe"])):
        gut = [b for b in np.arange(0, 5.01, .1) if (z := zahlen(reihe(ok, sig, r, b)["r"]))["sharpe"] > h and z["t"] >= 2]
        aus[f"kosten_bis_{name}"] = float(max(gut)) if gut else None
    return aus


# --- Studie ------------------------------------------------------------------------------------------------------------

def rechnen() -> dict:
    kal = yahoo("QQQ")["Close"].dropna().index
    kal = kal[kal >= "2015-12-01"]
    halb = pd.Series(kal.isin(halbe_tage()), kal)
    st: dict = {u: {} for u in [*ZEITEN.values(), 951, ZU]}
    y, skalen, pruef, umfang, auf951 = {}, {}, {}, {}, {}
    for e in ETFS:
        k = minuten(holen(URL.format(e[0], e), f"gegen41_{e}.parquet", tage=30))
        a951 = k[k["min"].between(951, 955)].groupby("tag")["open"].first()
        auf951[e] = stand(k, ZU)["kurs"].reindex(kal) / a951.reindex(kal)
        umfang[e] = {"von": str(k["tag"].min().date()), "bis": str(k["tag"].max().date())} | k.attrs
        for u in st:
            st[u][e] = stand(k, u).reindex(kal)
        y[e] = yahoo(e).reindex(kal)
        roh = yahoo(e, False)
        voll = stand(k, ZU)["kurs"]
        skalen[e] = skala(voll, roh["Close"])
        pruef[e] = pruefen(k, roh.mul(skalen[e].reindex(roh.index), axis=0), skalen[e])
        skalen[e] = (voll.reindex(kal), roh["Close"].reindex(kal) * skalen[e].reindex(kal))
        print(e, umfang[e], flush=True)

    tafel = lambda u, sp: pd.DataFrame({e: st[u][e][sp] for e in ETFS})
    c = pd.DataFrame({e: y[e]["Close"] for e in ETFS})
    r = c.shift(-1) / c - 1

    def moeglich(u: int) -> pd.DataFrame:
        return tafel(u, "ok").eq(True) & r.notna() & ~np.broadcast_to(halb.to_numpy()[:, None], r.shape)

    def ab_start(ok: pd.DataFrame) -> pd.Timestamp:
        return ok.index[(ok.index >= "2016-01-01") & (ok.sum(axis=1) >= MIND).to_numpy()][0]

    ok = moeglich(WAHL)
    start = ab_start(ok)
    # Rendite gehört zum Tag nach dem Signal. Danach wird benannt und nach Jahren geteilt.
    danach = pd.Series(np.append(kal[1:], pd.NaT), kal)

    def lauf(ok_: pd.DataFrame, sig_: pd.DataFrame, bp: float = 0, **kw) -> pd.DataFrame:
        a = ok_.index >= start
        kw = {n: (v.loc[a] if isinstance(v, pd.DataFrame) else v) for n, v in kw.items()}
        d = reihe(ok_.loc[a], sig_.loc[a], r.loc[a], bp, **kw)
        return d.set_axis(pd.DatetimeIndex(danach.loc[d.index]))

    ehrlich = tafel(WAHL, "ibs") < .1
    sp = pd.DataFrame({e: y[e]["High"] - y[e]["Low"] for e in ETFS})
    ibs_y = ((c - pd.DataFrame({e: y[e]["Low"] for e in ETFS})) / sp).where(sp > 0)
    perfekt = ibs_y < .1
    immer = pd.DataFrame(True, kal, ETFS)
    ok_p = ok & ibs_y.notna()

    haupt = {str(b): lauf(ok, ehrlich, b) for b in (0, 1, 2, 5)}
    perf = {str(b): lauf(ok_p, perfekt, b) for b in (0, 1, 2, 5)}
    halten = lauf(ok, immer)["r"]
    z_e, z_p, z_h = {b: zahlen(d["r"]) for b, d in haupt.items()}, {b: zahlen(d["r"]) for b, d in perf.items()}, zahlen(halten)
    ja = [z_e[b]["sharpe"] > z_h["sharpe"] and z_e[b]["t"] >= 2 for b in ("0", "5")]
    urteil = "haelt" if all(ja) else "teils" if ja[0] else "kippt"

    # Übereinstimmung der Signale
    a = np.asarray(kal >= start)[:, None] & ok_p.to_numpy()
    E, P = ehrlich.to_numpy() & a, perfekt.to_numpy() & a
    ibs_m = (tafel(ZU, "ibs") < .1).to_numpy() & a
    letzte = (pd.DataFrame({e: skalen[e][1] for e in ETFS}) / tafel(WAHL, "kurs") - 1)
    signale = {"moeglich": int(a.sum()), "beide": zelle(r, E & P), "nur_ehrlich": zelle(r, E & ~P), "nur_perfekt": zelle(r, P & ~E), "keines": zelle(r, a & ~E & ~P),
               "alle_ehrlich": zelle(r, E), "alle_perfekt": zelle(r, P), "ehrlich_auch_perfekt": float((E & P).sum() / E.sum()), "perfekt_auch_ehrlich": float((E & P).sum() / P.sum()),
               "beide_von_einem": float((E & P).sum() / (E | P).sum()), "gleich_an_allen_tagen": float((E == P)[a].mean()),
               "minuten_bis_1600_gegen_yahoo": {"beide_von_einem": float((ibs_m & P).sum() / (ibs_m | P).sum()), "yahoo_auch_minuten": float((ibs_m & P).sum() / P.sum())},
               "letzte_zehn_minuten_bp": {n: zelle(letzte, m & letzte.notna().to_numpy())["mittel_bp"] for n, m in (("beide", E & P), ("nur_ehrlich", E & ~P), ("nur_perfekt", P & ~E))}}

    # Kauf zum Kurs von 15:51 Uhr: erste Tagesrendite beginnt dort, danach Schluss zu Schluss
    s_min, s_yahoo = (pd.DataFrame({e: skalen[e][i] for e in ETFS}) for i in (0, 1))
    k951 = tafel(951, "kurs")
    r951 = (1 + r) * s_yahoo.fillna(s_min) / k951 - 1
    r951m = (1 + r) * s_min / k951 - 1

    zeiten = {}
    for name, u in ZEITEN.items():
        ok_u, sig_u = moeglich(u), tafel(u, "ibs") < .1
        h = zahlen(lauf(ok_u, immer)["r"])
        zeiten[name] = {str(b): zahlen(lauf(ok_u, sig_u, b)["r"]) for b in (0, 5)} | {"halten": h["sharpe"], "start_eigen": str(ab_start(ok_u).date())}
    ohne = lambda x: x[x.index.year != 2020]
    um, br = haupt["0"]["umsatz"], haupt["0"]["r"]
    voll = pd.DatetimeIndex(danach.loc[(kal >= start) & (kal <= danach.index[danach.isin(br.index)][-1])])
    jahre = {str(j): {"0": zahlen(haupt["0"]["r"][g.index]), "5": zahlen(haupt["5"]["r"][g.index]), "perfekt_0": zahlen(perf["0"]["r"][perf["0"].index.year == j]), "halten": zahlen(halten[g.index])}
             for j, g in br.groupby(br.index.year) if len(g) > 20}
    ab = kal >= start
    nach = abgleich(ok[ab], ehrlich[ab], r[ab], danach[ab], ((1 + r) * pd.DataFrame(auf951) - 1)[ab], halten)
    return {
        "abgleich": nach,
        "urteil": urteil, "von": str(start.date()), "bis": str(br.index[-1].date()), "fragen": ja,
        "ehrlich": z_e, "perfekt": z_p, "halten": z_h,
        "halten_alle_tage": zahlen(r.set_axis(pd.DatetimeIndex(danach)).reindex(voll).mean(axis=1)),
        "ehrlich_mit_leeren_tagen": {b: zahlen(d["r"].reindex(voll).fillna(0)) for b, d in haupt.items()},
        "verkaufskosten_einen_tag_spaeter": {str(b): zahlen(lauf(ok, ehrlich, b, spaeter=True)["r"]) for b in (1, 2, 5)},
        "uebrig": {"mittel_0": z_e["0"]["mittel_bp"] / z_p["0"]["mittel_bp"], "mittel_5": z_e["5"]["mittel_bp"] / z_p["5"]["mittel_bp"], "rendite_0": z_e["0"]["rendite"] / z_p["0"]["rendite"], "rendite_5": z_e["5"]["rendite"] / z_p["5"]["rendite"]},
        "kosten_null_bp": {"ehrlich": float(br.mean() / um.mean() * 1e4), "perfekt": float(perf["0"]["r"].mean() / perf["0"]["umsatz"].mean() * 1e4)},
        "umsatz_pro_tag": float(um.mean()), "einsatz": float(haupt["0"]["einsatz"].mean()), "tage_mit_position": float((haupt["0"]["einsatz"] > 0).mean()), "etfs_im_mittel": float(haupt["0"]["n"].mean()), "etfs_min": int(haupt["0"]["n"].min()),
        "signale": signale, "zeiten": zeiten, "jahre": jahre,
        "ohne2020": {"ehrlich": {b: zahlen(ohne(d["r"])) for b, d in haupt.items()}, "perfekt": {b: zahlen(ohne(perf[b]["r"])) for b in ("0", "5")}, "halten": zahlen(ohne(halten))},
        "kauf1551": {str(b): zahlen(lauf(ok, ehrlich, b, r_neu=r951)["r"]) for b in (0, 1, 2, 5)} | {"mit_minutenschluss_0": zahlen(lauf(ok, ehrlich, 0, r_neu=r951m)["r"])},
        "daten": {"umfang": umfang, "pruefung": pruef, "tage_je_etf": {e: int(ok[e][kal >= start].sum()) for e in ETFS}, "handelstage": int((kal >= start).sum()), "halbe": int(halb[kal >= start].sum())},
    }
