import { useEffect, useRef, useState } from 'react'
import d from '../../data/studien/leitplanken.json'
import { monthYear, num, pct } from '../../lib/fmt'
import { Balken, GRAU, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, f = d.familie
const p0 = (x: number) => (x === 1 ? '100\u00a0%' : pct(x, 0))
const tiefe = b.tief_je_start
const anteil = (lo: number, hi: number) => tiefe.filter((x) => x >= lo && x < hi).length / tiefe.length
const STUFEN: [string, number, number][] = [['Nie unter 90 %', 0.9, 9], ['75 bis 90 %', 0.75, 0.9], ['60 bis 75 %', 0.6, 0.75], ['40 bis 60 %', 0.4, 0.6], ['Unter 40 %', 0, 0.4]]
const ALLE_REICHEN = f.kandidaten.every((x) => x.ziel1)

/** Einkommen in Kaufkraft je Jahr für einige Startjahre, 100 = erstes Jahr. */
function Wege() {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(640)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 640)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const reihen = Object.entries(b.pfade), n = reihen[0][1].length - 1, H = 240, T = 18, B = H - 26, L = 46, R = W - 54
  const hoch = Math.max(1.2, ...reihen.flatMap(([, v]) => v)), X = (t: number) => L + (t / n) * (R - L), Y = (v: number) => B - (v / hoch) * (B - T)
  const schlimm = reihen.reduce((a, c) => (Math.min(...c[1]) < Math.min(...a[1]) ? c : a))[0]
  const marke: Record<string, number> = {}
  reihen.map(([j, v]) => [j, Y(v[n])] as const).sort((a, c) => a[1] - c[1]).reduce((vorher, [j, y]) => { const z = Math.max(y, vorher + 14); marke[j] = z; return z }, -Infinity)
  return (
    <svg ref={ref} className="streuung" height={H} role="img" aria-label={reihen.map(([j, v]) => `Start ${j}: tiefstes Einkommen ${p0(Math.min(...v))}`).join('. ')}>
      {[0, 0.5, 1].map((v) => <g key={v}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" strokeDasharray={v === 1 ? '5 4' : undefined} /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="12" fill="var(--soft)">{pct(v, 0)}</text></g>)}
      {[0, 10, 20, 30, 40].filter((t) => t <= n).map((t) => <text key={t} x={X(t)} y={H - 6} textAnchor="middle" fontSize="12" fill="var(--soft)">{t ? `${t} J.` : 'Start'}</text>)}
      {reihen.map(([j, v]) => <g key={j}><path d={v.map((y, t) => `${t ? 'L' : 'M'}${X(t).toFixed(1)} ${Y(y).toFixed(1)}`).join('')} fill="none" stroke={j === schlimm ? 'var(--ink)' : 'var(--past)'} strokeWidth={j === schlimm ? 2.5 : 1.5} /><text x={R + 6} y={marke[j] + 4} fontSize="12" fill={j === schlimm ? 'var(--ink)' : 'var(--soft)'}>{j}</text></g>)}
    </svg>
  )
}

function Bild() {
  return (
    <div className="bild">
      <h3>Das Geld reicht, das Einkommen nicht</h3>
      <Zahlen liste={[['Geld reicht mit Regeln', p0(k.reicht)], ['Ohne Regeln', p0(k.reicht_fest)], ['Einkommen fiel um mehr als 25 %', p0(k.kuerzung25)]]} />
      <p className="note">{num(k.starts, 0)} Startmonate von {monthYear(`${k.erster_start}-01`)} bis {monthYear(`${k.letzter_start}-01`)}, je 40 Jahre, {pct(k.satz, 1)} Anfangsentnahme, {k.mix[0]} % Aktien und {k.mix[1]} % Staatsanleihen, ohne Kosten.</p>
      <h3>Wie tief das Einkommen fiel</h3>
      <Balken zeig={(x) => p0(x)} reihen={STUFEN.map(([name, lo, hi]) => ({ name, wert: anteil(lo, hi), farbe: lo >= 0.75 ? GRAU : 'var(--ink)' }))} />
      <p className="note">Tiefstes Jahreseinkommen in Kaufkraft im Vergleich zum ersten Jahr, Anteil der Startmonate. Dunkel: mehr als 25 % gekürzt.</p>
      <h3>Vier Ruhestände</h3>
      <Wege />
      <p className="note">Einkommen in Kaufkraft je Jahr, Start jeweils im Januar, 100 % ist das erste Jahr. Dunkel: der Start mit dem tiefsten Einkommen.</p>
      <h3>Und Familie Berger?</h3>
      <div className="memotabelle kandidaten" role="table" aria-label="Die sechs Mixe der Fallstudie mit Leitplanken">
        <div role="row" className="kopf"><span role="columnheader">Mix</span><span role="columnheader">Reicht</span><span role="columnheader">Einkommen</span><span role="columnheader">Krise</span></div>
        {f.kandidaten.map((x) => <div role="row" key={x.name}><span role="cell"><b>{x.name}</b></span><span role="cell">{p0(x.reicht)}</span><span role="cell">{p0(x.tief)}</span><span role="cell">{num(x.krisentief, 0)}</span></div>)}
      </div>
      <p className="note">Mit {pct(f.satz, 1)} Anfang, {pct(f.kosten, 1)} Kosten und {f.jahre} Jahren. Einkommen: tiefstes Jahreseinkommen in Kaufkraft über alle Starts. Krise: tiefster Depotauszug in den ersten fünf Jahren einer der sieben Krisen, 100 am Start. Verlangt waren nie unter {pct(f.boden, 0)} beim Einkommen und nie unter {num(f.grenze, 0)} beim Depot.</p>
    </div>
  )
}

const TEXTE = ['Das Geld reicht mit 5,2 % in mindestens 99 % der Starts', 'Das Einkommen fällt in höchstens 10 % der Starts um mehr als 25 %']
export const artikel: Artikel = {
  idee: `Ein fester Betrag, der jedes Jahr mit den Preisen steigt, ist einfach, aber starr. Guyton und Klinger schlugen 2006 Leitplanken vor: Wird die Entnahme im Verhältnis zum Depot zu groß, kürzt man um 10 %. Wird sie zu klein, gibt es 10 % mehr. Nach einem Minusjahr fällt die Inflationsanpassung aus. Mit diesen Regeln sollen bei mindestens 65 % Aktien 5,2 % Anfangsentnahme 40 Jahre lang reichen, mit 99 % Sicherheit. Gerechnet haben sie das mit Zufallsrenditen. Wir prüfen es an jedem echten Startmonat seit 1926.`,
  titel: 'Guyton, Klinger (2006): Decision Rules and Maximum Initial Withdrawal Rates', url: 'https://www.financialplanningassociation.org/sites/default/files/2021-11/2006%20-%20Guyton%20and%20Klinger%20-%20Decision%20Rules%20and%20SWR%20(1).PDF',
  gegen: { label: 'Fitzpatrick, Tharp (Kitces): Guyton-Klinger-Leitplanken kürzen tiefer als gedacht', url: 'https://www.kitces.com/blog/guyton-klinger-guardrails-retirement-income-rules-risk-based/' },
  antwort: `Teils. Mit den Regeln reichte das Geld in ${p0(k.reicht)} der Startmonate, ohne Regeln nur in ${p0(k.reicht_fest)}. Aber in ${p0(k.kuerzung25)} der Starts lag das Einkommen in Kaufkraft irgendwann mehr als 25 % unter dem ersten Jahr.`,
  haken: `Die Regeln retten das Depot, indem sie das Einkommen kürzen. Wer im ${monthYear(`${k.tief_min_start}-01`)} anfing, bekam am Tiefpunkt in Kaufkraft nur noch ${p0(k.tief_min)} des ersten Jahres. Im mittleren Start fiel das Einkommen auf ${p0(k.tief_median)}. Mit Regeln würden sogar ${pct(k.hoechster99, 1)} Anfang in 99 % der Starts „reichen“, einfach weil das Einkommen immer weiter schrumpft. Dass das Geld reicht, sagt hier fast nichts.`,
  folge: `Für Familie Berger hilft es nur halb. ${ALLE_REICHEN ? 'Das Geld reicht jetzt bei allen sechs Mixen.' : 'Das Geld reicht nicht bei allen Mixen.'} Die Schmerzgrenze hält aber weiter keiner, weil die Kürzungen erst nach einem Jahr greifen und nur 10 % betragen. Und bei ${f.kandidaten.filter((x) => !x.ziel4).length} von ${f.kandidaten.length} Mixen fiel das Einkommen irgendwann unter ${pct(f.boden, 0)}. ${f.antwort ? `Alle drei Ziele schafft: ${f.welche.join(', ')}.` : 'Alle drei Ziele schafft kein Mix.'} Leitplanken schützen vor dem Aufbrauchen, nicht vor dem Absturz.`,
  mehr: { label: 'Zur Fallstudie Familie Berger', url: '#fallstudie' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => p0(x.wert),
  hinweise: [
    'Monatsrenditen aus dem Krisen-Simulator: S&P 500 mit Dividenden (Robert Shiller), zehnjährige US-Staatsanleihen und US-Verbraucherpreise, frei nutzbar.',
    'Vereinfacht: Das Paper nutzt sechs Aktienklassen und eine eigene Regel, welche Anlage zuerst verkauft wird. Wir nehmen nur US-Aktien und US-Staatsanleihen und stellen jeden Monat zurück.',
    'Die Startmonate überlappen sich. Über 40 Jahre gibt es nur wenige wirklich verschiedene Zeitalter.',
    `Ohne Regeln, mit festem Betrag, blieb in ${p0(k.erhalten_fest)} der Starts die Kaufkraft erhalten, mit Regeln in ${p0(k.erhalten)}.`,
    'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet, nur nach unseren Regeln. Er kam auf dieselben Zahlen: Das Geld reichte immer, das Einkommen fiel in 60,4 % der Starts um mehr als 25 %, am tiefsten auf 30,0 %.',
  ], Bild,
}
