import { useEffect, useRef, useState } from 'react'
import d from '../../data/studien/ibs.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, v = k.varianten, h = k.halten
const ks0 = v.kauf_schluss_ohne_kosten_haupt, ks1 = v.kauf_schluss_mit_kosten_haupt, ke0 = v.kauf_eroeffnung_ohne_kosten_haupt, ke1 = v.kauf_eroeffnung_mit_kosten_haupt
const vs0 = v.verkauf_schluss_ohne_kosten_haupt, vs1 = v.verkauf_schluss_mit_kosten_haupt, kp0 = v.kauf_schluss_ohne_kosten_pagonidis, kp1 = v.kauf_schluss_mit_kosten_pagonidis
const s2 = (x: number) => num(x, 2)
const datum = (x: string) => { const [j, m, t] = x.split('-'); return `${Number(t)}.${Number(m)}.${j}` }
const OHNE = 'var(--ink)'

type Z = { sharpe: number; rendite: number; t: number; max_verlust: number }
const ZEILEN: [string, Z][] = [['Kaufen und halten', h.nach], ['Zum Schluss, ohne Kosten', ks0.nach], ['Zum Schluss, mit Kosten', ks1.nach], ['Zur Eröffnung, ohne Kosten', ke0.nach], ['Zur Eröffnung, mit Kosten', ke1.nach], ['Verkaufsseite, mit Kosten', vs1.nach]]

function Bild() {
  return (
    <div className="bild">
      <h3>Nach der Veröffentlichung</h3>
      <Zahlen liste={[['Sharpe ohne Kosten', s2(ks0.nach.sharpe)], ['Mit 5 Basispunkten pro Weg', s2(ks1.nach.sharpe)], ['Kaufen und halten', s2(h.nach.sharpe)]]} />
      <p className="note">{num(ks0.nach.tage, 0)} Handelstage vom {datum('2013-05-13')} bis {datum(d.bis)}, {num(Object.keys(k.je_etf).length, 0)} ETFs, zu gleichen Teilen. Ohne Signal liegt der Anteil in Cash ohne Zins.</p>
      <h3>Wie man einsteigt, entscheidet alles</h3>
      <div className="memotabelle" role="table" aria-label="Varianten nach 2013">
        <div role="row" className="kopf"><span role="columnheader">Nach 2013</span><span role="columnheader">Sharpe</span><span role="columnheader">p. a.</span><span role="columnheader">t</span></div>
        {ZEILEN.map(([n, x]) => <div role="row" key={n}><span role="cell">{n}</span><span role="cell">{s2(x.sharpe)}</span><span role="cell">{pct(x.rendite, 1)}</span><span role="cell">{s2(x.t)}</span></div>)}
      </div>
      <p className="note">Zum Schluss: kaufen zum Schlusskurs des Signaltags, wie im Paper. Zur Eröffnung: erst am nächsten Morgen kaufen, wenn man den Schlusskurs sicher kennt. Kosten: {num(k.kosten_bp, 0)} Basispunkte pro Kauf und pro Verkauf. t: t-Wert der mittleren Tagesrendite.</p>
      <h3>Jahr für Jahr</h3>
      <Jahre />
      <h3>Je ETF nach 2013</h3>
      <Balken zeig={(x) => s2(x)} reihen={Object.entries(k.je_etf).sort((a, b) => b[1].sharpe - a[1].sharpe).map(([n, x]) => ({ name: n, wert: x.sharpe, farbe: GRAU }))} />
      <p className="note">Sharpe-Verhältnis der Kaufseite ohne Kosten, wenn man nur diesen einen ETF handelt. Zum Vergleich: alle zusammen kommen auf {s2(ks0.nach.sharpe)}, weil sich die Tage verteilen.</p>
    </div>
  )
}

