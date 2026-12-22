"""Zweiter Vorab-Blick für die Rückkaufangebote: Ergebnistexte und Kursquellen. Keine Renditen, nur Abdeckung und Textstellen."""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from . import werkzeug as w
from .kvdaten import laden, schnipsel

MITO = "https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{}.parquet"


def lesen(x: dict) -> dict:
    t = laden(x["pfad"])
    aus = {"pfad": x["pfad"], "firma": x["firma"], "tag": x["tag"], "kopf": t[:0]}
    aus["preis"] = schnipsel(t, r"price[s]? (?:per share )?(?:of |at )?(?:not|no) (?:greater|less|more|higher|lower|in excess)", 80, 260, 2) + schnipsel(t, r"(?:at|for) (?:a |the )?(?:purchase |cash |fixed )?price of \$ ?[\d.,]+", 100, 160, 2)
    aus["kurs"] = schnipsel(t, r"(?:last reported|last|closing|reported)[^.$]{0,60}(?:price|sale)[^$]{0,200}\$ ?[\d.,]+", 220, 120, 3)
    aus["symbol"] = schnipsel(t, r"symbols? \(?\"? ?[\"']?[A-Z]{1,5}\b", 60, 30, 2)
    aus["ende"] = schnipsel(t, r"expire", 20, 160, 1)
    aus["steuer"] = schnipsel(t, r"withh(?:o|e)ld[^.]{0,260}30%|30%[^.]{0,200}withh(?:o|e)ld", 160, 260, 1)
    aus["vorrang"] = [s for s in schnipsel(t, r"fewer than 100|less than 100|99 (?:shares )?or (?:fewer|less)", 160, 200, 1)]
    na, erg = x["nachtraege"], []
    for tag, pfad in na[-3:]:
        u = laden(pfad, 1_000_000)
        erg.append({"tag": tag, "zusage": schnipsel(u, r"(?:accept(?:ed|s)?|purchase[ds]?|acquired?|repurchase[ds]?)[^.$]{0,260}\$ ?\d[\d.,]*(?: net)? per (?:common |ordinary )?(?:share|unit|ads)", 60, 200, 2),
                    "faktor": schnipsel(u, r"proration factor[^.%]{0,160}[\d.]+ ?%|[\d.]+ ?%[^.]{0,80}proration", 40, 80, 1), "abbruch": schnipsel(u, r"terminat|withdraw(?:n|ing|al of) the (?:tender )?offer", 80, 160, 1) if len(u) < 60000 else []})
    aus["ergebnis"] = erg
    return aus


class Fern:
    """Datei im Netz, aus der nur die gebrauchten Teile gelesen werden."""

    def __init__(self, url: str):
        import requests

        self.s, self.pos, self.closed = requests.Session(), 0, False
        r = self.s.head(url, allow_redirects=True, timeout=60)
        self.url, self.size = r.url, int(r.headers["Content-Length"])

    def seek(self, n: int, wie: int = 0) -> int:
        self.pos = n if wie == 0 else (self.pos + n if wie == 1 else self.size + n)
        return self.pos

    def tell(self) -> int:
        return self.pos

    def read(self, n: int = -1) -> bytes:
        ende = self.size if n is None or n < 0 else min(self.size, self.pos + n)
        if ende <= self.pos:
            return b""
        r = self.s.get(self.url, headers={"Range": f"bytes={self.pos}-{ende - 1}"}, timeout=300)
        r.raise_for_status()
        self.pos = ende
        return r.content

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def writable(self) -> bool:
        return False

    def close(self) -> None:
        self.closed = True

    def flush(self) -> None:
        pass


def mito_probe() -> dict:
    import pyarrow.parquet as pq

    aus = {}
    for m, ks in (("2004-11", ["CPY", "UTMD"]), ("2012-05", ["UTMD", "QQQ"]), ("2017-11", ["PRPH", "UTMD"])):
        try:
            f = Fern(MITO.format(m))
            for _ in (0,):
                p = pq.ParquetFile(f)
                sp = p.schema_arrow.names
                info = {"spalten": sp, "zeilen": p.metadata.num_rows, "gruppen": p.metadata.num_row_groups, "groesse_mb": f.size / 1e6}
                s = next(c for c in sp if c.lower() in ("ticker", "symbol", "sym"))
                tab = p.read_row_group(0).to_pandas()
                info["erste"] = tab.head(3).astype(str).to_dict("records")
                alle = set(p.read(columns=[s]).to_pandas()[s].unique())
                info["ticker"] = len(alle)
                info["da"] = {k: k in alle for k in ks}
                j = p.schema_arrow.names.index(s)
                st = [p.metadata.row_group(g).column(j).statistics for g in range(min(3, p.metadata.num_row_groups))]
                info["sortiert"] = [(str(x.min), str(x.max)) if x else None for x in st]
            aus[m] = info
        except Exception as ex:  # noqa: BLE001
            aus[m] = {"fehler": f"{type(ex).__name__}: {str(ex)[:300]}"}
    return aus


def rechnen() -> dict:
    k = json.loads((w.ROOT / "app/src/data/studien/kvdaten.json").read_text())["kandidaten"]
    with ThreadPoolExecutor(4) as ex:
        z = list(ex.map(lesen, k))
    probe = mito_probe()
    print("Probe", json.dumps(probe)[:3000], flush=True)
    return {"mito": probe, "faelle": z}
