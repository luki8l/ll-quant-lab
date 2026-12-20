# Zone lang: Methode

**Berichtigungen vom 20.12.2026** (Faktencheck nach dem Eichtest, der Text unten bleibt wie festgeschrieben):
- Schritt 2, μ für Große: Die Zahlen 8,0 bis 19,3 sind Mediane **vor** Steuern (Base Rate Book, Exhibit 8, S. 65). Im Code 1.0 fehlte der Faktor 0,79, den die Tabelle nennt. Seit 1.1 ist er drin. Der Probelauf unten ist noch mit den Werten vor Steuern gerechnet.
- Schritt 2, c für Kleine: Nissims Werte sind Regressionssteigungen, keine Korrelationen. Er nennt auch Jahr 5 bis 7 (0,388 / 0,349 / 0,329), unsere Formel liegt dort mit 0,445 / 0,434 / 0,428 zu hoch. Wirkung auf die Zonen höchstens ein Punkt. Bewusst nicht geändert, weil der Eichtest schon gelaufen ist.
- Schritt 4: Die 6 % Verwässerung der kleinsten Firmen gelten laut Quelle für drei Jahre zusammen, nicht pro Jahr. Die Grenze von 6 % pro Jahr ist damit unsere eigene Setzung.

Festgeschrieben in der Nacht auf den 20.12.2026, vor dem Eichtest und vor jeder Rechnung mit echten Firmen. Regeln und Urteil: `REGELN.md`, Zweite Paper-Runde, Nr. 15.

**Name:** Langfrist-Zone. **Idee:** 20.000 mögliche Zukünfte je Firma. Wachstum kommt aus der Grundrate der Größenklasse, die eigene Vergangenheit verschiebt nur ein wenig. Margen laufen zum Branchenwert zurück. Wachstum kostet Kapital. Heraus kommt kein Kursziel, sondern eine Verteilung.

## Eingaben je Firma
| Zeichen | Was | Haben wir? |
| --- | --- | --- |
| U | Umsatz zwölf Monate | ja |
| w3 | Umsatzwachstum drei Jahre | ja (`wachstum3`) |
| m0 | Median aus vier Jahren operativer Marge und den letzten zwölf Monaten, mal 0,79 (Steuer) | fast: `lesen()` rechnet `op_jahre` schon, speichert aber nur den ältesten Wert |
| KU | Umsatz / (Eigenkapital + Schulden minus Cash), begrenzt auf 0,5 bis 2,5 | ja |
| N | Cash minus Schulden | ja |
| r | verlangte Rendite 9,5 % oder 11,5 % | ja |

Warum operative Marge statt Cashflow-Marge: Für sie gibt es Grundraten, und sie springt weniger. Aktienlöhne sind darin schon Kosten. Die Cashflow-Marge bleibt als Gegenprobe.

## Schritt 1: Wachstum über zehn Jahre
- Verteilung: unsere Tabelle `ANTEILE` (real, je Umsatzklasse). Der fehlende Rest bis 100 % sind schrumpfende Firmen (je nach Klasse 5 bis 41 %). Er wird verteilt wie in der Gesamttabelle des Base Rate Book: 0 bis −5 %: 12,4; −5 bis −10: 3,2; −10 bis −15: 0,9; −15 bis −20: 0,3; −20 bis −25: 0,1 (Anteile von 16,9). Innerhalb eines Bereichs gleichmäßig, oberster Bereich 45 bis 50 %.
- Eigene Vergangenheit: z = (w3 minus Median) / Streuung der Größenklasse, begrenzt auf ±2,5. Werte für drei Jahre, Russell 3000 (Mauboussin 2021):

| Umsatz | bis 1 Mrd. | 1–5 | 5–10 | 10–25 | 25–50 | 50–100 | über 100 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Median | 9,0 % | 5,7 | 4,5 | 4,0 | 3,7 | 3,5 | 3,4 |
| Streuung | 28,6 % | 14,2 | 13,3 | 11,5 | 12,2 | 12,3 | 9,0 |

