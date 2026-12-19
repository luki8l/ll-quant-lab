import type { SlotId } from '../lib/data'
import type { Shape } from '../lib/glass'

export interface FundText { id: SlotId; name: string; job: string; shape: Shape; color: string; on: string; bench?: string; rule: string; paper?: { id: string; label: string } }
export const FUNDS: FundText[] = [
  { id: 'preserve', name: 'Preserve', job: 'Vermögen erhalten', shape: 'kolben', color: '--blue', on: '#ffffff', bench: '25/75 Aktien und Anleihen', rule: 'Sechs ETFs. Jeder bleibt nur im Fonds, solange er über zwölf Monate mehr brachte als Cash. Ruhige Anlagen bekommen mehr Gewicht, der Rest liegt in Cash.', paper: { id: 'tsmom', label: 'Moskowitz, Ooi, Pedersen (2012)' } },
  { id: 'core', name: 'Core', job: 'Langfristig wachsen', shape: 'rund', color: '--green', on: '#0d0d0f', bench: '60/40 Aktien und Anleihen', rule: 'Sieben ETFs mit festen Quoten. Fällt einer unter seinen Schnitt der letzten zehn Monate, geht sein Anteil in Cash.', paper: { id: 'faber', label: 'Faber (2007)' } },
  { id: 'equity', name: 'Equity Alpha', job: 'Aktien auswählen', shape: 'becher', color: '--amber', on: '#0d0d0f', rule: 'Dieses Glas ist noch leer. Ohne Pleitefirmen in den Daten und ohne das Datum, an dem Bilanzen wirklich erschienen sind, wäre jeder Backtest geschönt. Bis das steht, bewerten wir Aktien einzeln.' },
  { id: 'digital', name: 'Digital Assets', job: 'Krypto mit Bremse', shape: 'rohr', color: '--pink', on: '#0d0d0f', bench: 'Bitcoin kaufen und halten', rule: 'Bitcoin und Ether im Verhältnis 75 zu 25, aber nur bei positivem Trend über 28 Tage. Je wilder der Markt, desto kleiner die Position.', paper: { id: 'volmanaged', label: 'Moreira, Muir (2017)' } },
]
export const EVENTS = [
  { week: '2008-11-21', short: '2008', name: 'Finanzkrise' },
  { week: '2018-12-14', short: '2018', name: 'Krypto-Winter' },
  { week: '2020-03-20', short: '2020', name: 'Corona-Crash' },
  { week: '2022-10-21', short: '2022', name: 'Zinsschock' },
]
