"""Nr. 45, Steuer-Ausverkauf: Kommunalanleihen-Fonds an Weihnachten kaufen, Ende Januar verkaufen. Regeln in REGELN.md, Nr. 45."""
from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import werkzeug as w

MUNI = """
NEA NAD NVG NZF NMZ NUV NUW NIM NXP NXQ NXR NXC NXN NAC NCA NKX NAN NRK NNY NQP NPV NXJ NOM NMT NUO NMS NAZ NMY NTX NMCO NDMO NMI NEV NID NIQ NUM NVX NKG NPI NPM NQM NQU
NQS NQI NMA NMO NPP NPF NPG NPT NIO NIF NXZ NZH NVC NVJ NRB NBJ MUI MUE MUA MYD MYI MQY MQT MVF MVT MFL MHD MEN MUJ MYJ MUC MCA MYN MUS MPA MIY MHN MHE MFT MNE MZA BFK
BLE BTT BKN BYM BTA BBK BAF BFZ BFO BNY BNJ BSE BSD BPS BHV BZM BJZ BPK BKK BMT BMN BFY EIM EVN ENX EVM EOT ETX EIV EVY EVJ EVO EVP EMI IIM VKQ VGM VMO VKI VPV VTN VCV
OIA VTJ VMV VIM VOQ IQI IQT IMT IQM IMS ICS IIC IQC IQN PMF PML PMX PCQ PCK PZC PNF PNI PYN KTF KSM LEO DSM DMF DMB DCF PMM PMO PMG PMN MFM CMU CXE CXH MMU MHF MNP SBI
MTT MAV MHI AFB FMN FPT NBH NBW NBO MMD VMM VFL VCF RMM RMI RFM MZF MGB BIE MUH PIA CEV EVK SBG
""".split()
REST = """
ADX PEO GAM TY CET SOR RVT RMT GAB GGT GUT GDV GRX BDJ BOE BGY BGR BME BST BUI BCX CII EOS EOI ETV ETW ETY ETG ETO ETJ ETB EXG EVT EVG EVF EFR EFT EVV ERC ERH EAD PTY PCN
PCM PHK PFL PFN PGP RCS PDI PDO DSL DLY DBL HYT HIX HIO HYI EHI EMD EDD EDF EDI TEI GIM FAX FCO AOD AGD IGD IGA IDE IAE IHD JPC JPS JPI JFR JRO JSD JQC JRI JRS JGH JLS
BTZ BIT BHK BKT BGT BGX BSL BGB FRA DSU VVR VLT VTA VBF PHD HPI HPF HPS PDT HTD HTY BTO GDL GNT CHI CHY CSQ CHW CHN CCD CGO AVK NCV NCZ NFJ NIE ACV FCT FFC FLC PFD PFO
DFP LDP PSF RQI RNP RFI UTF FOF INB MCR MIN MMT MGF CIF MFV MCN MSD CAF TDF IFN IIF TWN TWF TF TTF THW THQ HQH HQL SWZ GF EEA JEQ CEE MXF MXE GCH LDF AWF ACP ARDC NHF
OXLC ECC KIO ISD GHY MPV MCI TSI WIA WIW WEA GDO DHF DHY KYN EMO CTR NTG TYG TPZ SRV FEN FIF FMO FPL FEI SZC DIAX SPXX BXMX QQQX JCE JTA JTD UTG DNP DPG DSE LGI LOR ZTR
NBB GBAB BBN ASA ASG USA SPE NRO JOF KF SGF APB MSF RIT IRL ITF FTF INSI PAI BHY
""".split()
# Kürzel aus MUNI, die heute anderen Firmen gehören (NIO ist der Autobauer, EVO ist Evotec). Yahoo führt nur noch deren Kurse. Geprüft über die Namen.
FREMD = "NIQ NVX NPT NIO NVC MCA BTA BNY BNJ EVO IQM PMN".split()
KOSTEN, HEBEL, MIN_TAGE, MIN_UMSATZ = .0015, 1.6, 250, 1e5
AB, BIS, FRISCH = 2001, 2026, 2020


