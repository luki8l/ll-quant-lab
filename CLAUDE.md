# Arbeitsanleitung für neue Chats

Das Projekt wächst wie ein Blog: Lukas bringt ein Paper oder eine Idee, wir testen sie und entscheiden, ob sie in einen Fonds oder in die Aktienbewertung kommt. Mit Lukas locker auf Deutsch reden.

## Ein neues Paper aufnehmen

1. Paper und das stärkste Gegenpaper suchen. Nur Quellen nennen, die wirklich geöffnet wurden. Gute Kandidaten stehen in `QUEUE` (`app/src/content/papers.ts`).
2. Ja-Nein-Frage, Test und Urteilsregel in `REGELN.md` ergänzen, committen und pushen, **bevor** gerechnet wird. Wer Ergebnisse schon kennt, schreibt das dazu.
3. Studie als `lab/studien/<id>.py` mit `def rechnen() -> dict` bauen, Loader aus `werkzeug.py` nehmen, Test mit erfundenen Daten in `tests/test_studie_<id>.py`. Auf einem Zweig `studie/<name>` pushen, dann rechnet GitHub (`studien.yml`). Hier in der Shell sind die Datenquellen nicht erreichbar, das ist so gewollt.
4. Ein zweiter Agent rechnet unabhängig nach, nur nach `REGELN.md`. Erst dann auf `main`. Dort schreibt der Lauf `app/src/data/studien/<id>.json` und das Urteil in `urteile.json`.
5. Eintrag in `app/src/content/blog.ts`, Text in `app/src/content/studien/<id>.tsx`: Zahlen immer aus dem JSON einsetzen, nie abtippen. Eintrag aus `QUEUE` entfernen.
6. Urteil nach der Regel, auch wenn es ein Nein ist. Änderungen nach dem ersten Lauf kommen unter „Nachträge“.
- Daten von Ken French und der Cboe nur als Kennzahlen zeigen, nie als Reihe. Open Source Asset Pricing ist CC BY 4.0.
- Wer Varianten ausprobiert, speichert alle, nicht nur den Sieger (Studie `glueck`).
- Auf einem Zweig legt der Lauf das Ergebnis direkt in den Zweig (danach `git pull`). Kommt das JSON im selben Push auf `main`, rechnet `main` nicht noch einmal. Für lange Studien wie `chartbild` (rund zwei Stunden) ist das der Weg, die GitHub-Minuten sind begrenzt.
- Regeln mit engem Stopp oder Einstieg mitten in einer Kerze zuerst auf Zufallskursen rechnen. Kommt dort nicht null heraus, misst der Test sich selbst (`zufallstag` in `lab/studien/ausbruch.py`, Nr. 49).
- Nach jedem Regel-Commit mit `git show --stat` prüfen, dass der Text wirklich auf `main` steht, erst dann rechnen.
- Kurse aus `mito0o852/OHLCV-1m` (auch verschwundene Firmen, bis März 2026) sind roh: keine Dividenden, keine Splits, Kürzel werden wiederverwendet. Vor jedem Urteil die zwölf besten und schlechtesten Fälle einzeln ansehen (Nr. 50 bis 52). Die PUT-Datei der Cboe ist erst ab 2007 täglich.
- torch steht nicht in `requirements.txt`. Der Workflow installiert es nur, wenn der Name der Studie „bild“ enthält.

## Eine Methode in einen Fonds übernehmen

- Neue Version in `REGELN.md` und `lab/funds.py`. Die alte Version läuft zum Vergleich weiter.
- `journal/` nie ändern oder löschen.
- Versionen und Hauptversion stehen in `lab/funds.py`. Jede Version hat im Journal ihre eigene Reihe.
- Endversion seit 19.12.2026: Preserve 1.0, Core 1.0, Equity Alpha 3.0, Digital Assets 1.0. Entschieden durch eine einmalige Prüfung auf ungesehenen Daten (`lab/pruefung.py`). Bis mindestens 31.12.2027 nichts ändern, nur Fehler beheben. Alle Versionen laufen im Journal mit, verglichen wird dann nur mit Journal-Einträgen.
- Nächste Arbeit: Papers nachbauen und Aktien bewerten. Neue Methoden sind eigene Studien, kein Umbau der Fonds.

## Aktien bewerten

- Regeln in `REGELN.md`, Abschnitt Aktien-Duelle. Rechenkern in `lab/aktien.py`, derselbe noch einmal in `app/src/lib/bewertung.ts` für die Regler. Wer einen ändert, ändert beide und vergleicht alle Aktien.
- `thesen/` nie ändern oder löschen. Nachkontrolle am 18.06.2027 und 18.12.2027: Umsatz gegen `ziel12`.
- Notiztexte in `app/src/content/aktien.ts` rechnen mit `aktien-notizen.json` (Stand vom 18.12.2026). Nur zusammen mit neuen Texten neu schreiben: `python -m lab.aktien --notizen`.
- Bilanzen lädt nur GitHub Actions (`aktien.yml`). Die Kontaktadresse für die SEC steht nur im Secret, nie im Code.

## Vorwärts-Prüfungen

