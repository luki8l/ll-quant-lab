"""Studie 18: Liest eine KI Charts besser als jede einfache Regel? Regeln: REGELN.md, Nr. 18."""
from __future__ import annotations

import base64
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from lab import chartbild as cb, zone as z
from lab.studien import werkzeug as w
from lab.studien.zone import STICHTAG, ZWANZIG, firma, liste_gross, liste_klein, sec

AB, SAAT, NETZE, KOSTEN = "2004-12-01", 20261220, 5, .001
BLOCK, ZUEGE, PRUEFWOCHEN = 13, 10_000, .3
REGELN = {"momentum": "Momentum", "monat": "Monats-Umkehr", "woche": "Wochen-Umkehr"}


# --- Kurse --------------------------------------------------------------------------------------------------------------

def kurse(ticker: str) -> pd.DataFrame:
    """Bereinigte Tageskerzen mit Umsatz. Der laufende Tag fehlt. Bleibt im Zwischenspeicher, kommt nie ins Repo."""
    p = w.ORT / f"chart_{ticker}.parquet"
    if not w.frisch(p, 6):
        import time

        import yfinance as yf

        for warten in (0, 10, 45):
            time.sleep(warten)
            try:
                d = yf.Ticker(ticker).history(start=AB, auto_adjust=True)
            except Exception as e:  # noqa: BLE001
                print(f"{ticker}: {str(e)[:100]}")
                continue
            if len(d):
                break
        else:
            d = pd.DataFrame(columns=["Open", "High", "Low", "Close", "Volume"], index=pd.DatetimeIndex([], tz="UTC"), dtype=float)
        d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
        d = d[~d.index.duplicated(keep="last")][["Open", "High", "Low", "Close", "Volume"]]
        p.parent.mkdir(parents=True, exist_ok=True)
        d[d.index < pd.Timestamp.now("UTC").tz_localize(None).normalize()].to_parquet(p)
    return pd.read_parquet(p)


def falsche_tage(c: np.ndarray) -> np.ndarray:
    """Offensichtlich falsche Schlusskurse: ein bis drei Tage lang mehr als das Vierfache oder weniger als ein Viertel, davor und danach derselbe Kurs (höchstens 20 % Unterschied)."""
    aus, mal = np.zeros(len(c), bool), lambda x, y: np.maximum(x / y, y / x)
    for i in range(1, len(c) - 1):
        if mal(c[i], c[i - 1]) > 4:
            for n in range(i + 1, min(i + 4, len(c))):
                if mal(c[n], c[i - 1]) <= 1.2:
                    aus[i:n] = True
                    break
    return aus


