import type { FundId, Version } from '../lib/data'
import type { Shape } from '../lib/glass'

export interface Recipe { rule: string; paper?: { id: string; label: string }; warnung?: { text: string; id: string; label: string } }
export interface FundText { id: FundId; name: string; job: string; shape: Shape; color: string; on: string; bench: string; short: string; rules: Partial<Record<Version, Recipe>> }
const STACK = 'Obendrauf läuft ein Trend-Motor: Er setzt in zehn Märkten auf steigende Kurse, wenn sie in zwölf Monaten mehr brachten als Cash, sonst auf fallende. 70 % des Risikos kommen vom Markt, 30 % vom Trend. Dafür nimmt der Fonds zeitweise Kredit auf. Schwankt alles zusammen zu stark, schrumpfen beide Teile und der Rest liegt in Cash.'
const BETS = 'Die andere Hälfte kommt aus vier kleinen Motoren, die wenig miteinander zu tun haben: Trend über zehn Märkte, ruhige gegen wilde US-Branchen, Anleihen nach Zinsgefälle und Gold. Signale werden über Monate geglättet, damit der Fonds wenig handelt. Dafür nimmt er Kredit auf, zusammen hält er höchstens das Dreifache seines Geldes.'
const EXAM = { id: 'endversion', label: 'So lief die Prüfung' }
const TREND = { id: 'tsmom', label: 'Moskowitz, Ooi, Pedersen (2012)' }

export const FUNDS: FundText[] = [
  { id: 'preserve', name: 'Preserve', job: 'Vermögen erhalten', shape: 'kolben', color: '--blue', on: '#ffffff', bench: '25/75 Aktien und Anleihen', short: '25/75', rules: {
    '1.0': { rule: 'Sechs ETFs. Jeder bleibt nur im Fonds, solange er über zwölf Monate mehr brachte als Cash. Ruhige Anlagen bekommen mehr Gewicht, der Rest liegt in Cash.', paper: TREND },
    '2.1': { rule: `Die Basis sind 25 % US-Aktien und 75 % Staatsanleihen. ${STACK}`, paper: TREND },
    '3.0': { rule: `Die Hälfte des Risikos kommt aus 25 % US-Aktien und 75 % Staatsanleihen. ${BETS}`, paper: EXAM } } },
  { id: 'core', name: 'Core', job: 'Langfristig wachsen', shape: 'rund', color: '--green', on: '#0d0d0f', bench: '60/40 Aktien und Anleihen', short: '60/40', rules: {
    '1.0': { rule: 'Sieben ETFs mit festen Quoten. Fällt einer unter seinen Schnitt der letzten zehn Monate, geht sein Anteil in Cash.', paper: { id: 'faber', label: 'Faber (2007)' } },
    '2.1': { rule: `Die Basis sind 60 % US-Aktien und 40 % Staatsanleihen. ${STACK}`, paper: TREND },
    '3.0': { rule: `Die Hälfte des Risikos kommt aus 60 % US-Aktien und 40 % Staatsanleihen. ${BETS}`, paper: EXAM } } },
  { id: 'equity', name: 'Equity Alpha', job: 'Mehr als der Aktienmarkt', shape: 'becher', color: '--amber', on: '#0d0d0f', bench: 'Weltaktien', short: 'Weltaktien', rules: {
    '2.1': { rule: `Die Basis sind Weltaktien. ${STACK}`, paper: TREND },
    '3.0': { rule: `Die Hälfte des Risikos kommt aus Weltaktien. ${BETS} Einzelne Aktien wählt er noch nicht aus.`, paper: EXAM, warnung: { text: 'Unser Glückstest leuchtet hier: Alle getesteten Varianten lagen pro Risiko vor dem reinen Markt, aber welche die beste ist, verrät die Vergangenheit nicht.', id: 'glueck', label: 'Zum Test' } } } },
  { id: 'digital', name: 'Digital Assets', job: 'Krypto mit Bremse', shape: 'rohr', color: '--pink', on: '#0d0d0f', bench: 'Bitcoin kaufen und halten', short: 'Bitcoin', rules: {
    '1.0': { rule: 'Bitcoin und Ether im Verhältnis 75 zu 25, aber nur bei positivem Trend über 28 Tage. Je wilder der Markt, desto kleiner die Position.', paper: { id: 'volmanaged', label: 'Moreira, Muir (2017)' } },
    '3.0': { rule: 'Bitcoin und Ether im Verhältnis 75 zu 25. Der Fonds misst den Trend über 14, 28, 56 und 112 Tage und kauft umso mehr, je klarer alle vier nach oben zeigen. Je wilder der Markt, desto kleiner die Position.', paper: EXAM } } },
]
export const EVENTS = [
  { week: '2008-11-21', short: '2008', name: 'Finanzkrise' },
  { week: '2018-12-14', short: '2018', name: 'Krypto-Winter' },
  { week: '2020-03-20', short: '2020', name: 'Corona-Crash' },
  { week: '2022-10-21', short: '2022', name: 'Zinsschock' },
]