def kurse(t: str) -> pd.DataFrame | None:
    """Schluss, Schluss mit Ausschüttungen und Stückzahl von Yahoo. None, wenn es nichts gibt."""
    p = w.ORT / f"cef_{re.sub('[^A-Za-z0-9-]', '_', t)}.csv"
    if not w.frisch(p, .5):
        import yfinance as yf

        for warten in (0, 3):
            time.sleep(warten)
            try:
                d = yf.Ticker(t).history(start="1985-01-01", auto_adjust=False)
            except Exception as e:  # noqa: BLE001
                print(t, str(e)[:80], flush=True)
                continue
            if len(d):
                break
        else:
            return None
        d.index = pd.DatetimeIndex(d.index.tz_localize(None)).normalize()
        d = d[~d.index.duplicated(keep="last")][["Close", "Adj Close", "Volume"]].dropna(subset=["Close"])
        d = d[d.index < pd.Timestamp.now("UTC").tz_localize(None).normalize()]
        if not len(d):
            return None
        p.parent.mkdir(parents=True, exist_ok=True)
        d.rename_axis("Date").to_csv(p)
    return pd.read_csv(p, parse_dates=["Date"], index_col="Date")


def putzen(r: pd.Series) -> pd.Series:
    """Sprung über 25 %, der am nächsten Tag zu mindestens 80 % zurückgeht, ist ein Datenfehler: beide Tage null."""
    v = r.to_numpy(copy=True)
    for i in range(1, len(v) - 1):
        if abs(v[i]) > .25 and v[i] * v[i + 1] < 0:
            rest = (1 + v[i]) * (1 + v[i + 1]) - 1
            if abs(rest) <= .2 * abs(v[i]):
                v[i] = v[i + 1] = 0
    return pd.Series(v, r.index)


def fonds(d: pd.DataFrame, kal: pd.DatetimeIndex) -> pd.DataFrame:
    """Auf den US-Kalender gebracht: Stand mit und ohne Ausschüttungen, Umsatz, Alter in Handelstagen."""
    kal = kal[(kal >= d.index[0]) & (kal <= d.index[-1])]
    alles = lambda x: (1 + putzen(x.pct_change().fillna(0))).cumprod().reindex(kal, method="ffill", tolerance=pd.Timedelta(days=7))
    um = (d["Close"] * d["Volume"]).reindex(kal).fillna(0)
    return pd.DataFrame({"mit": alles(d["Adj Close"]), "ohne": alles(d["Close"]), "umsatz": um.rolling(60, min_periods=60).median(), "alter": np.arange(1, len(kal) + 1)}, index=kal)


def termin(kal: pd.DatetimeIndex, jahr: int, versatz: int = 0, monat: int = 1) -> tuple[int, int]:
    """Stelle von Kauf und Verkauf im Kalender. Januar: letzter Handelstag vor dem 25.12. bis letzter Handelstag im Januar.
    Andere Monate: fünf Handelstage vor Ende des Vormonats, das ist im Mittel derselbe Abstand."""
    ende = pd.Timestamp(jahr, monat, 1) + pd.offsets.MonthEnd(0)
    v = int(kal.searchsorted(ende, "right")) - 1
    if monat == 1:
        k = int(kal.searchsorted(pd.Timestamp(jahr - 1, 12, 25), "left")) - 1
    else:
        k = int(kal.searchsorted(pd.Timestamp(jahr, monat, 1), "left")) - 5
    return k + versatz, v


def korb(f: dict[str, pd.DataFrame], kal: pd.DatetimeIndex, k: int, v: int, umsatz: float = MIN_UMSATZ) -> pd.DataFrame:
    """Je Fonds: Rendite vom Kauf bis zum Verkauf und Kursveränderung seit Jahresbeginn am Tag vor dem Kauf."""
    kauf, signal, verkauf = kal[k], kal[k - 1], kal[v]
    alt = kal[int(kal.searchsorted(pd.Timestamp(signal.year, 1, 1), "left")) - 1]
    aus = {}
    for n, d in f.items():
        if signal not in d.index or kauf not in d.index or verkauf not in d.index:
            continue
        s = d.loc[signal]
        if s["alter"] < MIN_TAGE or not s["umsatz"] >= umsatz:
            continue
        a, b = d.loc[kauf], d.loc[verkauf]
        aus[n] = {"rendite": b["mit"] / a["mit"] - 1, "kurs": b["ohne"] / a["ohne"] - 1, "jahr": s["ohne"] / d.loc[alt, "ohne"] - 1 if alt in d.index else np.nan}
    return pd.DataFrame(aus).T


