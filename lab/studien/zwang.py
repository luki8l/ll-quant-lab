"""Studie 23: Wird man bezahlt, wenn man kauft, was andere verkaufen müssen? Regeln: REGELN.md, Nr. 23. Daten: data.binance.vision, Stundenkerzen."""
from __future__ import annotations

import itertools
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from lab.studien import binance as bn
from lab.studien import werkzeug as w
from lab.studien.flaeche import alpha, sharpe

BIS, FRISCH, PRUEFUNG = "2026-11-30 23:00", "2026-12-19 23:00", "2023-01-02"
UMSATZ, GROSS, SPERRE, PLAETZE = 20e6, 200e6, 24, 20
KC, KB = 15e-4, 6e-4
VARIANTEN = list(itertools.product((.05, .10, .15), (0, 5), (4, 24, 72), (False, True)))
name = lambda v: f"{round(v[0] * 100)}%{' Umsatz' if v[1] else ''} {v[2]}h{' mit BTC' if v[3] else ''}"


# ---------- Daten ----------
def kerzen(b: bytes) -> pd.DataFrame:
    z = pd.DataFrame(bn.zip_csv(b))
    stueck, umsatz, schluss = z[5].astype(float).to_numpy(), z[7].astype(float).to_numpy(), z[4].astype(float).to_numpy()
    mittel = np.divide(umsatz, stueck, out=np.full(len(z), np.nan), where=stueck > 0)
    tief, hoch = z[3].astype(float).to_numpy(), z[2].astype(float).to_numpy()
    mittel = np.clip(mittel, tief, hoch)  # nur Rundung
    return pd.DataFrame({"schluss": schluss, "mittel": mittel, "umsatz": umsatz}, bn.zeit(z[0]).floor("h"))


def zahlungen(b: bytes) -> pd.DataFrame:
    z = pd.DataFrame(bn.zip_csv(b))
    return pd.DataFrame({"f": z[2].astype(float).to_numpy()}, bn.zeit(z[0]).round("h"))


def reihe(prefix: str, lesen) -> pd.DataFrame | None:
    d = [lesen(r.content) for x in bn.liste(prefix, False) if (r := bn.hole(bn.DATEI + x)).ok and len(bn.zip_csv(r.content))]
    if not d:
        return None
    d = pd.concat(d)
    return d[~d.index.duplicated(keep="last")].sort_index().astype(np.float32)


def laden() -> dict[str, pd.DataFrame]:
    felder, ort = ["schluss", "mittel", "umsatz", "f"], w.ORT
    if all((ort / f"zwang_{x}.parquet").exists() for x in felder):
        return {x: pd.read_parquet(ort / f"zwang_{x}.parquet") for x in felder}
    perps = bn.krypto_perps()
    std = pd.date_range("2020-01-01", FRISCH, freq="h")

    def einer(p):
        k = reihe(f"data/futures/um/monthly/klines/{p}/1h/", kerzen)
        if k is None:
            return None
        tag = k["umsatz"].resample("D").sum()
        if p != "BTCUSDT" and not (tag.rolling(30, min_periods=30).median() >= UMSATZ).any():
            return None
        if k.index[-1] >= pd.Timestamp("2026-11-30"):
            neu = [kerzen(r.content) for t in pd.date_range("2026-12-01", "2026-12-19") if (r := bn.hole(f"{bn.DATEI}data/futures/um/daily/klines/{p}/1h/{p}-1h-{t:%Y-%m-%d}.zip")).ok]
            k = pd.concat([k, *neu]).astype(np.float32) if neu else k
        f = reihe(f"data/futures/um/monthly/fundingRate/{p}/", zahlungen)
        return k.reindex(std), (pd.Series(0.0, std) if f is None else f["f"].reindex(std).fillna(0)).astype(np.float32)

    with ThreadPoolExecutor(24) as ex:
        roh = {p: x for p, x in zip(perps, ex.map(einer, perps)) if x is not None}
    print("Perps", len(perps), "je groß genug", len(roh), flush=True)
    d = {x: pd.DataFrame({p: a[0][x] for p, a in roh.items()}) for x in felder[:3]} | {"f": pd.DataFrame({p: a[1] for p, a in roh.items()})}
    ort.mkdir(parents=True, exist_ok=True)
    for x, t in d.items():
        t.to_parquet(ort / f"zwang_{x}.parquet")
    return d