- `vorwaerts/` nie ändern oder löschen. Dort liegen Listen, die vor dem Kauf eingefroren wurden.
- `steuerfonds-2026.json` (Nr. 45): Kauf 24.12.2026, Verkauf 29.01.2027. Abrechnen ab 30.01.2027 nach REGELN.md Nr. 45, egal wie es ausgeht, Ergebnis unter „Nachträge“ und in den Artikel.

## Zielzonen

- Rechenkerne `lab/zone.py` (Wochen, Monate) und `lab/langfrist.py` (zehn Jahre), wöchentlicher Lauf `lab/zonen.py` über `zonen.yml`, Anzeige `app/src/parts/Zonen.tsx`.
- `zonen/` nie ändern oder löschen. Die Nachkontrolle zählt sich selbst.
- Zielzonen sind Spannen, keine Kursziele und keine Kaufsignale. So auch in Texten schreiben.

## Kauf- und Verkaufszonen

- Auf Wunsch von Lukas seit 20.12.2026. Regeln in `REGELN.md`, Nr. 17. Rechenkern `lab/technik.py`, Test `lab/studien/technik.py`, Wochenlauf `lab/technik_zonen.py` (läuft in `lab/zonen.py` mit), Anzeige `app/src/parts/Kaufzonen.tsx`.
- `zonen/technik/` nie ändern oder löschen.
- Im Test waren Elliott, Haltezonen und Blasen-Formel nicht besser als Zufall. Neben jeder Dreh-Chance steht deshalb die Zufallsquote, und Texte versprechen nichts anderes.
- Im Repo stehen nur gerechnete Zonen in Dollar und Abstände in Prozent, nie der Kurs selbst.

## Papierdepot

- Seit 22.12.2026 laufen Nr. 41 (IBS um 15:50 Uhr) und Nr. 42 (Anleihen am Monatsende) vorwärts mit. Regeln in `REGELN.md`, Abschnitt Papierdepot. Rechenkern `lab/papier.py`, Test `tests/test_papier.py`, täglicher Lauf `papier.yml`, Anzeige `app/src/pages/Papier.tsx`, Daten `app/public/papier.json`.
- `papier/` nie ändern oder löschen, auch `basis.json` nicht. Regeln und Kosten bleiben, bis ein Glas voll oder leer ist.
- Ergebnisse kommen nur aus den Einträgen, nie aus nachträglich berechneten Signalen. Fehlt ein Tag, bleibt er leer.
- Mit den eingefrorenen Fonds hat das Papierdepot nichts zu tun. Kandidat für eine neue Fondsversion frühestens nach dem 31.12.2027 und nur mit vollem Glas.

## Papierdepot, Teil 3 (kleine Aktien nach einem Sprung)

- Auf Wunsch von Lukas seit 24.12.2026, erster Signaltag 4. Januar 2027. Regeln in `REGELN.md`, Abschnitt „Papierdepot, Teil 3“. Rechenkern `lab/spruenge.py`, Rückblick `lab/sprungbasis.py`, Test `tests/test_spruenge.py`, Lauf in `papier.yml`, Anzeige `app/src/parts/Spruenge.tsx`.
- `papier/spruenge/` samt `basis.json` und `ende/` nie ändern oder löschen. Bis das Glas voll oder leer ist, nur Fehler beheben und sie unter Nachträge schreiben.
- Leihgebühren kommen täglich aus der offenen Liste von Interactive Brokers (`ftp2.interactivebrokers.com`). Ins Repo kommen nur Gebühr und freie Stücke der eigenen Signale.
- Es bleibt eine Vermutung, im Nachhinein gefunden. Texte versprechen nichts anderes.

## Bauen: Mini-Hedgefonds (Nr. 53) und Papierdepot, Teil 4

- Auf Wunsch von Lukas seit 30.12.2026, Tab `#bauen`. Studie `lab/studien/minifonds.py`, Daten `lab/studien/minifonds_daten.py` (Mitglieder, Kurse auch verschwundener Firmen, Bilanzen mit Einreichdatum, gut wiederverwendbar), Test `tests/test_studie_minifonds.py`. Seite `app/src/pages/Bauen.tsx`, Rechenkern der Seite `app/src/lib/minifonds.ts` (liest alle 880 Fonds aus `minifonds_alle.json`), Bilder in `app/src/parts/{Vorhang,Kontobuch,Minibilder,MiniLive}.tsx`.
- Die Kurssammlung `mito0o852/OHLCV-1m` ist seit Ende Dezember 2026 nicht mehr öffentlich. Nr. 53 nutzt eine offene Kopie. Ihre Herkunft ist unklar, für neue Studien besser eine saubere Quelle suchen.
- Teil 4 live: `lab/mini.py`, Test `tests/test_mini.py`, Lauf in `papier.yml`, Daten `app/public/mini.json`. Regeln in `REGELN.md`, Abschnitt „Papierdepot, Teil 4“. `papier/mini/` samt `ende/` nie ändern oder löschen. Bekommt eine große Firma eine neue SEC-Nummer, in `VORHER` eintragen.

## Aktien-Memos