/** Mittlere Tagesrendite der Kaufseite je Jahr, hochgerechnet aufs Jahr, ohne und mit Kosten. */
function Jahre() {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(640)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 640)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const e = Object.entries(d.bild.jahre).map(([j, x]) => [j, { ohne: x.ohne ?? 0, mit: x.mit ?? 0 }] as const), H = 220, L = 40, R = W - 6, T = 12, B = H - 30
  const werte = e.flatMap(([, x]) => [x.ohne, x.mit]), hoch = Math.max(...werte), tief = Math.min(0, ...werte)
  const Y = (y: number) => B - ((y - tief) / (hoch - tief)) * (B - T), sp = (R - L) / e.length, bw = Math.max(2, sp * 0.36)
  const ticks = [0, 0.1, 0.2, 0.3, 0.4].filter((x) => x <= hoch + 1e-9)
  return (
    <figure className="pfade">
      <svg ref={ref} height={H} role="img" aria-label={`Kaufseite je Jahr: ${e.map(([j, x]) => `${j} ${pct(x.ohne, 0)}`).join(', ')}`}>
        {ticks.map((y) => <g key={y}><line x1={L} x2={R} y1={Y(y)} y2={Y(y)} stroke="var(--line)" /><text x={L - 6} y={Y(y) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{pct(y, 0)}</text></g>)}
        {e.map(([j, x], i) => { const cx = L + sp * (i + 0.5); return <g key={j}>
          <rect x={cx - bw - 0.5} y={Math.min(Y(x.ohne), Y(0))} width={bw} height={Math.abs(Y(x.ohne) - Y(0))} rx={1.5} fill={OHNE} />
          <rect x={cx + 0.5} y={Math.min(Y(x.mit), Y(0))} width={bw} height={Math.abs(Y(x.mit) - Y(0))} rx={1.5} fill={GRAU} />
          {(Number(j) % 5 === 0) && <text x={cx} y={B + 18} textAnchor="middle" fontSize="13" fill="var(--soft)">{j}</text>}
        </g> })}
        <line x1={L} x2={R} y1={Y(0)} y2={Y(0)} stroke="var(--soft)" />
        <line x1={L + sp * e.findIndex(([j]) => j === '2013')} x2={L + sp * e.findIndex(([j]) => j === '2013')} y1={T} y2={B} stroke="var(--ink)" strokeDasharray="4 4" />
      </svg>
      <figcaption className="note"><span className="punkt dunkel" style={{ opacity: 1 }} aria-hidden="true" /> ohne Kosten <span className="punkt grau" aria-hidden="true" /> mit Kosten. Mittlere Tagesrendite mal 252, Einstieg zum Schluss. Gestrichelt: 2013, das Jahr der Veröffentlichung.</figcaption>
    </figure>
  )
}

