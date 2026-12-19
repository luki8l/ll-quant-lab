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

## Fonds 2.0 (festgeschrieben am 19.12.2026, vor der ersten Rechnung)

**Warum:** Version 1.0 schützt gut, bringt aber weniger Rendite als die Vergleiche. Core ist auch pro Risiko schwächer als 60/40. Version 2.0 übernimmt Bauprinzipien großer Häuser:

- **Bridgewater, All Weather:** Risiko statt Geld verteilen, zu gleichen Teilen auf vier Wirtschaftslagen (Wachstum steigt oder fällt, Inflation steigt oder fällt). Moderater Kredit hebt ruhige Anlagen auf das gewünschte Risiko. Rendite = Cash + Beta + Alpha, getrennt gebaut.
- **LGT Endowment:** Wachstumsorientiert, aber mindestens die Hälfte in alternativen Quellen. Dazu eine Schutzschicht. Private Anlagen können wir mit ETFs nicht nachbauen, ihre Rolle als zweite Renditequelle übernimmt der Trend-Motor.
- **AQR:** Zeitreihen-Trend über viele Märkte und mehrere Zeithorizonte, long und short.

### Motoren

- **Aktien:** SPY 55, EFA 35, VWO 10.
- **Allwetter:** Vier Töpfe mit gleichem Risiko. Wachstum steigt: Aktien-Motor, DBC, LQD. Wachstum fällt: IEF, TLT, TIP. Inflation steigt: TIP, DBC, GLD. Inflation fällt: Aktien-Motor, IEF, TLT. Im Topf Gewicht nach inverser Schwankung.
- **Trend:** SPY, EFA, VWO, VNQ, DBC, GLD, IEF, TLT, LQD, TIP. Signal je Markt: Mittel der Vorzeichen der Überrendite über 21, 63 und 252 Handelstage. Größe: Signal geteilt durch Schwankung. Long und short.
- **Auswahl (nur Equity Alpha):** Neun US-Sektoren (XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY), die besten drei. 17 Länder-ETFs (EWA, EWC, EWG, EWH, EWI, EWJ, EWK, EWL, EWN, EWP, EWQ, EWS, EWT, EWU, EWW, EWY, EWZ), die besten fünf. Rangfolge nach Rendite der Monate 12 bis 2. Sektoren 60 %, Länder 40 %.
- **Krypto-Ensemble:** Neun Ausbruchsmodelle (höchster Schluss der letzten 5, 10, 20, 30, 60, 90, 150, 250, 360 Tage). Ausstieg je Modell, wenn der Kurs unter die nachgezogene Mitte des Kanals fällt. Gewicht ist der Anteil aktiver Modelle.

### Gemeinsame Technik

- Jeder Motor wird auf gleiche Schwankung gebracht (Kovarianz der letzten 252 Tage, mindestens 200) und nach Risikoanteil gemischt. Motoren werden am Monatsende neu berechnet.
- Zielgröße: Zielschwankung geteilt durch geschätzte Schwankung (Wurzel aus dem Mittel der Varianzen über 20 und 252 Tage).
- **Glas-Regel:** Je leerer das Glas, desto weniger Risiko. Faktor = 2 × (1 − Drawdown ÷ Grenze), mindestens 0,25, höchstens 1. Ersetzt die Bremse aus 1.0. Vorlage: Grossman, Zhou (1993).
- Prüfung wöchentlich (letzter Handelstag der Woche, Krypto sonntags). Gehandelt wird am Monatsende oder wenn sich die Größe um mehr als 15 % ändert.
- Summe der Positionen höchstens 200 % (Preserve, Core), sonst 100 %. Kredit und Leerverkauf kosten 0,5 % pro Jahr über T-Bills. Handelskosten wie in 1.0.

### Varianten

