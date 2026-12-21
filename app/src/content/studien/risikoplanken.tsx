import d from '../../data/studien/risikoplanken.json'
import { monthYear, num, pct } from '../../lib/fmt'
import { Balken, GRAU, Zahlen } from '../../parts/Bilder'
import { Wege } from '../../parts/Wege'
import type { Artikel } from '../blog'

const k = d.kennzahlen, g = k.gk, q = k.gegenprobe, b = d.bild, f = d.familie
const p0 = (x: number) => (x === 1 ? '100\u00a0%' : x > 0 && x < 0.005 ? pct(x, 1) : pct(x, 0))
const RISIKO = 'var(--ink)'

function Bild() {
  return (
    <div className="bild">
      <h3>Seltener tief gekürzt, aber das Vermögen ist weg</h3>
      <Zahlen liste={[['Geld reicht', p0(k.reicht)], ['Mehr als 25 % gekürzt', p0(k.kuerzung25)], ['Vermögen nach 40 Jahren erhalten', p0(k.erhalten)]]} />
      <p className="note">{num(k.starts, 0)} Startmonate von {monthYear(`${k.erster_start}-01`)} bis {monthYear(`${k.letzter_start}-01`)}, je 40 Jahre, {k.mix[0]} % Aktien und {k.mix[1]} % Staatsanleihen, ohne Kosten. Start mit {pct(k.satz, 1)}, dem Satz mit 80 % Erfolgswahrscheinlichkeit.</p>
      <h3>Gegen die Regeln von Guyton und Klinger</h3>
      <Balken zeig={p0} reihen={[{ name: 'Mehr als 25 % gekürzt, Guyton und Klinger', wert: g.kuerzung25, farbe: GRAU }, { name: 'Mehr als 25 % gekürzt, nach Risiko', wert: k.kuerzung25, farbe: RISIKO }, { name: 'Tiefstes Einkommen im mittleren Start, Guyton und Klinger', wert: g.tief_median, farbe: GRAU }, { name: 'Tiefstes Einkommen im mittleren Start, nach Risiko', wert: k.tief_median, farbe: RISIKO }, { name: 'Vermögen erhalten, Guyton und Klinger', wert: g.erhalten, farbe: GRAU }, { name: 'Vermögen erhalten, nach Risiko', wert: k.erhalten, farbe: RISIKO }]} />
      <p className="note">Guyton und Klinger starten mit {pct(g.satz, 1)}, die Leitplanken nach Risiko mit {pct(k.satz, 1)}. Tiefstes Einkommen: in Kaufkraft im Vergleich zum ersten Jahr.</p>
      <h3>Vier Ruhestände</h3>
      <Wege pfade={b.pfade} />
      <p className="note">Einkommen in Kaufkraft je Jahr, Start jeweils im Januar, 100 % ist das erste Jahr. Gegen Ende steigt es oft stark, weil die Methode das Vermögen aufbraucht. In den letzten Jahren fällt es dann wieder, auch weil unsere Regel höchstens 20 % des Depots auszahlt.</p>
      <h3>Und Familie Berger?</h3>
      <div className="memotabelle kandidaten" role="table" aria-label="Die sechs Mixe der Fallstudie mit Leitplanken nach Risiko">
        <div role="row" className="kopf"><span role="columnheader">Mix</span><span role="columnheader">Einkommen</span><span role="columnheader">Krise</span><span role="columnheader">Erhalten</span></div>
        {f.kandidaten.map((x) => <div role="row" key={x.name}><span role="cell"><b>{x.name}</b></span><span role="cell">{p0(x.tief)}</span><span role="cell">{num(x.krisentief, 0)}</span><span role="cell">{p0(x.erhalten)}</span></div>)}
      </div>
      <p className="note">Mit {pct(f.satz, 1)} Anfang, {pct(f.kosten, 1)} Kosten und {f.jahre} Jahren. Das Geld reichte bei allen Mixen in jedem Start. Einkommen: tiefstes Jahreseinkommen in Kaufkraft. Krise: tiefster Depotauszug in den ersten fünf Jahren einer Krise. Erhalten: Kaufkraft nach {f.jahre} Jahren mindestens wie am Start.</p>
    </div>
  )
}