/** Wie große Häuser mischen. Anteile in Prozent, von oben nach unten im Glas. */
export interface House { name: string; unit: string; layers: [string, number][]; text: string; link: { label: string; url: string } }
export const HOUSES: House[] = [
  { name: 'LGT Endowment', unit: 'Geld', layers: [['Alternative Anlagen', 60], ['Aktien', 28], ['Anleihen', 16]], text: 'Mehr als die Hälfte steckt in alternativen Quellen, allein 22 % in Private Equity. Das können wir mit ETFs nicht nachbauen. Zusammen sind es 104 %, weil auch etwas Kredit dabei ist.', link: { label: 'LGT Capital Partners, Aufteilung 2025', url: 'https://www.lgtcp.com/files/2026-04/lgt_capital_partners_tcfd_tnfd_report_2025_0.pdf' } },
  { name: 'Bridgewater All Weather', unit: 'Risiko', layers: [['Wachstum steigt', 25], ['Wachstum fällt', 25], ['Inflation steigt', 25], ['Inflation fällt', 25]], text: 'Nicht das Geld wird verteilt, sondern das Risiko: je ein Viertel für vier Wirtschaftslagen. Unser Nachbau mit ETFs war seit 2007 schwächer als ein simples 60/40.', link: { label: 'Bridgewater, The All Weather Story', url: 'https://www.bridgewater.com/resources/all-weather-story.pdf' } },
  { name: 'Unser Equity Alpha 3.0', unit: 'Risiko', layers: [['Weltaktien', 50], ['Trend', 12.5], ['Ruhige Branchen', 12.5], ['Zinskurve', 12.5], ['Gold', 12.5]], text: 'Halb Markt, halb vier unabhängige Motoren. Der einzige Umbau, der auch in Jahren gewann, die er nicht kannte.', link: { label: 'Zur Prüfung', url: '#endversion' } },
]

/** Was jedes Haus richtig macht und was davon im Lab steckt. Nur geöffnete Quellen. */
export const LESSONS: { house: string; idea: string; ours: string; link: { label: string; url: string } }[] = [
  { house: 'Renaissance, Jim Simons', idea: 'Tausende kleine Wetten, von denen nur gut die Hälfte aufgeht. Dazu niedrige Handelskosten.', ours: 'Mehrere unabhängige Motoren in einem Modell und geglättete Signale. Das Tempo und die Daten von Renaissance haben wir nicht.', link: { label: 'Institutional Investor', url: 'https://www.institutionalinvestor.com/article/2bswymr8cih3jeaslxc00/portfolio/famed-medallion-fund-stretches-explanation-to-the-limit-professor-claims' } },
  { house: 'JP Morgan', idea: '60/40 bleibt die Basis. 30 % Alternativen heben laut ihren Annahmen für 2027 die Sharpe Ratio um 21 %.', ours: 'Der Markt bleibt in jedem Umbau drin, der Rest kommt obendrauf.', link: { label: 'Kapitalmarktannahmen 2027', url: 'https://am.jpmorgan.com/us/en/asset-management/institutional/about-us/media/press-releases/jp-morgan-releases-2027-long-term-capital-market-assumptions/' } },
  { house: 'Goldman Sachs', idea: 'Von einer einfachen Basis aus verschieben, zum Beispiel mit mehr Gold und ruhigen Aktien.', ours: 'Die Motoren Gold und ruhige Branchen.', link: { label: 'Goldman Sachs Research', url: 'https://www.goldmansachs.com/insights/articles/how-to-build-a-global-investment-portfolio-for-the-next-decade' } },
  { house: 'AQR', idea: 'Vier Stile kombinieren: Value, Momentum, Carry und Defensive.', ours: 'Carry (Zinskurve) und Defensive sind drin. Value und Momentum über Länder und Branchen brachten seit 2007 nach Kosten nichts.', link: { label: 'Understanding Style Premia', url: 'https://www.aqr.com/insights/research/journal-article/understanding-style-premia' } },
  { house: 'Man AHL', idea: 'Trendfolge, die Aktien nur leerverkauft, hilft in Krisen mehr, bringt sonst aber weniger.', ours: 'Unser Trend-Motor in 3.0 macht es genauso.', link: { label: 'Equity and Bond Crisis Alpha', url: 'https://www.man.com/insights/trend-following-equity-and-bond-crisis-alpha' } },
]
