"""Hilfslauf zu Nr. 43: Nachträge neu zuordnen."""
from __future__ import annotations

import json
from pathlib import Path

from .kleinvorrang_daten import verzeichnis, zuordnen


def rechnen() -> dict:
    alt = json.loads(Path(__file__).with_name("kleinvorrang_liste.json").read_text())
    neu = zuordnen(alt, verzeichnis())
    return {"anders": sum(a["nachtraege"] != b["nachtraege"] for a, b in zip(alt, neu)), "liste": neu}