# ---------- Rechnung ----------
class Markt:
    def __init__(self, d: dict[str, pd.DataFrame], zins_tag: pd.Series):
        self.std, self.coins = d["schluss"].index, list(d["schluss"])
        self.b = self.coins.index("BTCUSDT")
        self.S, self.M, self.U, self.F = (d[x].to_numpy(np.float64) for x in ("schluss", "mittel", "umsatz", "f"))
        self.letzte = np.array([np.flatnonzero(np.isfinite(self.S[:, c]))[-1] for c in range(len(self.coins))])
        self.Sf = pd.DataFrame(self.S).ffill().to_numpy()
        self.r = np.full_like(self.S, np.nan)
        self.r[1:] = self.S[1:] / self.S[:-1] - 1
        tag = d["umsatz"].resample("D").sum(min_count=1)
        med = tag.rolling(30, min_periods=30).median().shift(1)
        self.med = med.reindex(self.std.normalize()).to_numpy()
        self.schub = self.U / pd.DataFrame(self.U).rolling(168, min_periods=100).mean().shift(1).to_numpy()
        self.zins = zins_tag.reindex(self.std.normalize()).ffill().to_numpy() / 24
        self.zsum = np.r_[0, np.cumsum(self.zins)]
        self._kauf: dict = {}

    def ereignisse(self, x: float, schub: float, halten: int) -> list[tuple[int, int]]:
        """(Stunde, Coin), je Coin 24 Stunden oder bis zum Verkauf gesperrt. Große Abstürze zuerst."""
        ja = (self.r <= -x) & (self.med >= UMSATZ)
        if schub:
            ja &= self.schub >= schub
        ja[:, self.b] = False
        t, c = np.nonzero(ja)
        o = np.lexsort((self.r[t, c], t))
        return list(zip(t[o].tolist(), c[o].tolist()))

    def kauf(self, t: int, c: int, h: int, btc: bool, verzug: int = 0, kf: float = 1.0):
        """Ein Kauf: (erste Stunde, Gewinn je Stunde ohne Hebel nach Kosten) oder None. Schlussrechnung je eingesetztem Dollar."""
        s = (t, c, h, btc, verzug, kf)
        if s in self._kauf:
            return self._kauf[s]
        a, e = t + 1 + verzug, t + 1 + verzug + h
        if e >= len(self.std) or not np.isfinite(self.M[a, c]):
            self._kauf[s] = None
            return None
        g = self._bein(c, a, e, KC * kf)
        if btc:
            g = g - self._bein(self.b, a, e, -KB * kf)
        g = g - self.zins[a:e + 1]
        self._kauf[s] = (a, g)
        return a, g

    def _bein(self, c: int, a: int, e: int, k: float) -> np.ndarray:
        """Gewinn je Stunde eines Beins, gekauft und verkauft zum Stundendurchschnitt. Kosten k je Seite (negativ: für ein verkauftes Bein)."""
        ein, sf = self.M[a, c], self.Sf[a:e + 1, c]
        aus = self.M[e, c] if np.isfinite(self.M[e, c]) and e <= self.letzte[c] else sf[-1]
        kurs = np.r_[ein, sf[:-1], aus]
        g = np.diff(kurs) / ein
        g[1:] -= self.F[a + 1:e + 1, c] * sf[:-1] / ein
        g[0] -= k
        g[-1] -= k * aus / ein
        return g

    def depot(self, v, plaetze: int = PLAETZE, verzug: int = 0, kf: float = 1.0, coins=None, ab: int = 0):
        """Gewinn je Stunde auf ein Kapital von 1 und die Liste der Käufe."""
        x, schub, h, btc = v
        g, liste, gesperrt, frei_ab = np.zeros(len(self.std)), [], {}, []
        for t, c in self.ereignisse(x, schub, h):
            if t < ab or (coins is not None and c not in coins) or gesperrt.get(c, -1) >= t:
                continue
            gesperrt[c] = t + SPERRE - 1
            a = t + 1 + verzug
            frei_ab = [e for e in frei_ab if e >= a]
            if len(frei_ab) >= plaetze or (k := self.kauf(t, c, h, btc, verzug, kf)) is None:
                continue
            g[k[0]:k[0] + len(k[1])] += k[1] / plaetze
            frei_ab.append(a + h)
            gesperrt[c] = max(t + SPERRE - 1, a + h)
            liste.append((t, c, float(k[1].sum())))
        return pd.Series(g, self.std), pd.DataFrame(liste, columns=["t", "c", "g"])


