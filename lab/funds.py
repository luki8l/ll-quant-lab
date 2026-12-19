"""Welche Fonds es gibt, in welchen Versionen, und welche die Endversion ist."""
from __future__ import annotations

from functools import partial

from . import v1, v3, v21

FUNDS = {"preserve": {"1.0": v1.preserve, "2.1": partial(v21.make, "preserve"), "3.0": partial(v3.make, "preserve")},
         "core": {"1.0": v1.core, "2.1": partial(v21.make, "core"), "3.0": partial(v3.make, "core")},
         "equity": {"2.1": partial(v21.make, "equity"), "3.0": partial(v3.make, "equity")},
         "digital": {"1.0": v1.digital, "3.0": v3.digital}}
# Urteil der Prüfung auf den Jahren vor 2007, siehe REGELN.md. Bleibt bis mindestens 31.12.2027 so.
MAIN = {"preserve": "1.0", "core": "1.0", "equity": "3.0", "digital": "1.0"}