- Seit 21.12.2026: Costco (Lukas hat gewählt). Text `app/src/content/memos/cost.tsx`, Route `#memo-cost`, Link auf der Aktienseite. Regeln in `REGELN.md`, Abschnitt Aktien-Memo.
- Jede Zahl zum Geschäft steht mit Quelle in `app/src/data/memo/cost.json`, nur geöffnete Quellen. Bewertung nur aus `aktien.json`.
- Kipp-Punkte stehen in `REGELN.md` und werden nie geändert. Prüfen am 18.06.2027 und 18.12.2027, zusammen mit `thesen/`.

## Krisen-Simulator

- Seite „Krisen“: `app/src/pages/Krisen.tsx`, Texte in `app/src/content/krisen.ts`, Rechenkern `app/src/lib/krisen.ts`, Daten `lab/studien/krisen.py`. Regeln in `REGELN.md`, kein Urteil.
- Nur frei nutzbare Monatsreihen, keine Kurse von Yahoo. Wer den Rechenkern ändert, vergleicht ihn mit `pruef` im JSON (kommt aus `verlauf()` in Python).
- Anlagen sind grau, nur unsere Fonds haben Farben.

## Entnahme-Rechner

- Seit 21.12.2026, unter dem Krisen-Tab (`#entnahme`), Umschalter `app/src/parts/Umschalter.tsx`. Seite `app/src/pages/Entnahme.tsx`, Rechenkern `app/src/lib/entnahme.ts`, derselbe in `lab/entnahme.py`. Regeln in `REGELN.md`, kein Urteil.
- Wer einen Kern ändert, ändert beide: `python -m lab.entnahme` schreibt die Prüfwerte nach `app/src/data/entnahme.json`, dann in `app/`: `npx esbuild scripts/pruef-entnahme.ts --bundle --platform=node --outfile=/tmp/p.cjs && node /tmp/p.cjs`. Test `tests/test_entnahme.py`.

## Familien-Fallstudie

- Seit 21.12.2026, unter dem Mischen-Tab (`#fallstudie`), Seite `app/src/pages/Fallstudie.tsx`. Rechnung `lab/fallstudie.py` (nutzt `lab/entnahme.py`), Ergebnis `app/src/data/fallstudie.json`, Test `tests/test_fallstudie.py`. Regeln in `REGELN.md`, die Familie ist erfunden.
- Ergebnis nach der Regel: Kein Mix hält die Schmerzgrenze (1929), deshalb gewinnt die Notlösung. Die Regel nicht nachträglich ändern, Änderungen nur als Nachtrag.
- Teil 2 und 3 seit 21.12.2026: `#loesung`, Seite `app/src/pages/Loesung.tsx`. Teil 2 (Trendfilter) in `lab/loesung.py` → `app/src/data/loesung.json`, Teil 3 (alle 2.002 Mixe, Preis jeder Lösung) in `lab/preis.py` → `app/src/data/preis.json` (rechnet rund drei Minuten, nur lokal, nur Repo-Daten). Tests `tests/test_loesung.py`, `tests/test_preis.py`. Beide unabhängig nachgerechnet. Ergebnis: Mit 3,0 % schafft kein Mix Ziel 1 und 2. Preise: 2,0 % Entnahme, oder Schmerzgrenze 37. Die Reihenfolge der Mixe in `Loesung.tsx` (`MIXE`) muss zu `lab/preis.mixe()` passen.
- Teil 4 seit 21.12.2026: dieselbe Suche nur mit kaufbaren Anlagen, `lab/kaufbar.py` (nutzt `suche()` aus `lab/preis.py`) → `app/src/data/kaufbar.json`, Test `tests/test_kaufbar.py`. Ohne Rohstoffe 1,9 % (16 Varianten), ohne Rohstoffe und Gold auch 1,9 % (40/60 mit Filter). Die Anlagerichtlinie auf `#loesung` nimmt nach der Regel die Mixe aus Teil 4.
- Teil 5 ist Studie Nr. 34 `ratsche` (Dybvig 1999), lokal gerechnet mit `python -m lab.studien ratsche`, Kurzfassung auf `#loesung`. Urteil Kippt, Familienfrage Nein.

## Projekt-Seite

- `#projekt`, `app/src/pages/Projekt.tsx`, Link „Über das Projekt“ oben im Kopf. Für Bewerbungen gedacht. Zahlen kommen aus `blog.ts`, `urteile.json` und `bilanz.json`, nie abtippen.

## Stil der App

- Gläser sind das durchgehende Bild: Füllstand heißt immer verbleibender Spielraum oder Menge.
- Fondsfarben bleiben fest: Preserve blau, Core grün, Equity Alpha gelb, Digital Assets pink.
- Kurze, normale Sätze. Fachwörter beim ersten Mal erklären. Schwächen offen zeigen.
- Vor jedem Push: `npx tsc --noEmit`, `npm run build`, Ansicht bei 390 und 1280 Pixel Breite, hell und dunkel.

## Nicht

- Keine Daten, Tools oder Interna des Arbeitgebers.
- Keine privaten Beträge oder Bestände.
- Keine Rohkurse ins Repo, keine Links zu Chats in Commit-Nachrichten.