- Ziehung: u = Φ(ρ·z + √(1−ρ²)·ε₁), reales Zehn-Jahres-Wachstum = Quantil u der Verteilung, nominal = (1 + real) × 1,025 − 1 = g.
- **ρ = 0,25.** Herleitung: Das Base Rate Book misst 0,17 (drei gegen drei Jahre) und 0,19 (fünf gegen fünf). Eine gleichmäßige Jahreskorrelation von rund 0,06 passt ungefähr dazu (0,16 und 0,24) und ergibt 0,25 für „drei Jahre zurück gegen zehn Jahre vor“. Aus den Umsatzläufen von Chan u. a. folgt 0,13 bis 0,18 pro Jahr, das wäre ρ um 0,45. Deshalb als Band zeigen: ρ = 0 und ρ = 0,45.
- Jahrespfad: g_t = g + (g − 2,5 %) × (1 − 2(t−1)/9), mindestens −60 %. Im Schnitt g, im zehnten Jahr 2,5 %.

## Schritt 2: Marge nach Steuern
m_t = μ + c_t·(m0 − μ) + b·√(1 − c_t²)·ε₂, ε₂ Laplace-verteilt (Spitze in der Mitte, dicke Ränder), ein Zug je Pfad.

| | Große | Kleine |
| --- | --- | --- |
| c_t | 0,624 + 0,376 × 0,761^t | 0,422 + 0,578 × 0,526^t |
| Quelle | Base Rate Book 0,91 / 0,79 / 0,72 | Nissim 0,723 / 0,513 / 0,461 |
| c nach 10 Jahren | 0,65 (Quintilabstand sagt 0,71) | 0,42 |
| μ | 0,79 × Branchenmedian: Basiskonsum 8,0, zyklischer Konsum 8,0, Industrie 8,5, Material 11,4, Energie 12,1, IT 14,9, Gesundheit 15,7, Telekom 19,3 | 4,9 % (Median Nissim; Annahme: schon nach Steuern) |
| b | 4,3 Punkte (aus Quintilabstand 0,21) | 8,3 Punkte (aus Median 4,9 und 95. Perzentil 24,1) |

c_t ist an die veröffentlichten Korrelationen angepasst. Werte jenseits von fünf (Große) und vier Jahren (Kleine) sind hochgerechnet. Laplace statt Normalverteilung ist eine Setzung.

## Schritt 3: Cashflow und Wert
- S_t = S_{t−1}·(1 + g_t). Cashflow_t = S_t·m_t − max(0, S_t − S_{t−1}) / KU.
- Endwert = max(0, S₁₀·1,025·m₁₀ − S₁₀·0,025/KU) / (r − 0,025).
- Notausgang nach Jahr 5 (Setzung): Ist der Rest weniger wert als die Hälfte des gebundenen Kapitals (0,5·S₅/KU), wird zu diesem Preis verkauft.
- V = max(0, Barwert + N), geteilt durch die verwässerte Aktienzahl.

## Schritt 4: Verwässerung, bewusst nicht doppelt
Aktienlöhne sind schon Kosten. Verluste kommen als negativer Cashflow voll an, und neue Aktien zum fairen Preis verschieben nur, wer zahlt. Ein Extra-Abzug würde doppelt zählen. Als Warnhinweis: Wächst die Aktienzahl über 6 % pro Jahr (Niveau der kleinsten drei Umsatzzehntel 2020 bis 2022), steht das neben der Zone.

## Schritt 5: Die Zone
| Kurs liegt | Anzeige | Bedeutung |
| --- | --- | --- |
| unter Q25 von V | günstig | verlangte Rendite in mindestens 75 % der Zukünfte |
| Q25 bis Q50 | fair | in 50 bis 75 % |
| Q50 bis Q75 | ambitioniert | in 25 bis 50 % |
| über Q75 | viel Hoffnung | in weniger als 25 % |

- Eine Zahl vorn: **„In x von 100 Zukünften reicht der heutige Kurs für 9,5 % pro Jahr.“** Passt zum Glas-Bild.
- Zehn-Jahres-Rendite je Pfad = (1 + r)·(V/Kurs)^(1/10) − 1. Zeigen: Q10, Q25, Q50, Q75, Q90. Das nimmt an, dass der Kurs in zehn Jahren beim Wert ankommt.
- Für drei und fünf Jahre kein eigenes Kursziel, nur das Band Q25 bis Q75 mit r aufgezinst. Wie schnell Kurse zum Wert laufen, weiß niemand.

