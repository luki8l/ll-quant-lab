"""Studie 27: Wird man bezahlt, wenn man dem Staat seine neuen Anleihen abnimmt? Regeln: REGELN.md, Nr. 27."""
from __future__ import annotations

import io
import json
import re

import numpy as np
import pandas as pd

from lab.studien import werkzeug as w
from lab.studien.rueckprall import nw, sharpe

ETFS = {"SHY": (2, 3), "IEI": (3, 5, 7), "IEF": (7, 10), "TLT": (20, 30)}
VON, HALB, BIS, PAPER_AB = "2008-07-01", "2017-10-01", "2026-11-30", "2002-08-01"
KOSTEN, LEIHE = 1e-4, .005
TD = "https://www.treasurydirect.gov/TA_WS/securities/search?type={}&startDate=1990-01-01&endDate=2026-12-31&format=json"
KURVE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{j}/all?type=daily_treasury_yield_curve&field_tdr_date_value={j}&page&_format=csv"


def auktionen() -> pd.DataFrame:
    """Je Auktion: Tag, ursprüngliche Laufzeit in Jahren, Aufstockung ja/nein, Betrag. Ohne inflationsgeschützte und variable Anleihen."""
    teile = [pd.DataFrame(json.loads(w.holen(TD.format(a), f"td_{a}.json"))) for a in ("Note", "Bond")]
    d = pd.concat(teile, ignore_index=True)
    leer = lambda s: s.fillna("").astype(str).str.strip().isin(["", "0", "0.0"])
    d = d[d["type"].isin(["Note", "Bond"]) & (d["floatingRate"].fillna("No") != "Yes") & leer(d["referenceCpiOnIssueDate"]) & leer(d["indexRatioOnIssueDate"])]
    return pd.DataFrame({"tag": pd.to_datetime(d["competitiveAuctionCloseDate"].str[:10]), "jahre": d["originalSecurityTerm"].map(lambda s: int(m.group(1)) if (m := re.match(r"(\d+)-Year", str(s))) else np.nan),
                         "auf": d["reopening"].eq("Yes"), "betrag": pd.to_numeric(d["offeringAmount"], errors="coerce"), "heute": d["securityTerm"].map(heute)}).dropna(subset=["tag", "jahre"]).drop_duplicates().sort_values("tag").reset_index(drop=True)


def heute(s: str) -> float:
    """Laufzeit beim Verkauf, auf die nächste übliche Laufzeit gerundet. Nachtrag: Manche Zwei- und Fünfjährige werden als Aufstockung alter Sieben- oder Zehnjähriger verkauft."""
    m = re.match(r"(\d+)-Year(?: (\d+)-Month)?", str(s))
    if not m:
        return np.nan
    j = int(m.group(1)) + int(m.group(2) or 0) / 12
    return float(min((2, 3, 5, 7, 10, 20, 30), key=lambda x: abs(x - j)))


def positionen(tage: pd.DatetimeIndex, auk: pd.Series, n: int = 5, kurz: bool = True) -> pd.Series:
    """Position für die Rendite jedes Tages: −1 von Schluss a−n−1 bis Schluss a, +1 von Schluss a bis Schluss a+n. Summiert, begrenzt auf −1 bis +1."""
    p = np.zeros(len(tage))
    for a in np.searchsorted(tage, auk.to_numpy()):
        if a >= len(tage) or tage[a] not in set(auk):
            continue
        if kurz:
            p[max(a - n, 0):a + 1] -= 1
        p[a + 1:a + n + 1] += 1
    return pd.Series(np.clip(p, -1, 1), tage)


def gewinn(pos: pd.Series, ueber: pd.Series, kosten: float = KOSTEN) -> pd.Series:
    wechsel = (pos - pos.shift(1).fillna(0)).abs()
    return pos * ueber - wechsel * kosten - (-pos).clip(lower=0) * LEIHE / 252


def fenster(ueber: pd.Series, auk: pd.Series) -> pd.DataFrame:
    """Je Auktion: Summe der Renditen über dem Zins der fünf Tage bis zum Auktionsschluss und der fünf Tage danach."""
    x, t = ueber.to_numpy(), ueber.index
    z = []
    for tag in auk:
        a = t.searchsorted(tag)
        if a < len(t) and t[a] == tag and a >= 5 and a + 5 < len(t):
            z.append((tag, x[a - 4:a + 1].sum(), x[a + 1:a + 6].sum()))
    return pd.DataFrame(z, columns=["tag", "vor", "nach"])


def kenn(g: pd.Series) -> dict:
    b, t = nw(g.to_numpy(), lags=10)
    k = (1 + g).cumprod()
    return {"pro_jahr": float(g.mean() * 252), "sharpe": sharpe(g), "t": float(t[0]), "verlust": float((k / k.cummax() - 1).min())}


def depot(ueber: dict[str, pd.Series], auk: pd.DataFrame, n: int = 5, kurz: bool = True, kosten: float = KOSTEN, filt=None) -> pd.Series:
    teile = []
    for e, laufzeiten in ETFS.items():
        if e not in ueber:
            continue
        a = auk[auk["jahre"].isin(laufzeiten)]
        a = a if filt is None else a[filt(a)]
        teile.append(gewinn(positionen(ueber[e].index, a["tag"], n, kurz), ueber[e], kosten) / 4)
    return pd.concat(teile, axis=1).fillna(0).sum(axis=1)