| Fonds | Ziel-Schwankung | Varianten (Risikoanteile) |
| --- | --- | --- |
| Preserve | 4,5 % | P1 Allwetter 100 · P2 Allwetter 70, Trend 30 · P3 Allwetter 50, Trend 50 |
| Core | 9,5 % | K1 Allwetter 100 · K2 Aktien 40, Allwetter 30, Trend 30 · K3 Aktien 50, Allwetter 25, Trend 25 · K4 60/40 (SPY, IEF) plus Trend mit 5 % Schwankung obendrauf |
| Equity Alpha | höchstens 18 % | Q1 gleich gewichtet · Q2 nach inverser Schwankung · Q3 wie Q1, aber nur mit positiver Überrendite über 12 Monate, sonst Cash |
| Digital Assets | 25 % je Coin (90 Tage) | D1 nur BTC · D2 BTC 75, ETH 25 |

### Auswahl und Prüfung

1. Auswahl nur mit Daten bis Ende 2016 (Digital Assets bis Ende 2020): höchste Sharpe Ratio unter den Varianten, die ihre Verlustgrenze in dieser Zeit halten. Hält keine, die mit der kleinsten Überschreitung.
2. Prüfung mit den Jahren danach. Version 2.0 löst 1.0 ab, wenn ihre Sharpe Ratio im Prüfzeitraum höher ist **und** sie die Verlustgrenze über die ganze Zeit hält.
3. Equity Alpha hat keine Version 1.0. Das Glas wird gefüllt, wenn die Sharpe Ratio im Prüfzeitraum mindestens so hoch ist wie beim Vergleich ACWI und die Verlustgrenze hält. Sonst bleibt es leer.
4. Alle zwölf Varianten werden mit Ergebnis veröffentlicht, auch die Verlierer.

**Vergleich bei gleichem Risiko:** Zusätzlich zeigen wir jeden Vergleich so weit mit Cash gemischt oder mit Kredit vergrößert, dass er gleich stark schwankt wie der Fonds.

**Was schon bekannt war:** Die Ergebnisse von 1.0 und der grobe Verlauf der Märkte. Ganz blind ist auch diese Auswahl nicht. Unvoreingenommen ist nur der Vorwärts-Test.

## Ergebnis Fonds 2.0 (19.12.2026)

**Durchgefallen, alle vier.** Nach der Auswahlregel gewählt: P1, K4, Q3, D2. Alle halten die Verlustgrenze, aber keine schlägt im Prüfzeitraum die Sharpe Ratio von 1.0 (Equity Alpha: die des Vergleichs). Damit bleibt 1.0, und das Glas von Equity Alpha bleibt nach dieser Regel leer. Zahlen aller zwölf Varianten: `app/src/data/varianten.json`.

Danach nachgeschaut, woran es liegt (Nachuntersuchung, kein Test): Die Glas-Regel kostet bei Preserve, Core und Q1 0,6 bis 1,7 Prozentpunkte Rendite pro Jahr, weil sie nach Einbrüchen zu lange klein bleibt. Der Trend-Motor verliert gut die Hälfte seiner Sharpe Ratio an Handelskosten. Das Allwetter-Depot war seit 2007 schwächer als ein einfaches 60/40. Sektor- und Länderrotation hat gegenüber Weltaktien nichts gebracht.

## Fonds 2.1 (festgeschrieben am 19.12.2026, vor der Rechnung von 2.1)

**Ehrlich vorweg:** Diese Runde kennt die Daten schon. Sie ist aus den Fehlern von 2.0 gebaut. Ein guter Rücktest ist hier deshalb kein Beweis, sondern nur eine Eintrittskarte in den Vorwärts-Test. Nach dieser Runde gibt es auf diesen Daten keine dritte. Mitgezählt wird alles: 12 + 3 = 15 Varianten.

**Idee:** Erst den Markt voll halten, dann eine zweite Renditequelle obendrauf, statt den Markt zu ersetzen (Beta und Alpha getrennt, wie bei Bridgewater). Weniger Regeln, weniger Handel.

