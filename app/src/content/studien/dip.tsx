import d from '../../data/studien/dip.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const b = d.bild, k = d.kennzahlen, e = b.beispiel, L = Object.values(b.laender).sort((x, y) => x.median - y.median), R = ['1 Wo.', '2 Wo.', '3 Wo.', '1 Mon.', '3 Mon.', '6 Mon.', '1 Jahr']
const ton = (v: number) => `color-mix(in srgb, var(--pink) ${Math.round(Math.min(1, Math.max(0, -v) / 0.18) * 85)}%, var(--wash))`
export const artikel: Artikel = {
  idee: '„Ich kaufe, wenn es 10 % gefallen ist.“ Klingt schlau. AQR hat 196 Versionen davon am US-Markt getestet und sagt: Halten war besser. Wir prüfen dieselben 196 Versionen in 17 Ländern, die dort nicht vorkommen.',
  titel: 'Cao, Chong, Villalon, AQR (2025): Hold the Dip', url: 'https://www.aqr.com/-/media/AQR/Documents/Alternative-Thinking/AQR-Alternative-Thinking---Hold-the-Dip.pdf?sc_lang=en',
  gegen: { label: 'Kein starkes gefunden. Estrada (2026) kommt unabhängig zum gleichen Schluss', url: 'https://blog.iese.edu/jestrada/files/2026/06/BTD-USA.pdf' },
  antwort: `Ja. In ${k.laender_unter_null} von ${k.laender} Ländern war die typische Warte-Regel pro Risiko schlechter als einfaches Halten. Auf den Rücksetzer zu warten hat sich also nicht gelohnt.`,
  haken: 'Die Regel ist fast nicht zu verfehlen, und das gehört dazugesagt. Wir haben sie auf erfundenen Märkten ohne jedes Muster laufen lassen. Auch dort verlor das Warten in 83 bis 93 % der Fälle, je nach Annahme, einfach weil das Geld länger herumliegt. Der Test sagt also nicht, dass Rücksetzer schlechte Einstiege sind. Er sagt, dass Warten Zeit im Markt kostet.',
  folge: 'Auf der Aktienseite heißt keine Zone „Kaufzone“. Wir zeigen, wie weit ein Kurs schwanken kann, und nicht, wo man einsteigen soll.', mehr: { label: 'Zu den Zielzonen', url: '#aktien' },
  kriterien: d.kriterien, zeigt: (x) => `${x.wert} Länder, nötig ${x.grenze}`, hinweise: d.hinweise,
  Bild: () => (
    <div className="bild">
      <h3>Beispiel S&amp;P 500 seit 1994</h3>
      <p>Kaufen nach 10 % Minus in einem Monat, ein Jahr halten, dann wieder warten. Aus 1 Dollar wurden:</p>
      <Zahlen liste={[['mit Warten', `${num(e.warten, 1)} $`], ['einfach gehalten', `${num(e.halten, 1)} $`], ['Zeit im Markt beim Warten', pct(e.zeit_im_markt, 0)]]} />
      <h3>Warten gegen Halten in 17 Ländern</h3>
      <Balken von={-0.13} bis={0.02} reihen={L.map((x) => ({ name: x.name, wert: x.median, farbe: x.median < 0 ? 'var(--pink)' : GRAU }))} zeig={(x) => num(x, 3)} />
      <p className="note">Unterschied in der Sharpe Ratio, also Rendite pro Risiko. Jeweils die mittlere von 196 Versionen.</p>
      <h3>Wie tief, wie schnell?</h3>
      <div className="hitze" role="table" aria-label="Mittlerer Unterschied je Tiefe und Zeitraum">
        <div className="kopf" role="row"><span role="columnheader">Minus</span>{R.map((r) => <span key={r} role="columnheader">{r}</span>)}</div>
        {b.gitter.werte.map((z, i) => <div key={i} role="row"><span role="rowheader">{pct(b.gitter.tiefe[i], 0)}</span>{z.map((v, n) => <span key={n} role="cell" style={{ background: ton(v) }}>{num(v, 2)}</span>)}</div>)}
      </div>
      <p className="note">Keine einzige Kombination aus Tiefe und Tempo lag im Schnitt der Länder und Haltedauern vor dem Halten. Nur wer danach fünf Jahre hielt, lag hauchdünn vorne.</p>
    </div>
  ),
}
