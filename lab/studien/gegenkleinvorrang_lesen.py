"""Gegenrechnung Nr. 43, Teil Text: Einreichungen laden, säubern und Preis, Kürzel, Kurs und Ausgang herauslesen. Ohne Blick in den Lab-Code geschrieben."""
from __future__ import annotations

import datetime as dt
import gzip
import html
import json
import re
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import werkzeug as w

ABLAGE = w.ORT / "gegen43"
TAKT = .155  # Sekunden zwischen zwei Anfragen, also höchstens 6,5 je Sekunde
_sperre, _naechste = threading.Lock(), [0.0]

# --- Laden -------------------------------------------------------------------------------------------------------------

STUMM = re.compile(r"</?(?:b|i|u|em|strong|font|span|a|sup|sub|small|big|ix:[a-z]+)\b[^>]*>", re.I)
WEG = ("GRAPHIC", "EXCEL", "ZIP", "PDF", "XML", "EX-101", "JSON", "COVER")


def saeubern(s: str) -> str:
    """HTML zu einer langen Zeile Text mit geraden Anführungszeichen."""
    s = re.sub(r"<(script|style|head)\b.*?</\1>", " ", s, flags=re.I | re.S)
    s = re.sub(r"<[^>]{0,3000}>", " ", STUMM.sub("", s))
    s = html.unescape(html.unescape(s))
    for a, b in (("½", " 1/2"), ("¼", " 1/4"), ("¾", " 3/4"), ("⅛", " 1/8"), ("⅜", " 3/8"), ("⅝", " 5/8"), ("⅞", " 7/8"), ("\u2044", "/")):
        s = s.replace(a, b)
    s = re.sub(r"[\u201c\u201d\u201e\u2033\u0093\u0094]|''|``", '"', s)
    s = re.sub(r"[\u2018\u2019\u0091\u0092]", "'", s)
    s = re.sub(r"[\u2010-\u2015\u0096\u0097]", "-", s)
    s = re.sub(r"[\u200b\u200c\u200d\ufeff\u00ad]", "", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"(?:\bU\.?S\.?|\bUSD) ?\$ ?(?=[\d.])|\$ (?=[\d.])", "$", s)
    s = re.sub(r"\b(Inc|Corp|Co|Ltd|No|Mr|Ms|St|Jan|Feb|Mar|Apr|Aug|Sept|Sep|Oct|Nov|Dec)\.", r"\1", s)  # Punkte, die kein Satzende sind
    return re.sub(r"\b([A-Za-z])\.([A-Za-z])\.(?:([A-Za-z])\.)?", lambda f: f[1] + f[2] + (f[3] or ""), s)


def zerlegen(roh: str) -> dict:
    """Aus der ganzen Einreichung: Zeitpunkt der Annahme durch die SEC und die lesbaren Teile."""
    a = re.search(r"<ACCEPTANCE-DATETIME>\s*(\d{14})", roh)
    teile = []
    for d in re.split(r"<DOCUMENT>", roh)[1:] or [roh]:
        typ = (re.search(r"<TYPE>\s*([^\s<]+)", d) or [0, "?"])[1].upper()
        if typ.startswith(WEG):
            continue
        t = re.search(r"<TEXT>(.*?)(?:</TEXT>|$)", d, re.S)
        t = t[1] if t else d
        if re.match(r"\s*(?:<PDF>|begin \d{3} )", t):
            continue
        teile.append([typ, saeubern(t)])
    return {"zeit": a[1] if a else "", "teile": teile}


def laden(pfad: str) -> dict | None:
    p = ABLAGE / (re.sub(r"[^0-9A-Za-z]+", "_", pfad) + ".json.gz")
    if p.exists():
        return json.loads(gzip.decompress(p.read_bytes()))
    import requests

    for versuch in range(4):
        with _sperre:
            jetzt = time.monotonic()
            start = max(jetzt, _naechste[0])
            _naechste[0] = start + TAKT
        time.sleep(max(0, start - jetzt) + versuch * 8)
        try:
            r = requests.get("https://www.sec.gov/Archives/" + pfad, headers=w.sec_kopf(), timeout=120)
        except requests.RequestException:
            continue
        if r.ok:
            d = zerlegen(r.content.decode("utf-8", "replace") if b"charset=utf-8" in r.content[:20000].lower() else r.content.decode("cp1252", "replace"))
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(gzip.compress(json.dumps(d).encode(), 5))
            return d
        if r.status_code == 404:
            return None
    return None


