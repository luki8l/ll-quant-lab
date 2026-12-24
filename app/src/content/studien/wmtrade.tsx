import d from '../../data/studien/wmtrade.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GRAU, ROSA, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, v = k.verlierer, b = k.beide, wm26 = d.bild.verlierer.filter((x) => x.tag >= '2026' && !['United States', 'Canada'].includes(x.land)).sort((x, y) => x.wert - y.wert), w26 = k.turniere.find((x) => x.jahr === 2026)!
const p2 = (x: number) => pct(x, 2), s2 = (x: number) => num(x, 2)
const LAND: Record<string, string> = { Brazil: 'Brasilien', Mexico: 'Mexiko', Japan: 'Japan', Germany: 'Deutschland', Netherlands: 'Niederlande', Sweden: 'Schweden', Austria: 'Österreich', Australia: 'Australien', 'South Africa': 'Südafrika', Portugal: 'Portugal', Belgium: 'Belgien', Norway: 'Norwegen', Switzerland: 'Schweiz', France: 'Frankreich', England: 'England', Argentina: 'Argentinien', Spain: 'Spanien', Canada: 'Kanada', Morocco: 'Marokko', Paraguay: 'Paraguay', Egypt: 'Ägypten' }
const n = (x: string) => LAND[x] ?? x, KURZ: Record<string, string> = { 'FIFA World Cup': 'WM', 'UEFA Euro': 'EM', 'Copa América': 'Copa' }

function Bild() {
  return (
    <div className="bild">
      <h3>WM 2026: der Tag nach dem Aus</h3>
      <Balken zeig={p2} reihen={wm26.map((x) => ({ name: `${n(x.land)} (gegen ${n(x.gegner)})`, wert: x.wert, farbe: x.wert < 0 ? ROSA : BLAU }))} />
      <p className="note">Börse des Verlierers am nächsten Handelstag, verglichen mit den Nachbarn. Rosa ist der erhoffte Kater. {wm26.filter((x) => x.wert < 0).length} von {wm26.length} Ländern hatten ihn.</p>
      <h3>Alle großen Turniere seit 2006</h3>
      <Zahlen liste={[['Nach dem Aus im Schnitt', p2(v.mittel)], ['Tage mit Minus', pct(v.minus, 0)], ['Gegen beide wetten, nach Kosten', p2(b.mittel)]]} />
      <Balken zeig={p2} reihen={k.turniere.filter((x) => x.n >= 3).sort((x, y) => x.jahr - y.jahr).map((x) => ({ name: `${KURZ[x.turnier]} ${x.jahr} (${x.n} Länder)`, wert: x.mittel!, farbe: x.mittel! < 0 ? ROSA : GRAU }))} />
      <p className="note">Im Paper waren es 0,49 % weniger nach dem Aus bei einer WM, gemessen von 1973 bis 2004.</p>
    </div>
  )
}

const TEXTE = ['Börse des Verlierers fällt am nächsten Tag stärker als die Nachbarn, t ≤ −2', 'Gegen beide Länder wetten bringt nach Kosten Geld, t ≥ 2']
export const artikel: Artikel = {
  idee: 'Fliegt die Nationalmannschaft raus, ist das halbe Land schlecht gelaunt. Ein bekanntes Paper fand: Am nächsten Tag fällt dann auch die Börse. Der Trick für Händler: In jedem K.-o.-Spiel verliert einer. Man müsste den Sieger gar nicht kennen, sondern nur vorher gegen beide Länder wetten.',
  titel: 'Edmans, García, Norli (2007): Sports Sentiment and Stock Returns', url: 'https://leeds-faculty.colorado.edu/garcia/paper91v32.pdf',
  gegen: { label: 'Erasmus-Universität (2015): Der Effekt hängt an einzelnen Turnieren', url: 'https://thesis.eur.nl/pub/17924' },
  antwort: `Nein. Bei ${v.n} Niederlagen seit 2006 lag die Börse des Verlierers im Schnitt nur ${p2(-v.mittel)} unter den Nachbarn, das ist von Zufall nicht zu unterscheiden (t = ${s2(v.t!)}). Die Wette gegen beide Länder brachte nach Kosten ${p2(b.mittel)} je Spiel, also nichts.`,
  haken: `Bei der WM 2026 stiegen die Börsen der Verlierer sogar leicht, im Schnitt um ${p2(w26.mittel!)} gegen die Nachbarn. Das Vorzeichen stimmt über alle Turniere noch, und bei EM und Copa zusammen ist der Kater größer (${p2(k.ohne_wm.mittel)}, t = ${s2(k.ohne_wm.t!)}). Für einen Handel reicht das nicht.`,
  folge: 'Kommt nirgends rein. Es ist ein schönes Beispiel dafür, dass ein Muster aus einem Spitzenjournal nach der Veröffentlichung verschwinden kann.',
  mehr: { label: 'Was nach der Veröffentlichung übrig bleibt', url: '#verfall' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, wert: x.wert!, text: TEXTE[i] })), zeigt: (x) => `t = ${s2(x.wert)}`,
  hinweise: [
    `Gezählt sind die K.-o.-Spiele von WM, EM und Copa América, zusammen ${d.spiele.ko} Spiele ohne das Spiel um Platz drei. Für viele Verlierer, etwa Kolumbien oder Kroatien, gibt es keine freien Kurse über die ganze Zeit.`,
    `Sieger: ${p2(k.sieger.mittel)} (t = ${s2(k.sieger.t!)}). Nur Weltmeisterschaften: ${p2(k.nur_wm.mittel)}. Nach Elfmeterschießen: ${p2(k.elfmeter.mittel)}. Verlierer in der Gruppenphase: ${p2(k.gruppe_verlierer.mittel)}.`,
    `Ein zweites Paper sagte, auch der US-Markt falle während einer WM. Der S&P 500 machte seit 2010 dort: ${k.sp500_waehrend_wm.filter((x) => x.jahr >= 2010).map((x) => `${x.jahr} ${pct(x.rendite, 1)}`).join(', ')}.`,
    'Spieltage und Ergebnisse stammen aus der offenen Liste martj42/international_results. Argentinien, Chile und Peru messen wir über ihren US-ETF.',
    `Der größte Einzelfall ist Irland am 27. Juni 2016. Da fiel die Börse aber wegen des Brexit-Votums. Ohne diesen Tag sind es ${p2(k.ohne_brexit.mittel)} (t = ${s2(k.ohne_brexit.t!)}).`,
    'Ein zweiter Agent hat unabhängig nachgerechnet. Alle 120 Fälle stimmen überein.',
  ], Bild,
}
