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
- Stand: 1.0 ist Hauptversion, 2.1 läuft als Herausforderer mit, 2.0 ist durchgefallen. Auf diesen Daten gibt es keine dritte Runde. Vergleich nur mit Journal-Einträgen am 31.12.2027.

## Stil der App

- Gläser sind das durchgehende Bild: Füllstand heißt immer verbleibender Spielraum oder Menge.
- Fondsfarben bleiben fest: Preserve blau, Core grün, Equity Alpha gelb, Digital Assets pink.
- Kurze, normale Sätze. Fachwörter beim ersten Mal erklären. Schwächen offen zeigen.
- Vor jedem Push: `npx tsc --noEmit`, `npm run build`, Ansicht bei 390 und 1280 Pixel Breite, hell und dunkel.

## Nicht

- Keine Daten, Tools oder Interna des Arbeitgebers.
- Keine privaten Beträge oder Bestände.
- Keine Rohkurse ins Repo, keine Links zu Chats in Commit-Nachrichten.
