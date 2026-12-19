# Regeln

Festgeschrieben am 19.12.2026, bevor die neue Engine ein Ergebnis gerechnet hat.
Jede spätere Änderung ist eine neue Version mit eigenem Commit. Die alte Version läuft zum Vergleich weiter.

## Gemeinsam

- Dividendenbereinigte Schlusskurse in USD. Vor Steuern, nach Handelskosten.
- Signal mit Daten bis zum Signaltag, Ausführung zum Schlusskurs des nächsten Handelstags.
- Kosten je Seite auf das gehandelte Volumen: ETFs 10 bp, Krypto 25 bp.
- Cash verzinst sich wie US-T-Bills (BIL, davor SHY).
- **Bremse:** Liegt ein Fonds am Signaltag auf oder unter seiner Drawdown-Grenze, wird der investierte Teil halbiert, bis der Drawdown wieder kleiner als die halbe Grenze ist. Die Grenze ist keine garantierte Verlustgrenze.

## Fonds

### Preserve 1.0: Vermögen erhalten
- Grenzen: Schwankung 5 % p. a., Drawdown 10 %. Vergleich: 25 % SPY, 75 % IEF, monatlich.
- Universum: SPY, EFA, IEF, TIP, LQD, GLD. Rest in Cash. Signal am Monatsletzten.
- Jede Anlage bekommt ein Gewicht nach inverser Volatilität (252 Tage, über alle sechs normiert).
- Gehalten wird sie nur, wenn ihre 12-Monats-Rendite über der von Cash liegt. Sonst geht ihr Anteil in Cash.
- Liegt die geschätzte Schwankung (Kovarianz 252 Tage) über 5 %, wird alles anteilig verkleinert. Kein Hebel.
- Vorlage: Moskowitz, Ooi, Pedersen (2012).

### Core 1.0: langfristig wachsen
- Grenzen: Schwankung 10 % p. a., Drawdown 20 %. Vergleich: 60 % SPY, 40 % IEF, monatlich.
- Feste Quoten: SPY 35, EFA 15, VWO 10, IEF 20, GLD 10, VNQ 5, DBC 5. Signal am Monatsletzten.
- Eine Anlage wird nur gehalten, wenn ihr Kurs über dem Schnitt der letzten zehn Monatsendkurse liegt. Sonst Cash.
- Vorlage: Faber (2007).

### Digital Assets 1.0: Krypto mit Bremse
- Grenzen: Schwankung 30 % p. a., Drawdown 40 %. Vergleich: BTC kaufen und halten.
- Korb: 75 % BTC, 25 % ETH (nur BTC, solange ETH weniger als 90 Tage Historie hat). Signal sonntags, Ausführung montags.
- Investiert nur, wenn die 28-Tage-Rendite des Korbs positiv ist.
- Größe: 30 % geteilt durch die Schwankung der letzten 60 Tage (auf 365 Tage hochgerechnet), höchstens 100 %.
- Vorlagen: Moskowitz, Ooi, Pedersen (2012); Moreira, Muir (2017).

### Equity Alpha: Einzelaktien
- Noch leer. Ohne delistete Titel und Bilanzen mit Einreichdatum wäre jeder Backtest geschönt.

## Papers

Jedes Paper bekommt eine Ja-Nein-Frage für die Zeit **nach der Veröffentlichung**:

| Paper | Frage | Test |
| --- | --- | --- |
| Faber (2007) | Schützt der 10-Monats-Trend besser als Kaufen und Halten? | SPY, EFA, IEF, VNQ, DBC zu je 20 %, mit und ohne Trendfilter, monatlich, ab Datenbeginn 2007 |
| Moskowitz, Ooi, Pedersen (2012) | Schützt 12-Monats-Momentum besser als Kaufen und Halten? | Zehn ETFs (SPY, EFA, VWO, VNQ, DBC, GLD, IEF, TLT, LQD, TIP) gleich gewichtet, mit und ohne Filter, monatlich, ab Juni 2012 |
| Moreira, Muir (2017) | Bringt weniger Risiko bei hoher Schwankung mehr pro Risiko? | SPY mit Gewicht c geteilt durch Varianz des Vormonats, höchstens 100 %, c aus der bisherigen Historie so, dass das mittlere Gewicht vor der Kappung 1 wäre; gegen SPY, ab September 2017 |
| López de Prado (2016) | Schwankt HRP weniger als einfache inverse Varianz? | Zehn ETFs wie oben, monatlich, 252 Tage, ab Juli 2016 |

**Urteil bei den ersten drei:** „Hält“, wenn Sharpe Ratio höher **und** Drawdown kleiner. „Teils“, wenn nur eines stimmt. „Kippt“, wenn keines stimmt.
**Urteil bei HRP:** „Hält“, wenn die Varianz der Tagesrenditen kleiner ist als bei inverser Varianz. Sonst „Kippt“.

Hinweis: HRP wurde am selben Tag schon in einer Vorstudie getestet (schlechter als inverse Varianz über 2007 bis 2026). Dieser Test ist also nicht mehr blind.

Nachtrag vom 19.12.2026: Auch die Trendregeln waren nicht völlig blind. Ergebnisse ähnlicher Trendstrategien aus einem älteren Projekt waren beim Festschreiben bekannt. Wirklich unvoreingenommen ist nur der Vorwärts-Test.

## Vorwärts-Test

- Start mit dem ersten Eintrag in `journal/`. Einträge werden geschrieben, bevor das Ergebnis bekannt ist, und nie geändert.
- Die Vorwärts-Kurve wird nur aus dem Journal gerechnet, nie aus nachträglich berechneten Signalen.
