"""Gegenrechnung Nr. 47 und 48, zweiter Schritt nach dem Vergleich: Woher kommen die Abweichungen, und was hängt am Maßstab, an 2020 und an der Zeit des Papers?

Der Lab-Code wird hier nur geladen (Commit 5390f91), nicht verändert."""
from __future__ import annotations

import importlib.util
import subprocess
import sys

import numpy as np
import pandas as pd

from . import gegenindi as gi
from . import gegenkern as g
from . import gegenvwap as gv
from . import werkzeug as w

LAB = "5390f91"
NAME = {"rsi14": "rsi", "boll": "bollinger"}


def lab(datei: str):
    """Modul aus dem Lab-Zweig unter eigenem Namen."""
    p = w.ORT / f"lab_{datei}.py"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(subprocess.check_output(["git", "show", f"{LAB}:lab/studien/{datei}.py"]))
    s = importlib.util.spec_from_file_location(f"lab.studien.{datei}", p)
    m = importlib.util.module_from_spec(s)
    sys.modules[f"lab.studien.{datei}"] = m
    s.loader.exec_module(m)
    return m


def alpha(q: pd.DataFrame, t: dict, ok: np.ndarray, kosten: float = gi.KOSTEN) -> dict:
    """Depot nach Kosten gegen denselben Korb mit gleichem Marktrisiko (Beta) statt gleicher Quote."""
    ex = t["r"].sub(t["geld2"], axis=0)[ok]
    qo = q[ok]
    da = ex.notna() & qo.notna()
    dep = ((qo * ex).where(da).mean(axis=1) - kosten * q.fillna(0).diff().abs()[ok].where(da).mean(axis=1)).dropna()
    mk = ex.where(da).mean(axis=1)[dep.index]
    b = float(np.cov(dep, mk)[0, 1] / mk.var())
    m, tt = g.nw(dep - b * mk, gi.NW)
    return {"beta": b, "quote": float(qo.where(da).stack().mean()), "jahr": m * 252, "t": tt, "sharpe": float(dep.mean() / dep.std() * 252**.5)}


