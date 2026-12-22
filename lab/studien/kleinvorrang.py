"""Nr. 43 Vorrang für Kleine: Verdient man an Rückkaufangeboten, wenn man unter 100 Aktien hat? Regeln in REGELN.md, Nr. 43.

Lakonishok und Vermaelen (1990), Gegenstimme Kadapakkam, Zhang und Yildirim (2021). Texte: SEC (SC TO-I und SC TO-I/A). Kurse: Minutenkurse
aller US-Aktien aus der freien Sammlung mito0o852/OHLCV-1m. Im Ergebnis stehen nur Kennzahlen und Renditen, keine Kurse."""
from __future__ import annotations

import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from . import werkzeug as w
from .kleinvorrang_daten import laden
from .kleinvorrang_text import lesen

LISTE = Path(__file__).with_name("kleinvorrang_liste.json")
HAND = Path(__file__).with_name("kleinvorrang_handlese.json")  # Fälle, in denen die Suchmuster falsch oder nichts lasen, mit Beleg aus dem Dokument
MINUTEN = "https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{}.parquet"
STUECK, KOSTEN, PASST, GRENZE = 99, .005, .03, pd.Timestamp("2016-01-01")
MINDEST = 20


def texte() -> pd.DataFrame:
    """Je Angebot die gelesenen Felder."""
    liste = json.loads(LISTE.read_text())

    def eins(x: dict) -> dict:
        na = [(t, laden(p, 1_000_000)) for t, p in x["nachtraege"]]
        return {"firma": x["firma"], "tag": x["tag"], "pfad": x["pfad"], **lesen(laden(x["pfad"]), na, x["tag"])}

    with ThreadPoolExecutor(3) as ex:
        z = list(ex.map(eins, liste))
    hand = {x["pfad"]: x["felder"] for x in json.loads(HAND.read_text())}
    d = pd.DataFrame([{"anteil": 1.0, **x, **hand.get(x["pfad"], {})} for x in z])
    d["tag"], d["kurs_tag"], d["am"], d["stichtag"] = (pd.to_datetime(d[c]) for c in ("tag", "kurs_tag", "am", "stichtag"))
    return doppelte(d.sort_values(["tag", "pfad"]).reset_index(drop=True))


def doppelte(d: pd.DataFrame) -> pd.DataFrame:
    """Dasselbe Angebot kann zweimal eingereicht sein. Gleiche Firma innerhalb von fünf Tagen: Nur die erste Einreichung zählt."""
    ab = d.sort_values(["firma", "tag"]).groupby("firma")["tag"].diff().dt.days
    return d.assign(doppelt=(ab <= 5).reindex(d.index).fillna(False))


def monat(m: str, kuerzel: list[str]) -> pd.DataFrame:
    """Tagesschlusskurse eines Monats für die gesuchten Kürzel, aus Minutenkerzen zwischen 9:30 und 16:00 Uhr New York."""
    import pyarrow.parquet as pq
    import requests

    p = w.ORT / "kv_kurse" / f"{m}.parquet"
    if p.exists():
        d = pd.read_parquet(p)
        if set(kuerzel) <= set(json.loads((p.with_suffix(".json")).read_text())):
            return d
    with tempfile.NamedTemporaryFile(suffix=".parquet") as f:
        for _ in range(3):
            with requests.get(MINUTEN.format(m), stream=True, timeout=600) as r:
                if r.status_code == 404:
                    return pd.DataFrame(columns=["tag", "ticker", "close"])
                if not r.ok:
                    continue
                f.seek(0)
                f.truncate()
                for c in r.iter_content(2**20):
                    f.write(c)
                f.flush()
                break
        d = pq.read_table(f.name, columns=["timestamp", "ticker", "close"], filters=[("ticker", "in", kuerzel)]).to_pandas()
    p.parent.mkdir(parents=True, exist_ok=True)
    d = tagesschluss(d)
    d.to_parquet(p)
    p.with_suffix(".json").write_text(json.dumps(sorted(kuerzel)))
    return d


def tagesschluss(d: pd.DataFrame) -> pd.DataFrame:
    if d.empty:
        return pd.DataFrame(columns=["tag", "ticker", "close"])
    z = pd.to_datetime(d["timestamp"], utc=True).dt.tz_convert("America/New_York")
    mi = z.dt.hour * 60 + z.dt.minute
    d = d.assign(tag=z.dt.tz_localize(None).dt.normalize(), z=z)[(mi >= 570) & (mi < 960)].sort_values("z")
    return d.groupby(["ticker", "tag"], as_index=False)["close"].last()[["tag", "ticker", "close"]]