const TEXTE = ['Kaufseite nach 2013 ohne Kosten: mehr Sharpe als Halten, t ≥ 2', 'Dasselbe mit 5 Basispunkten pro Weg']
export const artikel: Artikel = {
  idee: 'Schließt ein Aktien-ETF ganz unten in seiner Tagesspanne, haben die Verkäufer den Tag gewonnen, oft zu deutlich. Pagonidis fand 2013, dass es am nächsten Tag dann im Schnitt wieder nach oben geht. Gemessen wird das mit dem IBS, der Internal Bar Strength: Schluss minus Tief, geteilt durch Hoch minus Tief. Liegt er unter 0,10, kauft man zum Schluss und verkauft am nächsten Schluss.',
  titel: 'Quantpedia (2026): The Internal Bar Strength Effect Thirteen Years Later', url: 'https://quantpedia.com/buy-the-panic-skip-the-euphoria-the-internal-bar-strength-effect-thirteen-years-later-2013-2026/',
  gegen: { label: 'Kinlay (2019): The Internal Bar Strength Indicator', url: 'https://jonathankinlay.com/?p=2199' },
  antwort: `Hält, nach unserer Regel. Seit der Veröffentlichung kommt die Kaufseite ohne Kosten auf ein Sharpe-Verhältnis von ${s2(ks0.nach.sharpe)}, Kaufen und Halten auf ${s2(h.nach.sharpe)} (t = ${s2(ks0.nach.t)}). Mit ${num(k.kosten_bp, 0)} Basispunkten pro Kauf und pro Verkauf bleiben ${s2(ks1.nach.sharpe)}, gerade noch über dem Halten (t = ${s2(ks1.nach.t)}). Für den Zeitraum des Nachtests, Mai 2013 bis Oktober 2026, kommen wir auf ${s2(ks0.wie_quantpedia.sharpe)}, Quantpedia auf 1,11.`,
  haken: `Der Haken ist der Schlusskurs. Die Regel kauft genau zu dem Preis, den man erst kennt, wenn der Handel vorbei ist. Wer erst am nächsten Morgen zur Eröffnung kauft, kommt nach 2013 ohne Kosten nur noch auf ${s2(ke0.nach.sharpe)} und mit Kosten auf ${s2(ke1.nach.sharpe)}. Fast der ganze Gewinn entsteht über Nacht: Nach 2013 bringt ein Signaltag im Schnitt ${num(ks0.je_zeitraum.nach.je_trade_bp, 0)} Basispunkte, ab der Eröffnung nur ${num(ke0.je_zeitraum.nach.je_trade_bp, 0)}. Und das Ja hängt an einem Jahr: Ohne 2020 kommt die Kaufseite mit Kosten auf ${s2(k.ohne_2020.mit_kosten.sharpe)}, das Halten auf ${s2(k.ohne_2020.halten.sharpe)}.`,
  folge: 'Für unsere Fonds ändert sich nichts, dafür ist es zu kurzfristig. Für einen Trader ist es ein ehrlicher Kandidat, aber nur mit Orders, die zum Schlusskurs ausgeführt werden und schon einige Minuten vor Schluss aufgegeben sein müssen. Dann muss der IBS kurz vor Schluss reichen. Das haben wir nicht getestet, dafür bräuchten wir Minutenkurse.',
  mehr: { label: 'Zur ehrlichen Fassung, entschieden um 15:50 Uhr', url: '#ibsschluss' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `${s2(x.wert)} gegen ${s2(x.grenze ?? 0)}`,
  hinweise: [
    `Mit den Schwellen 0,2 und 0,8, mit denen Pagonidis den Effekt beschreibt, kommt die Kaufseite nach 2013 auf ${s2(kp0.nach.sharpe)} ohne und ${s2(kp1.nach.sharpe)} mit Kosten, mit Kosten also unter dem Halten. Die Wahl der Schwelle entscheidet mit.`,
    `Nach 2013 ist im Schnitt nur ${pct(ks0.je_zeitraum.nach.einsatz, 0)} des Depots investiert, an ${pct(ks0.je_zeitraum.nach.tage_dabei, 0)} der Tage hält es mindestens einen ETF. Deshalb ist die Rendite klein (${pct(ks0.nach.rendite, 1)} im Jahr) und das Risiko auch. Vor 2013 brachte ein Signaltag noch ${num(ks0.je_zeitraum.vor.je_trade_bp, 0)} Basispunkte.`,
    `In den ${num(ks0.nach_quantpedia.tage, 0)} Handelstagen nach dem Ende des Nachtests von Quantpedia hat die Kaufseite verloren. Das ist zu kurz für ein Urteil.`,
    `Die Verkaufsseite ohne Kosten liegt nach 2013 bei ${s2(vs0.nach.sharpe)}, und mit Kosten negativ (${s2(vs1.nach.sharpe)}). Kinlay hatte recht: Die Kosten und der Zerfall seit 2013 nehmen viel weg.`,
    'Tageskurse von Yahoo, bereinigt um Dividenden. Die ETFs der Länder handeln in New York, wenn die Heimatbörse oft schon zu ist.',
  ], Bild,
}
