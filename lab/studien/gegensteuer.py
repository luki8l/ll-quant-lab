"""Gegenrechnung zu Nr. 45 (steuerfonds), nur nach REGELN.md geschrieben. Eigener Lader mit Umsatz und Ausschüttungen."""
from __future__ import annotations

import re
import time

import numpy as np
import pandas as pd

from .werkzeug import ORT, frisch

MUNI = """
NEA NAD NVG NZF NMZ NUV NUW NIM NXP NXQ NXR NXC NXN NAC NCA NKX NAN NRK NNY NQP NPV NXJ NOM NMT NUO NMS NAZ NMY NTX NMCO NDMO NMI NEV NID NIQ NUM NVX NKG NPI NPM NQM NQU
NQS NQI NMA NMO NPP NPF NPG NPT NIO NIF NXZ NZH NVC NVJ NRB NBJ MUI MUE MUA MYD MYI MQY MQT MVF MVT MFL MHD MEN MUJ MYJ MUC MCA MYN MUS MPA MIY MHN MHE MFT MNE MZA BFK
BLE BTT BKN BYM BTA BBK BAF BFZ BFO BNY BNJ BSE BSD BPS BHV BZM BJZ BPK BKK BMT BMN BFY EIM EVN ENX EVM EOT ETX EIV EVY EVJ EVO EVP EMI IIM VKQ VGM VMO VKI VPV VTN VCV
OIA VTJ VMV VIM VOQ IQI IQT IMT IQM IMS ICS IIC IQC IQN PMF PML PMX PCQ PCK PZC PNF PNI PYN KTF KSM LEO DSM DMF DMB DCF PMM PMO PMG PMN MFM CMU CXE CXH MMU MHF MNP SBI
MTT MAV MHI AFB FMN FPT NBH NBW NBO MMD VMM VFL VCF RMM RMI RFM MZF MGB BIE MUH PIA CEV EVK SBG
""".split()
# Ticker, die heute anderen Firmen gehören (Hinweis der Leitung, über den Namen bei Yahoo geprüft): keine Kommunalanleihen-Fonds.
FREMD = "NIQ NVX NPT NIO NVC MCA BTA BNY BNJ EVO IQM PMN".split()
NAMEN: dict[str, dict] = {}


def laden(t: str, still: bool = False) -> pd.DataFrame | None:
    """Open, High, Low, Close (nur Splits), Volume, Dividends und TR = (C + D) / C gestern - 1. None, wenn Yahoo nichts hat."""
    import json
    p = ORT / f"gegen_{re.sub('[^A-Za-z0-9-]', '_', t)}.csv"
    m, leer = p.with_suffix(".json"), p.with_suffix(".leer")
    if frisch(leer, 3):
        return None
    if not frisch(p, 3):
        import yfinance as yf
        d, meta = None, {}
        for warten in (0, 3):
            time.sleep(warten)
            try:
                y = yf.Ticker(t)
                d = y.history(start="1985-01-01", auto_adjust=False, actions=True)
                if len(d):
                    try:
                        meta = {k: str(v) for k, v in (y.history_metadata or {}).items() if k in ("longName", "shortName", "instrumentType", "currency", "fullExchangeName")}
                    except Exception:  # noqa: BLE001  offene Fonds haben keine Handelszeiten
                        meta = {}
                    break
            except Exception as e:  # noqa: BLE001
                print(f"{t}: {str(e)[:80]}")
        p.parent.mkdir(parents=True, exist_ok=True)
        if d is None or not len(d):
            leer.write_text("")
            return None
        d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
        d = d[~d.index.duplicated(keep="last")].dropna(subset=["Close"])
        d = d[(d.index < pd.Timestamp.now("UTC").tz_localize(None).normalize()) & (d.Close > 0)]
        for s in ("Dividends", "Volume", "Adj Close"):
            if s not in d:
                d[s] = 0.0
        d[["Open", "High", "Low", "Close", "Adj Close", "Volume", "Dividends"]].rename_axis("Date").to_csv(p)
        m.write_text(json.dumps(meta))
    d = pd.read_csv(p, parse_dates=["Date"], index_col="Date")
    NAMEN[t] = json.loads(m.read_text())
    v = d.Close.shift(1)
    d["PR"], d["TR"] = d.Close / v - 1, (d.Close + d.Dividends.fillna(0)) / v - 1
    # Datenfehler nach Regel: Sprung über 25 %, am nächsten Tag zu mindestens 80 % zurück
    zurueck = (d.Close - d.Close.shift(-1)) / (d.Close - v)
    f = (d.PR.abs() > .25) & (zurueck >= .8)
    f = f | f.shift(1, fill_value=False)
    d.loc[f, ["PR", "TR"]] = 0.0
    d.attrs["fehler"] = int(f.sum())
    d[["PR", "TR"]] = d[["PR", "TR"]].fillna(0)
    return d


