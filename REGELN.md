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

## Zweite Paper-Runde (festgeschrieben in der Nacht auf den 20.12.2026, vor der ersten Rechnung)

Elf Such-Agents haben rund 60 Papers gesichtet, fünfzehn Fragen kommen ins Labor. Für alle gilt:

- Rechnung auf GitHub (`lab/studien/`), Rohdaten bleiben draußen. Kurse von Yahoo bis zum letzten Handelstag vor der Rechnung.
- Wo nichts anderes steht: Signal zum Monatsschluss, Handel zum Schluss des nächsten Handelstags, 10 bp Kosten je Seite, Kredit kostet T-Bills plus 0,5 % pro Jahr, Cash bringt T-Bills.
- „Hält“, „Teils“ und „Kippt“ beziehen sich auf die Aussage des Papers, nicht darauf, ob uns das Ergebnis gefällt.
- Nach dem ersten Lauf mit echten Daten werden nur Fehler behoben. Jede solche Änderung steht unten bei „Nachträge“.
- Die Fonds bleiben unverändert. Ein „Hält“ macht eine Methode höchstens zum Kandidaten für 2028.

### 1. Verfall: Verschwinden Börsentricks nach der Veröffentlichung? (`verfall`)

McLean, Pontiff (2016). Daten: Open Source Asset Pricing, Ausgabe Oktober 2026, Long-Short-Renditen der Originalbauweise.

- Nur Signale der Klasse „Predictor“, bis Ende 2015 veröffentlicht, mit mindestens 60 Monaten in der Originalstichprobe und 60 im Testfenster.
- Originalzeit: `SampleStartYear` bis `SampleEndYear`. Testfenster: März 2016 bis Dezember 2025.
- Rückgang = 1 − Mittel der Testrenditen ÷ Mittel der Originalrenditen, jedes Signal zählt gleich.
- Unsicherheit: 10.000 Block-Bootstraps über Kalendermonate (Blöcke im Mittel 12 Monate), Originalzeit und Testfenster getrennt gezogen.
- **Hält:** Rückgang mindestens 50 % und 95-%-Intervall ganz über null. **Kippt:** Rückgang unter 25 %. **Teils:** dazwischen.
- Nur zur Ansicht: Zeit zwischen Stichprobe und Veröffentlichung, Verteilung über die Signale, wertgewichtete Dezile.
- Schon bekannt: Faktoren sind seit 2005 insgesamt schwach. Nicht blind.

### 2. Kredit: Schlägt ein gemischtes Depot auf Kredit 100 % Aktien? (`kredit`)

Asness (1996) gegen Anarkulova, Cederburg, O'Doherty (2023).

- K: 93 % VFINX, 62 % VFITX, −55 % Cash, monatlich zurück auf Quote. A: 100 % VFINX. Die 155 % stammen aus dem alten Paper und werden nie angepasst.
- Hauptfenster 1997 bis heute. Zweites Fenster ab 01.06.2021, nach dem letzten gelesenen Update.
- **Hält:** K hat im Hauptfenster mehr Rendite **und** den kleineren größten Verlust **und** im zweiten Fenster mehr Rendite. **Kippt:** K hat im Hauptfenster weniger Rendite. **Teils:** dazwischen.
- Nur zur Ansicht: andere Kreditzinsen, 60/40 ohne Kredit, Bootstrap.
- Schon bekannt: Bis 2021 lag K vorne. 2022 fielen Aktien und Anleihen zusammen.

### 3. Nacht: Verdient man mit US-Aktien nur nachts? (`nacht`)

Haghani, Ragulin, Dewey (2022).

- SPY, bereinigte Eröffnung und Schluss. Nacht = Schluss bis Eröffnung, Tag = Eröffnung bis Schluss.
- Testfenster ab 01.07.2022. A: Mittlere Nachtrendite höher als mittlere Tagrendite? B: Hat „nur nachts“ nach 1 bp je Trade eine höhere Sharpe Ratio als Halten?
- **Hält:** A und B. **Teils:** nur A. **Kippt:** A nein.
- Nur zur Ansicht: 0 und 10 bp, dieselbe Frage für QQQ, IWM, DIA und neun Sektoren, die Zeit 1993 bis Juni 2022.
- Schon bekannt: Zwei Nacht-ETFs haben 2023 nach schwachem Ergebnis geschlossen. Das erste Testjahr ist nicht blind.

### 4. Hebel: Bringt ein 2x-ETF über fünf Jahre meist weniger als der einfache? (`hebel`)

Avellaneda, Zhang (2009).

- Paare SSO/SPY, QLD/QQQ, DDM/DIA, MVV/MDY, UWM/IWM. Alle Fünf-Jahres-Fenster mit Start am Monatsende ab Juni 2009.
- Maß: Anteil der Fenster, in denen der 2x-ETF weniger brachte. Entscheidend ist der Median der fünf Paare.
- **Hält** (Warnung stimmt): ab 50 %. **Teils:** 25 bis 50 %. **Kippt:** unter 25 %.
- Nur zur Ansicht: Trefferfehler der Formel aus dem Paper, größter Verlust, seit 1926 nachgebaut mit dem US-Markt von Ken French.
- Für die Aktienseite: Hürde = Geldmarktzins + Gebühr ÷ (Hebel − 1) + Hebel ÷ 2 × Schwankung², als Log-Rendite. Gebühr 0,9 %.
- Schon bekannt: US-Aktien sind seit 2009 stark gestiegen. „Kippt“ heißt deshalb nicht „gefahrlos“.

### 5. Bitcoin: Macht eine Prise Bitcoin das 60/40-Depot besser? (`bitcoin`)

Brière, Oosterlinck, Szafarz (2015).

- Basis: 60 % SPY, 40 % IEF. Mischung: 97 % Basis, 3 % Bitcoin (Zahl aus dem Paper). Monatlich zurück auf Quote, Bitcoin kostet 25 bp je Seite.
- Testfenster 04.01.2016 bis heute, zweite Hälfte ab 01.01.2021.
- **Hält:** Sharpe Ratio mit 3 % höher über alles **und** ab 2021, und der größte Verlust höchstens 1 Prozentpunkt tiefer. **Kippt:** Sharpe Ratio über alles nicht höher. **Teils:** dazwischen.
- Nur zur Ansicht: 1, 5 und 10 %, Risikoanteil, Korrelation, nötige Mindestrendite von Bitcoin, Anteil der Drei-Jahres-Fenster mit Gewinn.
- Schon bekannt: Bitcoin ist seit 2016 stark gestiegen. Offen ist vor allem die Zeit ab 2021.

### 6. Vorlauf: Kann man den Umschichtungen der großen Fonds vorauslaufen? (`vorlauf`)

Harvey, Mazzoleni, Melone (2025). Formeln am Original geprüft. T ist der letzte Handelstag des Monats, Rs und Rb sind die Tagesrenditen von Aktien und Anleihen, D(w) = w(1+Rs) ÷ [w(1+Rs) + (1−w)(1+Rb)].

- Schwelle: Für δ = 0 bis 2,5 % in Schritten von 0,1 % je ein Depot. Start jeden Tag bei 60 %, wenn das Vortagesgewicht mindestens δ daneben lag, sonst beim Vortagesgewicht. Signal S = Mittel aller 26 Gewichte nach der Tagesbewegung minus 60 %. Bein 1 = −S ÷ 1,5 %.
- Kalender: Zurück auf 60 % nur nach dem letzten Handelstag des Monats. Signal C = Gewicht minus 60 %. Bein 2 = −Vorzeichen(C) an den Tagen T−4 bis T, am ersten Handelstag des neuen Monats +Vorzeichen(C an T−4), sonst null.
- Position = Mittel beider Beine. Gewinn am nächsten Tag = Position × (Rs − Rb).

- SPY und IEF. Zwei Ausführungen: (a) zum Schluss des Signaltags wie im Paper, (b) einen Tag später. Das Urteil zählt für (a), weil der Effekt nur Tage lebt.
- Testfenster ab 01.04.2025. Nebenfenster ab 20.03.2023, nach dem Datenende des Papers.
- **Hält:** Sharpe Ratio vor Kosten über 0,5 **und** Rendite nach Kosten (10 bp je Seite auf beiden Beinen) über null. **Teils:** vor Kosten über null, aber eine Hürde gerissen. **Kippt:** vor Kosten null oder weniger.
- Schwäche: 1,7 Jahre beweisen wenig, selbst bei einem echten Effekt.
- Schon bekannt: eine Überschlagsrechnung zu den Kosten (rund 9 % pro Jahr). Und das Paper selbst schreibt in einer Fußnote, der Effekt sei bis 2025 eher stärker geworden.

### 7. Versicherung: Schützen Put-Optionen besser als weniger Aktien? (`versicherung`)

Israelov (2019).

- Versichert: PPUT-Index der Cboe (S&P 500 plus monatlicher Put 5 % unter dem Kurs). Gegenseite: feste Quote S&P 500 mit Dividenden, Rest Cash, monatlich.
- Die Quote ist das Beta von PPUT aus den Tagesrenditen 2016 bis 2018 und bleibt fest.
- Testfenster ab 01.01.2019.
- **Hält** (weniger Aktien ist besser): mehr Rendite **und** kleinerer größter Verlust als PPUT. **Teils:** nur eines. **Kippt:** keines.
- Nur zur Ansicht: Anteil der Fenster von 21, 63, 126 und 252 Tagen mit kleinerem Verlust, die Krisen 2020 und 2022 einzeln.

### 8. Verwässerung: Schlagen Firmen mit Rückkäufen die, die ständig Aktien ausgeben? (`verwaesserung`)

Pontiff, Woodgate (2008). Daten: „Portfolios Formed on Net Share Issues“ und die 25 Portfolios nach Größe und NI von Ken French, wertgewichtet, monatlich. Die Seite wird nur als Ergebnis gezeigt, nie als Datenreihe.

- Juli 2008 bis Oktober 2026. Differenz: Firmen mit schrumpfender Aktienzahl (NI < 0) minus oberstes NI-Fünftel. t-Wert nach Newey-West mit 6 Lags.
- Groß = oberstes Größenfünftel, Klein = Mittel aus Größenfünftel 2 und 3.
- **Hält:** Differenz positiv mit t ≥ 2 und positiv bei Groß und Klein. **Kippt:** Differenz nicht positiv oder t unter 1. **Teils:** dazwischen.
- Folge für die Aktienseite: Bei „Kippt“ steht neben der fünften Qualitätsfrage, dass sie keinen Beleg mehr hat. Die Frage selbst bleibt, weil die Bewertungen eingefroren sind.
- Schon bekannt: Linnainmaa und Roberts fanden nach der Entdeckung fast nichts mehr.

### 9. Lotterie: Enttäuschen Aktien nach einem riesigen Tagessprung? (`lotterie`)

Bali, Cakici, Whitelaw (2011). Daten: Open Source Asset Pricing, Signal `MaxRet`.

- Januar 2012 bis Dezember 2025. A: ruhigstes minus wildestes Zehntel, wertgewichtet, alle Aktien. B: dasselbe ohne Kleinstfirmen (Börsenwert über dem 20-%-Punkt der NYSE). Positiv heißt: Das Paper hat recht.
- Vorab am Originalzeitraum bis 2005 prüfen, dass das Vorzeichen stimmt.
- **Hält:** A und B mit t ≥ 2. **Teils:** nur eines. **Kippt:** keines.
- Für die Aktienseite nur bei „Hält“ oder „Teils“: Hinweis bei Aktien im wildesten Zehntel. Nie eine Verschiebung der Zone.

### 10. Glück: Kann eine Formel vorher warnen, dass ein Rücktest nur Glück war? (`glueck`)

Bailey, Borwein, López de Prado, Zhu (2017).

- 36 Märkte des Labs (10 ETFs, 9 Sektoren, 17 Länder), je 57 einfache Regeln: 20 Schnitt-Regeln (1, 5, 10, 20 gegen 50, 100, 150, 200, 250 Tage), 6 Momentum-Regeln (21, 42, 63, 126, 189, 252), 4 Ausbruchsregeln (20, 55, 100, 200: über dem höchsten Schluss der letzten n Tage +1, unter dem tiefsten −1, sonst Position behalten), 6 Umkehr-Regeln (1, 2, 3, 5, 10, 21: gegen die letzte Bewegung), 21 Kalender-Regeln (nur am k-ten Handelstag des Monats investiert).
- Position +1 oder −1, Kalender 1 oder 0. Handel am nächsten Schluss, 10 bp je Seite. Kein Zins.
- Rückblick bis 31.12.2016, Test ab 01.01.2017. Je Markt: PBO nach CSCV mit 16 Blöcken im Rückblick. Sieger ist die Regel mit der höchsten Sharpe Ratio im Rückblick. Danach ihr Rang unter den 57 im Test (1 = beste, als Anteil 0 bis 1, hoch = gut).
- Maß: Rangkorrelation zwischen PBO und Rang im Test über die 36 Märkte. Vergleich: Rangkorrelation zwischen Sharpe Ratio des Siegers im Rückblick und Rang im Test.
- **Hält:** PBO-Korrelation höchstens −0,30 und im Betrag größer als beim Vergleich. **Teils:** nur eines davon. **Kippt:** keines.
- Teil B, das Lab selbst: Equity Alpha 3.0 mit allen 15 Kombinationen der vier Motoren und 1, 3 oder 6 Monaten Gedächtnis, also 45 Varianten. PBO bis 20 % heißt „unauffällig“, bis 40 % „unklar“, darüber „Warnlampe“. An der Endversion ändert das nichts.
- Schwäche: Von den 118 echten Versuchen zu 3.0 sind keine Renditereihen gespeichert. Das Gitter ist nachgebaut.

### 11. Rücksetzer: Lohnt es sich, mit dem Kaufen auf einen Rücksetzer zu warten? (`dip`)

Cao, Chong, Villalon, AQR (2025): „Hold the Dip“. Das Paper sagt Nein.

- 196 Varianten: Rücksetzer um 5, 10, 15 oder 20 % über 5, 10, 15, 21, 63, 126 oder 252 Handelstage, danach 21, 42, 63, 126, 252, 756 oder 1.260 Handelstage investiert, sonst T-Bills. Ein neues Signal startet die Uhr neu. Handel am nächsten Schluss, 10 bp.
- Neu ist hier der Markt, nicht die Zeit: 17 Länder-ETFs, die das Paper nicht rechnet, je ab Datenbeginn (Yahoo, frühestens 1996) bis heute.
- Je Land: Median der Differenz zur Sharpe Ratio von Halten, über alle Varianten mit mindestens einem Signal. Beide Seiten starten am 253. Handelstag.
- **Hält** (Warten lohnt nicht): Median unter null in mindestens 12 von 17 Ländern. **Teils:** 9 bis 11. **Kippt:** höchstens 8.
- Folge für die Aktienseite: Bei „Hält“ heißt keine Zone „Kaufzone“.

### 12. Ausdauer: Wächst eine Firma, die fünf Jahre schnell gewachsen ist, auch weiter schneller? (`ausdauer`)

Chan, Karceski, Lakonishok (2003). Daten: SEC, alle Firmen mit Jahresbericht (10-K), je Geschäftsjahr die zuerst eingereichte Zahl.

- Firmen mit mindestens 100 Mio. Dollar Umsatz im Startjahr, ohne Finanz, Immobilien und Versorger (SIC 4900 bis 4999, 6000 bis 6999).
- (a) Rangkorrelation des jährlichen Umsatzwachstums zwischen zwei benachbarten Fünf-Jahres-Fenstern: 2010–2015 gegen 2015–2020 und 2015–2020 gegen 2020–2025. Beide unter 0,30?
- (b) Anteil der Firmen, deren operatives Ergebnis fünf Jahre in Folge schneller wächst als der Median aller Firmen. Höchstens 4,7 % (Zufall 3,1 % mal 1,5)? Startjahre 2010 bis 2020 zusammen. Nur Firmen mit positivem Ergebnis im jeweiligen Vorjahr, sonst zählt das Jahr als „nicht darüber“.
- **Hält** (kaum Ausdauer): beides. **Teils:** eines. **Kippt:** keines.
- Verschwundene Firmen werden gezählt und gezeigt.

### 13. Margen: Verliert eine Firma mit sehr hoher Marge ihren Vorsprung in fünf Jahren? (`margen`)

Fama, French (2000) gegen Mauboussin, Callahan, Majd (2016). Gleiche Firmen und Daten wie bei 12.

- Marge = operatives Ergebnis ÷ Umsatz, gekappt beim 1. und 99. Perzentil. Startjahre 2010, 2015, 2020. Fünf gleich große Gruppen nach Marge.
- Restvorsprung = (Median der obersten Gruppe minus Median aller, fünf Jahre später) ÷ (dasselbe im Startjahr), Mittel der drei Startjahre.
- **Hält** (Wettbewerb frisst den Vorsprung): höchstens 35 %. **Teils:** 35 bis 65 %. **Kippt:** über 65 %.

### 14. Zone kurz: Stimmt eine 80-Prozent-Zone für einzelne Aktien? (`zone`)

Vorlage: Bollerslev, Hood, Huss, Pedersen (2018). Frage des Papers: Schätzt eine gemeinsame Formel für alle Aktien die Schwankung besser als eine eigene je Aktie?

**Daten.** Yahoo, Tageskurse ab 2005. Schwankung aus bereinigten Kursen, Zone für den nur um Splits bereinigten Schlusskurs. Zeilen mit unmöglichen Spannen fallen weg. Mindestens 250 Tage Historie. Firmen, die über einen Börsenmantel kamen, erst ab dem Zusammenschluss.

**Testaktien.** 60 Große und 60 Kleine, per Zufall (Startwert 20261219) aus den Mitgliederlisten von S&P 500 und S&P 600 nach dem letzten Wikipedia-Stand vor dem 01.06.2018. Fehlende Firmen werden gezählt, nicht ersetzt. Unsere 20 laufen mit, zählen aber nicht.

**Tagesvarianz.** Nachtsprung² + 0,5 × (Hoch − Tief)² − 0,3863 × (Schluss − Eröffnung)², logarithmiert, mindestens 1e-8. Je Aktie mal (bisherige Summe der quadrierten Tagesrenditen ÷ bisherige Summe dieser Varianz), ohne Quartalstage.

**Quartalstage.** Reaktionstag = erster Handelstag, an dem der Markt die Zahlen kennt (SEC-Meldung 8-K mit Punkt 2.02, nach 16 Uhr New York zählt der nächste Tag). An diesen Tagen ersetzt der Schnitt der fünf Tage davor die Tagesvarianz. Faktor je Aktie: (n × eigenes Mittel + 8 × Mittel aller Aktien) ÷ (n + 8) aus quadrierter Rendite am Reaktionstag ÷ Tagesvarianz vom Vortag (Schnitt fünf Tage), gekappt bei 50, nur vergangene Termine. Künftige Termine kennt der Test nicht: Er nimmt den Reaktionstag aus dem Vorjahr plus 364 Tage, gleich verteilt auf ±3 Handelstage. n_E ist der Anteil davon im Fenster.

**Formel.** LR = Mittel aller bisherigen Varianzen. Vier gleitende Mittel mit Schwerpunkt 1, 5, 25 und 125 Tagen (Glättung 1 ÷ (1 + Schwerpunkt)), dazu als Marktfaktor das Fünf-Tage-Mittel des Medians von Varianz ÷ LR über alle Aktien. Alles als Logarithmus des Verhältnisses zu LR. Kleinste Quadrate über alle Aktien gemeinsam, je Horizont (5, 21, 63 Tage), alle 21 Handelstage neu, nur abgeschlossene Fenster. Fensterschwankung S = Wurzel aus Prognose × LR × (Tage − n_E + n_E × Faktor).

**Grenzen.** Vergangene Fehler z = Log-Rendite ÷ S über alle Aktien, höchstens die letzten 2.520 Tage, nur beendete Fenster, in drei gleich großen Gruppen nach S je Tag (ruhig, mittel, wild). Zone = Kurs × exp(10-%- und 90-%-Quantil von z × S). Keine Richtungsannahme.

**Vergleich.** Taschenrechner: Kurs × exp(±1,2816 × Standardabweichung der letzten 63 Tagesrenditen × Wurzel der Tage). Eigene Historie: 10-%- und 90-%-Quantil der nicht überlappenden Renditen aus 1.250 Tagen.

**Messung.** Jeden Freitag vom 01.06.2018 bis zum letzten beendeten Fenster. Trefferquote und Winkler-Score (Breite + 10 × Abstand zur Zone, in Log-Renditen, geteilt durch Wurzel aus LR × Tage). Block-Bootstrap über Wochen, alle Aktien einer Woche zusammen, Blöcke im Mittel 13 Wochen (63 Tage: 26).

**Urteil zur Zone.**
- Erlaubte Trefferquote: 78 bis 82 % bei 5 Tagen, 77 bis 83 % bei 21, 75 bis 85 % bei 63.
- **Hält:** alle drei im Band **und** Winkler-Score bei 21 Tagen in mindestens 95 % der Bootstraps besser als der Taschenrechner **und** im Mittel nie schlechter als beide Vergleiche. **Kippt:** Trefferquote bei 21 Tagen außerhalb **oder** Winkler-Score bei 21 Tagen schlechter als der Taschenrechner. **Teils:** dazwischen.
- Folge: Bei „Kippt“ zeigt die App die Taschenrechner-Zone und sagt das dazu. Bei „Teils“ nur Horizonte im Band.

**Urteil zum Paper** (21 Tage, Verlustmaß QLIKE): **Hält:** gemeinsame Formel besser als die Formel je Aktie **und** als die Schwankung der letzten 63 Tage. **Teils:** nur eines. **Kippt:** keines.

### 15. Zone lang: Eine Werte-Spanne aus 20.000 Zukünften (`langfrist`)

Vorlagen: Base Rate Book (2016), Nissim (2023), Bottazzi und andere (2020). Alle Einzelheiten stehen in `research/langfrist/METHODE.md`, im selben Commit festgeschrieben.

- Wachstum kommt aus der Grundrate der Größenklasse, die eigene Vergangenheit verschiebt nur wenig (ρ = 0,25). Margen laufen zum Normalwert zurück. Wachstum kostet Kapital.
- **Eichtest** an allen Firmen aus Studie 12 mit positiver Marge, Startjahre 2010 und 2015, Blick zehn Jahre (2015: bis 2025). Maß 1: Anteil der echten Werte zwischen 10. und 90. Perzentil, Soll 80 %, für Umsatz und Marge. Maß 2: CRPS beim Umsatz gegen A (eigenes Wachstum läuft aus, wie im mittleren Fall der App) und B (reine Grundrate).
- **Hält:** Trefferquote 72 bis 88 % bei Umsatz und Marge in beiden Startjahren **und** CRPS besser als A und B. **Kippt:** CRPS nicht besser als A. **Teils:** dazwischen.
- Bei „Kippt“ kommt die Zone nicht in die App. Bei „Teils“ kommt sie mit dem Hinweis, was nicht stimmt. Die Bewertungen in `thesen/` bleiben unberührt.
- Nicht testbar: ob die Zonen Rendite vorhersagen. Dafür gibt es seit 2009 höchstens anderthalb unabhängige Jahrzehnte.
- Schon bekannt: die heutigen Bewertungen der 20 Aktien. Die neue Methode lief vorher nur auf erfundenen Firmen.
- **Klargestellt am 20.12.2026 vor dem Eichtest:** „Große“ im Sinn der Methode sind Firmen ab 5 Mrd. Dollar Umsatz. Die Methode nannte keine Grenze, nur so passt ihre Probelauf-Tabelle.

### Nachträge

- Nr. 8, 1, 9, 3, 11: Nach dem ersten Lauf nur Hinweistexte, Autorennamen und eine Einheit in der Nebenanzeige korrigiert. Alle Urteile und Zahlen blieben gleich.
- Nr. 14: Die Wikipedia-Liste des S&P 600 gibt es erst seit dem 27.08.2018. Genommen wurde der erste vollständige Stand vom 29.08.2018, ohne die 400 mittleren Firmen. Entschieden vor der ersten Rechnung.
- Nr. 14: Verlustmaß zum Paper einmal auf das Niveau der echten Schwankung gebracht, Faktor nur aus der Zeit vor dem Test. Stand im Dossier, nicht in der Regel. Ohne ihn liegen gemeinsame und eigene Formel praktisch gleichauf: Im Lab bleibt es knapp bei „Teils“, in der unabhängigen Nachrechnung wird „Hält“ daraus. Das Urteil zum Paper ist also ein Patt, das Urteil zur Zone hängt nicht daran.
- Nr. 15: Die Regel sagt nicht, wie breit Vergleich A streut. Genommen: die Streuung der Grundrate, so verschoben, dass ihr Mittelwert passt. Festgelegt vor dem Lauf. Das ist die strengste von drei Lesarten, mit den beiden anderen (um den Median, oder nur ein Punkt) schneidet A schlechter ab.
- Nr. 12, 13, 15: Nach der unabhängigen Nachrechnung einen Codefehler im SEC-Lader behoben. Sortieren und Entdoppeln der Nachfolgefirmen standen hinter einem Kommentarzeichen, dadurch fehlte Broadcom 2009 bis 2013. Die Zahlen ändern sich ab der dritten Stelle, die Urteile nicht.
- Nr. 12: „Dauerhaft profitabel“ prüft jetzt alle sechs Jahre statt fünf. Dazu neu der faire Zufallswert, weil Verlustjahre nie über dem Median zählen und 3,1 % deshalb zu hoch gegriffen ist. Nr. 13: Rangkorrelation und Abstieg aus der obersten Gruppe ergänzt. Alles nur zur Ansicht.
- Nr. 12 bis 15: Alle Urteile von einem zweiten Agent ohne den Rechencode des Labs bestätigt.
- Nr. 2, 5, 6: Nach dem ersten Lauf nur Zusatzzahlen ergänzt (Sharpe Ratio aus Tagesrenditen, weil das Paper so rechnet).
- Nr. 11: Die Regel war fast nicht zu verfehlen. In simulierten Märkten ohne jedes Muster lag der Median je nach Annahme in 83 bis 93 % der Fälle unter null, weil jede Variante seltener investiert ist (`research/dip/zufall.py`). „Hält“ heißt deshalb: Warten kostet Zeit im Markt. Es heißt nicht, dass Rücksetzer schlechte Einstiege sind.
- **Gegenrechnung:** Zwei getrennte Prüfer haben die Studien 1 bis 11 nur nach diesen Regeln und ohne den Lab-Code neu programmiert. Alle elf Urteile sind gleich, kein Rechenfehler. Bei Nr. 10 hängt „Teils“ am Handelstag: Mit Kalender-Regeln einen Tag später oder Handel am Signalschluss läge die Korrelation bei −0,30 beziehungsweise −0,28.
- Nr. 9: Die Gruppe „alle Aktien“ enthält 2025 rund 10.100 Papiere, vermutlich auch ETFs und Fonds.
- Nr. 10: Auf reinen Zufallskursen liefern die 57 Regeln im Mittel 23 % PBO, nicht 50 %, weil Kosten und Aufwärtsdrang sie sortieren.
- **Faktencheck der fremden Zahlen** (20.12.2026, nach dem Blog-Start): Die Kernzahlen aus den Papers stimmen. Ein echter Fehler kam heraus, bei Nr. 15: Für große Firmen standen die Branchenmargen vor Steuern in der Rechnung, die Margen der Firmen nach Steuern. `METHODE.md` nennt den fehlenden Faktor 0,79. Behoben als Langfrist 1.1, Eichtest neu gerechnet. Die Zehn-Jahres-Zonen in `zonen/2026-12-18.json` tragen noch den alten Wert. Die Datei bleibt, die Nachkontrolle benutzt daraus nur `umsatz_jahr1`, und der hängt nicht an der Marge.
- Nr. 8: Linnainmaa und Roberts messen ab dem Ende der Originaldaten (2004), nicht ab der Veröffentlichung.
- Nr. 10: Ein Sieger genau auf dem mittleren Platz zählt bei uns nicht als überangepasst. Das Paper lässt den Fall offen. Die Stufen 20 und 40 % sind unsere, üblich sind laut Paper 5 %.

## Zielzonen in der App (festgeschrieben am 20.12.2026, vor der ersten abgelaufenen Zone)

- Kurz: Zone 1.0 aus Studie 14, unverändert, für 5, 21 und 63 Handelstage. Lang: Langfrist-Zone aus Studie 15 mit dem Hinweis, was im Test nicht gestimmt hat.
- Jeden Samstag rechnet `lab/zonen.py` alles neu und legt die Zonen in `zonen/<Stand>.json` ab. Dateien dort werden nie geändert oder gelöscht.
- Fehlt ein Kurs oder springt einer in den letzten fünf Tagen um mehr als rund 90 % nach oben oder 48 % nach unten, bricht der Lauf ab. Dann wird von Hand geprüft, ob es ein vergessener Aktiensplit ist.
- Nachkontrolle: Ein Treffer ist, wenn der nur um Splits bereinigte Schlusskurs nach genau 5, 21 oder 63 Handelstagen in der eingefrorenen Zone liegt. Gezählt wird auch die Faustformel zum Vergleich.
- Die Fenster überlappen, und die 20 Aktien laufen oft gemeinsam. Eine Aussage zur Trefferquote gibt es deshalb frühestens nach einem Jahr. Grenze dann wie in Studie 14: Monatszone zwischen 70 und 90 % (breiter, weil nur 20 Aktien).
- Nachkontrolle lang: `umsatz_jahr1` gegen den echten Umsatz, zusammen mit den Thesen am 18.12.2027.
- Die Zonen ändern nichts an `thesen/` und nichts an den Fonds.
- Seit 1.1 (20.12.2026) rechnet die lange Zone die Branchenmarge großer Firmen nach Steuern.

## Dritte Paper-Runde

### 16. Private Equity: Kann man es mit billigen Aktien und Kredit nachbauen? (`pe`)

Festgeschrieben am 20.12.2026 vor der ersten Rechnung. Stafford (2022), gelesen in der NBER-Fassung vom März 2016 mit Daten bis Juni 2015. Seine Aussage: Private-Equity-Fonds bringen weniger als ein Depot aus kleinen, billigen Börsenfirmen auf Kredit.

**Nachbau, für beide Fassungen gleich.** Alles in Monatsschritten.
- 48 Tranchen: Am Ende jedes Monats wird für Eigenkapital × 2,0 ÷ 48 gekauft. Jede Tranche läuft 48 Monate mit der Monatsrendite ihres Korbs, dann wird sie verkauft. Dazwischen wird nichts angepasst, der Einsatz schwankt also.
- Ablauf am Monatsende: Renditen und Zinsen buchen, alte Tranche verkaufen, Eigenkapital messen, neue kaufen. Schulden kosten T-Bill plus 0,5 % pro Jahr, Guthaben bringt T-Bill (RF von Ken French). Erster Kauf Ende Dezember 2011 mit Eigenkapital 1, damit das Depot Ende 2015 voll ist.
- Fällt das Eigenkapital an einem Monatsende auf null oder darunter, ist alles weg. Die Fassung hat dann nicht bestanden.

**Zwei Körbe**
- A, nah am Paper: Open Source Asset Pricing, Signal `EntMult` (Firmenwert geteilt durch EBITDA), Mittel der drei billigsten Zehntel, gleich gewichtet. Kosten 0,5 % je Kauf und Verkauf. Gleich gewichtete Monatsportfolios aus Kleinstfirmen rechnen sich etwas zu schön. Das hilft dem Paper und bleibt so.
- B, wirklich kaufbar: der ETF IJS (S&P SmallCap 600 Value), mit Dividenden. Kosten 0,1 %.

**Messlatte.** Januar 2016 bis Dezember 2025. Laut Cambridge Associates brachten US-Private-Equity-Fonds in diesen zehn Jahren 15,2 % pro Jahr nach Gebühren. Dieselben Ein- und Auszahlungen im S&P 500 brachten 15,1 %. Weil die 15,2 % ein interner Zinsfuß sind, vergleichen wir nur den Vorsprung: Die Messlatte ist die Rendite des S&P 500 mit Dividenden plus 0,1 Punkte.

- **Hält:** A und B erreichen die Messlatte. **Teils:** nur eine Fassung. **Kippt:** keine.
- Nur zur Ansicht, zählt nicht: dieselben Depots zum Kaufpreis gebucht (Tranchen stehen mit ihrem Kaufbetrag im Buch, Gewinn erst beim Verkauf), dazu der S&P 500 ohne Kredit in beiden Buchungen. Schwankung, größter Verlust, Beta. Einsatz 1,0 / 1,25 / 1,5 / 1,75 / 2,0 / 2,5. Korb A nach Börsenwert gewichtet. Monate mit Einsatz über 4, weil dann das Eigenkapital unter 25 % liegt. Anteil der Block-Bootstraps (12 Monate, 10.000 Züge), in denen der Nachbau die Messlatte schafft. Das erste Halbjahr 2022 gegen die gemeldeten −5,3 % der Fonds.
- Gegenprobe am Original: Korb A ohne Kosten und ohne Zinsaufschlag, April 1986 bis Juni 2015, erster Kauf Ende März 1982. Paper: 15,5 % pro Jahr über T-Bills mit Zinseszins, Schwankung 36,7 %, größter Verlust 89,9 %, Beta 1,91. Zum Kaufpreis gebucht Schwankung 12,2 %, größter Verlust 17,6 %, Beta rund null.
- **Nicht blind:** Bekannt war, dass kleine Aktien in dem Zeitraum hinten lagen (Cambridge Associates nennt 9,9 % für den Russell 2000 mit denselben Zahlungen) und dass ein anderer Nachbau seit 2015 schwächelte (Rabener 2020). Ein „Kippt“ ist wahrscheinlich. Gerechnet war von A und B noch nichts.
- Folge: Bei „Hält“ ein Kandidat für den Vergleich ab 2028. Sonst kommt nichts in einen Fonds. In jedem Fall gilt: Wo das Lab Private Equity zeigt, nie mit der gemeldeten Schwankung allein.
- Stärkste Gegenseite: Ang, Chen, Goetzmann, Phalippou (2018) finden einen Teil der Rendite, den börsengehandelte Faktoren nicht abdecken. Akers, Arya (Morningstar und PitchBook, 2025) sehen große Buyout-Fonds vor gehebelten kleinen Aktien.

**Nachträge zu Nr. 16** (20.12.2026, nach dem ersten Lauf)
- Ergebnis: „Teils“. A schafft 19,5 %, B 14,85 %, die Messlatte liegt bei 14,92 %. Ein zweiter Agent kam ohne den Lab-Code auf dieselben Zahlen.
- B scheitert an 0,07 Punkten. Ohne Handelskosten (14,94 %) oder mit dem ETF SLYV auf denselben Index (14,98 %) hätte B bestanden, das Urteil wäre „Hält“. Wird der Einsatz jeden Monat auf 2,0 zurückgestellt, verfehlen A und B die Messlatte, das Urteil wäre „Kippt“. Es bleibt bei der Regel von oben, weil das Paper die Tranchen liegen lässt.
- Gegenprobe am Original: Korb A ist im Februar 2009 pleite, im Paper blieben rund 10 % übrig. Mit monatlich nachgestelltem Einsatz passt das Risiko zum Paper (Schwankung 35,5 %, größter Verlust 86,8 %, Beta 1,88), die Rendite liegt aber 9 Punkte zu hoch. Korb A ist also kein treuer Nachbau, sondern rechnet sich zu gut.
- Nach dem ersten Lauf ergänzt, nur zur Ansicht: S&P 500 mit demselben Einsatz (24,5 % pro Jahr), nachgestellter Einsatz, Tagesverlust von B, B ohne Kosten und mit SLYV.

### 17. Technik: Dreht der Kurs an Elliott- und Haltezonen öfter als an Zufallszonen? (`technik`)

Festgeschrieben am 20.12.2026 vor der ersten Rechnung. Lukas möchte je Aktie eine Kauf- und eine Verkaufszone aus der Charttechnik, mit Unsicherheit. Drei Verfahren liefern Zonen oder Warnungen, alle nach festen Regeln und ohne Augenmaß. Geprüft wird gegen Zufall, so wie Osler (2000) es mit den Linien von sechs Devisenhäusern tat: Dort drehte der Kurs in 60,8 % der Fälle, an zufälligen Linien in 56,2 %.

**Daten.** Dieselben 85 zufällig gezogenen Testaktien wie in Nr. 14, mit derselben Säuberung. Dazu laufen unsere 20 Aktien mit, sie zählen nicht für das Urteil. Kurse nur um Splits bereinigt, nicht um Dividenden, weil man Charts so liest. Alle Rechnungen mit logarithmierten Kursen. Zonen entstehen am letzten Handelstag jeder Woche ab 1.6.2018, nur aus Kursen bis zu diesem Tag, solange danach noch 126 Handelstage folgen. Eine Aktie braucht 252 Tage Historie.

**Maß.** Eine Monatsbewegung d ist die Standardabweichung der letzten 63 Tagesrenditen mal Wurzel 21. Eine Zone ist 0,3 d breit, 0,15 d auf jeder Seite ihrer Mitte. Naher Rand heißt der Rand, den der Kurs zuerst erreicht. Er muss 0,25 bis 3 d vom Schlusskurs entfernt sein. Kaufzonen liegen darunter, Verkaufszonen darüber.

**Wendepunkte (ZigZag).** Über die letzten 504 Tage mit Tageshoch und Tagestief. Ein Hoch gilt als bestätigt, sobald ein späteres Tagestief um die Schwelle darunter liegt, ein Tief umgekehrt. Am Anfang zählt, was zuerst kommt. Macht ein Tag ein neues Extrem, wird an diesem Tag keine Umkehr geprüft.

**Verfahren 1: Elliott.** Schwellen 2,0 d, dann 1,4 d, dann 1,0 d. Aufwärtszählung aus den letzten bestätigten Wendepunkten P0 (Tief), P1 (Hoch) und so weiter, W1 = P1 − P0, W3 = P3 − P2, W5 = P5 − P4. Regeln: P2 über P0, P3 über P1, P4 über P1, P5 über P3, Welle 3 nicht kürzer als Welle 1 und 5 zugleich. „Läuft“ heißt: seit dem letzten bestätigten Punkt, das bisherige Extrem dort darf keine Regel verletzen.
- Sechs Punkte, nach Welle 5: Kaufzone Mitte P4.
- Fünf Punkte, Welle 5 läuft: Verkaufszone Mitte P4 + W1, höchstens P4 + W3.
- Vier Punkte, Welle 4 läuft: Kaufzone Mitte P3 − 0,382 W3, nur wenn sie über P1 liegt. Verkaufszone Mitte dieser Kaufzone + W1.
- Drei Punkte, Welle 3 läuft: Verkaufszone Mitte P2 + 1,618 W1.
- Zwei Punkte, Welle 2 läuft: Kaufzone Mitte P1 − 0,559 W1 (Mitte aus 50 und 61,8 %). Verkaufszone Mitte dieser Kaufzone + 1,618 W1.
- Abwärtszählung genau gespiegelt, Kauf und Verkauf vertauscht.
- Auswahl je Seite: größte Schwelle zuerst, darin die Zählung mit den meisten Punkten. Die erste Zone, die den Abstand einhält, gewinnt. Hat der Kurs den nahen Rand seit dem letzten bestätigten Punkt schon berührt, zählt die Zone nicht.

**Verfahren 2: Haltezonen.** Nach Garzarelli und anderen (2014): Wo der Kurs schon öfter gedreht hat, soll er wieder drehen. Bestätigte Wendepunkte bei Schwelle 1,0 d, Hochs und Tiefs zusammen. Um jeden Punkt werden alle Punkte im Abstand bis 0,15 d gesammelt, ihr Mittel ist die Mitte der Zone. Nötig sind mindestens zwei. Je Seite gewinnt die Zone mit den meisten Punkten, bei Gleichstand die nähere.

**Verfahren 3: Blasen-Formel (LPPLS).** Nach Shu und Zhu (2019) und der Gruppe um Sornette. Die Formel ln p = A + B(tc−t)^m + C1(tc−t)^m cos(ω ln(tc−t)) + C2(tc−t)^m sin(ω ln(tc−t)) sucht einen Anstieg, der sich immer schneller beschleunigt und dabei schwingt.
- 26 Fenster von 125 bis 750 Handelstagen in Schritten von 25, alle enden am Stichtag t2. Raster: tc = t2 + f × Fensterlänge mit f = 0,01/0,04/0,08/0,12/0,16/0,20/0,26/0,33, m = 0,1/0,3/0,5/0,7/0,9, ω = 2 bis 25 in Einerschritten, dazu 30/40/50. Rest durch kleinste Quadrate. Es zählt das beste Rasterfeld mit m|B| ÷ (ω Wurzel(C1²+C2²)) ≥ 1, die Schwingung bleibt also kleiner als der Anstieg. Diese Grenze gilt schon bei der Suche, wie im Paper.
- Ein Fenster schlägt an, wenn f ≤ 0,20, ω ≤ 25, (ω/π) ln((tc−t1)/(tc−t2)) ≥ 2,5, größter Fehler höchstens 15 % des Kurses und die Reste zur Null zurückkehren (Dickey-Fuller ohne Konstante, t ≤ −1,62). Der Lomb-Test des Papers fehlt. B < 0 ist eine Blase nach oben, B > 0 ein Absturz, der sich beschleunigt.
- Wert = Anteil der vorhandenen Fenster, die anschlagen. Mindestens zehn Fenster nötig. Alarm, wenn der Wert die Grenze erreicht, die von Juni 2014 bis Mai 2018 in 5 % der Aktienwochen erreicht wurde, aber mindestens zwei Fenster. Grenzen für oben und unten getrennt.

**Was als Drehung zählt.** Berührt: In den nächsten 63 Handelstagen erreicht das Tagestief den nahen Rand der Kaufzone (Tageshoch bei der Verkaufszone). Danach zählen Schlusskurse ab dem Tag der Berührung, höchstens 63 Tage. Gedreht: Der Kurs schließt zuerst mindestens 1 d auf der richtigen Seite des nahen Rands. Gebrochen: zuerst 1 d auf der falschen. Passiert beides nicht, entscheidet der letzte Schlusskurs. Reiner Zufall ohne Trend ergibt 50 %.

**Zufallszonen.** Für jedes Verfahren und jede Seite werden die Abstände der nahen Ränder in d zwischen allen Aktienwochen vertauscht, 100-mal. So bleiben Aktien, Wochen und Abstände gleich, nur passt die Linie nicht mehr zum Chart. Bei der Blasen-Formel gibt es keine Linie: Dort zählt die Drehung gegen die Blasenrichtung ab dem Schlusskurs. Vergleich sind in derselben Woche die zehn Testaktien ohne Alarm, deren Jahresrendite geteilt durch d am nächsten liegt.

**Urteil.** Vorsprung = Drehquote minus Zufallsquote, Kauf- und Verkaufsseite je zur Hälfte (hat eine Alarmseite der Blasen-Formel unter 100 Aktienwochen, zählt nur die andere). 95-%-Intervall aus 10.000 Block-Bootstraps mit Blöcken von 26 Wochen, alle Aktien einer Woche bleiben zusammen. Ein Verfahren besteht, wenn der Vorsprung mindestens 2 Punkte beträgt und das Intervall über null liegt.
- **Hält:** Elliott und Haltezonen bestehen. **Teils:** mindestens eines der drei Verfahren besteht. **Kippt:** keines.
- Bei drei Versuchen besteht eines in rund 7 von 100 Fällen aus purem Glück.
- Nur zur Ansicht, zählt nicht: jede Welle einzeln, Haltezonen nach Zahl der Punkte, Elliott-Zonen mit einer Haltezone höchstens 0,3 d daneben, Nachbarlinien im selben Chart (Abstand ± 0,4 bis 1,0 d, mindestens 0,1), Kursbewegung 21 Tage nach der Berührung, Große gegen Kleine, einzelne Jahre, 0,75 d und 1,5 d als Grenze für Drehung und Bruch.

**Zahlen je Aktie, für die App**
- Chance, dass der Kurs die Zone in 63 Tagen erreicht: Anteil aller Aktienwochen der Testaktien, in denen eine Linie in diesem Abstand erreicht wurde. Tabelle von 0,25 bis 3 d in Schritten von 0,25, dazwischen linear. 90-%-Intervall aus denselben Bootstraps.
- Chance, dass er dort dreht: je Verfahren und Seite. Die eigene Geschichte der Aktie wird zum Mittel der Testaktien gezogen (Beta-Verteilung). Eine Berührung ist ein eigener Tag je Aktie, Seite und Verfahren, mehrere Zonenwochen mit demselben Berührungstag zählen zusammen als eine mit ihrem Mittelwert. Die Stärke des Ziehens folgt aus der Streuung der Quoten zwischen den Testaktien: Streuung minus erwartetes Zufallsrauschen, begrenzt auf 10 bis 1.000 gedachte Berührungen. Das 90-%-Intervall mischt die Bootstraps des Mittels mit der Beta-Verteilung.
- Eichtest: Alles mit Zonen bis Ende 2021 schätzen und ab 2022 prüfen. (1) Erreichen: In drei Abstandsgruppen (bis 1, 1 bis 2, über 2 d) liegt die echte Quote höchstens 5 Punkte neben der Vorhersage. (2) Drehen: Das 80-%-Intervall je Testaktie samt Zufallsrauschen enthält die Quote ab 2022 in 70 bis 90 % der Fälle (Aktie mal Seite mal Verfahren, mindestens fünf Berührungen). Weil Trefferzahlen ganze Zahlen sind, entscheidet genau auf der Grenze das Los. Besteht ein Teil nicht, steht das in der App neben den Zahlen.

**Nicht blind.** Bekannt war vor der Rechnung: Tsinaslanidis, Guijarro und Voukelatos (2022) fanden zwischen Fibonacci- und anderen Zonen keinen Unterschied (gelesen: nur Zusammenfassung). Kempen und Maier-Paape (2016) finden in 27 Jahren Tageskursen keine bevorzugten Fibonacci-Rückläufe. Garzarelli und andere sehen das Gedächtnis der Kurse nur bis etwa eine Minute. Bajgrowicz und Scaillet (2012) finden, dass man gute Chartregeln nie vorher erkannt hätte. Ein „Kippt“ ist wahrscheinlich.

**Folge.** Die App zeigt Kauf- und Verkaufszonen in jedem Fall, weil Lukas sie sehen will. Neben jeder Chance steht die Zufallsquote. Besteht ein Verfahren nicht, steht „nicht besser als Zufall“ dabei. Nichts davon geht in einen Fonds oder in die Bewertung.

**Nachträge zu Nr. 17** (20.12.2026, nach dem ersten Lauf)
- Ergebnis: „Kippt“. Vorsprung gegen Zufall in Punkten: Elliott −0,4 (−1,9 bis +1,0), Haltezonen +0,7 (0,0 bis +1,4), Blasen-Formel −2,7 (−5,9 bis +0,5). Keines schafft 2 Punkte. Bei den Haltezonen liegt die untere Grenze praktisch auf null, je nach Losen knapp darüber oder darunter.
- Ein zweiter Agent kam nur mit diesen Regeln und ohne den Lab-Code auf dasselbe Urteil: Elliott −0,43, Haltezonen +0,70, Blasen-Formel −2,73. Von 96.187 verglichenen Zonen waren 24 anders, alle wegen auf den Cent gleicher Kurse.
- Dabei gefunden und behoben: Nach einem Blasenalarm zählte der Kurs erst ab der ersten Rückkehr zum Schlusskurs (Vorsprung vorher −2,5). Kurse werden jetzt auf neun Stellen gerundet, damit gleiche Hochs und Tiefs gleich sind. Die Blasen-Formel rechnet mit doppelter Genauigkeit.
- Der Eichtest für das Erreichen ist bestanden. Beim Drehen lagen im ersten Lauf nur 68 % der Quoten im 80-%-Intervall. Ein Teil davon war ein eigener Fehler: Der Bootstrap zog die frühen Wochen falsch, die Spannen wurden zu eng. Richtig gezogen wären es rund 71 % gewesen, knapp bestanden.
- Trotzdem geändert, weil Berührungen an verschiedenen Tagen sich oft denselben weiteren Kursverlauf teilen: Berührungen einer Aktie, deren 63 Tage danach sich überschneiden, zählen beim Gewicht der eigenen Geschichte zusammen als eine. Die Quote selbst bleibt der Anteil aller berührten Zonenwochen, genau wie im Test. Sonst stünde sie neben einer anders gezählten Zufallsquote und sähe besser aus, als sie ist (ein Zwischenstand tat das: 59 statt 51 %).
- Eichtest mit dieser Zählung: 76 % im 80-%-Intervall, bestanden. Er ist damit aber kein unberührter Test mehr. Am Urteil ändert das nichts.

### Kauf- und Verkaufszonen in der App (festgeschrieben am 20.12.2026, vor der ersten Zone)

- Jeden Samstag neue Zonen für unsere 20 Aktien, je Seite höchstens eine von Elliott und eine Haltezone. Dazu der Wert der Blasen-Formel. Gespeichert in `zonen/technik/<Stand>.json`, nie geändert.
- Angezeigt werden Zone, Abstand, beide Chancen mit 90-%-Intervall, die Zufallsquote sowie die Kurse für Drehung und Bruch (1 d um den nahen Rand).
- Zonen stehen in Dollar, gerundet auf höchstens ein Fünftel ihrer Breite. Das sind gerechnete Werte, keine Kursreihe. Der Schlusskurs selbst steht nicht im Repo. Die Wellen zeigt die App nur als gerundete Abstände in Prozent.
- Nachtrag vom 20.12.2026, nach dem ersten Wochenlauf: Drei Aktien hatten auf keiner Seite eine Zone in Reichweite. Gibt es auf einer Seite weder Elliott- noch Haltezone, steht dort jetzt die Schwankungsmarke: naher Rand genau 1 d vom Schlusskurs, sonst alles gleich. Ihre Drehquote kommt aus allen Aktienwochen der Testaktien. Sie will nichts vorhersagen und heißt in der App auch so. Eingefroren wird sie ab der nächsten Woche, die Datei vom 18.12.2026 bleibt, wie sie ist.
- Nachkontrolle mit denselben Regeln wie im Test: offen, berührt, gedreht, gebrochen, nicht erreicht. Nach Splits wird umgerechnet.
- Eine Zone ist kein Rat zum Kauf oder Verkauf.

### 18. Chartbild: Liest eine KI Charts besser als jede einfache Regel? (`chartbild`)

Festgeschrieben am 20.12.2026 vor der ersten Rechnung mit echten Kursen. Jiang, Kelly und Xiu (2023, Journal of Finance) malen Kurse als Schwarz-Weiß-Bilder und lassen ein Bildnetz raten, ob die Aktie danach steigt. Ihre beste Fassung sieht fünf Tage und sagt die nächste Woche voraus. Kauft man die besten zehn Prozent und verkauft die schlechtesten leer, kommt eine Sharpe Ratio von 7,2 heraus (gleich gewichtet) oder 1,5 (nach Börsenwert), jeweils vor Kosten. Die besten einfachen Regeln schafften 2,8 und 0,8.

**Aktien.** Alle Mitglieder von S&P 500 und S&P 600 von Mitte 2018 (Listen wie in Nr. 14), die Yahoo noch kennt. Bereinigte Tageskerzen mit Umsatz ab Dezember 2004. Ein Fall ist eine Aktie am letzten Handelstag einer Woche. Er braucht zehn Tage Historie und einen Schlusskurs in der Folgewoche. Endet der Handel vorher, zählt der letzte Schluss.

**Bild.** Wie im Paper 32 mal 15 Punkte für fünf Tage: je Tag drei Spalten (Eröffnung, Strich von Tief bis Hoch, Schluss), weiß auf schwarz. Oben 25 Zeilen für den Kurs, gedehnt vom tiefsten Tief bis zum höchsten Hoch. Der Fünf-Tage-Schnitt als Linie, außerhalb des Bildes wird er nicht gemalt. Dann eine leere Zeile, darunter sechs Zeilen Umsatz, gemessen am größten Umsatz im Bild.

**Netz.** Wie im Paper: zwei Bausteine mit 64 und 128 Filtern (5 mal 3), Batch-Norm, Leaky ReLU, Max-Pooling 2 mal 1, dann 50 % Dropout und eine Ausgabe für „steigt“ oder „steigt nicht“. 155.138 Gewichte. Fünf Netze mit verschiedenen Startwerten (1 bis 5), ihr Mittel zählt.

**Lernen.** Alle Wochen, deren Ergebnis vor dem 1.6.2018 feststand. 30 % der Wochen, ausgelost, dienen zum Prüfen (höchstens 40.000 Bilder), der Rest zum Lernen. Eine Runde sind 100.000 gezogene Bilder, je zur Hälfte steigende und fallende, in Stapeln von 128, Adam mit Lernrate 0,0001. Nach jeder Runde wird geprüft. Nach drei Runden ohne Verbesserung ist Schluss, spätestens nach 16. Der beste Stand zählt. Danach lernt das Netz nie wieder.
- Abweichungen vom Paper: Dort lernt es auf allen US-Aktien von 1993 bis 2000, rund zehnmal so viel je Durchgang, mit Lernrate 0,00001 und Abbruch nach zwei Durchgängen. Runden und Lernrate haben wir nur an erfundenen Kursen mit eingebautem Muster eingestellt: Von vier Lernraten (0,00001, 0,0001, 0,0003 und 0,001) fand 0,0001 das Muster am besten.

**Test.** Jede Woche ab 1.6.2018. Die zehn Prozent mit der höchsten Chance kaufen, die zehn Prozent mit der niedrigsten leer verkaufen, beides gleich gewichtet, jede Woche neu. Einfache Renditen, pro Jahr mal 52, Sharpe Ratio mal Wurzel 52. Wie im Paper zum selben Schlusskurs gekauft, an dem das Bild endet.
- Einfache Regeln wie im Paper: Momentum (zwölf Monate ohne den letzten), Monats-Umkehr (minus Rendite von 21 Tagen), Wochen-Umkehr (minus Rendite seit dem letzten Wochenschluss). Alle Signale auf denselben Aktien und Wochen.
- Bootstrap: Blöcke im Mittel 13 Wochen, 10.000 Züge.

**Urteil**
1. Die KI findet etwas: Der Vorsprung der besten vor den schlechtesten zehn Prozent ist vor Kosten positiv, das 95-%-Intervall liegt über null.
2. Besser als jede Regel: Die Sharpe Ratio vor Kosten ist höher als die der besten einfachen Regel, und das in mindestens 80 % der Bootstraps.
3. Es bleibt etwas übrig: Nach der Hausregel (einen Handelstag später zum Schluss gekauft, 10 bp je Seite auf beiden Beinen) ist die Rendite über null.
- **Hält:** alle drei. **Teils:** nur der erste Punkt oder der erste und einer der anderen. **Kippt:** der erste Punkt fehlt.
- Nur zur Ansicht, zählt nicht: dieselben Angaben als 30 Zahlen in einer einfachen geraden Formel (logistische Regression, im Paper der Vergleich „lineares Modell“), Trefferquote und Fläche unter der ROC-Kurve, Große und Kleine getrennt, einzelne Jahre, jedes Netz einzeln, Ähnlichkeit zu den Regeln, Kosten, bei denen nichts übrig bleibt, das Durchschnittsbild der Lieblinge und der Verlierer.

**Nicht blind.** Bekannt war vor der Rechnung:
- Nach Börsenwert gewichtet war im Paper schon die gerade Formel so gut wie das Netz (Sharpe Ratio 1,60 gegen 1,49). Ein Nachbau der Studentengruppe BSIC mit 20 großen Aktien fand 0,42.
- Ein offener Nachbau auf GitHub (Arjun Divecha, „Pattern“, 20-Tage-Bilder, Russell 1000) fand seit 2015 kaum noch etwas. Kauft man dort erst zur nächsten Eröffnung, ist der Rest weg. Auch die Wochen-Umkehr lebt dort nach 2005 vor allem vom Sprung zwischen Geld- und Briefkurs.
- Ein „Hält“ ist also unwahrscheinlich. Für chinesische Aktien berichten Liu und Zheng (2026) dagegen weiter hohe Werte bis 2025.

**Folge.** Bei „Hält“ ein Kandidat für den Vergleich ab 2028 und ein Zusatz auf der Aktienseite. Sonst kommt nichts in einen Fonds oder in die Bewertung. Im Blog gibt es in jedem Fall ein Spiel „Mensch gegen KI“ mit 60 ausgelosten Testbildern, ohne Namen, Datum und Kurs, und ein Netz zum Selbermalen.

**Nachträge zu Nr. 18** (20.12.2026, nach dem ersten Lauf)
- Ergebnis: „Kippt“, alle drei Punkte fehlen. Die besten zehn Prozent der KI schlagen die schlechtesten um 3,6 % pro Jahr vor Kosten (Sharpe Ratio 0,27, Spanne −5,4 bis +13,4 %). Die beste einfache Regel, Verlierer des letzten Monats kaufen, kommt auf 16,1 % (0,60). Nach Kosten und einen Tag später verliert die KI 15,9 % pro Jahr.
- Ein zweiter Agent hat Bilder, Netz und Auswertung selbst gebaut: KI 1,4 % pro Jahr (0,11), nach Kosten −15,3 %, gleiches Urteil.
- Gerechnet wurde viermal, jedes Mal kam „Kippt“ heraus. Geändert haben wir nach seinen Hinweisen und eigenen Funden: Die letzte Woche zählt nicht, weil der Folgetag noch fehlt. Offensichtlich falsche Kurse von Yahoo fallen weg (SUPN am 23. und 25.11.2022, SNBRQ am 10.11.2026): ein bis drei Tage mehr als Faktor vier daneben, die Nachbarn bis auf 20 % gleich. Ein erster, gröberer Filter hatte auch echte Sprünge gestrichen und wurde ersetzt. Die gerade Formel hat keine zusätzliche Bremse mehr.
- Die Sharpe Ratio der geraden Formel schwankt je nach gezogenen Lernwochen zwischen 0,15 und 0,5. Einzelne Netze liegen zwischen −0,03 und 0,51. So groß ist der Zufall hier.
- Rund 5 % der Bilder unterscheiden sich zwischen den zwei Programmen am Rand der Durchschnittslinie. Das Urteil hängt nicht daran.
- torch wird nur für diese Studie installiert. Ein voller Lauf dauert rund zwei Stunden auf GitHub.

### 19. Inflation: Hielten die Tipps von 2021, als die Inflation wirklich kam? (`inflation`)

Festgeschrieben am 20.12.2026 vor der ersten Rechnung. Neville, Draaisma, Funnell, Harvey und Van Hemert (2021) untersuchen acht US-Inflationsphasen von 1926 bis 2020. Ihr Ergebnis nach Abzug der Inflation, pro Jahr: Rohstoffe +14 %, Trendfolge +25 %, Gold +13 %, inflationsgeschützte Anleihen (TIPS) +2 %, Energie-Aktien +1 %. Aktien −7 %, zehnjährige Staatsanleihen −5 %, 60/40 −6 %, Firmenanleihen und Hochzinsanleihen je −7 %. Das Paper erschien im Mai 2021. Die neunte Phase lief da gerade an, seine Daten enden 2020.

**Phase.** Verbraucherpreise ohne Saisonbereinigung (CPIAUCNS, FRED). Eine Phase beginnt im ersten Monat, in dem die Jahresrate über 2 % liegt, wenn sie danach 5 % erreicht, ohne vorher wieder auf 2 % zu fallen. Sie endet im Monat mit der höchsten Jahresrate. Mit dieser Regel beginnt die letzte Phase des Papers wie dort im September 2007 und endet im Juli 2008. Für 2021 nimmt das Programm dieselbe Regel. Fehlende Monate werden gleichmäßig aufgefüllt. Gemessen wird vom Ende des Vormonats bis zum Ende des letzten Monats, mit Ausschüttungen, geteilt durch den Preisanstieg derselben Monate.

**Zehn Tipps, alle mit Fonds, die jeder kaufen konnte**
- Fünf Verlierer, real unter null: Aktien (SPY), Staatsanleihen (IEF), 60/40 (SPY und IEF, monatlich), Firmenanleihen (LQD), Hochzins (HYG).
- Fünf Gewinner, real über null: Rohstoffe (Mittel aus GSG, DBC, DJP), Trendfolge (Mittel aus AQMIX, ASFYX, PQTIX, RYMFX, WTMF, DBMF, soweit es sie schon gab und Yahoo sie liefert, mindestens drei in der Phase ab 2021), Energie-Aktien (XLE), Gold (GLD), TIPS (TIP). Mittel heißt: monatlich gleich gewichtet.

**Urteil**
1. Die Retter: Rohstoffe und Trendfolge lagen real über null.
2. Die Opfer: Alle fünf Verlierer lagen real unter null.
3. Die Liste: Mindestens acht von zehn Tipps stimmen, und höchstens 10 % aller anderen gleich langen Fenster seit Mai 2007 erreichen genauso viele Treffer. Fenster, die sich mit der Phase ab 2021 überschneiden, zählen nicht mit.
- **Hält:** alle drei. **Kippt:** Punkt 1 fehlt, oder 2 und 3 fehlen beide. **Teils:** sonst.

**Nur zur Ansicht, zählt nicht**
- Rangkorrelation der zehn echten Renditen mit den Werten aus dem Paper, verglichen mit denselben Zufallsfenstern.
- Dieselben Fonds von September 2007 bis Juli 2008, in den zwölf Monaten nach dem Höhepunkt ab 2021 und ab dem Monatsende, an dem 5 % Inflation erstmals veröffentlicht waren (die Zahl eines Monats kommt Mitte des nächsten).
- Was der Schutz in ruhigen Zeiten kostet: 60/40, davon x % getauscht in halb Rohstoffe, halb Trendfolge, monatlich, x von 0 bis 40 in Fünferschritten, seit Mai 2007. Reale Rendite in beiden Phasen, in der übrigen Zeit und insgesamt, größter Verlust.
- Unsere vier Fonds (Hauptversionen, Rücktest aus `live.json`), Bitcoin und Immobilienaktien (VNQ) in der Phase ab 2021. Achtung: Die Fonds sind erst danach entstanden.
- Gegenprobe am Original: Aktien, Momentum und Energie-Aktien aus den Daten von Ken French in den acht Phasen des Papers. Dort: Aktien −7 % (sonst +10 %), Momentum +8 % (+4 %), Energie +1 % (+8 %). Momentum plus T-Bills, minus 2 % Kosten pro Jahr wie im Paper.

**Nicht blind.** Grob bekannt war: 2021 und 2022 verloren Aktien und Anleihen real, Rohstoffe, Energie und Trendfolge gewannen, Gold und TIPS blieben wohl hinter den Preisen zurück. „Hält“ oder „Teils“ ist deshalb wahrscheinlich. Nicht bekannt waren die Zufallsfenster, die Kosten des Schutzes und die Zahlen für unsere Fonds. Es ist nur eine einzige neue Phase. Ein „Hält“ beweist also wenig.

**Gegenseite.** Ang, Brière und Signori (2012): Bei einzelnen Aktien schwankt der Inflationsschutz so stark, dass man ihn nicht aus der Vergangenheit ablesen kann (gelesen: Zusammenfassung). Erb und Harvey (2013): Gold schützt höchstens über Jahrhunderte, nicht über übliche Anlagezeiten (Zusammenfassung). Harvey hat auch am Hauptpaper mitgeschrieben.

**Folge.** Die Fonds bleiben bis Ende 2027, wie sie sind. Bei „Hält“ oder „Teils“ wird ein kleiner fester Anteil Rohstoffe und Trendfolge ein Kandidat für den Vergleich ab 2028.

**Nachträge zu Nr. 19** (20.12.2026, nach dem ersten Lauf)
- Ergebnis: „Hält“. Rohstoffe real +37,5 %, Trendfolge +11,0 %, alle fünf Verlierer im Minus, acht von zehn Tipps richtig. Gold (−7,6 %) und TIPS (−13,5 %) lagen daneben. Acht ist genau die Mindestzahl.
- Nur 2 von 189 anderen Fenstern waren so gut. Beide enthalten die Phase 2007/08, die das Paper schon kannte. Ohne Überschneidung damit sind es 0 von 174. Die Fenster überlappen sich, unabhängig sind nur rund 13.
- Ein zweiter Agent kam ohne den Lab-Code auf dieselben Zahlen und dasselbe Urteil. Nach seinen Hinweisen geändert, alles nur zur Ansicht: Die Jahresrate wird auf eine Stelle gerundet wie bei der Veröffentlichung (Kauf Ende Juni statt Ende Juli 2021), unsere Fonds werden am Wochenstand gemessen, der dem Monatsende am nächsten liegt, und die Fenster ohne 2007/08 stehen dabei.
- Die Preise kommen direkt vom Statistikamt BLS (CUUR0000SA0). Es ist dieselbe Reihe wie CPIAUCNS, FRED antwortete von GitHub aus nicht.
- Unsere Phasenregel trifft 2007 und 2021, macht aber aus 1966 bis 1980 eine einzige Phase. Für die Gegenprobe am Original gelten deshalb die Daten aus dem Paper. Die Gegenprobe passt: Aktien −7,5 % (Paper −7), Momentum +7,7 % (+8), Energie +0,5 % (+1).

### 20. Fläche: Verdient man noch daran, Schwankung zu verkaufen? (`flaeche`)

Festgeschrieben am 20.12.2026, nach Prüfung der Datenqualität, vor jeder Rendite. Optionen kosten meist mehr, als sie später wert sind. Wer sie verkauft und das Kursrisiko täglich absichert, verdient diese Prämie. Johnson (2017, JFQA) zeigt: Die Form der Volatilitäts-Kurve sagt, wann die Prämie hoch ist. Gegenseite: Dew-Becker und Giglio (2025, Fed Chicago WP 2025-17) finden, dass die Prämie nach Abzug des Aktienrisikos seit etwa 2010 bei null liegt. Beide geöffnet, Johnson nur die Zusammenfassung.

**Daten.** Tagesschluss aller Optionen auf SPY (2008 bis 12.12.2025), QQQ (ab 2011) und IWM mit Geld- und Briefkurs: Philipp Dubach, „options-dataset-hist“ (MIT-Lizenz), Kopie auf GitHub (anahatsingh-ui). Das Original ist offline, die ursprüngliche Quelle nennt der Autor nicht. Die mitgelieferten Volatilitäten und Deltas sind lückenhaft, wir rechnen sie selbst. Ins Repo kommen nur gerechnete Ergebnisse, keine Optionskurse. Zins: dreimonatige US-Staatspapiere (aus `krisen.json`).

**Rechnung je Tag und Laufzeit**
- Terminkurs F aus der Put-Call-Parität am Strike mit dem kleinsten Abstand zwischen Call- und Put-Mitte. Implizite Volatilität nach Black-Scholes aus der Mitte von Geld und Brief, je Strike aus der Option aus dem Geld (Put unter F, Call ab F). Delta nach derselben Formel.
- IV30 und IV90: Volatilität am Geld, Varianz mal Zeit linear zwischen den zwei nächsten Laufzeiten (mindestens 7 Tage).

**Acht Bausteine**, jeweils am letzten Handelstag der Woche eröffnet. Kurze Laufzeit: Verfall mit 21 bis 45 Tagen, am nächsten an 30. Lange Laufzeit: 70 bis 120 Tage, am nächsten an 90. Fehlt eine passende Laufzeit oder ein Kurs, gibt es in der Woche keinen Handel. Verkaufte Optionen brauchen einen Geldkurs von mindestens 0,05 Dollar.
1. `straddle`: Call und Put am Geld verkaufen (Strike am nächsten an F).
2. `put25`: Put mit Delta −0,25 verkaufen.
3. `put10`: Put mit Delta −0,10 verkaufen.
4. `call25`: Call mit Delta 0,25 verkaufen.
5. `schiefe`: Put 25 verkaufen, Call 25 kaufen.
6. `kondor`: Straddle verkaufen, Put 10 und Call 10 kaufen. Der Verlust ist begrenzt.
7. `lang`: Straddle mit langer Laufzeit verkaufen.
8. `kalender`: kurzen Straddle verkaufen, langen kaufen, Menge so, dass das Vega beim Start null ist.

Alles endet am letzten Handelstag vor oder am Verfall der kurzen Laufzeit. Kurze Optionen zahlen dann ihren inneren Wert zum Schlusskurs aus, lange werden zum Marktpreis geschlossen.

**Vier Signale**, gemessen am Handelstag davor: `immer`; `kurve` (IV90 über IV30); `praemie` (IV30 über der Schwankung der letzten 21 Tage); `beides`. Macht 32 Varianten. Alle werden gespeichert.

**Absicherung und Kosten.** Delta der Position jeden Tag zum Schlusskurs mit dem ETF auf null gestellt, Finanzierung zum Zins, Dividenden eingerechnet. Verkauf zum Geldkurs, Kauf zum Briefkurs, 0,65 Dollar je Kontrakt und Handel, 1 bp auf gehandelte ETF-Stücke. Dazwischen Bewertung zur Mitte. Fehlt an einem Tag der Kurs, gilt die letzte Volatilität weiter. Gewinn je Tag geteilt durch den ETF-Kurs beim Start, jede Wochenposition mit einem Viertel des Kapitals. Frühe Ausübung wird ignoriert.

**Suchen und prüfen**
- Gesucht wird nur auf SPY von 2008 bis Ende 2016: Es gewinnt die Variante mit der höchsten Sharpe Ratio nach Kosten (Wochenrenditen). Entscheidend ist der Tag des Gewinns, nicht der Start der Position.
- Geprüft wird genau dieser eine Sieger von 2017 bis Ende 2025, auf SPY, QQQ und IWM.

**Urteil**
1. SPY: Sharpe Ratio nach Kosten über null, das 95-%-Intervall liegt ganz darüber (Block-Bootstrap, Blöcke im Mittel 13 Wochen, 10.000 Züge).
2. SPY: Die Rendite nach Abzug des Aktienrisikos (Alpha aus Wochenrenditen gegen den ETF über Zins) ist positiv mit t-Wert ab 2 (Newey-West, 8 Wochen).
3. QQQ und IWM: Sharpe Ratio nach Kosten jeweils über null.
- **Hält:** alle drei. **Teils:** Sharpe Ratio nach Kosten in allen drei ETFs über null, aber 1 oder 2 fehlt. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht**
- Alle 32 Varianten früher gegen später, vor und nach Kosten, für alle drei ETFs. Rangkorrelation zwischen Suche und Prüfung.
- Die Prämie über die Zeit: kurzer Straddle, immer, vor Kosten, Sharpe Ratio je drei Jahre.
- Größter Verlust und schlechteste Woche, auf 10 % Schwankung skaliert (gemessen in der Suche).
- Die Fläche selbst: SPY, jede Woche, Strikes von 80 bis 115 % des Kurses, Laufzeiten 14 bis 365 Tage, als gerechnete Volatilität.

**Nicht blind.** Grob bekannt: Schwankung zu verkaufen lief von 2010 bis 2017 gut und verlor im Februar 2018 und im März 2020 viel. Nicht bekannt waren die Zahlen nach Geld-Brief-Spanne, die Wirkung der Signale und die Ergebnisse für QQQ und IWM.

**Folge.** Die Fonds bleiben bis Ende 2027, wie sie sind. Bei „Hält“ wird der Sieger ein Kandidat für den Vergleich ab 2028.

**Nachträge zu Nr. 20** (20.12.2026, nach dem ersten Lauf)
- Ergebnis: „Teils“. Sieger der Suche: `call25` mit `kurve` (Sharpe Ratio 1,61 nach Kosten bis 2016). Ab 2017: SPY 0,62 (Spanne −0,06 bis 1,34), QQQ 0,47, IWM 0,46. Alpha auf SPY 3,7 % pro Jahr bei 10 % Schwankung, t-Wert 1,2. „Teils“ heißt hier: positiv, aber nicht sicher von null zu unterscheiden. Über null lagen ab 2017 nach Kosten auch viele andere der 32 Varianten.
- Ein zweiter Agent hat alles ohne unseren Code gerechnet: gleicher Sieger (1,71), SPY 0,59, QQQ 0,55, IWM 0,36 (noch ohne Dividenden), t-Wert 1,1, gleiches Urteil.
- Er fand zwei Schwächen der Regel. Erstens stammen die Optionskurse wohl von etwa 16:15 Uhr, der ETF-Kurs von 16 Uhr, das Delta kennt also schon die nächste Viertelstunde. Zweitens lohnt es sich für Käufer, Calls im Geld vor der Dividende auszuüben. Deshalb gibt es jetzt eine strenge Rechnung, nur zur Ansicht: Delta mit dem Median der letzten fünf Abstände zwischen Terminkurs und ETF, dazu der Verlust durch frühe Ausübung. Der Sieger kommt so auf 0,40 (SPY), 0,37 (QQQ) und 0,37 (IWM). Das Urteil bliebe „Teils“.
- Das Signal `kurve` war ab 2017 in 22 von 24 Fällen besser als `immer` (acht Bausteine, drei ETFs), streng gerechnet in 21. Das haben wir erst nach der Prüfung gezählt. Die Fälle hängen stark zusammen.
- Daten: Bei IWM fehlen die Dividenden, sie kommen aus dem Abstand zwischen bereinigtem und unbereinigtem Yahoo-Kurs. Gegenprobe über die Put-Call-Parität: 0,50 statt 0,46 für den Sieger. Am 15.01.2024, einem Feiertag, gibt es zwei Zeilen ohne ETF-Kurs, sie fallen weg. Einzelne tote Kurse (Verfall 31.03.2009) betreffen nur Strikes außerhalb unseres Bereichs.

### 21. VIX-Kurve: Weiß die VIX-Kurve, wann man auf ruhige Märkte wetten darf? (`vixkurve`)

Festgeschrieben am 20.12.2026 vor der ersten Rechnung, auf Wunsch von Lukas. In Studie 20 half das Kurven-Signal fast überall, das haben wir aber erst hinterher gezählt. Hier bekommt es einen eigenen Test an Fonds auf VIX-Futures. Simon und Campasano (2013, geöffnet) verkaufen VIX-Futures, wenn die Kurve steigt, und kaufen sie, wenn sie fällt. Mit Daten von 2006 bis 2011 brachte das nach Kosten klare Gewinne. Alles ab 2012 ist für sie neu. Gegenseite: Augustin, Cheng und Van den Bergen (2021, Zusammenfassung beim CFA Institute geöffnet): Am 5.2.2018 verloren Fonds, die auf ruhige Märkte wetten, mehr als 90 %, auch weil ihre eigenen Käufe die Futures hochtrieben.

**Signal.** VIX3M (erwartete Schwankung für drei Monate) über VIX (ein Monat), beide zum Tagesschluss. Dann steigt die Kurve, das Signal ist an. Fehlt ein Wert, gilt der Stand vom Vortag. Gehandelt wird einen Handelstag später zum Schluss (Hausregel). Das Signal von Montag wirkt also ab der Rendite von Mittwoch.

**Zwei Produkte**
1. `SVXY` (ProShares, wettet gegen kurze VIX-Futures), kaufbar ohne Leerverkauf. Bis 27.2.2018 lief der Fonds mit einfachem Gegenhebel, danach mit halbem. Damit das Risiko gleich bleibt, steckt bis einschließlich 27.2.2018 nur das halbe Geld im Fonds, der Rest in Cash.
2. `VIXM` (mittlere VIX-Futures, vier bis sieben Monate), leerverkauft mit halbem Einsatz, Leihgebühr 3 % pro Jahr auf den Einsatz.

Signal an: investiert. Signal aus: Cash. Kosten: 10 bp auf das bewegte Geld bei jedem Wechsel. Verglichen wird mit `immer`, also dauernd investiert, sonst gleich. Renditen über Cash, Fondsgebühren sind in den Kursen.

**Prüfung.** 3.1.2012 bis heute. Wochenrenditen aus Tageswerten (Freitag bis Freitag). Block-Bootstrap mit Blöcken von im Mittel 13 Wochen, 10.000 Züge, dieselben Züge für beide Reihen.

**Urteil**
1. SVXY mit Signal: Sharpe Ratio nach Kosten über null, das 95-%-Intervall liegt ganz darüber.
2. Das Signal hilft: Die Sharpe Ratio mit Signal ist in mindestens 95 % der Züge höher als bei `immer` (SVXY).
3. Kein verstecktes Aktienrisiko: Alpha gegen SPY positiv mit t-Wert ab 2 (Wochen, Newey-West, 8 Wochen).
- **Hält:** alle drei. **Teils:** nicht alle drei, aber die Sharpe Ratio mit Signal liegt bei SVXY und bei VIXM über null und über `immer`. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht**
- Das Jahr 2026 allein. Die Optionsdaten von Studie 20 endeten am 12.12.2025, dieses Jahr hat also noch keine unserer Rechnungen gesehen.
- Verzögerung 0, 1, 2, 3 und 5 Tage.
- Der 2. bis 7.2.2018 Tag für Tag.
- Die fünf Fünftel der Tage nach VIX3M geteilt durch VIX und die mittlere SVXY-Rendite danach.
- Das Gegenstück: VIXY kaufen, wenn die Kurve fällt, mit derselben Verzögerung.
- 100 % Aktien gegen 90 % Aktien und 10 % SVXY mit Signal (täglich zurückgestellt), Rendite, Sharpe Ratio und größter Verlust.
- Anteil der Tage im Markt, Zahl der Wechsel, größter Verlust, schlechtester Tag.

**Nicht blind.** Bekannt waren Studie 20, der Absturz vom Februar 2018 und grob, dass SVXY von 2012 bis 2017 stark stieg. Beim Suchen stand auf der Fondsseite auch die Rendite seit Auflage (rund 12 bis 13 % pro Jahr). Nicht bekannt war, was das Signal daran ändert. VIX-Futures hängen am selben Aktienindex wie die SPY-Optionen, ganz unabhängig ist dieser Markt also nicht. Europas VSTOXX wäre unabhängiger, STOXX gibt die alten Daten aber nur mit Zugang heraus.

**Daten.** Yahoo. VIX und VIX3M gehören der Cboe und erscheinen nur als Kennzahlen, nie als Reihe.

**Folge.** Die Fonds bleiben bis Ende 2027, wie sie sind. Bei „Hält“ wird das Signal ein Kandidat für den Vergleich ab 2028.

**Nachträge zu Nr. 21** (20.12.2026, nach dem ersten Lauf)
- Ergebnis: „Kippt“, alle drei Punkte fehlen. SVXY mit Signal: Sharpe Ratio 0,48 (Spanne −0,003 bis 1,01), immer dabei 0,49. Mit Signal besser in 43 % der Züge. Alpha −2,1 % pro Jahr, t-Wert −0,3, Beta 1,24. VIXM 0,467 gegen 0,468.
- Ein zweiter Agent kam ohne unseren Code auf dieselben Zahlen und dasselbe Urteil.
- Knapp oder nicht: Zwischen „Teils“ und „Kippt“ ist es dünn. Mit höchstens 5 bp Kosten oder zwei Tagen Verzögerung käme „Teils“ heraus, weil der Abstand zu `immer` fast null ist. „Hält“ ist in keiner Variante in Reichweite.
- Nach seinen Hinweisen ergänzt, nur zur Ansicht: mittlere Tagesrendite an Tagen mit und ohne Signal, und Scheinsignale, also dasselbe Muster in der Zeit verschoben (Schritte von 5 Tagen, mindestens 21 Tage Abstand).
- Daten geprüft: VIX3M fehlt an keinem Tag und ist nicht verschoben, die SVXY-Splits sind sauber, der Hebel gegen VIXY beträgt −0,99 und danach −0,50.

### 22. Carry: Zahlt dich jemand dafür, gehebelte Krypto-Käufer zu bedienen? (`carry`)

Festgeschrieben am 20.12.2026 nach einer reinen Datenprobe, vor der ersten Rendite. Lukas wollte etwas mit wirklichem Vorteil. Hier gibt es einen Grund dafür: Wer mit Hebel auf steigende Coins wettet, zahlt den Verkäufern der Perps laufend Funding. Wer den Coin kauft und gleich viel Perp verkauft, hat kein Kursrisiko und kassiert. He, Manela, Ross und von Wachter (2022, Fassung von 2026 teilweise gelesen) finden hohe Sharpe Ratios auch nach Gebühren, aber die Abstände werden jedes Jahr kleiner. Schmeling, Schrimpf und Todorov (BIS 2023, Zusammenfassung gelesen) nennen im Schnitt über 10 % pro Jahr, warnen aber vor Nachschüssen und Zwangsschließungen in Abstürzen. Die Gegenseite steckt also in denselben Arbeiten: Der Vorteil schrumpft.

**Daten.** Binance, offenes Archiv data.binance.vision: Tageskerzen Spot und Perp (USDT), alle Funding-Zahlungen, Januar 2020 bis November 2026, auch für Coins, die es nicht mehr gibt. Im Repo stehen nur gerechnete Ergebnisse. Zins: dreimonatige US-Staatspapiere (^IRX).

**Auswahl der Coins**
- Perp gegen USDT mit Spot-Paar gegen USDT. Perps auf 1.000 oder 1.000.000 Stück gehören zum normalen Spot-Paar. Stablecoins und Währungen sind raus.
- Abstand zwischen Perp und Spot am Tag der Entscheidung höchstens 20 %, sonst passen die zwei Reihen nicht zusammen (zum Beispiel nach einer Umbenennung). Ergänzt vor der ersten Rechnung.
- Mindestens 60 Tage Kurse in beiden Märkten. Median des Tagesumsatzes der letzten 30 Tage: Perp ab 20 Mio., Spot ab 5 Mio. Dollar.

**Position.** Je Dollar Coin ein Dollar Perp verkauft, dazu 0,50 Dollar Sicherheit. Ein Paar bindet also 1,50 Dollar, darauf gibt es keine Zinsen. Nicht eingesetztes Geld bekommt den Zins.

**Ablauf.** Entscheidung jede Woche mit den Daten bis Sonntag 24 Uhr UTC, Handel einen Tag später zum Tagesschluss (Montag 24 Uhr). Dabei werden alle Paare auf gleiche Größe gestellt, ein N-tel des eingesetzten Kapitals je Platz. Gemessen wird das mittlere Funding der letzten L Tage, aufs Jahr gerechnet. Rein: unter den N höchsten und über der Schwelle. Drin bleibt ein Coin, solange er unter den 2N höchsten ist und über 5 % liegt. Freie Plätze bleiben leer.

**Gewinn je Tag.** Kursänderung Spot minus Kursänderung Perp auf gleich viele Stück, plus Funding des Tages mal Perp-Kurs vom Vortag.

**Zwangsschließung.** Steigt der Perp im Tageshoch auf das 1,45-Fache seines Kurses bei der letzten Anpassung, wird er dort geschlossen, plus 1 % Strafgebühr. Der Coin wird zum Tagesschluss verkauft. Schließt der Perp 20 % oder mehr über diesem Kurs, wird das Paar zum selben Schluss auf die alte Dollargröße zurückgestellt.

**Ende eines Coins.** Fehlt am Folgetag einer der beiden Kurse, wird zum letzten gemeinsamen Schluss mit Kosten verkauft.

**Kosten.** Spot 15 bp, Perp 10 bp auf jeden gehandelten Dollar (Grundgebühr 10 und 5 bp plus 5 bp Abschlag).

**14 Varianten.** `btceth` immer (Bitcoin und Ether je zur Hälfte, N = 2, ohne Schwelle) und `btceth` nur über 5 % (30 Tage). Dazu der Korb mit L = 7 oder 30 Tagen, N = 5, 10 oder 20, Schwelle 10 oder 20 % pro Jahr. Alle werden gespeichert.

**Suchen und prüfen.** Gesucht wird von Juli 2020 bis Ende 2022: Es gewinnt die höchste Sharpe Ratio über dem Zins (Wochen). Geprüft wird nur dieser Sieger, 2.1.2023 bis 30.11.2026.

**Urteil**
1. Der Vorteil ist echt: Rendite über dem Zins positiv, das 95-%-Intervall liegt ganz über null (Block-Bootstrap, im Mittel 13 Wochen, 10.000 Züge).
2. Er lebt noch: Auch von Januar 2025 bis November 2026 allein liegt die Rendite über dem Zins.
3. Er ist keine versteckte Bitcoin-Wette: Alpha gegen Bitcoin mit t-Wert ab 2 (Wochen, Newey-West, 8 Wochen).
- **Hält:** alle drei. **Teils:** Rendite über dem Zins in der Prüfung positiv, aber nicht alle drei. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht**
- Alle 14 Varianten je Jahr. Mittleres Funding von Bitcoin, Ether und dem Median aller zugelassenen Coins je Jahr.
- Größter Verlust, schlechtester Tag, Zahl der Zwangsschließungen, Umschlag, Kosten pro Jahr, die besten und schlechtesten Coins.
- Doppelte Kosten, halbe Kosten, ein Tag mehr Verzögerung, 1,00 statt 0,50 Dollar Sicherheit.
- Pleite der Börse: Wie groß dürfte das jährliche Risiko eines Totalverlusts sein, bevor der Vorteil weg ist?

**Nicht blind.** Grob bekannt: Funding war 2021 sehr hoch, 2022 niedrig, im Frühjahr und Ende 2024 wieder hoch. Beim Suchen standen rund 5 % pro Jahr für Bitcoin im Oktober 2026 im Netz. Nicht bekannt waren die Ergebnisse für den Korb, nach Kosten und mit toten Coins.

**Was der Test nicht kann.** Eine Börsenpleite wie FTX steht nicht in Kursen von Binance. USDT gilt hier als ein Dollar. Steuern fehlen.

**Folge.** Die Fonds bleiben bis Ende 2027, wie sie sind. Bei „Hält“ wird der Sieger ein Kandidat für Digital Assets ab 2028 und läuft bis dahin im Schatten mit.

**Nachträge zu Nr. 22** (20.12.2026, nach dem ersten Lauf)
- Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: derselbe Sieger, ab 2023 +0,06 % statt −0,04 % pro Jahr über dem Zins. Nach der Regel wäre das „Teils“, weil die Rendite über dem Zins knapp positiv ist. Der Unterschied ist 0,1 Prozentpunkte, weit innerhalb der Unsicherheit. Es zählt die Hauptrechnung. Beide sagen dasselbe: Es bleibt nichts übrig.
- Seine Proben, alle mit neuer Suche: nur Maker-Gebühren +0,6 %, ganz ohne Kosten „Hält“. Doppelte Kosten oder 1,00 Dollar Sicherheit ergeben klar „Kippt“.

### 23. Zwangsverkäufe: Wird man bezahlt, wenn man kauft, was andere verkaufen müssen? (`zwang`)

Festgeschrieben am 20.12.2026 vor der ersten Rechnung. Nummer 22 (Carry) ist gerade gekippt. Das hier ist der nächste Versuch, einen Vorteil mit einem echten Grund zu finden: Wenn ein Coin abstürzt, schließt die Börse gehebelte Positionen zwangsweise. Diese Verkäufer achten nicht auf den Preis. Nagel (2012, Zusammenfassung gelesen): Wer in solchen Momenten Liquidität gibt, verdient deutlich mehr als sonst. Bianchi, Babiak und Dickerson (Riksbank 2022, teilweise gelesen): Bei Krypto steckt das vor allem in kleinen, wenig gehandelten Coins, und dort ist die Gefahr groß, dass der Absturz einen guten Grund hat. Gewichtet nach Größe bleibt nach Kosten nichts übrig. Das ist die Gegenseite.

**Weil wir suchen, gilt eine höhere Hürde.** Wer viele Ideen testet, findet irgendwann eine nur durch Glück. Deshalb verlangen wir hier einen t-Wert von 3 statt 2.

**Daten.** Binance, offenes Archiv, Stundenkerzen und Funding aller Perps gegen USDT, die ein Spot-Paar haben (damit es Krypto ist), auch der toten Coins. Januar 2020 bis November 2026. Ohne Stablecoins und Währungen. Zugelassen ist ein Coin, wenn der Median seines Tagesumsatzes der letzten 30 Tage mindestens 20 Mio. Dollar beträgt, gemessen bis zum Vortag.

**Ereignis.** Die Stundenkerze schließt um X unter dem Schluss der Stunde davor. Bitcoin selbst zählt nicht als Coin. Nach einem Ereignis ist derselbe Coin 24 Stunden gesperrt, auch wenn nicht gekauft wurde, und solange er gehalten wird.

**Handel.** Gekauft wird in der Stunde danach zum Durchschnittspreis dieser ganzen Stunde (Umsatz in Dollar geteilt durch Stückzahl), nie zum Tief. Verkauft wird H Stunden später, wieder zum Durchschnitt der Stunde. 20 Plätze zu je 5 % des Kapitals, kein Hebel. Gibt es mehr Ereignisse als freie Plätze, zählen die größten Abstürze. Endet der Handel eines Coins vorher, gilt der letzte Schlusskurs.

**Kosten.** Coin 15 bp je Seite (5 bp Gebühr, 10 bp Abschlag), Bitcoin-Absicherung 6 bp je Seite, echtes Funding auf beiden Seiten, sicherer Zins auf das gebundene Geld.

**36 Varianten.** X = 5, 10 oder 15 %. Umsatz der Stunde egal oder mindestens das Fünffache des Stundenschnitts der sieben Tage davor. H = 4, 24 oder 72 Stunden. Ohne Absicherung oder mit gleich viel Bitcoin-Perp dagegen verkauft. Alle werden gespeichert.

**Suchen und prüfen.** Gesucht wird bis Ende 2022: höchste Sharpe Ratio der Wochengewinne, Wochen ohne Handel zählen als null, mindestens 100 Käufe. Geprüft wird nur dieser Sieger, 2.1.2023 bis 30.11.2026.

**Urteil**
1. Der Vorteil ist echt: Alpha gegen Bitcoin aus Wochengewinnen nach allen Kosten positiv, t-Wert ab 3 (Newey-West, 8 Wochen).
2. Er hält durch: In jedem der vier Jahre 2023, 2024, 2025 und 2026 bleibt nach Kosten ein Plus.
3. Er hängt nicht an Glückstreffern: Ohne das beste Hundertstel der Käufe ist der mittlere Gewinn je Kauf immer noch positiv.
- **Hält:** alle drei. **Teils:** nicht alle drei, aber mittlerer Gewinn positiv und t-Wert ab 2. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht**
- Alle 36 Varianten, Suche gegen Prüfung, Rangkorrelation.
- Frisches Material: 1. bis 19. Dezember 2026 mit dem Absturz vom 3. bis 5. Dezember, dieselbe Regel.
- Eine Stunde später gekauft, doppelte Kosten, 10 statt 20 Plätze.
- Der mittlere Weg 72 Stunden nach dem Absturz, für alle Coins, für große (Umsatz ab 200 Mio.) und kleine, je Jahr.
- Zum Vergleich Käufe desselben Coins zu zufälligen Stunden im selben Monat.
- Die schlechtesten Käufe (zum Beispiel Luna), Trefferquote, größter Verlust, Kapital im Einsatz.
- Nur Coins, die heute noch gehandelt werden: So groß wird der Fehler, wenn man die toten weglässt.

**Nicht blind.** Beim Suchen gelesen: Ein Blog (deanding, Dezember 2026) testet 51 heute lebende Coins mit 30-Minuten-Kerzen ab 4 % Minus. Nach 24 Stunden waren im Schnitt 1,4 bis 2,6 % übrig, im Jahr 2022 nichts, und wenige Treffer machten fast den ganzen Gewinn. Wir wissen also, dass es einen Rückprall gibt. Nicht bekannt sind die Zahlen mit allen toten Coins, mit realistischem Kaufpreis und mit Absicherung.

**Folge.** Die Fonds bleiben bis Ende 2027, wie sie sind. Bei „Hält“ läuft der Sieger ab sofort als Papier-Test mit eingefrorenen Regeln mit und wird ein Kandidat für Digital Assets ab 2028.

**Nachträge zu Nr. 23** (20.12.2026, nach dem ersten Lauf)
- Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: derselbe Sieger (10 %, Umsatz egal, 4 Stunden, ohne Absicherung), dasselbe Urteil. Ab 2023 +1,33 % je Kauf, t-Wert 1,70 (Hauptrechnung +1,36 %, 1,69).
- Seine Proben: Der 10.10.2025 bringt allein 45 % des Gewinns, ohne die fünf besten Tage −0,21 % je Kauf. Zum Hoch der Stunde gekauft −3,1 % je Kauf.

### 24. Schlussdruck: Kann man mitschwimmen, wenn Optionshändler zum Schluss hinterherlaufen müssen? (`schlussdruck`)

Festgeschrieben am 20.12.2026 vor der ersten Rendite. Lukas sucht einen Vorteil mit echtem Grund, diesmal an der normalen Börse. Der Grund hier: Wer Optionen verkauft, sichert sich mit Aktien ab. Sind die Händler „short Gamma“, müssen sie kaufen, wenn es steigt, und verkaufen, wenn es fällt, am liebsten kurz vor Schluss. Baltussen, Da, Lammers und Martens (2021, gelesen): In der letzten halben Stunde läuft der Markt in die Richtung des Tages weiter, beim S&P 500 fast nur an Tagen mit negativem Gamma. Für Index-Futures nennen sie eine Sharpe Ratio von 1,73, ohne Kosten, Daten bis Mai 2020. Gegenseite: FlashAlpha (2026, gelesen) findet für SPY 2018 bis April 2026, dass Gamma fast nichts mehr erklärt, sobald man VIX und Optionspreise kennt. Dort geht es um Schwankung, nicht um Gewinn.

**Gamma selbst gerechnet.** Optionsketten von SPY, QQQ und IWM (offener Datensatz options-dataset-hist, Tagesende, bis 12.12.2025). Offene Kontrakte aus der Zeile des Tages: Das ist der Stand vom Vorabend, morgens bekannt (geprüft: große Änderungen passen zum Umsatz des Vortags). Volatilität aus den Schlusskursen des Vortags, je Verfall aus Optionen aus dem Geld, zwischen den Strikes linear ergänzt. Die restliche Varianz schrumpft mit den verbleibenden Handelszeiten, um 15:30 Uhr ist von einem Tag noch ein Dreizehntel übrig. Laufzeit bis 550 Tage, Strikes bis 50 % um den Kurs. Annahme wie im Paper: Händler haben Calls gekauft und Puts verkauft. **GEX** ist die Summe aus Gamma mal Kontrakte mal 100 mal Kurs² mal 1 %, Calls plus, Puts minus, gerechnet mit dem Kurs von 15:29 Uhr. Das sind Dollar, die Händler je 1 % Bewegung gegen den Markt handeln. Ist die Zahl negativ, handeln sie mit dem Markt.

**Kurse.** Minutenkerzen von Hugging Face (syncster-data, Januar 2016 bis Oktober 2026). Herkunft dort nicht genau angegeben, deshalb geprüft: kein Handelstag fehlt, der Schluss weicht im Median 0,01 % von Yahoo ab. Ins Repo kommen nur Ergebnisse.

**Handel.** Um 15:30 Uhr New Yorker Zeit: Rendite seit dem Schluss des Vortags, Dividende eingerechnet, aus dem letzten Kurs vor 15:30 Uhr. Ist GEX negativ, wird in Richtung des Tages gehandelt: kaufen nach Plus, leer verkaufen nach Minus. Einstieg zum Eröffnungskurs der Minute 15:31, Ausstieg zum letzten Kurs vor 16 Uhr. Bei positivem GEX kein Handel. Je ein Drittel des Kapitals für SPY, QQQ und IWM, kein Hebel, nichts über Nacht. Tage mit verkürztem Handel zählen nicht. Kosten 1 bp je Seite.

**Keine Suche.** Die Regel kommt aus dem Paper, es gibt nur diese eine. Zeitraum 5.1.2016 bis 12.12.2025.

**Urteil**
1. Der Vorteil ist echt: Tagesgewinn nach Kosten positiv, t-Wert ab 3 (Newey-West, 10 Tage). Die 3 statt 2, weil wir gerade viele Ideen testen.
2. Gamma ist der Grund: Derselbe Handel bringt an Tagen mit negativem GEX mehr als an Tagen mit positivem, t-Wert der Differenz ab 2.
3. Er lebt noch: Nach Kosten ein Plus von Juni 2020 bis Dezember 2025, also nach dem Ende der Daten im Paper.
- **Hält:** alle drei. **Teils:** nach Kosten im ganzen Zeitraum ein Plus, aber nicht alle drei. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht.** Jedes Jahr und jeder ETF einzeln. Vor Kosten, halbe und doppelte Kosten. GEX in fünf Gruppen. Nur Tage mit großer Bewegung. Einstieg 15:00, 15:45 und 15:50 Uhr. Die Regression aus dem Paper mit unseren Daten. Der mittlere Weg der letzten Stunde.

**Nicht blind.** Gelesen: das Paper bis 2020. In Suchergebnissen gesehen: Eine verwandte Daytrading-Regel (Zarattini, Aziz und Barbon, „Noise Area“) hatte in einer Nachrechnung bis 2024 eine Sharpe Ratio von 1,34 und danach nur 0,39. Wir erwarten also eher wenig.

**Nachträge zu Nr. 24** (20.12.2026, nach dem ersten Lauf)
- Ein zweiter Agent hat Gamma, Volatilität und Handel mit eigenem Code nachgerechnet: dasselbe Urteil, −0,91 % pro Jahr nach Kosten (Hauptrechnung −0,88 %), t-Wert der Gamma-Differenz 1,71 (1,59), seit Juni 2020 −2,3 % (−2,2 %). Sein Gamma hat zu 92 bis 97 % das gleiche Vorzeichen wie das des Datenanbieters.
- Seine Proben: Mit 0,5 bp Kosten je Seite würde knapp „Teils“ (+0,7 % pro Jahr, t 0,5). Einstieg 15:30 statt 15:31 und ohne das Jahr 2020 bleibt es „Kippt“.

### 25. Rückprall: Wird man bezahlt, wenn man nach dem Druck kauft? (`rueckprall`)

Rahmen festgeschrieben am 20.12.2026 vor der ersten Rendite. Dieselbe Idee von der anderen Seite, als Swing-Trade: Wenn Händler und gehebelte Fonds zum Schluss verkaufen müssen, ist der Kurs danach zu tief. Im selben Paper dreht der Aktienmarkt einen Teil der letzten halben Stunde in den nächsten Tagen zurück. Baltussen, van Bekkum und Da (2019, Zusammenfassung gelesen): Seit viel Geld in Index-Produkten steckt, folgt bei Indizes auf einen Ausschlag eher die Gegenbewegung.

**Zwei Stufen.** Wir dürfen suchen, aber nur in alten Daten, und jede Variante wird gespeichert.
1. **Suchen:** SPY, QQQ und IWM vom Datenbeginn (2008, QQQ 2011) bis 31.12.2016. Höchste Sharpe Ratio nach Kosten.
2. **Einfrieren:** Der Sieger kommt als Nachtrag hierher und wird gepusht, bevor jemand eine Rendite ab 2017 rechnet.
3. **Prüfen:** einmal, 3.1.2017 bis 12.12.2025.

**24 Varianten.** Signal am Schluss des Tages: Minus von mindestens einer üblichen Tagesschwankung (21 Tage bis zum Vortag) oder Schluss im untersten Fünftel der Tagesspanne. Gamma: egal, oder GEX beim Schlusskurs negativ, oder GEX geteilt durch den üblichen Tagesumsatz (21 Tage) im untersten Drittel der letzten 252 Tage. Haltezeit: ein Tag oder drei Tage. Richtung: nur kaufen, oder spiegelbildlich nach einem Plus auch leer verkaufen. GEX wie bei Nr. 24, aber ohne die Optionen, die an diesem Tag verfallen.

**Handel.** Kauf und Verkauf zum Schlusskurs, je ein Drittel des Kapitals pro ETF, bei drei Tagen Haltezeit in drei Tranchen. Kein Hebel. Kosten 1 bp je Seite. Gerechnet wird über dem sicheren Zins.

**Eingefroren am 20.12.2026 nach der Suche, vor der ersten Rendite ab 2017.** Suchzeit 16.10.2008 bis 30.12.2016 (davor fehlt die Vorgeschichte für Schwankung und Rang). Sieger: **`tief_negativ_3_kauf`**. Das heißt: Schluss im untersten Fünftel der Tagesspanne, GEX beim Schlusskurs negativ, nur kaufen, drei Tage in drei Tranchen. Sharpe Ratio 1,04 nach Kosten gegen 0,78 fürs Halten, Alpha 2,7 % pro Jahr, t-Wert 2,2. Fast gleichauf ohne Gamma-Filter (1,01). Gamma war in der Suche also kaum eine Hilfe. Der Sieger gilt auch dann, wenn sich die Reihenfolge noch leicht verschiebt: Bei IWM fehlten in der Suche die Dividenden, im endgültigen Lauf kommen sie dazu.

**Urteil**
1. Der Vorteil ist echt: Alpha gegen Halten derselben drei ETFs nach Kosten, t-Wert ab 3 (Newey-West, 10 Tage).
2. Er hält durch: über dem Zins ein Plus in beiden Hälften, 2017 bis Juni 2021 und Juli 2021 bis 2025.
3. Gamma hilft: Derselbe Handel bringt an Tagen mit negativem GEX mehr je Kauf als an den übrigen Tagen.
- **Hält:** alle drei. **Teils:** Alpha positiv mit t-Wert ab 2, aber nicht alle drei. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht.** Alle 24 Varianten, Suche gegen Prüfung. Jedes Jahr und jeder ETF. Signal schon um 15:50 Uhr aus Minutenkursen, Kauf zum Schluss. Kauf erst am nächsten Morgen. Doppelte Kosten. Dieselbe Regel mit dem Gamma von SPY bei anderen Index-ETFs. Größter Verlust, Trefferquote, schlechteste Tage, Zeit im Markt.

**Nicht blind.** Wir wissen, dass der US-Markt ab 2017 stark gestiegen ist und Einbrüche meist schnell aufgeholt hat. Deshalb zählt nur das Alpha gegen Halten, nicht die nackte Rendite.

**Folge für 24 und 25.** Die Fonds bleiben bis Ende 2027, wie sie sind. Bei „Hält“ läuft die Regel als Papier-Test mit eingefrorenen Regeln mit.

**Nachträge zu Nr. 25** (20.12.2026, nach dem ersten Lauf)
- Mit den Dividenden von IWM bleibt derselbe Sieger vorn. Ein zweiter Agent hat Suche und Prüfung mit eigenem Code nachgerechnet: gleicher Sieger (Suche Sharpe 1,05), in der Prüfung Alpha 1,65 % pro Jahr, t 1,32, dasselbe Urteil.
- Seine Proben: Kauf erst am nächsten Morgen t 0,58, Signal schon um 15:49 Uhr t 1,47, ohne Gamma-Filter t 1,38.

### 26. Endspurt: Drehen die Verlierer des Tages in der letzten halben Stunde? (`endspurt`)

Festgeschrieben am 20.12.2026 vor der ersten Rendite. Nr. 24 und 25 haben mit drei ETFs zu wenig Wetten, um einen kleinen Vorteil von Glück zu trennen. Hier sind es Hunderte Aktien an jedem Tag. Der Grund: Gegen Schluss kaufen Privatanleger gern die Verlierer des Tages nach, und Leerverkäufer decken sich vor der Nacht ein. Beides drückt die Verlierer nach oben. Baltussen, Da und Soebhag („End-of-Day Reversal“, 2024) finden genau das. Das Paper haben wir nur im Suchergebnis gesehen, nicht geöffnet. Wir lesen es vor dem Artikel. Ein Gegenpaper haben wir noch nicht gelesen.

**Daten.** Minutenkerzen von Hugging Face (syncster-data), 4.1.2016 bis 23.10.2026. Mitglieder des S&P 500 an jedem Tag aus der offenen Liste von fja05680 (GitHub). Ins Repo kommen nur Ergebnisse.

**Bekannte Lücken, vor dem Rechnen geprüft.** Für 620 der 771 Firmen, die seit 2016 im Index waren, gibt es Minutenkurse. Es fehlen vor allem übernommene und pleitegegangene Firmen (zum Beispiel Twitter, Celgene, SVB, First Republic) und Firmen, die später umbenannt wurden. 2017 sind so 79 % der Mitglieder dabei, 2026 98 %. Weil Pleiten fehlen, sieht das Kaufen von Verlierern eher zu gut aus. Splits sind in den Kursen nicht herausgerechnet: Ein Aktientag fällt weg, wenn der Kurs über Nacht um mindestens 30 % springt und das Verhältnis zu einem üblichen Split passt (2, 3, 4, 5, 8, 10, 15, 20, 3/2 und umgekehrt, 3 % Spielraum). Dividenden fehlen. Kurse unter 5 Dollar zählen nicht.

**Handel.** Um die Uhrzeit Z: Rendite jeder Aktie seit dem Schluss des Vortags (oder seit der Eröffnung) aus dem letzten Kurs vor Z. Gekauft werden die schlechtesten A % der Mitglieder, leer verkauft die besten A %, beide Seiten gleich gewichtet, zusammen 100 % des Kapitals. Einstieg zum Mittel der Schlusskurse der fünf Minuten nach Z, Ausstieg zum letzten Kurs vor 16 Uhr. Nichts über Nacht. Eine Aktie braucht an dem Tag Kurse vor Z, im Einstieg und nach 15:55 Uhr. Tage mit verkürztem Handel zählen nicht. Kosten 2 bp beim Einstieg, 1 bp beim Ausstieg (Schlussauktion), also 3 bp je Seite.

**12 Varianten.** Z = 15:00, 15:30 oder 15:45 Uhr. Rendite seit dem Vortag oder seit der Eröffnung. A = 10 oder 20 %. Alle werden gespeichert.

**Suchen und prüfen.** Gesucht wird 2016 bis 2019: höchste Sharpe Ratio der Tagesgewinne nach Kosten. Geprüft wird nur dieser Sieger, 2.1.2020 bis 23.10.2026.

**Urteil**
1. Der Vorteil ist echt: Tagesgewinn nach Kosten positiv, t-Wert ab 3 (Newey-West, 10 Tage).
2. Er hält durch: In mindestens 5 der 7 Jahre 2020 bis 2026 ein Plus, und 2024 bis 2026 zusammen ein Plus.
3. Er hängt nicht an wenigen Tagen: Ohne das beste Hundertstel der Tage bleibt ein Plus.
- **Hält:** alle drei. **Teils:** nicht alle drei, aber Gewinn positiv und t-Wert ab 2. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht.** Alle Varianten, Suche gegen Prüfung. Je Jahr. Nur die Verlierer gekauft und mit SPY abgesichert. Vor Kosten, doppelte Kosten. Große gegen kleinere Firmen (Umsatz). Die schlechtesten Tage. Der mittlere Weg von Verlierern und Gewinnern in der letzten Stunde. Wie viele Mitglieder je Jahr Kurse hatten.

**Nicht blind.** Aus dem Gedächtnis bekannt: Das Paper berichtet einen deutlichen Rückprall in der letzten halben Stunde, vor allem bei Verlierern. Unsere Zahlen kennen wir nicht. Ob nach realistischen Kosten etwas übrig bleibt, ist offen.

**Folge.** Die Fonds bleiben bis Ende 2027, wie sie sind. Bei „Hält“ läuft die Regel als Papier-Test mit eingefrorenen Regeln mit.

**Nachträge zu Nr. 26** (20.12.2026, nach dem ersten Lauf)
- Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: derselbe Sieger (`1500_vortag_10`), dasselbe Urteil, −2,07 bp pro Tag nach Kosten, t −5,1. Alle zwölf Varianten lagen schon in der Suche nach Kosten im Minus.
- Seine Proben: Mit 1 bp Kosten je Seite etwa null. Nur die 100 umsatzstärksten Firmen: auch null. Der Rückprall vor Kosten ist klein: Verlierer +0,9 bp, Gewinner −1,0 bp gegen den Schnitt aller Aktien.
- Das Paper vor dem Artikel gelesen: 1993 bis 2024, vor Kosten 3,55 bis 6,15 bp am Tag, Kosten rechnet es nicht. Dort kommt der Effekt vor allem von den Verlierern, bei uns eher von den Gewinnern.

## Vierte Paper-Runde: Risikoprämien

Nach Nr. 22 bis 26 suchen wir nicht mehr nach Mustern in liquiden Märkten, sondern nach Geld dafür, dass man ein Risiko übernimmt, das andere loswerden wollen. Beide Regeln kommen unverändert aus dem Paper, es gibt keine Suche. Weil wir weiter viele Ideen testen, gilt für „Hält“ wieder ein t-Wert von 3.

### 27. Auktionen: Wird man bezahlt, wenn man dem Staat seine neuen Anleihen abnimmt? (`auktionen`)

Festgeschrieben am 20.12.2026 vor der ersten Rendite. Der Grund: Der US-Staat verkauft fast jede Woche neue Anleihen. Die Händler müssen sie übernehmen und verkaufen vorher, um sich abzusichern. Lou, Yan und Zhang (2013, gelesen): Von 1980 bis Juni 2008 fallen die Kurse in den Tagen vor einer Auktion und erholen sich danach. Ihre Strategie (vor der Auktion leer verkaufen, danach kaufen) kam 1998 bis 2008 nach Kosten auf eine Sharpe Ratio von 0,84. Gegenseite: Somogyi, Wallen und Xu (2025, gelesen) finden, dass die Renditen seit 2010 nach Auktionen nicht mehr fallen. Fleming, Nguyen und Rosenberg (2024, Zusammenfassung gelesen): Händler werden für dieses Risiko weniger bezahlt als früher.

**Daten.** Auktionen von TreasuryDirect: alle Notes und Bonds ohne inflationsgeschützte und variable, auch Aufstockungen, Datum der Auktion. Kurse: ETFs SHY, IEI, IEF und TLT von Yahoo, mit Ausschüttungen. Zins: ^IRX. Zur Ansicht die Renditen der Zinskurve von home.treasury.gov (gemeinfrei). Ins Repo kommen nur Ergebnisse.

**Zuordnung nach ursprünglicher Laufzeit.** SHY: 2 und 3 Jahre. IEI: 3, 5 und 7. IEF: 7 und 10. TLT: 20 und 30.

**Handel.** Für jede passende Auktion an Tag A: leer verkauft vom Schluss sechs Handelstage vor A bis zum Schluss von A, gekauft vom Schluss von A bis zum Schluss fünf Handelstage danach. Überlappen sich Fenster, werden die Positionen addiert und auf −1 bis +1 begrenzt. Je ETF ein Viertel des Kapitals. Gerechnet über dem sicheren Zins: Position mal (Rendite des ETF minus Zins). Kosten 1 bp je gehandelter Einheit, dazu 0,5 % pro Jahr Leihgebühr auf leer verkaufte ETFs.

**Zeit.** Geprüft wird 1.7.2008 bis 30.11.2026, also nach dem Ende der Daten im Paper. Zur Ansicht die Jahre 2002 bis Juni 2008, die das Paper schon kannte.

**Urteil**
1. Der Vorteil ist echt: Tagesgewinn nach Kosten positiv, t-Wert ab 3 (Newey-West, 10 Tage).
2. Er hält durch: nach Kosten ein Plus in beiden Hälften, Juli 2008 bis September 2017 und Oktober 2017 bis November 2026.
3. Die Auktion ist der Grund: Je Auktionstag (alle passenden ETFs gemittelt) liegt die Rendite über dem Zins in den fünf Tagen danach im Schnitt über der in den fünf Tagen davor, t-Wert ab 2 (Newey-West, 2 Auktionen).
- **Hält:** alle drei. **Teils:** nicht alle drei, aber Gewinn positiv und t-Wert ab 2. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht.** Jeder ETF und jedes Jahr. Fenster von 3 und 10 Tagen. Nur kaufen nach der Auktion, ohne leer zu verkaufen. Ohne Auktionen in den letzten fünf Handelstagen eines Monats (am Monatsende steigen Anleihen oft aus einem anderen Grund). Nur erste Ausgaben, ohne Aufstockungen. Doppelte Kosten. Der mittlere Weg der Rendite von 2, 5, 10 und 30 Jahren von zehn Tagen vor bis zehn nach der Auktion, getrennt für 1990 bis Juni 2008 und danach.

**Nicht blind.** Gelesen: Seit 2010 fallen die Renditen nach Auktionen laut Somogyi und anderen nicht mehr. Wir erwarten also wenig. Unsere Zahlen kennen wir nicht.

**Nachträge zu Nr. 27** (20.12.2026, nach dem ersten Lauf)
- Vor dem Rechnen festgelegt: „Fünf Tage davor“ heißt Schluss fünf Handelstage vor A bis Schluss von A, „danach“ Schluss von A bis Schluss fünf Tage danach.
- Ein Fehler in der Regel, kein Rechenfehler: Manche Zwei- und Fünfjährigen werden als Aufstockung alter Sieben- oder Zehnjähriger verkauft. „Nach ursprünglicher Laufzeit“ ordnet 23 Auktionen der Prüfzeit deshalb dem falschen ETF zu. Zur Ansicht mit der Laufzeit beim Verkauf: t-Wert 2,95 statt 2,87, dasselbe Urteil. Es zählt die Regel, wie sie festgeschrieben war.
- Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, +2,5 % pro Jahr, Sharpe 0,62, t-Wert 2,98, nach minus vor der Auktion 16,0 bp mit t 3,57.
- Wichtig für die Einordnung: Seit August 2013, der Veröffentlichung, Sharpe 0,18 und t 0,77. Ohne 2009 bis 2011 t 1,44 (beim zweiten Agent 1,61). Leer verkaufen erst ab der Ankündigung: Sharpe 0,51, t 2,33.
- Vier Auktionen mit ursprünglich 29 Jahren und fünf mit 4 Jahren passen zu keinem ETF und fehlen. Das ändert nichts.

### 28. Währungs-Carry: Zahlt die Zinsdifferenz noch? (`waehrung`)

Festgeschrieben am 20.12.2026 vor der ersten Rendite. Der Grund: Wer sich in Währungen mit tiefen Zinsen Geld leiht und es in Währungen mit hohen Zinsen anlegt, kassiert die Differenz. Dafür trägt er das Risiko eines Absturzes, wenn alle gleichzeitig aussteigen. Das ist die bekannteste Risikoprämie bei Währungen. Daniel, Hodrick und Lu (2017, gelesen): Mit den zehn großen Währungen kam die einfachste Regel von 1976 bis August 2013 auf eine Sharpe Ratio von 0,78, vor Kosten. Das meiste davon kam aus der Wette auf oder gegen den Dollar. Ohne Dollar blieb eine Sharpe Ratio von 0,49, mit Absturz-Risiko. Das ist zugleich die Gegenseite.

**Daten.** Referenzkurse der EZB (täglich seit 1999) für Dollar, Euro, Yen, Pfund, Franken, Austral- und Neuseeland-Dollar, Kanada-Dollar, Norwegen- und Schweden-Krone. Leitzinsen der BIS (täglich). Der Leitzins steht für den Zins, den man in der Währung bekommt. Das Paper nimmt Zinsen am Geldmarkt, die Abweichung wird gemessen (siehe unten). Ins Repo kommen nur Ergebnisse.

**Regel aus dem Paper.** Am letzten Fixing-Tag jedes Monats, mit den Leitzinsen des Vortags: Jede der neun Währungen mit höherem Zins als der Dollar wird mit 1/9 des Kapitals gekauft, jede mit tieferem leer verkauft, gegen Dollar. Gleicher Zins: keine Position. Gehandelt wird zum Fixing, gehalten bis zum nächsten Monatsende. Gewinn je Tag: Kursänderung gegen den Dollar plus Zinsdifferenz (Tage durch 365). Kosten 3 bp auf jede gehandelte Einheit und 1 bp pro Monat auf jede offene Position (Verlängerung der Termingeschäfte).

**Zeit.** Geprüft wird 1.9.2013 bis 30.11.2026, also nach dem Ende der Daten im Paper. Zur Ansicht Januar 1999 bis August 2013, damit man sieht, ob unsere Daten das Paper treffen.

**Urteil**
1. Die Prämie ist echt: Monatsgewinn nach Kosten positiv, t-Wert ab 3 (Newey-West, 3 Monate).
2. Sie hält durch: nach Kosten ein Plus in beiden Hälften, September 2013 bis April 2020 und Mai 2020 bis November 2026.
3. Sie ist keine versteckte Aktienwette: Alpha gegen den S&P 500 (SPY über dem Zins, Monate) positiv.
- **Hält:** alle drei. **Teils:** nicht alle drei, aber Gewinn positiv und t-Wert ab 2. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht.** Jedes Jahr. Die Variante ohne Dollar (die vier höchsten Zinsen ohne Dollar gekauft, die vier tiefsten verkauft) und die drei höchsten gegen die drei tiefsten. Die Zeit vor 2013 zum Vergleich mit dem Paper. Die schlimmsten Monate (Oktober 2008, Januar 2015, März 2020, Juli und August 2024). Dieselbe Regel mit Geldmarktzinsen der OECD (drei Monate), wo es sie gibt. Doppelte Kosten. Was 10 % Carry neben 60 % SPY und 40 % IEF mit dem Depot machen.

**Nicht blind.** Bekannt: Carry stürzte 2008 ab. 2022 bis 2024 waren die Zinsen in Dollar hoch, im August 2024 brach die Yen-Wette ein. Unsere Zahlen kennen wir nicht.

**Folge für 27 und 28.** Die Fonds bleiben bis Ende 2027, wie sie sind. Bei „Hält“ läuft die Regel als Papier-Test mit und wird ein Kandidat ab 2028.

**Nachträge zu Nr. 28** (20.12.2026, nach dem ersten Lauf)
- Vor dem Rechnen festgelegt: „Zins des Vortags“ heißt der letzte Leitzins vor dem Fixing-Tag. Gleich hohe Zinsen bei der Variante „drei gegen drei“: nach Kürzel sortiert.
- Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, +1,24 % pro Jahr, t 1,11, Alpha gegen SPY +2,2 %. Seit 2013 kommen 79 % des Gewinns aus der Zinsdifferenz. Der Dollarzins lag in 75 % der Monate über dem Schnitt der anderen, vor 2013 in 33 %.

### 29. Eindeckungstage: Fallen Aktien, aus denen Leerverkäufer schwer wieder herauskommen? (`eindeckung`)

Festgeschrieben am 20.12.2026 vor der ersten Rendite. Der Grund: Wer eine Aktie leer verkauft, setzt Geld darauf, dass sie zu teuer ist. Je länger er bräuchte, um wieder herauszukommen, desto teurer ist die Wette, und desto sicherer muss er sein. Hong, Li, Ni, Scheinkman und Yan (2016, gelesen) messen das mit den Eindeckungstagen (Days to Cover, DTC): leer verkaufte Aktien geteilt durch den mittleren Tagesumsatz. Von 1988 bis 2012 brachte es 1,19 % im Monat, die Aktien mit wenigen Eindeckungstagen zu kaufen und die mit vielen leer zu verkaufen (gleich gewichtet, t = 6,7). Nach Größe gewichtet waren es 0,67 % (t = 2,2), ohne die kleinsten 20 % der Firmen 0,79 %. Im August bis Oktober 2008, beim Verbot von Leerverkäufen, verlor die nach Größe gewichtete Strategie rund 64 %. Gegenseite: Jacobs und Müller (2020, nur im Suchergebnis gesehen) finden, dass Muster am US-Aktienmarkt nach der Veröffentlichung deutlich schwächer werden.

**Daten.** Leerverkaufte Aktien je Stichtag (zweimal im Monat, von der Börsenaufsicht FINRA gemeldet) mit Eindeckungstagen, Dezember 2017 bis September 2026, auch für Aktien, die es heute nicht mehr gibt. Tagesschlusskurse, Aktienzahl und Börsenwert 2016 bis Oktober 2026. Beides von Hugging Face (syncster-data). Die Herkunft ist dort nicht genau angegeben, deshalb wird geprüft: Eindeckungstage gleich leer verkaufte Aktien durch Tagesumsatz (vor dem Festschreiben geprüft: im Median genau 1,00). Ins Repo kommen nur Ergebnisse.

**Bekannte Lücken, vor dem Rechnen geprüft.** Die Kurse sind nicht um Splits bereinigt (Apple fiel am 31.8.2020 von 499 auf 129 Dollar), Dividenden fehlen. Ein Sprung über Nacht von mindestens 30 % zählt als Split, wenn er zu einem üblichen Verhältnis passt (2, 3, 4, 5, 8, 10, 15, 20, 3/2 und umgekehrt, 3 % Spielraum) und sich die Aktienzahl in den 130 Handelstagen danach passend ändert (15 % Spielraum). Dann wird die Rendite des Tages mit dem genauen Verhältnis gerechnet. Endet der Handel einer Aktie, gilt der letzte Kurs, danach Bargeld. Fehlende Dividenden und fehlende Pleiten wirken gegen die Regel, nicht für sie: Die Aktien mit vielen Eindeckungstagen gehen öfter pleite, die mit wenigen zahlen eher Dividenden.

**Regel aus dem Paper.** Am letzten Handelstag jedes Monats: alle Stammaktien (Kürzel aus 1 bis 5 Buchstaben, keine Optionsscheine, Rechte oder Einheiten), Kurs ab 5 Dollar, Börsenwert ab 500 Mio. Dollar. Eindeckungstage vom letzten Stichtag, der mindestens 14 Tage vor dem Monatsende liegt (die Meldung kommt rund eine Woche nach dem Stichtag). Zehn gleich große Gruppen nach Eindeckungstagen. Die Gruppe mit den wenigsten wird gleich gewichtet gekauft, die mit den meisten gleich gewichtet leer verkauft, je 100 %. Gehalten bis zum nächsten Monatsende.

**Kosten.** 10 bp je gehandeltem Dollar, dazu 3 % pro Jahr Leihgebühr auf die leer verkaufte Seite. Aktien mit vielen Eindeckungstagen sind oft teuer zu leihen.

**Zeit.** Januar 2018 bis September 2026, also ganz nach der Veröffentlichung. Es gibt keine Suche.

**Urteil**
1. Der Vorteil ist echt: Monatsgewinn nach Kosten positiv, t-Wert ab 3 (Newey-West, 3 Monate).
2. Er hält durch: nach Kosten ein Plus in beiden Hälften, Januar 2018 bis April 2022 und Mai 2022 bis September 2026.
3. Er ist kein bekannter Faktor: Alpha gegen die fünf Faktoren von Fama und French und Momentum positiv (Monate, Ken French).
- **Hält:** alle drei. **Teils:** nicht alle drei, aber Gewinn positiv und t-Wert ab 2. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht.** Nach Größe gewichtet. Nur Firmen ab 2 Mrd. Dollar. Ohne Leihgebühr und mit 6 %. Kauf- und Verkaufsseite getrennt gegen alle Aktien. Leerverkaufsquote (leer verkaufte Aktien durch alle Aktien) statt Eindeckungstage. Jedes Jahr. Januar 2021 (Meme-Aktien) und die schlimmsten Monate. Wie viele Aktien je Monat dabei sind und wie viele später verschwinden.

**Nicht blind.** Bekannt: Im Januar 2021 stiegen stark leer verkaufte Aktien wie GameStop um ein Vielfaches. Unsere Zahlen kennen wir nicht.

**Folge.** Die Fonds bleiben bis Ende 2027, wie sie sind. Bei „Hält“ kommen die Eindeckungstage als Warnhinweis auf die Aktienseite und laufen als Papier-Test mit.

**Nachträge zu Nr. 29** (20.12.2026, nach dem ersten Lauf)
- Die erste Rendite ist die vom Februar 2018. Der erste Stichtag in den Daten ist der 29.12.2017, für Januar 2018 gibt es also keinen, der 14 Tage vor dem Monatsende liegt. Geprüft wurden 104 statt 105 Monate. Die erste Hälfte beginnt damit im Februar 2018.
- Weniger Pleiten als gedacht: Nur 117 von 4.061 Kürzeln enden vor Oktober 2026. Der Datensatz enthält also kaum Firmen, die vom Markt verschwunden sind. Das wirkt gegen die Regel, weil solche Firmen öfter auf der leer verkauften Seite stehen. Dazu sind drei Fonds in der Auswahl (GLD, UNG, USO), weil die Kürzel-Regel sie nicht von Aktien trennt.
- Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, −0,03 % im Monat nach Kosten, t −0,08, Alpha −0,37 % im Monat. Vor Kosten +0,38 % (t 1,07). Er fand 520 Splits, ohne Split-Erkennung ändert sich fast nichts. Ohne Januar 2021 bleibt es bei null (t 0,07).
- Die Split-Regel hat eine Lücke, die beim Festschreiben nicht auffiel: Läuft der Kurs am Tag des Splits stark, liegt der Sprung außerhalb der 3 % Spielraum. So fehlen Apple (4 zu 1, Kurs 499 auf 129, also 3,4 % daneben) und Tesla (5 zu 1) am 31.8.2020, und ein paar umgekehrte Splits. An diesem Tag sieht es dann aus, als wären die Aktien eingebrochen. Bei gleicher Gewichtung macht das wenig aus. Kein Urteil ändert sich, weil alle drei Studien weit unter einem t-Wert von 3 liegen und die Gegenrechnungen mit eigener Umsetzung dasselbe zeigen. Für künftige Studien gilt: entweder bereinigte Kurse oder ein Spielraum, der den Kurs des Tages mitrechnet. Die drei Studien werden nicht neu gerechnet.

### 30. Leerverkaufsfluss: Sagt der tägliche Anteil der Leerverkäufe noch etwas voraus? (`leerfluss`)

Festgeschrieben am 20.12.2026 vor der ersten Rendite, bevor das Ergebnis von Nr. 29 bekannt war. Der Grund wie bei Nr. 29: Leerverkäufer wissen oft mehr. Hier zählt nicht der Bestand, sondern der tägliche Fluss. Wang, Yan und Zheng (2020, gelesen) nehmen den Anteil der Leerverkäufe am Tagesumsatz aus den täglichen Dateien der FINRA, gemittelt über fünf Tage. Von 2010 bis 2015 lagen die Aktien mit dem höchsten Anteil in den 20 Tagen danach deutlich hinter denen mit dem tiefsten: gleich gewichtet 5,0 bp pro Tag (rund 12,6 % im Jahr, t = 6,0, gegen drei Faktoren), bei großen Firmen 2,2 bp (t = 5,0). Wichtig: Diese Daten sind seit 2009 jeden Abend öffentlich, der Vorteil hielt also trotzdem. Gegenseite im selben Paper: Plötzliche Sprünge im Anteil sagen nichts voraus.

**Daten.** Tägliche Leerverkaufs- und Gesamtvolumen je Aktie (FINRA, über Hugging Face, syncster-data), August 2018 bis Oktober 2026. Kurse, Aktienzahl und Börsenwert wie bei Nr. 29, mit derselben Split-Korrektur. Ins Repo kommen nur Ergebnisse.

**Regel aus dem Paper.** Jeden Handelstag t: Anteil = Leerverkaufsvolumen durch Gesamtvolumen, Mittel der Tage t−4 bis t (mindestens vier Tage mit Umsatz). Zugelassen wie bei Nr. 29: Stammaktien, Kurs ab 5 Dollar, Börsenwert ab 500 Mio. Dollar am Tag t. Fünf gleich große Gruppen. Die Gruppe mit dem tiefsten Anteil wird gekauft, die mit dem höchsten leer verkauft, gleich gewichtet. Tag t+1 wird übersprungen, gehalten wird von Schluss t+1 bis Schluss t+21. Jeden Tag kommt so eine neue Tranche dazu und eine alte geht, das Depot ist das Mittel der 20 offenen Tranchen. Gehandelt wird nur der Unterschied zum Vortag.

**Kosten.** 10 bp je gehandeltem Dollar, 3 % pro Jahr Leihgebühr auf die leer verkaufte Seite.

**Zeit.** 1. Oktober 2018 bis 21. Oktober 2026, ganz nach den Daten des Papers. Keine Suche.

**Urteil**
1. Der Vorteil ist echt: Tagesgewinn nach Kosten positiv, t-Wert ab 3 (Newey-West, 20 Tage).
2. Er hält durch: nach Kosten ein Plus in beiden Hälften, Oktober 2018 bis Dezember 2022 und Januar 2023 bis Oktober 2026.
3. Er ist kein bekannter Faktor: Alpha gegen die fünf Faktoren von Fama und French und Momentum positiv (Tage, Ken French).
- **Hält:** alle drei. **Teils:** nicht alle drei, aber Gewinn positiv und t-Wert ab 2. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht.** Vor Kosten. Nur Firmen ab 2 Mrd. Dollar. Nach Größe gewichtet. Ohne den übersprungenen Tag. Halten nur 5 Tage. Kauf- und Verkaufsseite getrennt. Jedes Jahr. Zusammen mit Nr. 29 je zur Hälfte.

**Nicht blind.** Bekannt ist nur das Paper bis 2015. Unsere Zahlen kennen wir nicht.

**Folge.** Wie bei Nr. 29.

**Nachträge zu Nr. 30** (20.12.2026, nach dem ersten Lauf)
- Unser Anteil zählt nur die Geschäfte, die der FINRA außerhalb der Börsen gemeldet werden (im Median 48 % Leerverkäufe). Das Paper zählte die Börsen dazu. Das haben wir beim Festschreiben nicht genau geprüft. Es kann den Unterschied zum Paper zum Teil erklären.
- Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, −1,16 bp am Tag nach Kosten, t −1,46, Alpha −1,38 bp. Vor Kosten +1,13 bp, Handel und Leihgebühr kosten zusammen 2,3 bp. Halb Nr. 29, halb Nr. 30 bringt nach Kosten −0,04 % im Monat, die beiden laufen eng zusammen (Korrelation 0,68).

### 31. Insider: Wird man bezahlt, wenn man den Käufen der Chefs folgt, die nur selten kaufen? (`insider`)

Festgeschrieben am 20.12.2026 vor der ersten Rendite. Der Grund: Vorstände und Aufsichtsräte wissen mehr über ihre Firma als jeder andere. Sie müssen jeden Kauf und Verkauf innerhalb von zwei Arbeitstagen bei der SEC melden (Formular 4), danach ist er öffentlich. Viele dieser Geschäfte sind Routine, zum Beispiel jedes Jahr im selben Monat. Cohen, Malloy und Pomorski (2012, gelesen) trennen sie ab: Wer in drei Jahren hintereinander im selben Kalendermonat gehandelt hat, ist „Routine“, wer in jedem der drei Jahre gehandelt hat, aber ohne dieses Muster, ist „gezielt“. Von 1989 bis 2007 brachte es 82 bp im Monat nach fünf Faktoren, die Aktien mit gezielten Käufen zu kaufen und die mit gezielten Verkäufen leer zu verkaufen (nach Börsenwert gewichtet, t = 2,15, gleich gewichtet 180 bp). Routine-Geschäfte brachten nichts. Gegenseite: Eine Studie zu Käufen von CEOs und CFOs um die Finanzkrise (EFMA 2013, Zusammenfassung gelesen) findet weniger Information darin, als frühere Arbeiten sagen.

**Daten.** Insider-Datensätze der SEC (Formulare 3, 4 und 5, vierteljährlich, 2006 bis Juni 2026, nach Datum der Meldung). Kurse, Aktienzahl und Börsenwert wie bei Nr. 29, mit derselben Split-Korrektur, 2016 bis Oktober 2026. Ins Repo kommen nur Ergebnisse.

**Welche Geschäfte.** Formular 4 (ohne Änderungen 4/A), Aktien, nicht Optionen: Kauf am Markt (Code P) und Verkauf am Markt (Code S), Preis über null. Melder: Vorstände, Aufsichtsräte und Großaktionäre über 10 %, nicht „Other“. Mehrere Melder auf einer Meldung: Das Geschäft zählt einmal, als gezielt, wenn mindestens ein Melder gezielt ist und keiner Routine.

**Einteilung wie im Paper.** Zu Beginn jedes Jahres Y: Ein Melder ist eingeteilt, wenn er in jedem der Jahre Y−1, Y−2 und Y−3 mindestens ein Kauf- oder Verkaufsgeschäft hatte (nach Handelstag). Routine, wenn es einen Kalendermonat gibt, in dem er in allen drei Jahren gehandelt hat. Sonst gezielt. Nicht eingeteilte zählen nicht.

**Depot.** Am letzten Handelstag jedes Monats t: Für jede Firma zählen die gezielten Käufe und Verkäufe, die in Monat t gemeldet wurden, in Dollar. Mehr gekauft als verkauft: Kaufgruppe. Mehr verkauft: Verkaufsgruppe. Zugelassen wie bei Nr. 29: Kurs ab 5 Dollar, Börsenwert ab 500 Mio. Dollar, Kürzel aus der Meldung gleich Kürzel in den Kursen. Kaufgruppe gekauft, Verkaufsgruppe leer verkauft, je nach Börsenwert gewichtet, gehalten bis zum nächsten Monatsende. Hat eine Seite weniger als fünf Aktien, bleibt der Monat in Cash.

**Kosten.** 10 bp je gehandeltem Dollar, 1 % pro Jahr Leihgebühr auf die leer verkaufte Seite (Aktien mit Insider-Verkäufen sind meist leicht zu leihen).

**Zeit.** Gebildet von Januar 2016 bis Juni 2026, Renditen Februar 2016 bis Juli 2026. Ganz nach dem Ende der Daten im Paper. Keine Suche.

**Urteil**
1. Der Vorteil ist echt: Monatsgewinn nach Kosten positiv, t-Wert ab 3 (Newey-West, 3 Monate).
2. Er hält durch: nach Kosten ein Plus in beiden Hälften, Februar 2016 bis April 2021 und Mai 2021 bis Juli 2026.
3. Er ist kein bekannter Faktor: Alpha gegen die fünf Faktoren von Fama und French und Momentum positiv.
- **Hält:** alle drei. **Teils:** nicht alle drei, aber Gewinn positiv und t-Wert ab 2. **Kippt:** sonst.

**Nur zur Ansicht, zählt nicht.** Gleich gewichtet. Nur die Kaufgruppe gegen alle zugelassenen Aktien (das kann jeder ohne Leerverkauf). Routine-Geschäfte statt gezielter. Alle Käufe ohne Einteilung. Nur Firmen ab 2 Mrd. Dollar. Vor Kosten. Jedes Jahr. Zahl der Aktien je Seite.

**Nicht blind.** Unsere Zahlen kennen wir nicht. Bekannt ist, dass Insider-Käufe in Abstürzen wie März 2020 stark zunehmen.

**Folge.** Die Fonds bleiben bis Ende 2027, wie sie sind. Bei „Hält“ kommen gezielte Insider-Käufe als Hinweis auf die Aktienseite und laufen als Papier-Test mit.

**Nachträge zu Nr. 31** (21.12.2026, nach dem ersten Lauf)
- Die SEC hat das zweite Quartal 2026 noch nicht veröffentlicht (Abruf am 20.12.2026: Datei nicht gefunden). Die Daten enden deshalb im März 2026. Gebildet wurde bis März 2026, die zweite Hälfte reicht nur bis zum Ende der Daten. Im Code steht das Ende jetzt aus den Daten, nicht fest.
- Eine Meldung zählt nur, wenn ihr Kürzel in den Kursen vorkommt. Bei der Gegenrechnung fanden sich nur 57 % der Firmen mit gezielten Meldungen unter demselben Kürzel.
- Die Lücke in der Split-Regel (siehe Nachträge zu Nr. 29) trifft hier auch den Vergleich „nur kaufen, gegen alle“, weil Apple und Tesla nach Börsenwert viel Gewicht haben. Diese Zahl ist deshalb unsicher.
- Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, −0,71 % im Monat nach Kosten, t −1,53, Alpha −0,59 %. Vor Kosten −0,32 %. 2024 kostete allein 52 %, vor allem wegen Nvidia auf der leer verkauften Seite, danach Apple, Microsoft und Broadcom. Ohne 2024 bleibt −0,17 % im Monat (t −0,42). Gleich gewichtet −0,57 % (t −1,91).

### 32. Leitplanken: Darf man mehr entnehmen, wenn man in schlechten Jahren kürzt? (`leitplanken`)

Festgeschrieben am 21.12.2026, vor der ersten Rechnung. Guyton und Klinger (2006, geöffnet): Mit vier Entscheidungsregeln reicht bei mindestens 65 % Aktien eine Anfangsentnahme von 5,2 bis 5,6 % 40 Jahre lang, mit 99 % Sicherheit. Gerechnet haben sie das mit Zufallsrenditen (Monte Carlo) nach den Kennzahlen von 1973 bis 2004 und von 1928 bis 2004. Gegenseite: Fitzpatrick und Tharp (Kitces, geöffnet): Auf echten Verläufen kürzen die Regeln das Einkommen tief, bei 60/40 und 4,3 % Anfang um bis zu 54 % (Start Oktober 1965). Neu für das Paper sind bei uns die echten Verläufe: jeder Startmonat seit 1926, mit 1929 und 1966 in der richtigen Reihenfolge.

- **Daten:** die Monatsrenditen aus `krisen.json` wie im Entnahme-Rechner. 65 % US-Aktien und 35 % US-Staatsanleihen, jeden Monat zurückgestellt. Keine Kosten, wie im Paper.
- **Auszahlung:** jeden Monat ein Zwölftel des Jahresbetrags am Monatsanfang. Reicht das Depot nicht für eine volle Rate, ist das Geld aufgebraucht.
- **Regeln, am Anfang jedes Jahres ab dem zweiten, in dieser Reihenfolge:**
  1. Inflation: Der Jahresbetrag folgt den Verbraucherpreisen der letzten zwölf Monate, höchstens plus 6 %. Fallen die Preise, sinkt er mit.
  2. Entnahmeregel: Die Anpassung entfällt, wenn der Mix in den letzten zwölf Monaten ein Minus gemacht hat und der angepasste Betrag mehr als den Anfangssatz vom heutigen Depot ausmacht.
  3. Kapitalschutz: Macht der angepasste Betrag mehr als das 1,2-Fache des Anfangssatzes vom heutigen Depot aus, wird stattdessen der Vorjahresbetrag um 10 % gekürzt. Gilt nicht in den letzten 15 Jahren.
  4. Wohlstand: Macht er weniger als das 0,8-Fache aus, steigt er um 10 %.
  Die Portfolioregel des Papers (Übergewichte verkaufen, feste Reihenfolge der Entnahme) bilden wir nicht nach.
- **Starts:** jeder Monat mit 40 vollen Jahren Daten.
- **Frage 1, das Paper:** Reicht das Geld mit 5,2 % Anfang 40 Jahre lang in mindestens 99 % der Starts?
- **Frage 2, die Gegenseite:** Liegt das Einkommen in Kaufkraft in mehr als 10 % der Starts irgendwann mehr als 25 % unter dem ersten Jahr?
- **Urteil:** Hält, wenn Frage 1 Ja und Frage 2 Nein. Teils, wenn Frage 1 Ja und Frage 2 Ja, oder wenn das Geld in 95 bis 99 % der Starts reicht. Kippt, wenn es in weniger als 95 % reicht.
- **Zum Vergleich:** derselbe Mix mit festem Betrag von 5,2 % ohne Regeln, und der höchste Anfangssatz in Schritten von 0,1 Prozentpunkten, bei dem das Geld mit Regeln in 99 % der Starts reicht.
- **Familienfrage, für die Fallstudie und nicht Teil des Urteils:** Familie Berger mit denselben Regeln, 3,0 % Anfang, 0,6 % Kosten, 50 Jahre, die sechs Mixe der Fallstudie. Ja, wenn mindestens ein Mix alles drei schafft: Das Geld reicht in allen Starts. Die Schmerzgrenze hält wie in der Fallstudie (Depotauszug in den ersten fünf Jahren jeder der sieben Krisen nie unter 70 von 100). Das Einkommen fällt in Kaufkraft in keinem Start unter 75 % des ersten Jahres. Für jeden Mix stehen alle Werte und der Anteil „Vermögen erhalten“ im Ergebnis.
- **Was schon bekannt war:** die Fallstudie (mit festem Betrag hält kein Mix die Schmerzgrenze, wegen 1929), die Zahlen von Fitzpatrick und Tharp und, nur im Suchergebnis gesehen, Jeske (2017): Bei Start 1966 und 4 % fiel das Einkommen um 59 %.

**Nachträge zu Nr. 32** (21.12.2026)
- Ein Fehler vor dem ersten Ergebnis: Der erste Lauf brach ab, weil das Fünf-Jahres-Fenster der Krise 2022 über das Ende der Daten hinausreichte. Behoben, die Restjahre für den Kapitalschutz zählen dabei vom ganzen 50-Jahres-Plan.
- Lesarten: Die Entnahmeregel lässt die Anpassung auch bei fallenden Preisen ausfallen, der Betrag bleibt dann gleich. Der tiefste Depotauszug zählt den Startwert 100 mit.
- Ein zweiter Agent hat alles mit eigenem Code nachgerechnet und kam auf dieselben Zahlen: Das Geld reicht in 100 % der Starts, das Einkommen fiel in 60,4 % um mehr als 25 %, am tiefsten auf 30,0 % (Start März 1965). Familienfrage: Nein. Er zählt den Startwert beim Depotauszug nicht mit, deshalb steht bei Vier Viertel 1973 bei ihm 102,3 statt 100. Der Deckel von 6 % bei der Inflation griff in 19,6 % der Jahre.

### 33. Risiko-Leitplanken: Kürzen Leitplanken nach dem Risiko des Plans weniger tief? (`risikoplanken`)

Festgeschrieben am 21.12.2026, vor der ersten Rechnung. Fitzpatrick und Tharp (Kitces, geöffnet) schlagen statt fester Grenzen beim Entnahmesatz Leitplanken nach der Erfolgswahrscheinlichkeit des ganzen Plans vor: Start bei 80 %, steigt die Wahrscheinlichkeit auf 100 %, wird die Entnahme auf das 80-%-Niveau erhöht, fällt sie auf 25 %, wird sie auf das 45-%-Niveau gekürzt. In ihren vier Beispielen kürzt das viel weniger als Guyton und Klinger, etwa 8 % statt 45 % bei Start 1936. Gegenseite: die Regeln von Guyton und Klinger aus Nr. 32, und dass die Methode an Annahmen über künftige Renditen hängt. Wie sie die Wahrscheinlichkeit rechnen, steht im Artikel nicht. Wir legen es hier fest.

- **Daten und Mix wie Nr. 32:** Monatsrenditen aus `krisen.json`, 65 % US-Aktien und 35 % US-Staatsanleihen, jeden Monat zurückgestellt, keine Kosten, 40 Jahre, jeder Startmonat mit 40 vollen Jahren.
- **Erfolgswahrscheinlichkeit P(w, h):** Anteil von 10.000 erfundenen Verläufen, in denen eine gleichbleibende Entnahme in Kaufkraft von w des heutigen Depots h Jahre lang reicht. Jährliche Schritte, Entnahme am Jahresanfang. Die Jahresrenditen in Kaufkraft sind unabhängig und lognormal, Mittel und Schwankung der logarithmierten Monatsrenditen des Mix in Kaufkraft über die ganzen Daten (Januar 1926 bis November 2026), mal 12 und mal Wurzel aus 12. Kosten werden vom Mittel abgezogen. Fester Zufallsstart 33. Gitter für w: 0 bis 20 % in Schritten von 0,05 Prozentpunkten.
- **Das weiß zu viel:** Die Kennzahlen kommen aus der ganzen Geschichte, auch aus Jahren nach dem jeweiligen Start. So haben es auch Guyton und Klinger gemacht. Als Gegenprobe rechnen wir alles noch einmal mit einem Prozentpunkt weniger Rendite im Jahr. Die Gegenprobe zählt nicht fürs Urteil.
- **Start:** Die erste Jahresentnahme ist der größte Satz auf dem Gitter mit P ≥ 80 % über 40 Jahre, mal 100.
- **Am Anfang jedes Jahres ab dem zweiten:** Erst steigt der Jahresbetrag voll mit den Verbraucherpreisen der letzten zwölf Monate. Dann wird P für den heutigen Satz (Jahresbetrag geteilt durch Depot) und die Restjahre gerechnet. Ist P = 100 %, wird der Betrag auf den größten Satz mit P ≥ 80 % gesetzt. Ist P ≤ 25 %, auf den größten Satz mit P ≥ 45 %. Sonst bleibt er.
- **Auszahlung:** jeden Monat ein Zwölftel am Monatsanfang. Reicht das Depot nicht für eine volle Rate, ist das Geld aufgebraucht.
- **Frage 1:** Reicht das Geld 40 Jahre lang in mindestens 99 % der Starts?
- **Frage 2:** Liegt das Einkommen in Kaufkraft in höchstens 10 % der Starts irgendwann mehr als 25 % unter dem ersten Jahr?
- **Urteil:** Hält, wenn Frage 1 und Frage 2 Ja. Teils, wenn Frage 1 Ja und Frage 2 Nein, aber der Anteil mit mehr als 25 % Kürzung kleiner ist als bei Guyton und Klinger in Nr. 32 (60,4 %). Kippt sonst.
- **Zum Vergleich:** Startsatz, tiefstes Einkommen und Median des tiefsten Einkommens, Anteil „Vermögen erhalten“, und dieselben Zahlen für Nr. 32.
- **Familienfrage wie in Nr. 32,** nicht Teil des Urteils: Familie Berger startet mit ihrem Bedarf von 3,0 %, dann dieselben Risiko-Leitplanken mit P für ihren Mix, 0,6 % Kosten, 50 Jahre. Ja, wenn mindestens ein Mix alles drei schafft: Das Geld reicht in allen Starts, die Schmerzgrenze hält (Depotauszug in den ersten fünf Jahren jeder Krise nie unter 70, Startwert zählt mit), das Einkommen fällt in Kaufkraft in keinem Start unter 75 % des ersten Jahres.
- **Was schon bekannt war:** alle Ergebnisse von Nr. 32 und der Fallstudie. Mit Guyton und Klinger fiel das Depot 1929 bei jedem Mix fast genauso tief wie mit festem Betrag, und das Einkommen fiel bei jedem Mix unter 75 %.

**Nachträge zu Nr. 33** (21.12.2026, nach dem ersten Lauf)
- Ein Fehler in unserer Regel: Das Gitter endet bei 20 %. In den letzten Jahren eines Plans wäre viel mehr tragbar, die Regel setzt den Betrag dort aber höchstens auf 20 % des Depots. Das kürzt kurz vor Schluss künstlich. Bei 95 der 309 Starts mit mehr als 25 % Kürzung lag das Tief in den letzten drei Jahren.
- Lesart bei uns: Liegt der heutige Satz zwischen zwei Gitterpunkten, zählt der nächsthöhere. Über 20 % gilt P = 0.
- Ein zweiter Agent hat alles mit eigenem Code nachgerechnet. Er rechnet P für jeden Satz genau aus den 10.000 Verläufen, auch über 20 %. Startsatz (4,6 %) und Urteil (Teils) sind gleich. Wegen des Randes weichen die Kürzungen ab: Mehr als 25 % gekürzt in 46,4 % der Starts statt 42,2 %, tiefstes Einkommen 26,9 % statt 41,9 %, Median des tiefsten Einkommens 81,6 % statt 86,0 %. Ohne die letzten drei Jahre stimmen beide fast überein: 30,6 % und 30,7 %. Neu im Ergebnis steht deshalb auch diese Zahl. Familienfrage bei beiden: Nein.

### 34. Ratsche: Schützt Dybvigs Regel die Ausgaben, ohne zu viel zu kosten? (`ratsche`)

Festgeschrieben am 21.12.2026, vor der ersten Rechnung. Dybvig (1999, Financial Analysts Journal, Entwurf vom Oktober 1998 geöffnet) koppelt Ausgabe und Mix: Die Ausgabe in Kaufkraft wird nie gekürzt. Ein geschützter Teil des Depots, Jahresausgabe geteilt durch den realen sicheren Zins r, liegt sicher. Das Kissen, also der Rest, liegt mal K in Aktien. Fällt die Ausgabe unter r* mal Depot, wird sie sofort auf r* mal Depot angehoben, die Ratsche. In den Bildern des Papers: r* = 1,5 %, K = 1, für die Rechnung ein fester realer Zins von 3,5 %, kurze Staatspapiere als sicherer Teil, S&P 500 als Aktien, monatlich angepasst, Daten von etwa 1950 bis 1990. Das Paper sagt selbst: Die Anfangsausgabe muss niedriger sein als bei üblichen Regeln, und einen real sicheren Zins gab es damals kaum. Gegenseite: Huang, Forsyth und Vetzal (2006, Arbeitspapier, geöffnet): Eine Ausgabe zu garantieren ist teuer, im Grundfall rund 40 % des Kapitals, und Dybvig erreicht den Schutz durch eine niedrigere Anfangsausgabe. Neu für das Paper sind bei uns die Jahre vor 1950 und nach 1990.

- **Daten:** Monatsrenditen aus `krisen.json`. Aktien als riskanter Teil, Cash (dreimonatige Staatspapiere, vor 1934 ohne Zinsen) als sicherer Teil, wie im Paper. Keine Kosten, wie im Paper.
- **Ablauf in jedem Monat:** (1) Die Jahresausgabe steigt mit den Verbraucherpreisen des Vormonats. (2) Liegt sie unter r* mal Depot, wird sie auf r* mal Depot angehoben. (3) Reicht das Depot nicht für ein Zwölftel, ist das Geld aufgebraucht. Sonst wird ein Zwölftel entnommen. (4) Geschützt ist Jahresausgabe durch r. Kissen ist Depot minus geschützter Teil, mindestens null. Aktien sind K mal Kissen, der Rest liegt sicher. (5) Dann wirken die Renditen des Monats. Gekürzt wird nie.
- **Parameter wie im Paper:** r = 3,5 %, r* = 1,5 %, K = 1.
- **Anfangsausgabe:** 2,5 % des Depots, die Mitte zwischen r* und r, wo das Paper die Ausgabe sieht. Zum Vergleich 1,5 % und 3,5 %.
- **Klassische Regel aus dem Paper zum Vergleich:** je zur Hälfte Aktien und Staatsanleihen, monatlich zurückgestellt. Alle zwölf Monate wird die Jahresausgabe neu gesetzt auf 4,5 % vom Mittel der letzten 60 Monatsendstände (am Anfang so viele, wie es gibt, der Startwert zählt mit), dazwischen bleibt sie gleich. Ausgezahlt wird monatlich ein Zwölftel.
- **Starts:** jeder Monat mit 40 vollen Jahren Daten.
- **Frage 1, das Paper:** Reicht das Geld mit Ratsche und 2,5 % Anfang 40 Jahre lang in mindestens 99 % der Starts, ohne dass die Ausgabe je gekürzt wird?
- **Frage 2, die Gegenseite:** Ist die Summe der Ausgaben in Kaufkraft über 40 Jahre mit Ratsche in mehr als der Hälfte der Starts kleiner als mit der klassischen Regel?
- **Urteil:** Hält, wenn Frage 1 Ja und Frage 2 Nein. Teils, wenn Frage 1 Ja und Frage 2 Ja, oder wenn das Geld in 95 bis 99 % der Starts reicht. Kippt, wenn es in weniger als 95 % reicht.
- **Gemeldet dazu:** wie oft die klassische Regel die Ausgabe in Kaufkraft irgendwann um mehr als 10 % und mehr als 25 % unter das erste Jahr drückt; Mittel der Ausgabe im Jahr 40 gegen Jahr 1 bei beiden Regeln; der Anteil der Monate, in denen das Depot unter dem geschützten Teil liegt; der mittlere Aktienanteil; dieselbe Ratsche mit Staatsanleihen statt Cash als sicherem Teil.
- **Familienfrage, Teil 5 der Fallstudie und nicht Teil des Urteils:** Familie Berger mit der Ratsche, Parameter wie oben, 0,6 % Kosten auf das ganze Depot, 50 Jahre, Ziele 1 bis 3 und die Krisenfenster wie in der Fallstudie. Gesucht ist der höchste Anfangssatz zwischen 1,0 und 3,5 % in Schritten von 0,1 Prozentpunkten, bei dem Ziel 1 und Ziel 2 halten, mit Cash als sicherem Teil. Ja, wenn er über den 1,9 % aus Teil 4 liegt. Gemeldet werden für 3,0 % und für den gefundenen Satz alle drei Ziele und der Stand je Krise, dazu dieselbe Suche mit Staatsanleihen als sicherem Teil.
- **Was schon bekannt war:** die Fallstudie Teil 1 bis 4 (bester Satz mit beiden Zielen und kaufbaren Anlagen: 1,9 %), die Bilder des Papers (keine Kürzung von etwa 1950 bis 1990), das Ergebnis von Huang, Forsyth und Vetzal. Allgemein bekannt ist, dass kurze US-Staatspapiere real im Schnitt wenig gebracht haben, in den 1940er- und 1970er-Jahren unter null. Mit der Ratsche haben wir noch nie gerechnet.

**Nachträge zu Nr. 34** (21.12.2026)
- Erster Lauf: **Kippt.** Mit 2,5 % Anfang reicht das Geld 40 Jahre nur in 72,1 % der Starts (204 von 732 aufgebraucht, am frühesten beim Start im November 1939 nach 301 Monaten). In 100 % der Starts gibt die Ratsche insgesamt weniger aus als die klassische Regel, im mittleren Start 56,5 % davon. Mit 1,5 % Anfang reicht es immer, mit 3,5 % in 11,2 %, mit Staatsanleihen als sicherem Teil in 84,2 %. Die klassische Regel drückt die Ausgabe in 89,1 % der Starts irgendwann um mehr als 10 % und in 82,0 % um mehr als 25 % unter das erste Jahr.
- Familienfrage: **Nein.** Kein Satz von 1,0 bis 3,5 % schafft Ziel 1 und Ziel 2, weder mit Cash noch mit Staatsanleihen. Mit Cash reicht das Geld nie in allen Starts, bei 1,0 bis 1,5 % in 85,0 % (ohne Kosten immer). Ziel 2 hält ab 2,8 %. Mit Staatsanleihen reicht es bis 1,6 %, Ziel 2 hält nur von 2,7 bis 3,0 %.
- Zwei Fehler in unserer Zählung, gefunden von der Gegenrechnung und vor dem Artikel behoben: Der Anteil der Monate unter dem Schutz und der Aktienanteil zählten Monate nach dem Aufbrauchen mit (vorher 37,1 % und 11,7 %, jetzt 39,2 % und 21,2 %, gezählt über alle Monate mit Geld). Und für „Jahr 40 gegen Jahr 1“ stand der Median statt des festgeschriebenen Mittels (jetzt 0,896 für die Ratsche und 1,177 für die klassische Regel). Kein Kriterium und kein Urteil ändert sich.
- Nach dem ersten Lauf ergänzt, ohne Einfluss auf das Urteil: die Starts im Jahr 1950, 40 Jahre bis 1990, etwa der Zeitraum der Bilder im Paper. Dort reicht das Geld immer, der Schutz hält in jedem Monat, und die klassische Regel fällt in jedem dieser Starts auf höchstens 54,8 % des ersten Jahres. Dazu die realen Renditen von Cash: 0,23 % pro Jahr über alles, 1,06 % von 1950 bis 1989, −4,6 % von 1940 bis 1951.
- Gegenrechnung durch einen zweiten Agenten mit eigenem Code, nur nach diesen Regeln: alle Zahlen oben stimmen überein. Seine Einwände: Der reale Zins von 3,5 % ist angenommen, nicht verdient. Frage 2 ist mit 2,5 gegen 4,5 % Anfang fast eingebaut. Ein Teil der klassischen Kürzungen kommt aus der Regel selbst, weil der Schnitt nicht mit den Preisen steigt.

### 35. Komplexität: Sagen Modelle mit mehr Parametern als Daten den Markt voraus, oder ist das nur Momentum? (`komplex`)

Festgeschrieben am 21.12.2026, vor der ersten Rechnung. Kelly, Malamud und Zhou (2024, Journal of Finance, geöffnet, KMZ): Aus 15 bekannten Prädiktoren von Welch und Goyal werden bis zu 12.000 zufällige nichtlineare Merkmale (Random Fourier Features). Eine Ridge-Regression lernt daraus in einem rollenden Fenster von nur 12 Monaten, also mit viel mehr Parametern als Daten, wann man im US-Aktienmarkt sein soll. Von 1930 bis 2020 bringt das ein Sharpe-Verhältnis von 0,47 und gegenüber dem Markt ein Information Ratio von 0,31 (t = 2,9). Gegenseite: Nagel (2025, NBER Working Paper 34104, geöffnet): Mit so wenig Daten wird die Vorhersage zu einem gewichteten Mittel der letzten 12 Renditen, die jüngsten zählen am meisten, und je unruhiger die Prädiktoren, desto kleiner die Wette. Das ist Momentum mit Volatilitätssteuerung. Gegen Markt und dieses Momentum bleibt bei ihm kein Alpha übrig (t = 0,95).

- **Daten:** die Monatsdatei von Amit Goyal (Welch und Goyal, aktueller Stand, öffentliche Google-Tabelle), nur auf GitHub geladen. Rendite: CRSP Value-Weighted mit Dividenden minus Rfree. Im Ergebnis stehen nur Kennzahlen, keine Reihen.
- **15 Prädiktoren wie bei KMZ:** dfy (BAA minus AAA), infl (einen Monat später, weil die Zahl erst dann bekannt ist), svar, de, lty, tms (lty minus tbl), tbl, dfr (corpr minus ltr), dp, dy, ltr, ep, b/m, ntis und die Überrendite des Vormonats. Logarithmen für dp, dy, ep, de.
- **Aufbereitung wie bei KMZ:** Jeder Prädiktor wird durch seine Standardabweichung aller Monate bis heute geteilt, mindestens 36 Monate, nicht entmittelt. Die Zielrendite R wird durch die Wurzel des Mittels der letzten 12 quadrierten Renditen geteilt (bis zum Monat davor).
- **Merkmale:** 6.000 Zufallsrichtungen ω aus der Standardnormalverteilung, je sin(2·ω'G) und cos(2·ω'G), zusammen P = 12.000. Im Fenster wird jedes Merkmal durch seine Standardabweichung über die 12 Trainingsmonate geteilt, das Merkmal für die Vorhersage durch dieselbe Zahl.
- **Schätzung:** Ridge mit z = 10³ wie in der Hauptzeile von KMZ, gelernt auf den 12 Paaren (Merkmal im Monat s, Rendite im Monat s+1) bis heute. Die Vorhersage ist zugleich die Position. Abweichung vom Paper: KMZ mitteln Kennzahlen über 1.000 Ziehungen, wir mitteln die Vorhersage über 100 Ziehungen (Zufallsstart 35).
- **Momentum nach Nagel:** Vorhersage gleich Kehrwert der mittleren Varianz der 15 Prädiktoren im Fenster mal dem linear fallend gewichteten Mittel der letzten 12 Zielrenditen (Gewichte 12/78 bis 1/78). Dieselbe Zielrendite wie oben.
- **Kennzahlen:** Rendite der Strategie gleich Position mal Zielrendite des nächsten Monats. Sharpe-Verhältnis mal Wurzel aus 12. Alpha aus der Regression auf die Zielrendite des Markts, Information Ratio gleich Alpha durch Reststreuung mal Wurzel aus 12, t-Werte mit Newey-West und 6 Lags.
- **Zeitraum:** vom ersten Monat mit allen Daten bis zum letzten in der Datei.
- **Frage 1, das Paper:** Hat die Strategie gegenüber dem Markt ein Alpha mit t ≥ 2?
- **Frage 2, die Gegenseite:** Fällt der t-Wert des Alphas unter 2, wenn man zusätzlich das Momentum nach Nagel in die Regression nimmt?
- **Urteil:** Hält, wenn Frage 1 Ja und Frage 2 Nein. Teils, wenn Frage 1 Ja und Frage 2 Ja: Es funktioniert, aber es ist Momentum. Kippt, wenn Frage 1 Nein.
- **Gemeldet dazu:** dieselben Zahlen für 1930 bis 1974, 1975 bis 2020 und ab 2021 (nach dem Paper, nur zur Ansicht, zu kurz für ein Urteil); die Korrelation zwischen beiden Strategien; das Momentum allein; KMZ ohne Schrumpfung (z = 10⁻³); dieselbe Rechnung mit Rohrenditen statt standardisierter Zielrendite, wie Nagel; ein Kontrolllauf mit Merkmalen aus reinem Zufall statt Prädiktoren.
- **Was schon bekannt war:** die Zahlen beider Papers oben. Dazu sagt Nagel, dass fast der ganze Gewinn bis in die 1970er-Jahre entstand, und dass dieselbe Methode auf künstlichen Daten mit Umkehr statt Momentum Geld verliert. Ein „Teils“ ist deshalb wahrscheinlich. Neu für uns: die eigene Nachrechnung, die Jahre ab 2021 und der Kontrolllauf mit Zufallsmerkmalen.

**Nachträge zu Nr. 35** (21.12.2026)
- Lesarten, vor dem ersten Lauf im Code festgehalten: Standardabweichung der Prädiktoren ab dem ersten Monat, in dem alle 15 vorliegen (Dezember 1926), mit ddof = 1. Die Merkmale im Fenster mit ddof = 0. Kontrolllauf: 15 Zufallsreihen als AR(1) mit der Autokorrelation des jeweiligen echten Prädiktors, Momentum dort aus diesen Reihen.
- Die Google-Tabelle von Goyal endet im Dezember 2023. Neuere Daten gibt es auf seiner Seite in einer anderen Datei, die nehmen wir nicht. „Ab 2021“ sind deshalb nur 36 Monate.
- Erster Lauf auf GitHub: **Teils.** Dezember 1930 bis Dezember 2023, 1.117 Monate. Hauptzeile: Sharpe 0,37 (Markt 0,50), Alpha-t gegen den Markt 2,00 (IR 0,22), mit Momentum 1,12 (IR 0,11), Korrelation mit dem Momentum 0,62. 1930 bis 1974: 1,80 und 0,56. 1975 bis 2020: 1,06 und 1,26. Ab 2021: −0,38 und −0,38. Ohne Schrumpfung 1,75 und 1,05, mit Rohrenditen 2,69 und 1,18, Kontrolllauf −0,45 und −0,73.
- Gegenrechnung durch einen zweiten Agenten mit eigenem Code: dasselbe Urteil, keine Fehler im Rechenkern. Er teilt jeden Prädiktor durch die Streuung seiner ganzen Geschichte in der Datei, also teils ab 1871. Damit kommt er auf 2,32 gegen den Markt und 1,62 mit Momentum. Mit unserem Schnitt und unserer Reihenfolge der Ziehungen bekommt er genau 2,001 und 1,122. Unsere Lesart passt zu KMZ, deren Test erst 1930 beginnt, weil die Standardisierung 36 Monate ab 1926 braucht. In beiden Lesarten ist Frage 2 ein Ja.
- Seine Einwände: Frage 1 steht auf der Kippe (t = 2,0014). Im Zeitraum des Papers, 1930 bis 2020, kommt er auf t = 2,39 und IR 0,26 statt 2,9 und 0,31 bei KMZ. Zusätzlich, nicht in dieser Regel: Mit reinen Irrfahrten statt Prädiktoren findet er gegen den Markt t = 2,06, mit Momentum 1,30. Die Trägheit der Eingaben reicht also für ein „Alpha“.

### 36. IBS: Kaufen, wenn der Tag ganz unten schließt? (`ibs`)

Festgeschrieben am 21.12.2026, vor der ersten Rechnung. Pagonidis (2013, „The IBS Effect: Mean Reversion in Equity ETFs“, NAAIM Wagner Award): Schließt ein Aktien-ETF nahe am Tagestief, steigt er am nächsten Tag eher, schließt er nahe am Hoch, fällt er eher. Quantpedia hat das im Dezember 2026 neu geprüft (geöffnet): Auf 15 ETFs, gekauft beim Schluss mit IBS unter 0,10 und verkauft am nächsten Schluss, kommt die Kaufseite von Mai 2013 bis Oktober 2026 auf 5,05 % im Jahr bei einem Sharpe-Verhältnis von 1,11, ohne Kosten. Die Verkaufsseite fällt auf 0,38. Gegenstimme: Kinlay (2019, Blog, geöffnet): Seit der Veröffentlichung wird der Effekt schwächer, 2015 und 2016 war er bei SPY und EWS negativ, und Kommissionen fressen viel davon.

- **Daten:** bereinigte Tageskurse mit Eröffnung, Hoch, Tief und Schluss von Yahoo, ab dem ersten Tag jedes ETFs. Im Ergebnis stehen nur Kennzahlen.
- **ETFs wie bei Quantpedia:** QQQ, IWM, EWJ, EWH, FXI, EWU, EWG, EWQ, EWP, EWA, EPI, EWD, EWS, EWI, EWY.
- **IBS:** (Schluss minus Tief) durch (Hoch minus Tief). Tage mit Hoch gleich Tief zählen nicht.
- **Kaufseite:** IBS unter 0,10 beim Schluss von Tag t, gehalten bis zum Schluss von Tag t+1. **Verkaufsseite:** IBS über 0,90, leer verkauft für denselben Tag.
- **Depot:** Jeder ETF, für den es an Tag t ein Signal geben kann und an Tag t+1 eine Rendite, bekommt den gleichen Anteil. Ohne Signal liegt sein Anteil in Cash ohne Zins.
- **Kosten, unsere Ergänzung:** 5 Basispunkte pro Weg auf jeden gehandelten Anteil. Bleibt ein ETF zwei Tage hintereinander im Signal, wird dazwischen nicht gehandelt.
- **Vergleich, wie ehrlich ausführbar:** Einstieg erst zur Eröffnung von Tag t+1, Ausstieg zum Schluss, 5 Basispunkte pro Weg. Denn den Schlusskurs kennt man erst, wenn der Handel vorbei ist.
- **Zeiträume:** vor der Veröffentlichung bis 12.05.2013, danach ab 13.05.2013 bis zum letzten Tag der Daten.
- **Maßstab:** dieselben ETFs zu gleichen Teilen gekauft und gehalten, täglich zurückgestellt, im selben Zeitraum. Sharpe-Verhältnis ohne Zins, mal Wurzel aus 252, t-Werte mit Newey-West und 6 Lags.
- **Frage 1, der Nachtest:** Hat die Kaufseite nach 2013 ohne Kosten ein höheres Sharpe-Verhältnis als Kaufen und Halten, mit t ≥ 2 für die mittlere Tagesrendite?
- **Frage 2, die Gegenstimme:** Gilt dasselbe auch mit 5 Basispunkten pro Weg?
- **Urteil:** Hält, wenn Frage 1 und 2 Ja. Teils, wenn nur Frage 1 Ja. Kippt, wenn Frage 1 Nein.
- **Gemeldet dazu:** alle Zahlen auch vor 2013 und für die Verkaufsseite; der Einstieg zur Eröffnung; die Schwellen 0,2 und 0,8 von Pagonidis; Anteil der investierten Tage; mittlere Rendite pro Trade gegen die Kosten; die mittlere Tagesrendite je Jahr; das Sharpe-Verhältnis je ETF nach 2013; die Tage nach dem 16.10.2026, die bei Quantpedia noch fehlten.
- **Was schon bekannt war:** die Zahlen von Quantpedia und Kinlay oben. Mit dem IBS haben wir noch nie gerechnet. Verwandt ist die Studie `endspurt` zur Umkehr in der letzten halben Stunde.
- **Nachtrag 1 (21.12.2026), nach der Nachrechnung:** Erster Lauf: Hält. Nach 2013 kommt die Kaufseite auf ein Sharpe-Verhältnis von 1,053 ohne und 0,565 mit Kosten (t 4,01 und 2,15), Kaufen und Halten auf 0,511. Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil und nach 2013 auf dieselben Zahlen (mit Kosten 0,569, weil er die Kosten am Ausstieg einen Tag früher bucht; das Mittel ist gleich). Er fand einen Fehler: Vor 2013 zählten im Nenner auch ETFs an Tagen mit Hoch gleich Tief, für die es nach der Regel kein Signal geben kann. Behoben. Vor 2013 steigt das Sharpe-Verhältnis ohne Kosten dadurch von 2,24 auf 2,35. Nach 2013 gab es solche Tage nicht, dort und am Urteil ändert sich nichts. Dazu im Bericht ergänzt: Rendite pro Signaltag, Einsatz und investierte Tage je Zeitraum (vorher nur über alle Jahre), der Zeitraum des Nachtests von Quantpedia (wir 1,107, Quantpedia 1,11), die Kaufseite mit Kosten ohne das Jahr 2020 und die t-Werte in den Kriterien. Seine Einwände stehen im Artikel: Ohne 2020 wäre es nur ein Teils, und der Gewinn entsteht fast ganz über Nacht.

### 37. Sektor-Zyklus: Wandert das Momentum der Sektoren durch den Monat? (`sektorzyklus`)

Festgeschrieben am 21.12.2026, vor der ersten Rechnung. Vojtko und Dujava (2026, Quantpedia, „Sectoral Intramonth Momentum Cycle“, geöffnet): Auf den neun Sektor-ETFs von SPDR von Dezember 1998 bis Juni 2026 bringt Momentum (Rendite der letzten 252 Handelstage) am ersten Handelstag des Monats Geld, am zweiten und dritten dreht es, und von zehn bis fünf Tage vor dem Monatsende kommt es zurück. Zusammengesetzt kommt die Strategie lang die drei besten, kurz die drei schwächsten Sektoren auf 5,99 % im Jahr bei einem Sharpe-Verhältnis von 0,55, ohne Kosten, ohne Teilung in Lern- und Testdaten und ohne t-Werte. Gegenstimme: Sullivan, Timmermann und White (1998, später Journal of Econometrics 2001, geöffnet): Wer viele Kalenderregeln durchsucht, findet immer welche, die einzeln stark aussehen. Rechnet man die Suche ein, ist keine mehr signifikant, und außerhalb der Daten verschwinden sie.

- **Daten:** bereinigte Tageskurse von Yahoo für XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY und SPY. Für die Jahre davor die zwölf Branchen von Ken French, täglich, nach Börsenwert gewichtet, und sein Markt (Mkt-RF plus RF). Im Ergebnis stehen nur Kennzahlen.
- **Tage:** D ist der letzte Handelstag des Monats. D−10 ist zehn Handelstage vorher, D+1 bis D+3 sind die ersten drei Handelstage des neuen Monats. Gehandelt wird immer zum Schluss.
- **Rangliste:** beim Schluss von D nach der Rendite der letzten 252 Handelstage, inklusive D. Gewinner sind die drei besten, Verlierer die drei schwächsten, je zu einem Drittel. Alle drei Beine eines Durchgangs nehmen dieselbe Rangliste: D+1 bis D+3 die vom gerade vergangenen Monatsende, D−10 bis D−5 im folgenden Monat ebenfalls.
- **Bein 1:** Gewinner lang, Verlierer kurz, vom Schluss D bis zum Schluss D+1. **Bein 2, gedreht:** Verlierer lang, Gewinner kurz, vom Schluss D+1 bis zum Schluss D+3. **Bein 3:** Gewinner lang, Verlierer kurz, vom Schluss D−10 bis zum Schluss D−5. Sonst liegt das Geld in Cash ohne Zins. Zusammen sind das acht Tage im Monat.
- **Zweite Form wie im Paper:** Gewinner gegen SPY statt gegen die Verlierer, in Bein 2 SPY lang und Gewinner kurz. Bei den Branchen gegen den Markt.
- **Kosten, unsere Ergänzung:** 2 Basispunkte pro Weg auf jeden gehandelten Anteil, lange und kurze Seite zusammen. Die neun Sektor-ETFs und SPY gehören zu den liquidesten ETFs der Welt und werden hier in der Schlussauktion gehandelt. Gemeldet auch 0, 1 und 5 Basispunkte und die Kosten, bei denen nichts mehr bleibt.
- **Maßstab:** null, denn lang und kurz sind gleich groß. Sharpe-Verhältnis ohne Zins, mal Wurzel aus 252, t-Werte der mittleren Tagesrendite mit Newey-West und 6 Lags, alle Tage gezählt, auch die ohne Position.
- **Frage 1, ungesehene Daten:** Bringt die zusammengesetzte Strategie (Gewinner gegen Verlierer) auf den zwölf Branchen von French vor den ETFs, vom ersten möglichen Durchgang 1927 bis zum Monatsende vor dem 22.12.1998, eine mittlere Tagesrendite über null mit t ≥ 2, ohne Kosten?
- **Frage 2, handelbar:** Bringt dieselbe Strategie auf den neun ETFs, vom ersten Durchgang mit 252 Tagen Historie bis zum letzten Tag der Daten, mit 2 Basispunkten pro Weg eine mittlere Tagesrendite über null mit t ≥ 2?
- **Urteil:** Hält, wenn Frage 1 und 2 Ja. Teils, wenn genau eine Ja. Kippt, wenn beide Nein.
- **Gemeldet dazu:** jedes Bein für sich, auch Bein 2 in der ursprünglichen Richtung; die zweite Form gegen SPY und gegen den Markt; die ETF-Zeit bis Juni 2026 zum Vergleich mit dem Paper und die Monate danach; die Branchen von French auch ab 1998, mit der Korrelation zu den ETFs; die mittlere Tagesrendite je Jahrzehnt; der Anteil der investierten Tage.
- **Was schon bekannt war:** die Zahlen von Vojtko, Dujava und Sullivan oben. Beim Bau der Fonds hatten wir Momentum über Sektoren und den Monatswechsel getestet und verworfen, weil sie nach Kosten nichts brachten (Fonds 3.0). In Studie `glueck` liefen 21 Kalenderregeln auf den neun Sektoren mit. Diese drei Beine haben wir noch nie gerechnet, und die Branchen von French vor 1998 haben wir mit keiner Kalenderregel angeschaut.
- **Nachtrag 1 (21.12.2026), nach der Nachrechnung:** Erster Lauf: Kippt. Frage 1: t = 1,61 auf den Branchen bis 1998. Frage 2: t = 1,93 auf den ETFs mit 2 Basispunkten. Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil und auf dieselben Zahlen bis zur fünften Stelle. Nur die t-Werte mit Kosten weichen in der dritten Stelle ab, weil er die Kosten am Ausstieg einen Tag früher bucht. Er fand keinen Fehler, der etwas ändert. Offen bleibt, warum beide Rechnungen bis Juni 2026 über dem Paper liegen (Sharpe 0,66 statt 0,55).

### 38. Korrelation: Warnt es, wenn alle Sektoren plötzlich gleich laufen? (`korrelation`)

Festgeschrieben am 21.12.2026, vor der ersten Rechnung. Mesicek (2026, Quantpedia, „Correlation Acceleration“, geöffnet): Steigt die mittlere Korrelation der neun Sektor-ETFs über 20 Tage deutlich über die über 60 Tage, geht man am nächsten Tag SPY kurz. Zusammen mit SPY heißt das: an diesen Tagen flach. Getestet hat er 26 Werte für „deutlich“ (X von 1,00 bis 1,25). Für 1,12 bis 1,25 nennt er den Bereich robust, dort kommt SPY mit Absicherung auf ein Sharpe-Verhältnis von 0,52 bis 0,60, SPY allein auf 0,52. Kein Zeitraum genannt, keine Kosten, keine Teilung in Lern- und Testdaten. Gegenstimme: Pollet und Wilson (2010, Journal of Financial Economics, Zusammenfassung geöffnet): Die mittlere Korrelation zwischen Aktien zeigt das Gesamtrisiko an und sagt die Marktrendite des nächsten Quartals voraus. Nach dieser Begründung wird man für hohe Korrelation bezahlt, und wer dann aussteigt, verpasst die Prämie.

- **Daten:** bereinigte Tageskurse von Yahoo für XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY und SPY. Für die Jahre davor die zwölf Branchen von Ken French, täglich, nach Börsenwert gewichtet, und sein Markt (Mkt-RF plus RF). Im Ergebnis stehen nur Kennzahlen.
- **Korrelation:** an jedem Tag t die Pearson-Korrelation der Tagesrenditen über die letzten 20 und die letzten 60 Tage, Tag t eingeschlossen, für jedes Paar (36 bei den ETFs, 66 bei den Branchen), dann der Mittelwert über alle Paare.
- **Signal:** beim Schluss von Tag t gilt Korrelation 20 > X mal Korrelation 60. Dann ist das Depot an Tag t+1 flach, sonst hält es den Markt (SPY, bei French den Markt). Ein Tag, nichts wird gestapelt.
- **Hauptregel, der robuste Bereich:** alle 14 Werte X = 1,12, 1,13, …, 1,25 zusammen. Der abgesicherte Anteil an Tag t+1 ist der Anteil der 14 Werte, deren Signal an Tag t gilt. So muss kein einzelnes X gewählt werden.
- **Kosten, unsere Ergänzung:** 2 Basispunkte pro Weg auf jede Änderung des abgesicherten Anteils. Gemeldet auch 0 und 5 Basispunkte.
- **Maßstab:** das Alpha gegen den Markt. Beta aus der Regression der Tagesrendite des Depots auf die des Marktes im selben Zeitraum, Alpha ist die mittlere Tagesrendite des Depots minus Beta mal Markt, sein t-Wert mit Newey-West und 6 Lags. Ein Depot, das einfach weniger Markt hält, hat so kein Alpha. Sharpe-Verhältnis ohne Zins, mal Wurzel aus 252.
- **Frage 1, ungesehene Daten:** Hat die Hauptregel auf den zwölf Branchen von French vor den ETFs, vom ersten Tag mit 60 Tagen Historie bis 30.11.1998, ein Alpha über null mit t ≥ 2, ohne Kosten?
- **Frage 2, handelbar:** Hat die Hauptregel auf den ETFs, vom ersten Tag mit 60 Tagen Historie bis zum letzten Tag der Daten, ein Alpha über null mit t ≥ 2, mit 2 Basispunkten pro Weg?
- **Urteil:** Hält, wenn Frage 1 und 2 Ja. Teils, wenn genau eine Ja. Kippt, wenn beide Nein.
- **Gemeldet dazu:** für alle 26 Werte von X wie im Paper das Sharpe-Verhältnis mit und ohne Absicherung, der Anteil abgesicherter Tage und das Alpha mit t-Wert, für beide Daten; die mittlere Marktrendite am Tag nach einem Signal gegen die übrigen Tage, mit t-Wert des Unterschieds; die Absicherung allein (nur SPY kurz); die Fenster 10 gegen 60 und 60 gegen 252 Tage für den Bereich; die Branchen von French auch in der ETF-Zeit; die Tage nach dem 06.11.2026, dem Tag der Veröffentlichung.
- **Was schon bekannt war:** die Zahlen von Mesicek und die Zusammenfassung von Pollet und Wilson oben. Mit Korrelationen zwischen Sektoren haben wir noch nie gerechnet. Verwandt ist Studie `vixkurve`, die ruhige Märkte zeitlich abpassen wollte.
- **Nachtrag 1 (21.12.2026), nach der Nachrechnung:** Erster Lauf: Kippt. Frage 1: Alpha −0,4 % im Jahr, t = −1,34. Frage 2: Alpha 1,7 % im Jahr, t = 1,47. Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil und dieselben Zahlen. Sein t-Wert aus der Regression selbst liegt 3 bis 8 % tiefer als unserer aus der Reihe Depot minus Beta mal Markt, am Urteil ändert das nichts. Er fand keinen Fehler. Sein Hinweis: Die 29 Tage nach der Veröffentlichung darf man nicht aufs Jahr hochrechnen. Im Artikel stehen sie deshalb als Veränderung über diese Tage.

### 39. Quartals-Saison: Welchen Monat im Quartal sollte man Aktien halten? (`quartal`)

Festgeschrieben am 21.12.2026, vor der ersten Rechnung. Vojtko und Dujava (2026, Quantpedia, „Earnings-Calendar Seasonality in SPY“, geöffnet): Jedes Quartal hat einen ersten Monat (Januar, April, Juli, Oktober), in dem die meisten Firmen ihre Zahlen zeigen, einen zweiten und einen dritten. Auf SPY von Februar 1993 bis Oktober 2026 testen sie 26 einfache Regeln (A1 bis F5: einen Monat SPY halten oder Cash, je nachdem, ob ein früherer Monat im Plus war) und vier Mischungen daraus, ohne Kosten und ohne Teilung in Lern- und Testdaten. Als beste Einzelregeln nennen sie A1 (im ersten Monat halten, wenn der erste Monat des Vorquartals im Plus war) und C4 (im zweiten Monat halten, wenn der erste Monat dieses Quartals im Plus war), den dritten Monat meiden sie. Mischung 1 aus genau diesen Regeln kommt mit Zins auf Cash auf ein Sharpe-Verhältnis von 0,62, SPY auf 0,61. Dahinter steht Guo und Wachter (2026, NBER, geöffnet): Auf dem US-Markt von 1926 bis 2024 sagt der erste Monat eines Quartals den zweiten voraus, und der zweite den ersten des nächsten Quartals, mit umgekehrtem Vorzeichen. Gegenstimme: Sullivan, Timmermann und White (1998, geöffnet): Wer viele Kalenderregeln durchsucht, findet immer welche, die stark aussehen. Rechnet man die Suche ein, ist keine mehr signifikant.

- **Daten:** Monatsrenditen von SPY aus bereinigten Schlusskursen von Yahoo (letzter Handelstag jedes Monats). Davor der Markt von Ken French (Mkt-RF plus RF, monatlich) ab Juli 1926. Cash bekommt den Zins RF von French. Im Ergebnis stehen nur Kennzahlen.
- **Hauptregel, Mischung 1 wie im Paper:** im ersten Monat eines Quartals Markt, wenn der erste Monat des Vorquartals im Plus war, im zweiten Monat Markt, wenn der erste Monat dieses Quartals im Plus war, im dritten Monat nie. Sonst Cash. Entschieden wird mit dem Schluss des Vormonats.
- **Auch gerechnet, alle mit denselben Daten:** die Mischungen 2 bis 4 (2: erster Monat immer, zweiter wie oben, dritter nie; 3 und 4: wie 1 und 2, dazu Dezember, wenn November im Plus war) und alle 26 Einzelregeln A1 bis F5. Bei E4/E5 und F4/F5 lesen wir wie das Paper den ersten und den zweiten Monat dieses Quartals.
- **Kosten, unsere Ergänzung:** 2 Basispunkte pro Weg bei jedem Wechsel zwischen Markt und Cash. Gemeldet auch ohne Kosten.
- **Maßstab:** das Alpha gegen den Markt. Regression der Monatsrendite über Zins des Depots auf die des Marktes im selben Zeitraum, Alpha ist der Achsenabschnitt, sein t-Wert mit Newey-West und 6 Lags. Sharpe-Verhältnis über Zins, mal Wurzel aus 12.
- **Frage 1, Jahre vor dem Paper:** Hat Mischung 1 auf dem Markt von French vor SPY, von der ersten möglichen Entscheidung (Oktober 1926) bis Januar 1993, ein Alpha über null mit t ≥ 2, ohne Kosten? Für die Regel sind diese Jahre neu, für das Muster nicht: Guo und Wachter haben es schon ab 1926 gezeigt.
- **Frage 2, handelbar:** Hat Mischung 1 auf SPY von Februar 1993 bis zum letzten Monat mit Zins bei French ein Alpha über null mit t ≥ 2, mit 2 Basispunkten pro Weg?
- **Urteil:** Hält, wenn Frage 1 und 2 Ja. Teils, wenn genau eine Ja. Kippt, wenn beide Nein.
- **Gemeldet dazu:** alle Regeln und Mischungen für beide Zeiträume mit Rendite, Schwankung, Sharpe, größtem Verlust, Anteil der Monate im Markt und Alpha; der Markt von French auch 1993 bis heute neben SPY; die Jahre vor 1971 getrennt von 1971 bis 1992, weil Guo und Wachter Meldedaten erst ab 1971 haben; die beiden Regressionen von Guo und Wachter (zweiter Monat auf ersten, erster des nächsten Quartals auf zweiten) für beide Zeiträume; die Monate nach Oktober 2026.
- **Nachtrag vor der ersten Rechnung (21.12.2026):** Es sind 24 Einzelregeln (A1 bis A3, B1 bis B3, C1 bis C4, D1 bis D4, E1 bis E5, F1 bis F5), nicht 26. Beim Schreiben der Tests aufgefallen. An Regel, Fragen und Urteil ändert das nichts.
- **Was schon bekannt war:** die Zahlen von Vojtko, Dujava, Guo, Wachter und Sullivan oben, darunter die Halbierung bei Guo und Wachter: 1926 bis 1973 und 1974 bis 2024 zeigen dasselbe Vorzeichen. Beim Bau der Fonds und in Studie `glueck` hatten wir Kalenderregeln auf Tagesbasis, aber keine nach dem Monat im Quartal. Studie `sektorzyklus` (Nr. 37) lief heute und kippte.
- **Nachtrag 2 (21.12.2026), nach der Nachrechnung:** Erster Lauf: Kippt. Frage 1: Alpha 1,0 % im Jahr, t = 0,87. Frage 2: Alpha 2,2 % im Jahr, t = 1,70. Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil, auf den Daten von French auf alle 229 Zahlen genau und bei SPY bis auf die fünfte Stelle. Er fand keinen Fehler, der etwas ändert. Seine Hinweise: Die Prüfung auf einen angefangenen letzten Monat würde einen vollen Monat verwerfen, dessen letzter Werktag ein Börsenfeiertag ist; heute ohne Wirkung. Die Regressionen von Guo und Wachter haben wir für 1926 bis 2026 gerechnet, nicht bis 2024 wie das Paper (0,269 und −0,274 gegen 0,271 und −0,277).

### 40. Faktor-Momentum: Reicht bei Faktoren ein einziger Monat Momentum? (`faktormomentum`)

Festgeschrieben am 21.12.2026, vor der ersten Rechnung. Rönkkö und Holmi (2026, SSRN 5333744, Zusammenfassung geöffnet; das PDF war nicht erreichbar, Angaben zu den Daten aus der Zusammenfassung von CXO Advisory, geöffnet): Auf 138 wertgewichteten US-Faktoren ohne Momentum-Faktoren, Juli 1963 bis Dezember 2024, setzt man jeden Monat auf jeden Faktor lang oder kurz, je nach Vorzeichen seiner Rendite im letzten Monat statt im letzten Jahr. Das bringt ein deutliches Alpha, auch wenn man herausrechnet, dass man ohnehin meist auf Faktoren mit positivem Mittel setzt. Der Anteil der Faktoren mit deutlichem Momentum steigt von etwa 20 % auf etwa 40 %. Gegenstimme: Fan, Li, Liao und Liu (2022, Financial Review, geöffnet): Nur 22 bis 27 % der Faktoren zeigen Fortsetzung, und Faktor-Momentum schlägt das einfache Halten derselben Faktoren nicht.

- **Daten:** Open Source Asset Pricing (Chen und Zimmermann, Ausgabe Oktober 2026, CC BY 4.0), wertgewichtete Zehntel, die Lang-kurz-Seite (`PredictorAltPorts_DecilesVW`, port LS), nur Signale der Art „Predictor“. Für das Alpha die Faktoren von Ken French (fünf Faktoren und Momentum, monatlich).
- **Ohne Momentum:** Weg fallen alle Signale, deren Kürzel „mom“ enthält (Groß- und Kleinschreibung egal), und alle, deren wirtschaftliche Kategorie in SignalDoc Momentum nennt. Die Liste steht im Ergebnis.
- **Faktoren:** jedes übrige Signal mit mindestens 120 Monaten Daten. Ein Faktor zählt in Monat t, wenn es für t eine Rendite gibt und für die zwölf Monate davor auch.
- **Strategien, jeden Monat, alle zählenden Faktoren zu gleichen Teilen:** **Ein Monat:** lang, wenn die Rendite in t−1 über null lag, sonst kurz. **Zwölf Monate:** dasselbe mit der Summe von t−12 bis t−1. **Fester Hang (der Tilt):** dasselbe mit dem Mittel aller Monate bis t−1. Ohne Kosten, wie im Paper.
- **Maßstab:** Alpha in der Regression der Monatsrendite auf die fünf Faktoren von French, Momentum (UMD) und den festen Hang. t-Werte mit Newey-West und 6 Lags. Vor Juli 1963 gibt es nur Markt, SMB, HML und UMD, dann nur diese.
- **Frage 1, Nachbau:** Hat die Ein-Monat-Strategie von Juli 1963 bis Dezember 2024 ein Alpha über null mit t ≥ 2?
- **Frage 2, Jahre vor dem Paper:** Hat sie dasselbe von Januar 1927 bis Juni 1963, mit Markt, SMB, HML, UMD und festem Hang, in den Monaten mit mindestens zehn zählenden Faktoren?
- **Urteil:** Hält, wenn Frage 1 und 2 Ja. Teils, wenn genau eine Ja. Kippt, wenn beide Nein.
- **Gemeldet dazu:** dasselbe für die Zwölf-Monate-Strategie; Ein Monat minus fester Hang mit t-Wert (die Frage von Fan und Kollegen); der Anteil der Faktoren, deren eigene Ein-Monat- und Zwölf-Monate-Wette t ≥ 2 hat; die Jahre ab 2001; die Monate ab Januar 2025; wie oft ein Faktor die Seite wechselt; Zahl der Faktoren je Zeitraum.
- **Was schon bekannt war:** die Zahlen aus den beiden Zusammenfassungen oben. Studie `verfall` (Nr. 1) hat mit denselben Daten gezeigt, dass Börsentricks nach der Veröffentlichung schwächer werden. Faktor-Momentum haben wir noch nie gerechnet.
- **Nachtrag 1 (21.12.2026), nach der Nachrechnung:** Erster Lauf: Teils, Frage 1 Ja (t = 4,22), Frage 2 Nein (t = −0,10). Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil. Er fand einen Fehler: SMB und HML kamen ab 1963 aus der Drei-Faktoren-Datei statt aus der Fünf-Faktoren-Datei, dort ist SMB anders gebaut. Die Regel verlangt die fünf Faktoren. Behoben: Ab Juli 1963 kommen alle fünf aus der Fünf-Faktoren-Datei, davor wie geregelt Markt, SMB und HML aus der Drei-Faktoren-Datei. Frage 1 danach: Alpha 3,0 % im Jahr, t = 4,18, genau wie bei ihm. Urteil unverändert Teils. Ebenfalls behoben: Beim festen Hang selbst stand unter „hang_t“ der t-Wert von UMD. Es fallen 24 Momentum-Signale weg, darunter High52 und TrendFactor, weil SignalDoc sie unter Momentum führt.

### 41. IBS ehrlich: Bleibt etwas übrig, wenn man sich vor dem Schluss entscheiden muss? (`ibsschluss`)

Festgeschrieben am 22.12.2026, vor der ersten Rechnung. Nr. 36 hielt, aber mit einem Haken: Den IBS (wo der Schluss in der Tagesspanne liegt) kennt man erst nach dem Schluss, gekauft wurde aber genau zum Schluss. Hier entscheidet sich das Depot vorher und gibt dann eine Order zum Schlusskurs auf. Gegenstimme ist weiter Kinlay (2019) aus Nr. 36.

- **Daten:** Minutenkurse der 15 ETFs aus Nr. 36 aus der freien Sammlung `syncster-data/historical-market-data` (dieselbe Quelle wie in den Studien `schlussdruck` und `endspurt`), nur 9:30 bis 16:00 Uhr New York. Renditen aus den bereinigten Tagesschlusskursen von Yahoo, wie in Nr. 36. Im Ergebnis nur Kennzahlen.
- **Ehrlicher IBS:** (Kurs um 15:50 Uhr minus Tagestief bis dahin) geteilt durch (Tageshoch bis dahin minus Tagestief bis dahin). Kurs um 15:50 Uhr ist der Schluss der letzten Minutenkerze, die vor 15:50 Uhr beginnt. Hoch und Tief kommen aus denselben Kerzen.
- **Tage:** nur Tage, an denen ein ETF mindestens 100 Kerzen vor 15:50 Uhr hat und die letzte davon nicht älter als zehn Minuten ist, und an denen es einen Yahoo-Schluss für diesen und den nächsten Handelstag gibt. Halbe Handelstage (Handelsschluss 13 Uhr) fallen als Signaltage weg.
- **Strategie:** ehrlicher IBS unter 0,10: Kauf zum Schluss dieses Tages, Verkauf zum nächsten Schluss, außer das Signal gilt am nächsten Tag wieder, dann wird nicht gehandelt. Gleiche Teile über alle ETFs, für die es ein Signal geben kann. Cash ohne Zins.
- **Zeitraum:** vom ersten Tag im Januar 2016 mit mindestens zehn ETFs bis zum letzten Tag der Minutenkurse. Alle Tage liegen nach der ersten Veröffentlichung des Effekts (2013).
- **Kosten:** 5 Basispunkte pro Weg wie in Nr. 36. Gemeldet auch 0, 1 und 2 und die Kosten, bei denen nichts bleibt.
- **Maßstab:** alle ETFs zu gleichen Teilen kaufen und halten, dieselben Tage. Sharpe-Verhältnis ohne Zins, t-Werte mit Newey-West und 6 Lags.
- **Frage 1:** Hat die ehrliche Strategie ohne Kosten ein höheres Sharpe-Verhältnis als Kaufen und Halten und t ≥ 2?
- **Frage 2:** Dasselbe mit 5 Basispunkten pro Weg?
- **Urteil:** Hält, wenn beide Ja. Teils, wenn nur Frage 1 Ja. Kippt sonst.
- **Gemeldet dazu:** dieselben Tage mit dem perfekten IBS aus Nr. 36; der Anteil des Gewinns, der bei der ehrlichen Fassung übrig bleibt; wie oft beide Signale übereinstimmen und was die Tage bringen, an denen nur eines anschlägt; Entscheidung um 15:00, 15:30, 15:45 und 15:55 Uhr; die Jahre einzeln; das Ergebnis ohne 2020; Kauf zum Kurs von 15:51 Uhr statt zum Schluss.
- **Was schon bekannt war:** alle Zahlen aus Nr. 36, auch die Jahre einzeln, also dass der perfekte IBS seit 2016 im Plus war und dass 2020 viel beiträgt. Mit Minutenkursen haben wir den IBS noch nie gerechnet.
- **Nachtrag 1 (22.12.2026), nach der Nachrechnung:** Vor dem Festschreiben haben wir nachgesehen, für welche ETFs es Minutenkurse gibt, ohne Signale und ohne Renditen. Erster Lauf: Teils. Ohne Kosten Sharpe-Verhältnis 0,814 (t = 2,98) gegen 0,624 beim Halten, mit 5 Basispunkten 0,377 (t = 1,38). Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil und dieselben Zahlen ohne Kosten. Er fand drei Kleinigkeiten, alle behoben: Fehlte ein ETF am Verkaufstag, kostete der Verkauf nichts (26 Verkäufe). Beim Kauf um 15:51 Uhr wurde gegen die Regel jeden Tag neu gekauft, und es zählte der letzte Minutenkurs statt des amtlichen Schlusses. Die mittlere Zahl der ETFs zählte halbe Tage mit. Danach mit 5 Basispunkten 0,375 (t = 1,38), Kauf um 15:51 Uhr 0,775 ohne und 0,342 mit Kosten. Urteil unverändert Teils. Sein Einwand steht im Artikel: Alles hängt an den Kosten, und ohne 2020 ist der Vorsprung vor dem Halten hauchdünn.

### 42. Monatsende: Wird man bezahlt, wenn man Staatsanleihen vor den Index-Käufern hält? (`monatsende`)

Festgeschrieben am 22.12.2026, vor der ersten Rechnung. Hartley und Schwarz (2019, SSRN 3440417, geöffnet): US-Staatsanleihen verdienen ihre Rendite über dem Zins fast nur in den letzten Tagen des Monats. Von 1990 bis 2018 bringt eine zehnjährige Nullkuponanleihe in den letzten drei Handelstagen im Mittel 0,25 % über dem Zins, das Sharpe-Verhältnis dieser drei Tage liegt bei 0,88, an den übrigen Tagen bei 0,11. Grund laut Paper: Neue Anleihen kommen am Monatsende in die Indizes, und Versicherer kaufen dann. Gegenstimmen, beide nur in der Suche gesehen: Ein offenes Projekt auf GitHub (`argon-v2`, November 2026) hat dieselbe Idee mit Futures verworfen, weil seit 2022 nichts mehr übrig war. Die Seite paperswithbacktest nennt seit der Veröffentlichung ein Sharpe-Verhältnis von 0,34.

- **Daten:** Nullkuponrenditen von Gürkaynak, Sack und Wright, täglich, von der Fed (`feds200628.csv`), wie im Paper. Tageszins aus der Faktordatei von Ken French. Für die handelbare Frage bereinigte Tageskurse von IEF (sieben bis zehn Jahre) von Yahoo.
- **Rendite einer zehnjährigen Nullkuponanleihe an Tag t:** 10 mal Rendite von gestern minus (10 minus h) mal heutige Rendite für die Laufzeit 10 minus h, stetig gerechnet, h ist die Zahl der Kalendertage seit gestern durch 365. Die Rendite für 10 minus h liegt auf der Geraden zwischen den Renditen für neun und zehn Jahre. Davon ab geht der Zins des Tages.
- **Fenster:** die letzten drei Handelstage des Monats, gekauft zum Schluss des vierten Tags vor Schluss, verkauft zum Schluss des letzten Handelstags. Sonst Cash.
- **Frage 1, ungesehene Jahre:** Ist die mittlere Rendite über dem Zins je Monatsende von der ersten möglichen Rendite (August 1971) bis Dezember 1989 über null mit t ≥ 2?
- **Frage 2, nach dem Paper und handelbar:** Ist sie mit IEF von Dezember 2019 bis zum letzten vollen Monat über null mit t ≥ 2, mit 1 Basispunkt pro Weg (wie in Nr. 27)?
- **t-Werte:** Newey-West mit 6 Lags auf den Monatswerten. Sharpe-Verhältnis: Monatswerte mal Wurzel aus 12.
- **Urteil:** Hält, wenn Frage 1 und 2 Ja. Teils, wenn genau eine Ja. Kippt, wenn beide Nein.
- **Gemeldet dazu:** der Nachbau 1990 bis 2018; zwei und fünf Jahre Laufzeit; die übrigen Tage des Monats; jeder der letzten fünf und der ersten drei Tage einzeln; TLT und die Nullkuponanleihe seit Dezember 2019; die Jahre seit 2019 einzeln; Fenster von vier und fünf Tagen; 2 Basispunkte pro Weg.
- **Was schon bekannt war:** die Zahlen oben. Im Test Nr. 27 (`auktionen`) haben wir Anleihen rund um Auktionen gerechnet, nicht nach dem Monatsende. Beim Bau der Fonds lief der Monatswechsel bei Aktien, nicht bei Anleihen.
- **Nachtrag 1 (22.12.2026), nach der Nachrechnung:** Erster Lauf: Teils, Frage 1 Nein (t = 0,49), Frage 2 Ja (t = 2,03). Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil (t = 0,49 und 2,03). Er fand eine Kleinigkeit: An Tagen, an denen nur der Anleihemarkt zu ist, ging ein Tageszins verloren. Behoben, Frage 1 und 2 bleiben bei t = 0,49 und 2,03. Nach dem ersten Lauf dazugekommen und nur Bericht: die Fünf-Jahres-Schritte, IEF und TLT vor dem Paper, die Kosten, bis zu denen t = 2 hält (1,1 Basispunkte pro Weg), und der Test ohne den besten Monat (Juni 2022, t = 1,81). Beide Nachbauten finden für die übrigen Tage ein Sharpe-Verhältnis von 0,24, das Paper nennt 0,11. Woran das liegt, ist offen. Die GitHub-Gegenstimme haben wir inzwischen geöffnet: Sie nennt für 2011 bis 2020 ein Plus von 0,303 beim Sharpe-Verhältnis und seit 2022 −0,035.

### 43. Vorrang für Kleine: Verdient man an Rückkaufangeboten, wenn man unter 100 Aktien hat? (`kleinvorrang`)

Festgeschrieben am 22.12.2026, bevor eine einzige Rendite gerechnet war. Manche US-Firmen kaufen eigene Aktien nicht an der Börse zurück, sondern bieten allen Aktionären an, zu einem festen Preis oder in einer Preisspanne zu verkaufen. Melden sich zu viele, wird anteilig gekürzt. Wer weniger als 100 Aktien hat und alle anbietet, wird in vielen Angeboten vorgezogen und nicht gekürzt („odd lot priority“). Lakonishok und Vermaelen (1990, Journal of Finance, Zusammenfassung geöffnet): Kurz vor Ende kaufen und andienen brachte im Mittel über 9 % in weniger als einer Woche. Gegenstimme: Kadapakkam, Zhang und Yildirim (2021, Review of Quantitative Finance and Accounting, Zusammenfassung geöffnet): Von 2000 bis 2015 sind diese Gewinne verschwunden. Über den Vorrang für Kleine sagt ihre Zusammenfassung nichts. Genau den prüfen wir.

- **Angebote:** alle Einreichungen SC TO-I bei der SEC seit 2001, deren Text den Vorrang nennt („odd lot“ mindestens zweimal) und eine US-Börse. Daraus lesen wir mit festen Suchmustern: Kürzel, fester Preis oder Spanne, den im Dokument genannten letzten Börsenkurs mit Datum. Aus den letzten drei Nachträgen (SC TO-I/A, bis 150 Tage danach): den gezahlten Preis oder den Abbruch. Fehlt eines davon oder ist es unplausibel (gezahlter Preis unter dem Mindestpreis oder mehr als 50 % über dem Höchstpreis), fällt das Angebot heraus und wird gezählt.
- **Kurse:** Minutenkurse aller US-Aktien aus der freien Sammlung `mito0o852/OHLCV-1m` (Hugging Face). Sie enthält auch Aktien, die es heute nicht mehr gibt. Tagesschluss ist der letzte Kurs zwischen 9:30 und 16:00 Uhr New York. **Prüfung:** Der Schluss am im Dokument genannten Tag muss auf 3 % zum genannten Kurs passen. Sonst fällt das Angebot heraus und wird gezählt. Kurse selbst kommen nicht ins Repo.
- **Kauf:** zum Schluss des ersten Handelstags nach dem Tag der Einreichung, 99 Aktien.
- **Regel, nur mit Sicherheitsabstand:** gekauft wird nur, wenn der Kurs samt Kosten unter dem Preis liegt, den man mindestens bekommt. Das ist der feste Preis oder das untere Ende der Spanne.
- **Ausgang:** Wird gekauft, bekommt man den gezahlten Preis für alle 99 Aktien. Bei Abbruch wird zum Schluss des ersten Handelstags nach dem letzten Nachtrag verkauft.
- **Kosten:** 0,5 % des Kaufbetrags für Spanne und Gebühren.
- **Maßstab:** Rendite je Angebot nach Kosten minus Rendite von SPY vom Kauftag bis zum Tag des letzten Nachtrags. t-Wert über die Angebote.
- **Frage 1:** Ist das Mittel für Angebote von 2001 bis 2015, dem Zeitraum der Gegenstimme, über null mit t ≥ 2?
- **Frage 2:** Ist es für Angebote von 2016 bis heute über null mit t ≥ 2?
- **Urteil:** Hält, wenn beide Ja. Teils, wenn genau eine Ja. Kippt, wenn beide Nein. Hat ein Zeitraum weniger als 20 Angebote, die die Regel erfüllen, gilt die Frage als Nein.
- **Gemeldet dazu:** Median, Anteil der Gewinner, schlechtester Fall; Gewinn in Dollar mit 99 Aktien je Angebot und je Jahr und wie viel Geld gleichzeitig gebunden ist; alle Angebote ohne Sicherheitsabstand; feste Preise und Spannen getrennt; die Kürzungsquote, die alle anderen traf, wo sie im Text steht; dieselbe Rechnung, wenn unklare Ausgänge zum Börsenkurs verkauft werden; Mittel nach Quartalen gebündelt. **Für Ausländer:** in wie vielen Dokumenten der Einbehalt von 30 % des Erlöses steht und was dann von der Rendite bleibt, auch mit 15 %.
- **Was schon bekannt war:** Vor dem Festschreiben haben wir die Dokumente geladen, um zu sehen, wie sie aufgebaut sind: 828 Angebote mit Vorrang, davon rund 600 mit Kürzel, Preis und Kurs im Text. Dabei haben wir etwa ein Dutzend Texte gelesen, einige samt gezahltem Preis. Börsenkurse nach der Ankündigung haben wir noch nicht angesehen und keine Rendite gerechnet.

**Nachträge**
- Erster Lauf am 22.12.2026: **teils.** 2001 bis 2015 n = 72, Mittel 2,85 %, t = 2,38. Seit 2016 n = 33, Mittel 14,4 %, t = 1,75.
- **Nachtrag 1, eigene Fehler, nach dem ersten Lauf gefunden:** (a) Anebulo (22.12.2025) war doppelt eingereicht und zählte zweimal. (b) Bei manchen Angeboten gilt der Vorrang nur, wenn man die Aktien schon vor der Ankündigung hatte. Unsere Regel sagte dazu nichts, so ein Geschäft war aber gar nicht möglich. Angebote mit einem Stichtag vor dem Kauftag fallen heraus. (c) Angebote, die Kleine nennen, ihnen aber keinen Vorrang geben, fallen ebenfalls heraus. (d) Nachträge wurden manchmal dem falschen Angebot zugeordnet, wenn dieselbe Firma kurz danach ein neues machte (WebMD 2009). Danach stand das Urteil auf „kippt“ (n = 63 und 31, t = 1,93 und 1,41).
- **Nachtrag 2, Gegenrechnung durch einen zweiten Agenten mit eigenem Leseprogramm:** Er kam zuerst auf „hält“ (n = 82 und 46, t = 3,31 und 2,55). 115 Fälle waren gleich, die Unterschiede haben beide Seiten Fall für Fall im Wortlaut geklärt. Seine Fehler: Preise in kanadischen Dollar neben US-Kursen (Imperial Oil), Tausch in Vorzugsaktien statt Bargeld (NexPoint, Highland), Nachträge vom falschen Angebot. Unsere Fehler: sechs Angebote ausdrücklich ohne Vorrang gezählt (dreimal BBX, Playtika, Bluegreen, Marine Products), 15 klare Ausgänge oder Kurse nicht oder falsch gelesen. Alle von Hand geklärten Fälle stehen mit Beleg in `lab/studien/kleinvorrang_handlese.json`.
- Blue Bird (2018) strich den Vorrang nach der Ankündigung. Der Käufer konnte das nicht wissen, deshalb bleibt der Fall drin, mit dem Ergebnis, das er wirklich bekam: 8,08 % angenommen, der Rest zum Börsenkurs.
- **Endstand: teils.** 2001 bis 2015 n = 73, Mittel 3,34 %, t = 2,75, also Ja. Seit 2016 n = 33, Mittel 6,54 %, t = 1,07, also Nein. Ohne Anebulo sind es seit 2016 0,72 %, t = 0,36. Alle 103 Fälle der Gegenrechnung stehen mit derselben Rendite auch bei uns. Drei stehen nur bei uns: WebMD (2009) und Nam Tai (2015), deren Nachträge er nicht mehr gelesen hat, und Chambers Street (2013), wo er keinen datierten Kurs fand. Ohne Chambers Street kommt er mit unseren Werten auf n = 72 und t = 2,71.
- Dreimal senkte die Firma den Preis nachträglich (Emdeon, FBR, Gleacher). Nach der Regel fallen sie heraus. Mit ihnen: n = 76, t = 2,59.
- Diese Studie zeigt eine Schwäche von Suchmustern: Zwei Programme, dieselbe Regel, drei verschiedene Urteile, bis jeder strittige Text gelesen war.

### 44. Zwillingsaktien: Verdient man mehr, wenn man bei zwei Aktien derselben Firma immer die gerade billigere hält? (`zwillinge`)

Festgeschrieben am 23.12.2026, vor der ersten Renditerechnung. Es ist die erste Idee dieser Nacht. Fällt sie durch und wir testen weitere, steht das im Artikel dazu.

**Idee:** Viele Firmen haben zwei Aktien an derselben Börse, zum Beispiel mit und ohne volle Stimmrechte: Lindt, Schindler, Volkswagen, Atlas Copco, Investor, Alphabet. Beide hängen am selben Gewinn, trotzdem laufen die Kurse kurz auseinander. Wer die Firma ohnehin halten will, kann in die gerade günstigere wechseln. Das Marktrisiko bleibt gleich, nur die Hülle wechselt.

**Quellen:** Schultz und Shive (2010, Journal of Financial Economics): In den USA brachte eine einfache Regel auf solche Kurslücken 1993 bis 2006 auch nach Handelskosten Gewinn. Gegenprobe ist die Zeit danach: Seit 2010 kennt jeder den Trick, und Computer handeln ihn. Geöffnet haben wir die Zusammenfassungen, nicht das ganze Paper.

**Paare:** alle Paare aus der Liste in `lab/studien/zwillinge.py` mit zwei Aktienklassen derselben Firma an derselben Börse, für die Yahoo beide Kurse liefert. Aufgestellt aus dem Gedächtnis und vor jeder Rechnung. Aus der Datenprüfung kennen wir Länge, Umsatz und Kurssprünge der Paare, keine Renditen. Firmen, die eine Klasse abgeschafft haben, fehlen bei Yahoo oft (zum Beispiel BMW Vorzüge, Discovery, Royal Dutch Shell).

**Regel:**
- Verhältnis q = Logarithmus aus Kurs A durch Kurs B, Schlusskurse ohne Dividendenbereinigung. Normal ist der Median der letzten 250 gemeinsamen Handelstage vor heute. Abweichung = q minus normal.
- Start mit halb A, halb B. Liegt A mehr als 2 % über normal, wird ganz in B gewechselt. Liegt A mehr als 2 % unter normal, ganz in A. Dazwischen bleibt alles, wie es ist.
- Signal zum Schluss von Tag t, gehandelt zum Schluss von Tag t+1. Beide Aktien brauchen an beiden Tagen Umsatz, sonst wird gewartet. So verdient die Regel nicht an veralteten Kursen oder am Hin und Her zwischen Geld- und Briefkurs.
- Handelbar ist ein Paar in einem Monat, wenn die schwächere der beiden Aktien in den 60 Handelstagen davor im Median mindestens 1 Mio. Euro Umsatz am Tag hatte (feste Umrechnungskurse in der Datei). Fällt es heraus, zurück auf halb und halb.
- Vergleich: dieselben Firmen, immer halb A, halb B. Jede handelbare Firma zählt gleich viel. Ergebnis ist der Mehrertrag der Wechselregel gegen diesen Vergleich, mit Dividenden.
- Kosten: 10 Basispunkte je Handel in Europa und Nordamerika, 20 in Brasilien und Korea. Ein voller Wechsel ist ein Verkauf und ein Kauf, kostet also das Doppelte.
- Datenfehler: Springt q an einem Tag um mehr als 8 % und liegt der Median der nächsten fünf Tage wieder fast (näher als 30 % des Sprungs) beim alten Wert, gelten die Tage bis zur Rückkehr als Fehler: kein Signal, kein Mehrertrag. Springt q um mehr als 25 % und bleibt dort, zählt der Tag nicht und das Fenster beginnt neu.

**Fragen:**
1. Europa und Nordamerika, Januar 2011 bis November 2026: Mehrertrag nach Kosten über null, t ≥ 2 auf Monatswerten.
2. Brasilien und Korea, gleicher Zeitraum: Mehrertrag nach Kosten über null, t ≥ 2. Diese Märkte kommen in den Quellen nicht vor, sie sind unsere Kontrolle.

**Urteil:** beide Ja = hält, eins = teils, keins = kippt.

**Ohne Urteil gezeigt, alle Varianten gespeichert:** Jahre vor 2011; Schwelle 1, 3 und 5 %; Fenster 125 und 500 Tage; Handel am selben Tag und erst zwei Tage später; nur Paare ab 10 Mio. Euro Umsatz; ohne die beste Firma; nur Kurse ohne Dividenden; je Land; Kosten, bei denen der Mehrertrag null wird; dieselben Signale als Paar-Handel (billige kaufen, teure leerverkaufen, 1 % Leihgebühr im Jahr); Zahl der Wechsel und Haltedauer.

**Nachträge**
- Erster Lauf am 23.12.2026: **teils.** Europa und Nordamerika 0,70 % im Jahr nach Kosten, t = 3,43, also Ja. Brasilien und Korea −0,87 %, t = −0,74, also Nein. Es blieb bei dieser einen Idee, eine zweite haben wir in dieser Nacht nicht getestet.
- Gegenrechnung durch einen zweiten Agenten mit eigenem Code, nur nach diesen Regeln: 0,66 %, t = 3,26, und −0,61 %, t = −0,54, also dasselbe Urteil. Mit unserer Lesart trifft er beide Gruppen und alle 59 Paare genau. Die offenen Lesarten (Fensterstart, Rückweg auf halb und halb, Umsatz-Median, Signal am letzten Tag vor einem handelbaren Monat) bewegen die Hauptgruppe höchstens um 0,04 Punkte.
- Seine Funde, danach behoben: (a) Hyundai stand mit zwei Paaren doppelt in der Kontrolle, die Regel zählt je Firma. Jetzt −0,59 %, t = −0,55. (b) Die Beschreibung der einzelnen Wechsel lief weiter, wenn ein Paar nicht mehr handelbar war. (c) Der Zufallstest zog keine Kosten ab. Die Hauptzahl und das Urteil ändern sich nicht.
- Nach dem ersten Lauf ergänzt, rein beschreibend: jeder einzelne Wechsel, der Zufallstest, die Jahre ab 2022, aus 100 Franken bei Lindt, Schindler und Swatch. Lindt als Beispiel ist nachträglich ausgesucht.
- Aus der Gegenrechnung: Ohne die zehn besten Firmen-Monate bleiben 0,47 %, t = 2,64. Bei 0,2 % Kosten je Handel sind es 0,42 %, t = 2,17, bei 0,3 % noch 0,19 %, t = 1,01. Die grob geschätzte halbe Spanne liegt im Median bei 0,17 %, der Vorteil hängt also stark an günstigem Handeln. Petrobras in New York zählt zur Hauptgruppe, ohne sie wären es 0,75 %.

### 45. Steuer-Ausverkauf: Erholen sich Anleihen-Fonds im Januar, die im Dezember aus Steuergründen rausfliegen? (`steuerfonds`)

Festgeschrieben am 24.12.2026, bevor eine Rendite gerechnet wurde. Zweite Idee nach Nr. 44, zusammen mit Nr. 46 auf den Weg gebracht. Wer eines der drei Ergebnisse hervorhebt, sagt dazu, dass es drei Versuche waren.

- **Vorbild:** Starks, Yong, Zheng (2006), Kommunalanleihen-Fonds mit fester Anteilszahl (Closed-End Funds) 1990–2000: Januar 2,21 %, andere Monate −0,19 %. Carrion, Zhang (2024, gelesen in der Fassung von 2021): 1990–2019, der Effekt wurde stärker, 2007–2019 im Januar 3,32 %. Beide testen keine Handelsregel. Das wissen wir vorher, die eigene Regel und die Jahre ab Januar 2020 kennen wir nicht.
- **Fonds:** US-Fonds für Kommunalanleihen mit fester Anteilszahl, Liste in `lab/studien/steuerfonds.py`, aus dem Gedächtnis vor der Rechnung aufgeschrieben. Gezählt wird ein Fonds, wenn er vor dem Kauf mindestens 250 Handelstage Kurse hat und sein mittlerer Umsatz (Median, 60 Tage) mindestens 100.000 Dollar am Tag beträgt. Aufgelöste und verschmolzene Fonds fehlen bei Yahoo.
- **Regel:** Kauf zum Schluss des letzten US-Handelstags vor dem 25. Dezember, alle Fonds gleich viel. Verkauf zum Schluss des letzten Handelstags im Januar. Dazwischen nichts. Mit Ausschüttungen. Kosten 0,15 % je Kauf und je Verkauf, zusammen 0,30 %.
- **Vergleich:** Diese Fonds arbeiten meist mit rund 38 % Kredit. Damit der Hebel nicht als Vorteil zählt, ist der Vergleich 1,6-mal der offene Kommunalanleihen-Fonds VWLTX minus 0,6-mal Geldmarkt (^IRX), dieselben Tage.
- **Datenfehler:** Tagesrenditen über 25 % oder unter −25 %, die am nächsten Tag zu mindestens 80 % zurückgehen, werden auf null gesetzt, beide Tage.
- **Frage 1 (Gibt es den Vorteil?):** Mittel der Jahre Januar 2001 bis Januar 2026 (26 Werte), nach Kosten, minus Vergleich, über null mit t ≥ 2.
- **Frage 2 (Sind es die Verlierer?):** Drittel mit der schlechtesten Kursveränderung ohne Ausschüttungen seit Jahresbeginn (Stand am Tag vor dem Kauf) minus bestes Drittel, dieselben 26 Januare, vor Kosten, über null mit t ≥ 2.
- **Frage 3 (Lebt es noch?):** Die sieben Januare 2020 bis 2026 nach dem Datenende des neueren Papers: Mittel nach Kosten minus Vergleich über null und mindestens fünf von sieben über null.
- **Urteil:** Alle drei Ja = hält. Frage 1 Nein = kippt. Sonst teils.
- **Ohne Urteil gezeigt:** die Jahre 1991–2000, die Rendite ohne Vergleich, der Teil, der aus dem schrumpfenden Abschlag zum Fondsvermögen kommt (Kurs gegen Nettoinventarwert, ab 2002), dieselbe Regel in allen anderen Monaten als Gegenprobe, andere Kauf- und Verkaufstage, doppelte Kosten, alle übrigen US-Fonds mit fester Anteilszahl (Aktien, Hochzins und so weiter) gegen ihr eigenes Fondsvermögen, Zusammenhang mit dem Kursverlust des Jahres.
- **Vorwärts:** Fällt das Urteil nicht auf „kippt“, kommt die Fondsliste für Weihnachten 2026 heute vor Börsenschluss ins Repo und wird Ende Januar 2027 abgerechnet.

**Nachträge**
- Erster Lauf am 24.12.2026: **hält.** 1,41 % je Januar nach Kosten, t = 2,60. Verlierer minus Gewinner 1,71 %, t = 2,82. Seit 2020 im Schnitt 0,26 %, fünf von sieben im Plus.
- Danach entfernt, weil Datenfehler: zwölf Kürzel aus der Liste, die heute anderen Firmen gehören (NIO ist der Autobauer, EVO Evotec, BNY die Bank). Yahoo führt unter ihnen keine Fondskurse mehr. Ohne sie: 1,45 %, t = 2,57. 1,57 %, t = 2,50. Seit 2020 0,16 %, fünf von sieben. Das Urteil bleibt.
- Gegenrechnung durch einen zweiten Agenten mit eigenem Code, nur nach diesen Regeln: 1,45 %, t = 2,58. 1,57 %, t = 2,50. 0,16 %, fünf von sieben. Dasselbe Urteil, je Jahr höchstens 1,6 Basispunkte Abweichung.
- **Frage 3 ist der wunde Punkt.** Das Mittel seit 2020 wird negativ bei Hebel 1,9 im Vergleich, bei doppelten Kosten, ohne 2023 oder ohne 2025.
- Weitere Gegenproben: ohne 2009 1,06 % (t = 2,54), Hebel aus dem Beta der Fonds (im Schnitt 1,47) 1,70 % (t = 2,92), Kauf einen Tag später 1,40 % (t = 2,74), gegen den ETF MUB ab 2008 1,90 % (t = 1,90). Ab Hebel 2,0 fällt t knapp unter 2.
- Fehlende Fonds: Kurse gibt es für 68 von 180 Kürzeln, alle 68 leben noch. Hätten die fehlenden gar keinen Vorteil gehabt, blieben 0,55 %. Gegen eine große Verzerrung spricht, dass unsere Januare nah an den Papers liegen (1990–2000 2,31 % gegen 2,21 %, 2007–2019 3,19 % gegen 3,32 %).
- Handel: Der Umsatz liegt je Fonds im Median bei rund einer Million Dollar am Tag, die Spanne grob bei 0,28 %. Unsere Kosten passen nur für kleine Beträge.
- Die Liste für Weihnachten 2026 (67 Fonds) liegt seit 24.12.2026, 07:26 Uhr, in `vorwaerts/steuerfonds-2026.json`. Verkauf ist am 29.01.2027.

### 46. WM-Trade: Fällt die Börse, wenn die Nationalmannschaft rausfliegt? (`wmtrade`)

Festgeschrieben am 24.12.2026, bevor eine Rendite gerechnet wurde. Dritte Idee nach Nr. 44 und 45.

- **Vorbild:** Edmans, García, Norli (2007), 1973–2004: Nach einem K.-o.-Aus bei der WM lag die Börse des Landes am nächsten Tag 0,49 % niedriger als normal, nach dem Aus in einem großen Turnier 0,38 %. Siege brachten nichts. Gegenstimmen: eine Arbeit der Erasmus-Universität (2015), nach der der Effekt von einzelnen Turnieren stammt, und eine Arbeit zur WM 2014, nach der der verwandte US-Effekt von Kaplanski und Levy (2010) verschwand. Beides nur als Zusammenfassung gelesen.
- **Spiele:** alle K.-o.-Spiele der WM, der EM und der Copa América von 2006 bis 2026 aus der offenen Liste `martj42/international_results`, Elfmeterschießen aus derselben Quelle. K.-o.-Spiele sind die letzten Spiele jedes Turniers: WM bis 2022 16, WM 2026 32, EM 2008 und 2012 7, EM ab 2016 15, Copa 8. Das Spiel um Platz drei zählt nicht.
- **Börsen:** ein Index je Land, Liste in `lab/studien/wmtrade.py`, wo Yahoo die ganze Zeit Kurse hat. Argentinien, Chile und Peru über ihren US-ETF. Länder ohne Kurse fehlen. USA und Kanada zählen wie im Paper nicht mit, dienen aber als Vergleich.
- **Rendite:** erster Handelstag nach dem Spieltag, Schluss zu Schluss, minus Mittel der anderen Länder derselben Weltgegend (Europa mit Südafrika und Türkei, Amerika, Asien mit Australien), die an dem Spiel nicht beteiligt sind.
- **Frage 1 (Gibt es den Kater noch?):** Mittel der Verlierer unter null mit t ≤ −2, Fehler nach Handelstag gebündelt.
- **Frage 2 (Kann man ihn handeln, ohne den Sieger zu kennen?):** In jedem K.-o.-Spiel verliert einer. Also vor dem Spiel gegen beide Länder wetten, je zur Hälfte, gegen die Weltgegend abgesichert, nur Spiele, bei denen beide Länder einen Index haben. Kosten 0,10 % je Spiel. Mittel über null mit t ≥ 2.
- **Urteil:** Beide Ja = hält, eine = teils, keine = kippt.
- **Ohne Urteil gezeigt:** Gewinner, nur WM, jedes Turnier einzeln, WM 2026 mit jedem Land, knappe Spiele und Elfmeterschießen, Gruppenspiele, die Rendite des S&P 500 während der fünf Weltmeisterschaften seit 2010.

**Nachträge**
- Erster Lauf am 24.12.2026: **kippt.** Verlierer −0,13 %, t = −1,40 (120 Fälle). Gegen beide wetten −0,01 % je Spiel, t = −0,09 (86 Spiele).
- Gegenrechnung durch einen zweiten Agenten mit eigenem Code: dieselben Zahlen, alle 120 Fälle stimmen überein.
- Lesarten, die in der Regel fehlten: Länder zählen ab ihrem ersten Kurs (Portugal, Dänemark, Schweden, Südafrika, Argentinien, Chile und Peru haben keinen Index über die ganze Zeit, ohne sie t = −0,90). Mindestens zwei Vergleichsländer müssen gehandelt haben.
- Der größte Einzelfall ist Irland am 27.06.2016 (−6,7 %), der zweite Handelstag nach dem Brexit-Votum. Ohne diesen Tag schrumpft der Effekt weiter.
- Behoben: Das S&P-Fenster endete einen Handelstag nach dem Finale.

### 47. Indikatoren-Röntgen: Sind RSI, MACD und Co. alle dasselbe, und verdient einer davon Geld? (`indikatoren`)

Festgeschrieben am 24.12.2026, bevor eine Rendite gerechnet wurde.

> **Panne beim Festschreiben von Nr. 47 und 48:** Der Commit 890a244 von 08:06 Uhr sollte diesen Text enthalten, war aber leer, weil ein Befehl davor fehlgeschlagen war. Der erste Lauf startete um 08:09 Uhr und war um 08:11 Uhr fertig, also bevor dieser Text im Repo stand. Aufgefallen ist es dem zweiten Agenten. Der Text unten ist derselbe, der vor dem Lauf geschrieben wurde, und die Ergebnisse hatte bei diesem Nachtrag noch niemand geöffnet. Aus dem Repo allein lässt sich das nicht beweisen, deshalb steht es hier.

- **Vorbild:** Bajgrowicz, Scaillet (2012, JFE): 7.846 Chartregeln auf den Dow, nach Kosten bleibt nichts, und niemand hätte die besten vorher erkannt. Dagegen Neely, Rapach, Tu, Zhou (2014): Aus 14 technischen Indikatoren gemeinsam lässt sich die Aktienrendite etwas vorhersagen. Neu: arXiv 2612.02302 (Dezember 2026), 18 vorab festgelegte Chart-Behauptungen auf 12 Werten ab 2019, keine hält. Gelesen: Zusammenfassungen, beim dritten die ersten zwei Drittel.
- **Was wir schon wissen:** Aus Nr. 36 und 41, dass Länder-ETFs nach einem Schluss nahe am Tagestief eher steigen. Aus dem Fonds-Teil, dass der Zehn-Monats-Trend Verluste begrenzt. Zahlen zu den 24 Indikatoren kennen wir nicht.
- **Märkte:** 42 ETFs, Liste in `lab/studien/indikatoren.py` (USA, Sektoren, Länder, Anleihen, Gold, Rohstoffe, Immobilien), bereinigte Tageskurse mit Umsatz von Yahoo. Ein ETF zählt ab 260 Handelstagen Vorlauf. Start am ersten Tag mit mindestens zehn ETFs.
- **Indikatoren:** 24 bekannte, jeder mit seiner üblichen Einstellung. 15 Trendfolger: Kurs über 200-Tage-Linie, Golden Cross 50/200, EMA 9/21, MACD 12/26/9, Supertrend 10/3, Parabolic SAR, Ichimoku 9/26/52, DMI 14, Aroon 25, Donchian 20/10, ROC 12, TRIX 15, OBV gegen seinen 20-Tage-Schnitt, CMF 20, Heikin-Ashi. 9 Pendel (Oszillatoren): RSI 14 (30/70), Stochastik 14/3 (20/80), Williams %R 14 (−80/−20), CCI 20 (±100), Bollinger 20/2, MFI 14 (20/80), Stoch-RSI 14 (20/80), Ultimate 7/14/28 (30/70), RSI 2 (10/90).
- **Messwert:** Jeder Indikator hat zusätzlich einen stufenlosen Messwert, bei dem hoch immer „Kurs zuletzt stark“ heißt. Je ETF in Ränge umgerechnet.
- **Lehrbuch-Regel:** Trendfolger sind investiert, solange sie „kaufen“ sagen. Pendel kaufen bei „überverkauft“ und halten bis „überkauft“. Sonst Geldmarkt. Signal zum Schluss, Handel zur Eröffnung am nächsten Tag. Kosten 0,05 % je Weg. Alle ETFs zählen gleich.
- **Können:** Verglichen wird mit derselben mittleren Aktienquote ohne Timing. Also Summe aus (Quote minus eigene Durchschnittsquote je ETF im Zeitraum) mal (Rendite minus Geldmarkt), minus Kosten. So zählt nur, ob der Zeitpunkt stimmt. t-Wert nach Newey und West mit zehn Tagen.
- **Zeit:** Suche bis Ende 2012, Prüfung ab Januar 2013. Alle Indikatoren sind lange vor 2013 veröffentlicht.
- **Frage 1 (Ist alles dasselbe?):** Hauptkomponenten der 24 Messwerte, Prüfzeit, alle ETFs. Ja, wenn die ersten zwei mindestens zwei Drittel der Unterschiede erklären.
- **Frage 2 (Verdient einer Geld?):** Ja, wenn in der Prüfzeit mindestens einer der 24 nach Lehrbuch und Kosten ein positives Können hat, das die Korrektur für 24 Versuche übersteht (Benjamini-Hochberg, 10 %, einseitig).
- **Frage 3 (Verdienen sie gemeinsam Geld, wenn man die Richtung lernt?):** In der Suchzeit bekommt jeder Messwert die Richtung, die dort den nächsten Tag besser vorhersagte (Vorzeichen der mittleren Rangkorrelation mit der Rendite von Eröffnung zu Eröffnung). Das Mittel der 24 so gedrehten Ränge ist der Gesamtwert. Kaufen, wenn er im obersten Fünftel seiner letzten 250 Tage liegt, halten, bis er unter deren Mitte fällt. Ja, wenn das Können in der Prüfzeit nach Kosten über null liegt, t ≥ 2.
- **Urteil:** Alle drei Ja = hält. Fragen 2 und 3 beide Nein = kippt. Sonst teils.
- **Ohne Urteil gezeigt:** die Tabelle aller 24 in Suche und Prüfung, dieselben Regeln andersherum, die Rangkorrelation jedes Paares, wie oft MACD und RSI sich widersprechen, die Rendite am nächsten Tag und in den nächsten 20 Tagen nach Fünfteln jedes Messwerts, was passiert, wenn viele Indikatoren gleichzeitig „kaufen“ sagen, die Ergebnisse je Marktgruppe, ohne Kosten und mit Handel zum selben Schluss.

**Nachträge**
- Erster Lauf am 24.12.2026: **Kippt.** Zwei Komponenten erklären 75,1 % (Frage 1 ja). Keiner der 24 besteht, auch nicht ohne Kosten oder andersherum (Frage 2 nein). Alle gemeinsam: +1,34 % im Jahr, t = 0,87 (Frage 3 nein).
- Gegenrechnung durch einen zweiten Agenten mit eigenem Code, nur nach diesen Regeln: 75,4 %, 0 von 24, +1,29 % im Jahr mit t = 0,84. Dasselbe Urteil.
- Dabei gefundener Fehler: Unser Stoch-RSI war über drei Tage geglättet, das steht nicht in der Regel. Ohne Glättung fällt er von +0,02 auf −1,12 % im Jahr. Neuer Lauf: 75,4 %, 0 von 24, +1,25 % mit t = 0,82. Das Urteil bleibt.
- Nach dem ersten Lauf ergänzt, ohne Einfluss auf das Urteil: der Vergleich bei gleichem Marktrisiko statt gleicher Aktienquote. Pendel halten, wenn es wackelt, und schwanken deshalb stärker mit. Bei gleichem Risiko liegen Trendfolger und Pendel im Mittel beide bei −0,6 % im Jahr, alle gemeinsam bei −0,1 %.
- Das Nein bei Frage 3 hängt an 2020 (−12,4 %). Ohne dieses Jahr wären es +2,3 % mit t = 2,13.
- Die Fünftel des RSI im Artikel nutzen jetzt nur noch Ränge gegen die letzten 250 Tage. Mit Rängen über die ganze Prüfzeit, also mit Blick nach vorn, war das unterste Fünftel etwas besser (14,1 statt 12,8 %).

### 48. Der heilige Gral: Macht eine einzige Linie im Chart reich? (`vwap`)

Festgeschrieben am 24.12.2026, bevor eine Rendite gerechnet wurde. Es gilt die Panne aus Nr. 47.

- **Vorbild:** Zarattini, Aziz (2023), „Volume Weighted Average Price (VWAP): The Holy Grail for Day Trading Systems“. QQQ, Januar 2018 bis September 2023: aus 25.000 Dollar 192.656, Sharpe-Verhältnis 2,1, mit dem dreifach gehebelten TQQQ über 2 Millionen. Gelesen: die Zusammenfassung der Autoren. Die genauen Regeln stammen aus einem offenen Nachbau bei QuantConnect.
- **Nicht blind:** Dieser Nachbau nennt für die Zeit nach September 2023 ein Sharpe-Verhältnis um 0,7 und eine Kostengrenze von knapp einem Hundertstelprozent je Runde. Die Jahre 2016 und 2017 und andere ETFs haben wir nirgends gesehen.
- **Regel:** Der VWAP ist der Durchschnittspreis des Tages, gewichtet nach Umsatz, ab 9:30 Uhr New York, aus (Hoch + Tief + Schluss) / 3 je Minute. Schließt eine Minute über der Linie: Long. Darunter: Short. Gehandelt wird zur Eröffnung der nächsten Minute, voller Einsatz, kein Hebel. Um 16 Uhr ist alles verkauft.
- **Daten:** Minutenkurse wie in Nr. 41 (syncster-data), Januar 2016 bis Oktober 2026. Halbe Handelstage und Tage mit weniger als 300 Minuten fallen weg.
- **Kosten:** halber Cent Spanne und 0,05 Cent Gebühr je Aktie und Weg. Ein Wechsel von Long auf Short sind zwei Wege.
- **Frage 1 (Hält es bei frischen Daten?):** QQQ in den Jahren, die das Paper nicht hatte (2016, 2017 und Oktober 2023 bis Oktober 2026). Mittel der Tagesrendite nach Kosten über null mit t ≥ 2.
- **Frage 2 (Geht es auch woanders?):** SPY, IWM, DIA, EEM, GLD und TLT zu gleichen Teilen, ganze Zeit, dieselben Kosten, Mittel über null mit t ≥ 2.
- **Urteil:** Beide Ja = hält, eine = teils, keine = kippt.
- **Ohne Urteil gezeigt:** der Nachbau in der Zeit des Papers mit dessen Kosten, die Kostengrenze, jedes Jahr, dieselbe Regel mit dem einfachen Durchschnittspreis ohne Umsatz und mit dem Eröffnungskurs als Linie, nur Long, nur Short, Handel erst eine Minute später.

**Nachträge**
- Erster Lauf am 24.12.2026: **Kippt.** Nachbau in der Zeit des Papers mit dessen Kosten: aus 25.000 Dollar 188.130 (Paper 192.656), Sharpe-Verhältnis 2,07 (Paper 2,1). Frische Jahre nach Kosten: 10.243 Dollar, t = −3,10. Sechs andere ETFs: t = −14,4.
- Gegenrechnung durch einen zweiten Agenten mit eigenem Code, nur nach diesen Regeln: Nachbau 188.572 Dollar, frische Jahre t = −3,13, sechs ETFs t = −14,5. Dasselbe Urteil.
- Dabei gefundener Fehler: Der 29.09.2023 zählte zu den frischen Jahren, obwohl die Regel dort erst mit Oktober 2023 weitergeht. Neuer Lauf ohne diesen Tag: 10.214 Dollar, t = −3,11. Das Urteil bleibt.
- Nach dem ersten Lauf ergänzt, ohne Einfluss auf das Urteil: der Vorteil der sechs ETFs vor Kosten nach Zeiträumen. In den Jahren des Papers 14,3 % im Jahr (t = 4,76), in den anderen Jahren 0,1 % (t = 0,04). Das erste Bild über die ganze Zeit (7,7 %, t = 3,78) hatte das verdeckt.

### 49. Ausbruch am Morgen: Lässt sich der 1.637-Prozent-Trade retten? (`ausbruch`)

Festgeschrieben am 24.12.2026, bevor eine Rendite gerechnet wurde. Vorher liefen nur zwei Datenproben ohne Renditen (Zahl der Aktien, Splits, Abdeckung) und Tests mit erfundenen Kursen.

- **Vorbild:** Zarattini, Barbon, Aziz (2024), „A Profitable Day Trading Strategy For The U.S. Equity Market“. Aus 7.000 US-Aktien jeden Morgen die 20 mit dem ungewöhnlichsten Umsatz, Kauf beim Ausbruch über das Hoch der ersten fünf Minuten, Leerverkauf beim Ausbruch unter das Tief. 2016 bis 2023: +1.637 %, Sharpe-Verhältnis 2,81. Gerechnet mit Gebühr, ohne Spanne. Gelesen: das Paper.
- **Dagegen:** ein offener Nachbau mit Einzelkursen (GitHub, OMV0601/ORB): 2016 bis 2023 vor Kosten +0,16 R je Trade, mit 0,05 % je Weg −0,23 R, ab 2024 schon vor Kosten null. Dazu ein Paper mit Geld- und Briefkursen vom 18.12.2026 (Huseynov, Zenodo), davon war nur die Beschreibung lesbar. Berkman, Koch, Tuttle, Zhang (2012): Aktien mit viel Aufmerksamkeit eröffnen zu teuer und fallen tagsüber zurück.
- **Nicht blind:** Bei Frage 1 erwarten wir nach diesem Nachbau ein Nein. Zu Frage 2 kennen wir keine Zahlen. Aus Nr. 48 wissen wir, dass der Tagestrend auf ETFs nur in den Jahren 2018 bis 2023 da war.
- **Daten:** Minutenkurse von rund 4.000 US-Aktien (syncster-data), Januar 2016 bis Oktober 2026. Die Kurse sind um Splits bereinigt, der Umsatz nicht. Den Split-Faktor nehmen wir aus dem Verhältnis zu unbereinigten Schlusskursen derselben Sammlung. Fonds und Rohstoff-ETFs sind über eine Liste ausgeschlossen. Halbe Handelstage zählen nicht, ebenso Tage, an denen beide Kursquellen auseinanderlaufen.
- **Bekannte Lücke:** Firmen, die es nicht mehr gibt, fehlen fast ganz (zum Beispiel Twitter, SVB). 2016 sind es rund 1.900 Aktien ab 5 Dollar, 2026 rund 2.900. Deshalb wird Frage 2 gegen den Schnitt aller zugelassenen Aktien gemessen, dem dieselben Firmen fehlen.
- **Auswahl:** Eröffnung über 5 Dollar, im Schnitt der letzten 14 Tage mindestens 1 Mio. Aktien Umsatz und mehr als 0,50 Dollar Tagesspanne (ATR), alles in echten Kursen von damals. Relativer Umsatz: Umsatz der ersten fünf Minuten geteilt durch seinen Schnitt der letzten 14 Tage, mindestens 1. Die 20 höchsten zählen.
- **Original:** Schließen die ersten fünf Minuten im Plus, wird nur gekauft, im Minus nur leer verkauft. Einstieg beim Ausbruch über das Hoch oder unter das Tief dieser fünf Minuten, irgendwann am selben Tag. Stopp: 10 % der Tagesspanne vom Einstieg. Sonst Verkauf zum Schluss. Je Trade ein Zwanzigstel des Kapitals, davon 1 % Risiko, höchstens vierfacher Einsatz. R ist das Ergebnis geteilt durch das Risiko bis zum Stopp.
- **Drei Fassungen, weil Minutenkerzen nicht alles zeigen:** In der Einstiegsminute ist unklar, ob der Stopp vor oder nach dem Einstieg berührt wurde. Streng: Er zählt. Gnädig: Er zählt nur, wenn die Minute hinter ihm schließt. Sauber: Einstieg erst zur Eröffnung der nächsten Minute, dann ist nichts unklar. Auf Zufallskursen, bei denen niemand gewinnen kann, liegt streng je nach Schwankung bei −0,1 bis −0,6 R, gnädig bei +0,1 bis +0,4 R, sauber zwischen 0 und +0,1 R (geprüft vor dem Festschreiben). Für das Urteil zählt nur die saubere Fassung.
- **Kosten:** 0,05 % je Weg.
- **Frage 1 (Lebt das Original?):** Saubere Fassung, Januar 2024 bis Oktober 2026, also die Jahre nach dem Paper. Ja, wenn das Mittel der Tagesrendite nach Kosten über null liegt, t ≥ 2 (Newey und West, zehn Tage).
- **Frage 2 (Lässt es sich retten, wenn man den engen Stopp weglässt?):** Dieselben 20 Aktien, Einstieg zur Eröffnung der Minute 9:36, kein Stopp. 40 Varianten: Richtung nach den ersten fünf Minuten oder nach der Lücke über Nacht, mit oder gegen sie, Verkauf zum Schluss, zur nächsten Eröffnung oder zum Schluss nach 1, 5 oder 20 Tagen, beide Seiten oder nur Käufe. Gemessen je Tag als Mittel der Trades gegen den Schnitt aller zugelassenen Aktien im selben Zeitraum, minus 0,1 % Kosten hin und zurück. Gewählt wird die Variante mit dem höchsten t-Wert von 2016 bis 2021. Genau diese wird einmal geprüft, auf Januar 2022 bis Oktober 2026. Ja, wenn das Mittel dort über null liegt, t ≥ 2 (Newey und West mit der doppelten Haltedauer, mindestens zehn Tage).
- **Urteil:** Beide Ja = hält, eine = teils, keine = kippt.
- **Ohne Urteil gezeigt:** der Nachbau in der Zeit des Papers mit dessen Gebühr (0,0035 Dollar je Aktie), alle drei Fassungen, Kostenstufen von 0 bis 0,1 %, jedes Jahr, Käufe und Leerverkäufe getrennt, das Ergebnis nach relativem Umsatz, das Original ohne Stopp, alle 40 Varianten in beiden Zeiträumen, der Sieger gegen den SPY, der mittlere Weg der 20 Aktien nach dem Einstieg und die Eichung an Zufallskursen.

**Nachträge**
- Erster Lauf am 24.12.2026: **Kippt.** Frage 1: saubere Fassung ab 2024 nach Kosten t = −5,20. Frage 2: Keine der 40 Varianten war in der Suchzeit im Plus, der Sieger (gegen die Lücke, fünf Tage) kam in der Prüfzeit auf t = 0,10.
- Gegenrechnung durch einen zweiten Agenten mit eigenem Code, nur nach diesen Regeln: Frage 1 t = −5,78, Frage 2 anderer Sieger (gegen die Lücke, 20 Tage) mit t = 0,96, keine der 40 Varianten in der Prüfzeit bei t ≥ 2. Dasselbe Urteil.
- Dabei gefundene Fehler, alle behoben: Der Umsatz ist entgegen der Regel oben zum Teil doch um Splits bereinigt (Vergleich mit FINRA: bis 2020 meist, ab 2022 selten). Deshalb rechnen wir ihn nicht mehr um, sondern sperren eine Aktie nach jedem Split für 14 Handelstage. Fehlte ein unbereinigter Kurs, hatten wir den Split-Faktor aus späteren Tagen genommen. Jetzt höchstens fünf Tage alte, sonst zählt der Tag nicht. Bei CrowdStrike mischen sich 2026 zwei Kursniveaus. Tage mit solchen Sprüngen und die 14 danach zählen nicht. Die Fondsliste war unvollständig.
- Neuer Lauf mit diesen Korrekturen: Frage 1 t = −5,24, Frage 2 (gegen die Lücke, 20 Tage) t = 0,08. Das Urteil bleibt.
- Nach dem ersten Lauf ergänzt, ohne Einfluss auf das Urteil: dieselben Aktien, Tage und Marken, aber ab 9:35 Uhr ein reiner Zufallskurs, der in jeder Minute so weit schwankt wie der echte, 60 Schritte je Minute, fünf Ziehungen. Vor Kosten bringt der wahre Weg im Mittel 0,00 R, die gnädige Fassung +0,22 R, die strenge −0,28 R, die saubere +0,06 R. Mit der Gebühr des Papers macht die gnädige Fassung daraus von 2016 bis 2023 +424 bis +1.242 %. Auf den echten Kursen sind es +1.463 %.
- Eine erste Fassung dieser Probe, bei der jede Minute per Münzwurf gespiegelt wurde (+814 bis +2.398 %), haben wir verworfen, nachdem wir ihr Ergebnis kannten: Weil dort jede Minute als Ganzes kippt, laufen Ausbrüche innerhalb der Minute zu oft weiter.
- Der zweite Agent hat die Zufallsprobe mit eigenem Code wiederholt: gnädig +641 bis +1.321 %, mit geglätteter Schwankung +118 bis +363 %. Auch dort ist die Wahrheit null. Die echten Kurse lagen in der Zeit des Papers vor Kosten 0,05 bis 0,15 R über dem Zufall, seit 2024 nicht klar darüber. Zufall erklärt also einen großen Teil, aber nicht alles.
- Lesart „über das Hoch“: Wir lösen aus, sobald das Hoch berührt wird, wie ein Stopp-Auftrag genau auf dem Hoch. Liegt er einen Cent darüber, macht die gnädige Fassung +3.187 statt +1.463 %, die saubere +47 statt +57 %. Durch Rundung fehlen in dieser Zusatzrechnung einige Ausbrüche um genau einen Cent, der zweite Agent kommt ohne diesen Fehler auf +3.211 und +58 %.

### 50. Übernahme-Prämie: Wird man dafür bezahlt, die letzten Prozent einer Übernahme abzuwarten? (`uebernahme`)

Festgeschrieben am 24.12.2026, bevor ein einziger Kurs geladen war. Lukas wollte einen Vorteil, der ökonomisch Sinn ergibt. Deshalb fragen wir zuerst, wer uns bezahlt und warum. Angesehen haben wir drei Ideen: Fonds mit Abschlag zu ihrem Wert (in Europa als Privatanleger kaum kaufbar), Anleihen, die ihre gute Note verlieren (freie Daten nur als ETF), und Übernahmen gegen Bargeld. Gewählt haben wir die Übernahmen, weil es einen klaren Zahler gibt, weil wir die Kurse auch von verschwundenen Firmen haben und weil man die Aktien normal kaufen kann. Es ist die 50. Frage in diesem Projekt. Wer das Ergebnis hervorhebt, sagt das dazu.

- **Wer bezahlt und warum:** Ein Käufer bietet 25 Dollar je Aktie, die Börse zahlt bis zum Abschluss vielleicht 24,50. Viele Aktionäre verkaufen trotzdem sofort. Sie haben den großen Gewinn schon und wollen nicht das Risiko tragen, dass der Deal platzt. Wer ihnen die Aktie abnimmt, versichert sie dagegen und bekommt dafür die letzten Prozent.
- **Vorbild:** Mitchell und Pulvino (2001, Journal of Finance, Text größtenteils gelesen), 4.750 Übernahmen von 1963 bis 1998: nach Kosten rund 4 % im Jahr mehr als erklärbar. In schweren Börsenkrisen verliert man aber mit, ähnlich wie beim Verkauf von Put-Optionen.
- **Gegenstimme:** Jetley und Ji (2010, Financial Analysts Journal, Zusammenfassung gelesen): Der Abstand ist seit 2002 um mehr als 4 Punkte geschrumpft, weil mehr Geld hinterherläuft. Wer wissen will, was heute geht, soll nur auf die Zeit seit 2002 schauen. Genau die nehmen wir.
- **Verträge:** alle DEFM14A (Einladung zur Abstimmung über den Verkauf) und SC TO-T (Angebot direkt an die Aktionäre) bei der SEC seit 2001. Feste Suchmuster lesen den Barpreis je Aktie, das Kürzel und die im Text genannten Schlusskurse (`lab/studien/uebernahme_daten.py`). Heraus fallen Börsenmäntel (SPACs), Deals mit Aktien als Bezahlung, Angebote nur für einen Teil der Aktien und alles, was nicht eindeutig ist. Gezählt wird jeder Grund.
- **Kurse:** Minutenkurse aus der freien Sammlung `mito0o852/OHLCV-1m`, auch von verschwundenen Firmen. Tagesschluss ist der letzte Kurs zwischen 9:30 und 16:00 Uhr New York. **Prüfung:** Mindestens ein im Vertrag genannter Schlusskurs muss auf 3 % passen, und mindestens die Hälfte der prüfbaren. Sonst fällt der Deal heraus. Dividenden fehlen, das macht uns eher schlechter. Kurse selbst kommen nicht ins Repo.
- **Kauf:** zum Schluss des ersten Handelstags nach der Einreichung, wenn der Barpreis nach Kosten zwischen 1 % und 20 % über dem Kurs liegt und der mittlere Umsatz der 20 Tage davor (Median) mindestens 500.000 Dollar beträgt. Unter 1 % lohnt das Risiko nicht. Über 20 % glaubt die Börse nicht mehr an den Deal.
- **Ende:** der letzte Kurs, bevor die Aktie verschwindet (zehn Handelstage ohne Kurs). Wir rechnen mit diesem Kurs und nie mit dem Barpreis aus dem Vertrag. Ein falsch gelesener Vertrag kann so keinen Gewinn erfinden. Ist die Aktie nach 252 Handelstagen noch da, wird sie verkauft. Geplatzte Deals bleiben bis dahin im Depot.
- **Depot:** je Deal ein Zwanzigstel des Kapitals, höchstens 20 zugleich, kein Kredit. Bei zu vielen Deals am selben Tag zählt der größere Abstand. Der Rest liegt in T-Bills. Kosten 0,15 % beim Kauf und bei einem Verkauf an der Börse. Die Auszahlung beim Abschluss kostet nichts.
- **Datenfehler:** Ein Tag, der mehr als 25 % daneben liegt und am nächsten Tag zurückspringt, bekommt den Kurs vom Vortag.
- **Messung:** Monatsrenditen des ganzen Kapitals über dem Zins, ab Januar 2002. Alpha heißt: was übrig bleibt, wenn man abzieht, was der Aktienmarkt erklärt (Regression auf den US-Markt von Ken French, t-Wert nach Newey-West mit 6 Lags).
- **Frage 1 (Wird man bezahlt?):** Alpha von Januar 2002 bis heute über null mit t ≥ 2.
- **Frage 2 (Auch heute noch?):** dasselbe nur ab Januar 2016.
- **Frage 3 (Mehr als eine Versicherung gegen den Crash?):** Alpha über den ganzen Zeitraum, wenn zusätzlich der Put-Verkauf abgezogen wird (PUT-Index der Cboe), über null mit t ≥ 2.
- **Urteil:** Alle drei Ja = hält. Frage 1 Nein = kippt. Sonst teils.
- **Ohne Urteil gezeigt, alle Varianten gespeichert:** Mindestabstand 0, 0,5, 2, 3 und 5 %, ohne Obergrenze; Verkauf am Tag nach einem Tagesverlust von 10 %; 10 und 40 Plätze; Kosten 0, 0,3 und 0,5 %; Mindestumsatz 0, 2 und 10 Mio. Dollar; kleine gegen große Deals (Umsatz unter oder über dem Median des Jahres), weil große Fonds an kleinen kaum etwas verdienen können; Abstimmung gegen direktes Angebot; jedes Jahr; Anteil geplatzter Deals und was sie kosten; Krisenmonate (Markt unter −4 %); Gleichlauf mit echten Fonds, die dasselbe tun (MNA, MERFX, ARBFX).
- **Was schon bekannt war:** die Zahlen oben. Aus einem Blog (Alpha Architect, 2023) auch, dass echte Fonds von Ende 2009 bis Anfang 2023 nur 2 bis 4 % im Jahr brachten. Vor dem Festschreiben haben wir die Verträge geladen, um das Lesen zu prüfen: 8.339 Dokumente, davon 3.096 mit eindeutigem Barpreis, Kürzel und Börsenkurs (1.952 Abstimmungen, 1.144 direkte Angebote). Dabei fielen zwei eigene Lesefehler auf (falsch ausgeschnittene Kürzel, reine Bargeld-Deals als Aktientausch gezählt), beide behoben. Kurse und Renditen haben wir nicht angesehen.
- **Vorwärts:** Fällt das Urteil nicht auf „kippt“, kommt die Liste der gerade offenen Deals mit Abstand ins Repo, bevor ihr Ausgang bekannt ist.

**Nachträge zu Nr. 50**
- Erster Lauf am 24.12.2026: **kippt.** Alpha seit 2002 0,07 % im Jahr (t = 0,09), seit 2016 1,04 % (t = 1,10), mit Put-Verkauf 0,09 % (t = 0,10).
- **Nachtrag 1, eigener Lesefehler:** Einige Angebote galten nur für einen Teil der Aktien (ImClone 2001, Ford 2008, Foundation Medicine 2015, Supervalu 2013), obwohl solche nach der Regel nicht zählen. Der Text sagt „purchase up to“ und dann eine Zahl. Sie fallen jetzt heraus.
- **Nachtrag 2, Gegenrechnung durch einen zweiten Agenten** mit eigenem Leseprogramm, nur nach diesen Regeln: 447 Deals, 0,76 % (t = 1,63), seit 2016 0,44 % (t = 0,49), mit Put-Verkauf 0,80 % (t = 1,40). Dasselbe Urteil. 426 Deals sind gemeinsam, ihre Renditen gleich. Beide Listen zusammen: 0,42 % (t = 0,67). Seine Funde, behoben: Nicht gekaufte Verträge sperrten spätere derselben Aktie. Die PUT-Datei der Cboe hat vor 2007 nur einzelne Tage, Frage 3 beginnt deshalb erst 2007-02.
- **Endstand: kippt.** 488 Deals, Alpha +0,41 % (t = 0,64), seit 2016 +0,77 % (t = 0,91), mit Put-Verkauf +0,26 % (t = 0,34).
- **Nachtrag 3, der wunde Punkt:** Reine Kurse kennen keine Dividenden, und beim Abschluss fehlen die letzten Cent. Sigma Designs steht deshalb mit −96 % da, zahlte aber 6 Dollar je Aktie aus. Ohne Sigma +0,58 % (t = 0,95). Mit geschätzten 1,5 % Dividende im Jahr und vollem Barpreis beim Abschluss +1,20 % (t = 2,05), seit 2016 +1,87 % (t = 2,60). Damit wäre das Urteil „teils“. Weil die Schätzung nach dem ersten Lauf kam, bleibt es bei „kippt“. Klären kann das nur ein Test nach vorn mit echten Auszahlungen.

### 51. Geplatzter Deal: Wird man bezahlt, wenn man kauft, was Übernahme-Fonds loswerden müssen? (`geplatzt`)

Festgeschrieben am 24.12.2026, nach dem ersten Lauf von Nr. 50 und bevor eine Rendite nach einem Kurssturz gerechnet war. Nr. 50 fragt, ob man fürs Warten auf den Abschluss bezahlt wird. Hier ist die andere Seite: Platzt ein Deal, sitzen die Aktien bei Fonds, die nur den Abschluss wollten. Sie müssen alle zugleich raus, egal zu welchem Preis.

**Weil wir suchen, gilt eine höhere Hürde.** Es ist der zweite Versuch auf denselben Daten. Wie bei Nr. 23 verlangen wir deshalb t ≥ 3 statt 2.

- **Vorbild:** Mitchell, Pedersen, Pulvino (2007, Slow Moving Capital, Auszüge gelesen): Beim Crash 1987 wurden Übernahme-Händler von Käufern zu Verkäufern, und die Abstände blieben monatelang zu groß, weil neues Geld nur langsam kam.
- **Gegenstimme:** Malmendier, Opp, Saidi (2016, Journal of Financial Economics, Zusammenfassung gelesen): Firmen, deren Übernahme gegen Bargeld scheitert, bleiben dauerhaft höher bewertet als vorher, im Schnitt um 15 %. Dann wäre der Kurs nach dem Platzen kein Notverkauf, sondern ein fairer neuer Preis.
- **Deals:** dieselben Verträge und Kurse wie in Nr. 50, egal wie groß der Abstand war. Mittlerer Umsatz (Median, 20 Tage vor dem Sturz) mindestens 500.000 Dollar am Tag.
- **Ereignis:** der erste Tag, an dem die Aktie mindestens 10 % unter dem Vortag schließt, innerhalb von 230 Handelstagen nach dem Kauftag aus Nr. 50. Am Vortag muss sie noch bei mindestens 75 % des Barpreises gestanden haben, der Deal lebte also. Der Umsatz in Dollar ist mindestens dreimal so hoch wie der Median der 20 Tage davor. Steht der Kurs am nächsten Tag wieder höchstens 5 % unter dem Stand vor dem Sturz, ist es kein Ereignis (Datenfehler oder Fehlalarm).
- **Trade:** Kauf zum Schluss des Tages nach dem Sturz, Verkauf zum Schluss des 20. Handelstags danach oder zum letzten Kurs, wenn die Aktie vorher verschwindet. Kosten 0,25 % je Weg.
- **Vergleich:** der ETF IWM auf kleine US-Aktien in denselben Tagen. Gezählt wird, was darüber liegt.
- **Frage 1:** Ist der mittlere Mehrertrag je Trade über null mit t ≥ 3? Trades aus demselben Monat zählen für den t-Wert als eine Gruppe.
- **Frage 2 (Auch heute noch?):** Ist er für Käufe seit Januar 2016 über null, und schlägt mehr als die Hälfte dieser Trades den IWM?
- **Urteil:** Hält: beide Ja. Teils: Frage 1 mit t zwischen 2 und 3, oder t ≥ 3 ohne Frage 2. Kippt: sonst.
- **Ohne Urteil gezeigt, alle Varianten gespeichert:** 1, 3, 5, 10, 40 und 60 Tage halten; Kauf am Tag des Sturzes, drei und fünf Tage danach; Sturz ab 7,5, 15 und 20 %; doppelte Kosten; ohne Vergleich; ohne die fünf besten Trades; Median; je Jahr; kleine gegen große; der mittlere Weg vom zehnten Tag vor bis zum 60. Tag nach dem Sturz.
- **Was schon bekannt war:** aus Nr. 50 die Rendite geplatzter Deals über das ganze Jahr, dazu zwölf der schlimmsten und zwölf der besten Deals mit Namen. Darunter sind Rent-A-Center und Xcerra, die nach dem Platzen kräftig stiegen, und Sigma Designs, Take-Two und Akorn, die weiter fielen. Die Variante, die nach 10 % Tagesverlust verkauft, war vor 2016 besser und seit 2016 schlechter als Halten. Das spricht seit 2016 für eine Erholung und davor dagegen. Wege nach dem Sturz und Mittelwerte über 20 Tage kennen wir nicht.
- **Vorwärts:** Fällt das Urteil nicht auf „kippt“, läuft die Regel ab Januar 2027 im Papierdepot mit.

**Nachträge zu Nr. 51**
- Erster Lauf am 24.12.2026: **kippt.** 50 Trades, im Schnitt +1,60 % (t = 0,51), seit 2016 18 Trades, +3,52 %, 44 % besser.
- **Nachtrag 1, Gegenrechnung durch einen zweiten Agenten:** 45 Trades, +1,66 % (t = 0,66), dasselbe Urteil. Er fand acht falsche Ereignisse bei uns: Bei BV gehörte das Kürzel schon einer anderen Firma, CCE, FLA und KLXI waren Auszahlungen oder Abspaltungen beim Abschluss, PRGO, OPWV, CRN und FRGO Teil- oder Mischangebote oder längst erledigte Verträge. Deshalb endet die Suche jetzt, wenn die Aktie verschwindet, und am Vortag darf der Kurs höchstens 110 % des Barpreises betragen.
- **Endstand: kippt.** 39 Trades, +2,48 % (t = 0,66), seit 2016 12 Trades, +5,84 %, 42 % besser. Lockerere Bedingungen (Vortag ab 70 %, Umsatz egal) ändern nach seiner Rechnung nichts.

### 52. Rausgeworfen: Lohnt es sich, zu kaufen, was aus dem S&P 500 fliegt? (`rauswurf`)

Festgeschrieben am 24.12.2026, nach den ersten Läufen von Nr. 50 und 51 und bevor eine Rendite dieser Studie gerechnet war. Dritte und letzte Idee zur Frage nach einem ökonomisch sinnvollen Vorteil. **Weil wir suchen, gilt wieder t ≥ 3 statt 2.** Wer das Ergebnis hervorhebt, sagt dazu, dass es drei Versuche waren.

- **Wer bezahlt und warum:** Fliegt eine Firma aus dem S&P 500, müssen alle Indexfonds sie am selben Abend verkaufen. Ihnen ist der Preis egal, sie wollen nur dem Index folgen. Wer dann kauft, gibt ihnen Geld genau in dem Moment, in dem es sonst keiner tut.
- **Vorbild:** Arnott, Brightman, Kalesnik, Wu (2023, Financial Analysts Journal, Zusammenfassung gelesen): Im Jahr nach der Änderung laufen Rauswürfe im Schnitt 22 % besser als Neuaufnahmen. Arnott und andere (2024, Auszüge gelesen): Rauswürfe schlagen den Markt fünf Jahre lang um mehr als 5 % im Jahr, der faire Vergleich seien aber kleine, billige Aktien.
- **Gegenstimme:** Greenwood, Sammon (2025, Journal of Finance, Zusammenfassung und Auszüge gelesen): Der Kurssturz beim Rauswurf lag von 2000 bis 2009 bei rund −12 % und von 2010 bis 2020 bei fast null. Wo nichts gedrückt wird, kann sich auch nichts erholen.
- **Liste:** `fja05680/sp500` auf GitHub (MIT-Lizenz), Datei `inputs/sp500_changes.csv`, Stand 23.12.2026. Sie nennt jede Änderung mit dem Tag, ab dem sie gilt, dem damaligen Kürzel und dem Grund. Es zählen alle Rauswürfe seit Januar 2001 mit Grund „market cap“, „domicile“ oder „bankruptcy“. Übernahmen und Umbenennungen zählen nicht.
- **Kurse:** Minutenkurse aus `mito0o852/OHLCV-1m` wie in Nr. 50, auch von verschwundenen Firmen, Tagesschluss 16:00 Uhr, bis Ende März 2026. Gibt es dieselbe Aktie noch bei Yahoo und passen die Tagesrenditen zusammen (Gleichlauf mindestens 0,95 im Fenster), nehmen wir die Yahoo-Renditen mit Dividenden und Splits. Sonst gelten die Rohkurse ohne Dividenden, das macht uns eher schlechter. Ein Sprung um mehr als 30 % ohne auffälligen Umsatz (unter dem 2,5-Fachen des 20-Tage-Medians) und nahe an einem glatten Verhältnis zählt als Aktiensplit.
- **Kauf:** zum Schluss des ersten Tages, an dem die Firma nicht mehr im Index ist, einen Handelstag nach den Indexfonds. Gibt es dann keinen Börsenkurs mehr (zum Beispiel nach einer Pleite), wird nicht gekauft und gezählt.
- **Verkauf:** nach 252 Handelstagen. Verschwindet die Aktie vorher, gilt der letzte Kurs. Liegt er unter 2 Dollar, rechnen wir vorsichtshalber mit Totalverlust.
- **Depot:** alle Rauswürfe der letzten zwölf Monate, jeder gleich viel, jeden Monat neu verteilt. Kosten 0,2 % beim Kauf und beim Verkauf.
- **Messung:** Monatsrenditen. Alpha ist, was übrig bleibt, wenn man abzieht, was der Markt, kleine Firmen und billige Firmen erklären (die drei Faktoren von Fama und French). t-Wert nach Newey-West mit 6 Lags.
- **Frage 1:** Alpha von Januar 2002 bis März 2026 über null mit t ≥ 3?
- **Frage 2 (Auch seit der Effekt verschwunden sein soll?):** Alpha seit Januar 2010 über null mit t ≥ 2?
- **Urteil:** Hält: beide Ja. Teils: Frage 1 mit t ≥ 2, ohne dass beide Ja sind. Kippt: sonst.
- **Ohne Urteil gezeigt, alle Varianten gespeichert:** 1, 3, 6, 24, 36 und 60 Monate halten; Kauf 20 und 60 Handelstage später; doppelte Kosten; nur „market cap“; Totalverlust-Regel aus; ohne die fünf besten Aktien; zusätzlich Momentum als Faktor; seit 2016; je Jahr; gegen IWN (ETF auf kleine, billige US-Aktien) und gegen SPY; dieselbe Rechnung für die Neuaufnahmen („replacement“) und der Unterschied; der mittlere Weg von 60 Tagen vor bis 252 Tage nach dem Rauswurf.
- **Was schon bekannt war:** die Zahlen oben, dazu ein Zeitungsbeispiel (Apartment Investment and Management gegen Tesla, Dezember 2020). Von der Liste haben wir Aufbau, Zahl der Gründe und die letzten 25 Einträge angesehen. Eigene Renditen kennen wir nicht. Während des Laufs von Nr. 50 lag die Datenquelle schon vor, deren Aussagen betreffen aber andere Aktien.
- **Vorwärts:** Fällt das Urteil nicht auf „kippt“, kommen alle künftigen Rauswürfe ins Papierdepot, angefangen mit Mosaic und Alexandria Real Estate vom 21.12.2026.

**Nachträge zu Nr. 52**
- Erster Lauf am 24.12.2026: **kippt**, aber mit falschen Kursen. Zusammengelegte Aktien zählten als Gewinn (Unisys +4.122 %) oder als Pleite (Palm, BroadVision, Cendant).
- **Nachtrag 1, Splits:** Unser zweiter Versuch hielt dafür echte Kursstürze von 2008 für Splits. Jetzt gilt automatisch nur noch: Sprung auf mindestens das 2,6-Fache, nahe an einem ganzen Vielfachen ab drei, Umsatz in Dollar unter dem Zwölffachen des Medians. Kleinere Splits, genaue Verhältnisse und Abspaltungen stehen von Hand geprüft in `HAND` (`lab/studien/rauswurf.py`). Verschwindet ein Kürzel höchstens 25 Handelstage und kommt mit passendem Kurs zurück, ist es dieselbe Aktie, weil die Nasdaq nach Zusammenlegungen ein D anhängt. Cendant läuft als Avis Budget weiter (CAR, zehn zu eins).
- **Nachtrag 2, Gegenrechnung durch einen zweiten Agenten:** seit 2002 −5,8 % (t = −0,86), seit 2010 −11,2 % (t = −2,56), dasselbe Urteil. Alle unsere Aktien sind auch bei ihm, 245 von 249 mit derselben Rendite. Sein Fund: Lehman, Delphi und Dana wurden am Kauftag zum letzten Mal gehandelt und fielen still aus der Rechnung. Sie zählen jetzt als Totalverlust. Bei Windstream (27.04.2015, Abspaltung und Zusammenlegung am selben Tag) zählt der Tag als null.
- **Endstand: kippt.** 253 Aktien, Alpha seit 2002 −4,9 % (t = −0,80), seit 2010 −10,6 % (t = −2,60), bis 2009 +12,5 % (t = 0,78).
- Grenzen: Bei dieser Schwankung bräuchte t = 3 rund 17 % Alpha im Jahr. Ein kleiner Vorteil wäre nicht nachweisbar, ein Minus seit 2010 aber schon. Der wahrscheinlichste Grund für den Unterschied zu Arnott ist der Zeitraum, das Plus kommt aus Käufen von September 2008 bis April 2009.

### 53. Mini-Hedgefonds: Taugt das Rezept aus dem Instagram-Post? (`minifonds`)

Festgeschrieben am 30.12.2026, bevor eine Rendite dieser Studie gerechnet war. Angesehen hatten wir bis dahin nur den Post, die Quellen unten und die Mitgliederliste des S&P 500.

- **Vorbild:** Der Post „How to Create Your Own Mini Hedge Fund“ von quantscience_ (Instagram, 30.12.2026, acht Bildseiten, gelesen). Drei Strategien bekommen je 30 % des Kontos und kaufen jeden Monat je zwei Aktien: die mit dem größten Kursgewinn von vor zwölf bis vor einem Monat (Momentum), die mit dem höchsten Gewinn je Dollar Aktienkurs (Value) und die mit dem höchsten Rohgewinn je Dollar Bilanzsumme (Quality). Wählen mehrere dieselbe Aktie, zählt das zusammen, höchstens aber 30 % je Aktie. Mindestens 10 % bleiben Cash. Der Post rechnet mit sechs erfundenen Aktien und zeigt kein Ergebnis. Er endet mit einem Link zu einem Workshop.
- **Paper dahinter:** Novy-Marx, „Quality Investing“ (Auszüge gelesen): Bei großen US-Firmen brachten billige und zugleich profitable Aktien von 1963 bis 2013 9,2 % im Jahr über dem Zins, 3,7 % davon erklärt der Markt nicht. Gekauft wurden dort aber rund 30 % aller großen Firmen und nicht zwei.
- **Gegenstimmen:** Leippold, Rueegg (2018, European Financial Management, Zusammenfassung gelesen): Dass eine Gesamtnote besser ist als getrennte Strategien, war ein statistischer Zufall. Tickerguard (2026, gelesen): Die Magic Formula, also billig und profitabel, brachte von 2000 bis 2009 21,4 % im Jahr, von 2010 bis Juli 2026 aber nur 10,5 % gegen 14,3 % beim S&P 500.
- **Kaninchenbau:** Reddit können wir von hier aus nicht lesen, die Seite ist für uns gesperrt. Die Tricks kommen deshalb aus offenen Foren und Blogs: ein Faden im Forum von Portfolio123 vom 30.12.2026 (die fünf Aktien des S&P 500, deren 21-Tage-Schnitt am weitesten über dem 200-Tage-Schnitt liegt, angeblich 29,9 % im Jahr seit 2010) und The Part Time Trader, Teil 8 (Substack, November 2026).
- **Aktien:** alle Mitglieder des S&P 500 am jeweiligen Tag nach `fja05680/sp500` (MIT-Lizenz), also auch Firmen, die später übernommen wurden oder pleitegingen.
- **Kurse:** Yahoo mit Dividenden und Splits, unter dem heutigen Kürzel der Firma. Zur Kontrolle müssen die Tagesrenditen zu den Minutenkursen aus `mito0o852/OHLCV-1m` unter dem damaligen Kürzel passen (Gleichlauf mindestens 0,95). Gibt es die Firma bei Yahoo nicht mehr, gelten diese Minutenkurse (bis März 2026). Splits rechnen wir dort heraus, wenn auch die Aktienzahl in den Berichten passt, alle übrigen Sprünge über 25 % sehen wir einzeln an. Dividenden schätzen wir dort aus den gezahlten Dividenden im Bericht. Endet der Kurs, liegt das Geld bis zum nächsten Umbau in Cash. Bei einer Pleite im Index (Liste, Grund „bankruptcy“) zählt der Rest als verloren.
- **Bilanzen:** jede Zahl aus jedem Quartals- und Jahresbericht bei der SEC, nutzbar ab dem Tag nach der Einreichung. Zwölf Monate heißt: letztes Geschäftsjahr plus laufendes Jahr minus dieselben Monate im Vorjahr. Bilanzen, deren Stichtag länger als 200 Tage her ist, zählen nicht. **Value:** Gewinn der letzten zwölf Monate geteilt durch Börsenwert, das ist dasselbe wie Gewinn je Aktie durch Kurs. **Quality:** Rohgewinn, sonst Umsatz minus Herstellungskosten, geteilt durch die letzte Bilanzsumme. Banken, Versicherer und Immobilienfirmen haben keinen Rohgewinn und bekommen dort keinen Rang, wie bei Novy-Marx. Passt der Gewinn je Aktie aus dem Bericht nicht zu unserer Rechnung (Faktor zwei), gibt es keinen Rang.
- **Zeit:** Rang am letzten Handelstag eines Monats, Handel zur nächsten Eröffnung, erster Handel 1. Juli 2011 (seitdem müssen alle Firmen ihre Zahlen maschinenlesbar einreichen), letzter Monat November 2026. **Offen** sind Juli 2011 bis Dezember 2020. **Verschlossen** sind Januar 2021 bis November 2026. Alles, was man auswählt, wählt man nur mit den offenen Jahren.
- **Kosten:** 0,10 % je gehandeltem Dollar, wie im Post, auch für den Vergleich. Cash bekommt den Zins dreimonatiger US-Staatspapiere.
- **Vergleich aus dem Post:** alle Aktien gleich viel, zusammen 90 %, dazu 10 % Cash, jeden Monat neu verteilt. Zur Ansicht auch der S&P 500 (SPY).
- **Alle Fonds, die man hätte bauen können, 880 Stück:** sieben Mischungen der drei Strategien, 2, 5, 10, 20 oder 40 Aktien je Strategie, getrennt gewählt wie im Post oder nach einer Gesamtnote (Mittel der Ränge, gleich viele Plätze), und vier Tricks, jeder an oder aus. Die Strategien teilen sich immer 90 %, höchstens 30 % je Aktie.
  1. **Bremse:** Liegt der SPY am Monatsende unter seinem 200-Tage-Schnitt, wird nichts Neues gekauft. Was noch im Rang steht, bleibt.
  2. **Halteband:** Eine Aktie fliegt erst raus, wenn sie nicht mehr unter den doppelt so vielen Besten ist.
  3. **Branchen-Deckel:** höchstens ein Drittel der Plätze aus einer Branche (aufgerundet), zwölf Branchen nach Fama und French.
  4. **Ruhig wiegt mehr:** Gewicht nach dem Kehrwert der Schwankung der letzten 252 Tage statt gleich viel.
- **Frage 1 (Taugt das Rezept?):** das Original aus dem Post minus Vergleich, nach Kosten, Juli 2011 bis November 2026. Ja, wenn der mittlere Monatsvorsprung über null liegt mit t ≥ 2 (Newey und West, sechs Monate).
- **Frage 2 (Kann man den besten Fonds vorher erkennen?):** Der Fonds mit dem größten mittleren Vorsprung in den offenen Jahren wird einmal in den verschlossenen geprüft. Ja, wenn er dort über dem Vergleich liegt **und** in der besseren Hälfte aller 880.
- **Urteil:** Beide Ja = hält, eine = teils, keine = kippt.
- **Ohne Urteil gezeigt, alles gespeichert:**
  - Zusammenhang der Ränge aller 880 vorher und nachher und ein Test, ob der beste mehr ist als Glück (Reality Check nach White).
  - Jeder Trick im Paarvergleich: derselbe Fonds mit und ohne, 440 Paare, offene und verschlossene Jahre getrennt.
  - **Affen:** 5.000 Fonds, die jeden Monat statt der besten zwei je Strategie zwei zufällige kaufen, vor Kosten gegen das Original vor Kosten.
  - **Glück mit dem Kalender:** das Original, aber gehandelt am 1. bis 20. Handelstag des Monats.
  - **Falle 1, heutige Liste:** dasselbe Rezept nur mit den Mitgliedern von heute, wie in fast jedem Lehrvideo. **Falle 2, Hellsehen:** Bilanzen gelten ab ihrem Stichtag statt ab der Einreichung.
  - Der Trick aus dem Forum mit dessen Regeln, Januar 2010 bis November 2026, einmal mit allen Mitgliedern und einmal nur mit denen, die Yahoo heute noch kennt.
  - Kosten null und doppelt, jedes Jahr, größter Rückgang aus Monatswerten, jeder Kauf des Originals mit seinem Ergebnis.
- **Was schon bekannt war:** die Zahlen oben, dazu aus eigenen Studien, dass bekannte Aktien-Effekte nach der Veröffentlichung rund die Hälfte verlieren (`verfall`) und dass unter vielen Varianten immer eine glänzt (`glueck`). Allgemein bekannt ist, dass billige Aktien in den 2010ern zurücklagen und große Tech-Aktien vorn. Eigene Zahlen zu diesen Fonds kennen wir nicht.
- **Folge:** Die Fonds bleiben eingefroren. Das Original und der Sieger der offenen Jahre laufen ab dem 31.12.2026 live mit, egal wie das Urteil ausgeht.

**Nachträge zu Nr. 53** (30.12.2026, nach drei Datenproben ohne Renditen und vor der ersten Rechnung)
- **Kursquelle:** Die Sammlung `mito0o852/OHLCV-1m` ist seit Ende Dezember nicht mehr öffentlich. Wir nehmen eine offene Kopie mit denselben Dateien (`DissidentAI/OHLCV-1m-PARQUET_1992_2026_MARKET_DATA`). Deren Beschreibung nennt Finnhub als Herkunft und verweist auf dessen Bedingungen. Ins Repo kommen wie immer nur Ergebnisse. Für Firmen, die ab April 2026 verschwunden sind, gelten die Schlusskurse aus `syncster-data`.
- **Abdeckung:** Von rund 500 Mitgliedern haben je Monat 498 bis 503 einen Kurs. Es fehlen vor allem die zwei Aktien von Discovery bis 2020. 224 Aktien kommen aus den Minutenkursen, alle übrigen von Yahoo. Einen Rang bei Value haben je Monat 446 bis 490 Aktien, bei Quality 233 bis 296.
- **Rohgewinn:** Meldet eine Firma keinen, zählt Umsatz minus Herstellungskosten nur mit einem Gesamtposten (`CostOfRevenue`, `CostOfGoodsAndServicesSold`). Bei Transport und Restaurants (SIC 4000 bis 4799 und 5810 bis 5812) deckt dieser Posten nur einen Teil der Kosten ab, dort zählt nur ein selbst gemeldeter Rohgewinn. Werte über 1,5 gelten als Fehler. Anlass waren C.H. Robinson (3,9) und HP nach der Aufspaltung (2,0), aufgefallen an den Ranglisten, nicht an Renditen.
- **Gleichlauf:** gemessen in der Zeit im Index, ohne einzelne Tage mit mehr als acht Punkten Abstand (Splits und Abspaltungen, die nur Yahoo herausrechnet), höchstens zwei Prozent der Tage.
- **Von Hand geprüft:** 17 Abspaltungen und Zusammenlegungen bei verschwundenen Firmen, Liste `HAND` in `lab/studien/minifonds_daten.py`. An solchen Tagen zählt die Rendite null.
- **Zwei Aktiengattungen:** Hat eine Firma mehrere Aktien im Index (Alphabet), bekommt nur eine davon einen Rang. Im Vergleich sind beide.
- **Forum:** Für den Nachbau rechnen wir mit 0,05 % je Weg, so viel nennt der Faden, seine Broker-Gebühr fehlt.

**Zweiter Nachtrag zu Nr. 53** (31.12.2026, nach der Gegenrechnung)
- **Ergebnis:** Urteil **Teils**. Frage 1 Nein: Das Original brachte 13,6 % im Jahr, der Vergleich 11,1 %, t = 1,22. Frage 2 Ja: Der Sieger der offenen Jahre lag danach 5,8 Punkte im Jahr vor dem Vergleich und auf Platz 100 von 880.
- **Gegenrechnung:** Ein zweiter Agent hat alles nur nach diesen Regeln mit eigenem Code gebaut. Auch dort lautet das Urteil Teils. Mit derselben Aktienzahl waren 1.105 von 1.110 Käufen gleich, und das Original kam auf 13,7 % im Jahr (t = 1,25). Nimmt man die Aktienzahl vom Deckblatt der Berichte statt der aus dem Gewinn je Aktie, sind es 14,5 % (t = 1,39). Beides passt zum Wortlaut oben. Unsere Fassung ist näher an „Gewinn je Aktie durch Kurs“, deshalb bleibt sie.
- **Fehler, die dabei auffielen, alle behoben, nachdem wir Ergebnisse kannten:**
  1. AIG fehlte bei Value von März bis Mai 2012, weil die Gegenprobe an einem alten Jahr hängen blieb. Jetzt zählt nur der neueste Zeitraum.
  2. ViacomCBS, CBS, Viacom und 21st Century Fox hatten keine SEC-Nummer.
  3. Yahoo rechnet vier Abspaltungen falsch heraus (Expedia 21.12.2011, Ventas 18.08.2015, Danaher 05.07.2016, Xerox 03.01.2017). Diese Tage zählen als null.
  4. Zehn kleinere Abspaltungen bei verschwundenen Firmen zählten als Verlust, und Tage aus der Liste `HAND` wirkten erst ab 20 % Kurssprung.
  5. Geschätzte Dividenden waren bei einigen Firmen viel zu hoch, weil die Aktienzahl in Tausend gemeldet war.
  6. Bei der neuen Fox mischten sich Berichte des Vorgängers.
  7. Falle 2 zählte einen Stichtag am Monatsende erst einen Monat später, sie war dadurch zu klein (jetzt 18,3 % im Jahr statt 16,3 %).
- **Der Sieger hat gewechselt:** Vor den Punkten 3 bis 6 lag Momentum und Quality mit Halteband und Ruhig vorn (danach Platz 75), jetzt derselbe Fonds mit Branchen-Deckel. Ein einziger Tag bei Expedia reicht dafür. Bei der Gegenrechnung bleibt der alte vorn (Platz 64). Es ist praktisch ein Gleichstand, und Frage 2 ist bei beiden Ja.
- **Ohne Beleg:** Oben steht „wie in fast jedem Lehrvideo“. Das haben wir nie geprüft. In App und Artikel steht der Satz nicht.
- **Dazugekommen:** Beim Trick aus dem Forum zeigen wir auch den Wert mit monatlicher Neuverteilung auf je 20 % (22,6 % statt 25,0 % im Jahr), weil der Faden das nicht klar sagt. Die Gegenrechnung kommt hier auf 22,9 %, sie nimmt die Schnitte ohne Dividenden.


## Papierdepot (festgeschrieben am 22.12.2026, vor dem ersten Eintrag)

Nr. 41 und Nr. 42 sind die zwei kleinen Vorteile, die nach unseren Tests noch leben. Beide sind dünn, und beide haben wir ausgesucht, nachdem wir ihre Zahlen kannten. Ob sie echt sind, zeigen nur neue Daten. Deshalb laufen sie ab jetzt mit Spielgeld mit, getrennt von den eingefrorenen Fonds. Gerechnet wird in `lab/papier.py`.

- **Teil 1, IBS wie in Nr. 41:** dieselben 15 ETFs, ehrlicher IBS aus Minutenkerzen bis 15:50 Uhr New York, Kauf unter 0,10 zum Schluss, Verkauf zum nächsten Schluss, außer das Signal gilt wieder. Je Signal der gleiche Teil, eins geteilt durch die Zahl der ETFs mit gültigen Kerzen. Unter zehn gültigen ETFs und an halben Handelstagen kein Signal. Die Minutenkerzen kommen hier von Yahoo, weil die Sammlung aus Nr. 41 erst später nachgeliefert wird.
- **Teil 2, Monatsende wie in Nr. 42:** IEF, gekauft zum Schluss des vierten Börsentags vor Monatsende, verkauft zum Schluss des letzten. Die Börsentage kommen aus der festen Feiertagsregel der New Yorker Börse.
- **Zusammen:** erst der IBS, IEF bekommt, was übrig ist. Nie mehr als 100 %, kein Kredit.
- **Eintrag:** jeden Börsentag eine Datei in `papier/`, geschrieben nach dem Schluss und vor der nächsten Eröffnung. Danach wird sie nie geändert oder gelöscht. Ist es zu spät, gibt es für diesen Tag keinen Eintrag: Dann wird zum Schluss alles verkauft und nichts gekauft.
- **Was daran nicht echt ist:** Der Eintrag entsteht erst nach dem Schluss, weil GitHub nicht auf die Minute startet. Er nutzt nur Kerzen bis 15:50 Uhr und tut so, als wäre die Order rechtzeitig draußen gewesen. Kosten sind angenommen, nicht bezahlt.
- **Kosten:** IBS 2 Basispunkte pro Weg, IEF 1 Basispunkt. Bei Nr. 41 hieß es: mit 5 bleibt zu wenig übrig. Der Test hier prüft also den Fall, dass man günstig handeln kann.
- **Ergebnis:** Rendite über dem Zins, von jeder Position geht der Zins dreimonatiger US-Staatspapiere ab. Gerechnet wird nur aus den Einträgen und bereinigten Schlusskursen von Yahoo.
- **Beweisglas:** der Folgetest von Abraham Wald. Jeden Tag vergleichen wir zwei Erklärungen: „Der Vorteil ist so groß wie im Rücktest“ gegen „Da ist nichts“. Das Glas startet halb voll. Es füllt sich, wenn die neuen Daten besser zur ersten passen, und leert sich, wenn sie besser zur zweiten passen. Mittel und Schwankung aus dem Rücktest stehen in `papier/basis.json` und werden vor dem ersten Eintrag eingefroren (IBS ab 2016, Monatsende und Zusammen ab Dezember 2019, Monatsende in Monatswerten, die anderen in Tageswerten).
- **Entscheidung:** Voll heißt belegt, leer heißt widerlegt. Die Grenzen liegen bei 9 zu 1, also rund 10 % Irrtum auf jeder Seite. Bei diesem Test darf man jeden Tag hinsehen, ohne ihn zu verfälschen. Ist eine Grenze erreicht, steht das Ergebnis fest. Jeder Teil hat sein eigenes Glas.
- **Folgen:** Belegt heißt, der Teil darf Kandidat für eine neue Fondsversion werden, frühestens nach dem 31.12.2027. Widerlegt heißt, er läuft nur noch zur Ansicht mit, und der Artikel bekommt einen Nachtrag.
- **Erwartung:** Das dauert Jahre. Wie viele, rechnen wir mit der Basis aus und zeigen es in der App.
- **Was schon bekannt war:** alle Zahlen aus Nr. 41 und 42. Zusammen in einem Depot und über dem Zins haben wir beide noch nie gerechnet.

## Papierdepot, Teil 3: Kleine Aktien nach einem Sprung (festgeschrieben am 24.12.2026, vor dem ersten Eintrag)

In der Gegenrechnung zu Nr. 49 fiel auf: Kleine Aktien, die mit viel Umsatz über Nacht hochspringen, fallen in den 20 Tagen danach oft zurück. Das haben wir **im Nachhinein** gefunden, in Daten, die wir schon kannten. Es ist also eine Vermutung, kein Ergebnis. Ab Januar 2027 läuft sie mit Spielgeld mit, getrennt von Teil 1 und 2 und von den Fonds. Gerechnet wird in `lab/spruenge.py`.

- **Was dagegen spricht:** Muravyev, Pearson, Pollet (2025, Journal of Finance): Vorteile, die am Leerverkauf hängen, verschwinden im Schnitt, sobald man die Leihgebühr bezahlt. Gelesen: die Zusammenfassung. Deshalb rechnen wir hier mit echten Gebühren.
- **Signal am Tag t:** US-Aktie unter 1 Mrd. Dollar Börsenwert, Schluss über 5 Dollar, im Schnitt der letzten 14 Tage mindestens 500.000 Aktien Umsatz. Eröffnung mindestens 5 % über dem Schluss des Vortags, Umsatz des Tages mindestens das Dreifache dieses Schnitts, kein Split in dieser Zeit. Kurse, Umsatz und Börsenwert von Yahoo.
- **Trade:** Leerverkauf zur Eröffnung am nächsten Handelstag. Dagegen für denselben Betrag der ETF IWM auf kleine US-Aktien, damit der Markt nicht zählt. Rückkauf zum Schluss des 20. Handelstags nach dem Signal. Die Stückzahl bleibt gleich.
- **Größe:** je Trade ein Vierzigstel des Kapitals, höchstens 20 zugleich. Gibt es mehr Signale als Plätze, zählt der höchste Umsatz im Vergleich zum Schnitt. Eine Aktie, die schon läuft, wird nicht noch einmal verkauft.
- **Notbremse:** Schließt eine Aktie beim Doppelten des Einstiegs oder höher, wird sie zur nächsten Eröffnung zurückgekauft. Festgelegt, nachdem der Rückblick gezeigt hatte, dass ein einzelner Trade 2021 das Achtfache des Einsatzes verlor, und bevor wir ihre Wirkung kannten. Sie kostet im Rückblick Rendite und bleibt trotzdem.
- **Leihgebühr:** jeden Abend aus der offenen Liste von Interactive Brokers, in Prozent im Jahr, bezahlt für jeden Kalendertag auf 102 % des aktuellen Werts, durch 360. Verkauft wird nur, was dort steht, mit mindestens 1.000 freien Aktien und höchstens 40 % Gebühr im Jahr. Darüber frisst die Gebühr für 28 Kalendertage den ganzen Vorteil aus dem Rückblick auf. Fehlt eine laufende Aktie in der Liste, gilt die letzte Gebühr.
- **Handelskosten:** 0,25 % je Weg für die Aktie, 0,01 % für den IWM.
- **Eintrag:** jeden Börsentag eine Datei in `papier/spruenge/`, nach dem Schluss und vor der nächsten Eröffnung, mit neuen Trades, abgelehnten Signalen samt Grund, Gebühren und Notbremsen. Danach wird sie nie geändert oder gelöscht. Ist ein Trade zu Ende, kommt sein Verlauf im Verhältnis zum Einstieg in `papier/spruenge/ende/`, weil verschwundene Firmen bei Yahoo später fehlen. Erster Signaltag ist der 4. Januar 2027.
- **Rückblick mit demselben Rechenkern, ohne Leihgebühr:** seit 2022 387 Trades, im Schnitt +3,3 % je Trade, 6,7 % im Jahr auf das ganze Kapital bei 8,7 % Schwankung, t = 1,77. Von 2016 bis 2021 525 Trades, im Schnitt −1,7 %. 2020 war mit −34 % auf das Kapital sehr schlecht, 2024 mit −7 % ebenfalls im Minus. Firmen, die es nicht mehr gibt, fehlen fast ganz. Werte in `papier/spruenge/basis.json`, eingefroren.
- **Was wir vorher angesehen haben:** 14 Fassungen (Lücke ab 0, 5 oder 10 %, Umsatz ab dem Zwei-, Drei- oder Fünffachen, dazu das Original aus Nr. 49 und drei Vergleiche). Gewählt haben wir die mittlere, die vor dem Blick auf die Zahlen feststand, nicht die beste. Vor 2022 war keine davon verlässlich im Plus.
- **Beweisglas:** derselbe Test von Wald wie bei Teil 1 und 2. „So gut wie im Rückblick seit 2022, und das noch nach Leihgebühr“ gegen „Da ist nichts“, mit Tageswerten, Grenzen bei 9 zu 1. Im Mittel dauert das nach dem Rückblick rund fünf Jahre. Früher sehen wir, was das Leihen wirklich kostet.
- **Folgen:** Belegt heißt, der Vorteil ist wahrscheinlich echt. In einen Fonds kommt er dadurch nicht von selbst, weil ein Leerverkauf mehr verlieren kann als den Einsatz. Widerlegt heißt, er läuft nur noch zur Ansicht mit.
- **Was daran nicht echt ist:** Niemand fordert die geliehenen Aktien zurück, in Wirklichkeit passiert das, meist zur schlechtesten Zeit. Alle bekommen den Eröffnungskurs. Die freien Stücke gelten für einen einzelnen Broker. Zinsen auf den Verkaufserlös zählen nicht.

**Nachträge zu Teil 3** (24.12.2026, vor dem ersten Eintrag). Ein zweiter Agent hat den Rechenkern unabhängig nachgebaut. Trade für Trade kommt dasselbe heraus, er fand aber einen Fehler im Rückblick und mehrere Fallen im täglichen Lauf. Weil noch nichts aufgeschrieben war, haben wir alles vor dem Start behoben. Signal, Haltedauer, Größe, Kosten und Notbremse sind gleich geblieben.

1. **Rückblick, weggelassene Trades:** Unser erster Rückblick ließ Trades weg, wenn später in der Haltezeit etwas mit den Kursen nicht stimmte. Das kann man vorher nicht wissen. Jetzt zählt jeder Trade.
2. **Rückblick, Umsatz:** Die alte Sammlung sieht nur einen Teil des Umsatzes, den Yahoo meldet. Gemessen an 82 zufälligen kleinen Aktien seit 2022 sind es im mittleren Fall 63 %, je nach Jahr 50 bis 79 %. Den 500.000 Aktien im täglichen Lauf entsprechen dort also rund 315.000. Damit rechnet der Rückblick jetzt. Der Anteil schwankt, die Grenze ist deshalb nur ungefähr richtig.
3. **Neue Vergleichswerte**, sie ersetzen die Zahlen oben und die erste Fassung von `basis.json`: seit 2022 629 Trades, im Schnitt +2,7 % je Trade, 8,9 % im Jahr auf das ganze Kapital bei 11,1 % Schwankung, t = 2,00. Von 2016 bis 2021 755 Trades, im Schnitt −0,6 %. 2020 −30 % auf das Kapital, 2021 −6 %, 2022 bis 2024 zusammen −0,1 %. Fast der ganze Gewinn kommt aus 2025 (+22 %) und 2026 bis Oktober (+21 %). Alles vor Leihgebühr. Zum Vergleich die alten Werte: 387 Trades, +3,3 %, 6,7 % im Jahr, t = 1,77.
4. **Beweisglas:** „Im Mittel rund fünf Jahre“ ist der Median, in einem von fünf Fällen dauert es länger als 9 Jahre. Ist kein Vorteil da, sagt das Glas trotzdem in 6 % der Fälle „belegt“. Ist der Vorteil echt, aber nur halb so groß wie im Rückblick, entscheidet es praktisch wie ein Münzwurf (49 % belegt). „Widerlegt“ heißt also: nicht so gut wie im Rückblick. Es heißt nicht sicher: Da ist nichts. Ein erreichtes Urteil steht in `papier/spruenge/entscheidung.json` und ändert sich nicht mehr, auch wenn Kurse später berichtigt werden.
5. **Fehlender Kurs am letzten Tag:** Dann zählt der erste Kurs danach, bei der Notbremse die erste Eröffnung danach, spätestens nach 20 Handelstagen der letzte bekannte Kurs. In `ende/` kommt ein Verlauf erst drei Handelstage nach dem Ende.
6. **Notbremse und Aktienzusammenlegungen:** Legt eine Firma zehn Aktien zu einer zusammen, sieht das in noch nicht umgerechneten Kursen wie eine Verzehnfachung aus. Springt eine Aktie an einem Tag um 50 % oder mehr, muss deshalb eine zweite Angabe von Yahoo den Sprung bestätigen. Sonst greift die Notbremse nicht, der Eintrag nennt die Aktie „unklar“, und am nächsten Abend wird neu geprüft. Die Notbremse gilt bis zum vorletzten Tag, vorher fehlte dieser im Rechenkern.
7. **Keine Eröffnung am Einstiegstag:** Der Trade fällt aus und macht seinen Platz frei.
8. **Zu wenige Kurse:** Kommen für weniger als 80 % der gesuchten Aktien Kurse, entsteht kein normaler Eintrag. An einem Tag ohne Eintrag gibt es keine neuen Trades und keine Notbremse, laufende Trades gehen mit der letzten Gebühr weiter. Fehlt nur der Kurs einer laufenden Aktie, steht sie im Eintrag unter `ohne_kurs`.
9. **Leihgebühr, Stand 24.12.2026:** Von 40 Signalen seit Ende Oktober standen 39 in der Liste. Die mittlere Gebühr lag bei 0,7 % im Jahr, bei 6 lag sie über 40 %. Das ist die Gebühr vom 24.12. und nicht die vom Tag des Signals.

## Papierdepot, Teil 4: Mini-Hedgefonds live (festgeschrieben am 31.12.2026, vor dem ersten Eintrag)

Nr. 53 hat das Rezept aus dem Instagram-Post im Rückblick geprüft. Ab Januar 2027 laufen drei Fonds daraus mit Spielgeld weiter, getrennt von den Teilen 1 bis 3 und von den eingefrorenen Fonds. Gerechnet wird in `lab/mini.py`, Ränge und Gewichte kommen aus demselben Rechenkern wie die Studie.

- **Original:** je zwei Aktien aus Momentum, Value und Quality, wie im Post.
- **Sieger bis 2020:** der Fonds mit dem größten Vorsprung in den offenen Jahren von Nr. 53, festgelegt durch deren Regel: je zwei Aktien aus Momentum und Quality, getrennt gewählt, mit Halteband, ruhige Aktien höher gewichtet.
- **Fünf aus dem Forum:** die fünf Aktien des S&P 500, deren 21-Tage-Schnitt am weitesten über dem 200-Tage-Schnitt liegt, je 20 % beim Kauf. Verkauft wird erst, wenn eine Aktie die Top 5 verlässt, Gewinner werden nicht gekürzt, Cash bringt nichts. Diesen Fonds nehmen wir dazu, **nachdem** wir sein gutes Ergebnis im Rückblick kannten.
- **Auswahl:** nach dem Schluss des letzten Handelstags im Monat, mit den Mitgliedern dieses Tages (`fja05680/sp500`), Kursen von Yahoo und den bis zum Vortag eingereichten Bilanzen. Die erste Auswahl fällt am 31.12.2026.
- **Kauf:** zur nächsten Eröffnung, zuerst am 4. Januar 2027. Kosten 0,10 % je gehandeltem Dollar für alle drei.
- **Eintrag:** eine Datei je Monat in `papier/mini/`, geschrieben vor dieser Eröffnung und danach nie geändert. Fehlen Kurse für mehr als 3 % der Mitglieder, entsteht kein Eintrag, dann bleibt das Depot, wie es ist.
- **Abrechnung:** nach der ersten Eröffnung des Folgemonats kommen die Monatsrenditen aller gehaltenen Aktien nach `papier/mini/ende/`, damit verschwundene Firmen nicht verloren gehen. Verschwindet eine Aktie, zählt ihr letzter Kurs, das Geld liegt bis zum nächsten Umbau in Cash.
- **Vergleich:** SPY, und als „alle gleich viel“ der ETF RSP mit 90 % und 10 % Cash. RSP hält alle Aktien des S&P 500 zu gleichen Teilen, verteilt aber nur alle drei Monate neu.
- **Kein Urteil in Sicht:** Beim Vorsprung aus dem Rückblick bräuchte das Original rund 45 Jahre bis zu einem t-Wert von 2. Der Live-Test zeigt also vor allem, ob die Ausführung stimmt und ob der Vorsprung sofort verschwindet. Texte versprechen nichts anderes.
- **Probe vor dem Start:** An den Umbautagen 30.9. und 30.10.2026 kam der tägliche Rechenkern bei Kursen und Bilanzen auf dieselben Ränge wie die Studie. Abweichungen gab es nur bei einer Aktie, die danach geteilt wurde (Sandisk), und bei zwei Firmen mit neuer SEC-Nummer (Sysco, Exxon Mobil). Beides ist behoben.

**Nachtrag zu Teil 4** (31.12.2026, vor dem ersten Eintrag). Die Gegenrechnung zu Nr. 53 fand Datenfehler, dadurch hat der Sieger der offenen Jahre gewechselt. Live läuft deshalb: je zwei Aktien aus Momentum und Quality, getrennt gewählt, mit Halteband, **mit Branchen-Deckel** (die zwei Aktien einer Strategie kommen aus verschiedenen Branchen), ruhige Aktien höher gewichtet. Alles andere bleibt.

**Zweiter Nachtrag zu Teil 4** (01.01.2027, nach der ersten Auswahl, vor dem ersten Kauf). Nur die Anzeige war falsch: Sie zog die Gebühr schon ab, bevor gekauft war, und hätte in der Nacht nach jedem Monatsende den laufenden Monat auf null gesetzt. Jetzt zählt bis zum Kauf der Wert des alten Depots. Auswahl, Regeln und Kosten sind unverändert.

## Krisen-Simulator (festgeschrieben am 20.12.2026)

Ein Werkzeug zum Ausprobieren, kein Paper und kein Urteil. Fünf Anlagen mit Monatsrenditen seit 1926, in Dollar, ohne Kosten und Steuern. Der Mix wird jeden Monat auf die gewählten Anteile zurückgestellt.

- Nur frei nutzbare Quellen, alles Monatsmittel. So stehen keine Börsenkurse im Repo, und es gibt keine Nähte zwischen Fonds und Index.
- **Aktien:** S&P 500 mit Dividenden (Robert Shiller, offener Datensatz „s-and-p-500“). Seit Oktober 2023 fehlen dort die Dividenden, die letzte wird fortgeschrieben.
- **Staatsanleihen:** USA, zehn Jahre Laufzeit, aus dem Zins derselben Tabelle gerechnet.
- **Gold:** bis Februar 1968 der amtliche US-Preis (20,67 Dollar, ab Februar 1934 35 Dollar), danach der offene Datensatz „gold-prices“. US-Bürger durften von 1933 bis 1974 kein Anlagegold halten.
- **Rohstoffe:** bis Januar 1960 US-Großhandelspreise (BLS), danach der Gesamtindex der Weltbank (Pink Sheet, CC BY 4.0). Reine Preise: So konnte man das nicht kaufen, ein Fonds hätte zusätzlich Rollkosten und Zinsen.
- **Cash:** dreimonatige US-Staatspapiere (Federal Reserve, H.15) ab 1934, davor ohne Zinsen.
- **Preise:** US-Verbraucherpreise (BLS).
- Monatsmittel glätten: An einzelnen Tagen war es schlimmer. Neben jeder Krise steht deshalb der größte Rückgang des S&P 500 nach Tagesschlüssen (Yahoo, eine Kennzahl, ohne Dividenden): vom Hoch im Fenster drei Monate vor bis drei Monate nach dem Start bis zum Tief der folgenden 36 Monate.
- **Start:** Ende des letzten Monats vor dem Fall: September 1929, Januar 1973, August 1987, August 2000, Oktober 2007, Januar 2020, Dezember 2021. Gezeigt werden höchstens zehn Jahre.
- Aussteigen heißt: alles in Cash, bis zum Ende.
- Unsere Fonds laufen mit, wo es Kurven gibt: ab 2007 aus dem Rücktest (die Krisen kannten wir beim Bauen schon), bei 2000 aus der einmaligen Prüfung auf ungesehenen Daten bis Ende 2006. Vorher gibt es sie nicht.
- Die Rechnung im Browser wird gegen die Rechnung in Python geprüft.

## Entnahme-Rechner (festgeschrieben am 21.12.2026)

Ein Werkzeug zum Ausprobieren, kein Paper und kein Urteil. Die Frage: Wie viel kann eine Familie jedes Jahr aus ihrem Vermögen nehmen, ohne dass das Geld zu früh aufgebraucht ist? Dieselben Monatsrenditen wie im Krisen-Simulator (`krisen.json`, ab Januar 1926), in Dollar, vor Steuern.

- **Starts:** jeder Monat, für den die ganze Dauer in den Daten liegt. Bei 30 Jahren sind das alle Starts von Januar 1926 bis Dezember 1996.
- **Ablauf je Monat:** zuerst die Entnahme am Monatsanfang, dann die Rendite des Mix, dann die Kosten (ein Zwölftel des Jahressatzes). Der Mix wird jeden Monat auf die gewählten Anteile zurückgestellt.
- **Fester Betrag:** im ersten Jahr der gewählte Satz vom Startvermögen, verteilt auf zwölf Monate. Danach steigt der Betrag jeden Monat mit den Verbraucherpreisen. Reicht das Vermögen nicht mehr für eine volle Entnahme, ist das Geld aufgebraucht.
- **Fester Anteil:** jeden Monat ein Zwölftel des Satzes vom aktuellen Vermögen. Das Geld geht nie aus, dafür schwankt das Einkommen. Gezeigt wird das kleinste Monatseinkommen in Kaufkraft im Vergleich zum ersten Monat.
- **Geld reicht:** Anteil der Starts, bei denen das Geld mit festem Betrag bis zum Ende reicht.
- **Vermögen erhalten:** Anteil der Starts, bei denen das Vermögen am Ende in Kaufkraft mindestens so groß ist wie am Start. Gilt für die gewählte Regel.
- **Höchster sicherer Satz:** der größte Satz in Schritten von 0,1 Prozentpunkten, bei dem das Geld mit festem Betrag in allen Starts reicht. Daneben derselbe Satz für 90 % der Starts.
- **Voreinstellung:** 60 % Aktien und 40 % Staatsanleihen, fester Betrag von 4 %, 30 Jahre, Kosten 0,5 % pro Jahr. Wählbar: Satz 1 bis 10 %, Dauer 20, 30, 40 oder 50 Jahre, Kosten 0 bis 2 %.
- **Schwächen:** Nur US-Daten, also der Markt, der im 20. Jahrhundert besonders gut lief. Die Starts überlappen sich: 852 Starts über 30 Jahre sind keine 852 unabhängigen Versuche. Monatsmittel glätten, Gold und Rohstoffe wie im Krisen-Simulator. Keine Steuern.
- Die Rechnung im Browser wird gegen `lab/entnahme.py` geprüft.

## Aktien-Memo (festgeschrieben am 21.12.2026)

Ein langes Memo zu einer der 20 Aktien. Lukas hat Costco (COST) gewählt. Kein Test, kein Urteil, keine Empfehlung.

- **Aufbau:** Geschäft, Konkurrenz, Zahlen, Bewertung, Risiken, was die These kippen würde.
- **Bewertung:** nur aus `aktien.json` (Stand 18.12.2026). Der Rechenkern bleibt unverändert.
- **Fakten zum Geschäft:** nur aus Quellen, die wirklich geöffnet wurden, vor allem Geschäftsbericht und Mitteilungen der Firma. Jede Zahl steht mit Quelle und Datum in `app/src/data/memo/cost.json`. Was nicht belegt ist, kommt nicht hinein.
- **Kipp-Punkte:** messbar, mit dem Memo festgeschrieben und danach nicht mehr geändert. Geprüft bei den Nachkontrollen am 18.06.2027 und 18.12.2027, zusammen mit `thesen/`.

**Kipp-Punkte für Costco** (festgeschrieben am 21.12.2026 mit dem Memo). Die These hat zwei Teile: Das Geschäft bleibt stark (Punkte 1 bis 5), und der Preis verlangt zu viel (Punkt 6). Ein Teil kippt, sobald einer seiner Punkte eintritt. Geprüft wird mit den Quartalsberichten von Costco und dem Börsenwert am Prüftag.

1. Verlängerungsrate in den USA und Kanada unter 91,5 % (heute 92,3 %).
2. Zahlende Mitglieder wachsen gegen das Vorjahr um weniger als 2 % (heute 3,8 %).
3. Vergleichbarer Umsatz ohne Benzin und Wechselkurse in einem Quartal unter 4 % (erstes Quartal 2027: 7,7 %).
4. Operative Marge über zwölf Monate unter 3,5 % (Geschäftsjahr 2026: 3,85 %).
5. Umsatz der letzten zwölf Monate am 18.12.2027 unter dem vorsichtigen Pfad aus `thesen/` (326,6 Mrd. Dollar).
6. Börsenwert unter unserem guten Fall (453,0 Mrd. Dollar).

## Familien-Fallstudie (festgeschrieben am 21.12.2026, vor der ersten Rechnung)

Eine erfundene Familie bekommt eine Anlagerichtlinie, wie ein Family Office sie schreibt. Kein Paper, kein Urteil, keine Anlageberatung. Gerechnet wird nur mit den Monatsrenditen aus `krisen.json` (ab Januar 1926), in `lab/fallstudie.py`.

- **Die Familie:** erfunden. 40 Mio. Dollar aus dem Verkauf der eigenen Firma, zwei Generationen, Horizont 50 Jahre. Sie braucht im ersten Jahr 1,2 Mio. Dollar, also 3,0 % vom Start, danach mit den Verbraucherpreisen steigend (fester Betrag wie im Entnahme-Rechner). Kosten 0,6 % pro Jahr.
- **Ziel 1, das Geld reicht:** Mit 3,0 % festem Betrag reicht das Geld 50 Jahre lang, in allen Startmonaten seit 1926.
- **Ziel 2, die Schmerzgrenze:** In keiner der sieben Krisen des Krisen-Simulators zeigt der Depotauszug in den ersten fünf Jahren weniger als 70 % des Startwerts. Gerechnet in Dollar, nach Entnahmen und Kosten, mit denselben Startmonaten wie im Krisen-Simulator. Reichen die Daten keine fünf Jahre, zählt, was da ist.
- **Ziel 3, Vermögen für die nächste Generation:** möglichst oft nach 50 Jahren in Kaufkraft mindestens so viel wie am Start.
- **Sechs Kandidaten** (Aktien, Staatsanleihen, Gold, Rohstoffe, Cash): Nur Aktien 100/0/0/0/0, 80/20/0/0/0, 60/40/0/0/0, 40/60/0/0/0, Vier Viertel 25/25/25/0/25, Familienmix 50/30/10/0/10.
- **Regel:** Unter den Mixen, die Ziel 1 und Ziel 2 erfüllen, gewinnt der mit dem höchsten Anteil bei Ziel 3. Liegen zwei innerhalb eines Prozentpunkts, gewinnt der mit weniger Aktien. Erfüllt keiner beide Ziele, gewinnt unter denen mit Ziel 2 der, bei dem das Geld am öftesten reicht. Erfüllt keiner Ziel 2, gewinnt der mit dem kleinsten schlimmsten Krisenstand. Das schreiben wir dann offen hin.
- **Danach:** Für den Sieger der höchste sichere Satz über 50 Jahre bei 0,6 % Kosten, also wie viel Puffer die 3,0 % lassen.
- **Was schon bekannt war:** die Prüfwerte des Entnahme-Rechners, darunter 60/30/10 mit 3 % über 50 Jahre bei 1 % Kosten (das Geld reichte in 99,3 % der Starts), und die Krisenbilder ohne Entnahmen für Nur Aktien, 60/40 und Vier Viertel aus dem Krisen-Simulator.

## Familien-Fallstudie, Teil 2: Die Lösung (festgeschrieben am 21.12.2026, vor der ersten Rechnung)

Die drei Ziele scheitern an einem einzigen Ereignis, dem Absturz von 1929 bis 1932. Weniger entnehmen hilft kaum, weil jede Kürzung erst nach dem Absturz kommt (Nr. 32 und 33). Deshalb setzen wir beim Absturz selbst an, mit dem Zehn-Monats-Trend von Faber (2007). Er hat bei uns auf Daten nach 2007 gehalten und steckt in Preserve und Core. Gerechnet wird in `lab/loesung.py`.

- **Familie, Ziele, Kandidaten, Auswahlregel:** genau wie in Teil 1. Fester Betrag von 3,0 %, mit den Preisen steigend, 0,6 % Kosten, 50 Jahre, dieselben sechs Mixe.
- **Trendfilter, nur auf dem Aktienanteil:** Am Ende jedes Monats vergleichen wir den Gesamtrendite-Index der US-Aktien aus `krisen.json` mit dem Mittel seiner letzten zehn Monatswerte, diesen Monat eingeschlossen. Liegt er darunter, liegt der Aktienanteil im übernächsten Monat in Cash (dreimonatige US-Staatspapiere, vor 1934 ohne Zinsen), sonst in Aktien. Bis das erste Signal wirkt, liegt er in Aktien.
- **Warum erst im übernächsten Monat:** Die Aktienkurse in den Daten sind Monatsmittel. Ein Signal, das schon im nächsten Monat gilt, sähe dadurch besser aus, als es im echten Handel gewesen wäre. Ein Monat Abstand nimmt diesen Vorteil heraus.
- **Handelskosten:** Bei jedem Wechsel kostet der umgeschichtete Aktienanteil 0,1 %.
- **Der Rest des Mix** wird wie bisher jeden Monat auf die Anteile zurückgestellt.
- **Gelöst ist der Fall,** wenn nach der Regel aus Teil 1 ein Mix gewinnt, der Ziel 1 und Ziel 2 erfüllt. Sonst schreiben wir offen hin, dass auch der Filter nicht reicht.
- **Nur zum Vergleich, nicht für die Auswahl:** jeder Mix ohne Filter, derselbe Filter mit Signal schon im nächsten Monat, und mit zwölf statt zehn Monaten. Dazu der Anteil der Monate in Cash, die Wechsel pro Jahr und der tiefste Depotauszug je Krise.
- **Was schon bekannt war:** Teil 1, Nr. 32 und 33 und unser Faber-Test ab 2007. Dass Trendfilter in langen Abstürzen oft geholfen haben, ist allgemein bekannt. Mit den Monatsmitteln aus `krisen.json` haben wir den Filter nie gerechnet.

**Nachträge**
- Erster Lauf am 21.12.2026: **nicht gelöst.** Mit Filter erfüllt kein Mix Ziel 1. Ziel 2 schaffen 40/60 und Vier Viertel. Nach der Regel gewinnt 40/60 über „nur Ziel 2“, das Geld reicht dort in 59,3 % der Starts. Der Aktienteil liegt in 26,6 % der Monate in Cash, 1,13 Wechsel pro Jahr. Mit Signal schon im nächsten Monat erfüllen Nur Aktien und 80/20 Ziel 1, beide Ziele zugleich aber auch dann kein Mix.
- Gegenrechnung durch einen zweiten Agenten, nur nach diesen Regeln: alle Ziele, Krisentiefs, Anteile in Cash und der Sieger stimmen überein. Einzige Abweichung: Ziel 3 bei 80/20 mit 73,7 statt 73,9 %, also ein Startmonat. Grund ist die Buchung der Handelskosten (wir ziehen sie in jedem Wechselmonat ab, auch im ersten Monat einer Familie, die Gegenrechnung erst ab dem zweiten und vor der Rendite). Kein Ziel und kein Urteil ändert sich.

## Familien-Fallstudie, Teil 3: Der Preis jeder Lösung (festgeschrieben am 21.12.2026, vor der ersten Rechnung)

Der Trendfilter aus Teil 2 rettet zwar 1929, kostet aber so viel Rendite, dass das Geld nicht mehr immer reicht. Bevor wir weiter an einzelnen Mixen drehen, durchsuchen wir alle. Das ist eine Suche über die Geschichte, kein Test: Was sie findet, hätte seit 1926 funktioniert, mehr nicht. Gerechnet wird in `lab/preis.py`.

- **Suchraum:** jeder Mix aus Aktien, Staatsanleihen, Gold, Rohstoffen und Cash in Schritten von 10 Prozentpunkten (1.001 Mixe), jeweils ohne und mit dem Trendfilter aus Teil 2. Zusammen 2.002 Varianten.
- **Familie wie in Teil 1:** fester Betrag mit den Preisen, 0,6 % Kosten, 50 Jahre, Ziele 1 bis 3 und Schmerzgrenze 70 wie dort.
- **Frage:** Erfüllt irgendeine Variante mit 3,0 % Ziel 1 und Ziel 2?
- **Preis 1, weniger entnehmen:** der höchste Satz in Schritten von 0,1 Prozentpunkten, bei dem mindestens eine Variante Ziel 1 und Ziel 2 erfüllt, die Schmerzgrenze mit genau diesem Satz gerechnet.
- **Preis 2, mehr Schwankung aushalten:** bei 3,0 % unter den Varianten mit Ziel 1 der beste schlimmste Krisenstand. Auf diesen Wert müsste die Familie ihre Schmerzgrenze senken.
- **Preis 3, billiger anlegen:** dasselbe wie die Frage oben, aber mit 0,2 % statt 0,6 % Kosten. Schafft es keine Variante, gilt dafür dieselbe Rechnung wie bei Preis 2.
- **Auswahl, wenn mehrere passen:** höchster Anteil bei Ziel 3. Liegen Varianten innerhalb eines Prozentpunkts, gewinnt die mit weniger Aktien, dann die ohne Filter.
- **Gemeldet:** für jeden Preis der Mix, Filter ja oder nein, alle drei Ziele und das Krisentief je Krise. Dazu, wie viele Varianten bei 3,0 % Ziel 1 und wie viele Ziel 2 erfüllen.
- **Was schon bekannt war:** Teil 1 und 2, Nr. 32 und 33. Daraus wissen wir, dass von den zwölf Varianten aus Teil 1 und 2 keine beide Ziele schafft.

**Nachträge**
- Erster Lauf am 21.12.2026: Bei 3,0 % erfüllen 40 Varianten Ziel 1 (alle ohne Filter) und 912 Ziel 2, **beide zugleich keine.**
- Preis 1: 2,0 %. Genau eine Variante schafft dort beide Ziele, 40/50/0/10/0 mit Filter: Geld reicht immer, Ziel 3 in 70,3 % der Starts, schlimmster Stand 70,39 (1929). Bei 1,9 % sind es 27 Varianten, bei 1,8 % 99.
- Preis 2: Die Schmerzgrenze müsste auf 37,09 sinken (50/30/0/20/0 ohne Filter, Ziel 3 in 64,1 %).
- Preis 3: Mit 0,2 % Kosten schafft weiterhin keine Variante beide Ziele. Bester schlimmster Stand 42,79 (40/30/0/30/0 ohne Filter, Ziel 3 in 62,1 %).
- Nach dem ersten Lauf ergänzt, rein beschreibend und ohne Einfluss auf die Preise: die „Grenze“ für Sätze von 1,5 bis 3,5 %, je Satz die Zahl der Varianten mit Ziel 1, Ziel 2 und beiden sowie der beste schlimmste Stand unter den Varianten mit Ziel 1. Bis 2,1 % liegt der beste Mix immer mit Filter, darüber immer ohne.
- Gegenrechnung durch einen zweiten Agenten mit eigenem Code, nur nach diesen Regeln: alle Zahlen oben stimmen überein, auch der Abgleich mit Teil 1. Seine Einwände, die wir übernehmen: Preis 1 liegt nur 0,39 Punkte über der Schmerzgrenze, und alle drei Mixe aus den Preisen enthalten Rohstoffe, in den Daten eine reine Preisreihe, die man so nicht kaufen konnte.

## Familien-Fallstudie, Teil 4: Nur Anlagen, die man kaufen konnte (festgeschrieben am 21.12.2026, vor der ersten Rechnung)

Die Gegenrechnung zu Teil 3 hat einen wunden Punkt gefunden: Alle drei Mixe aus den Preisen enthalten Rohstoffe. In unseren Daten sind das reine Preise, so konnte man sie nicht kaufen (siehe Krisen-Simulator). Gold ist ein Grenzfall: Als Preis war es echt, aber US-Bürger durften es von 1933 bis 1974 nicht als Anlage halten. Teil 4 rechnet Teil 3 deshalb noch einmal nur mit Anlagen, die man kaufen konnte. Gerechnet wird in `lab/kaufbar.py` mit dem Rechenkern aus `lab/preis.py`.

- **Hauptrechnung, ohne Rohstoffe:** alle Mixe aus Aktien, Staatsanleihen, Gold und Cash in Schritten von 10 Prozentpunkten (286 Mixe), jeweils ohne und mit Trendfilter, zusammen 572 Varianten.
- **Strenger, nur zum Vergleich, ohne Rohstoffe und ohne Gold:** Aktien, Staatsanleihen und Cash (66 Mixe), zusammen 132 Varianten.
- **Alles andere wie in Teil 3:** dieselbe Familie, dieselben Ziele, dieselbe Frage bei 3,0 %, dieselben drei Preise, dieselbe Auswahl bei Gleichstand, dazu die Grenze von 1,5 bis 3,5 %.
- **Was daraus folgt:** Die fertige Anlagerichtlinie auf der Seite „Die Lösung“ nimmt ab jetzt die Mixe der Hauptrechnung, weil man nur die umsetzen kann. Die Karte und die Preise aus Teil 3 bleiben stehen, als Bild dafür, was mit allen Anlagen ginge. Weicht die strenge Rechnung ab, steht das daneben.
- **Was schon bekannt war:** alles aus Teil 3. Aus seiner Grenze wissen wir schon: Bei 1,8 % schafft 30 % Aktien, 70 % Staatsanleihen mit Filter beide Ziele, ganz ohne Rohstoffe und Gold. Bei 2,0 % schafft das nur eine Variante, und die enthält Rohstoffe. Preis 1 liegt in beiden Rechnungen also bei 1,8 oder 1,9 %. Wie viele Varianten ohne Rohstoffe bei 1,9 % beide Ziele schaffen, und die Preise 2 und 3 ohne Rohstoffe, haben wir nicht angesehen.

**Nachträge**
- Erster Lauf am 21.12.2026, Hauptrechnung ohne Rohstoffe: Bei 3,0 % erfüllen 18 Varianten Ziel 1 und 306 Ziel 2, beide keine. Preis 1: 1,9 %, 16 Varianten schaffen beide Ziele, gewählt wird 40/30/30/0/0 (Aktien, Staatsanleihen, Gold) mit Filter, Ziel 3 in 77,5 % der Starts, schlimmster Stand 72,19. Preis 2: 33,90 (60/30/10/0/0 ohne Filter, Ziel 3 in 90,5 %). Preis 3: nicht gelöst, bester Stand 41,79 (50/50 ohne Filter).
- Strenge Rechnung ohne Rohstoffe und Gold: 5 Varianten mit Ziel 1, 61 mit Ziel 2, beide keine. Preis 1: ebenfalls 1,9 %, 5 Varianten, gewählt wird 40/60 mit Filter (Ziel 3 in 71,2 %, schlimmster Stand 75,22). Preis 2: 33,90 (60/30/0/0/10 ohne Filter). Preis 3: wie oben.
- Gegenrechnung durch denselben zweiten Agenten mit seinem eigenen Code aus Teil 3: alle Preise, Mixe, Zahlen der Varianten und Krisenstände stimmen überein. In der beschreibenden Grenze zählt er bei 2,1 % 131 statt 132 Varianten mit Ziel 1, eine Variante auf der Kippe, wie in Teil 2 wegen der Buchung der Handelskosten. Den Ziel-3-Anteil des Siegers schreibt er als 77,4 statt 77,5 % (474 von 612 Starts). Kein Preis ändert sich.
- Sein Einwand, den wir übernehmen: Gold bringt 1929 bis Januar 1934 wie Cash nichts, deshalb sind die beiden Preis-2-Stände gleich. Der Vorteil von Gold im Sieger kommt aus dem Sprung auf 35 Dollar im Februar 1934, den US-Bürger nicht mitnehmen konnten. Die strenge Rechnung zeigt aber, dass der Satz von 1,9 % nicht am Gold hängt.
- Nach der Regel nimmt die Anlagerichtlinie die Mixe der Hauptrechnung. Die Mixe ohne Gold stehen jeweils daneben.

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
