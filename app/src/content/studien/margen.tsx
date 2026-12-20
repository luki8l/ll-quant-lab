import d from '../../data/studien/margen.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, Glaeser, GRAU, Stufen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const b = d.bild, k = d.kennzahlen, g = b.gruppen, gr = b.gross_klein, VOLL = 0.25
const NAMEN = ['schwach', 'zweite', 'Mitte', 'vierte', 'beste']
export const artikel: Artikel = {
  idee: 'Hohe Gewinne locken Konkurrenten an, und die drücken die Preise. So steht es im Lehrbuch. Fama und French haben es gemessen: Pro Jahr verschwinden rund 38 % des Abstands zum Normalwert. Nach fünf Jahren wäre fast alles weg. Das Base Rate Book findet bei großen Firmen viel zähere Margen. Also haben wir selbst nachgezählt.',
  titel: 'Fama, French (2000): Forecasting Profitability and Earnings, nur Zusammenfassung gelesen', url: 'https://ideas.repec.org/a/ucp/jnlbus/v73y2000i2p161-75.html',
  gegen: { label: 'Mauboussin, Callahan, Majd (2016): The Base Rate Book', url: 'https://josephnoko.com/wp-content/uploads/2024/04/The-Base-Rate-Book-Michael-Mauboussin.pdf' },
  antwort: `Nein, so schnell geht es nicht. Das beste Fünftel der US-Firmen hatte nach fünf Jahren noch ${pct(k.rest5, 0)} seines Vorsprungs bei der Gewinnmarge. Bei Firmen ab 10 Mrd. Dollar Umsatz war im Schnitt gar nichts weg.`,
  haken: `Fama und French messen den Gewinn am Vermögen, wir am Umsatz. „Kippt“ gilt also für Margen und widerlegt nicht ihr Paper. Und oben bleibt die Gruppe, nicht jede Firma: ${pct(k.raus_aus_oberster, 0)} der Besten waren nach fünf Jahren nicht mehr im besten Fünftel. Weitere ${pct(k.ohne_zahlen_nach5.oberste_gruppe, 0)} hatten gar keine Zahlen mehr, etwa weil sie gekauft wurden.`,
  folge: 'Für die Bewertung heißt das: Großen Firmen mit hoher Marge darf man im Schnitt länger etwas zutrauen. Sicher ist es bei keiner einzelnen. Unsere Zehn-Jahres-Zone lässt bei Großen die Marge deshalb langsamer zum Üblichen zurücklaufen als bei Kleinen.', mehr: { label: 'Zu den Aktien', url: '#aktien' },
  kriterien: d.kriterien, zeigt: (x) => `${pct(x.wert)}, Grenze ${pct(x.grenze!, 0)}`, hinweise: [...d.hinweise, `Gleichlauf der Margen-Ränge nach einem, drei und fünf Jahren: ${[1, 3, 5].map((h) => num(k.rangkorrelation[String(h) as '1'])).join(', ').replace(/, ([^,]*)$/, ' und $1')}. Im Base Rate Book sind es bei den größten Firmen der Welt ${k.literatur.base_rate_book_korrelation.map((x) => num(x)).join(', ').replace(/, ([^,]*)$/, ' und $1')}.`],
  Bild: () => (
    <div className="bild">
      <h3>Fünf Gruppen, fünf Jahre</h3>
      <Stufen name="Jahre später" stufen={g.jahre} start={0} farbe={GELB} zeig={(j) => String(j)} kind={(j) => <Glaeser liste={NAMEN.map((name, i) => { const m = g.reihen[String(i + 1) as '1'][j]; return { name, stand: Math.max(0, m) / VOLL, wert: pct(m, 0), farbe: i === 4 ? GELB : BLAU } })} />} />
      <p className="note">Alle Firmen, nach Marge in fünf gleich große Gruppen geteilt, einmal im Startjahr. Gezeigt ist die mittlere operative Marge: So viel bleibt vom Umsatz, bevor Zinsen und Steuern abgehen. Ein volles Glas sind {pct(VOLL, 0)}. Schwache Margen erholen sich schnell, hohe halten sich.</p>
      <h3>So viel vom Vorsprung ist nach fünf Jahren übrig</h3>
      <Balken bis={1.1} zeig={(x) => pct(x, 0)} reihen={[{ name: 'Ab 10 Mrd. Dollar Umsatz', wert: gr.ab_10_mrd.rest['5'].mittel, farbe: GELB }, { name: 'Alle Firmen', wert: k.rest5, farbe: BLAU }, { name: 'Unter 10 Mrd. Dollar', wert: gr.unter_10_mrd.rest['5'].mittel, farbe: BLAU }, { name: 'Wenn jedes Jahr 38 % verschwinden', wert: k.literatur.fama_french_rest5, farbe: GRAU }]} />
      <p className="note">Schnitt der Startjahre 2010, 2015 und 2020. Einzeln waren es {Object.values(k.rest5_je_start).map((x) => pct(x, 0)).join(', ').replace(/, ([^,]*)$/, ' und $1')}.</p>
    </div>
  ),
}