def kurse(d: pd.DataFrame) -> dict[str, pd.Series]:
    """Tagesschlusskurse aller Kürzel für alle Monate, in denen ein Angebot lief."""
    ok = d["symbol"].notna() & d["kurs_tag"].notna()
    monate = sorted({str(m) for a, b in zip(d.loc[ok, "kurs_tag"], d.loc[ok, "am"].fillna(d["tag"])) for m in pd.period_range(a, b + pd.Timedelta(days=12), freq="M")})
    kuerzel = sorted(set(d.loc[ok, "symbol"]))
    teile = []
    for i, m in enumerate(monate):
        teile.append(monat(m, kuerzel))
        if i % 25 == 0:
            print(f"Kurse {m} ({i + 1}/{len(monate)})", flush=True)
    a = pd.concat(teile, ignore_index=True)
    return {k: x.set_index("tag")["close"].sort_index() for k, x in a.groupby("ticker")}


def pruefen(d: pd.DataFrame, k: dict[str, pd.Series]) -> pd.DataFrame:
    """Sagt je Angebot, ob es zählt, und wenn nicht, warum nicht. `verpasst`: Der Vorrang galt für einen Käufer nach der Ankündigung nicht (Nachtrag 1)."""
    grund, faktor = [], []
    for x in d.itertuples():
        c = k.get(x.symbol) if isinstance(x.symbol, str) else None
        amtag = c.get(x.kurs_tag) if c is not None and pd.notna(x.kurs_tag) else None
        faktor.append(float(amtag / x.kurs) if amtag is not None and x.kurs else np.nan)
        if pd.isna(x.unten):
            grund.append("kein Preis im Text")
        elif not isinstance(x.symbol, str) or pd.isna(x.kurs):
            grund.append("kein Kürzel oder Kurs im Text")
        elif amtag is None:
            grund.append("kein Börsenkurs gefunden")
        elif abs(amtag / x.kurs - 1) > PASST:
            grund.append("Börsenkurs passt nicht zum Text")
        elif x.art == "unklar":
            grund.append("Ausgang unklar")
        elif x.art == "darunter":
            grund.append("unter dem Mindestpreis bezahlt")
        else:
            grund.append("zählt")
    d = d.assign(grund=grund, faktor=faktor)
    d["verpasst"] = np.select([d["doppelt"], ~d["vorrang"].astype(bool), d["stichtag"] <= d["tag"]], ["doppelt eingereicht", "kein Vorrang für Kleine", "Aktien schon vor dem Kauf nötig"], "")
    return d


def handeln(d: pd.DataFrame, k: dict[str, pd.Series], spy: pd.Series) -> pd.DataFrame:
    """Kauf zum Schluss des ersten Handelstags nach der Einreichung, Ausgang laut Text. Auch unklare Ausgänge, dann Verkauf an der Börse."""
    z = []
    for x in d[d["grund"].isin(["zählt", "Ausgang unklar", "unter dem Mindestpreis bezahlt"])].itertuples():
        c = k[x.symbol]
        nach = c[(c.index > x.tag) & (c.index <= x.tag + pd.Timedelta(days=7))]
        if nach.empty or pd.isna(x.am):
            continue
        t0, p0 = nach.index[0], float(nach.iloc[0])
        spaeter = c[(c.index > x.am) & (c.index <= x.am + pd.Timedelta(days=12))]
        boerse = float(spaeter.iloc[0]) if len(spaeter) else np.nan
        if x.am <= t0:
            continue
        erloes = boerse
        if x.art in ("bezahlt", "darunter"):  # anteil unter 1: Vorrang nachträglich gestrichen, der Rest geht an die Börse
            erloes = x.bezahlt if x.anteil == 1 else x.anteil * x.bezahlt + (1 - x.anteil) * boerse
        s = spy[:x.am].iloc[-1] / spy[:t0].iloc[-1] - 1
        z.append({"firma": x.firma, "tag": x.tag, "kauf": t0, "ende": x.am, "art": x.art, "fest": x.unten == x.oben, "unten": x.unten, "oben": x.oben, "bezahlt": x.bezahlt, "p0": p0, "boerse": boerse,
                  "sicher": p0 * (1 + KOSTEN) < x.unten, "brutto": erloes / p0 - 1, "netto": erloes / p0 - 1 - KOSTEN, "spy": s, "ueber": erloes / p0 - 1 - KOSTEN - s,
                  "dollar": STUECK * (erloes - p0 * (1 + KOSTEN)), "einsatz": STUECK * p0, "quote": x.quote, "steuer30": x.steuer30, "verpasst": x.verpasst, "anteil": x.anteil})
    return pd.DataFrame(z)


