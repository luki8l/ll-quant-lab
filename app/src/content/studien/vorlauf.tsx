import d from '../../data/studien/vorlauf.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const b = d.bild, f = (w: string) => b.balken.find((x) => x.fenster === w && x.ausfuehrung === 'a')!, t = f('test'), n = f('nachbau'), NAMEN: Record<string, string> = { nachbau: '2002 bis März 2023', neben: 'seit März 2023', test: 'seit April 2025' }
export const artikel: Artikel = {
  idee: 'Viele große Fonds halten 60 % Aktien und 40 % Anleihen. Sind Aktien gestiegen, müssen sie verkaufen, oft am Monatsende. Das kann man vorher ausrechnen. Wer schneller ist, verdient am Umschichten der anderen, sagt das Paper.',
  titel: 'Harvey, Mazzoleni, Melone (2025): The Unintended Consequences of Rebalancing', url: 'https://www.nber.org/papers/w33554',
  gegen: { label: 'Keines gefunden. Das Paper selbst nennt den stärksten Einwand: Vor 1997 gab es den Effekt nicht.' },
  antwort: `Teils. Vor Kosten bleibt seit April 2025 ein kleines Plus von ${pct(t.rendite_vor)} pro Jahr, das auch Zufall sein kann. Nach unseren Handelskosten (0,1 % je Seite) wird daraus ein Minus von ${pct(-t.rendite_nach)}.`,
  haken: `Die Strategie handelt fast jeden Tag. Schon bei ${num(b.grenzkosten, 1)} Basispunkten je Trade, also ${num(b.grenzkosten / 100, 3)} %, ist seit 2023 der ganze Gewinn weg. Auch von 2002 bis 2023 blieb bei unseren Kosten nichts übrig. Das Paper rechnet mit Futures, die viel billiger zu handeln sind, und behält auch danach etwas übrig. Dazu kommt: Knapp ein Viertel des Gewinns bis 2023 stammt aus einem einzigen Monat, dem März 2020.`,
  folge: 'Als Strategie nichts für uns. Nützlich ist die andere Seite: Auch unsere Fonds handeln am Monatsende. Für 2028 lohnt ein Test mit einem anderen Handelstag.',
  kriterien: d.kriterien, zeigt: (x) => (x.grenze ? `${num(x.wert)}, nötig ${num(x.grenze, 1)}` : pct(x.wert)), hinweise: d.hinweise,
  Bild: () => (
    <div className="bild">
      <h3>Rendite pro Jahr</h3>
      <Balken reihen={['nachbau', 'neben', 'test'].flatMap((w) => [{ name: `Vor Kosten, ${NAMEN[w]}`, wert: f(w).rendite_vor, farbe: BLAU }, { name: `Nach Kosten, ${NAMEN[w]}`, wert: f(w).rendite_nach, farbe: ROSA }])} />
      <h3>Papier gegen Wirklichkeit</h3>
      <Kurve k={b.kurve} linien={[['vor_kosten', 'Vor Kosten', BLAU], ['nach_kosten', 'Nach 10 Basispunkten', GRAU]]} label="Strategie vor und nach Kosten seit 2002" ab={['2025-04', 'seit dem Paper']} />
      <Zahlen liste={[['Sharpe Ratio im Nachbau', num(n.sharpe_vor_tag)], ['im Paper', num(d.kennzahlen.nachbau.paper.sharpe)], ['seit April 2025', num(t.sharpe_vor_tag)]]} />
      <p className="note">Der Nachbau kommt dem Paper nahe, erreicht es aber nicht ganz. Sharpe Ratio heißt Rendite pro Risiko. Diese drei sind aus Tagesrenditen gerechnet wie im Paper, unser Urteil nutzt wie immer Monatsrenditen.</p>
    </div>
  ),
}