def alle_laden(pfade: list[str]) -> set[str]:
    """Lädt in den Zwischenspeicher, gibt die Pfade zurück, die nicht kamen."""
    with ThreadPoolExecutor(6) as ex:
        return {p for p, da in zip(pfade, ex.map(lambda q: laden(q) is not None, pfade)) if not da}


# --- Zahlen und Tage ---------------------------------------------------------------------------------------------------

Z = r"\$(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)(?:(?: |-| and )(\d{1,2})/(\d{1,2})(?!\d))?(?! ?(?:million|billion|,000))"
MON = "January|February|March|April|May|June|July|August|September|October|November|December"
TAG = rf"({MON})\.? (\d{{1,2}}) ?,? ?(\d{{4}})"
MONATE = {m.lower(): i + 1 for i, m in enumerate(MON.split("|"))}


def zahl(a: str, b: str | None = None, c: str | None = None) -> float:
    x = float(a.replace(",", ""))
    if b and c and 0 < int(b) < int(c) and int(c) in (2, 4, 8, 16, 32, 64):
        x += int(b) / int(c)
    return round(x, 4)


def tag(m: str, d: str, j: str) -> dt.date | None:
    try:
        return dt.date(int(j), MONATE[m.lower()], int(d))
    except ValueError:
        return None


# --- Kürzel ------------------------------------------------------------------------------------------------------------

KNAME = r"([A-Z]{1,5}(?:[./ -](?:[A-Z]|PR[A-Z]?|WS|UN?))?)"
KUERZEL = [
    re.compile(rf"(?:[Ss]ymbols?|SYMBOLS?)(?: is| of| are|:|,)? ?[\"'(]{{0,3}}(?:NYSE|NASDAQ|Nasdaq|AMEX)?:? ?{KNAME}(?=[\"'.,;) ])"),
    re.compile(rf"(?:NYSE|N\.Y\.S\.E\.|NASDAQ|Nasdaq|NasdaqGS|NasdaqGM|AMEX|Amex|NYSE American|NYSE MKT|NYSE Amex|NYSE Arca|Exchange|Market)(?: ?(?:GS|GM|CM|NM|SC))?: ?[\"']?{KNAME}(?=[\"').,; ])"),
]
KEIN = {"THE", "AND", "OF", "A", "NYSE", "AMEX", "NASD", "INC", "CORP", "ON", "IN", "FOR", "OR", "TO", "OUR", "IS", "NEW", "CUSIP", "NONE", "SHARE", "PER", "WE", "ITS", "HIGH", "LOW", "SEC", "OTC", "U"}


def kuerzel(t: str) -> list[str]:
    """Kürzel nach Häufigkeit, höchstens vier."""
    c: Counter = Counter()
    for m in KUERZEL:
        for f in m.finditer(t):
            k = re.sub(r"[/ -]", ".", f[1]).strip(".")
            if k.split(".")[0] not in KEIN or (len(k) == 1 and f[0].count('"')):
                c[k] += 1
    return [k for k, _ in c.most_common(4)]


# --- Preis des Angebots ------------------------------------------------------------------------------------------------