def laden() -> tuple[pd.DatetimeIndex, dict[str, pd.DataFrame], dict[str, str], dict]:
    """Alle Mitglieder von S&P 500 und S&P 600 von Mitte 2018, die Yahoo noch kennt."""
    boerse = {v["ticker"]: v for v in reversed(list(sec("https://www.sec.gov/files/company_tickers.json", "sec_company_tickers.json").values()))}
    (gross, g_info), (klein, k_info) = liste_gross(), liste_klein()
    kalender = w.yahoo("SPY").loc[AB:].index
    tafeln, seite, fehlt, falsch = {}, {}, {"gross": 0, "klein": 0}, []
    for gruppe, liste in (("gross", gross), ("klein", klein)):
        for t, (name, cik) in sorted(liste.items()):
            f = firma(t, name, cik, boerse)
            d = pd.DataFrame() if f["art"].startswith(("Ticker gehört", "nicht mehr", "ohne CIK")) else kurse(f["ticker"])
            if len(d):
                d = d[d.index.isin(kalender)]
                d = d[z.saeubern(*(d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close")))]
                weg = falsche_tage(d["Close"].to_numpy(float))
                falsch += [f"{f['ticker']} {x.date()}" for x in d.index[weg]]
                d = d[~weg]
            if not len(d) or not d.index[0] < pd.Timestamp(STICHTAG) <= d.index[-1] or f["ticker"] in tafeln:
                fehlt[gruppe] += 1
                continue
            tafeln[f["ticker"]], seite[f["ticker"]] = d, gruppe
    return kalender, tafeln, seite, {"listen": {"gross": g_info, "klein": k_info}, "gelistet": {"gross": len(gross), "klein": len(klein)}, "fehlt": fehlt, "falsch": falsch}


# --- Fälle: eine Aktie an einem Wochenschluss ---------------------------------------------------------------------------

def faelle(kalender: pd.DatetimeIndex, tafeln: dict[str, pd.DataFrame], seite: dict[str, str]) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Je Aktie und Wochenschluss: Bild, 30 Zahlen, Regeln, Rendite bis zum nächsten Wochenschluss (gleich und einen Tag später gekauft)."""
    wochen = z.wochenschluesse(kalender, AB)
    tabellen, alle_bilder, alle_zahlen = [], [], []
    for nr, (t, d) in enumerate(tafeln.items()):
        zeile = np.full(len(kalender), -1)
        zeile[kalender.searchsorted(d.index)] = np.arange(len(d))
        o, h, l, c, v = (d[k].to_numpy(float) for k in ("Open", "High", "Low", "Close", "Volume"))
        schnitt = pd.Series(c).rolling(5).mean().to_numpy()
        e, n = zeile[wochen[:-1]], zeile[wochen[1:]]
        # Endet der Handel mitten in der Woche, zählt der letzte Schluss
        ende = np.searchsorted(d.index, kalender[wochen[1:]], side="right") - 1
        n = np.where(n < 0, np.where(ende > e, ende, -1), n)
        j = np.flatnonzero((e >= 9) & (n > e))
        e, n = e[j], n[j]
        fenster = e[:, None] + np.arange(-4, 1)
        ok = h[fenster].max(1) > l[fenster].min(1)
        j, e, n, fenster = j[ok], e[ok], n[ok], fenster[ok]
        davor = zeile[wochen[np.maximum(j - 1, 0)]]
        spaeter = lambda x: np.minimum(x + 1, len(c) - 1)
        alt = lambda a: np.where(e >= a, c[np.maximum(e - a, 0)], np.nan)
        tabellen.append(pd.DataFrame({"aktie": nr, "woche": j, "gross": seite[t] == "gross", "rendite": c[n] / c[e] - 1, "spaeter": c[spaeter(n)] / c[spaeter(e)] - 1,
                                      "woche_regel": np.where(davor >= 0, -(c[e] / c[np.maximum(davor, 0)] - 1), np.nan), "monat": -(c[e] / alt(21) - 1), "momentum": alt(21) / alt(252) - 1}))
        a = (o[fenster], h[fenster], l[fenster], c[fenster], schnitt[fenster], v[fenster])
        alle_bilder.append(cb.bilder(*a))
        alle_zahlen.append(cb.zahlen(*a).astype(np.float32))
    f = pd.concat(tabellen, ignore_index=True).rename(columns={"woche": "w", "woche_regel": "woche"})
    f["tag"] = kalender[wochen[f.w.to_numpy()]]
    f["naechster"] = kalender[wochen[f.w.to_numpy() + 1]]
    f["danach"] = wochen[f.w.to_numpy() + 1] + 1 < len(kalender)  # ganz am Ende fehlt noch der Tag danach
    return f, np.concatenate(alle_bilder), np.concatenate(alle_zahlen)


# --- Vergleichsmodell: dieselben Angaben als Zahlen, nur gerade Gewichte --------------------------------------------------

def gerade(x: np.ndarray, y: np.ndarray, xt: np.ndarray) -> np.ndarray:
    """Logistische Regression auf standardisierten Zahlen."""
    m, s = x.mean(0, dtype=np.float64), x.std(0, dtype=np.float64) + 1e-9
    a, b = np.column_stack([np.ones(len(x)), (x - m) / s]), np.column_stack([np.ones(len(xt)), (xt - m) / s])

    def f(g):
        u = a @ g
        return np.mean(np.logaddexp(0, u) - y * u), a.T @ (1 / (1 + np.exp(-u)) - y) / len(a)
    return 1 / (1 + np.exp(-b @ minimize(f, np.zeros(a.shape[1]), jac=True, method="L-BFGS-B").x))


# --- Depots -------------------------------------------------------------------------------------------------------------

def zehntel(f: pd.DataFrame, signal: np.ndarray, rendite: str = "rendite") -> pd.DataFrame:
    """Jede Woche die besten zehn Prozent kaufen, die schlechtesten leer verkaufen, gleich gewichtet. Umschlag gegen die vom Markt verschobenen Gewichte."""
    aus, alt = [], {}
    r_alle, aktie = f[rendite].to_numpy(), f.aktie.to_numpy()
    for woche, zeilen in f.groupby("w").indices.items():
        n = len(zeilen) // 10
        if n < 5:
            continue
        reihe = zeilen[np.argsort(signal[zeilen], kind="stable")]
        unten, oben = reihe[:n], reihe[-n:]
        neu = {aktie[i]: 1 / n for i in oben} | {aktie[i]: -1 / n for i in unten}
        umschlag = sum(abs(neu.get(a, 0) - alt.get(a, 0)) for a in neu.keys() | alt.keys())
        aus.append((woche, r_alle[oben].mean(), r_alle[unten].mean(), r_alle[zeilen].mean(), umschlag))
        lang, kurz = 1 + r_alle[oben].mean(), 1 + r_alle[unten].mean()
        alt = {aktie[i]: (1 + r_alle[i]) / n / lang for i in oben} | {aktie[i]: -(1 + r_alle[i]) / n / kurz for i in unten}
    return pd.DataFrame(aus, columns=["w", "oben", "unten", "alle", "umschlag"]).set_index("w")


def guete(x: pd.DataFrame) -> dict:
    s = (x.oben - x.unten).to_numpy()
    return {"rendite": float(s.mean() * 52), "schwankung": float(s.std(ddof=1) * 52**.5), "sharpe": float(s.mean() / s.std(ddof=1) * 52**.5), "t": w.t_wert(s), "umschlag": float(x.umschlag.mean()),
            "oben": float((x.oben - x.alle).mean() * 52), "unten": float((x.unten - x.alle).mean() * 52)}


def netto(x: pd.DataFrame) -> np.ndarray:
    return (x.oben - x.unten - KOSTEN * x.umschlag).to_numpy()


def urteilen(findet: bool, besser: bool, bleibt: bool) -> str:
    return "kippt" if not findet else "haelt" if besser and bleibt else "teils"


def flaeche(p: np.ndarray, y: np.ndarray) -> float:
    """Chance, dass das Modell eine steigende Aktie höher einstuft als eine fallende. 50 % ist Raten."""
    r = pd.Series(p).rank().to_numpy()
    n = y.sum()
    return float((r[y].sum() - n * (n + 1) / 2) / (n * (len(y) - n)))


# --- Für die App --------------------------------------------------------------------------------------------------------

def verpacken(n, info: dict) -> dict:
    """Ein Netz mit acht Bit je Gewicht für den Browser. Batch-Norm steckt in den Filtern."""
    import torch

    def klein(x) -> dict:
        x = np.asarray(x.detach().numpy() if isinstance(x, torch.Tensor) else x, np.float64)
        s = float(np.abs(x).max() / 127)
        return {"skala": s, "form": list(x.shape), "daten": base64.b64encode(np.rint(x / s).astype(np.int8).tobytes()).decode()}
    n.eval()
    teile = []
    for i in (0, 4):
        f, b = n[i], n[i + 1]
        g = (b.weight / torch.sqrt(b.running_var + b.eps)).detach()
        teile.append({"gewicht": klein(f.weight.detach() * g[:, None, None, None]), "versatz": [float(x) for x in ((f.bias - b.running_mean) * g + b.bias).detach()]})
    voll = n[-1]
    return {"mitte": info["mitte"], "streuung": info["streuung"], "filter": teile, "ende": {"gewicht": klein(voll.weight[1] - voll.weight[0]), "versatz": float(voll.bias[1] - voll.bias[0])}}


def bits(x: np.ndarray) -> list[int]:
    return [int("".join(map(str, z_)), 2) for z_ in x]


def gelernt(ablage: Path | None, x: np.ndarray, y: np.ndarray, xp: np.ndarray, yp: np.ndarray, seed: int, **lernen):
    """Lernt ein Netz oder holt es aus dem Zwischenspeicher, wenn Bilder, Antworten und Lerncode gleich geblieben sind."""
    import hashlib

    import torch

    if ablage is None:
        return cb.trainieren(x, y, xp, yp, seed, **lernen)
    marke = hashlib.sha256(b"".join(np.ascontiguousarray(a).tobytes() for a in (x, y, xp, yp)) + Path(cb.__file__).read_bytes() + repr((seed, sorted(lernen.items()))).encode()).hexdigest()[:16]
    p = ablage / f"chart_netz_{seed}_{marke}.pt"
    if p.exists():
        stand = torch.load(p, weights_only=True)
        n = cb.netz(seed)
        n.load_state_dict(stand["netz"])
        return n, stand["info"]
    n, info = cb.trainieren(x, y, xp, yp, seed, **lernen)
    p.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"netz": n.state_dict(), "info": info}, p)
    return n, info


# --- Auswerten ----------------------------------------------------------------------------------------------------------

def auswerten(f: pd.DataFrame, bild: np.ndarray, zahl: np.ndarray, netze: int = NETZE, ablage: Path | None = None, **lernen) -> dict:
    y = f.rendite.to_numpy() > 0
    lern = (f.naechster < pd.Timestamp(STICHTAG)).to_numpy()
    test = (f.tag >= pd.Timestamp(STICHTAG)).to_numpy() & f[["woche", "monat", "momentum"]].notna().all(axis=1).to_numpy()
    rng = np.random.default_rng(SAAT)
    wochen = np.unique(f.w[lern])
    pruef = np.isin(f.w, rng.choice(wochen, int(len(wochen) * PRUEFWOCHEN), replace=False))
    tr, pr = np.flatnonzero(lern & ~pruef), np.flatnonzero(lern & pruef)
    pr = np.sort(rng.choice(pr, min(len(pr), cb.PRUEFUNG), replace=False))
    print(f"Lernbilder {len(tr)}, Prüfbilder {len(pr)}, Testbilder {test.sum()}, steigend beim Lernen {y[tr].mean():.4f}, im Test {y[test].mean():.4f}", flush=True)
    t = f[test].reset_index(drop=True)
    y_t, bild_t = y[test], bild[test]
    ps, verlauf, erstes = [], [], None
    for s in range(netze):
        n, info = gelernt(ablage, bild[tr], y[tr], bild[pr], y[pr], s + 1, **lernen)
        ps.append(cb.vorhersagen(n, bild_t, info["mitte"], info["streuung"]))
        verlauf.append(info["verlauf"])
        erstes = erstes or (n, info)
    ki = np.mean(ps, 0)
    signale = {"ki": ki, "gerade": gerade(zahl[tr], y[tr], zahl[test])} | {k: t[k].to_numpy() for k in REGELN}
    ganz = t.danach.to_numpy()
    depots, spaet = {k: zehntel(t, s) for k, s in signale.items()}, {k: zehntel(t[ganz].reset_index(drop=True), s[ganz], "spaeter") for k, s in signale.items()}
    W = len(depots["ki"])
    zug = w.bloecke(W, BLOCK, ZUEGE)
    ls = {k: (x.oben - x.unten).to_numpy() for k, x in depots.items()}
    sharpe = {k: v[zug].mean(1) / v[zug].std(1) * 52**.5 for k, v in ls.items()}
    mittel = ls["ki"][zug].mean(1) * 52
    g = {k: guete(x) for k, x in depots.items()}
    beste = max(REGELN, key=lambda k: g[k]["sharpe"])
    anteil = float((sharpe["ki"] > sharpe[beste]).mean())
    net = {k: float(netto(x).mean() * 52) for k, x in spaet.items()}
    findet, besser, bleibt = bool(np.quantile(mittel, .025) > 0), bool(g["ki"]["sharpe"] > g[beste]["sharpe"] and anteil >= .8), net["ki"] > 0
    jahr = t.groupby("w").tag.first().dt.year.reindex(depots["ki"].index)

    def teil(maske: np.ndarray) -> dict:
        u, v = t[maske].reset_index(drop=True), t[maske & ganz].reset_index(drop=True)
        return {k: guete(zehntel(u, s[maske])) | {"netto": float(netto(zehntel(v, s[maske & ganz], "spaeter")).mean() * 52)} for k, s in signale.items()}
    rang = lambda s: t.assign(s=s).groupby("w").s.rank(pct=True).to_numpy()
    r_ki = rang(ki)
    oben, unten = r_ki > .9, r_ki <= .1
    spiel = rng.choice(len(t), 60, replace=False)
    return {
        "urteil": urteilen(findet, besser, bleibt), "von": str(t.tag.min().date()), "bis": str(t.naechster.max().date()),
        "kriterien": [{"text": "Die KI findet etwas: Vorsprung der besten gegen die schlechtesten zehn Prozent, untere Grenze des 95-%-Intervalls über null", "wert": float(np.quantile(mittel, .025)), "grenze": 0, "erfuellt": findet},
                      {"text": f"Besser als die beste einfache Regel ({REGELN[beste]}) in mindestens 80 % der Bootstraps", "wert": anteil, "grenze": .8, "erfuellt": besser},
                      {"text": "Nach Kosten und einen Tag später gekauft bleibt etwas übrig (pro Jahr)", "wert": net["ki"], "grenze": 0, "erfuellt": bleibt}],
        "kennzahlen": {"aktien": int(t.aktie.nunique()), "je_woche": float(t.groupby("w").size().mean()), "wochen": W, "lernbilder": len(tr), "pruefbilder": len(pr), "testbilder": len(t), "gewichte": int(sum(p.numel() for p in erstes[0].parameters())),
                       "steigend": {"lernen": float(y[tr].mean()), "test": float(y_t.mean())}, "intervall": np.quantile(mittel, [.025, .975]).tolist(),
                       "treffer": {k: float(((s > np.median(s)) == y_t).mean()) for k, s in signale.items()}, "treffer_ki_50": float(((ki > .5) == y_t).mean()), "flaeche": {k: flaeche(s, y_t) for k, s in signale.items()},
                       "einzelne_netze": [{"flaeche": flaeche(p, y_t), "sharpe": guete(zehntel(t, p))["sharpe"], "runden": len(v)} for p, v in zip(ps, verlauf)]},
        "bild": {"signale": {k: g[k] | {"netto": net[k], "spaeter": guete(spaet[k])["rendite"], "netto_gleich": float(netto(depots[k]).mean() * 52), "sharpe90": np.quantile(sharpe[k], [.05, .95]).tolist(), "grenzkosten": float(guete(spaet[k])["rendite"] / 52 / spaet[k].umschlag.mean())} for k in signale},
                 "jahre": {str(j): {k: float(ls[k][(jahr == j).to_numpy()].mean() * 52) for k in signale} for j in sorted(jahr.unique())},
                 "gross": teil(t.gross.to_numpy()), "klein": teil(~t.gross.to_numpy()),
                 "aehnlich": {k: float(pd.DataFrame({"w": t.w, "a": r_ki, "b": rang(s)}).groupby("w")[["a", "b"]].corr().iloc[0::2, 1].mean()) for k, s in signale.items() if k != "ki"},
                 "lernen": verlauf, "lieblinge": np.round(bild_t[oben].mean(0), 2), "verlierer": np.round(bild_t[unten].mean(0), 2),
                 "spiel": [{"bild": bits(bild_t[i]), "steigt": bool(y_t[i]), "ki": float(ki[i])} for i in spiel]},
        "netz": verpacken(*erstes) | {"gleichlauf": float(np.corrcoef(ps[0], ki)[0, 1]), "mitte_p": float(np.median(ps[0])), "grenzen_p": np.quantile(ps[0], [.1, .9]).tolist()}, "hinweise": []}


def rechnen() -> dict:
    kalender, tafeln, seite, info = laden()
    print({k: v for k, v in info.items() if k != "listen"}, "gefunden", {s: sum(x == s for x in seite.values()) for s in ("gross", "klein")}, flush=True)
    f, bild, zahl = faelle(kalender, tafeln, seite)
    print("Fälle", len(f), "erste Woche", f.tag.min().date(), "letzte", f.tag.max().date(), "weiße Punkte", round(float(bild.mean()), 4), flush=True)
    aus = auswerten(f, bild, zahl, ablage=w.ORT)
    g, fehlt = info["gelistet"], info["fehlt"]
    aus["hinweise"] = [f"Von {g['gross'] + g['klein']} Firmen im S&P 500 und S&P 600 Mitte 2018 kennt Yahoo noch {len(tafeln)}. Die anderen sind meist übernommen oder pleite. Das betrifft alle Signale.",
                       "Gelernt hat das Netz auf 2005 bis Mai 2018 mit Firmen, die es 2018 in einen der beiden Indizes geschafft hatten. Das sind eher Gewinner, deshalb bekam es gleich viele steigende wie fallende Bilder."]
    if info["falsch"]:
        aus["hinweise"].append(f"{len(info['falsch'])} offensichtlich falsche Tageskurse gestrichen, betroffen: {', '.join(sorted({x.split()[0] for x in info['falsch']}))}.")
    aus["listen"] = info["listen"]
    return aus