const TEXTE = ['Das Geld reicht 40 Jahre in mindestens 99 % der Starts', 'Das Einkommen fällt in höchstens 10 % der Starts um mehr als 25 %', 'Seltener tief gekürzt als mit Guyton und Klinger']
export const artikel: Artikel = {
  idee: 'Die Leitplanken von Guyton und Klinger schauen nur auf den Entnahmesatz. Fitzpatrick und Tharp fragen stattdessen: Wie wahrscheinlich reicht das Geld bis zum Schluss? Man startet mit einer Entnahme, die in 80 % der Fälle reicht. Steigt die Wahrscheinlichkeit auf 100 %, darf man mehr entnehmen. Fällt sie auf 25 %, kürzt man so weit, dass sie wieder 45 % beträgt. In ihren Beispielen kürzt das viel weniger als Guyton und Klinger. Wir prüfen es an denselben Startmonaten wie in Nr. 32.',
  titel: 'Fitzpatrick, Tharp (Kitces): Guyton-Klinger-Leitplanken gegen Leitplanken nach Risiko', url: 'https://www.kitces.com/blog/guyton-klinger-guardrails-retirement-income-rules-risk-based/',
  gegen: { label: 'Guyton, Klinger (2006), bei uns Nr. 32', url: '#leitplanken' },
  antwort: `Teils. Das Geld reichte in ${p0(k.reicht)} der Starts, und tiefe Kürzungen waren seltener: In ${p0(k.kuerzung25)} der Starts fiel das Einkommen irgendwann um mehr als 25 %, bei Guyton und Klinger in ${p0(g.kuerzung25)}. Unter 10 % kommt es aber nicht, auch nicht ohne die letzten drei Jahre (${p0(k.kuerzung25_ohne_ende)}).`,
  haken: `Die Methode gibt das Vermögen aus. Weil sie bei 100 % Erfolgswahrscheinlichkeit erhöht, steigt die Entnahme gegen Ende stark. Nach 40 Jahren war nur in ${p0(k.erhalten)} der Starts noch die Kaufkraft vom Start da, bei Guyton und Klinger in ${p0(g.erhalten)}. Und alles hängt an den Annahmen: Mit einem Prozentpunkt weniger Rendite im Modell startet sie bei ${pct(q.satz, 1)} statt ${pct(k.satz, 1)} und kürzt nur noch in ${p0(q.kuerzung25)} der Starts tief.`,
  folge: `Für Familie Berger passt die Methode noch schlechter. Das Geld reicht zwar immer, aber das Vermögen bleibt kaum erhalten, im besten Fall in ${p0(Math.max(...f.kandidaten.map((x) => x.erhalten)))} der Starts. Die Schmerzgrenze hält weiter keiner, und das Einkommen fiel bei jedem Mix unter ${pct(f.boden, 0)}. ${f.antwort ? `Alles schafft: ${f.welche.join(', ')}.` : 'Alle drei Ziele schafft kein Mix.'} Eine Regel, die darauf zielt, das Geld bis zum Schluss auszugeben, ist für ein Vermögen über Generationen die falsche.`,
  mehr: { label: 'Zur Fallstudie Familie Berger', url: '#fallstudie' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 0.99 || x.grenze === 0.1 ? p0(x.wert) : `${p0(x.wert)} statt ${p0(x.grenze ?? 0)}`),
  hinweise: [
    'Wie der Artikel die Wahrscheinlichkeit rechnet, steht dort nicht. Wir nehmen 10.000 erfundene Verläufe mit Mittel und Schwankung aus der ganzen Geschichte seit 1926. Das weiß zu viel, denn ein Planer im Jahr 1930 kannte die Jahrzehnte danach nicht.',
    `Gegenprobe mit einem Prozentpunkt weniger Rendite: Start ${pct(q.satz, 1)}, tief gekürzt in ${p0(q.kuerzung25)} der Starts, tiefstes Einkommen ${p0(q.tief_min)}. Das Urteil zählt nur die Hauptrechnung.`,
    `Geprüft wird einmal im Jahr. Im Schnitt wurde in 40 Jahren ${num(k.kuerzungen, 1)} Mal gekürzt und ${num(k.erhoehungen, 1)} Mal erhöht. Der schlimmste Start war ${monthYear(`${k.tief_min_start}-01`)} mit ${p0(k.tief_min)} des ersten Einkommens.`,
    `Ein Fehler in unserer Regel: Sie zahlt höchstens 20 % des Depots aus. Kurz vor Schluss wäre mehr tragbar, deshalb kürzt sie dort künstlich. Ohne die letzten drei Jahre fiel das Einkommen in ${p0(k.kuerzung25_ohne_ende)} der Starts um mehr als 25 %.`,
    'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet. Startsatz und Urteil sind gleich. Weil er den Rand genauer rechnet, kürzt er öfter tief (46,4 % der Starts) und tiefer (bis 26,9 %). Ohne die letzten drei Jahre stimmen beide fast überein: 30,6 % und 30,7 %.',
  ], Bild,
}
