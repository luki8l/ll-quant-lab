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

## Aktien bewerten

- Regeln in `REGELN.md`, Abschnitt Aktien-Duelle. Rechenkern in `lab/aktien.py`, derselbe noch einmal in `app/src/lib/bewertung.ts` für die Regler. Wer einen ändert, ändert beide und vergleicht alle Aktien.
- `thesen/` nie ändern oder löschen. Nachkontrolle am 18.06.2027 und 18.12.2027: Umsatz gegen `ziel12`.
- Notiztexte in `app/src/content/aktien.ts` rechnen mit `aktien-notizen.json` (Stand vom 18.12.2026). Nur zusammen mit neuen Texten neu schreiben: `python -m lab.aktien --notizen`.
- Bilanzen lädt nur GitHub Actions (`aktien.yml`). Die Kontaktadresse für die SEC steht nur im Secret, nie im Code.

## Stil der App

- Gläser sind das durchgehende Bild: Füllstand heißt immer verbleibender Spielraum oder Menge.
- Fondsfarben bleiben fest: Preserve blau, Core grün, Equity Alpha gelb, Digital Assets pink.
- Kurze, normale Sätze. Fachwörter beim ersten Mal erklären. Schwächen offen zeigen.
- Vor jedem Push: `npx tsc --noEmit`, `npm run build`, Ansicht bei 390 und 1280 Pixel Breite, hell und dunkel.

## Nicht

- Keine Daten, Tools oder Interna des Arbeitgebers.
- Keine privaten Beträge oder Bestände.
- Keine Rohkurse ins Repo, keine Links zu Chats in Commit-Nachrichten.