_X = r"(?: ?\([^)]{0,80}\))?(?: ?,)?(?: net)?(?: per| a| for each)?(?: ordinary| common| class [ab])?(?: share)?(?: ?,)?(?: ?\([^)]{0,80}\))?"
SPANNE = [
    (re.compile(rf"(?:not|no|neither)(?: be)? (?:greater|more|higher) than {Z}{_X}.{{0,60}}?(?:nor|or|and|but)?(?: not| no)?(?: be)? ?(?:less|lower) than {Z}", re.I), "ho"),
    (re.compile(rf"(?:not|nor)(?: be)? in excess of {Z}{_X}.{{0,60}}?(?:nor|or|and|but)?(?: not| no)?(?: be)? ?(?:less|lower) than {Z}", re.I), "ho"),
    (re.compile(rf"(?:not|no|neither)(?: be)? (?:less|lower) than {Z}{_X}.{{0,60}}?(?:nor|or|and|but)?(?: not| no)?(?: be)? ?(?:(?:greater|more|higher) than|in excess of) {Z}", re.I), "uh"),
    (re.compile(rf"(?:price|prices|range|tender|purchase)[^$]{{0,90}}?(?:between|from|range of|ranging from|within the range of) {Z}{_X} ?(?:and|to|through|-|up to)(?: and including)? ?{Z}", re.I), "uh"),
    (re.compile(rf"minimum (?:purchase |offer |tender )?price (?:of|is) {Z}.{{0,80}}?maximum (?:purchase |offer |tender )?price (?:of|is) {Z}", re.I), "uh"),
    (re.compile(rf"maximum (?:purchase |offer |tender )?price (?:of|is) {Z}.{{0,80}}?minimum (?:purchase |offer |tender )?price (?:of|is) {Z}", re.I), "ho"),
]
FEST = [
    re.compile(rf"(?:price|consideration)(?: per (?:share|unit|ads))?(?: to be paid)?(?: \([^)]{{0,60}}\))?,? (?:of|equal to|is|will be|at) {Z}(?! ?(?:to|and|-) \$)", re.I),
    re.compile(rf"(?:at|for) {Z},? (?:net )?(?:in cash )?(?:per|a|for each) (?:share|unit|common|ordinary|ads|depositary)", re.I),
    re.compile(rf"{Z},? net (?:per share|to (?:the|you))", re.I),
    re.compile(rf"{Z} (?:in cash )?per (?:share|unit)(?: in cash)?,? (?:net )?(?:to the seller|in cash|net|without interest|less any)", re.I),
]
HANDEL = re.compile(r"trad(?:ed|ing) (?:price|between|range|at)|52[- ]week|high and low|closing price|sale price|sales price|book value|par value|exercise price|market price|premium|conversion price|dividend|option", re.I)
NAV = re.compile(r"(?:%|percent) of (?:the |its |such )?(?:\w+ ){0,4}(?:net asset value|NAV)|(?:price|prices)[^.$]{0,80}equal to (?:the |its |\d+ ?%? ?of )?(?:\w+ ){0,5}(?:net asset value|NAV)", re.I)


KANADA = re.compile(r"(?:all|unless|references?|amounts?)[^.]{0,140}(?:dollars?|currency|\$|amounts?)[^.]{0,120}(?:are|is|in|to|mean) (?:expressed in |stated in |in |to |the )*Canadian[^.]{0,60}", re.I)
TAUSCH = re.compile(r"the \"Exchange Offer")


def kanada(t: str, x: float) -> bool:
    """Steht der Preis in kanadischen Dollar im Text? Sätze, die beide Währungen erklären, zählen nicht."""
    z = re.escape(f"{x:.2f}")
    return bool(re.search(rf"(?:\bC|Cdn|CDN|CA|CAD) ?\$ ?{z}|{z} Canadian", t)) or any(not re.search(r"United States|\bUS\b|C\$|Cdn", f[0], re.I) for f in KANADA.finditer(t))