- **Beta:** Preserve SPY 25, IEF 75. Core SPY 60, IEF 40. Equity Alpha ACWI 100.
- **Alpha:** Trend-Motor mit den zehn Märkten aus 2.0, aber nur dem 12-Monats-Signal des Originalpapiers (Vorzeichen der Überrendite über 252 Tage, geteilt durch Schwankung). Long und short.
- **Mischung:** Risiko Beta zu Alpha wie 70 zu 30. Trend-Schwankung = geschätzte Beta-Schwankung × 30/70.
- **Größe:** Beta zu 100 %, bei zu hoher Schwankung kleiner: Faktor = höchstens 1, Obergrenze ÷ geschätzte Gesamtschwankung. Obergrenzen: Preserve 5 %, Core 10 %, Equity Alpha 18 %. Schätzung wie in 2.0.
- **Bremse aus 1.0** statt der Glas-Regel. Verlustgrenzen unverändert 10, 20 und 35 %.
- Handel nur am Monatsende. Positionen zusammen höchstens 300 %. Kosten und Kreditaufschlag wie in 2.0.
- **Start Equity Alpha:** 30.04.2008. ACWI gibt es erst seit März 2008. Geschätzt wird dort am Anfang mit allen vorhandenen Tagen (mindestens 20), damit die Krise 2008 im Test bleibt.
- **Digital Assets:** keine zweite Runde. 1.0 bleibt.

**Urteil:** 2.1 wird Hauptversion, wenn die Sharpe Ratio über die ganze Zeit höher ist als bei 1.0 **und** beim Vergleich, und die Verlustgrenze über die ganze Zeit hält. Sonst bleibt 1.0 (Equity Alpha: leer). Dazu zeigen wir per Bootstrap (Blöcke im Mittel 12 Monate, 10.000 Züge), wie sicher der Vorsprung vor dem Vergleich ist.

**Nachprüfung:** Am 31.12.2027 vergleichen wir 2.1, 1.0 und den Vergleich nur mit den Einträgen im Journal.

## Ergebnis Fonds 2.1 (19.12.2026)

| Fonds | Rendite | Sharpe Ratio | Größter Verlust | Grenze | Vergleich: Rendite bei gleichem Risiko | Vorsprung im Bootstrap |
| --- | --- | --- | --- | --- | --- | --- |
| Preserve | 5,1 % | 0,74 (1.0: 0,67, Vergleich: 0,64) | 11,4 % | 10 % | 4,5 % | 79 % |
| Core | 7,7 % | 0,75 (1.0: 0,59, Vergleich: 0,71) | 21,1 % | 20 % | 7,3 % | 62 % |
| Equity Alpha | 6,6 % | 0,46 (Vergleich: 0,45) | 40,2 % | 35 % | 6,7 % | 50 % |

**Urteil nach der Regel:** Die Sharpe Ratio reicht bei allen dreien, die Verlustgrenze reißt bei allen dreien. 2.1 wird damit nicht Hauptversion. Sie läuft im Journal neben 1.0 mit. Die Grenzen werden nicht nachträglich verschoben. Der Vorsprung ist statistisch nicht gesichert.

Zur Einordnung: Auch Preserve 1.0 (11,2 %) und Digital Assets 1.0 (40,5 %) liegen im Rückblick knapp über ihrer Grenze. Für sie gab es diese Hürde beim Start noch nicht.

## Endversion der Fonds (Ablauf festgeschrieben am 19.12.2026, vor der Entwicklung von 3.0)

**Regeländerung, offen gesagt:** Nach 2.1 stand hier, dass es auf diesen Daten keine dritte Runde gibt. Lukas hat am selben Tag entschieden, noch eine letzte Runde zu machen. Damit sie trotzdem etwas beweist, trennen wir Bauen und Prüfen nach Jahren:

- **Bauen:** 2007 bis 2026. Diese Jahre kennen wir. Hier darf frei probiert werden, jeder Versuch wird gezählt und veröffentlicht.
- **Prüfen:** Alles vor 2007. Diese Jahre hat das Lab noch nie gerechnet: Anleihencrash 1994, LTCM 1998, Dotcom-Crash 2000 bis 2002. Geprüft wird genau einmal, nachdem Version 3.0 hier vollständig festgeschrieben und gepusht ist.

