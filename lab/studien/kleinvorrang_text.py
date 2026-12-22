"""Nr. 43: Liest aus den Texten der Rückkaufangebote Preis, Kürzel, genannten Börsenkurs und Ausgang. Feste Suchmuster, siehe REGELN.md, Nr. 43."""
from __future__ import annotations

import re
from collections import Counter

import pandas as pd

Z = r"(?:U\.?S\.? ?)?\$ ?(\d{1,4}(?:,\d{3})*(?:\.\d{1,4})?)"
MONAT = r"(January|February|March|April|May|June|July|August|September|October|November|December)"
DATUM = MONAT + r" ?(\d{1,2}) ?, ?(20\d\d)"
HOCH, TIEF = r"(?:greater|more|higher|in excess) (?:than|of)", r"(?:less|lower) than"
SPANNEN = [
    (re.compile(rf"(?:not|no) {HOCH} {Z}[^$]{{0,60}}?{TIEF} {Z}", re.I), (2, 1)), (re.compile(rf"(?:not|no) {TIEF} {Z}[^$]{{0,60}}?{HOCH} {Z}", re.I), (1, 2)),
    (re.compile(rf"(?:between|range (?:of|from)|prices? from) {Z}(?: per share| net)?,? (?:and|to|through) {Z}", re.I), (1, 2)),
]
FEST = re.compile(rf"(?:at|for) (?:a |an |the )?(?:net |per share |purchase |cash |fixed |offer |single )*(?:price|amount) (?:equal to |of ){Z}(?: net| in cash)*,? ?(?:per|a|for each|net|in cash|,)", re.I)
SYMBOL = re.compile(r"symbols?[,:]? {0,2}[\"'(“ ]{0,4}([A-Z]{1,5}(?:[.-][A-Z])?)\b(?=[\"'”). ,;])")
KURSWORT = re.compile(r"clos|last (?:reported )?(?:sale|trad)|sales? price|market price|reported", re.I)
KEIN = re.compile(r"greater than|less than|more than|higher than|lower than|maximum|minimum|filing fee|valuation|exercise|closing|average|market price|par value|between|range|book value|dividend|last reported", re.I)
ERGEBNIS = re.compile(r"accepted for (?:purchase|payment)|(?:has|have) accepted|(?:final|preliminary) results|expects? to (?:accept|purchase|acquire)|will (?:accept|purchase|acquire)|(?:has|have|had) (?:re)?purchased|were (?:validly|properly|duly) tendered|(?:tender )?offer (?:has )?expired|completion of (?:the|its)|completed (?:the|its)|(?:re)?purchased (?:a total of|approximately|an aggregate)", re.I)
ANNAHME = re.compile(r"accepted for (?:purchase|payment)|(?:has|have) accepted|expects? to (?:accept|purchase|acquire)|(?:has|have|had) (?:re)?purchased|(?:re)?purchased (?:a total of|approximately|an aggregate)|will (?:purchase|acquire) (?:all|approximately|a total)|final results|preliminary results", re.I)
ABBRUCH = re.compile(r"(?:has|have) (?:been )?(?:terminated|withdrawn|cancell?ed) (?:the|its|our|this)?|(?:tender )?offer (?:was|has been|is hereby|is being|had been) (?:terminated|withdrawn|cancell?ed)|termination of (?:the|its|our) (?:tender )?offer|(?:announc\w+|elected|decided|determined)[^.]{0,60}(?:to )?(?:terminat|withdraw|cancel)\w* (?:the|its|our) (?:tender )?offer", re.I)
QUOTE = re.compile(r"(?:proration|pro ?-?rat\w*)(?: factor| percentage| basis)?[^.%]{0,170}?(\d{1,3}(?:\.\d+)?) ?(?:%|percent)|(\d{1,3}(?:\.\d+)?) ?(?:%|percent) of (?:the|such|all)[^.]{0,80}tendered", re.I)
ZAHLUNG = re.compile(rf"(?:price of|at|for) {Z}(?: net)?(?: in cash)?(?: per|,| net| a share)", re.I)


def zahl(s: str) -> float:
    return float(s.replace(",", ""))


def preis(t: str) -> tuple[float, float] | None:
    """Mindest- und Höchstpreis. Beim festen Preis sind beide gleich. Nur die ersten 60.000 Zeichen, dort steht das Deckblatt."""
    k = t[:60000]
    funde = []
    for muster, (u, o) in SPANNEN:
        for m in muster.finditer(k):
            a, b = zahl(m.group(u)), zahl(m.group(o))
            if 0 < a <= b <= 4 * a and b < 5000:
                funde.append((m.start(), a, b))
    f = [(m.start(), zahl(m.group(1))) for m in FEST.finditer(k) if zahl(m.group(1)) >= .05]
    if funde:
        funde.sort()
        n = Counter((a, b) for _, a, b in funde).most_common(1)[0]
        if not f or n[1] >= 2 or funde[0][0] < f[0][0]:
            return n[0]
    if f:
        p = Counter(x for _, x in f).most_common(1)[0][0]
        return p, p
    return None


def symbol(t: str) -> str | None:
    f = [m.group(1) for m in SYMBOL.finditer(t) if m.group(1) not in {"THE", "AND", "FOR", "ON", "OF", "IS", "A", "NYSE", "I"} or m.group(0).count('"')]
    return Counter(f).most_common(1)[0][0] if f else None


def tag(m: re.Match, i: int = 1) -> pd.Timestamp | None:
    try:
        return pd.Timestamp(f"{m.group(i)} {m.group(i + 1)}, {m.group(i + 2)}")
    except ValueError:
        return None