def preis(t: str) -> dict:
    """Fester Preis oder Spanne: der Fund, der am häufigsten vorkommt. Die Spanne geht vor, wenn sie mindestens halb so oft vorkommt wie der häufigste feste Preis."""
    sp: Counter = Counter()
    for m, art in SPANNE:
        for f in m.finditer(t):
            a, b = zahl(*f.group(1, 2, 3)), zahl(*f.group(4, 5, 6))
            u, o = (b, a) if art == "ho" else (a, b)
            if not (0 < u < o <= 5000 and o / u <= 3) or HANDEL.search(t[max(0, f.start() - 60):f.start() + 40]):
                continue
            sp[(u, o)] += 1
    fe: Counter = Counter()
    fort: dict = {}
    for m in FEST:
        for f in m.finditer(t):
            x = zahl(*f.group(1, 2, 3))
            if not .02 <= x <= 5000 or HANDEL.search(t[max(0, f.start() - 50):f.end()]):
                continue
            fe[x] += 1
            fort.setdefault(x, f.start())
    s = sp.most_common(1)[0] if sp else None
    e = max(fe, key=lambda x: (fe[x], -fort[x])) if fe else None
    nav = len(NAV.findall(t))
    d = {"art": "", "min": None, "max": None, "nav": nav, "n": 0, "spannen": sp.most_common(3), "feste": fe.most_common(3)}
    auktion = len(re.findall(r"dutch[- ]auction", t, re.I)) >= 3
    zwei = sorted(x for x in fe if e and x != e and fe[x] >= .4 * fe[e] and .6 < x / e < 1.7)
    if not s and auktion and zwei:  # Auktion, deren Spanne kein Muster trifft: die beiden häufigsten Preise
        s = ((min(e, zwei[0]), max(e, zwei[-1])), fe[e])
    if s and (e is None or 2 * s[1] >= fe[e] or (auktion and s[1] >= 3 and e in s[0])):
        d |= {"art": "spanne", "min": s[0][0], "max": s[0][1], "n": s[1]}
    elif e is not None:
        d |= {"art": "fest", "min": e, "max": e, "n": fe[e]}
    if d["n"] < 3 or (nav >= 3 and d["n"] < 4):  # zu selten genannt, um der Angebotspreis zu sein, oder Preis nach Inventarwert
        d["art"] = ""
    return d


# --- Genannter letzter Kurs --------------------------------------------------------------------------------------------

WORT = re.compile(r"(?:clos(?:ing|ed)|last|most recent|reported)[^.$]{0,70}(?:price|sale|quot|bid|trade)|(?:price|sale)[^.$]{0,40}(?:clos|last|report)|closed at|closing", re.I)
FREMD = re.compile(r"par value.{0,12}$|(?:net asset value|NAV|book value|dividends?|distribution|premium|high|low|offer price|purchase price|tender price)[^$]{0,45}$", re.I)


def genannt(t: str, bis: dt.date) -> list[tuple[dt.date, float]]:
    """Paare aus Tag und Schlusskurs, der jüngste Tag zuerst, dann der häufigste Kurs. Der Tag liegt höchstens 75 Tage vor der Einreichung."""
    c: Counter = Counter()
    for f in re.finditer(TAG, t):
        d = tag(*f.groups())
        if not d or not dt.timedelta(0) <= bis - d <= dt.timedelta(75):
            continue
        vor = re.split(r"(?<=[a-z\")\d])\. (?=[A-Z])", t[max(0, f.start() - 330):f.start()])[-1]
        nach = re.split(r"(?<=[a-z\")\d])\. (?=[A-Z])", t[f.end():f.end() + 330])[0]
        if not WORT.search(vor + " # " + nach):
            continue
        for seite, gewicht in ((nach, 2), (vor, 1)):
            for n in re.finditer(Z, seite):
                x = zahl(*n.groups())
                zwischen = seite[:n.start()] if seite is nach else seite[n.end():]
                if x > .05 and not re.search(TAG, zwischen) and not FREMD.search(seite[max(0, n.start() - 70):n.start()]):
                    c[(d, x)] += gewicht
    return [k for k, _ in sorted(c.items(), key=lambda x: (x[0][0], x[1]), reverse=True)][:8]


# --- Ausgang -----------------------------------------------------------------------------------------------------------