def teil47(daten: dict, zins: pd.Series, k) -> dict:
    t = gi.aufbereiten(daten, zins)
    etfs, ende = list(daten), t["kal"][-1]
    such, pruef = gi.maske(t, "1980", "2012-12-31"), gi.maske(t, "2013-01-01", ende)
    gross = {e: d.rename(columns=dict(o="Open", h="High", l="Low", c="Close", v="Volume")) for e, d in daten.items()}
    lm = {e: k.messen(d) for e, d in gross.items()}
    # 1. Signale und Messwerte je Indikator gegen das Lab
    ab, korr = {}, t["r"][pruef].notna()
    for n in gi.ALLE:
        ln = NAME.get(n, n)
        a, b = gi.tafel(t, n), pd.DataFrame({e: lm[e][1][ln].reindex(t["kal"]) for e in etfs})
        ungleich = (a != b)[pruef].where(korr).stack().astype(float)
        ab[n] = {"tage_ungleich": float(ungleich.mean()), "t_mit_lab_signal": gi.zeile(gi.koennen(b, t["r"], t["geld2"], pruef))["t"],
                 "messwert_rang": float(np.mean([t["m"][e][n][pruef].corr(lm[e][0][ln].reindex(t["kal"])[pruef], method="spearman") for e in etfs])),
                 "alpha": alpha(a, t, pruef), "alpha_ohne_kosten": alpha(a, t, pruef, 0.0)}
        x = gi.koennen(a, t["r"], t["geld2"], pruef).mean(axis=1).dropna()
        j = t["handel"][x.index].dt.year
        m, tt = g.nw(x[j != 2020], gi.NW)
        ab[n]["ohne_2020"] = {"jahr": m * 252, "t": tt}
    # 2. Stoch-RSI mit und ohne Glättung über drei Tage
    srsi = {}
    for gl in (1, 3):
        q = pd.DataFrame({e: (lambda z: gi.zustand(z < 20, z > 80))(g.stochrsi(d.c).rolling(gl).mean()).reindex(t["kal"]) for e, d in daten.items()})
        srsi[f"glatt_{gl}"] = {"such": gi.zeile(gi.koennen(q, t["r"], t["geld2"], such)), "pruef": gi.zeile(gi.koennen(q, t["r"], t["geld2"], pruef)), "ohne_kosten": gi.zeile(gi.koennen(q, t["r"], t["geld2"], pruef, 0.0))}
    # 3. Frage 3: meine Regel mit den Messwerten des Labs, dann 2020 im Detail
    raenge = {e: gi.rang250(t["m"][e].dropna(how="all")) for e in etfs}
    haupt, x3, q3, ric = gi.frage3(t, raenge, such, pruef, etfs)
    rl = {e: gi.rang250(lm[e][0].dropna(how="all")) for e in etfs}
    vz = pd.Series({NAME.get(n, n): v for n, v in ric.items()})
    ql, _ = gi.gesamt(t, vz, rl)
    xl = gi.koennen(ql, t["r"], t["geld2"], pruef)
    f3 = {"ich": haupt, "mit_lab_messwerten": gi.zeile(xl), "gruppen_mit_lab_messwerten": {a: gi.zeile(xl[b])["jahr"] for a, b in gi.MARKT.items() if set(b) <= set(etfs)}}
    s3 = x3.mean(axis=1).dropna()
    h3 = t["handel"][s3.index]
    m20 = s3[h3.dt.year == 2020]
    f3["monate_2020"] = {str(p): float(v) for p, v in m20.groupby(h3[m20.index].dt.to_period("M")).sum().items()}
    s30 = gi.koennen(q3, t["r"], t["geld2"], pruef, 0.0).mean(axis=1).dropna()
    spaet = gi.koennen(q3.shift(1), t["r"], t["geld2"], pruef).mean(axis=1).dropna()
    teuer = gi.koennen(q3, t["r"], t["geld2"], pruef, 1e-3).mean(axis=1).dropna()
    krise = lambda s: s[~((t["handel"][s.index] >= "2020-02-20") & (t["handel"][s.index] <= "2020-04-07"))]
    ohne20 = lambda s: s[t["handel"][s.index].dt.year != 2020]
    fak = lambda s: dict(zip(("jahr", "t"), (lambda a: (a[0] * 252, a[1]))(g.nw(s, gi.NW))))
    f3["ohne_crash"] = {"netto": fak(krise(s3)), "brutto": fak(krise(s30)), "spaeter": fak(krise(spaet)), "kosten_10bp": fak(krise(teuer))}
    f3["ohne_2020"] = {"netto": fak(ohne20(s3)), "spaeter": fak(ohne20(spaet)), "kosten_10bp": fak(ohne20(teuer))}
    f3["alpha"] = alpha(q3, t, pruef)
    f3["alpha_ohne_kosten"] = alpha(q3, t, pruef, 0.0)
    ok20 = pruef & (t["handel"].dt.year != 2020).to_numpy()
    f3["alpha_ohne_2020"] = alpha(q3, t, ok20)
    f3["alpha_ohne_crash"] = alpha(q3, t, pruef & ~((t["handel"] >= "2020-02-20") & (t["handel"] <= "2020-04-07")).to_numpy())
    # 4. Die nächsten 20 Tage nach RSI-Fünfteln: Ränge mit Rückschau gegen Ränge aus den letzten 250 Tagen
    r20 = pd.DataFrame({e: (d.o.shift(-21) / d.o.shift(-1) - 1).reindex(t["kal"]) for e, d in daten.items()}).sub(t["geld1"].rolling(20).sum().shift(-20), axis=0)[pruef]
    fu = {}
    for n in ("rsi14", "sma200", "golden", "macd"):
        a = pd.DataFrame({e: t["m"][e][n][pruef].rank(pct=True) for e in etfs})
        b = pd.DataFrame({e: raenge[e][n].reindex(t["kal"])[pruef] for e in etfs})
        fu[n] = {}
        for nn, v in (("rueckschau", a), ("250", b)):
            fu[n][nn] = [float(r20.where((v > i / 5) & (v <= (i + 1) / 5)).stack().mean() * 252 / 20) for i in range(5)]
            d_ = (r20.where(v <= .2) - r20.where(v <= .2).stack().mean()).notna()
            oben, unten = r20.where(v > .8).mean(axis=1), r20.where(v <= .2).mean(axis=1)
            diff = (r20.where(v <= .2).fillna(0).sum(axis=1) / max(d_.stack().mean(), 1e-9) - r20.where(v > .8).fillna(0).sum(axis=1) / max((v > .8).stack().mean(), 1e-9)) / len(etfs)
            fu[n][nn + "_t_unten_minus_oben"] = g.nw(diff.where(r20.notna().any(axis=1)), 40)[1]
    rs, mq = pd.DataFrame({e: t["m"][e]["rsi14"] for e in etfs})[pruef], gi.tafel(t, "macd")[pruef]
    return {"indikatoren": ab, "stochrsi": srsi, "frage3": f3, "fuenftel20": fu, "macd_kauft_bei_rsi_ueber_70": float(mq.where(rs > 70).stack().mean()), "tage_rsi_ueber_70": float((rs > 70).stack().mean())}