def kenn(h: pd.DataFrame, spalte: str = "ueber") -> dict:
    x = h[spalte].dropna()
    if len(x) < 3:
        return {"n": int(len(x))}
    q = x.groupby(h.loc[x.index, "kauf"].dt.to_period("Q")).mean()
    return {"n": int(len(x)), "mittel": float(x.mean()), "median": float(x.median()), "t": float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))), "gewinner": float((x > 0).mean()), "schlechtester": float(x.min()), "bester": float(x.max()),
            "t_quartale": float(q.mean() / q.std(ddof=1) * np.sqrt(len(q))) if len(q) > 2 else None, "dollar_mittel": float(h.loc[x.index, "dollar"].mean()), "dollar_median": float(h.loc[x.index, "dollar"].median()),
            "tage": float((h.loc[x.index, "ende"] - h.loc[x.index, "kauf"]).dt.days.median()), "einsatz_median": float(h.loc[x.index, "einsatz"].median())}


def gebunden(h: pd.DataFrame) -> dict:
    """Wie viel Geld gleichzeitig in Angeboten steckt, je Kalendertag."""
    if h.empty:
        return {}
    i = pd.date_range(h["kauf"].min(), h["ende"].max())
    x = pd.Series(0.0, index=i)
    for r in h.itertuples():
        x[r.kauf:r.ende] += r.einsatz
    return {"hoechstens": float(x.max()), "mittel_wenn_investiert": float(x[x > 0].mean()), "tage_investiert": float((x > 0).mean())}