_N = r"(?:a total of |an aggregate of |approximately |all of the |all |the |exactly |about )*(?:[\d,]{4,}|\d+(?:\.\d+)? million)"
_VOLL = r"(?:properly |validly |duly |so |of the |were |and |not |withdrawn |tendered |outstanding |ordinary |common |class |[abAB] |of |its |our )*"
ERGEBNIS = [
    re.compile(rf"(?:ha[sd]|have|we|company|corporation|fund|and|it|inc|corp) (?:also |now )?(?:accepted|purchased|acquired|repurchased)(?: for (?:purchase|payment|cash|exchange))?,? {_N}", re.I),
    re.compile(rf"accept(?:ed|ance|ing)? for (?:purchase|payment)(?: and (?:purchased|paid for|payment))?(?: of| at [^.]{{0,60}}?)?,? {_N}", re.I),
    re.compile(rf"(?:will|expects?(?: that it will)?(?: to)?|expected to|intends? to|anticipates?(?: that it will)?(?: to)?|would) (?:be )?(?:purchase|accept|acquire|repurchase|buy|purchasing)(?: for (?:purchase|payment|cash|exchange))?,? {_N}", re.I),
    re.compile(rf"{_N} (?:\w+ ){{0,6}}?(?:shares|units|ads|ads's)[^.$]{{0,120}}?(?:were|have been|had been|was) (?:\w+ )?(?:tendered|accepted|purchased|acquired|deposited)", re.I),
    re.compile(r"(?:pro-?ration|pro-?rata)(?: \w+){0,3} (?:factor|percentage|basis)[^.]{0,80}?\d{1,3}(?:\.\d+)? ?(?:%|percent)", re.I),
    re.compile(r"(?:announc\w+|report\w*)[^.]{0,60} (?:preliminary |final )+results", re.I),
]
ABBRUCH = [
    re.compile(r"(?:ha[sd]|have|hereby|decided to|elected to|determined to|determination to|decision to|announc\w+(?: today)?(?: that)?(?: it)?(?: is| has| was)?|is|was|and|voted to|company|corporation)(?: \w+){0,2} (?:terminat(?:e|ed|ing)|withdr(?:aw|ew|awn|awing)|cancel(?:l?ed|l?ing)?) (?:the|its|this|our|such)(?: [\w\"'$.,()-]+){0,7}? (?:offer|tender)\b", re.I),
    re.compile(r"(?:offer|tender)(?: \w+){0,4} (?:was|has been|had been|is being|is|were) (?:hereby )?(?:terminated|withdrawn|cancell?ed)", re.I),
    re.compile(r"announc\w+ (?:the )?(?:termination|withdrawal|cancellation) of (?:the|its|our)(?: [\w\"'$.,-]+){0,8}? offer", re.I),
    re.compile(r"(?:no|none of the) (?:\w+ ){0,3}shares (?:\w+ ){0,5}(?:were|have been|will be) (?:\w+ )?(?:accepted|purchased)|(?:will|did|has|have) not (?:accept(?:ed)?|purchased?|be purchasing)(?: for (?:payment|purchase))? any", re.I),
]
WENN = re.compile(r"\b(?:may|might|could|right|if|unless|upon|until|prior to|before|in the event|whether|either|not|considering|would)\b[^.]{0,110}$", re.I)
ZAHLT = [
    (re.compile(rf"(?:price|consideration)(?: per (?:share|unit|ads))?(?: \([^)]{{0,60}}\))?,?(?: for (?:the|this) (?:tender )?offer| in the offer| for the shares)?,? (?:of|at|equal to|is|was|will be|to be) {Z}", re.I), 3),
    (re.compile(rf"(?:at|for|of) {Z},? (?:net )?(?:in cash )?(?:per|a|for each) (?:share|unit|common|ordinary|class|ads)", re.I), 2),
    (re.compile(rf"{Z},? (?:net )?per (?:share|unit)", re.I), 1),
]
GEBUEHR = re.compile(r"calculation of (?:the )?(?:registration |filing )*fee.{0,3500}?(?:check (?:the|this)? ?(?:box|appropriate)|$)", re.I)
GEBUEHR2 = re.compile(r"[^.]{0,250}(?:amount of (?:the )?filing fee|purposes? of (?:calculating|determining|computing)|assum(?:es|ing) (?:the|that|a) purchase|based up?on the purchase of|rule 0-?11).{0,250}", re.I)


