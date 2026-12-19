import type { SlotId, Version } from '../lib/data'
import type { Shape } from '../lib/glass'

export interface Recipe { rule: string; paper?: { id: string; label: string } }
export interface FundText { id: SlotId; name: string; job: string; shape: Shape; color: string; on: string; bench: string; short: string; rules: Partial<Record<Version, Recipe>> }
const STACK = 'Obendrauf läuft ein Trend-Motor: Er setzt in zehn Märkten auf steigende Kurse, wenn sie in zwölf Monaten mehr brachten als Cash, sonst auf fallende. 70 % des Risikos kommen vom Markt, 30 % vom Trend. Dafür nimmt der Fonds zeitweise Kredit auf. Schwankt alles zusammen zu stark, schrumpfen beide Teile und der Rest liegt in Cash.'
const TREND = { id: 'tsmom', label: 'Moskowitz, Ooi, Pedersen (2012)' }

export const FUNDS: FundText[] = [
  { id: 'preserve', name: 'Preserve', job: 'Vermögen erhalten', shape: 'kolben', color: '--blue', on: '#ffffff', bench: '25/75 Aktien und Anleihen', short: '25/75', rules: {
    '1.0': { rule: 'Sechs ETFs. Jeder bleibt nur im Fonds, solange er über zwölf Monate mehr brachte als Cash. Ruhige Anlagen bekommen mehr Gewicht, der Rest liegt in Cash.', paper: TREND },
    '2.1': { rule: `Die Basis sind 25 % US-Aktien und 75 % Staatsanleihen. ${STACK}`, paper: TREND } } },
  { id: 'core', name: 'Core', job: 'Langfristig wachsen', shape: 'rund', color: '--green', on: '#0d0d0f', bench: '60/40 Aktien und Anleihen', short: '60/40', rules: {
    '1.0': { rule: 'Sieben ETFs mit festen Quoten. Fällt einer unter seinen Schnitt der letzten zehn Monate, geht sein Anteil in Cash.', paper: { id: 'faber', label: 'Faber (2007)' } },
    '2.1': { rule: `Die Basis sind 60 % US-Aktien und 40 % Staatsanleihen. ${STACK}`, paper: TREND } } },
  { id: 'equity', name: 'Equity Alpha', job: 'Mehr als der Aktienmarkt', shape: 'becher', color: '--amber', on: '#0d0d0f', bench: 'Weltaktien', short: 'Weltaktien', rules: {
    '1.0': { rule: 'Dieses Glas ist noch leer. Die stärksten Branchen und Länder auszuwählen, brachte im Test nichts gegenüber Weltaktien. Für einzelne Aktien fehlen uns Daten, in denen auch Pleitefirmen stecken. Ohne die wäre jeder Backtest geschönt.', paper: { id: 'umbau', label: 'So lief der Test' } },
    '2.1': { rule: `Die Basis sind Weltaktien. ${STACK} Einzelne Aktien wählt er noch nicht aus.`, paper: TREND } } },
  { id: 'digital', name: 'Digital Assets', job: 'Krypto mit Bremse', shape: 'rohr', color: '--pink', on: '#0d0d0f', bench: 'Bitcoin kaufen und halten', short: 'Bitcoin', rules: {
    '1.0': { rule: 'Bitcoin und Ether im Verhältnis 75 zu 25, aber nur bei positivem Trend über 28 Tage. Je wilder der Markt, desto kleiner die Position.', paper: { id: 'volmanaged', label: 'Moreira, Muir (2017)' } } } },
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
  { name: 'Unser Core 2.1', unit: 'Risiko', layers: [['Trend', 30], ['Markt', 70]], text: 'Übernommen haben wir die Trennung: erst den Markt halten, dann eine zweite Renditequelle obendrauf, teils mit Kredit bezahlt.', link: { label: 'Alle fünfzehn Versuche ansehen', url: '#umbau' } },
]
