import live from '../../data/langfrist.json'
import d from '../../data/studien/langfrist.json'
import { num, pct } from '../../lib/fmt'
import { KURZ } from '../aktien'
import { Balken, BLAU, GELB, GRAU, ROSA } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const b = d.bild, k = d.kennzahlen, t = b.treffer, w = k.mitte_wachstum, F = Object.entries(live.firmen as Record<string, { zone: string | null; chance?: number }>), mit = F.filter(([, f]) => f.zone).sort((x, y) => y[1].chance! - x[1].chance!), reicht = mit.filter(([, f]) => f.chance! >= 0.5).length
export const artikel: Artikel = {
  idee: 'Niemand kennt den Gewinn in zehn Jahren. Man kann aber zählen, was Firmen dieser Größe früher geschafft haben. Das macht das Base Rate Book. Wir würfeln daraus 20.000 Zukünfte je Firma: Wachstum wie bei ähnlich großen Firmen, Margen, die langsam zum Üblichen zurücklaufen, und Wachstum kostet Geld. Dann zählen wir, in wie vielen Zukünften der heutige Preis reicht. Vorher musste die Methode zeigen, ob sie 2010 und 2015 gestimmt hätte.',
  titel: 'Mauboussin, Callahan, Majd (2016): The Base Rate Book', url: 'https://josephnoko.com/wp-content/uploads/2024/04/The-Base-Rate-Book-Michael-Mauboussin.pdf',
  gegen: { label: 'Nissim (2023): In einer breiteren Auswahl ab 100 Mio. Dollar Umsatz laufen Margen schneller zurück', url: 'https://business.columbia.edu/sites/default/files-efs/imce-uploads/ADP/PA%20-%20Doron%20Nissim%20-%20Nov%202023.pdf' },
  antwort: `Teils, und nur knapp. In der Spanne sollten 80 % der Firmen landen. Bei der Marge waren es ${pct(t['2010'].marge.im_band, 0)} und ${pct(t['2015'].marge.im_band, 0)}, beim Umsatz ${pct(t['2010'].umsatz.im_band, 0)} und ${pct(t['2015'].umsatz.im_band, 0)}. Beim Umsatz ist sie praktisch gleich gut wie zwei viel einfachere Methoden. Ein sicherer Vorteil ist das nicht.`,
  haken: `Beim Wachstum ist sie zu freundlich. Im Mittel sagte sie ${pct(w['2010'].vorhersage)} und ${pct(w['2015'].vorhersage)} pro Jahr voraus, geworden sind es ${pct(w['2010'].echt)} und ${pct(w['2015'].echt)}. Bei großen Firmen ist die Spanne für die Marge zu eng, dort lagen nur ${pct(b.groesse.gross['2010'].marge.im_band, 0)} und ${pct(b.groesse.gross['2015'].marge.im_band, 0)} darin. Und geprüft sind nur Firmen, die es nach zehn Jahren noch gibt. Fast vier von zehn waren da verschwunden. Ob billige Zonen auch gute Renditen bringen, können wir mit freien Daten nicht testen.`,
  folge: `Die Zehn-Jahres-Zone steht bei den Aktien, immer mit diesem Hinweis. Nimm sie als Realitätscheck, nicht als Kursziel. ${reicht ? `Bei ${reicht} von ${mit.length} Aktien reicht der Preis in mehr als der Hälfte der Zukünfte.` : `Bei keiner unserer Aktien reicht der heutige Preis in mehr als der Hälfte der Zukünfte.`} Und die Rechnung ist beim Wachstum sogar eher zu nett.`, mehr: { label: 'Zu den Zielzonen', url: '#zonen' },
  kriterien: d.kriterien, zeigt: (x) => (x.wert < 0.1 ? `${num(x.wert * 100, 3)} gegen ${num(x.grenze! * 100, 3)} Punkte, kleiner ist besser` : pct(x.wert)), hinweise: d.hinweise,
  Bild: () => (
    <div className="bild">
      <h3>So viele Firmen landeten in der Spanne</h3>
      <Balken bis={1} zeig={(x) => pct(x, 0)} reihen={(['2010', '2015'] as const).flatMap((j) => (['umsatz', 'marge'] as const).map((m) => ({ name: `${m === 'umsatz' ? 'Umsatz' : 'Marge'}, ${j} bis ${Number(j) + 10}`, wert: t[j][m].im_band, farbe: t[j][m].im_band < 0.72 ? ROSA : BLAU, notiz: `${pct(t[j][m].unten, 0)} darunter, ${pct(t[j][m].oben, 0)} darüber` })))} />
      <p className="note">Ziel waren 80 %, also je 10 % darunter und darüber. Beim Umsatz blieben viel zu viele Firmen unter der Spanne.</p>
      <h3>Vorhergesagt und wirklich gewachsen</h3>
      <Balken bis={0.1} reihen={(['2010', '2015'] as const).flatMap((j) => [{ name: `Vorhersage ab ${j}`, wert: w[j].vorhersage, farbe: GRAU }, { name: `Echt ab ${j}`, wert: w[j].echt, farbe: BLAU }])} />
      <h3>In so vielen von 100 Zukünften reicht der Preis</h3>
      <Balken bis={1} zeig={(x) => String(Math.round(x * 100))} reihen={mit.map(([n, f]) => ({ name: KURZ[n], wert: f.chance!, farbe: GELB }))} />
      <p className="note">Reichen heißt: {F.length - mit.length ? `mindestens 9,5 % Rendite pro Jahr bei Großen, 11,5 % bei Kleinen. ${F.length - mit.length} Aktien haben keine Zone, weil sie zu klein sind oder meist kein Geld verdienten.` : 'mindestens 9,5 % Rendite pro Jahr bei Großen, 11,5 % bei Kleinen.'}</p>
    </div>
  ),
}