**Was daran nicht blind ist:** Die Vorbild-Papers nutzen zum Teil dieselben Jahre, und ein älteres Privatprojekt hat ähnliche Kurse ab 1996 mit anderen Strategien gerechnet. Wer Börsengeschichte kennt, weiß, dass Trendfolge damals gut lief. Der einzige völlig saubere Test bleibt das Journal.

**Ersatzkurse vor 2007:** ältere Indexfonds statt ETFs. SPY: VFINX. EFA: VGTSX, davor VEURX. VWO: VEIEX. VNQ: VGSIX. IEF: VFITX. TLT: VUSTX. LQD: VBMFX. TIP: VIPSX. GLD: Gold-Future GC=F. Rohstoffe (DBC) fehlen. Länder- und Sektor-ETFs gibt es ab 1996 und Ende 1998. Cash: dreimonatige T-Bills (^IRX). Ein Markt zählt, sobald er 252 Handelstage Historie hat. Vorher verteilt sich sein Anteil auf die anderen.

**Urteil, je Fonds (Preserve, Core, Equity Alpha):**

1. 3.0 wird Endversion, wenn ihre Sharpe Ratio in der Prüfung höher ist als bei 2.1, 1.0 und beim Vergleich **und** sie ihre Verlustgrenze sowohl in der Prüfung als auch 2007 bis 2026 hält.
2. Sonst entscheidet die Prüfung zwischen 2.1 und 1.0: Die höhere Sharpe Ratio gewinnt, sofern die Verlustgrenze in der Prüfung hält. Bei Equity Alpha muss 2.1 den Vergleich schlagen, sonst bleibt das Glas leer.

**Digital Assets:** Krypto gab es vor 2007 nicht. Geprüft wird an Coins, die das Lab noch nie gerechnet hat: LTC, XRP, BCH, ADA, BNB, DOGE, LINK, XLM, TRX. Jeder Coin einzeln mit derselben Regel, dann der Mittelwert der Sharpe Ratios. 3.0 gewinnt, wenn ihr Mittelwert höher ist als bei 1.0 und die Verlustgrenze bei BTC und ETH seit 2015 hält. Achtung: Das sind nur Coins, die überlebt haben.

**Danach ist Schluss.** Die Endversion bleibt bis mindestens 31.12.2027 unverändert, nur Fehler werden behoben. Neue Papers laufen als eigene Studien.

**Was wir uns abschauen:**

- **Renaissance (Simons):** viele kleine, unabhängige Wetten in einem einzigen Modell, niedrige Handelskosten, dann erst Kredit. Medallion lag laut eigener Aussage nur in gut 50 % der Trades richtig. Ihre Daten, ihr Tempo und ihre Kosten haben wir nicht, nur das Prinzip.
- **JP Morgan:** 60/40 bleibt die Basis, 30 % breit gestreute Alternativen heben laut ihren Annahmen für 2027 die Sharpe Ratio um 21 %.
- **Goldman Sachs:** von der Basis aus maßvoll verschieben statt alles neu bauen.
- **AQR:** Momentum, Value, Carry und Defensive, long und short, über viele Märkte kombiniert.
- **Man AHL:** Schwankung steuern hilft vor allem bei Aktien. Schnelle und langsame Trends mischen.
- **Millennium:** Risiko je Team kappen, nicht erst beim ganzen Haus. 
- **Gârleanu, Pedersen (2013):** nur teilweise zum Ziel handeln, weil Handeln kostet.

## Fonds 3.0 (festgeschrieben am 19.12.2026, vor der Prüfung auf den Jahren vor 2007)

**Idee:** Halb Markt, halb vier kleine Motoren, die wenig miteinander zu tun haben. Alles in einem Modell, auf eine feste Schwankung gebracht.