woche = lambda g: g.groupby(g.index.to_period("W-SUN")).sum()


def zahlen(g: pd.Series, k: pd.DataFrame, std: pd.DatetimeIndex, ab: str, bis: str, btc: pd.Series) -> dict:
    g = g.loc[ab:bis]
    u = woche(g).to_numpy()
    x = k.loc[(std[k["t"]] >= ab) & (std[k["t"]] <= bis), "g"].to_numpy()
    if len(x) < 5:
        return {"kaeufe": len(x), "sharpe": float("nan"), "je_kauf": float("nan")}
    a, t, b = alpha(u, woche(btc.loc[ab:bis]).to_numpy())
    v = g.cumsum()
    o = np.sort(x)[:-max(1, int(np.ceil(len(x) / 100)))]
    return {"kaeufe": len(x), "je_kauf": float(x.mean()), "mitte": float(np.median(x)), "treffer": float((x > 0).mean()), "ohne_beste": float(o.mean()), "gewinn": float(u.mean() * 52.18), "schwankung": float(u.std(ddof=1) * 52.18**.5), "sharpe": sharpe(u), "alpha": a, "t": t, "beta": b,
            "verlust": float((v - np.maximum.accumulate(np.r_[0, v])[1:]).min())}


def rechnen() -> dict:
    d = laden()
    tage = pd.date_range("2020-01-01", FRISCH[:10])
    m = Markt(d, w.geldmarkt(tage))
    std = m.std
    btc = pd.Series(np.r_[0, np.nan_to_num(np.diff(m.Sf[:, m.b]) / m.Sf[:-1, m.b])], std) - m.zins
    print("Coins", len(m.coins), "zugelassen im Median", int(np.median((m.med[24 * 200::24] >= UMSATZ).sum(1))), "Ereignisse 5/10/15 %:", [len(m.ereignisse(x, 0, 24)) for x in (.05, .10, .15)], flush=True)
    alle, lauf = [], {}
    for v in VARIANTEN:
        g, k = m.depot(v)
        lauf[name(v)] = g, k
        alle.append({"name": name(v), "x": v[0], "umsatz": v[1], "stunden": v[2], "btc": v[3], "suche": zahlen(g, k, std, "2020-01-01", "2023-01-01 23:00", btc), "pruefung": zahlen(g, k, std, PRUEFUNG, BIS, btc)})
    moeglich = [a for a in alle if a["suche"]["kaeufe"] >= 100 and np.isfinite(a["suche"]["sharpe"])]
    sieger = max(moeglich, key=lambda a: a["suche"]["sharpe"])
    v = next(x for x in VARIANTEN if name(x) == sieger["name"])
    g, k = lauf[name(v)]
    p = sieger["pruefung"]
    kj = k.assign(jahr=std[k["t"]].year)
    jahre = {str(j): {"gewinn": float(g.loc[str(j)].loc[:BIS].sum()), "kaeufe": int((kj["jahr"] == j).sum()), "je_kauf": float(kj.loc[kj["jahr"] == j, "g"].mean())} for j in range(2020, 2027)}
    punkte = [p["alpha"] > 0 and p["t"] >= 3, all(jahre[str(j)]["gewinn"] > 0 for j in range(2023, 2027)), p["ohne_beste"] > 0]
    urteil = "haelt" if all(punkte) else "teils" if p["je_kauf"] > 0 and p["t"] >= 2 else "kippt"

    # nur zur Ansicht
    lebt = {c for c in range(len(m.coins)) if m.letzte[c] >= std.get_loc(pd.Timestamp(BIS))}
    def probe(**kw):
        a, b = m.depot(v, **kw)
        return zahlen(a, b, std, PRUEFUNG, BIS, btc)
    proben = {"eine_stunde_spaeter": probe(verzug=1), "kosten_doppelt": probe(kf=2.0), "zehn_plaetze": probe(plaetze=10), "nur_lebende": probe(coins=lebt)}
    neu_g, neu_k = m.depot(v, ab=std.get_loc(pd.Timestamp("2026-12-01")))
    neu_x = neu_k["g"].to_numpy()
    frisch = {"kaeufe": len(neu_x), "je_kauf": float(neu_x.mean()) if len(neu_x) else None, "treffer": float((neu_x > 0).mean()) if len(neu_x) else None, "gewinn": float(neu_g.sum())}
    ev = [(t, c) for t, c in m.ereignisse(v[0], v[1], v[2]) if t + 72 < len(std) and t <= std.get_loc(pd.Timestamp(BIS))]
    sauber, letzt = [], {}
    for t, c in ev:
        if letzt.get(c, -99) < t - 24:
            sauber.append((t, c))
            letzt[c] = t
    T, C = np.array(sauber).T
    weg = np.stack([m.Sf[T + h, C] / m.S[T, C] - 1 for h in range(0, 73, 2)], 1)
    weg_b = np.stack([m.Sf[T + h, m.b] / m.S[T, m.b] - 1 for h in range(0, 73, 2)], 1)
    vor = np.stack([m.Sf[np.maximum(T - h, 0), C] / m.S[T, C] - 1 for h in range(12, 0, -2)], 1)
    jahr, gross = std[T].year, m.med[T, C] >= GROSS
    mw = lambda q: {"anzahl": int(q.sum()), "coin": weg[q].mean(0).tolist(), "bitcoin": weg_b[q].mean(0).tolist(), "vorher": np.nanmean(vor[q], 0).tolist()}
    wege = {"alle": mw(np.ones(len(T), bool)), "gross": mw(gross), "klein": mw(~gross), **{str(j): mw(jahr == j) for j in range(2020, 2027) if (jahr == j).sum() >= 20}}
    rng = np.random.default_rng(20261220)
    zufall = []
    ki = k[(std[k["t"]] >= PRUEFUNG) & (std[k["t"]] <= BIS)]
    for t, c in zip(ki["t"], ki["c"]):
        mon = std[t].to_period("M")
        a, e = std.searchsorted(mon.start_time), std.searchsorted(mon.end_time)
        for u in rng.integers(a, e, 5):
            q = m.kauf(int(u), int(c), v[2], v[3])
            if q is not None:
                zufall.append(float(q[1].sum()))
    schlimm = k.nsmallest(8, "g")
    gut = k.nlargest(8, "g")
    zeile = lambda q: [[m.coins[c][:-4], str(std[t])[:13], float(x)] for t, c, x in q.itertuples(index=False)]
    rang = float(pd.Series([a["suche"]["sharpe"] for a in moeglich]).corr(pd.Series([a["pruefung"]["sharpe"] for a in moeglich]), method="spearman"))
    mon = g.loc[:BIS].groupby(g.loc[:BIS].index.to_period("M")).sum().cumsum()
    belegt = np.zeros(len(std))
    for t in k["t"]:
        belegt[t + 1:t + 2 + v[2]] += 1 / PLAETZE
    return {"urteil": urteil, "von": PRUEFUNG, "bis": BIS[:10],
            "kriterien": [{"text": "Alpha gegen Bitcoin nach allen Kosten, t-Wert ab 3", "wert": p["t"], "grenze": 3, "erfuellt": punkte[0]},
                          {"text": "In jedem Jahr von 2023 bis 2026 im Plus, schwächstes Jahr", "wert": min(jahre[str(j)]["gewinn"] for j in range(2023, 2027)), "grenze": 0, "erfuellt": punkte[1]},
                          {"text": "Ohne das beste Hundertstel der Käufe noch im Plus, Gewinn je Kauf", "wert": p["ohne_beste"], "grenze": 0, "erfuellt": punkte[2]}],
            "kennzahlen": {"sieger": sieger["name"], "x": v[0], "umsatz": v[1], "stunden": v[2], "btc": v[3], "suche": sieger["suche"], "pruefung": p, "jahre": jahre, "rang": rang, "coins": len(m.coins), "tot": len(m.coins) - len(lebt), "belegt": float(belegt[std.get_loc(pd.Timestamp(PRUEFUNG)):std.get_loc(pd.Timestamp(BIS))].mean()),
                           "zufall": float(np.mean(zufall)), "frisch": frisch},
            "bild": {"alle": alle, "proben": proben, "wege": wege, "schlechteste": zeile(schlimm), "beste": zeile(gut), "kurve": {"start": str(mon.index[0]), "reihen": {"gewinn": (100 + 100 * mon).round(2).tolist()}}}}