def drittel(x: pd.DataFrame) -> tuple[float, float]:
    """Mittlere Rendite des schlechtesten und des besten Drittels nach der Kursveränderung seit Jahresbeginn."""
    y = x.dropna(subset=["jahr"]).sort_values("jahr", kind="stable")
    n = len(y) // 3
    return (np.nan, np.nan) if n < 2 else (float(y["rendite"].iloc[:n].mean()), float(y["rendite"].iloc[-n:].mean()))


def kenn(x) -> dict:
    x = pd.Series(x, dtype=float).dropna()
    s = float(x.std(ddof=1)) if len(x) > 1 else np.nan
    return {"mittel": float(x.mean()), "t": float(x.mean() / s * len(x) ** .5) if s and s > 0 else None, "n": int(len(x)), "plus": int((x > 0).sum()), "schlechtestes": float(x.min()), "bestes": float(x.max())}


def geld(kal: pd.DatetimeIndex, irx: pd.Series) -> pd.Series:
    z = irx.reindex(kal.union(irx.index)).ffill().reindex(kal).shift(1).bfill() / 100
    return (1 + z * pd.Series(kal, kal).diff().dt.days.fillna(1) / 365).cumprod()


def lauf(f, kal, mass, bar, jahre, monat=1, versatz=0, ende=0, kosten=KOSTEN, hebel=HEBEL, umsatz=MIN_UMSATZ) -> pd.DataFrame:
    aus = {}
    for j in jahre:
        k, v = termin(kal, j, versatz, monat)
        v = v if not ende else (int(kal.searchsorted(pd.Timestamp(j, 1, 1), "left")) - 1 + ende if ende > 0 else int(kal.searchsorted(pd.Timestamp(j, 3, 1), "left")) - 1)
        if v >= len(kal) or k < MIN_TAGE:
            continue
        x = korb(f, kal, k, v, umsatz)
        if len(x) < 6:
            continue
        m, c = float(mass.iloc[v] / mass.iloc[k] - 1), float(bar.iloc[v] / bar.iloc[k] - 1)
        ver, gew = drittel(x)
        aus[j] = {"kauf": str(kal[k].date()), "verkauf": str(kal[v].date()), "fonds": len(x), "brutto": float(x["rendite"].mean()), "vergleich": hebel * m - (hebel - 1) * c, "mehr": float(x["rendite"].mean()) - 2 * kosten - (hebel * m - (hebel - 1) * c), "verlierer": ver, "gewinner": gew, "jahr": float(x["jahr"].mean()), "im_plus": float((x["rendite"] > 0).mean())}
    return pd.DataFrame(aus).T


def abschlag(f, nav, kal, jahre) -> pd.DataFrame:
    """Kursveränderung minus Veränderung des Fondsvermögens, beide ohne Ausschüttungen: was der schrumpfende Abschlag bringt."""
    aus = {}
    for j in jahre:
        k, v = termin(kal, j)
        if v >= len(kal):
            continue
        x, y = korb(f, kal, k, v), []
        for n in x.index:
            g = nav.get(n)
            if g is not None and kal[k] in g.index and kal[v] in g.index and g.index[0] < kal[k] - pd.Timedelta(days=60):
                y.append((x.loc[n, "kurs"], g.loc[kal[v], "ohne"] / g.loc[kal[k], "ohne"] - 1))
        if len(y) >= 6:
            y = np.array(y)
            aus[j] = {"fonds": len(y), "kurs": float(y[:, 0].mean()), "vermoegen": float(y[:, 1].mean()), "abschlag": float((y[:, 0] - y[:, 1]).mean())}
    return pd.DataFrame(aus).T


def weg(f, nav, kal, jahre, vor: int = 60, nach: int = 45) -> dict:
    """Preis gemessen am Fondsvermögen, Tag für Tag um Weihnachten, Kauftag = 0. Mittel über die Fonds, dann über die Jahre. Das letzte Jahr läuft noch."""
    v = {n: (d["ohne"] / nav[n]["ohne"].reindex(d.index)).dropna() for n, d in f.items() if n in nav}
    linien = {}
    for j in jahre:
        k = min(termin(kal, j)[0], len(kal) - 1)
        tage = kal[max(0, k - vor):min(len(kal), k + nach + 1)]
        y = pd.DataFrame({n: q.reindex(tage) / q.get(kal[k], np.nan) - 1 for n, q in v.items()})
        y = y.loc[:, y.notna().mean() > .9]
        if y.shape[1] >= 6:
            linien[j] = pd.Series(y.mean(axis=1).to_numpy(), [int(kal.get_loc(t)) - k for t in tage])
    return linien