def ausgang(t: str, p: dict) -> dict:
    """Ein Nachtrag: gezahlter Preis, Abbruch oder nichts davon. Gebührentabelle und wiederholte Preisspanne zählen nicht."""
    t = GEBUEHR2.sub(" ", GEBUEHR.sub(" ", t))
    for m, _ in SPANNE:
        t = m.sub(" [SPANNE] ", t)
    ja = []
    for i, m in enumerate(ERGEBNIS):
        for f in m.finditer(t):
            um = t[max(0, f.start() - 300):f.end() + 300]
            if (i in (2, 3) and not re.search(r"tender|offer|expir", um, re.I)) or (i == 3 and re.search(r"scheduled to expire|\bextend|has been advised|to date", um, re.I)):
                continue
            if not re.search(r"\bup to\b|\bmay\b|\bif\b|\bextend|\bextension|as of \d+:\d\d|\bwould have\b|\bright to\b|authori[sz]ed|outstanding as of", t[max(0, f.start() - 60):f.end()], re.I):
                ja.append((f.start(), f.end()))
    c: Counter = Counter()
    for m, g in ZAHLT:
        for f in m.finditer(t):
            nah = min((max(a - f.end(), f.start() - b, 0) for a, b in ja), default=10**9)
            if nah > 1000 or HANDEL.search(t[max(0, f.start() - 40):f.start() + 12]) or re.search(r"maximum|minimum|up to|exercise", t[max(0, f.start() - 30):f.start() + 10], re.I):
                continue
            x = zahl(*f.group(1, 2, 3))
            if .02 <= x <= 5000:
                c[x] += g * (6 if nah < 160 else 2 if nah < 600 else 1)
    ab = [f.start() for m in ABBRUCH for f in m.finditer(t) if not WENN.search(t[max(0, f.start() - 110):f.start() + 1]) and not re.search(r"\b(?:may|right to|if|withdrawal rights?)\b", f[0], re.I)]
    stelle = (ja[0][0] if ja else ab[0] if ab else None)
    q = re.search(r"(?:pro-?ration|pro-?rata)(?: \w+){0,3} (?:factor|percentage|basis)[^.]{0,80}?(\d{1,3}(?:\.\d+)?) ?(?:%|percent)", t, re.I)
    return {"zahlt": c.most_common(4), "ab": len(ab), "ja": len(ja), "quote": float(q[1]) if q else None, "text": t[max(0, stelle - 220):stelle + 480] if stelle is not None else "",
            "abtext": t[max(0, ab[0] - 150):ab[0] + 250] if ab else ""}


# --- Vorrang, Stichtag, Einbehalt, Frist -------------------------------------------------------------------------------

UNTER100 = re.compile(r"(?:fewer|less) than (?:100|one hundred)(?: \(100\))?", re.I)
ENDE = re.compile(rf"expir\w*[^.$]{{0,160}}?{TAG}", re.I)
DAFUER = re.compile(r"odd[- ]lots?[^.]{0,220}(?:first|priority|preference|before|without|not (?:be )?subject to|prior to)|(?:first|priority|without proration|not (?:be )?subject to)[^.]{0,260}(?:odd[- ]lot|(?:fewer|less) than (?:100|one hundred))", re.I)
OHNE = re.compile(r"without (?:any )?(?:priority|preference)[^.]{0,80}odd[- ]lot|odd[- ]lots?\"? (?:holders |shares )?will not (?:be given|receive|have) (?:any )?(?:priority|preference)", re.I)
SATZ = re.compile(r"(?<=[a-z\")\d])\.\"? (?=[A-Z(\"])|(?<=[?!;]) ")


def kleinvorrang(t: str, kauf: dt.date) -> dict:
    """Sätze mit „weniger als 100 Aktien“: Verlangt einer Besitz an einem Tag, der vor dem Kauf liegt?"""
    saetze, tage, rec = [], Counter(), 0
    for f in UNTER100.finditer(t):
        vor = SATZ.split(t[max(0, f.start() - 600):f.start()])[-1]
        nach = SATZ.split(t[f.end():f.end() + 500])[0]
        s = vor + t[f.start():f.end()] + nach
        if not re.search(r"\b(?:own\w*|h[eo]ld\w*|holder|beneficial\w*)\b", s, re.I):
            continue
        if re.search(r"(?:holders|owners) of record,? (?:and|of (?:fewer|less))|\d (?:share|stock)?holders|approximately [\d,]+", s, re.I) and not re.search(r"tender|certif|undersigned", s, re.I):
            continue
        saetze.append(s)
        for g in re.finditer(rf"(?:as of|on|at|since)(?: the)?(?: \w+){{0,5}},? {TAG}", s, re.I):
            d = tag(*g.groups()[-3:])
            if d and d <= kauf and (kauf - d).days < 200 and not re.search(r"dated|announc|filed", g[0], re.I):
                tage[str(d)] += 1
        rec += bool(re.search(r"record date", s, re.I))
    return {"saetze": len(saetze), "stich": tage.most_common(2), "record": rec, "dafuer": len(DAFUER.findall(t)), "ohne": len(OHNE.findall(t)), "text": max(saetze, key=lambda s: (bool(re.search(TAG, s)), len(s)))[:900] if saetze else ""}