def index(d: pd.DataFrame, spalte: str, kal: pd.DatetimeIndex) -> pd.Series:
    s = (1 + d[spalte]).cumprod()
    return s.reindex(kal.union(s.index)).ffill().reindex(kal)


def t(x) -> float:
    x = pd.Series(x).dropna()
    return float(x.mean() / x.std(ddof=1) * len(x) ** .5) if len(x) > 2 else np.nan


def spanne(d: pd.DataFrame) -> float:
    """Abdi und Ranaldo: Geld-Brief-Spanne aus Hoch, Tief, Schluss."""
    d = d[(d.High > 0) & (d.Low > 0)]
    m, c = (np.log(d.High) + np.log(d.Low)) / 2, np.log(d.Close)
    return float(np.sqrt(max(0.0, 4 * ((c - m) * (c - m.shift(-1))).mean())))


def rechnen() -> dict:
    import traceback
    try:
        return _rechnen()
    except Exception:  # noqa: BLE001  sonst geht der Zwischenspeicher verloren und alles lädt neu
        return {"gegen": 45, "absturz": traceback.format_exc()}


def _rechnen() -> dict:
    kal = laden("^GSPC").index
    kal = kal[kal >= "1986-01-01"]
    roh = {}
    for x in MUNI:
        d = laden(x)
        if d is not None and len(d) > 250:
            roh[x] = d
        else:
            NAMEN.setdefault(x, {})
    tr = pd.DataFrame({x: index(d, "TR", kal) for x, d in roh.items()})
    pr = pd.DataFrame({x: index(d, "PR", kal) for x, d in roh.items()})
    vgl = {}
    for x in ("VWLTX", "VWITX", "MUB", "TLT", "IEF", "VWAHX", "PZA", "HYD"):
        d = laden(x)
        if d is not None:
            vgl[x] = index(d, "TR", kal)
    vgl = pd.DataFrame(vgl)
    irx = laden("^IRX").Close
    z = irx.reindex(kal.union(irx.index)).ffill().reindex(kal).shift(1) / 100
    geld = (1 + (z * pd.Series(kal, kal).diff().dt.days / 365).fillna(0)).cumprod()
    nav = {}
    for x, d in roh.items():
        if d.index[-1] > pd.Timestamp("2026-06-01"):
            n = laden(f"X{x}X")
            if n is not None and len(n) > 250:
                nav[x] = index(n, "TR", kal)
    pos = pd.Series(range(len(kal)), kal)
    # Eigene Suche nach weiteren Fremden: Wochen-Gleichlauf mit dem Median der übrigen Fonds und Tagesschwankung
    tag = pd.DataFrame({x: d.TR.reindex(kal) for x, d in roh.items()})
    wo = lambda q_: q_.fillna(0).rolling(5).sum().iloc[::5]
    kern = tag[[x for x in roh if x not in FREMD]].median(axis=1)
    pruef = {}
    for x in roh:
        da = tag[x].dropna().index
        da = kal[(kal >= da[0]) & (kal <= da[-1])]
        pruef[x] = {"gleichlauf": float(wo(tag[x][da]).corr(wo(kern[da]))), "schwankung": float(tag[x][da].std() * 252 ** .5), "schwankung_median": float(tag.loc[da].std().median() * 252 ** .5)}
    verdacht = [x for x, a in pruef.items() if x not in FREMD and (a["gleichlauf"] < .25 or a["schwankung"] > 2.5 * a["schwankung_median"])]
    raus = set(FREMD) | set(verdacht)

    def fenster(j: int, m: int) -> tuple[int, int] | None:
        """Kauf: letzter Handelstag vor dem 25. des Vormonats. Verkauf: letzter Handelstag im Monat m."""
        a = pd.Timestamp(j, m, 1)
        b = pos[(kal < a - pd.offsets.MonthBegin(1) + pd.Timedelta(days=24))]
        e = pos[(kal >= a) & (kal <= a + pd.offsets.MonthEnd(0))]
        return None if not len(b) or not len(e) or a + pd.offsets.MonthEnd(0) > kal[-1] else (int(b.iloc[-1]), int(e.iloc[-1]))

    def zeile(x: str, b: int) -> dict | None:
        """Was am Tag vor dem Kauf über den Fonds bekannt ist. None: zählt nicht."""
        d = roh[x]
        k = int(d.index.searchsorted(kal[b]))
        if k < 250 or d.index[d.index.searchsorted(kal[b], side="right") - 1] < kal[b] - pd.Timedelta(days=10):
            return None
        vor = d.iloc[max(0, k - 252):k]
        u = vor.tail(60)
        adv = float((u.Close * u.Volume).median())
        return {"adv": adv, "tick": .01 / float(vor.Close.iloc[-1]), "null": float((u.Volume.fillna(0) == 0).mean()), "vor": vor}

    jahre, tafel, monate = {}, {}, []
    for j in range(1988, 2027):
        for m in range(1, 13):
            f = fenster(j, m)
            if f is None:
                continue
            b, e = f
            inf = {x: z_ for x in roh if (z_ := zeile(x, b)) and z_["adv"] >= 100_000}
            if not inf:
                continue
            rein = [x for x in inf if x not in raus]
            if not rein:
                continue
            r = tr.iloc[e][rein] / tr.iloc[b][rein] - 1
            v = float(vgl.VWLTX.iloc[e] / vgl.VWLTX.iloc[b] - 1)
            c = float(geld.iloc[e] / geld.iloc[b] - 1)
            monate.append([j, m, len(r), float(r.mean()), float(r.median()), v, c])
            if m > 1:
                continue
            ve = max(0, int((kal < pd.Timestamp(j - 1, 1, 1)).sum()) - 1)
            fd = {}
            for x, z_ in inf.items():
                d = roh[x]
                n1 = d[(d.index > kal[b])]
                offen = np.nan
                if len(n1) and n1.Open.iloc[0] > 0 and n1.index[0] <= kal[e]:
                    offen = float(tr[x].iloc[e] / tr[x].loc[:n1.index[0]].iloc[-1] * n1.Close.iloc[0] / n1.Open.iloc[0] - 1)
                ub, ue = d.Volume.reindex([kal[b], kal[e]]).fillna(0)
                vor = z_["vor"]
                jv = vor.tail(252)
                fd[x] = [float(tr[x].iloc[e] / tr[x].iloc[b] - 1), float(tr[x].iloc[e] / tr[x].iloc[b + 1] - 1), offen, float(pr[x].iloc[b - 1] / pr[x].iloc[ve] - 1), z_["adv"], z_["tick"], z_["null"],
                         int(ub > 0), int(ue > 0), spanne(vor.tail(60)), float(jv.Dividends.sum() / jv.Close.iloc[-1]), float(jv.TR.std() * 252 ** .5),
                         float(nav[x].iloc[e] / nav[x].iloc[b] - 1) if x in nav and nav[x].iloc[b] == nav[x].iloc[b] else None, int(d.index[-1] < kal[e])]
            tafel[j] = fd
            # Hebel aus der Vergangenheit: Wochenrenditen der drei Jahre davor gegen VWLTX, mit einer Woche Verzug
            korb = (tr[rein].iloc[max(0, b - 756):b].pct_change(fill_method=None)).mean(axis=1)
            w = lambda s: ((1 + s.fillna(0)).cumprod()).iloc[::5].pct_change().dropna()
            y_ = w(korb) - w(geld.iloc[max(0, b - 756):b].pct_change())
            x1 = w(vgl.VWLTX.iloc[max(0, b - 756):b].pct_change()) - w(geld.iloc[max(0, b - 756):b].pct_change())
            X = pd.DataFrame({"k": 1.0, "a": x1, "b": x1.shift(1)}).dropna()
            be = np.linalg.lstsq(X.to_numpy(), y_.reindex(X.index).to_numpy(), rcond=None)[0] if len(X) > 60 else [np.nan] * 3
            sch = {str(k): float(vgl.VWLTX.iloc[e + k] / vgl.VWLTX.iloc[b + k] - 1) for k in (-5, -3, -2, -1, 1, 2, 3, 5, 10) if e + k < len(kal)}
            jahre[j] = {"kauf": str(kal[b].date()), "verkauf": str(kal[e].date()), "n": len(r), "r": float(r.mean()), "vwltx": v, "cash": c, "vwltx1": float(vgl.VWLTX.iloc[e] / vgl.VWLTX.iloc[b + 1] - 1),
                        "cash1": float(geld.iloc[e] / geld.iloc[b + 1] - 1), "beta": float(be[1]), "beta_lag": float(be[1] + be[2]), "schieb": sch,
                        "ver": {k: float(vgl[k].iloc[e] / vgl[k].iloc[b] - 1) for k in vgl if vgl[k].iloc[b] == vgl[k].iloc[b]},
                        # Verlauf über die Tage: Korb und VWLTX, Tag -15 bis +45 um den Kauf
                        "weg": [round(float((tr.iloc[b + k][rein] / tr.iloc[b][rein]).mean() - 1), 5) for k in range(-15, 46, 5) if b + k < len(kal)],
                        "wegv": [round(float(vgl.VWLTX.iloc[b + k] / vgl.VWLTX.iloc[b] - 1), 5) for k in range(-15, 46, 5) if b + k < len(kal)]}
    # Kalendermonate zum Abgleich mit den Zahlen der beiden Papers (dort sind aufgelöste Fonds dabei): mit und ohne Ausschüttungen, ohne Umsatzfilter
    voll = []
    ends = [int(i) for i in np.flatnonzero(kal[:-1].to_period("M") != kal[1:].to_period("M"))]
    for a, e in zip(ends[:-1], ends[1:]):
        da = [x for x in roh if x not in raus and roh[x].index.searchsorted(kal[a]) >= 250]
        if da and kal[e].year >= 1990:
            voll.append([kal[e].year, kal[e].month, len(da), float((tr.iloc[e][da] / tr.iloc[a][da]).mean() - 1), float((pr.iloc[e][da] / pr.iloc[a][da]).mean() - 1), float(vgl.VWLTX.iloc[e] / vgl.VWLTX.iloc[a] - 1), float(geld.iloc[e] / geld.iloc[a] - 1)])
    # Autokorrelation der Vergleichsfonds: hinkt der Preis nach?
    ak = {k: {"tag1": float(vgl[k].pct_change(fill_method=None).loc["2008":].autocorr(1)), "tag2": float(vgl[k].pct_change(fill_method=None).loc["2008":].autocorr(2))} for k in vgl}
    fr = vgl[["MUB", "VWLTX"]].pct_change(fill_method=None).loc["2008":].dropna() if "MUB" in vgl else pd.DataFrame()
    vorlauf = {str(k): float(fr.VWLTX.corr(fr.MUB.shift(k))) for k in range(-2, 6)} if len(fr) else {}
    fonds = {x: {"name": NAMEN.get(x, {}).get("longName") or NAMEN.get(x, {}).get("shortName"), "art": NAMEN.get(x, {}).get("instrumentType"),
                 **({"von": str(roh[x].index[0].date()), "bis": str(roh[x].index[-1].date()), "fehler": roh[x].attrs.get("fehler", 0), "nav": x in nav,
                     "adj": float((roh[x]["Adj Close"].pct_change() - roh[x].TR).abs().max())} if x in roh else {"von": None})} for x in MUNI}
    q = pd.DataFrame({j: {"d": v["r"] - .003 - (1.6 * v["vwltx"] - .6 * v["cash"])} for j, v in jahre.items()}).T.d
    q = q[q.index >= 2001]
    print("Hauptzahl ohne Fremde und Verdacht:", q.mean(), t(q), "Verdacht:", verdacht)
    return {"gegen": 45, "mittel": float(q.mean()), "t": t(q), "verdacht": verdacht, "pruef": pruef, "jahre": jahre, "tafel": tafel, "monate": monate, "kalendermonate": voll, "fonds": fonds, "autokorr": ak, "mub_vorlauf": vorlauf,
            "spalten": ["r", "r_tag_spaeter", "r_offen", "ytd", "adv", "tick", "null", "umsatz_kauf", "umsatz_verkauf", "spanne", "ausschuettung", "schwankung", "nav", "endet"]}
