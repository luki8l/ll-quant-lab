"""Welche Fonds es gibt, in welchen Versionen, und welche die Hauptversion ist."""
from __future__ import annotations

from functools import partial

from . import v1, v21

FUNDS = {"preserve": {"1.0": v1.preserve, "2.1": partial(v21.make, "preserve")}, "core": {"1.0": v1.core, "2.1": partial(v21.make, "core")},
         "equity": {"2.1": partial(v21.make, "equity")}, "digital": {"1.0": v1.digital}}
# Nach den Urteilsregeln in REGELN.md. Version 2.1 läuft nur im Vorwärts-Test mit, weil sie ihre Verlustgrenzen reißt.
MAIN = {"preserve": "1.0", "core": "1.0", "equity": None, "digital": "1.0"}
