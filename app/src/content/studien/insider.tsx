import { useEffect, useRef, useState } from 'react'
import d from '../../data/studien/insider.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, GRUEN, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, h = k.haupt, vz = (x: number, n = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), n)}`
const MON = ['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez']
const z = b.kaeufe_monat.zahl, j0 = Number(b.kaeufe_monat.start.slice(0, 4)), monat = (i: number) => `${MON[i % 12]} ${j0 + Math.floor(i / 12)}`, spitze = z.indexOf(Math.max(...z))

function Saeulen() {
  const svg = useRef<SVGSVGElement>(null), [W, setW] = useState(520), [an, setAn] = useState<number | null>(null), H = 200, B = H - 24, max = Math.max(...z)
  useEffect(() => { const ro = new ResizeObserver(() => setW(svg.current?.clientWidth || 520)); ro.observe(svg.current!); return () => ro.disconnect() }, [])
  const bw = W / z.length, i = an ?? spitze
  const waehle = (e: React.PointerEvent<SVGSVGElement>) => { const r = e.currentTarget.getBoundingClientRect(); setAn(Math.max(0, Math.min(z.length - 1, Math.floor(((e.clientX - r.left) / r.width) * z.length)))) }
  return (
    <div className="gx">
      <svg ref={svg} height={H} role="img" aria-label="Zahl der gemeldeten gezielten Insider-Käufe je Monat seit 2016" onPointerMove={waehle} onPointerDown={waehle}>
        {z.map((v, j) => <rect key={j} x={j * bw + bw * .12} width={bw * .76} y={B - (v / max) * (B - 8)} height={(v / max) * (B - 8)} rx={Math.min(2, bw / 4)} fill={j === i ? ROSA : GRAU} />)}
        {z.map((_, j) => j % 24 === 0 && j * bw < W - 40 && <text key={j} x={j * bw} y={H - 6} fontSize="13" fill="var(--soft)">{j0 + j / 12}</text>)}
      </svg>
      <p className="note lage"><b>{monat(i)}:</b> {z[i]} gezielte Käufe gemeldet.{i === spitze ? ' Der höchste Monat: Als die Kurse im Corona-Crash fielen, griffen die Chefs zu.' : ''}</p>
    </div>
  )
}

function Bild() {
  return (
    <div className="bild">
      <h3>Wenn die Chefs zugreifen</h3>
      <Saeulen />
      <p className="note">Käufe von Vorständen, Aufsichtsräten und Großaktionären, die nicht jedes Jahr im selben Monat handeln. Aus allen Formularen 4 bei der SEC. Tippe auf einen Monat.</p>
      <h3>Aus 100 Dollar</h3>
      <Kurve k={{ start: b.start, reihen: { netto: b.netto } }} linien={[['netto', 'Kauf gegen Verkauf, nach Kosten', ROSA]]} label="Aktien mit gezielten Insider-Käufen gekauft, mit gezielten Verkäufen leer verkauft, seit 2016" />
      <h3>Jahr für Jahr nach Kosten</h3>
      <Balken zeig={(x) => vz(x)} reihen={Object.entries(k.jahre).map(([j, x]) => ({ name: j === '2016' ? '2016 (ab Februar)' : j === '2026' ? '2026 (bis März)' : j, wert: x, farbe: x > 0 ? ROSA : GRAU }))} />
      <h3>Andere Lesarten</h3>
      <Zahlen liste={[['Nur kaufen, gegen alle', vz(k.nur_kauf.pro_jahr)], ['Alle Käufe, gegen alle', vz(k.alle_kaeufe.pro_jahr)], ['Gleich gewichtet', vz(k.gleich.pro_jahr)], ['Routine statt gezielt', vz(k.routine.pro_jahr)]]} />
      <p className="note">Gewinn pro Jahr nach Kosten. Nur kaufen heißt: Aktien mit gezielten Käufen gegen alle Aktien ab 500 Mio. Dollar, ohne Leerverkauf.</p>
      <Balken zeig={(x) => num(x, 0)} reihen={[{ name: 'Aktien je Monat mit gezielten Käufen', wert: k.kauf_je_monat, farbe: GRUEN }, { name: 'Aktien je Monat mit gezielten Verkäufen', wert: k.verkauf_je_monat, farbe: GRAU }]} />
    </div>
  )
}