def einbehalt(t: str) -> bool:
    return bool(re.search(r"withh[eo]ld[^.]{0,250}\b30(?:\.0)? ?(?:%|percent)|\b(?:30(?:\.0)? ?(?:%|percent)|thirty percent)[^.]{0,250}withh[eo]ld", t, re.I))


def frist(t: str, ab: dt.date) -> str:
    c = Counter(d for f in ENDE.finditer(t) if (d := tag(*f.groups())) and 0 < (d - ab).days < 120)
    return str(c.most_common(1)[0][0]) if c else ""


def stellen(t: str, p: dict) -> dict:
    """Kurze Belege zum Nachlesen im Protokoll."""
    def um(m: str, vor: int, nach: int, n: int) -> list[str]:
        r, ende = [], -1
        for f in re.finditer(m, t, re.I):
            if f.start() > ende and len(r) < n:
                r.append(t[max(0, f.start() - vor):f.end() + nach])
                ende = f.end() + nach
        return r
    z = re.escape(f"{p['min']:.2f}") if p["min"] else "xxxx"
    return {"klein": um(r"(?:fewer|less) than (?:100|one hundred)", 260, 160, 4), "odd": um(r"odd[- ]lot", 120, 160, 3), "preis": um(z, 130, 90, 2), "kanada": um(r"Canadian (?:dollars|currency)|\bC\$", 80, 80, 2)}


def lesen(a: dict) -> dict:
    """Ein Angebot samt Nachträgen auswerten. Nachträge früher als 18 Tage nach dem Start können noch kein Ergebnis melden (Mindestfrist 20 Handelstage), außer einem Abbruch."""
    d = laden(a["pfad"])
    if d is None:
        return {"da": False}
    tg = dt.date.fromisoformat(a["tag"])
    t = " ".join(x[1] for x in d["teile"])
    p = preis(t)
    aus = []
    for nt, np_ in a["nachtraege"]:
        n = laden(np_)
        aus.append([nt, ausgang(" ".join(x[1] for x in n["teile"]), p) if n else None])
    titel = re.search(r"(.{0,260})\(? ?titles? of (?:each )?class", t[:20000], re.I)
    return {"da": True, "zeit": d["zeit"], "laenge": len(t), "odd": len(re.findall(r"odd[- ]lot", t, re.I)), "kuerzel": kuerzel(t), "preis": p, "kurs": genannt(t, tg), "aus": aus,
            "klein": kleinvorrang(t, tg + dt.timedelta(1)), "einbehalt": einbehalt(t), "frist": frist(t, tg), "titel": titel[1][-200:] if titel else "",
            "kanada": bool(p["min"] and kanada(t, p["min"])), "tausch": len(TAUSCH.findall(t)), "stellen": stellen(t, p)}


def ergebnis(e: dict, a: dict) -> dict:
    """Vom letzten Nachtrag rückwärts: der erste mit Ergebnis oder Abbruch entscheidet."""
    p, tg = e["preis"], dt.date.fromisoformat(a["tag"])
    for nt, x in reversed(e["aus"]):
        if not x:
            continue
        spaet = (dt.date.fromisoformat(nt) - tg).days >= 18
        spaet = spaet and nt >= (e["frist"] or nt)[:10]
        if x["ja"] and spaet and x["zahlt"]:
            return {"was": "gezahlt", "preis": x["zahlt"][0][0], "am": nt, "quote": x["quote"], "text": x["text"], "auch_ab": x["ab"]}
        if x["ab"]:
            return {"was": "abbruch", "preis": None, "am": nt, "quote": None, "text": x["abtext"]}
        if x["ja"] and spaet and p["art"] == "fest":
            return {"was": "gezahlt", "preis": p["min"], "am": nt, "quote": x["quote"], "text": x["text"], "auch_ab": 0, "ohne_preis": True}
    return {"was": "unklar", "preis": None, "am": "", "quote": None, "text": " // ".join(f"{nt}: {x['text'][:350] if x else '-'}" for nt, x in e["aus"])}
