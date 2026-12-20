import { useEffect, useRef, useState } from 'react'
import { KURZ } from '../content/aktien'
import { urteilVon } from '../content/blog'
import langJson from '../data/langfrist.json'
import kurzJson from '../data/zonen.json'
import { store } from '../lib/data'
import { day, num, pct } from '../lib/fmt'

type Tage = '5' | '21' | '63'
interface Kurz extends Record<Tage, [number, number]> { schwankung: number; gruppe: 'ruhig' | 'mittel' | 'wild'; quartal: string | null; quartal_faktor: number }
interface Lang { zone: string | null; grund?: string; chance?: number; wert?: number[]; rang?: number }
const K = kurzJson as unknown as { stand: string; seit: string; zins: number; aktien: Record<string, Kurz>; kontrolle: Record<Tage, { faellig: number; zone: number }>; test: { treffer: Record<Tage, number>; quartalswoche: number; umsatz: [number, number] } }
const L = langJson as unknown as { firmen: Record<string, Lang> }, MIT = Object.values(L.firmen).filter((f) => f.zone).length
const H: [Tage, string][] = [['5', '1 Woche'], ['21', '1 Monat'], ['63', '3 Monate']], GEBUEHR = 0.009
const vz = (x: number, d = 0) => `${x > 0 ? '+' : ''}${pct(x, d)}`

/** Kegel: Hier endet der Kurs in 80 von 100 Fällen. Die Breite wächst mit der Wurzel der Zeit. */
function Kegel({ z, kurs }: { z: Kurz; kurs: number | null }) {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(340)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 340)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const hoehe = 270, T = 22, B = hoehe - 46, X = (h: string | number) => 6 + Math.sqrt(Number(h) / 63) * (W - 84), lo = z['63'][0], hi = z['63'][1], Y = (r: number) => B - ((r - lo) / (hi - lo)) * (B - T)
  const text = (r: number) => (kurs ? num(kurs * (1 + r), kurs < 20 ? 2 : 0) : vz(r)), rand = (s: 0 | 1) => H.map(([h]) => `L${X(h)} ${Y(z[h][s])}`)
  return (
    <svg ref={ref} className="kegel" height={hoehe} role="img" aria-label={H.map(([h, n]) => `In ${n} zwischen ${text(z[h][0])} und ${text(z[h][1])}`).join('. ')}>
      <path d={`M${X(0)} ${Y(0)}${rand(1).join('')}${rand(0).reverse().join('')}Z`} fill="var(--amber)" />
      <line x1={X(0)} x2={X(63)} y1={Y(0)} y2={Y(0)} stroke="var(--ink)" strokeWidth="1.5" strokeDasharray="5 4" />
      <text x={X(63) + 8} y={Y(0) + 5} fontSize="14" fill="var(--soft)">{kurs ? num(kurs, kurs < 20 ? 2 : 0) : 'heute'}</text>
      {H.map(([h, n], i) => {
        const ende = i === H.length - 1, x = ende ? X(h) + 8 : X(h) + 5, anker = ende ? 'start' : 'end'
        return (
          <g key={h} textAnchor={anker} fontSize="15" fontWeight="650" fill="var(--ink)">
            <line x1={X(h)} x2={X(h)} y1={Y(z[h][1])} y2={Y(z[h][0])} stroke="var(--ink)" strokeWidth="2.5" />
            <text x={x} y={Y(z[h][1]) + (ende ? 5 : -8)}>{text(z[h][1])}</text><text x={x} y={Y(z[h][0]) + (ende ? 5 : 19)}>{text(z[h][0])}</text>
            <text x={X(h)} y={hoehe - 4} textAnchor={ende ? 'end' : 'middle'} fontSize="13" fontWeight="400" fill="var(--soft)">{n}</text>
          </g>
        )
      })}
    </svg>
  )
}