def kurs(t: str, eingereicht: pd.Timestamp) -> tuple[pd.Timestamp, float] | None:
    """Der im Dokument genannte letzte Börsenkurs mit Datum: ein Tag, dann höchstens 340 Zeichen ohne Dollarzeichen, dann der Preis."""
    f, k = [], t[:400000]
    for m in re.finditer(Z, k):
        davor = k[max(0, m.start() - 340): m.start()].rsplit("$", 1)[-1]
        tage = list(re.finditer(DATUM, davor))  # der letzte genannte Tag vor dem Preis
        if not tage:
            continue
        d, zwischen = tag(tage[-1]), davor[tage[-1].end():]
        if d is None or not (eingereicht - pd.Timedelta(days=75) <= d <= eingereicht):
            continue
        if KURSWORT.search(zwischen) and not re.search(r"high|dividend|average", zwischen, re.I):
            f.append((d, zahl(m.group(1))))
    if not f:
        return None
    n = Counter(f).most_common()
    bester = n[0][1]
    return max(x for x, c in n if c == bester)


def ausgang(texte: list[tuple[str, str]], unten: float, oben: float) -> dict:
    """Aus den Nachträgen, der letzte zuerst: gezahlter Preis oder Abbruch. Dazu die Kürzungsquote, wenn sie im Text steht."""
    aus: dict = {"art": "unklar", "bezahlt": None, "quote": None, "am": texte[-1][0] if texte else None}
    for datum, t in reversed(texte):
        if not t or len(t) > 400000:
            continue
        funde, drunter = [], []
        for m in ZAHLUNG.finditer(t):
            p = zahl(m.group(1))
            davor = t[max(0, m.start() - 70): m.start() + 12]
            umfeld = t[max(0, m.start() - 420): m.end() + 260]
            if unten * .999 <= p <= oben * 1.5 and not KEIN.search(davor) and ERGEBNIS.search(umfeld):
                funde.append(p)
            elif unten * .5 <= p < unten * .999 and not KEIN.search(davor) and ANNAHME.search(t[max(0, m.start() - 260): m.end() + 60]):
                drunter.append(p)
        q = [float(m.group(1) or m.group(2)) for m in QUOTE.finditer(t)]
        q = [x for x in q if 0 < x <= 100]
        if q and aus["quote"] is None:
            aus["quote"] = q[-1]
        if funde and ANNAHME.search(t):
            aus.update(art="bezahlt", bezahlt=Counter(funde).most_common(1)[0][0])
            return aus
        if drunter and ANNAHME.search(t):  # Angebot nachträglich gesenkt, zählt nach der Regel nicht, wird aber gemeldet
            aus.update(art="darunter", bezahlt=Counter(drunter).most_common(1)[0][0])
            return aus
        if ABBRUCH.search(t) and not ANNAHME.search(t):
            aus.update(art="abbruch")
            return aus
    return aus


STEUER = re.compile(r"withh(?:o|e)ld.{0,320}?(?:30 ?%|thirty percent)|30 ?%.{0,240}?withh(?:o|e)ld", re.I)
WENIGER = r"(?:(?:fewer|less) than (?:one hundred|100)|99 (?:shares )?or (?:fewer|less))"
VORRANG = re.compile(WENIGER, re.I)
OHNE = re.compile(rf"(?:tenders? (?:of|for) |own(?:s|ed|ing)? ){WENIGER}[^.]{{0,90}}(?:will|shall) (?:be rejected|not be accepted)|without priority,? including \"?odd lot|no special provision for odd lots|subject to proration unless you own only one", re.I)  # nennt Kleine, gibt ihnen aber keinen Vorrang
STICHTAGE = [re.compile(x.format(D=DATUM, W=WENIGER), re.I) for x in (
    r"own(?:s|ed|ing)?\b[^.]{{0,120}}?\b(?:as of|on|since|prior to|before)\b[^.]{{0,60}}?{D}[^.]{{0,220}}?{W}", r"\b(?:as of|on)\b[^.]{{0,40}}?{D},? [^.]{{0,60}}?\bown(?:s|ed)?\b[^.]{{0,160}}?{W}",
    r"\bown(?:s|ed|ing)?\b[^.]{{0,120}}?{W}[^.]{{0,80}}?\b(?:as of|on)\b[^.]{{0,60}}?{D}")]


def stichtag(t: str, eingereicht: pd.Timestamp) -> pd.Timestamp | None:
    """Der früheste Tag, an dem man die unter 100 Aktien schon besitzen musste. Nur Tage rund um die Einreichung, sonst ist es der Ablauf."""
    f = [tag(m) for s in STICHTAGE for m in s.finditer(t)]
    f = [d for d in f if d is not None and eingereicht - pd.Timedelta(days=120) <= d <= eingereicht + pd.Timedelta(days=5)]
    return min(f) if f else None


def lesen(haupt: str, nachtraege: list[tuple[str, str]], eingereicht: str) -> dict:
    p = preis(haupt)
    a = ausgang(nachtraege, *p) if p else {"art": "unklar", "bezahlt": None, "quote": None, "am": nachtraege[-1][0] if nachtraege else None}
    k, st = kurs(haupt, pd.Timestamp(eingereicht)), stichtag(haupt, pd.Timestamp(eingereicht))
    return {"unten": p[0] if p else None, "oben": p[1] if p else None, "symbol": symbol(haupt), "kurs_tag": str(k[0].date()) if k else None, "kurs": k[1] if k else None,
            "steuer30": bool(STEUER.search(haupt)), "vorrang": bool(VORRANG.search(haupt)) and not OHNE.search(haupt),
            "stichtag": str(st.date()) if st is not None else None, **a}