def rest47(daten: dict, zins: pd.Series) -> dict:
    """Bleibt nach Hoch/Tief-Korrektur und geglättetem Stoch-RSI noch ein Unterschied zum Lab?"""
    import json

    soll = json.loads(subprocess.check_output(["git", "show", f"{LAB}:app/src/data/studien/indikatoren.json"]))["kennzahlen"]
    fest = {e: d.assign(h=d[["o", "h", "c"]].max(axis=1), l=d[["o", "l", "c"]].min(axis=1)) for e, d in daten.items()}
    aus = {"kerzen_korrigiert": {e: int(((fest[e].h - d.h > 1e-9) | (d.l - fest[e].l > 1e-9)).sum()) for e, d in daten.items()}}
    alt = g.stochrsi
    for name, dd, gl in (("wie_ich", daten, 1), ("hoch_tief", fest, 1), ("hoch_tief_und_glatt", fest, 3)):
        g.stochrsi = lambda c, n=14, gl=gl: alt(c, n).rolling(gl).mean()
        t = gi.aufbereiten(dd, zins)
        such, pruef = gi.maske(t, "1980", "2012-12-31"), gi.maske(t, "2013-01-01", t["kal"][-1])
        z = {}
        for n in gi.ALLE:
            a = gi.zeile(gi.koennen(gi.tafel(t, n), t["r"], t["geld2"], pruef))
            z[n] = {"t": a["t"], "t_diff": a["t"] - soll["tabelle"][NAME.get(n, n)]["pruefung"]["t"], "pp_diff": 100 * (a["jahr"] - soll["tabelle"][NAME.get(n, n)]["pruefung"]["koennen"])}
        raenge = {e: gi.rang250(t["m"][e].dropna(how="all")) for e in dd}
        h, x, _, _ = gi.frage3(t, raenge, such, pruef, list(dd))
        aus[name] = {"indikatoren": z, "groesste_t_diff": max(abs(v["t_diff"]) for v in z.values()), "frage3": h, "gruppen": {a: gi.zeile(x[b])["jahr"] for a, b in gi.MARKT.items()}}
    g.stochrsi = alt
    return aus


def teil48(roh: dict, v) -> dict:
    aus, brutto, netto = {}, {}, {}
    for e, x in roh.items():
        d = gv.tage(x)
        alle = pd.DatetimeIndex(d.tag.unique())
        tr = gv.trades(d, gv.positionen(d, gv.linie(d)))
        r, r0 = gv.tagesrendite(tr, alle, gv.SPANNE + gv.GEBUEHR), gv.tagesrendite(tr, alle, 0.0)
        brutto[e], netto[e] = r0, r
        ld = d.rename(columns=dict(o="open", h="high", l="low", c="close", v="volume"))
        lt = v.tage(ld)
        aus[e] = {"max_abweichung_bp": float((lt["r"] - r).abs().max() * 1e4), "mittlere_abweichung_bp": float((lt["r"] - r).abs().mean() * 1e4), "korrelation": float(lt["r"].corr(r)), "wege_gleich": float((lt["wege"] == 2 * tr.groupby("tag").size().reindex(alle).fillna(0)).mean()),
                  "treffer_je_trade": float((tr.seite * (tr.aus / tr.ein - 1) > 0).mean())}
        if e == "QQQ":
            rp = gv.tagesrendite(tr, alle, .0005)
            aus[e]["paperkosten_jahre"] = {str(j): float((1 + rp[alle.year == j]).prod() - 1) for j in sorted(set(alle.year))}
            aus[e]["tag_2023_09_29"] = {"netto": float(r.get(pd.Timestamp("2023-09-29"), np.nan)), "lab": float(lt["r"].get(pd.Timestamp("2023-09-29"), np.nan))}
            var = {}
            for c in (.0055, .0155):
                var[str(c)] = {a: gv.zahl(gv.tagesrendite(tr, alle, c)[m]) for a, m in (("frisch", (alle < gv.PAPER[0]) | (alle > gv.PAPER[1])), ("nach_paper", alle > gv.PAPER[1]))}
            aus[e]["kosten"] = var
            bps = 2 * .0055 / tr.ein * 1e4
            aus[e]["kosten_bp_je_runde"] = {str(j): float(bps[tr.tag.dt.year == j].mean()) for j in sorted(set(alle.year))}
    b, n = pd.DataFrame({e: brutto[e] for e in gv.ANDERE}).mean(axis=1), pd.DataFrame({e: netto[e] for e in gv.ANDERE}).mean(axis=1)
    im = (b.index >= gv.PAPER[0]) & (b.index <= gv.PAPER[1])
    teile = {"ganz": im | True, "paper": im, "ausserhalb": ~im, "vor": b.index < gv.PAPER[0], "nach": b.index > gv.PAPER[1]}
    aus["korb"] = {"brutto": {k: gv.zahl(b[m]) for k, m in teile.items()}, "netto": {k: gv.zahl(n[m]) for k, m in teile.items()}, "brutto_ohne_2020_2022": gv.zahl(b[~b.index.year.isin([2020, 2021, 2022])])}
    q0 = brutto["QQQ"]
    aus["qqq_brutto_ohne_2020_2022"] = gv.zahl(q0[~q0.index.year.isin([2020, 2021, 2022])])
    return aus


def rechnen() -> dict:
    k = lab("indikatoren")
    v = lab("vwap")
    daten = {e: g.tageskurse(e) for x in gi.MARKT.values() for e in x}
    zins = w.yahoo("^IRX", False)["Close"]
    return {"rest47": rest47(daten, zins), "nr47": teil47(daten, zins, k), "nr48": teil48({e: g.minutenkurse(e) for e in ["QQQ", *gv.ANDERE]}, v)}