const TEXTE = ['Der Vorteil ist nach Kosten sicher größer als null', 'Er hält in beiden Hälften', 'Er ist kein bekannter Faktor']
export const artikel: Artikel = {
  idee: 'Vorstände und Aufsichtsräte wissen mehr über ihre Firma als alle anderen. Jeden Kauf und Verkauf müssen sie innerhalb von zwei Tagen bei der SEC melden, danach ist er öffentlich. Viele Geschäfte sind aber Routine, etwa jedes Jahr im selben Monat. Cohen, Malloy und Pomorski trennten sie ab: Aktien mit gezielten Käufen zu kaufen und die mit gezielten Verkäufen leer zu verkaufen, brachte von 1989 bis 2007 82 Basispunkte im Monat. Wir haben über eine Million Meldungen der SEC ausgewertet und ihre Regel ab 2016 geprüft.',
  titel: 'Cohen, Malloy, Pomorski (2012): Decoding Inside Information', url: 'https://dash.harvard.edu/server/api/core/bitstreams/7312037e-2b77-6bd4-e053-0100007fdf3b/content',
  gegen: { label: 'Ozkan, Trzeciakiewicz (2013): Käufe von CEOs und CFOs in Großbritannien um die Finanzkrise', url: 'https://www.efmaefm.org/0efmameetings/EFMA%20ANNUAL%20MEETINGS/2013-Reading/papers/EFMA2013_0294_fullpaper.pdf' },
  antwort: `Nein. Vor Kosten brachte die Regel ${vz(k.vor_kosten.pro_jahr)} pro Jahr, nach Kosten ${vz(h.pro_jahr)}, t-Wert ${num(h.t)}. Nur die Aktien mit gezielten Käufen zu kaufen, ohne Leerverkauf, lag mit ${vz(k.nur_kauf.pro_jahr)} pro Jahr gleichauf mit dem Markt.`,
  haken: `Bei großen Firmen kaufen Chefs selten: Im Schnitt waren es ${num(k.kauf_je_monat, 0)} Aktien im Monat, verkauft wurde in ${num(k.verkauf_je_monat, 0)}. Weil nach Börsenwert gewichtet wird, bestimmen wenige sehr große Firmen die Verkaufsseite. Steigen die stark, verliert die Regel: 2024 waren es ${pct(-k.jahre['2024'], 0)}, vor allem wegen Nvidia.`,
  folge: 'Die Daten selbst sind ein Schatz: jede Meldung seit 2006, frei von der SEC. Als Handelsregel nach dem Paper tragen sie bei großen Firmen nicht. In die Fonds kommt nichts.', mehr: { label: 'Zur Bilanz aller Fragen', url: '#papers' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 3 ? `t-Wert ${num(x.wert)}, nötig 3` : `${vz(x.wert)} pro Jahr`),
  hinweise: [`Insider-Datensätze der SEC von 2006 bis ${k.letztes_quartal.replace('q', ', Quartal ')}: ${num(k.meldungen, 0)} Meldungen mit Kauf oder Verkauf am Markt. Das zweite Quartal 2026 hat die SEC noch nicht veröffentlicht, deshalb endet der Test im März 2026.`, `Kurse wie bei den Eindeckungstagen, mit ${k.splits} erkannten Splits. Splits an Tagen, an denen der Kurs stark lief, erkennt die Regel nicht, etwa Apple und Tesla am 31.8.2020. Deshalb ist der Vergleich mit allen Aktien nach Börsenwert unsicher. Eine Meldung zählt nur, wenn ihr Kürzel in den Kursdaten vorkommt. Wechselt eine Firma ihr Kürzel, kann sie herausfallen.`, `Nur Firmen ab 2 Mrd. Dollar: ${vz(k.ab_2_mrd.pro_jahr)} pro Jahr. In ${k.cash_monate} Monaten hatte eine Seite weniger als fünf Aktien, dann blieb das Geld in Cash.`, 'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, −0,71\u00a0% im Monat nach Kosten, t-Wert −1,53. Den Verlust 2024 brachte vor allem Nvidia auf der leer verkauften Seite, danach Apple, Microsoft und Broadcom. Ohne 2024 blieb bei ihm −0,17\u00a0% im Monat, also auch kein Vorteil.'], Bild,
}