def vor_nach(ueber: dict[str, pd.Series], auk: pd.DataFrame, von: str, bis: str) -> tuple[pd.DataFrame, float, float]:
    teile = []
    for e, laufzeiten in ETFS.items():
        if e in ueber:
            f = fenster(ueber[e], auk.loc[auk["jahre"].isin(laufzeiten), "tag"])
            teile.append(f.assign(etf=e))
    x = pd.concat(teile)
    x = x[(x["tag"] >= von) & (x["tag"] <= bis)]
    je = x.groupby("tag")[["vor", "nach"]].mean().sort_index()
    d = je["nach"] - je["vor"]
    _, t = nw(d.to_numpy(), lags=2)
    return x, float(d.mean()), float(t[0])


def monatsende(tage: pd.DatetimeIndex):
    """True für Auktionen in den letzten fünf Handelstagen eines Monats."""
    rang = pd.Series(1, tage).groupby(tage.to_period("M")).cumsum()
    rest = pd.Series(1, tage).groupby(tage.to_period("M")).transform("sum") - rang
    spaet = set(tage[rest.to_numpy() < 5])
    return lambda a: a["tag"].isin(spaet)


def kurve() -> pd.DataFrame:
    teile = []
    for j in range(1990, 2027):
        try:
            teile.append(pd.read_csv(io.BytesIO(w.holen(KURVE.format(j=j), f"zinskurve_{j}.csv", tage=30 if j < 2026 else 2))))
        except Exception as e:  # noqa: BLE001
            print("Zinskurve", j, str(e)[:100], flush=True)
    d = pd.concat(teile, ignore_index=True)
    d.index = pd.to_datetime(d["Date"], format="%m/%d/%Y")
    return d.sort_index()[["2 Yr", "5 Yr", "10 Yr", "30 Yr"]].apply(pd.to_numeric, errors="coerce")


def renditeweg(y: pd.DataFrame, auk: pd.DataFrame) -> dict:
    """Mittlere Änderung der Rendite (bp) von 10 Tagen vor bis 10 nach der Auktion, gegen den Schluss am Auktionstag."""
    aus = {}
    for jahre, spalte in ((2, "2 Yr"), (5, "5 Yr"), (10, "10 Yr"), (30, "30 Yr")):
        s = y[spalte].dropna()
        t, x = s.index, s.to_numpy()
        for name, (a0, a1) in {"bis2008": ("1990-01-01", "2008-06-30"), "ab2008": (VON, BIS)}.items():
            wege = []
            for tag in auk.loc[(auk["jahre"] == jahre) & (auk["tag"] >= a0) & (auk["tag"] <= a1), "tag"]:
                a = t.searchsorted(tag)
                if a < len(t) and t[a] == tag and a >= 10 and a + 10 < len(t):
                    wege.append((x[a - 10:a + 11] - x[a]) * 100)
            aus.setdefault(str(jahre), {})[name] = {"anzahl": len(wege), "weg": np.mean(wege, axis=0).round(2).tolist() if wege else []}
    return aus


def etfweg(ueber: dict[str, pd.Series], auk: pd.DataFrame, von: str, bis: str) -> list[float]:
    """Mittlere aufsummierte Rendite über dem Zins (bp) von 10 Tagen vor bis 10 nach der Auktion, null am Auktionsschluss."""
    wege = []
    for e, laufzeiten in ETFS.items():
        if e not in ueber:
            continue
        s = ueber[e]
        k, t = np.r_[0, s.to_numpy().cumsum()], s.index
        for tag in auk.loc[auk["jahre"].isin(laufzeiten) & (auk["tag"] >= von) & (auk["tag"] <= bis), "tag"]:
            a = t.searchsorted(tag)
            if a < len(t) and t[a] == tag and a >= 10 and a + 10 < len(t):
                wege.append((k[a - 9:a + 12] - k[a + 1]) * 1e4)
    return np.mean(wege, axis=0).round(2).tolist()