def rechnen() -> dict:
    with ThreadPoolExecutor(8) as p:
        roh = dict(zip(MUNI + REST, p.map(kurse, MUNI + REST)))
        nav_roh = dict(zip(MUNI + REST, p.map(lambda t: kurse(f"X{t}X") if roh[t] is not None else None, MUNI + REST)))
    mass_roh, irx, spx = kurse("VWLTX"), kurse("^IRX")["Close"], kurse("^GSPC")
    kal = spx.index
    f = {t: fonds(d, kal) for t, d in roh.items() if d is not None and len(d) > 300}
    nav = {t: fonds(d, kal) for t, d in nav_roh.items() if d is not None and len(d) > 300}
    muni, rest = {t: f[t] for t in MUNI if t in f and t not in FREMD}, {t: f[t] for t in REST if t in f}
    mass, bar = (1 + putzen(mass_roh["Adj Close"].pct_change().fillna(0))).cumprod().reindex(kal).ffill(), geld(kal, irx)
    alle = range(1991, BIS + 1)
    h = lauf(muni, kal, mass, bar, alle)
    haupt = h[h.index >= AB]
    kz = {"haupt": kenn(haupt["mehr"]), "roh": kenn(haupt["brutto"]), "vergleich": kenn(haupt["vergleich"]), "verlierer": kenn(haupt["verlierer"] - haupt["gewinner"]), "frisch": kenn(h[h.index >= FRISCH]["mehr"]), "frisch_verlierer": kenn((h["verlierer"] - h["gewinner"])[h.index >= FRISCH]), "vor_2001": kenn(h[h.index < AB]["mehr"]), "vor_2001_roh": kenn(h[h.index < AB]["brutto"])}
    j = range(AB, BIS + 1)
    var = lambda **o: kenn(lauf(muni, kal, mass, bar, j, **o)["mehr"])
    ohne = lambda n: kenn(haupt["mehr"].astype(float).sort_values().iloc[:-n])
    kz["ohne_bestes"], kz["ohne_zwei_beste"] = ohne(1), ohne(2)
    kz["mit_fremden"] = kenn(lauf({t: f[t] for t in MUNI if t in f}, kal, mass, bar, range(AB, BIS + 1))["mehr"])
    kz["nur_verlierer"] = kenn(haupt["verlierer"] - 2 * KOSTEN - haupt["vergleich"])
    kz["nur_verlierer_roh"] = kenn(haupt["verlierer"])
    kz["varianten"] = {"zehn_tage_frueher": var(versatz=-10), "fuenf_tage_frueher": var(versatz=-5), "vier_tage_spaeter": var(versatz=4), "nur_fuenf_tage_januar": var(ende=5), "bis_ende_februar": var(ende=-1), "doppelte_kosten": var(kosten=2 * KOSTEN), "vergleich_ohne_hebel": var(hebel=1), "hebel_2": var(hebel=2), "umsatz_1_mio": var(umsatz=1e6)}
    monate = {m: lauf(muni, kal, mass, bar, j, monat=m)["mehr"] for m in range(1, 13)}
    kz["monate"] = {str(m): kenn(x) for m, x in monate.items()}
    ab = abschlag(muni, nav, kal, range(2002, BIS + 1))
    kz["abschlag"] = kenn(ab["abschlag"])
    ar = abschlag(rest, nav, kal, range(2002, BIS + 1))
    kz["uebrige"] = kenn(ar["abschlag"])
    kz["uebrige_frisch"] = kenn(ar["abschlag"][ar.index >= FRISCH])
    lin = np.polyfit(haupt["jahr"].astype(float), haupt["mehr"].astype(float), 1)
    kz["kursverlust"] = {"korrelation": float(np.corrcoef(haupt["jahr"].astype(float), haupt["mehr"].astype(float))[0, 1]), "steigung": float(lin[0]), "achse": float(lin[1]), "nach_minus": kenn(haupt["mehr"][haupt["jahr"] < 0]), "nach_plus": kenn(haupt["mehr"][haupt["jahr"] >= 0])}
    lin_ = weg(muni, nav, kal, range(2002, BIS + 2))
    fertig = pd.DataFrame({j: x for j, x in lin_.items() if j <= BIS})
    schlimm = [j for j in fertig if j in haupt.index and haupt.loc[j, "jahr"] < 0]
    pfad = [{"tag": int(t), "alle": float(z.mean()), "nach_minus": float(z[schlimm].mean()), "jetzt": float(lin_[BIS + 1][t]) if BIS + 1 in lin_ and t in lin_[BIS + 1].index and np.isfinite(lin_[BIS + 1][t]) else None} for t, z in fertig.iterrows()]
    # Stand heute: wer käme in den Korb? Nur Prozentwerte, keine Kurse.
    t = kal[-1]
    alt = kal[int(kal.searchsorted(pd.Timestamp(t.year, 1, 1), "left")) - 1]
    jetzt = []
    for n, d in muni.items():
        # Yahoo liefert manche Fonds einen Tag später, deshalb gilt der letzte Kurs, wenn er höchstens vier Tage alt ist.
        x = d.iloc[-1]
        if (t - d.index[-1]).days > 4 or x["alter"] < MIN_TAGE or not x["umsatz"] >= MIN_UMSATZ:
            continue
        z = {"fonds": n, "jahr": float(x["ohne"] / d.loc[alt, "ohne"] - 1) if alt in d.index else None}
        if n in nav and alt in nav[n].index and (t - nav[n].index[-1]).days <= 7:
            z["vermoegen_jahr"] = float(nav[n]["ohne"].iloc[-1] / nav[n].loc[alt, "ohne"] - 1)
        if nav_roh.get(n) is not None:
            q = (roh[n]["Close"] / nav_roh[n]["Close"].reindex(roh[n].index).ffill(limit=3)).dropna()
            if len(q) > 250:
                z |= {"abschlag": float(q.iloc[-1] - 1), "abschlag_jahr": float(q.iloc[-250:].median() - 1)}
        jetzt.append(z)
    fragen = [("haupt", kz["haupt"]["t"], 2, kz["haupt"]["mittel"] > 0 and kz["haupt"]["t"] >= 2), ("verlierer", kz["verlierer"]["t"], 2, kz["verlierer"]["mittel"] > 0 and kz["verlierer"]["t"] >= 2), ("frisch", kz["frisch"]["plus"], 5, kz["frisch"]["mittel"] > 0 and kz["frisch"]["plus"] >= 5)]
    ja = [bool(x[3]) for x in fragen]
    for n, v in kz.items():
        print(n, v, flush=True)
    print(h.to_string(), ab.to_string(), ar.to_string(), sep="\n", flush=True)
    satz = lambda d: [{"jahr_nr": int(i), **{k: (v if not isinstance(v, float) or np.isfinite(v) else None) for k, v in z.items()}} for i, z in d.to_dict("index").items()]
    return {"urteil": "haelt" if all(ja) else "kippt" if not ja[0] else "teils", "kriterien": [{"text": a, "wert": float(b), "grenze": c, "erfuellt": bool(e)} for a, b, c, e in fragen], "kennzahlen": kz, "bild": {"jahre": satz(h), "abschlag": satz(ab), "uebrige": satz(ar), "weg": pfad, "weg_jahre": len(fertig.columns), "weg_nach_minus": len(schlimm), "heute": {"stand": str(t.date()), "jahr_mittel": float(np.mean([z["jahr"] for z in jetzt if z["jahr"] is not None])), "im_minus": sum((z["jahr"] or 0) < 0 for z in jetzt), "vermoegen_mittel": float(np.mean([z["vermoegen_jahr"] for z in jetzt if "vermoegen_jahr" in z])), "abschlag": float(np.mean([z["abschlag"] for z in jetzt if "abschlag" in z])), "abschlag_jahr": float(np.mean([z["abschlag_jahr"] for z in jetzt if "abschlag" in z])), "vwltx_jahr": float(mass.loc[t] / mass.loc[alt] - 1), "schlimmere_jahre": [int(i) for i in haupt.index if haupt.loc[i, "jahr"] < np.mean([z["jahr"] for z in jetzt if z["jahr"] is not None])], "fonds": sorted(jetzt, key=lambda z: z["jahr"] if z["jahr"] is not None else 9)}}, "fonds": {"muni": len(muni), "uebrige": len(rest), "mit_vermoegen": sum(t in nav for t in muni)}}
