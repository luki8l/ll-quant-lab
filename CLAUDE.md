# Arbeitsanleitung für neue Chats

Das Projekt wächst wie ein Blog: Lukas bringt ein Paper oder eine Idee, wir testen sie und entscheiden, ob sie in einen Fonds oder in die Aktienbewertung kommt. Mit Lukas locker auf Deutsch reden.

## Ein neues Paper aufnehmen

1. Paper und das stärkste Gegenpaper suchen. Nur Quellen nennen, die wirklich geöffnet wurden.
2. Ja-Nein-Frage, Test und Urteilsregel in `REGELN.md` ergänzen, committen und pushen, **bevor** gerechnet wird. Wer Ergebnisse schon kennt, schreibt das dazu.
3. Test in `lab/papers.py`, `python -m lab.papers` laufen lassen.
4. Text in `app/src/content/papers.ts`: Zahlen immer aus `papers.json` einsetzen, nie abtippen. Eintrag aus `QUEUE` entfernen.
5. Urteil nach der Regel, auch wenn es ein Nein ist.

## Eine Methode in einen Fonds übernehmen

- Neue Version in `REGELN.md` und `lab/funds.py`. Die alte Version läuft zum Vergleich weiter.
- `journal/` nie ändern oder löschen.
- Versionen und Hauptversion stehen in `lab/funds.py`. Jede Version hat im Journal ihre eigene Reihe.
- Endversion seit 19.12.2026: Preserve 1.0, Core 1.0, Equity Alpha 3.0, Digital Assets 1.0. Entschieden durch eine einmalige Prüfung auf ungesehenen Daten (`lab/pruefung.py`). Bis mindestens 31.12.2027 nichts ändern, nur Fehler beheben. Alle Versionen laufen im Journal mit, verglichen wird dann nur mit Journal-Einträgen.
- Nächste Arbeit: Papers nachbauen und Aktien bewerten. Neue Methoden sind eigene Studien, kein Umbau der Fonds.

## Stil der App

- Gläser sind das durchgehende Bild: Füllstand heißt immer verbleibender Spielraum oder Menge.
- Fondsfarben bleiben fest: Preserve blau, Core grün, Equity Alpha gelb, Digital Assets pink.
- Kurze, normale Sätze. Fachwörter beim ersten Mal erklären. Schwächen offen zeigen.
- Vor jedem Push: `npx tsc --noEmit`, `npm run build`, Ansicht bei 390 und 1280 Pixel Breite, hell und dunkel.

## Nicht

- Keine Daten, Tools oder Interna des Arbeitgebers.
- Keine privaten Beträge oder Bestände.
- Keine Rohkurse ins Repo, keine Links zu Chats in Commit-Nachrichten.
