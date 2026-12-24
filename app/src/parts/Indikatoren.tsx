import { useEffect, useRef, useState } from 'react'
import { num, pct } from '../lib/fmt'
import { BLAU, GELB, Glaeser, ROSA } from './Bilder'

function useBreite() {
  const svg = useRef<SVGSVGElement>(null), [W, setW] = useState(340)
  useEffect(() => { const ro = new ResizeObserver(() => setW(svg.current?.clientWidth || 340)); ro.observe(svg.current!); return () => ro.disconnect() }, [])
  return [svg, W] as const
}

/** Röntgenbild: Wie gleich laufen je zwei Indikatoren? Sortiert von langfristig nach kurzfristig. Antippen wählt einen aus. */
export function Roentgen({ namen, trend, korrelation, ladung }: { namen: Record<string, string>; trend: string[]; korrelation: number[][]; ladung: Record<string, number[]> }) {
  const ids = Object.keys(namen), ord = [...ids].sort((a, b) => ladung[b][1] - ladung[a][1]), c = (a: string, b: string) => korrelation[ids.indexOf(a)][ids.indexOf(b)], istTrend = (i: string) => trend.includes(i)
  const [svg, W] = useBreite(), [an, setAn] = useState('rsi'), L = 98, n = ord.length, s = (W - L) / n, H = s * n
  const waehle = (e: React.PointerEvent) => { const r = svg.current!.getBoundingClientRect(); setAn(ord[Math.max(0, Math.min(n - 1, Math.floor((e.clientY - r.top) / s)))]) }
  const nah = ord.filter((x) => x !== an).sort((a, b) => c(an, b) - c(an, a)).slice(0, 3), gegen = ord.filter((x) => x !== an && istTrend(x) !== istTrend(an) && c(an, x) >= .75)
  return (
    <div className="roentgen">
      <p className="legende"><span><i style={{ background: BLAU }} />Trendfolger: hoch heißt kaufen</span><span><i style={{ background: GELB }} />Pendel: hoch heißt verkaufen</span></p>
      <svg ref={svg} height={H} role="img" aria-label="Wie ähnlich sich 24 Indikatoren sind, je dunkler, desto gleicher" onPointerMove={(e) => (e.pointerType === 'mouse' || e.buttons) && waehle(e)} onPointerDown={waehle}>
        {ord.map((a, y) => <g key={a}>
          <text x={L - 12} y={(y + .5) * s + 4} textAnchor="end" fontSize={Math.min(12.5, s + 1)} fontWeight={a === an ? 700 : 400} fill={a === an ? 'var(--ink)' : 'var(--soft)'}>{namen[a]}</text>
          <rect x={L - 7} y={y * s + 1} width={4} height={Math.max(1, s - 2)} fill={istTrend(a) ? BLAU : GELB} />
          {ord.map((b, x) => <rect key={b} x={L + x * s} y={y * s} width={s - .6} height={s - .6} fill="var(--ink)" opacity={Math.max(.03, Math.max(0, c(a, b)) ** 1.6 * .92)} />)}
        </g>)}
        <rect x={L - 1} y={ord.indexOf(an) * s - 1} width={W - L + 1} height={s + 1} fill="none" stroke={ROSA} strokeWidth="2" />
      </svg>
      <p className="when">{namen[an]}: läuft am ähnlichsten wie {nah.map((x) => `${namen[x]} (${num(c(an, x), 2)})`).join(', ')}. {gegen.length ? `${gegen.length === 1 ? 'Ein sehr ähnlicher Indikator rät' : `${gegen.length} sehr ähnliche Indikatoren raten`} bei hohen Werten zum Gegenteil, etwa ${gegen.sort((a, b) => c(an, b) - c(an, a)).slice(0, 2).map((x) => namen[x]).join(' und ')}.` : 'Kein sehr ähnlicher Indikator rät zum Gegenteil.'}</p>
    </div>
  )
}

interface Stufe { cent: number; paperzeit: { aus_25000: number; sharpe: number }; frisch: { aus_25000: number; sharpe: number } }
/** Kostenregler: Was wird aus 25.000 Dollar? Füllstand gegen das beste Ergebnis ohne Kosten. */
export function Kostenregler({ stufen, start }: { stufen: Stufe[]; start: number }) {
  const [i, setI] = useState(start), s = stufen[i], hoch = stufen[0].paperzeit.aus_25000, geld = (x: number) => `${num(x, 0)} $`
  return (
    <div className="stufen taps" style={{ '--c': ROSA } as React.CSSProperties}>
      <Glaeser strich={25000 / hoch} liste={[{ name: 'Jahre aus dem Paper', stand: s.paperzeit.aus_25000 / hoch, wert: geld(s.paperzeit.aus_25000), farbe: GELB }, { name: 'Jahre, die es nicht zeigt', stand: s.frisch.aus_25000 / hoch, wert: geld(s.frisch.aus_25000), farbe: ROSA }]} />
      <label><span>Kosten je Aktie und Handel<b>{num(s.cent, 2)} Cent</b></span><input type="range" min={0} max={stufen.length - 1} step={1} value={i} aria-valuetext={`${num(s.cent, 2)} Cent`} onChange={(e) => setI(Number(e.target.value))} /></label>
    </div>
  )
}

/** Ein Handelstag: Kurs gegen Linie, gefärbt nach der Seite, auf der man gerade steht. */
export function Tagesbild({ kurs, linie }: { kurs: number[]; linie: number[] }) {
  const [svg, W] = useBreite(), H = 210, L = 46, R = W - 4, T = 10, B = H - 26, n = kurs.length, alle = [...kurs, ...linie], lo = Math.min(...alle), hi = Math.max(...alle)
  const X = (i: number) => L + (i / (n - 1)) * (R - L), Y = (v: number) => B - ((v - lo) / (hi - lo || 1)) * (B - T), p = (i: number) => `${X(i).toFixed(1)} ${Y(kurs[i]).toFixed(1)}`
  const st: { f: string; d: string }[] = []
  kurs.forEach((k, i) => { const f = k >= linie[i] ? BLAU : ROSA, l = st.at(-1); if (l && l.f === f) l.d += `L${p(i)}`; else { if (l) l.d += `L${p(i)}`; st.push({ f, d: `M${p(i)}` }) } })
  return (
    <div className="roentgen">
      <p className="legende"><span><i style={{ background: BLAU }} />Kurs über der Linie: Long</span><span><i style={{ background: ROSA }} />darunter: Short</span><span><i style={{ background: 'var(--ink)' }} />VWAP</span></p>
      <svg ref={svg} height={H} role="img" aria-label="Kurs und VWAP an einem Handelstag">
        {[0, .5, 1].map((t) => lo + t * (hi - lo)).map((v) => <g key={v}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{pct(v, 1)}</text></g>)}
        {['9:30', '12:00', '14:00', '16:00'].map((t, i) => <text key={t} x={X([0, 150, 270, 390][i] / 390 * (n - 1))} y={H - 6} textAnchor={i === 0 ? 'start' : i === 3 ? 'end' : 'middle'} fontSize="13" fill="var(--soft)">{t}</text>)}
        <path d={linie.map((v, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`).join('')} fill="none" stroke="var(--ink)" strokeWidth="1.5" />
        {st.map((s, i) => <path key={i} d={s.d} fill="none" stroke={s.f} strokeWidth="2.5" strokeLinejoin="round" />)}
      </svg>
    </div>
  )
}
