"""Vorprüfung zu Studie 14, ohne Kurse: Aufbau der S&P-600-Liste auf Wikipedia. Wird vor der Rechnung gelöscht."""
import re

from . import zone as s


def rechnen() -> dict:
    gross = s.liste("gross")[0]
    aus = []
    for r in s.wiki(s.LISTEN["klein"], "wiki_klein_nach.json", rvstart=s.STICHTAG + "T00:00:00Z", rvdir="newer", rvlimit="20"):
        t = r["slots"]["main"].get("content", "")
        m = s.mitglieder(t)
        aus.append((r["revid"], r["timestamp"], len(t), [len(x) for x in t.split("{|")[1:]], len(m), len(set(m) & set(gross)), len(re.findall(r"\n\s*\|-", t))))
        if r["revid"] in (856739040, 857018252):
            i = t.rfind("{|") if len(t.split("{|")) < 4 else t.find("{|", t.find("{|") + 5)
            print(r["revid"], repr(t[:900]), "\n", repr(t[i:i + 2500]), "\n", repr(t[-1200:]))
    return {"staende": aus}