## Schritt 6: Wer keine Zone bekommt
Umsatz unter 100 Mio. Dollar oder m0 ≤ 0. Dort fehlen passende Grundraten. Anzeige: „Keine Zone möglich, das ist eine Wette auf ein Geschäftsmodell.“ Dazu nur die Reverse-DCF-Zahl, die es schon gibt.

## Schritt 7: Bezug zum Markt
Im Probelauf kommt ein typischer Großkonzern (Kurs dreifacher Umsatz) bei 9,5 % Anspruch nur in 5 von 100 Zukünften durch. Absolut gerechnet wird also fast alles „viel Hoffnung“ heißen. Das ist teils Aussage über den Markt, teils Strenge des Modells. Deshalb immer zwei Zahlen: die absolute Zone und der **Rang** der mittleren Zehn-Jahres-Rendite unter den 20 Aktien, später gegen die Marktprognose aus Kandidat 3. Den Anspruch nicht nachträglich senken, bis es besser aussieht.

## Technik
Fester Startwert 20261219, 20.000 Pfade, gespiegelte Zufallszahlen, dieselben Ziehungen für alle Firmen. Rechenzeit Millisekunden je Firma, also auch im Browser für die Regler möglich. Dann gilt wie bisher: Rechenkern in Python und TypeScript gleich halten.

## Probelauf mit erfundenen Firmen
Wert geteilt durch Umsatz. Handprobe ohne Zufall stimmt auf sechs Nachkommastellen. Zufallsfehler der Quantile unter 1 % bei Großen, unter 2 % ab dem Median bei Kleinen (dort beim Q25 rund 14 %, weil der Wert nahe null liegt).

| Firma (Umsatz, Wachstum, Marge nach Steuern, Kurs/Umsatz) | Q10 | Q25 | Q50 | Q75 | Q90 | Chance auf r | Wert null |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Tech-Riese (400 Mrd., 8 %, 25 %, 8×) | 1,9 | 2,5 | 3,4 | 4,5 | 5,9 | 3 % | 0 % |
| Industrie (9 Mrd., 2 %, 14 %, 4×) | 0,3 | 0,8 | 1,2 | 1,8 | 2,6 | 3 % | 2 % |
| Schnellwachser (7 Mrd., 33 %, 20 %, 20×) | 2,7 | 3,4 | 4,4 | 5,9 | 8,5 | 1 % | 0 % |
| Klein und solide (0,8 Mrd., 6 %, 9 %, 1,5×) | 0,0 | 0,1 | 0,4 | 1,3 | 2,7 | 21 % | 23 % |
| Großkonzern Durchschnitt (30 Mrd., 5 %, 11 %, 3×) | 0,1 | 0,5 | 0,9 | 1,5 | 2,3 | 5 % | 8 % |

Was auffällt:
- Ein Punkt weniger Anspruch hebt den Median um 16 bis 26 %. Der Anspruch ist der stärkste Hebel, nicht ρ.
- Bei Kleinen sind 23 % Totalverlust hoch. Grund: Nissims Streuung enthält auch die schlechtesten Firmen. Gut möglich, dass der Eichtest hier „zu breit“ sagt.
- **Offenlegung:** Ich kannte die heutigen Bewertungen der 20 Aktien aus `aktien.json`, und die erfundenen Firmen ähneln einigen davon. Die neue Methode selbst lief auf keiner der 20. Laplace und Notausgang kamen nach dem ersten Probelauf dazu, weil kleine solide Firmen sonst in 40 % der Fälle wertlos waren. Das gehört in `REGELN.md`.

## Bekannte Schwächen
- Grundraten kennen nur Firmen, die zehn Jahre überlebt haben. Laut Base Rate Book verschwindet rund die Hälfte binnen zehn Jahren nach dem Börsengang, meist durch Übernahme.
- Grundraten enden 2015 (Wachstum) und mischen Länder.
- Wachstum und Marge werden unabhängig gezogen. In Wahrheit hängen sie zusammen, dazu habe ich keine belegte Zahl.
- Das Modell weiß nichts über Produkte, Patente, Aufträge. Es ist der Blick von außen, der Reverse DCF zeigt den Blick des Marktes.