| Motor | Was er tut | Vorbild |
| --- | --- | --- |
| Markt | Quoten wie im Vergleich: Preserve 25/75, Core 60/40, Equity Alpha Weltaktien | JP Morgan, Goldman: von der Basis aus denken |
| Trend | Zehn Märkte. Trendstärke über 63, 126 und 252 Tage: Überrendite geteilt durch übliche Schwankung, gekappt bei ±1, gemittelt. Größe geteilt durch Schwankung. Aktien und Immobilien nur short, long hält sie schon der Markt-Teil | AQR, Man AHL |
| Defensiv | Neun US-Sektoren. Long die ruhigen (niedrige Beta), short die wilden, beide Seiten mit gleicher Beta | AQR, Goldman (ruhige Aktien) |
| Zinskurve | Long Staatsanleihen (IEF 1, TLT 0,5), wenn der zehnjährige Zins über dem dreimonatigen liegt, sonst short | AQR (Carry) |
| Gold | Immer long GLD | Goldman (Aktien, Anleihen, Gold) |

- **Mischung:** Jeder Motor wird auf gleiche Schwankung gebracht. Die vier Motoren zählen gleich viel. Zusammen bekommen sie das halbe Risiko, der Markt die andere Hälfte. Fehlt ein Motor, teilen sich die übrigen den Platz.
- **Langsam handeln:** Jeder Motor ist ein Mittel der letzten sechs Monatssignale, jedes ältere zählt halb so viel (Gârleanu, Pedersen 2013).
- **Größe:** Zielschwankung Preserve 4 %, Core 8 %, Equity Alpha 12 %. Schätzung wie in 2.0. Positionen zusammen höchstens 300 %.
- **Bremse** aus 1.0 als Sicherheitsnetz. Verlustgrenzen unverändert 10, 20, 35 %. Handel nur am Monatsende. Kosten wie bisher.
- **Digital Assets:** Bitcoin 75, Ether 25. Trendstärke je Coin über 14, 28, 56 und 112 Tage, gekappt zwischen 0 und 1, gemittelt. Größe: höchstens 1, sonst 40 % geteilt durch die Schwankung von 60 Tagen. Wöchentlich am Sonntag, nur long, kein Kredit.

**Entwicklung:** 118 verschiedene Versuche für die drei ETF-Fonds und 19 für Krypto, alle auf 2007 bis 2026. Verworfen, weil nach Kosten negativ oder zu schwach: Momentum und Value über Länder und Sektoren, kurzfristige Umkehr, Monatswechsel-Effekt, Ausbruchssignale, Trend über 36 Märkte, wöchentliche Risikoprüfung. Dass Gold seit 2007 stark gestiegen ist, wussten wir. Dieser Motor profitiert vom Rückblick.

**Ergebnis auf den bekannten Jahren (kein Beweis):** Preserve 5,0 % Rendite, Sharpe Ratio 0,76, größter Verlust 8,8 %. Core 9,5 %, 0,89, 16,9 %. Equity Alpha 10,3 %, 0,73, 29,5 %. Digital Assets 34,9 %, 1,12, 27,6 %.

**Korrektur am selben Abend:** In der Entwicklung endeten Sektor- und Zinsdaten am 27.11.2026. Mit vollständigen Kursen bis 18.12.2026 sind es bei Core 9,4 % und 0,88, bei Equity Alpha 10,3 % und 0,72. Die größten Verluste bleiben gleich. Auf die Prüfung vor 2007 hat das keinen Einfluss.

**Details der Prüfung:** Code in `lab/pruefung.py`, mit diesem Eintrag zusammen gepusht. Start am ersten Monatsende, an dem SPY, EFA, IEF, TLT und LQD 252 Tage Historie haben, Ende 29.12.2006. Weltaktien: halb USA, halb Rest. Auf den bekannten Jahren liefert der Prüfcode für alle drei Versionen dieselben Kurven wie die Fonds selbst.

## Ergebnis der Prüfung und Endversion (19.12.2026)

Geprüft vom 02.11.1992 bis 29.12.2006, einmal gelaufen, danach nichts geändert. Equity Alpha 3.0 und Core 1.0 wurden ohne Lab-Code unabhängig nachgerechnet und stimmen überein.

