"""Einmalige Prüfung der Endversion auf Daten, die das Lab vorher nie gerechnet hat. Ablauf und Urteil: REGELN.md."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from . import data, v1, v21, v3
from .auswahl import edge
from .data import ROOT, SECTORS, TEN, cash_index, raw
from .sim import month_ends, simulate, stats, sundays

PROXY = {"SPY": "VFINX", "VWO": "VEIEX", "VNQ": "VGSIX", "GLD": "GC=F", "IEF": "VFITX", "TLT": "VUSTX", "LQD": "VBMFX", "TIP": "VIPSX"}  # DBC fehlt, EFA siehe unten
NEW_COINS = ["LTC-USD", "XRP-USD", "BCH-USD", "ADA-USD", "BNB-USD", "DOGE-USD", "LINK-USD", "XLM-USD", "TRX-USD"]
NEED = 252
CRISES = {"Anleihencrash 1994": ("1994-01-31", "1994-12-30"), "LTCM-Krise 1998": ("1998-06-30", "1998-10-30"), "Dotcom-Crash 2000 bis 2002": ("2000-03-31", "2002-09-30")}


def old_panel() -> pd.DataFrame:
    """Alte Indexfonds unter den Namen ihrer ETF-Nachfolger, bis Ende 2006."""
    spy = raw("VFINX")
    idx = spy["1990-01-01":"2006-12-29"].index
    px = pd.DataFrame(index=idx)
    for t in TEN:
        if t == "EFA":  # bis April 1996 Europa, danach Welt ohne USA
            a, b = raw("VEURX").reindex(idx).ffill().pct_change(), raw("VGTSX").reindex(idx).ffill().pct_change()
            px[t] = (1 + b.fillna(a).fillna(0)).cumprod()
        else:
            px[t] = raw(PROXY[t]).reindex(idx).ffill() if t in PROXY else np.nan
    for t in SECTORS:
        px[t] = raw(t).reindex(idx).ffill()
    half = (px["SPY"].pct_change() + px["EFA"].pct_change()) / 2  # Weltaktien: halb USA, halb Rest
    px.insert(0, "ACWI", (1 + half.fillna(0)).cumprod())
    y = raw("^IRX").reindex(idx).ffill().shift(1) / 100
    return px.assign(CASH=(1 + y.fillna(0) / 252).cumprod())


class Stack(v21.Stack):
    """Version 2.1, aber Märkte dürfen fehlen."""
    need = NEED

    def decide(self, i: int) -> np.ndarray:
        k = np.array([j for j, t in enumerate(self.px.columns[:-1]) if t in TEN and i - self.first[j] >= self.need])
        x = self.r[max(1, i - 251, int(self.first[k].max()) + 1): i + 1][:, k]
        cov = np.cov(x, rowvar=False) * 252
        j = np.maximum(i - 252, self.first[k])
        sig = np.sign(self.p[i, k] / self.p[j, k] - self.cash[i] / self.cash[j]) / np.sqrt(np.diag(cov))
        t = np.zeros(self.p.shape[1])
        t[k] = sig / np.sqrt(sig @ cov @ sig) * self.vol(self.beta, i) * v21.ALPHA
        m = np.array([self.beta, t])
        m = m * min(1.0, self.max_vol / self.vol(m.sum(axis=0), i))
        return m * min(1.0, self.gross / np.abs(m.sum(axis=0)).sum())


def stack(fid: str, px: pd.DataFrame, sig: list[int], need: int = NEED) -> Stack:
    beta, cap, limit, _ = v21.SPEC[fid]
    f = Stack(fid, px, sig, np.array([beta.get(c, 0.0) for c in px.columns[:-1]]), cap, limit)
    f.first = np.array([int(np.argmax(~np.isnan(f.p[:, k]))) if (~np.isnan(f.p[:, k])).any() else 10**9 for k in range(f.p.shape[1])])
    f.need = need
    return f


def first_version(fid: str, px: pd.DataFrame, sig: list[int], need: int = NEED):
    """Version 1.0 von Preserve und Core, aber Märkte dürfen fehlen. Ihr Anteil verteilt sich auf die anderen."""
    p, cols = px.to_numpy(), list(px.columns[:-1])
    r = px.pct_change(fill_method=None).to_numpy()
    first = {c: int(np.argmax(px[c].notna().to_numpy())) if px[c].notna().any() else 10**9 for c in cols}
    me = month_ends(px.index)
    quota = {"SPY": .35, "EFA": .15, "VWO": .10, "IEF": .20, "GLD": .10, "VNQ": .05, "DBC": .05}

    def rule(i: int) -> np.ndarray:
        out = np.zeros(len(cols))
        names = [c for c in (quota if fid == "core" else ["SPY", "EFA", "IEF", "TIP", "LQD", "GLD"]) if i - first[c] >= need]
        k = [cols.index(c) for c in names]
        if fid == "core":
            w = np.array([quota[c] for c in names])
            last = [j for j in me if j < i][-9:] + [i]
            out[k] = np.where(p[i, k] > p[last][:, k].mean(axis=0), w / w.sum(), 0.0)
            return out
        x = r[i - 251: i + 1][:, k]
        iv = 1 / x.std(axis=0, ddof=1)
        w = np.where(p[i, k] / p[i - 252, k] > p[i, -1] / p[i - 252, -1], iv / iv.sum(), 0.0)
        vol = float(np.sqrt(w @ np.cov(x, rowvar=False) @ w * 252))
        out[k] = w * min(1.0, .05 / vol) if vol > 0 else w
        return out

    return simulate(px, sig, rule, .0010, {"preserve": .10, "core": .20}[fid])


def house(fid: str, px: pd.DataFrame, slope: np.ndarray, sig: list[int], need: int = NEED) -> v3.House:
    beta, target, cap, limit, _ = v3.SPEC[fid]
    return v3.House(fid, px, slope, sig, np.array([beta.get(c, 0.0) for c in px.columns[:-1]]), target, cap, limit, need=need)


def verdict(fid: str, s: dict[str, dict], limit: float, dev_dd: float) -> str | None:
    """Regel aus REGELN.md. Gibt die Endversion zurück, None heißt: Glas bleibt leer."""
    rivals = [s[k]["sharpe"] for k in ("2.1", "1.0", "vergleich") if k in s]
    if s["3.0"]["sharpe"] > max(rivals) and s["3.0"]["maxdd"] >= -limit and dev_dd >= -limit:
        return "3.0"
    ok = {k: s[k]["sharpe"] for k in ("2.1", "1.0") if k in s and s[k]["maxdd"] >= -limit}
    if fid == "equity":
        return "2.1" if ok.get("2.1", -9) > s["vergleich"]["sharpe"] else None
    return max(ok, key=ok.get) if ok else "1.0"


def funds() -> dict:
    px = old_panel()
    slope = (raw("^TNX").reindex(px.index).ffill() - raw("^IRX").reindex(px.index).ffill()).to_numpy()
    start = max(px[t].first_valid_index() for t in ("SPY", "EFA", "IEF", "TLT", "LQD"))
    i0 = px.index.get_loc(start) + NEED
    sig = [i for i in month_ends(px.index) if i >= i0]
    out = {}
    for fid in ("preserve", "core", "equity"):
        h = house(fid, px, slope, sig)
        runs = {"3.0": h.run().nav, "2.1": stack(fid, px, sig).run().nav, "vergleich": h.run_bench().nav}
        if fid != "equity":
            runs["1.0"] = first_version(fid, px, sig).nav
        cash = px["CASH"]
        s = {k: stats(n, cash) for k, n in runs.items()}
        f = v3.make(fid)
        dev = stats(f.run().nav, f.px["CASH"])
        known = {"3.0": dev["sharpe"], "2.1": stats(v21.make(fid).run().nav, f.px["CASH"])["sharpe"], "vergleich": stats(f.run_bench().nav, f.px["CASH"])["sharpe"]}
        if fid != "equity":
            g = getattr(v1, fid)()
            known["1.0"] = stats(g.run().nav, g.px["CASH"])["sharpe"]
        crises = {c: {k: float(n[b] / n[a] - 1) for k, n in runs.items()} for c, (a, b) in CRISES.items()}
        month = {k: [round(float(x), 2) for x in 100 * n.resample("ME").last()] for k, n in runs.items()}
        out[fid] = {"grenze": h.max_dd, "zahlen": s, "krisen": crises, "start": str(runs["3.0"].index[0].date()), "bekannt": known, "vorsprung": {k: edge(n, runs["vergleich"], cash)["vorne"] for k, n in runs.items() if k != "vergleich"}, "kurve": month, "endversion": verdict(fid, s, h.max_dd, dev["maxdd"])}
    return out


def coins() -> dict:
    out = {}
    for c in NEW_COINS:
        s = raw(c)
        s = s.reindex(pd.date_range(s.index[0], s.index[-1], freq="D")).ffill()
        px = pd.DataFrame({c: s, "CASH": cash_index(raw("SPY").index).reindex(s.index.union(raw("SPY").index)).ffill().reindex(s.index)})
        p, r = s.to_numpy(), s.pct_change().to_numpy()
        sig = [i for i in sundays(px.index) if i >= 120]
        old = lambda i: np.array([0.0 if p[i] <= p[i - 28] else min(1.0, .30 / (r[i - 59: i + 1].std(ddof=1) * 365**.5))])
        new = lambda i: np.array([v3.coin_weight(p, i)])
        row = {}
        for name, rule in (("1.0", old), ("3.0", new), ("halten", None)):
            nav = simulate(px, sig if rule else sig[:1], rule or (lambda i: np.array([1.0])), .0025).nav
            row[name] = stats(nav, px["CASH"])
        out[c.split("-")[0]] = row
    mean = {k: float(np.mean([r[k]["sharpe"] for r in out.values()])) for k in ("1.0", "3.0", "halten")}
    f = v3.digital()
    g = v1.digital()
    known = {"3.0": stats(f.run().nav, f.px["CASH"]), "1.0": stats(g.run().nav, g.px["CASH"]), "halten": stats(f.run_bench().nav, f.px["CASH"])}
    dev = known["3.0"]["maxdd"]
    return {"coins": out, "mittel": mean, "bekannt": {k: x["sharpe"] for k, x in known.items()}, "grenze": f.max_dd, "endversion": "3.0" if mean["3.0"] > mean["1.0"] and dev >= -f.max_dd else "1.0"}


def main() -> None:
    if "--laden" in sys.argv:
        data.download(list(PROXY.values()) + ["VEURX", "VGTSX"] + NEW_COINS)
    out = funds() | {"digital": coins()}
    (ROOT / "app/src/data/pruefung.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for fid in ("preserve", "core", "equity"):
        o = out[fid]
        print(f"\n{fid} ab {o['start']}  Grenze {o['grenze']:.0%}  -> Endversion {o['endversion']}")
        for k, z in o["zahlen"].items():
            print(f"  {k:10} {z['rendite']:.2%}  vol {z['vola']:.2%}  Sharpe {z['sharpe']:.3f}  Verlust {z['maxdd']:.1%} ({z['tief']})  " + "  ".join(f"{c.split()[-1]}: {v[k]:+.1%}" for c, v in o["krisen"].items()))
    d = out["digital"]
    print(f"\ndigital -> Endversion {d['endversion']}  Mittel {d['mittel']}")
    for c, r in d["coins"].items():
        print(f"  {c:5}" + "  ".join(f"{k}: Sharpe {z['sharpe']:.2f} Verlust {z['maxdd']:.0%}" for k, z in r.items()))


if __name__ == "__main__":
    main()
