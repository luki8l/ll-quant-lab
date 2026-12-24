import { useEffect, useRef, useState } from 'react'
import { BLAU, GRUEN, ROSA, Wahl } from './Bilder'

const WEGE = {
  runter: { knopf: 'Erst runter, dann Ausbruch', p: [[0, 99.55], [.16, 99.7], [.38, 98.85], [.62, 99.6], [.74, 100], [.88, 100.75], [1, 100.5]], kauf: [.74, 100], stopp: null, text: 'Der Stopp liegt noch gar nicht im Markt, als der Kurs unten ist. Erst danach wird gekauft. Du bist drin und noch im Spiel.' },
  hoch: { knopf: 'Erst Ausbruch, dann runter', p: [[0, 99.55], [.1, 99.75], [.18, 100], [.32, 100.75], [.5, 99.8], [.58, 99], [.66, 98.85], [.84, 99.8], [1, 100.5]], kauf: [.18, 100], stopp: [.58, 99], text: 'Du kaufst beim Ausbruch, der Kurs dreht und holt deinen Stopp. Du bist raus und hast verloren, was du riskiert hast. Den Anstieg danach verpasst du.' },
} as const

/** Dieselbe Minutenkerze, zwei mögliche Wege. Zeigt, warum Minutenkurse bei engen Stopps nicht reichen. */
export function EineMinute() {
  const [an, setAn] = useState<keyof typeof WEGE>('runter'), svg = useRef<SVGSVGElement>(null), [W, setW] = useState(340), w = WEGE[an]
  useEffect(() => { const ro = new ResizeObserver(() => setW(svg.current?.clientWidth || 340)); ro.observe(svg.current!); return () => ro.disconnect() }, [])
  const H = 250, T = 16, B = H - 30, Y = (v: number) => B - ((v - 98.6) / 2.4) * (B - T), K = Math.max(34, W * .11), A = K + Math.max(54, W * .16), E = W - 6, X = (t: number) => A + t * (E - A)
  return (
    <div className="roentgen">
      <Wahl name="Was kam zuerst?" werte={(Object.keys(WEGE) as (keyof typeof WEGE)[]).map((k) => [k, WEGE[k].knopf])} an={an} setzen={setAn} />
      <svg ref={svg} height={H} role="img" aria-label={`Eine Minutenkerze und ein möglicher Weg darin: ${w.knopf}. ${w.text}`}>
        {([[100, 'Ausbruch', BLAU], [99, 'Stopp', ROSA]] as const).map(([v, n, f]) => <g key={n}><line x1={0} x2={W} y1={Y(v)} y2={Y(v)} stroke={f} strokeDasharray="5 4" /><text x={K + 18} y={v === 100 ? Y(v) - 7 : Y(v) + 16} fontSize="13" fontWeight="600" fill="var(--ink)">{n}</text></g>)}
        <line x1={K} x2={K} y1={Y(100.75)} y2={Y(98.85)} stroke="var(--ink)" strokeWidth="2" />
        <rect x={K - 11} width={22} y={Y(100.5)} height={Y(99.55) - Y(100.5)} rx={3} fill={GRUEN} stroke="var(--ink)" strokeWidth="1.5" />
        <text x={K} y={H - 8} textAnchor="middle" fontSize="13" fill="var(--soft)">Die Kerze</text>
        <text x={(A + E) / 2} y={H - 8} textAnchor="middle" fontSize="13" fill="var(--soft)">Was in der Minute passiert ist</text>
        <path d={w.p.map(([t, v], i) => `${i ? 'L' : 'M'}${X(t).toFixed(1)} ${Y(v).toFixed(1)}`).join('')} fill="none" stroke="var(--ink)" strokeWidth="2.5" strokeLinejoin="round" />
        <circle cx={X(w.kauf[0])} cy={Y(w.kauf[1])} r={7} fill={BLAU} stroke="var(--bg)" strokeWidth="2" /><text x={X(w.kauf[0]) + 9} y={Y(w.kauf[1]) + 18} fontSize="13" fontWeight="600" fill="var(--ink)">Kauf</text>
        {w.stopp && <><circle cx={X(w.stopp[0])} cy={Y(w.stopp[1])} r={7} fill={ROSA} stroke="var(--bg)" strokeWidth="2" /><text x={X(w.stopp[0]) - 10} y={Y(w.stopp[1]) + 18} textAnchor="end" fontSize="13" fontWeight="600" fill="var(--ink)">Raus</text></>}
      </svg>
      <p className="when" aria-live="polite">{w.text}</p>
    </div>
  )
}