export function Zonen({ ticker, zins }: { ticker: string; zins: number }) {
  const z = K.aktien[ticker], l = L.firmen[ticker], lang = urteilVon('langfrist') !== 'kippt', [txt, setTxt] = useState('')
  useEffect(() => setTxt(store.get(`kurs:${ticker}`, '')), [ticker])
  if (!z) return null
  const n = Number(txt.replace(',', '.')), kurs = Number.isFinite(n) && n > 0 ? n : null, m = z['21'], huerde = Math.exp(K.zins + GEBUEHR + z.schwankung ** 2) - 1, x = Math.round((l?.chance ?? 0) * 100)
  const tage = z.quartal ? (Date.parse(z.quartal) - Date.parse(K.stand)) / 864e5 : null, k = K.kontrolle['5'], km = K.kontrolle['21']
  return (
    <section className="pad zonen" id="zonen">
      <h2>Zielzonen für {KURZ[ticker]}</h2>
      <p className="lead">Das sind keine Kursziele, sondern Spannen. Sie sagen, wie weit es gehen kann, nicht in welche Richtung.</p>
      <div className="two gap">
        <div>
          <h3>Die nächsten Wochen</h3>
          <Kegel z={z} kurs={kurs} />
          <p>In 80 von 100 Fällen steht der Kurs in einem Monat zwischen <b>{vz(m[0])}</b> und <b>{vz(m[1])}</b>. Unterwegs kann er die Zone auch verlassen.</p>
          <label className="kurs" htmlFor="kurs"><span>Kurs vom {day(K.stand)} eintragen, dann zeigt das Bild Dollar</span><input id="kurs" inputMode="decimal" autoComplete="off" placeholder="z. B. 150" value={txt} onChange={(e) => { setTxt(e.target.value); store.set(`kurs:${ticker}`, e.target.value) }} /></label>
          <p className="note">{z.gruppe === 'ruhig' ? 'Eine eher ruhige Aktie' : z.gruppe === 'mittel' ? 'Schwankt mittelstark' : 'Eine wilde Aktie'}: Wir erwarten rund {pct(z.schwankung, 0)} Schwankung pro Jahr.{tage != null && tage >= 0 && tage < 95 && ` Die nächsten Zahlen, manchmal erst vorläufige, kommen etwa am ${day(z.quartal!)}. Dieser eine Tag zählt hier wie ${num(z.quartal_faktor, 0)} normale. In Wochen mit Zahlen traf die Wochenzone im Test nur ${pct(K.test.quartalswoche, 0)}.`}</p>
          <p className="note">{k.faellig ? `Seit dem ${day(K.seit)} nachgezählt: ${k.zone} von ${k.faellig} Wochenzonen getroffen${km.faellig ? `, ${km.zone} von ${km.faellig} Monatszonen` : ''}.` : `Jeden Samstag frieren wir die Zonen ein. Die ersten sind vom ${day(K.seit)}, abgelaufen ist noch keine.`} Im Test trafen {pct(K.test.treffer['21'], 0)} der Monatszonen. <a href="#zone">So haben wir geprüft</a>.</p>
        </div>
        <div>
          {lang && <div>
            <h3>Die nächsten zehn Jahre</h3>
            {l?.zone ? <>
              <div className="hundert" role="img" aria-label={`In ${x} von 100 Zukünften reicht der heutige Preis`}>{Array.from({ length: 100 }, (_, i) => <i key={i} className={i < x ? 'da' : undefined} />)}</div>
              <p>In <b>{x < 1 ? 'weniger als einer' : x} von 100</b> gewürfelten Zukünften bringt der heutige Preis mindestens {pct(zins)} Rendite pro Jahr. In jedem Dollar Preis stecken in der mittleren Zukunft {num(l.wert![2])} Dollar Wert, in acht von zehn Zukünften zwischen {num(l.wert![0])} und {num(l.wert![4])}.</p>
              <p className="note">Platz {l.rang} von {MIT}. Das ist der Blick von außen: Er kennt keine Produkte, nur die Statistik ähnlich großer Firmen. Deshalb ist er oft strenger als die drei Fälle oben. Im Test lag der Umsatz nur in {pct(K.test.umsatz[0], 0)} und {pct(K.test.umsatz[1], 0)} der Fälle in der Spanne statt in 80 %, und das Wachstum war zu freundlich geschätzt. Besser als einfache Methoden war sie nicht nachweisbar. <a href="#langfrist">So haben wir geprüft</a>.</p>
            </> : <p>Hier gibt es keine Zone. Grund: {l?.grund}. Das ist eine Wette auf ein Geschäftsmodell, dafür haben wir keine ehrliche Statistik.</p>}
          </div>}
          <h3 className={lang ? 'gap' : undefined}>Und mit Hebel?</h3>
          <p>Ein 2x-ETF auf diese Aktie lohnt sich erst, wenn sie mehr als <b>{pct(huerde, 0)} pro Jahr</b> steigt. Darunter bringt die einfache Aktie mehr. <a href="#hebel">Warum?</a></p>
        </div>
      </div>
    </section>
  )
}
