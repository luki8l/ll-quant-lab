"""Gegenrechnung zu Nr. 43 (Vorrang für Kleine), nur nach REGELN.md und ohne Blick in den Lab-Code. Schritt 1: nur Texte lesen, noch keine Kurse."""
from __future__ import annotations

import json
import os
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import gegenkleinvorrang_lesen as g
from . import werkzeug as w

LISTE = Path(__file__).with_name("gegenkleinvorrang_liste.json")
HF = "https://huggingface.co/datasets/mito0o852/OHLCV-1m/resolve/main/data/ohlcv_{}.parquet"


def angebote() -> tuple[list[dict], int]:
    """Die Liste ohne doppelte Einreichungen (dieselbe Nummer unter zwei Firmen)."""
    alle, da, r = json.loads(LISTE.read_text()), set(), []
    for a in alle:
        n = a["pfad"].rsplit("/", 1)[-1]
        if n not in da:
            da.add(n)
            r.append(a)
    return r, len(alle) - len(r)


def _lesen(a: dict) -> dict:
    try:
        return g.lesen(a)
    except Exception as e:  # noqa: BLE001
        return {"da": False, "fehler": f"{type(e).__name__} {str(e)[:80]}"}


def probe() -> None:
    """Aufbau der Kursdateien ansehen: Monate, Spalten, Schreibweise der Kürzel."""
    import requests

    r = requests.get("https://huggingface.co/api/datasets/mito0o852/OHLCV-1m/tree/main/data?limit=1000", timeout=60)
    n = sorted(x["path"].rsplit("_", 1)[-1][:7] for x in r.json()) if r.ok else []
    print("KURSE Monate", len(n), n[:3], n[-3:], r.status_code)
    import pyarrow.parquet as pq

    for m in (n[0], "2015-06"):
        with tempfile.NamedTemporaryFile(suffix=".parquet") as f:
            t0 = time.time()
            with requests.get(HF.format(m), stream=True, timeout=300) as q:
                for b in q.iter_content(1 << 20):
                    f.write(b)
            f.flush()
            p = pq.ParquetFile(f.name)
            t = p.read_row_group(0).to_pandas()
            k = set()
            for i in range(p.num_row_groups):
                k |= set(p.read_row_group(i, columns=["ticker"])["ticker"].unique().to_pylist())
            print("KURSE", m, os.path.getsize(f.name), p.schema_arrow, p.num_row_groups, p.metadata.num_rows, round(time.time() - t0))
            print(t.head(3).to_string(), len(k), sorted(x for x in k if x and not x.isalpha())[:60])


def rechnen() -> dict:
    liste, doppelt = angebote()
    pfade = [a["pfad"] for a in liste] + [n[1] for a in liste for n in a["nachtraege"]]
    t0 = time.time()
    fehlt = g.alle_laden(pfade)
    print("geladen", len(pfade) - len(fehlt), "von", len(pfade), round(time.time() - t0), "s", sorted(fehlt)[:10])
    with ProcessPoolExecutor() as ex:
        e = list(ex.map(_lesen, liste, chunksize=8))
    print("gelesen", round(time.time() - t0), "s")
    for i, (a, x) in enumerate(zip(liste, e)):
        try:
            g.zeigen(i, a, x)
        except Exception as f:  # noqa: BLE001
            print("FEHLER", i, type(f).__name__, str(f)[:100])
    try:
        probe()
    except Exception as f:  # noqa: BLE001
        print("PROBE", type(f).__name__, str(f)[:200])
    print("Speicher MB", sum(p.stat().st_size for p in g.ABLAGE.glob("*")) // 10**6, w.ORT)
    return {"angebote": len(liste), "doppelt": doppelt, "gelesen": sum(x["da"] for x in e)}
