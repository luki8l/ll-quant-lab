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


def preis(t: str) -> dict:
    """Fester Preis oder Spanne: der Fund, der am häufigsten vorkommt. Spanne geht vor, wenn sie mindestens zweimal oder vor dem festen Preis steht."""
    sp: Counter = Counter()
    ort: dict = {}
    for m, art in SPANNE:
        for f in m.finditer(t):
            a, b = zahl(*f.group(1, 2, 3)), zahl(*f.group(4, 5, 6))
            u, o = (b, a) if art == "ho" else (a, b)
            if not (0 < u < o <= 5000 and o / u <= 3) or HANDEL.search(t[max(0, f.start() - 60):f.start() + 40]):
                continue
            sp[(u, o)] += 1
            ort.setdefault((u, o), f.start())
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
    if s and (s[1] >= 2 or e is None or ort[s[0]] < fort[e]):
        d |= {"art": "spanne", "min": s[0][0], "max": s[0][1], "n": s[1]}
    elif e is not None:
        d |= {"art": "fest", "min": e, "max": e, "n": fe[e]}
    if nav >= 3 and d["n"] < 4:
        d["art"] = ""
    return d


# --- Genannter letzter Kurs --------------------------------------------------------------------------------------------

WORT = re.compile(r"(?:clos(?:ing|ed)|last|reported)[^.$]{0,60}(?:price|sale|quot|bid|at)|(?:price|sale)[^.$]{0,40}(?:clos|last|report)|closed at", re.I)


def genannt(t: str, bis: dt.date) -> list[tuple[dt.date, float]]:
    """Paare aus Tag und Schlusskurs, der jüngste zuerst. Der Tag darf höchstens 75 Tage vor der Einreichung liegen."""
    c: Counter = Counter()
    zt = re.compile(Z)
    for f in re.finditer(TAG, t):
        d = tag(*f.groups())
        if not d or not dt.timedelta(0) <= bis - d <= dt.timedelta(75):
            continue
        vor, nach = t[max(0, f.start() - 330):f.start()], t[f.end():f.end() + 330]
        vor = re.split(r"(?<=[a-z\")])\. (?=[A-Z])", vor)[-1]
        nach = re.split(r"(?<=[a-z\")\d])\. (?=[A-Z])", nach)[0]
        satz = vor + " # " + nach
        if not WORT.search(satz) or re.search(r"net asset value|book value|record date", satz, re.I):
            continue
        n = zt.search(nach)
        v = list(zt.finditer(vor))
        if n and not re.search(TAG, nach[:n.start()]):
            c[(d, zahl(*n.groups()))] += 1
        elif v and not re.search(TAG, vor[v[-1].end():]):
            c[(d, zahl(*v[-1].groups()))] += 1
    return [k for k, _ in sorted(c.items(), key=lambda x: (x[0][0], x[1]), reverse=True)][:6]


# --- Ausgang -----------------------------------------------------------------------------------------------------------

ANGENOMMEN = re.compile(r"(?:ha[sd]|have|will|would|expects? to|intends? to|be|been|were|was|is|are|we|company)(?: \w+){0,4} (?:accept\w*|purchas\w*|acquir\w*|pay|paid|repurchas\w*)[^.]{0,120}?[\d,]{4,}[^.]{0,60}?(?:shares|units|ads)|[\d,]{4,}(?: \w+){0,6} (?:shares|units|ads)[^.$]{0,140}(?:were|was|been|be|are) (?:\w+ )?(?:accepted|purchased|acquired|repurchased)|accepted (?:for|all)[^.]{0,80}[\d,]{4,}|proration factor", re.I)
ABBRUCH = re.compile(r"(?:ha[sd]|have|was|were|is|been|hereby|decided to|elected to|determined to|announc\w+(?: \w+){0,6}|to)(?: \w+){0,3} (?:terminat\w+|withdr\w+|cancel\w*)(?: \w+){0,3} (?:the|its|this|our|such)?(?: [\w\"'-]+){0,6} ?(?:offer|tender)|(?:offer|tender)(?: \w+){0,4} (?:was|has been|were|is|is being|been) (?:\w+ )?(?:terminated|withdrawn|cancell?ed)|termination of (?:the|its|our)(?: [\w\"'-]+){0,6} offer|no shares (?:\w+ ){0,3}(?:were|was|been|be) (?:\w+ )?(?:accepted|purchased)|(?:not|n't) (?:accept|purchase|accepted|purchased) any", re.I)
WENN = re.compile(r"\b(?:may|might|could|right|if|unless|upon|until|prior to|before|after|in the event|whether|or)\b[^.]{0,110}$", re.I)
ZAHLT = [
    re.compile(rf"(?:price|consideration)(?: per (?:share|unit|ads))?(?: \([^)]{{0,60}}\))?,?(?: for the offer| in the offer| for the (?:tender )?offer)?,? (?:of|at|equal to|is|was|will be) {Z}", re.I),
    re.compile(rf"(?:at|for|of) {Z},? (?:net )?(?:in cash )?(?:per|a|for each) (?:share|unit|common|ordinary|class|ads)", re.I),
    re.compile(rf"{Z},? (?:net )?per (?:share|unit)", re.I),
]


