"""Vorprüfung zu Studie 14, ohne Kurse: Wann steht eine S&P-600-Liste auf Wikipedia? Wird vor der Rechnung gelöscht."""
import re

from . import zone as s


def rechnen() -> dict:
    gross = set(s.liste("gross")[0])
    r = s.wiki(s.LISTEN["klein"], "wiki_klein_nach.json", rvstart=s.STICHTAG + "T00:00:00Z", rvdir="newer", rvlimit="20")
    mittel = next(set(s.mitglieder(x["slots"]["main"]["content"])) for x in r if x["revid"] == 856739040)
    aus, ab = [], "2018-08-29T01:00:00Z"
    for k in range(3):
        r = s.wiki(s.LISTEN["klein"], f"probe_klein_{k}.json", rvstart=ab, rvdir="newer", rvlimit="50")
        for x in r:
            t = x["slots"]["main"].get("content", "")
            m = set(s.mitglieder(t))
            aus.append(f"{x['revid']} {x['timestamp']} {len(t)} alle {len(m)} in400 {len(m & mittel)} rest {len(m - mittel)} in500 {len(m & gross)} zeilen {len(re.findall(chr(10) + r'[ ]*[|]-', t))} {re.sub(r'[^A-Za-z0-9& .]', '', t[:110])}")
        ab = r[-1]["timestamp"]
    vier = s.wiki("List of S&P 400 companies", "probe_400.json", rvstart=s.STICHTAG + "T00:00:00Z", rvdir="older", rvlimit="1")
    if vier:
        v = set(s.mitglieder(vier[0]["slots"]["main"]["content"]))
        aus.append(f"S&P 400: {vier[0]['revid']} {vier[0]['timestamp']} {len(v)} gemeinsam mit 1000er-Seite {len(v & mittel)} {sorted(v ^ mittel)}")
    return {"staende": aus}
