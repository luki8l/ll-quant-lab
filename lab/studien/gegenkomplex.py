"""Gegenprüfung Nr. 35 Komplexität: Kelly, Malamud, Zhou (2024) gegen Nagel (2025), unabhängig vom Lab-Code.

Regeln in REGELN.md, Nr. 35. Daten: Monatsdatei von Amit Goyal (öffentliche Google-Tabelle), nur auf GitHub geladen.
Ridge in dualer Form: Mit 12 Trainingsmonaten reichen 12x12-Matrizen statt 12.000x12.000.
Im Ergebnis stehen nur Kennzahlen, keine Reihen aus der Datei.

Lesarten, vor dem Lauf festgelegt:
- Ridge wie bei KMZ mit 1/T: beta = (zI + S'S/T)^-1 S'R/T, also Strafe lambda = z*T mit T = 12.
- Standardabweichung im Fenster mit ddof=0, Varianz der Prädiktoren für Nagel ebenso.
- Überrendite des Vormonats: die Überrendite des Monats s steckt im Merkmal von s, das die Rendite von s+1 vorhersagt.
- Prädiktor geteilt durch die Standardabweichung aller Monate bis zu seinem eigenen Monat (einmalige Aufbereitung).
- Nagels Fenster: dieselben 12 Trainingsmonate s = t-12 bis t-1. Kontrolllauf: 15 Reihen aus unabhängigem Zufall,
  gleiche Aufbereitung; verglichen mit demselben Momentum wie die Hauptzeile."""
from __future__ import annotations

import io
import time

import numpy as np
import pandas as pd

from .werkzeug import holen

URL = "https://docs.google.com/spreadsheets/d/1bM7vCWd3WOt95Sf9qjLPZjoiafgF_8EG/gviz/tq?tqx=out:csv&sheet=Monthly"
T, RICHTUNGEN, ZIEHUNGEN, SEED, GAMMA, MIN_STD, LAGS = 12, 6000, 100, 35, 2.0, 36, 6
Z, Z_OHNE = 1e3, 1e-3
SEED_ZUFALL = 3535  # Zufallsprädiktoren für den Kontrolllauf, vor dem Lauf festgelegt
SPALTEN = ["yyyymm", "Index", "D12", "E12", "b/m", "tbl", "AAA", "BAA", "lty", "ntis", "Rfree", "infl", "ltr", "corpr", "svar", "CRSP_SPvw"]
NAMEN = ["dfy", "infl", "svar", "de", "lty", "tms", "tbl", "dfr", "dp", "dy", "ltr", "ep", "bm", "ntis", "rvor"]
ZEITEN = {"ganz": (None, None), "1930-2020": (1930, 2020), "1930-1974": (1930, 1974), "1975-2020": (1975, 2020), "ab 2021": (2021, None)}


# --- Daten ------------------------------------------------------------------------------------------------------------

