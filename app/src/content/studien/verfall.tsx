import d from '../../data/studien/verfall.json'
import { num, pct } from '../../lib/fmt'
import { BLAU, Glaeser, Kurve, ROSA, Wolke, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild
export const artikel: Artikel = {
  idee: `Forscher haben Hunderte Regeln gefunden, mit denen man den Markt schlägt: billige Aktien, Gewinner vom Vorjahr, Firmen, die kaum neue Schulden machen. Wir nehmen ${k.signale} davon und schauen, was übrig blieb, als sie längst im Lehrbuch standen.`,
  titel: 'McLean, Pontiff (2016): Does Academic Research Destroy Stock Return Predictability?', url: 'https://econpapers.repec.org/RePEc:bla:jfinan:v:71:y:2016:i:1:p:5-32',
  gegen: { label: 'Jacobs, Müller (2020): Den Rückgang gibt es verlässlich nur in den USA', url: 'https://econpapers.repec.org/RePEc:eee:jfinec:v:135:y:2020:i:1:p:213-230' },
  antwort: `Ja. Im Schnitt sind ${pct(k.rueckgang, 0)} der Rendite weg. In der Zeit der Originalstudien brachten die Tricks ${num(k.original)} % pro Monat, seit März 2016 noch ${num(k.test)} %, und das vor Handelskosten.`,
  haken: `Schon zwischen dem Ende der Daten und der Veröffentlichung verschwinden ${pct(1 - b.glaeser[1], 0)}. Das spricht dafür, dass ein Teil nie echt war, sondern eine zu schöne Rückrechnung. Unsere Zahl mischt also beides: Schönrechnen und Abnutzung. Ganz sicher ist „mehr als die Hälfte“ nicht: Die Spanne reicht von ${pct(k.intervall[0], 0)} bis ${pct(k.intervall[1], 0)} (95-%-Intervall).`,
  folge: 'Das wird unsere Hausregel: Jede Rückrechnung wird im Kopf halbiert, auch die eigene. In einen Fonds kommt davon nichts.',
  kriterien: d.kriterien, zeigt: (x) => pct(x.wert, 0), hinweise: d.hinweise,
  Bild: () => (
    <div className="bild">
      <h3>So viel vom Trick ist übrig</h3>
      <Glaeser liste={['in der Studie', 'danach, vor der Veröffentlichung', 'nach der Veröffentlichung', 'seit 2016'].map((name, i) => ({ name, stand: b.glaeser[i] * 0.92, wert: pct(b.glaeser[i], 0), farbe: i === 3 ? ROSA : BLAU }))} />
      <h3>Jeder Punkt ist ein Trick</h3>
      <Wolke label="Rendite in der Studie gegen Rendite seit 2016 je Signal" diagonale x={[0, 2, 'damals, % pro Monat', (v) => num(v, 1)]} y={[-1, 2, 'seit 2016, % pro Monat', (v) => num(v, 1)]} punkte={b.signale.map((s) => ({ x: s.original, y: s.test, name: `${s.autor} (${s.jahr}), ${s.name}.`, farbe: s.test > s.original ? 'var(--green)' : BLAU }))} />
      <p className="note">Auf der gestrichelten Linie wäre alles beim Alten. Grün sind die wenigen, die besser wurden. Ausreißer stehen am Rand.</p>
      <Zahlen liste={[['noch positiv', pct(b.positiv, 0)], ['noch klar mehr als Zufall', pct(b.ueberlebt, 0)], ['Tricks im Test', String(k.signale)]]} />
      <h3>Alle zusammen seit 2016</h3>
      <Kurve k={b.kurve} linien={[['alle', 'Alle Tricks gemischt', BLAU]]} label="Gleich gewichtetes Mittel aller Signale seit März 2016" hoehe={180} />
      <p className="note">Daten: Chen, Zimmermann (2022), Open Source Asset Pricing, Oktober 2026, Lizenz CC BY 4.0.</p>
    </div>
  ),
}