def auswerten(ueber: dict[str, pd.Series], auk: pd.DataFrame, y: pd.DataFrame | None = None) -> dict:
    g = depot(ueber, auk)
    p, z = g.loc[VON:BIS], slice(VON, BIS)
    h = kenn(p)
    haelften = [float(p.loc[:HALB].iloc[:-1].mean() * 252) if len(p.loc[:HALB]) > 1 else float("nan"), float(p.loc[HALB:].mean() * 252)]
    ereignisse, diff, tdiff = vor_nach(ueber, auk, VON, BIS)
    kriterien = [
        {"text": "Tagesgewinn nach Kosten, t-Wert", "wert": h["t"], "grenze": 3, "erfuellt": bool(h["pro_jahr"] > 0 and h["t"] >= 3)},
        {"text": "Plus in beiden Hälften, schwächere Hälfte pro Jahr", "wert": min(haelften), "grenze": 0, "erfuellt": bool(min(haelften) > 0)},
        {"text": "Nach der Auktion mehr Rendite als davor, t-Wert", "wert": tdiff, "grenze": 2, "erfuellt": bool(diff > 0 and tdiff >= 2)},
    ]
    urteil = "haelt" if all(k["erfuellt"] for k in kriterien) else "teils" if h["pro_jahr"] > 0 and h["t"] >= 2 else "kippt"
    halten = pd.concat([ueber[e].loc[z] for e in ueber], axis=1).fillna(0).mean(axis=1)
    alt = depot(ueber, auk).loc[PAPER_AB:"2008-06-30"]
    _, d_alt, t_alt = vor_nach(ueber, auk, PAPER_AB, "2008-06-30")
    tage = next(iter(ueber.values())).index
    varianten = {
        "fenster_3": kenn(depot(ueber, auk, 3).loc[z]), "fenster_10": kenn(depot(ueber, auk, 10).loc[z]), "nur_kaufen": kenn(depot(ueber, auk, kurz=False).loc[z]),
        "ohne_monatsende": kenn(depot(ueber, auk, filt=lambda a, f=monatsende(tage): ~f(a)).loc[z]), "nur_erste": kenn(depot(ueber, auk, filt=lambda a: ~a["auf"]).loc[z]),
        "doppelte_kosten": kenn(depot(ueber, auk, kosten=2 * KOSTEN).loc[z]), "vor_kosten": kenn(depot(ueber, auk, kosten=0).loc[z]),
        "ab_august_2013": kenn(g.loc["2013-08-01":BIS]), "ohne_2009_2011": kenn(pd.concat([g.loc[VON:"2008-12-31"], g.loc["2012-01-01":BIS]]))}
    if "heute" in auk and auk["heute"].notna().any():
        a2 = auk.assign(jahre=auk["heute"].fillna(auk["jahre"]))
        _, d2, t2 = vor_nach(ueber, a2, VON, BIS)
        varianten["laufzeit_beim_verkauf"] = kenn(depot(ueber, a2).loc[z]) | {"differenz_bp": d2 * 1e4, "t_differenz": t2, "anders": int((auk["heute"].notna() & (auk["heute"] != auk["jahre"]) & (auk["tag"] >= VON)).sum())}
    etf = {}
    for e, laufzeiten in ETFS.items():
        if e in ueber:
            a = auk[auk["jahre"].isin(laufzeiten)]
            f = fenster(ueber[e], a["tag"])
            f = f[(f["tag"] >= VON) & (f["tag"] <= BIS)]
            etf[e] = kenn(gewinn(positionen(ueber[e].index, a["tag"]), ueber[e]).loc[z]) | {"auktionen": int(len(f)), "vor_bp": float(f["vor"].mean() * 1e4), "nach_bp": float(f["nach"].mean() * 1e4), "halten": sharpe(ueber[e].loc[z])}
    monat = lambda s: [round(float(q), 6) for q in s.resample("ME").sum()]
    aus = {"urteil": urteil, "von": VON, "bis": BIS, "kriterien": kriterien, "kennzahlen": {
        "haupt": h, "haelften": haelften, "vor_bp": float(ereignisse["vor"].mean() * 1e4), "nach_bp": float(ereignisse["nach"].mean() * 1e4), "differenz_bp": diff * 1e4, "t_differenz": tdiff,
        "auktionstage": int(ereignisse["tag"].nunique()), "halten": {"sharpe": sharpe(halten), "pro_jahr": float(halten.mean() * 252)}, "im_markt": float((depot(ueber, auk, kosten=0, kurz=True) != 0).loc[z].mean()),
        "paperzeit": kenn(alt) | {"differenz_bp": d_alt * 1e4, "t_differenz": t_alt}, "varianten": varianten, "etf": etf,
        "jahre": {str(j): float(x.sum()) for j, x in p.groupby(p.index.year)}, "auktionen_gesamt": int(len(auk)), "korrelation_halten": float(p.corr(halten))},
        "bild": {"etfweg": {"bis2008": etfweg(ueber, auk, PAPER_AB, "2008-06-30"), "ab2008": etfweg(ueber, auk, VON, BIS)}, "datum": [str(t.date()) for t in p.resample("ME").sum().index], "regel": monat(p), "halten": monat(halten)}}
    if y is not None:
        aus["bild"]["renditeweg"] = renditeweg(y, auk)
    return aus


def rechnen() -> dict:
    auk = auktionen()
    print("Auktionen", len(auk), auk["tag"].min(), auk["tag"].max(), auk.groupby("jahre").size().to_dict(), flush=True)
    ueber = {}
    for e in ETFS:
        s = w.yahoo(e)["Close"]
        r = s.pct_change().dropna()
        ueber[e] = (r - w.geldmarkt(r.index)).rename(e)
        print(e, r.index[0].date(), len(r), flush=True)
    try:
        y = kurve()
    except Exception as e:  # noqa: BLE001
        print("Zinskurve fehlt:", str(e)[:200])
        y = None
    return auswerten(ueber, auk[auk["tag"] <= BIS], y)