def lesen(roh: bytes) -> tuple[pd.DataFrame, list[str]]:
    """Goyal-Tabelle als Zahlen, Index = Monat. Tausenderkommas, Anführungszeichen und leere Zellen werden verkraftet."""
    d = pd.read_csv(io.BytesIO(roh), dtype=str, keep_default_na=False)
    hinweise = []
    namen = {c.strip().lower(): c for c in d.columns}
    wahl = {}
    for s in SPALTEN:
        k = s.lower()
        treffer = namen.get(k) or next((c for n, c in namen.items() if n.startswith(k + " ")), None)
        if treffer is None:
            raise RuntimeError(f"Goyal: Spalte {s} fehlt, da sind {list(d.columns)[:30]}")
        if treffer.strip().lower() != k:
            hinweise.append(f"Spaltenkopf '{treffer[:40]}' als {s} gelesen (Kopf mit erster Zeile verschmolzen).")
        wahl[s] = treffer
    z = pd.DataFrame({s: pd.to_numeric(d[c].astype(str).str.replace(",", "", regex=False).str.strip(), errors="coerce") for s, c in wahl.items()})
    z = z[z["yyyymm"].notna()]
    ym = z.pop("yyyymm").round().astype(int)
    z.index = pd.PeriodIndex([pd.Period(year=int(v // 100), month=int(v % 100), freq="M") for v in ym])
    if z.index.duplicated().any():
        raise RuntimeError(f"Goyal: {int(z.index.duplicated().sum())} doppelte Monate")
    z = z.sort_index()
    voll = pd.period_range(z.index[0], z.index[-1], freq="M")
    if len(voll) != len(z):
        hinweise.append(f"{len(voll) - len(z)} Monate fehlen in der Datei, als leer eingesetzt.")
        z = z.reindex(voll)
    return z, hinweise


def praediktoren(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """15 Prädiktoren wie bei KMZ, Stand Monatsende, und die Überrendite des Monats (CRSP mit Dividenden minus Rfree)."""
    r = d["CRSP_SPvw"] - d["Rfree"]

    def ln(s: pd.Series) -> pd.Series:
        return np.log(s.where(s > 0))

    x = pd.DataFrame({
        "dfy": d["BAA"] - d["AAA"],
        "infl": d["infl"].shift(1),  # erst einen Monat später bekannt
        "svar": d["svar"],
        "de": ln(d["D12"]) - ln(d["E12"]),
        "lty": d["lty"],
        "tms": d["lty"] - d["tbl"],
        "tbl": d["tbl"],
        "dfr": d["corpr"] - d["ltr"],
        "dp": ln(d["D12"]) - ln(d["Index"]),
        "dy": ln(d["D12"]) - ln(d["Index"].shift(1)),
        "ltr": d["ltr"],
        "ep": ln(d["E12"]) - ln(d["Index"]),
        "bm": d["b/m"],
        "ntis": d["ntis"],
        "rvor": r,
    })
    return x[NAMEN], r


def skalieren(x: pd.DataFrame) -> pd.DataFrame:
    """Jeder Prädiktor durch seine Standardabweichung aller Monate bis zu diesem, mindestens 36, nicht entmittelt."""
    return x / x.expanding(min_periods=MIN_STD).std()


def standardisiert(r: pd.Series) -> pd.Series:
    """Rendite durch die Wurzel des Mittels der 12 quadrierten Renditen davor."""
    return r / np.sqrt((r ** 2).rolling(T).mean().shift(1))


# --- Rechnen ----------------------------------------------------------------------------------------------------------

def stellen(g: np.ndarray, ziele: list[np.ndarray]) -> np.ndarray:
    """Signalmonate t mit allen Daten: Merkmale t-12 bis t, Ziele t-11 bis t+1 (t+1 ist der Monat der Rendite)."""
    ok_g = np.isfinite(g).all(1)
    ok_y = np.logical_and.reduce([np.isfinite(y) for y in ziele])
    return np.array([t for t in range(T, len(g) - 1) if ok_g[t - T:t + 1].all() and ok_y[t - T + 1:t + 2].all()], dtype=int)


def gram(f: np.ndarray, st: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Je Signalmonat die 12x12-Gram-Matrix der Trainingsmerkmale und ihre Skalarprodukte mit dem Merkmal von heute.
    Jedes Merkmal wird durch seine Standardabweichung über die 12 Trainingsmonate geteilt, das von heute durch dieselbe."""
    K, k = np.empty((len(st), T, T)), np.empty((len(st), T))
    for j, t in enumerate(st):
        b = f[t - T:t + 1]
        b = b / b[:T].std(0)
        m = b @ b.T
        K[j], k[j] = m[:T, :T], m[T, :T]
    return K, k


def ridge(K: np.ndarray, k: np.ndarray, y: np.ndarray, lam: float) -> np.ndarray:
    """Duale Form: s'(S'S + lam I)^-1 S'y = k'(K + lam I)^-1 y, für alle Signalmonate zugleich."""
    c = np.linalg.solve(K + lam * np.eye(K.shape[1]), y[..., None])[..., 0]
    return (k * c).sum(1)


def kmz(g: np.ndarray, ziele: dict[str, np.ndarray], st: np.ndarray, lams: dict[str, float],
        richtungen: int = RICHTUNGEN, ziehungen: int = ZIEHUNGEN, seed: int = SEED, wie_lab: bool = False) -> dict[tuple[str, str], np.ndarray]:
    """Mittlere Vorhersage über die Ziehungen, je Ziel und Strafe, für jeden Signalmonat in st.
    wie_lab: Zufallsrichtungen in der Reihenfolge des Lab-Codes gezogen (nur zur Diagnose der Abweichung)."""
    rng = np.random.default_rng(seed)
    lo = int(st.min()) - T
    gn, s = np.nan_to_num(g[lo:]), st - lo
    yw = {n: np.stack([y[t - T + 1:t + 1] for t in st]) for n, y in ziele.items()}  # Ziele R(s+1) für s = t-12 bis t-1
    summe = {(n, l): np.zeros(len(st)) for n in ziele for l in lams}
    for _ in range(ziehungen):
        w = rng.standard_normal((richtungen, g.shape[1])).T if wie_lab else rng.standard_normal((g.shape[1], richtungen))
        a = GAMMA * (gn @ w)
        K, k = gram(np.hstack([np.sin(a), np.cos(a)]), s)
        for l, lam in lams.items():
            for n, y in yw.items():
                summe[n, l] += ridge(K, k, y, lam)
    return {key: v / ziehungen for key, v in summe.items()}


def momentum(g: np.ndarray, y: np.ndarray, st: np.ndarray) -> np.ndarray:
    """Nagel: Kehrwert der mittleren Varianz der Prädiktoren im Trainingsfenster mal linear fallend gewichtetem Mittel
    der letzten 12 Zielrenditen (12/78 für die jüngste bis 1/78)."""
    gew = np.arange(T, 0, -1) / (T * (T + 1) / 2)
    return np.array([(gew * y[t - np.arange(T)]).sum() / g[t - T:t].var(0).mean() for t in st])


# --- Kennzahlen -------------------------------------------------------------------------------------------------------

def nw(y: np.ndarray, x: np.ndarray, lags: int = LAGS) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """OLS mit Konstante, t-Werte nach Newey-West (Bartlett, ohne Kleinstichproben-Korrektur). Gibt b, t, Reste."""
    X = np.column_stack([np.ones(len(y)), x])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ b
    u = X * e[:, None]
    S = u.T @ u
    for l in range(1, lags + 1):
        c = u[l:].T @ u[:-l]
        S += (1 - l / (lags + 1)) * (c + c.T)
    A = np.linalg.inv(X.T @ X)
    return b, b / np.sqrt(np.diag(A @ S @ A)), e


def sharpe(r: np.ndarray) -> float:
    return float(r.mean() / r.std(ddof=1) * np.sqrt(12))


def ir(b: np.ndarray, e: np.ndarray) -> float:
    """Alpha durch Reststreuung, mal Wurzel aus 12."""
    return float(b[0] / np.sqrt((e ** 2).sum() / (len(e) - len(b))) * np.sqrt(12))


def block(pos: np.ndarray, mom: np.ndarray, y: np.ndarray) -> dict:
    """Kennzahlen eines Zeitraums. pos, mom: Positionen am Signalmonat; y: Zielrendite des Folgemonats."""
    s, m = pos * y, mom * y
    b1, t1, e1 = nw(s, y)
    b2, t2, e2 = nw(s, np.column_stack([y, m]))
    b3, t3, e3 = nw(m, y)
    return {"monate": len(y), "sharpe": sharpe(s), "sharpe_markt": sharpe(y),
            "alpha_t_markt": float(t1[0]), "ir_markt": ir(b1, e1), "beta_markt": float(b1[1]),
            "alpha_t_markt_mom": float(t2[0]), "ir_markt_mom": ir(b2, e2), "beta_mom": float(b2[2]), "t_beta_mom": float(t2[2]),
            "korr_mom": float(np.corrcoef(s, m)[0, 1]), "korr_pos": float(np.corrcoef(pos, mom)[0, 1]),
            "pos_mittel": float(pos.mean()), "pos_anteil_lang": float((pos > 0).mean()),
            "mom_sharpe": sharpe(m), "mom_alpha_t_markt": float(t3[0]), "mom_ir_markt": ir(b3, e3)}


def zeiten(pos: np.ndarray, mom: np.ndarray, y: np.ndarray, jahre: np.ndarray) -> dict:
    out = {}
    for name, (a, b) in ZEITEN.items():
        m = np.ones(len(y), bool) if a is None and b is None else (jahre >= (a or 0)) & (jahre <= (b or 9999))
        if m.sum() > 2 * LAGS + 3:
            out[name] = block(pos[m], mom[m], y[m])
    return out


def urteil(t1: float, t2: float) -> str:
    """Hält: Alpha gegen den Markt (t >= 2) und es bleibt mit Momentum. Teils: es verschwindet mit Momentum. Kippt: kein Alpha."""
    if t1 < 2:
        return "kippt"
    return "haelt" if t2 >= 2 else "teils"


def auswerten(d: pd.DataFrame, hinweise: list[str], richtungen: int = RICHTUNGEN, ziehungen: int = ZIEHUNGEN) -> dict:
    x, r = praediktoren(d)
    g = skalieren(x).to_numpy()
    rs, rr = standardisiert(r).to_numpy(), r.to_numpy()
    st = stellen(g, [rs, rr])
    monate, jahre = d.index[st + 1], d.index[st + 1].year.to_numpy()
    print(f"Datei {d.index[0]} bis {d.index[-1]}, Test {monate[0]} bis {monate[-1]}, {len(st)} Monate", flush=True)

    zeit = time.time()
    lams = {"z1e3": Z * T, "z1e-3": Z_OHNE * T, "z1e3_ohne_1durchT": Z}
    echt = kmz(g, {"std": rs, "roh": rr}, st, lams, richtungen, ziehungen)
    print(f"Prädiktoren fertig nach {time.time() - zeit:.0f} s", flush=True)
    zg = np.random.default_rng(SEED_ZUFALL)
    rausch = np.where(np.isfinite(x.to_numpy()), zg.standard_normal(x.shape), np.nan)
    zufall = kmz(skalieren(pd.DataFrame(rausch)).to_numpy(), {"std": rs}, st, {"z1e3": Z * T}, richtungen, ziehungen)
    print(f"Zufall fertig nach {time.time() - zeit:.0f} s", flush=True)
    irr = pd.DataFrame(np.where(np.isfinite(rausch), rausch, 0)).cumsum().where(np.isfinite(rausch))
    irrfahrt = kmz(skalieren(irr).to_numpy(), {"std": rs}, st, {"z1e3": Z * T}, richtungen, ziehungen)
    print(f"Irrfahrt fertig nach {time.time() - zeit:.0f} s", flush=True)

    for v in [*echt.values(), *zufall.values(), *irrfahrt.values()]:
        if not np.isfinite(v).all():
            raise RuntimeError("Vorhersage nicht endlich, Merkmal ohne Streuung im Fenster?")
    mom_s, mom_r = momentum(g, rs, st), momentum(g, rr, st)
    ys, yr = rs[st + 1], rr[st + 1]
    k = {
        "haupt": zeiten(echt["std", "z1e3"], mom_s, ys, jahre),
        "ridgeless": zeiten(echt["std", "z1e-3"], mom_s, ys, jahre),
        "roh": zeiten(echt["roh", "z1e3"], mom_r, yr, jahre),
        "zufall": zeiten(zufall["std", "z1e3"], mom_s, ys, jahre),
        "zusatz_irrfahrt": zeiten(irrfahrt["std", "z1e3"], mom_s, ys, jahre),
        "zusatz_lambda_gleich_z": zeiten(echt["std", "z1e3_ohne_1durchT"], mom_s, ys, jahre),
        "zusatz_roh_ridgeless": zeiten(echt["roh", "z1e-3"], mom_r, yr, jahre),
    }
    k["diagnose"] = diagnose(d, x, rs, st, jahre, richtungen, ziehungen)
    h = k["haupt"]["ganz"]
    k["datei"] = {"erster": str(d.index[0]), "letzter": str(d.index[-1]), "monate": len(d),
                  "letzter_mit_rendite": str(r.dropna().index[-1]), "erster_mit_allen_praediktoren": str(x.dropna().index[0])}
    k["test"] = {"von": str(monate[0]), "bis": str(monate[-1]), "monate": len(st), "richtungen": richtungen, "ziehungen": ziehungen}
    k["pruef"] = {"median_crsp": float(d["CRSP_SPvw"].median()), "median_rfree": float(d["Rfree"].median()), "median_tbl": float(d["tbl"].median()),
                  "median_infl": float(d["infl"].median()), "median_svar": float(d["svar"].median()),
                  "fehlend_im_test": {c: int(x[c].iloc[st[0] - T:st[-1] + 2].isna().sum()) for c in NAMEN},
                  "e12_nicht_positiv": int((d["E12"] <= 0).sum())}
    if not (-.05 < k["pruef"]["median_crsp"] < .05 and 0 <= k["pruef"]["median_rfree"] < .02):
        hinweise.append("Einheiten der Renditen auffällig, bitte prüfen.")
    if k["datei"]["letzter_mit_rendite"] != k["datei"]["letzter"]:
        hinweise.append("Die letzten Zeilen der Datei haben noch keine Rendite, der Test endet früher.")
    hinweise.append("Zusatzzeilen (zusatz_*) stehen nicht in der Regel: Irrfahrt-Zufall, Strafe ohne 1/T, Rohrenditen ohne Schrumpfung.")
    return {"urteil": urteil(h["alpha_t_markt"], h["alpha_t_markt_mom"]), "von": str(monate[0]), "bis": str(monate[-1]),
            "kriterien": [
                {"text": "Alpha gegen den Markt, t-Wert (Newey-West, 6 Lags)", "wert": h["alpha_t_markt"], "grenze": 2, "erfuellt": h["alpha_t_markt"] >= 2},
                {"text": "Alpha bleibt gegen Markt und Momentum nach Nagel, t-Wert", "wert": h["alpha_t_markt_mom"], "grenze": 2, "erfuellt": h["alpha_t_markt_mom"] >= 2},
            ],
            "kennzahlen": k, "bild": {}, "hinweise": hinweise}


def diagnose(d: pd.DataFrame, x: pd.DataFrame, rs: np.ndarray, st: np.ndarray, jahre: np.ndarray, richtungen: int, ziehungen: int) -> dict:
    """Nach dem ersten Lauf ergänzt, nur um die Abweichung zum Lab zu erklären. Hauptzeile mit
    (a) Skalierung erst ab dem ersten Monat mit allen Prädiktoren, (b) dazu Zufallsrichtungen wie im Lab-Code,
    (c) anderen Zufallsstarts (Streuung durch die Ziehungen)."""
    ys, out = rs[st + 1], {}
    x26 = x.copy()
    x26.loc[x26.index < x.dropna().index[0]] = np.nan
    g26 = skalieren(x26).to_numpy()
    m26 = momentum(g26, rs, st)
    for name, gg, kw in [("ab_1926", g26, {}), ("ab_1926_wie_lab", g26, {"wie_lab": True})]:
        v = kmz(gg, {"std": rs}, st, {"z1e3": Z * T}, richtungen, ziehungen, **kw)["std", "z1e3"]
        out[name] = zeiten(v, m26, ys, jahre)
        print(f"Diagnose {name} fertig", flush=True)
    g = skalieren(x).to_numpy()
    m = momentum(g, rs, st)
    for seed in (36, 37):
        v = kmz(g, {"std": rs}, st, {"z1e3": Z * T}, richtungen, ziehungen, seed=seed)["std", "z1e3"]
        out[f"seed_{seed}"] = zeiten(v, m, ys, jahre)
        print(f"Diagnose seed {seed} fertig", flush=True)
    return out


def rechnen(richtungen: int = RICHTUNGEN, ziehungen: int = ZIEHUNGEN) -> dict:
    d, hinweise = lesen(holen(URL, "gegenkomplex_goyal_monthly.csv", tage=1))
    for c in d.columns:  # nur Zählungen, keine Werte
        print(f"{c}: {int(d[c].notna().sum())} Werte ab {d[c].first_valid_index()} bis {d[c].last_valid_index()}", flush=True)
    return auswerten(d, hinweise, richtungen, ziehungen)
