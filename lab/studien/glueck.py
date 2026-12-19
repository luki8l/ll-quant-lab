"""Studie 10: Kann eine Formel vorher warnen, dass ein Rücktest nur Glück war? Bailey, Borwein, López de Prado, Zhu (2017).

Vor der Rechnung festgelegt, wo REGELN.md Spielraum lässt:
- Signal zum Schluss von Tag t, Handel zum Schluss von t+1, Ertrag ab t+2. Ein Wechsel von +1 auf -1 sind zwei Seiten, also 20 bp.
- Kalender-Regel k verdient die Rendite des k-ten Handelstags: Kauf am Schluss davor, Verkauf am Schluss des Tages. Der Börsenkalender ist vorher bekannt.
- Gleichstand (Unterschied unter einem Millionstel): Position bleibt. Vor dem ersten Ausbruch ist die Ausbruchsregel nicht investiert.
- Alle 57 Regeln eines Markts starten am selben Tag, sobald jede 252 Tage Vorlauf hat. Bleibt beim Teilen in 16 Blöcke ein Rest, fallen die ältesten Tage weg.
- PBO = Anteil der 12.870 Aufteilungen mit Logit unter null. Rang im Test: 1 = beste der 57 Regeln, 0 = schlechteste.
- Teil B: PBO aus Tagesrenditen über Cash, Sharpe Ratios wie überall im Lab aus Monatsrenditen über Cash, mit Bremse und Kosten.
- „Nur Gold“ hängt nicht vom Gedächtnis ab, „nur Zinskurve“ fast nicht. Einige der 45 Varianten sind also gleich (`verschieden`). Gerechnet wird mit allen 45, wie in der Regel.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import norm, spearmanr

from .. import v3
from ..data import CACHE, COUNTRIES, NAMES, SECTORS, TEN, download, raw
from ..sim import stats
from .werkzeug import BP

MAERKTE = TEN + SECTORS + COUNTRIES
ENDE = pd.Timestamp("2016-12-31")  # letzter Tag des Rückblicks
KOSTEN = 10 * BP
BLOECKE, VORLAUF, GLEICH = 16, 252, 1e-6
KURZ, LANG = (1, 5, 10, 20), (50, 100, 150, 200, 250)
MOMENTUM, AUSBRUCH, UMKEHR, KALENDER = (21, 42, 63, 126, 189, 252), (20, 55, 100, 200), (1, 2, 3, 5, 10, 21), range(1, 22)
MONATE = (1, 3, 6)
MOTOREN = [k for n in range(1, 5) for k in combinations(range(4), n)]


# --- Maße -------------------------------------------------------------------------------------------------------------

def sharpe(x: np.ndarray) -> np.ndarray:
    """Sharpe Ratio pro Jahr je Spalte aus Tagesrenditen, ohne Zins."""
    s = x.std(axis=0, ddof=1)
    return np.divide(x.mean(axis=0), s, out=np.zeros_like(s), where=s > 0) * 252**.5


def pbo(m: np.ndarray, s: int = BLOECKE) -> float:
    """Wahrscheinlichkeit der Überanpassung nach CSCV. Zeilen sind Tage, Spalten Varianten."""
    lang, n = len(m) // s, m.shape[1]
    b = m[len(m) - lang * s:].reshape(s, lang, n)
    x, xx = b.sum(axis=1), (b**2).sum(axis=1)
    rein = np.array([[k in a for k in range(s)] for a in combinations(range(s), s // 2)], float)

    def sr(w: np.ndarray) -> np.ndarray:
        mittel = w @ x / (lang * s / 2)
        var = np.maximum(w @ xx / (lang * s / 2) - mittel**2, 0)
        return np.divide(mittel, np.sqrt(var), out=np.zeros_like(var), where=var > 1e-18)

    raus = sr(1 - rein)
    sieger = np.take_along_axis(raus, sr(rein).argmax(axis=1)[:, None], axis=1)
    rang = 1 + (raus < sieger).sum(axis=1)  # 1 = schlechteste, n = beste
    return float((2 * rang < n + 1).mean())  # Logit von Rang / (n + 1) unter null


def huerde(streuung: float, n: int) -> float:
    """Sharpe Ratio, die der beste von n wertlosen Versuchen im Schnitt hätte (Bailey, López de Prado 2014)."""
    g = np.euler_gamma
    return float(streuung * ((1 - g) * norm.ppf(1 - 1 / n) + g * norm.ppf(1 - 1 / (n * np.e))))


# --- Teil A: 57 Regeln je Markt ---------------------------------------------------------------------------------------

def signale(p: pd.Series) -> pd.DataFrame:
    """Die 36 Kursregeln: +1, -1, oder 0 vor dem ersten Signal. Zeile t kennt nur Kurse bis t."""
    v = lambda x: pd.Series(np.where(x.abs() < GLEICH, 0.0, np.sign(x)), p.index).mask(x.isna())  # leer, solange die Historie fehlt
    out = {f"Schnitt {k}/{n}": v(p.rolling(k).mean() / p.rolling(n).mean() - 1) for k in KURZ for n in LANG}
    out |= {f"Momentum {n}": v(p / p.shift(n) - 1) for n in MOMENTUM}
    for n in AUSBRUCH:
        alt = p.shift(1).rolling(n)
        out[f"Ausbruch {n}"] = (p > alt.max() * (1 + GLEICH)).astype(float) - (p < alt.min() * (1 - GLEICH)).astype(float)
    out |= {f"Umkehr {n}": -v(p / p.shift(n) - 1) for n in UMKEHR}
    return pd.DataFrame(out).replace(0.0, np.nan).ffill().fillna(0.0)


def renditen(p: pd.Series) -> pd.DataFrame:
    """Tagesrenditen aller 57 Regeln nach Kosten, ab dem ersten Tag, an dem alle Regeln laufen."""
    s = signale(p)
    tag = pd.Series(1, p.index).groupby(p.index.to_period("M")).cumsum().to_numpy()  # der wievielte Handelstag im Monat
    nach = np.hstack([np.vstack([np.zeros(s.shape[1]), s.to_numpy()[:-1]]),  # Position nach dem Schluss von Tag t
                      np.vstack([(tag[1:, None] == np.array(KALENDER)).astype(float), np.zeros(len(KALENDER))])])
    vor = np.vstack([np.zeros(nach.shape[1]), nach[:-1]])
    r = p.pct_change().fillna(0).to_numpy()[:, None]
    x = (1 + vor * r) * (1 - KOSTEN * np.abs(nach - vor)) - 1
    return pd.DataFrame(x, p.index, [*s.columns, *(f"Handelstag {k}" for k in KALENDER)]).iloc[VORLAUF + 2:]


def markt(p: pd.Series) -> dict:
    x = renditen(p)
    alt, neu = x[:ENDE], x[ENDE + pd.Timedelta(days=1):]
    a, n = sharpe(alt.to_numpy()), sharpe(neu.to_numpy())
    k = int(a.argmax())
    return {"von": str(alt.index[0].date()), "pbo": pbo(alt.to_numpy()), "sieger": x.columns[k], "sharpe_rueck": float(a[k]), "sharpe_test": float(n[k]),
            "rang": float((n < n[k]).sum() / (len(n) - 1))}


def vergleichen(maerkte: dict[str, dict]) -> dict:
    """Rangkorrelation von PBO und von der Sharpe Ratio im Rückblick mit dem Rang im Test, dazu das Urteil."""
    d = pd.DataFrame(maerkte).T
    rho = {k: float(spearmanr(d[s].astype(float), d["rang"].astype(float)).statistic) for k, s in (("pbo", "pbo"), ("sharpe", "sharpe_rueck"))}
    ok = [rho["pbo"] <= -.30, abs(rho["pbo"]) > abs(rho["sharpe"])]
    return {"korrelation": rho, "ok": ok, "urteil": ("kippt", "teils", "haelt")[sum(ok)]}


def eichung(n: int = 144) -> dict:
    """Dieselben 57 Regeln auf reinen Zufallskursen (7,5 % Rendite, 16 % Schwankung pro Jahr, 1998 bis 2026): So sieht Glück aus."""
    z, tage = np.random.default_rng(20261220), pd.bdate_range("1998-01-01", "2026-12-18")
    d = pd.DataFrame([markt(pd.Series(np.cumprod(1 + z.normal(.0003, .01, len(tage))), tage)) for _ in range(n)])
    return {"maerkte": n, "pbo": float(d["pbo"].mean()), "rang": float(d["rang"].mean()), "sharpe_rueck": float(d["sharpe_rueck"].mean()), "sharpe_test": float(d["sharpe_test"].mean()), "anteil_negativ": float((d["sharpe_test"] < 0).mean())}


# --- Teil B: Equity Alpha 3.0 als Gitter ------------------------------------------------------------------------------

@dataclass
class Variante(v3.House):
    """Equity Alpha 3.0 mit weniger Motoren oder kürzerem Gedächtnis. Alle vier und sechs Monate ergeben genau die Endversion."""
    motoren: tuple = (0, 1, 2, 3)
    monate: int = v3.MONTHS

    def raw_engines(self, i: int) -> list:
        return [w if e in self.motoren else None for e, w in enumerate(super().raw_engines(i))]

    def decide(self, i: int) -> np.ndarray:
        """Wie House.decide, nur mit eigener Zahl von Monatssignalen."""
        past = [i] + [j for j in self.me if j < i][::-1][: self.monate - 1]
        now = self.raw_engines(i)
        rows = np.zeros((4, self.p.shape[1]))
        for n, j in enumerate(past):
            for e, w in enumerate(self.raw_engines(j)):
                if now[e] is not None and w is not None:
                    rows[e] += .5 ** (n + 1) * w
        alpha, beta = self.vol(rows.sum(axis=0), i), self.beta_at(i)
        m = np.vstack([.5 * beta / self.vol(beta, i), .5 * rows / alpha if alpha > 0 else rows * 0])
        total = m.sum(axis=0)
        return m * min(self.target / self.vol(total, i), self.gross / np.abs(total).sum())


def gitter(h: v3.House) -> dict[tuple, pd.Series]:
    """Fondswert aller 45 Varianten. Die Motoren werden nur einmal gerechnet."""
    return {(k, n): Variante(h.id, h.px, h.slope, h.signals, h.beta, h.target, h.max_vol, h.max_dd, motoren=k, monate=n, _cache=h._cache).run().nav
            for k in MOTOREN for n in MONATE}


def labor(h: v3.House) -> dict:
    end, cash = h.run().nav, h.px["CASH"]
    navs = gitter(h)
    voll = (MOTOREN[-1], v3.MONTHS)
    assert navs[voll].equals(end), "volle Variante weicht von der Endversion ab"
    m = pd.DataFrame(navs).pct_change().iloc[1:].sub(cash.pct_change().reindex(end.index).iloc[1:], axis=0)
    sr = {k: stats(n, cash)["sharpe"] for k, n in navs.items()}
    p, streuung, jahre = pbo(m.to_numpy()), float(np.std(list(sr.values()), ddof=1)), (end.index[-1] - end.index[0]).days / 365.25
    return {"pbo": p, "varianten": len(sr), "verschieden": len({round(float(n.iloc[-1]), 9) for n in navs.values()}), "ampel": "unauffaellig" if p <= .20 else "unklar" if p <= .40 else "warnlampe", "sharpe_end": sr[voll], "huerde": huerde(streuung, len(sr)),
            "huerde_unabhaengig": huerde(jahre**-.5, len(sr)), "streuung": streuung, "platz": 1 + sum(x > sr[voll] for x in sr.values()), "sharpe_markt": stats(h.run_bench().nav, cash)["sharpe"],
            "korrelation": float(m.corr().to_numpy()[np.triu_indices(len(sr), 1)].mean()), "von": str(end.index[0].date()), "bis": str(end.index[-1].date()),
            "verteilung": [{"motoren": [v3.ENGINES[e] for e in k], "monate": n, "sharpe": x} for (k, n), x in sr.items()]}


# --- Alles zusammen ---------------------------------------------------------------------------------------------------

def laden() -> dict[str, pd.Series]:
    """Kurse wie bei den Fonds. Lädt nur, was im Zwischenspeicher fehlt, und zeigt die Plausibilität im Protokoll."""
    fehlt = [t for t in [*MAERKTE, "ACWI", "BIL", "SHY", "^TNX", "^IRX"] if not (CACHE / f"{t.replace('^', '_')}.csv").exists()]
    if fehlt:
        download(fehlt)
    tage, out = raw("SPY").index, {}
    for t in MAERKTE:
        s = raw(t)
        p = out[t] = s.reindex(tage).ffill().dropna()
        r = p.pct_change().dropna()
        print(f"{t:4} {p.index[0].date()} bis {p.index[-1].date()}  {len(p)} Tage  aufgefüllt {int((~p.index.isin(s.index)).sum())}  fremd {int((~s.index.isin(tage)).sum())}"
              f"  unverändert {(r.abs() < GLEICH).mean():.1%}  größte Bewegung {r.loc[r.abs().idxmax()]:+.1%} am {r.abs().idxmax().date()}")
    return out


def rechnen() -> dict:
    kurse = laden()
    maerkte = {t: {"name": NAMES[t]} | markt(p) for t, p in kurse.items()}
    v, lab, zufall = vergleichen(maerkte), labor(v3.make("equity")), eichung()
    d = pd.DataFrame(maerkte).T
    schnitt = {"rueckblick": float(d["sharpe_rueck"].mean()), "test": float(d["sharpe_test"].mean())}
    rho, negativ = v["korrelation"], float((d["sharpe_test"] < 0).mean())
    neu = kurse["SPY"][ENDE + pd.Timedelta(days=1):].index
    kurz, lang = d["von"].idxmax(), d["von"].idxmin()
    return {
        "urteil": v["urteil"], "von": str(neu[0].date()), "bis": str(neu[-1].date()),
        "kriterien": [{"text": "Rangkorrelation zwischen PBO und späterem Rang höchstens −0,30", "wert": rho["pbo"], "grenze": -.30, "erfuellt": v["ok"][0]},
                      {"text": "PBO warnt deutlicher als die Sharpe Ratio im Rückblick (Betrag der Rangkorrelation)", "wert": abs(rho["pbo"]), "grenze": abs(rho["sharpe"]), "erfuellt": v["ok"][1]}],
        "kennzahlen": {"maerkte": len(d), "regeln": 57, "korrelation_pbo": rho["pbo"], "korrelation_sharpe": rho["sharpe"], "zufallsstreuung": (len(d) - 1) ** -.5, "pbo_mittel": float(d["pbo"].mean()),
                       "rang_mittel": float(d["rang"].mean()), "anteil_untere_haelfte": float((d["rang"] < .5).mean()), "lab_pbo": lab["pbo"], "lab_ampel": lab["ampel"], "lab_sharpe": lab["sharpe_end"], "lab_huerde": lab["huerde"], "eichung_zufall": zufall},
        "bild": {"maerkte": maerkte, "korrelation": rho, "lab": lab, "schnitt": schnitt, "anteil_negativ": negativ},
        "hinweise": ["Die 36 Märkte laufen ähnlich. Das sind weniger als 36 unabhängige Fälle.",
                     f"Der Rückblick ist unterschiedlich lang: {NAMES[lang]} ab {d['von'][lang][:4]}, {NAMES[kurz]} erst ab {d['von'][kurz][:4]}.",
                     f"Selbst auf reinen Zufallskursen liegt PBO bei diesen 57 Regeln im Mittel nur bei {zufall['pbo'] * 100:.0f} %, weil Kosten und der Aufwärtsdrang die Regeln immer gleich sortieren.",
                     "Von den 118 echten Versuchen zu Equity Alpha 3.0 sind keine Renditereihen gespeichert. Die 45 Varianten sind nachgebaut.",
                     "Alle 45 Varianten enthalten zur Hälfte denselben Markt. Die Hürde aus ihrer Streuung ist deshalb niedrig."],
    }
