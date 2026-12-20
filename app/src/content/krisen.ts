import type { Anlage, Krise } from '../lib/krisen'

export const NAMEN: Record<Anlage, [string, string]> = { aktien: ['US-Aktien', 'Aktien'], staat: ['US-Staatsanleihen', 'Staat'], gold: ['Gold', 'Gold'], rohstoffe: ['Rohstoffe', 'Rohst.'], cash: ['Cash', 'Cash'] }
export const MIXE: [string, number[]][] = [['Nur Aktien', [100, 0, 0, 0, 0]], ['60/40', [60, 40, 0, 0, 0]], ['Vier Viertel', [25, 25, 25, 0, 25]]]

/** Knopf, ein Satz zur Krise und was unterwegs passiert. */
export const TEXTE: Record<Krise, { name: string; jahr: string; satz: string; passiert: Record<string, string> }> = {
  '1929': { name: 'Große Depression', jahr: '1929', satz: 'Ein Börsencrash, dann fallen die Banken. Die Preise sinken, Geld auf dem Konto wird mehr wert.', passiert: { '1929-10': 'Die Börse in New York bricht ein.', '1930-12': 'Die Bank of United States geht pleite.', '1931-09': 'Großbritannien gibt den Goldstandard auf.', '1932-07': 'Der Dow Jones steht 89\u00a0% unter seinem Hoch.', '1933-03': 'Roosevelt schließt für einige Tage alle Banken.', '1934-02': 'Gold kostet jetzt amtlich 35 statt 20,67 Dollar.', '1937-05': 'Die nächste Rezession beginnt.' } },
  '1973': { name: 'Ölkrise', jahr: '1973', satz: 'Öl wird knapp, die Preise laufen davon. Nach zehn Jahren hat sich das Leben in den USA mehr als verdoppelt.', passiert: { '1973-10': 'Öl-Embargo gegen die USA.', '1974-08': 'Präsident Nixon tritt zurück.', '1974-12': 'Die Preise steigen um mehr als 12\u00a0% im Jahr.', '1979-10': 'Die Notenbank bremst mit sehr hohen Zinsen.', '1980-01': 'Gold erreicht 850 Dollar.', '1982-08': 'Die Aktien drehen nach oben.' } },
  '1987': { name: 'Schwarzer Montag', jahr: '1987', satz: 'Der schlimmste Börsentag der Geschichte. Die Wirtschaft läuft danach einfach weiter.', passiert: { '1987-10': 'Der Dow Jones fällt an einem Tag um 22,6\u00a0%.', '1990-08': 'Irak überfällt Kuwait.', '1994-02': 'Die Notenbank erhöht überraschend die Zinsen.' } },
  '2000': { name: 'Dotcom', jahr: '2000', satz: 'Die Internetblase platzt. Kaum ist das verdaut, kommt die Finanzkrise.', passiert: { '2001-09': 'Anschläge vom 11. September.', '2001-12': 'Enron meldet Insolvenz an.', '2002-07': 'WorldCom geht pleite.', '2008-09': 'Lehman Brothers geht pleite.' } },
  '2008': { name: 'Finanzkrise', jahr: '2008', satz: 'Faule Immobilienkredite reißen Banken um. Aktien und Rohstoffe fallen, Staatsanleihen steigen.', passiert: { '2008-03': 'Die Bank Bear Stearns wird notverkauft.', '2008-09': 'Lehman Brothers geht pleite.', '2009-03': 'Die Aktien drehen nach oben.', '2011-08': 'Die USA verlieren bei S&P die Bestnote.' } },
  '2020': { name: 'Corona', jahr: '2020', satz: 'Ein sehr schneller Absturz und eine sehr schnelle Erholung.', passiert: { '2020-03': 'Lockdowns. Die Notenbank senkt den Zins auf fast null.', '2020-11': 'Der erste Impfstoff wirkt.', '2022-02': 'Russland überfällt die Ukraine.', '2022-06': 'Die Preise steigen um 9,1\u00a0% im Jahr.' } },
  '2022': { name: 'Zinsschock', jahr: '2022', satz: 'Die Zinsen steigen so schnell, dass Aktien und Anleihen gleichzeitig fallen.', passiert: { '2022-02': 'Russland überfällt die Ukraine.', '2022-03': 'Die Notenbank beginnt, die Zinsen zu erhöhen.', '2022-06': 'Die Preise steigen um 9,1\u00a0% im Jahr.', '2023-03': 'Die Silicon Valley Bank bricht zusammen.', '2025-04': 'Neue US-Zölle schicken die Börsen nach unten.' } },
}

export const QUELLEN: [string, string][] = [
  ['Aktien und Zinsen: Robert Shiller', 'https://github.com/datasets/s-and-p-500'], ['Gold: gold-prices', 'https://github.com/datasets/gold-prices'],
  ['Rohstoffe: Weltbank', 'https://www.worldbank.org/commodities'], ['Cash: Federal Reserve', 'https://www.federalreserve.gov/releases/h15/data/Monthly/H15_TB_M3.txt'], ['Preise: US-Statistikamt', 'https://www.bls.gov/cpi/']]
