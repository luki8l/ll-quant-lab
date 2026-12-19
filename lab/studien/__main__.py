"""Aufruf: python -m lab.studien <name> [<name> ...]"""
import importlib
import sys

from .werkzeug import schreiben

for name in sys.argv[1:]:
    print(f"=== {name}", flush=True)
    schreiben(name, importlib.import_module(f"lab.studien.{name}").rechnen())
