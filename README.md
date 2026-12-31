# LL Quant Lab

Ein Labor für Anlagestrategien: Modellfonds mit festen Verlustgrenzen, nachgebaute Finanzpapers und Aktienbewertung. Alles simuliert, alles nachrechenbar.

## Was drin ist

- **Fonds:** Vier Gläser, deren Füllstand zeigt, wie viel Verlust ein Fonds noch verträgt. Mit Zeitregler durch 2008, 2018, 2020 und 2022.
- **Mischen:** Eigenes Gesamtportfolio aus den Fonds, dazu 1.000 simulierte Zukünfte.
- **Krisen:** Eigener Mix aus fünf Anlagen gegen sieben Krisen seit 1929. Das Glas läuft Monat für Monat leer, aussteigen geht einmal, unsere Fonds laufen mit. Nur frei nutzbare Daten.
- **Fallstudie:** Eine erfundene Familie mit 40 Mio. Dollar bekommt eine Anlagerichtlinie. Drei Ziele, sechs Mixe, eine vorher festgelegte Regel und ein offener Zielkonflikt.
- **Die Lösung:** Teil 2 bis 4 der Fallstudie. Ein Trendfilter gegen den Crash, dann alle 2.002 Mixe durchgerechnet, zuletzt nur mit Anlagen, die man kaufen konnte. Ergebnis: Kein Mix schafft alles, aber jeder Ausweg hat einen genauen Preis, mit einem Regler zum Selbst-Probieren.
- **Entnahme:** Wie viel eine Familie jedes Jahr aus ihrem Vermögen nehmen kann, geprüft an jedem Startmonat seit 1926. Mit festem Betrag oder festem Anteil, Kosten und Dauer bis 50 Jahre.
- **Bauen:** Der Mini-Hedgefonds aus einem Instagram-Post zum Selberbauen, mit allen Firmen, die es nicht mehr gibt. 880 Varianten, die Jahre ab 2021 bleiben verschlossen, bis man sich festlegt. Drei davon laufen ab Januar 2027 live mit.
- **Papers:** Ein Blog aus 59 nachgebauten Fragen. Erst tippen, dann auflösen: Hält, Teils oder Kippt?
- **Papierdepot:** Zwei kleine Vorteile aus dem Blog laufen seit 22.12.2026 vorwärts mit. Jeder Tag wird in `papier/` eingefroren, bevor das Ergebnis bekannt ist. Ab Januar 2027 läuft dort auch eine Vermutung mit: Leerverkäufe kleiner Aktien nach einem Sprung, mit echten Leihgebühren.
- **Aktien:** Zehn Duelle, je ein Großer gegen einen Kleinen. Wie viel Wachstum steckt im Preis, und wie oft haben Firmen das geschafft? Mit Reglern für Marge und Rendite und einem Rechner für eigene Firmen. Dazu Kauf- und Verkaufszonen aus Elliott-Wellen und alten Wendepunkten, jede mit Unsicherheit und Zufallsquote. Und Zielzonen: wie weit der Kurs in einer Woche, einem Monat und drei Monaten laufen kann, und in wie vielen von 100 Zukünften der Preis reicht.
- **Memo:** Ein langes Investment-Memo zu Costco mit belegten Zahlen aus den Berichten der Firma und sechs festen Kipp-Punkten.
- **Projekt:** Eine Seite, die zeigt, wie hier gearbeitet wird und was dabei herauskam.

## Wie wir arbeiten

1. Die [Regeln](REGELN.md) stehen vor dem ersten Ergebnis im Repo. Die Git-Historie belegt die Reihenfolge.
2. Signale sehen nur Daten bis zum Signaltag. Ein Test verfälscht die Zukunft und prüft, dass sich keine Entscheidung ändert.
3. Entscheidungen werden in `journal/` eingefroren und nie überschrieben. Die Vorwärts-Kurve entsteht nur daraus.
4. Auch ein Nein wird veröffentlicht.

## Aufbau

| Ordner | Inhalt |
| --- | --- |
| `lab/` | Engine in Python: Daten, Simulator, Fondsregeln, Paper-Tests, Journal |
| `tests/` | Tests für Engine und Journal |
| `journal/` | Eingefrorene Entscheidungen des Vorwärts-Tests |
| `lab/studien/` | Die Paper-Studien der zweiten Runde, je Frage eine Datei |
| `thesen/` | Eingefrorene Aktienbewertungen vom Starttag |
| `zonen/` | Eingefrorene Zielzonen, jede Woche eine Datei. In `zonen/technik/` die Kauf- und Verkaufszonen |
| `research/` | Nachgebaute Experimente aus Papers |
| `app/` | Webapp: React, TypeScript, Vite, ohne Server |

## Starten

```bash
pip install -r requirements.txt
python -c "from lab.data import download; download()"   # Kurse laden (liegen nicht im Repo)
python -m pytest -q
python -m lab.papers    # Paper-Tests, schreibt app/src/data/papers.json
python -m lab.build     # Fonds, schreibt app/public/live.json
python -m lab.auswahl   # Auswahl und Prüfung der Fonds 2.0 und 2.1
python -m lab.pruefung --laden   # Prüfung der Endversion auf Daten vor 2007 und fremden Coins
python -m lab.aktien    # Aktien-Duelle, schreibt app/src/data/aktien.json
python -m lab.studien verfall hebel   # Paper-Studien, schreibt app/src/data/studien/
python -m lab.zonen     # Zielzonen, friert sie in zonen/ ein

cd app && npm install && npm run dev
```

Die Nachtroutine (`.github/workflows/nacht.yml`) lädt jede Nacht Kurse, testet, schreibt fällige Entscheidungen ins Journal und aktualisiert die App-Daten. Jeden Samstag holt `aktien.yml` neue Bilanzen und gleicht sie mit der SEC ab (Secret `SEC_KONTAKT`), danach rechnet `zonen.yml` die Zielzonen. `studien.yml` rechnet jede Paper-Studie neu, sobald sich ihr Code ändert.

**Veröffentlichen:** Repo in Vercel importieren, Root Directory `app`. Jeder Push baut die App neu.

Simuliert, in US-Dollar, nach Handelskosten, vor Steuern. Kurse von Yahoo Finance, nur für private Nutzung. Keine Anlageberatung.
