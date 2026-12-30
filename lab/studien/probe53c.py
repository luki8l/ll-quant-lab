"""Probe zum Papierdepot, Teil 4: Kommt der tägliche Rechenkern an vergangenen Umbautagen auf dieselben Ränge wie die Studie?"""
import pandas as pd

from .. import mini


def rechnen() -> dict:
    return {t: mini.signal(pd.Timestamp(t), None) for t in ("2026-09-30", "2026-10-30")}