| Fonds | Sharpe Ratio 3.0 | 2.1 | 1.0 | Vergleich | Größter Verlust 3.0 | Endversion |
| --- | --- | --- | --- | --- | --- | --- |
| Preserve | 0,64 | 0,82 | 0,89 | 0,74 | 7,8 % | **1.0** |
| Core | 0,71 | 0,81 | 0,92 | 0,64 | 14,3 % | **1.0** |
| Equity Alpha | 0,72 | 0,63 | gibt es nicht | 0,55 | 30,8 % | **3.0** |
| Digital Assets (Mittel über neun fremde Coins) | 0,54 | gibt es nicht | 0,65 | 0,53 | nicht Teil des Urteils | **1.0** |

**Was das heißt:**

- In den bekannten Jahren lag 3.0 überall vorne oder gleichauf. In den ungesehenen Jahren gilt das nur noch für Equity Alpha. Bei den anderen dreien war ein Teil des Vorsprungs Überanpassung.
- Equity Alpha 3.0 brachte in der Prüfung 12,3 % pro Jahr, Weltaktien 10,7 %. Im Bootstrap liegt die Sharpe Ratio in 75 % der Verläufe vorne. Das ist ein gutes Zeichen, kein Beweis.

**Was gegen die Prüfung spricht:** Die Regeln von 1.0 stammen aus Papers, die diese alten Jahre zum Teil selbst genutzt haben. Das hilft 1.0. Von den vier Motoren in 3.0 fehlten anfangs zwei: Sektoren gibt es erst ab Ende 1999, Gold ab August 2001. Alte Indexfonds sind nur ein Ersatz, leerverkaufen konnte man sie nicht.

Das Urteil gilt trotzdem, weil es vorher feststand. **Die Endversion bleibt bis mindestens 31.12.2027 unverändert.** Alle anderen Versionen laufen im Journal weiter mit.

## Aktien-Duelle (festgeschrieben am 19.12.2026, vor der ersten Bewertung)

**Frage:** Wie viel Wachstum steckt im Preis, und wie oft haben Firmen dieser Größe das geschafft?

**Auswahl.** Zehn Kategorien, je ein Großer gegen einen Kleinen. Fünf Kategorien hat Lukas genannt (Medizin, Quantencomputer, KI, Rüstung, Basis-Tech), fünf kamen dazu: Chips, Cybersecurity, Strom und Netze, Industrie und Robotik, Konsum. Die Großen sind von Hand gewählte Marktführer. Die Kleinen wählt eine Regel: Aus drei bis fünf Kandidaten gewinnt der größte Börsenwert zwischen 0,3 und 5 Mrd. Dollar, sofern vier Geschäftsjahre vorliegen. Kandidaten stehen in `lab/aktien.py`. Das ist keine Aktienauswahl für einen Fonds und kein Backtest.

**Zahlen.** Umsatz, Cashflow und Bilanz der letzten zwölf Monate von Yahoo Finance, abgeglichen mit den Originalberichten der SEC, sobald die Kontaktadresse hinterlegt ist. Freier Cashflow = Cashflow aus dem Betrieb minus Investitionen minus Aktienlöhne. Aktienlöhne sind echte Kosten, weil sie die Aktionäre verwässern. Börsenwert mit verwässerter Aktienzahl. Firmenwert = Börsenwert plus Finanzschulden minus Cash und Wertpapiere. Pensionslasten fehlen.

**Eingepreistes Wachstum.** Gesucht wird das gleichbleibende Umsatzwachstum über zehn Jahre, bei dem der Barwert genau dem Firmenwert entspricht.

- Verlangte Rendite: Große 9,5 %, Kleine 11,5 %. Die 9,5 % entsprechen etwa dem zehnjährigen US-Zins plus der Risikoprämie von Damodaran (4,62 % am 1.12.2026). Der Aufschlag für Kleine ist unsere Setzung.
- Danach wächst die Firma ewig mit 2,5 %.
- Reife Marge: Median der eigenen Cashflow-Margen aus vier Jahren und den letzten zwölf Monaten, zwischen 5 und 35 %. Wer in weniger als drei von vier Jahren Geld verdient hat, bekommt die Marge des Großen seiner Kategorie, zwischen 10 und 20 %. Das ist wohlwollend.
- Die Marge gleitet in fünf Jahren vom heutigen auf den reifen Wert. Bei Verlusten läuft der heutige Verlust in Dollar über fünf Jahre aus.