def auswerten(d: pd.DataFrame, h: pd.DataFrame) -> dict:
    roh = h[h["art"].isin(["bezahlt", "abbruch"]) & h["sicher"]]
    h = h[h["verpasst"] == ""]
    fest = h[h["art"].isin(["bezahlt", "abbruch"])]
    s = fest[fest["sicher"]]
    alt, neu = s[s["tag"] < GRENZE], s[s["tag"] >= GRENZE]
    ohne = lambda x: x.drop(index=x["ueber"].idxmax()) if len(x) else x
    k1, k2 = kenn(alt), kenn(neu)
    j = lambda k: bool(k["n"] >= MINDEST and k.get("mittel", 0) > 0 and k.get("t", 0) >= 2)
    j1, j2 = j(k1), j(k2)
    urteil = "haelt" if j1 and j2 else ("teils" if j1 or j2 else "kippt")
    alle_s = h[h["sicher"]]
    erlebt = alle_s[alle_s["art"] != "unklar"]
    zaehlt = d[d["grund"] == "zählt"]
    gruende = {**d["grund"].value_counts().to_dict(), **zaehlt.loc[zaehlt["verpasst"] != "", "verpasst"].value_counts().to_dict(), "zählt": int((zaehlt["verpasst"] == "").sum())}
    q = s["quote"].dropna()
    g = s[s["quote"].notna() & s["boerse"].notna() & (s["art"] == "bezahlt")]
    gross = g["quote"] / 100 * g["bezahlt"] / g["p0"] + (1 - g["quote"] / 100) * g["boerse"] / g["p0"] - 1 - KOSTEN - g["spy"]
    steuer = {str(r): float((s["bezahlt"] * (1 - r / 100) / s["p0"] - 1 - KOSTEN)[s["art"] == "bezahlt"].mean()) for r in (15, 30)}
    je_jahr = s.groupby(s["tag"].dt.year).agg(n=("dollar", "size"), dollar=("dollar", "sum"), mittel=("ueber", "mean"))
    return {
        "urteil": urteil, "von": str(h["tag"].min().date()), "bis": str(h["tag"].max().date()),
        "kriterien": [
            {"text": "Angebote 2001 bis 2015: Mittel über SPY nach Kosten über null, t ≥ 2", "wert": k1.get("t"), "grenze": 2.0, "erfuellt": j1},
            {"text": "Angebote 2016 bis heute: Mittel über SPY nach Kosten über null, t ≥ 2", "wert": k2.get("t"), "grenze": 2.0, "erfuellt": j2},
        ],
        "kennzahlen": {
            "gefunden": int(len(d)), "gruende": gruende, "ausgang": d["art"].value_counts().to_dict(),
            "sicher": {"alt": k1, "neu": k2, "alle": kenn(s)}, "sicher_brutto": {"alt": kenn(alt, "brutto"), "neu": kenn(neu, "brutto")},
            "abbrueche": int((s["art"] == "abbruch").sum()), "gestrichen": int((s["anteil"] < 1).sum()), "gebrochen_mittel": float(s.loc[(s["art"] == "abbruch") | (s["anteil"] < 1), "netto"].mean()) if ((s["art"] == "abbruch") | (s["anteil"] < 1)).any() else None,
            "gesenkt": [{"firma": r.firma, "tag": str(r.tag.date()), "netto": float(r.netto)} for r in erlebt[erlebt["art"] == "darunter"].itertuples()], "gehalten_mittel": float(s.loc[(s["art"] == "bezahlt") & (s["anteil"] == 1), "netto"].mean()), "abbruch_mittel": float(s.loc[s["art"] == "abbruch", "netto"].mean()) if (s["art"] == "abbruch").any() else None,
            "ohne_besten": {"alt": kenn(ohne(alt)), "neu": kenn(ohne(neu)), "alle": kenn(ohne(s))}, "mit_gesenkten": {"alt": kenn(erlebt[erlebt["tag"] < GRENZE]), "neu": kenn(erlebt[erlebt["tag"] >= GRENZE])}, "nach_wortlaut": {"alt": kenn(roh[roh["tag"] < GRENZE]), "neu": kenn(roh[roh["tag"] >= GRENZE])}, "alle_angebote": {"alt": kenn(fest[fest["tag"] < GRENZE]), "neu": kenn(fest[fest["tag"] >= GRENZE]), "alle": kenn(fest)},
            "fest": kenn(s[s["fest"]]), "spanne": kenn(s[~s["fest"]]), "spanne_ohne_abstand": kenn(fest[~fest["fest"] & ~fest["sicher"]]),
            "mit_unklaren": {"alt": kenn(alle_s[alle_s["tag"] < GRENZE]), "neu": kenn(alle_s[alle_s["tag"] >= GRENZE])},
            "kuerzung": {"n": int(len(q)), "median": float(q.median()) if len(q) else None, "unter_50": float((q < 50).mean()) if len(q) else None},
            "grosse": {"n": int(len(g)), "klein": float(g["ueber"].mean()) if len(g) else None, "gross": float(gross.mean()) if len(g) else None, "klein_median": float(g["ueber"].median()) if len(g) else None, "gross_median": float(gross.median()) if len(g) else None},
            "steuer": {"dokumente_30": float(d["steuer30"].mean()), "in_regel_30": float(s["steuer30"].mean()), "rendite_nach": steuer, "rendite_ohne": float(s.loc[s["art"] == "bezahlt", "netto"].mean())},
            "gebunden": gebunden(s), "dollar_je_jahr": float(s["dollar"].sum() / ((s["tag"].max() - s["tag"].min()).days / 365.25)), "stueck": STUECK, "kosten": KOSTEN,
        },
        "bild": {"jahre": {str(a): {"n": int(b.n), "dollar": float(b.dollar), "mittel": float(b.mittel)} for a, b in je_jahr.iterrows()},
                 "beispiele": [{"firma": r.firma, "tag": str(r.tag.date()), "art": "gestrichen" if r.anteil < 1 else r.art, "quote": None if pd.isna(r.quote) else float(r.quote), "tage": int((r.ende - r.kauf).days), "netto": float(r.netto), "dollar": float(r.dollar)} for r in s.sort_values("tag").itertuples()]},
        "hinweise": ["Nur Kennzahlen und Renditen, keine Kurse.", "Texte mit festen Suchmustern gelesen. Angebote ohne klaren Ausgang sind gezählt, aber nicht im Urteil."],
    }


def rechnen() -> dict:
    d = texte()
    print("Gelesen:", d["art"].value_counts().to_dict(), "Preis", int(d["unten"].notna().sum()), "Kürzel", int(d["symbol"].notna().sum()), "Kurs", int(d["kurs"].notna().sum()), flush=True)
    k = kurse(d)
    d = pruefen(d, k)
    print(d["grund"].value_counts().to_dict(), d["verpasst"].value_counts().to_dict(), flush=True)
    return auswerten(d, handeln(d, k, w.yahoo("SPY")["Close"]))