def ausgang(t: str, p: dict) -> dict:
    """Ein Nachtrag: gezahlter Preis, Abbruch oder nichts davon."""
    for m, _ in SPANNE:
        t = m.sub(" [SPANNE] ", t)
    ja = [f.start() for f in ANGENOMMEN.finditer(t)]
    c: Counter = Counter()
    for m in ZAHLT:
        for f in m.finditer(t):
            nah = min((abs(f.start() - j) for j in ja), default=10**9)
            if nah > 700 or HANDEL.search(t[max(0, f.start() - 40):f.start() + 12]):
                continue
            x = zahl(*f.group(1, 2, 3))
            if .02 <= x <= 5000:
                c[x] += 2 if nah < 260 else 1
    ab = 0
    for f in ABBRUCH.finditer(t):
        if not WENN.search(t[max(0, f.start() - 130):f.start() + 1]) and not re.search(r"\b(?:may|right to|if)\b", f[0], re.I):
            ab += 1
    return {"zahlt": c.most_common(4), "ab": ab, "ja": len(ja)}


# --- Vorrang, Stichtag, Einbehalt, Frist -------------------------------------------------------------------------------

UNTER100 = re.compile(r"(?:fewer|less) than (?:100|one hundred)(?: \(100\))?", re.I)
STICHTAG = re.compile(rf"(?:as of|on|at)[^.;]{{0,60}}?(?:{TAG}|record date)", re.I)
ENDE = re.compile(rf"expir\w*[^.$]{{0,160}}?{TAG}", re.I)
KEINER = re.compile(r"(?:no|not|without)[^.]{0,60}(?:odd[- ]lot)[^.]{0,40}(?:priority|preference)|odd[- ]lots?[^.]{0,60}(?:not|no) [^.]{0,40}(?:priority|preference)", re.I)


def kleinvorrang(t: str) -> dict:
    """Wo steht der Vorrang, und verlangt er Besitz an einem festen Tag?"""
    stellen, stich = [], []
    for f in UNTER100.finditer(t):
        s = t[max(0, f.start() - 420):f.end() + 420]
        if not re.search(r"odd[- ]lot|priority|not (?:be )?subject to proration|before (?:pro|purchas)", s, re.I):
            continue
        stellen.append(s)
        eng = t[max(0, f.start() - 230):f.end() + 200]
        g = STICHTAG.search(eng)
        if g and not re.search(r"expir|proration", g[0], re.I):
            stich.append(g[0][:120])
    return {"stellen": len(stellen), "stich": stich[:4], "text": stellen[0] if stellen else ""}


def einbehalt(t: str) -> bool:
    return bool(re.search(r"withh[eo]ld[^.]{0,250}\b30(?:\.0)? ?(?:%|percent)|\b(?:30(?:\.0)? ?(?:%|percent)|thirty percent)[^.]{0,250}withh[eo]ld", t, re.I))


def frist(t: str, ab: dt.date) -> str:
    c = Counter(d for f in ENDE.finditer(t) if (d := tag(*f.groups())) and 0 < (d - ab).days < 120)
    return str(c.most_common(1)[0][0]) if c else ""


def lesen(a: dict) -> dict:
    """Ein Angebot samt Nachträgen auswerten."""
    d = laden(a["pfad"])
    if d is None:
        return {"da": False}
    tg = dt.date.fromisoformat(a["tag"])
    t = " ".join(x[1] for x in d["teile"])
    p = preis(t)
    aus = []
    for nt, np_ in a["nachtraege"]:
        n = laden(np_)
        aus.append([nt] + ([ausgang(" ".join(x[1] for x in n["teile"]), p)] if n else [None]))
    return {"da": True, "zeit": d["zeit"], "laenge": len(t), "odd": len(re.findall(r"odd[- ]lot", t, re.I)), "kein": len(KEINER.findall(t)), "kuerzel": kuerzel(t),
            "preis": p, "kurs": genannt(t, tg), "aus": aus, "klein": kleinvorrang(t), "einbehalt": einbehalt(t), "frist": frist(t, tg)}


# --- Ausschnitte zum Nachlesen im Protokoll ----------------------------------------------------------------------------

def fenster(t: str, m: re.Pattern, n: int, vor: int, nach: int) -> list[str]:
    r, ende = [], -1
    for f in m.finditer(t):
        if f.start() < ende:
            continue
        r.append(t[max(0, f.start() - vor):f.end() + nach])
        ende = f.end() + nach
        if len(r) == n:
            break
    return r


def zeigen(i: int, a: dict, e: dict) -> None:
    """Kurze Textstellen eines Angebots, damit die Muster nachgeprüft werden können."""
    print(f"@@{i}|{a['firma']}|{a['tag']}|{e.get('zeit')}|{json.dumps({k: v for k, v in e.items() if k != 'klein'}, default=str, ensure_ascii=False)}")
    if not e["da"]:
        return
    t = " ".join(x[1] for x in laden(a["pfad"])["teile"])
    for s in fenster(t, re.compile(r"\$[\d.]"), 2, 170, 170):
        print("P:", s)
    for s in fenster(t, re.compile(r"(?:last|closing)[^.$]{0,60}(?:price|sale)[^$]{0,160}\$|closed at \$", re.I), 2, 200, 140):
        print("K:", s)
    if not e["kuerzel"]:
        for s in fenster(t, re.compile(r"symbol|NYSE|Nasdaq", re.I), 2, 60, 100):
            print("S:", s)
    for nt, np_ in a["nachtraege"]:
        n = laden(np_)
        if not n:
            continue
        u = " ".join(x[1] for x in n["teile"])
        g = fenster(u, ANGENOMMEN, 1, 160, 330) + fenster(u, ABBRUCH, 1, 130, 200)
        for s in g or [u[1500:1900]]:
            print(f"A {nt}:", s)
    k = e["klein"]
    print("V:", k["stellen"], k["stich"], k["text"][180:660])