**Ergänzt nach dem ersten Durchlauf, vor dem Einfrieren:**

- Datenfehler behoben: Umsatz und Cashflow kommen jetzt immer aus denselben zwölf Monaten und Geschäftsjahren. Aufgefallen durch den SEC-Abgleich bei Costco.
- Lücke in der Regel geschlossen: Ein Großer ohne drei gute Jahre bekommt 15 % als reife Marge. Das betrifft Eli Lilly.
- Gegenprobe ergänzt, weil die Margenannahme viel entscheidet: dasselbe Urteil noch einmal mit der heutigen Cashflow-Marge (höchstens 40 %), bei Verlusten mit der halben angenommenen Marge. Kippt das Urteil, zeigen wir das. Das Haupturteil bleibt das nach der ursprünglichen Regel.
- Nach dieser ersten Auswahl bleiben die zehn Paare fest.
- Datenfehler behoben: Fehlt bei Yahoo das operative Ergebnis der letzten zwölf Monate, zählt die operative Marge des letzten Geschäftsjahres. Vorher stand dort still eine Null (Costco, Qualität 4 statt 5). Das Urteil blieb gleich.

**Ergänzt nach dem Einfrieren, nur Darstellung:** „Im Duell vorn“ ist, wer im mittleren Fall mehr Wert pro Dollar Börsenwert hat. Die Regler in der App ändern nur die Ansicht. Eingefroren sind die Werte in `thesen/`.

**Grundrate.** Anteil der Firmen ähnlicher Größe, die zehn Jahre lang real mindestens so schnell gewachsen sind. Quelle: Mauboussin, Callahan, Majd (2016), The Base Rate Book, tausend größte Firmen der Welt je Jahr, 1950 bis 2015. Umsatz auf Dollar von 2015 umgerechnet (geteilt durch 1,4), Inflation 2,5 %. Innerhalb eines Bereichs gleichmäßig verteilt. Die Quelle enthält nur Firmen, die zehn Jahre überlebt haben. Für Kleine ist die Rate deshalb eher zu freundlich.

**Drei Szenarien.** Startwachstum ist der Schnitt aus drei Jahren und dem letzten Quartal gegen das Vorjahr, zwischen 0 und 40 %. Es sinkt gleichmäßig auf 2,5 % im zehnten Jahr.

- Vorsichtig: halbes Startwachstum, drei Viertel der reifen Marge.
- Mitte: Startwachstum und reife Marge.
- Gut: anderthalbfaches Startwachstum (höchstens 60 %), fünf Viertel der reifen Marge (höchstens 40 %).

**Urteil.** Börsenwert unter dem vorsichtigen Wert: günstig. Bis zur Mitte: fair. Bis zum guten Wert: ambitioniert. Darüber: viel Hoffnung.

**Qualität, fünf Ja-Nein-Fragen.** Freier Cashflow nach Aktienlöhnen positiv. Rendite aufs eingesetzte Kapital über der verlangten Rendite. Operative Marge nicht schlechter als vor drei Jahren. Nettoschulden höchstens zweimal EBITDA. Aktienzahl wächst höchstens 1 % pro Jahr.

**Nachkontrolle.** Die Bewertung vom Starttag wird in `thesen/` eingefroren und nie geändert. Nach sechs und zwölf Monaten vergleichen wir: Liegt der Umsatz unter dem vorsichtigen Pfad, ist die These widerlegt.

**Was schon bekannt war:** Welche Branchen gerade teuer sind und dass Quantenfirmen kaum Umsatz haben. Keine einzige dieser Bewertungen wurde vorher gerechnet.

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
