"""Nur Fehlersuche: Warum bleibt der Vorsprung hoch, während die Korrelation klein ist? Kein Teil des Ergebnisses, wird wieder gelöscht."""
from .margen import STARTS, breit, jahrgang, jahresdaten


def rechnen() -> dict:
    d = jahresdaten()
    u = breit(d, "umsatz")
    m, namen, out = breit(d, "op") / u, d.drop_duplicates("cik").set_index("cik").name, {}
    for s in STARTS:
        x = jahrgang(d, m, s, u)
        roh, verlust = m.loc[x.index], lambda z: z < -.5
        v = x[5].notna()
        abw = (x.loc[v, 0] - x.loc[v, 0].mean()) ** 2
        gross = x[x.gruppe == 4].index[:]
        gross = u.loc[gross, s].nlargest(12).index
        out[s] = {"quantile0": roh[s].quantile([.01, .05, .5, .95, .99]).tolist(), "quantile5": roh[s + 5].quantile([.01, .05, .5, .95, .99]).tolist(), "rang": [x[0].corr(x[h], method="spearman") for h in (1, 3, 5)],
                  "unter_minus_50": [int(verlust(x[0]).sum()), int(verlust(x[5]).sum())], "deren_anteil_streuung0": float(abw[verlust(x.loc[v, 0])].sum() / abw.sum()),
                  "groesste_oben": [f"{namen[c]}: {u.loc[c, s] / 1e9:.0f} Mrd, {m.loc[c, s]:.0%} -> {m.loc[c, s + 5]:.0%}" for c in gross]}
    out["ueber_100_prozent"] = [f"{z.name} {z.jahr}: op {z.op / 1e6:.0f}, Umsatz {z.umsatz / 1e6:.0f}" for z in d[(d.op > d.umsatz) & (d.umsatz >= 1e8)].nlargest(12, "umsatz").itertuples(index=False)]
    return out
