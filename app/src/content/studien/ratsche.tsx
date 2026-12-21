import { useEffect, useRef, useState } from 'react'
import d from '../../data/studien/ratsche.json'
import { monthYear, num, pct } from '../../lib/fmt'
import { Balken, GRAU, Wahl, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, v = k.vergleich, o = k.original, cr = k.cash_real, b = d.bild, f = d.familie
const p0 = (x: number) => (x === 1 ? '100\u00a0%' : x > 0 && x < 0.005 ? pct(x, 1) : pct(x, 0))
const RATSCHE = 'var(--ink)'
const fc = f.cash, fs = f.staat, c3 = fc.bei_3
const staatZiel1 = fs.saetze.filter((z) => z.ziel1), staatZiel2 = fs.saetze.filter((z) => z.ziel2)
const jahrPleite = k.frueheste_pleite != null ? Math.floor(k.frueheste_pleite / 12) : null

function Bild() {
  return (
    <div className="bild">
      <h3>Nie gekürzt, aber oft pleite</h3>
      <Zahlen liste={[['Geld reicht 40 Jahre', p0(k.reicht)], ['Ratsche gibt weniger aus als die klassische Regel', p0(k.weniger)], ['Klassische Regel kürzt um mehr als 25 %', p0(k.klassisch_minus25)]]} />
      <p className="note">{num(k.starts, 0)} Startmonate von {monthYear(`${k.erster_start}-01`)} bis {monthYear(`${k.letzter_start}-01`)}, je 40 Jahre, ohne Kosten. Ratsche: Start mit {pct(k.satz, 1)}, geschützt mit {pct(k.r, 1)} realem Zins, Ratsche bei {pct(k.r_stern, 1)}, sicherer Teil in Cash. Klassisch: 4,5 % vom Fünf-Jahres-Schnitt, halb Aktien, halb Staatsanleihen.</p>
      <h3>Vier Startjahre</h3>
      <Pfade />
      <h3>Der sichere Zins, mit dem das Paper rechnet</h3>
      <Balken zeig={(x) => pct(x, 1)} reihen={[{ name: 'Angenommen im Paper', wert: k.r, farbe: RATSCHE }, { name: 'Cash real, 1926 bis 2026', wert: cr.alles, farbe: GRAU }, { name: 'Cash real, 1950 bis 1989', wert: cr['1950_1989'], farbe: GRAU }, { name: 'Cash real, 1940 bis 1951', wert: cr['1940_1951'], farbe: GRAU }]} />
      <p className="note">Rendite pro Jahr nach Abzug der Preise. Der geschützte Teil ist so groß gerechnet, als brächte er {pct(k.r, 1)} über der Inflation. Bringt er weniger, schrumpft der Schutz Jahr für Jahr. In {p0(k.unter_je)} der Starts lag das Depot irgendwann unter dem geschützten Teil, im Schnitt in {p0(k.unter)} der Monate.</p>
      <h3>Anders gestartet</h3>
      <div className="memotabelle" role="table" aria-label="Die Ratsche mit anderem Start und anderem sicheren Teil">
        <div role="row" className="kopf"><span role="columnheader">Variante</span><span role="columnheader">Reicht</span><span role="columnheader">Weniger</span><span role="columnheader">Jahr 40</span></div>
        {[[`Start ${pct(k.satz, 1)}, Cash`, { reicht: k.reicht, weniger: k.weniger, ausgabe_ende: k.ausgabe_ende_ratsche }], [`Start ${pct(v.start_1_5.satz, 1)}, Cash`, v.start_1_5], [`Start ${pct(v.start_3_5.satz, 1)}, Cash`, v.start_3_5], [`Start ${pct(v.staat.satz, 1)}, Staatsanleihen`, v.staat]].map(([n, x]) => {
          const z = x as { reicht: number; weniger: number; ausgabe_ende: number }
          return <div role="row" key={n as string}><span role="cell">{n as string}</span><span role="cell">{p0(z.reicht)}</span><span role="cell">{p0(z.weniger)}</span><span role="cell">{p0(z.ausgabe_ende)}</span></div>
        })}
      </div>
      <p className="note">Reicht: Anteil der Starts, in denen das Geld 40 Jahre gereicht hat. Weniger: Anteil der Starts, in denen die Ratsche in 40 Jahren insgesamt weniger ausgegeben hat als die klassische Regel. Jahr 40: Ausgabe im letzten Jahr gegen das erste, im Schnitt aller Starts. Ist das Geld weg, zählt das als 0.</p>
    </div>
  )
}

/** Ausgaben in Kaufkraft je Jahr, Ratsche gegen klassische Regel, je 100 Dollar Startvermögen. */
function Pfade() {
  const jahre = Object.keys(b.pfade) as (keyof typeof b.pfade)[], [j, setJ] = useState(jahre[1] ?? jahre[0]), ref = useRef<SVGSVGElement>(null), [W, setW] = useState(640)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 640)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const p = b.pfade[j], n = p.ratsche.length - 1, H = 240, T = 14, B = H - 30, L = 36, R = W - 96
  const hoch = Math.ceil(Math.max(...jahre.flatMap((x) => [...b.pfade[x].ratsche, ...b.pfade[x].klassisch]))), X = (t: number) => L + (t / n) * (R - L), Y = (y: number) => B - (y / hoch) * (B - T)
  const linie = (r: number[]) => r.map((y, t) => `${t ? 'L' : 'M'}${X(t).toFixed(1)},${Y(y).toFixed(1)}`).join('')
  const ende = [[p.ratsche[n], 'Ratsche', RATSCHE], [p.klassisch[n], 'Klassisch', GRAU]] as [number, string, string][]
  const ys = ende.map(([y]) => Y(y)); if (Math.abs(ys[0] - ys[1]) < 16) { const m = (ys[0] + ys[1]) / 2, s = ys[0] <= ys[1] ? -8 : 8; ys[0] = m + s; ys[1] = m - s }
  const weg = p.ratsche.findIndex((y) => y === 0)
  return (
    <figure className="pfade">
      <Wahl name="Startjahr" werte={jahre.map((x) => [x, String(x)])} an={j} setzen={setJ} />
      <svg ref={ref} height={H} role="img" aria-label={`Start ${j}: Ratsche ${weg >= 0 ? `pleite im Jahr ${weg + 1}` : `am Ende ${num(p.ratsche[n], 1)}`}, klassische Regel am Ende ${num(p.klassisch[n], 1)} Dollar je 100 Dollar Startvermögen`}>
        {Array.from({ length: hoch + 1 }, (_, y) => y).filter((y) => y % 2 === 0 || hoch <= 5).map((y) => <g key={y}><line x1={L} x2={R} y1={Y(y)} y2={Y(y)} stroke="var(--line)" /><text x={L - 6} y={Y(y) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{y}</text></g>)}
        {[0, 10, 20, 30, 40].filter((t) => t <= n + 1).map((t) => <text key={t} x={X(Math.min(t, n))} y={B + 18} textAnchor="middle" fontSize="13" fill="var(--soft)">{t}</text>)}
        <path d={linie(p.klassisch)} fill="none" stroke={GRAU} strokeWidth={2} />
        <path d={linie(p.ratsche)} fill="none" stroke={RATSCHE} strokeWidth={2.5} />
        {ende.map(([, name, c], i) => <text key={name} x={R + 8} y={ys[i] + 4} fontSize="13" fill="var(--ink)"><tspan fill={c}>■ </tspan>{name}</text>)}
      </svg>
      <figcaption className="note">Ausgabe in Kaufkraft pro Jahr, in Dollar je 100 Dollar Startvermögen, Start jeweils im Januar {j}. Waagrecht: Jahre.{weg >= 0 ? ` Mit der Ratsche ist das Geld im Jahr ${weg + 1} aufgebraucht.` : ''}</figcaption>
    </figure>
  )
}

const TEXTE = ['Das Geld reicht mit 2,5 % Anfang 40 Jahre in mindestens 99 % der Starts', 'Die Ratsche gibt in höchstens der Hälfte der Starts weniger aus als die klassische Regel']
export const artikel: Artikel = {
  idee: 'Stiftungen hassen es, Ausgaben zu kürzen. Dybvig schlägt deshalb vor, die Ausgabe nie zu kürzen und das Depot danach auszurichten. Ein Teil liegt sicher, genau so viel, dass er die heutige Ausgabe für immer bezahlt, wenn er real 3,5 % bringt. Nur der Rest, das Kissen, liegt in Aktien. Steigt das Depot so stark, dass die Ausgabe unter 1,5 % fällt, wird sie angehoben und nie wieder gesenkt. Wie eine Ratsche, die nur in eine Richtung dreht.',
  titel: 'Dybvig (1999): Using Asset Allocation to Protect Spending', url: 'https://phildybvig.com/research/papers/ratchet2p.pdf',
  gegen: { label: 'Huang, Forsyth, Vetzal (2006): Valuing Guarantees on Spending Funded by Endowments', url: 'https://cs.uwaterloo.ca/~paforsyt/endow_paper.pdf' },
  antwort: `Kippt. Gekürzt wurde nie, aber das Geld reichte nur in ${p0(k.reicht)} der Starts 40 Jahre lang.${k.frueheste_pleite_start && jahrPleite != null ? ` Am schnellsten war es beim Start im ${monthYear(`${k.frueheste_pleite_start}-01`)} weg, nach ${jahrPleite} Jahren.` : ''} Und in ${p0(k.weniger)} der Starts gab die Ratsche insgesamt weniger aus als die klassische Regel, im mittleren Start nur ${p0(k.summe_verhaeltnis)} davon.`,
  haken: `Der Schutz rechnet mit einem sicheren Zins von ${pct(k.r, 1)} über der Inflation. Kurze US-Staatspapiere brachten seit 1926 aber nur ${pct(cr.alles, 1)}, von 1940 bis 1951 sogar ${pct(cr['1940_1951'], 1)} pro Jahr. Dann schrumpft der geschützte Teil, das Kissen ist bald weg, und das Depot liegt ganz in Cash, während weiter voll ausgegeben wird. Im Zeitraum des Papers sieht es anders aus: Bei den Starts im Jahr 1950 reichte das Geld ${o.reicht === 1 ? 'immer' : `in ${p0(o.reicht)}`}, der Schutz hielt, und die klassische Regel fiel in jedem dieser Starts irgendwann auf höchstens ${p0(o.klassisch_tief)} des ersten Jahres. Das Paper hat also ehrlich gezeigt, was es zeigt. Die Jahre davor und danach waren nur nicht so freundlich.`,
  folge: `Für Familie Berger hilft die Ratsche nicht. ${fc.hoechster == null ? 'Mit Cash als sicherem Teil schafft kein Satz zwischen 1,0 und 3,5 % die ersten beiden Ziele.' : `Mit Cash schafft sie beide Ziele bis ${pct(fc.hoechster, 1)}.`} Bei ${pct(c3.satz, 1)} hält zwar die Schmerzgrenze (schlimmster Stand ${num(Math.floor(c3.krisentief), 0)}), weil fast alles in Cash liegt, aber das Geld reicht ${c3.reicht === 0 ? 'in keinem einzigen Start' : `nur in ${p0(c3.reicht)} der Starts`}. ${staatZiel1.length && staatZiel2.length ? `Mit Staatsanleihen als sicherem Teil reicht das Geld bis ${pct(Math.max(...staatZiel1.map((z) => z.satz)), 1)}, die Schmerzgrenze hält aber nur bei Sätzen von ${pct(Math.min(...staatZiel2.map((z) => z.satz)), 1)} bis ${pct(Math.max(...staatZiel2.map((z) => z.satz)), 1)}.` : ''} ${fs.hoechster == null ? 'Beides zugleich gibt es nie.' : `Beides zugleich bis ${pct(fs.hoechster, 1)}.`} Die ${pct(f.teil4, 1)} aus Teil 4 der Fallstudie bleiben der bessere Weg. Ein Schutz für die Ausgabe ist nur so gut wie der sichere Zins dahinter, und den gab es in den USA fast nie.`,
  mehr: { label: 'Zur Lösung für Familie Berger', url: '#loesung' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => p0(x.wert),
  hinweise: [
    `Der sichere Teil liegt wie im Paper in Cash, also in dreimonatigen Staatspapieren. Real sicher sind die nicht. Mit Staatsanleihen reichte das Geld in ${p0(v.staat.reicht)} der Starts. Inflationsgeschützte Anleihen gibt es in den USA erst seit 1997.`,
    `Der Startsatz von ${pct(k.satz, 1)} ist unsere Wahl, die Mitte zwischen ${pct(k.r_stern, 1)} und ${pct(k.r, 1)}. Mit ${pct(v.start_1_5.satz, 1)} reicht das Geld immer und die Ausgabe wächst, im Schnitt auf ${p0(v.start_1_5.ausgabe_ende)} des ersten Jahres. Sie bleibt aber in jedem Start insgesamt unter der klassischen Regel. Mit ${pct(k.satz, 1)} gegen ${pct(0.045, 1)} am Anfang ist die zweite Frage fast schon entschieden, bevor gerechnet wird. Das sagt das Paper aber selbst: Der Schutz kostet am Anfang Einkommen.`,
    `Die klassische Regel kürzt oft und tief: In ${p0(k.klassisch_minus10)} der Starts fiel die Ausgabe irgendwann um mehr als 10 %, am tiefsten auf ${p0(k.klassisch_tief)} des ersten Jahres. Genau das wollte Dybvig vermeiden. Ein Teil davon steckt in der Regel selbst: Im ersten Jahr zählt der Startwert, danach ein Schnitt, der nicht mit den Preisen steigt.`,
    `Der Aktienanteil der Ratsche ist klein, im Schnitt aller Monate mit Geld ${p0(k.anteil)}. Nach 40 Jahren war die Kaufkraft vom Start in ${p0(k.erhalten_ratsche)} der Starts noch da, bei der klassischen Regel in ${p0(k.erhalten_klassisch)}.`,
    'Bei Familie Berger mit Cash scheitert Ziel 1 an den Kosten: Mit 0,6 % im Jahr ist das Geld bei kleinen Sätzen in einigen Starts weg, ohne Kosten nie.',
    'Nachgetragen, ohne Einfluss auf das Urteil: die Starts im Jahr 1950, etwa der Zeitraum der Bilder im Paper, und die realen Renditen von Cash.',
    'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet und kam auf dieselben Zahlen. Er hat zwei Fehler in unserer Zählung gefunden: Der Anteil der Monate unter dem Schutz und der Aktienanteil zählen jetzt nur Monate, in denen noch Geld da ist. Und für Jahr 40 nehmen wir wie festgeschrieben das Mittel, nicht den Median.',
  ], Bild,
}
