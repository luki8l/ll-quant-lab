import d from '../../data/studien/ausdauer.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, Glaeser, GRAU, Stufen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const b = d.bild, k = d.kennzahlen, l = b.laeufe, z = k.fairer_zufall, f = b.fuenftel, vz = (x: number) => `${x > 0 ? '+' : ''}${pct(x, 0)}`, weg = b.verschwunden.reduce((s, v) => s + v.ohne_zahlen, 0) / b.verschwunden.length
export const artikel: Artikel = {
  idee: 'Eine Firma ist fünf Jahre lang schnell gewachsen. Also wächst sie auch weiter schnell, oder? Die Autoren haben an US-Firmen von 1951 bis 1997 nachgezählt, wie viele Jahr für Jahr schneller wachsen als die mittlere Firma. Beim operativen Gewinn waren es kaum mehr, als wenn man Münzen wirft.',
  titel: 'Chan, Karceski, Lakonishok (2003): The Level and Persistence of Growth Rates', url: 'https://www.lsvasset.com/pdf/research-papers/Level+Persistence_of_Growth_Rates_FINAL.pdf',
  gegen: { label: 'Mauboussin, Callahan (2021): Branchen mit viel geistigem Kapital wachsen schneller', url: 'https://eatonvance.com/content/dam/im/assets/publication/thought-leadership/consilient-observer/article_theimpactofintangiblesonbaserates.pdf' },
  antwort: `Ja, das gilt noch immer. Nur ${pct(l.op[4])} der Firmen steigerten ihren operativen Gewinn fünf Jahre in Folge schneller als die mittlere Firma. Mit Münzwürfen wären es ${pct(l.zufall[4])}. Und wie schnell der Umsatz in fünf Jahren wuchs, sagt fast nichts über die nächsten fünf. Der Gleichlauf liegt bei ${num(b.fenster[0].korrelation)} und ${num(b.fenster[1].korrelation)}, ein perfekter wäre 1.`,
  haken: `„Kaum“ heißt nicht „gar nicht“. Verlustjahre zählen bei uns immer als nicht geschafft, deshalb wäre der faire Zufall sogar nur ${pct(z.op)}. Ein Teil der Firmen ist also wirklich ausdauernd. Nimmt man nur Firmen, die durchgehend Gewinn machen, bleibt davon fast nichts: ${pct(k.fuenferlauf_op_nur_dauerhaft_profitabel)} gegen ${pct(z.op_nur_dauerhaft_profitabel)}. Beim Umsatz schaffen ${pct(l.umsatz[4], 0)} den Fünferlauf, fair wären ${pct(z.umsatz)}. Und etwa ${pct(weg, 0)} der Firmen hatten fünf Jahre später gar keine Zahlen mehr.`,
  folge: 'Die Zehn-Jahres-Zone gibt der Vergangenheit deshalb nur wenig Gewicht. Wer heute rasant wächst, startet dort mit einem kleinen Bonus, mehr nicht.', mehr: { label: 'Zu den Aktien', url: '#aktien' },
  kriterien: d.kriterien, zeigt: (x) => (x.grenze! > 0.1 ? `${num(x.wert)}, Grenze ${num(x.grenze!)}` : `${pct(x.wert)}, Grenze ${pct(x.grenze!)}`), hinweise: [...d.hinweise, `Im Paper schafften ${pct(k.paper_fuenferlauf.op)} den Fünferlauf beim operativen Gewinn und ${pct(k.paper_fuenferlauf.umsatz)} beim Umsatz. Unsere Daten beginnen erst 2009, der alte Zeitraum lässt sich damit nicht nachrechnen.`],
  Bild: () => (
    <div className="bild">
      <h3>Wer ist nach so vielen Jahren noch übrig?</h3>
      <Stufen name="Jahre in Folge schneller als die Mitte" stufen={l.jahre} start={2} farbe={GELB} zeig={(j) => String(j)} kind={(j) => <Glaeser liste={[{ name: 'Umsatz', stand: l.umsatz[j - 1] * 2, wert: pct(l.umsatz[j - 1]), farbe: BLAU }, { name: 'operativer Gewinn', stand: l.op[j - 1] * 2, wert: pct(l.op[j - 1]), farbe: GELB }, { name: 'Münzwurf', stand: l.zufall[j - 1] * 2, wert: pct(l.zufall[j - 1]), farbe: GRAU }]} />} />
      <p className="note">Ein volles Glas steht für die Hälfte aller Firmen. So viele schaffen beim Münzwurf das erste Jahr.</p>
      <h3>Die Schnellsten von gestern, fünf Jahre später</h3>
      <Balken von={0} bis={0.2} reihen={[...f].reverse().map((g) => ({ name: ['Langsamstes Fünftel', 'Zweites', 'Mitte', 'Viertes', 'Schnellstes Fünftel'][g.gruppe - 1], wert: g.danach, farbe: g.gruppe === 5 ? GELB : BLAU, notiz: `davor ${vz(g.davor)} pro Jahr` }))} />
      <p className="note">Umsatzwachstum pro Jahr, mittlere Firma jeder Gruppe. Vorher lagen zwischen den Rändern {num((f[4].davor - f[0].davor) * 100, 0)} Punkte, danach nur noch {num((f[4].danach - f[0].danach) * 100, 1)}.</p>
    </div>
  ),
}
