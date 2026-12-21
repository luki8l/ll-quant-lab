import { useEffect, useRef, useState } from 'react'
import { pct } from '../lib/fmt'

const p0 = (x: number) => (x === 1 ? '100\u00a0%' : pct(x, 0))

/** Einkommen in Kaufkraft je Jahr für einige Startjahre, 100 = erstes Jahr. */
export function Wege({ pfade }: { pfade: Record<string, number[]> }) {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(640)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 640)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const reihen = Object.entries(pfade), n = reihen[0][1].length - 1, H = 240, T = 18, B = H - 26, L = 46, R = W - 54
  const hoch = Math.max(1.2, ...reihen.flatMap(([, v]) => v)), X = (t: number) => L + (t / n) * (R - L), Y = (v: number) => B - (v / hoch) * (B - T)
  const schlimm = reihen.reduce((a, c) => (Math.min(...c[1]) < Math.min(...a[1]) ? c : a))[0]
  const marke: Record<string, number> = {}
  reihen.map(([j, v]) => [j, Y(v[n])] as const).sort((a, c) => a[1] - c[1]).reduce((vorher, [j, y]) => { const z = Math.max(y, vorher + 14); marke[j] = z; return z }, -Infinity)
  return (
    <svg ref={ref} className="streuung" height={H} role="img" aria-label={reihen.map(([j, v]) => `Start ${j}: tiefstes Einkommen ${p0(Math.min(...v))}`).join('. ')}>
      {[0, 0.5, 1, 1.5, 2, 2.5].filter((v) => v <= hoch).map((v) => <g key={v}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" strokeDasharray={v === 1 ? '5 4' : undefined} /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="12" fill="var(--soft)">{pct(v, 0)}</text></g>)}
      {[0, 10, 20, 30, 40].filter((t) => t <= n).map((t) => <text key={t} x={X(t)} y={H - 6} textAnchor="middle" fontSize="12" fill="var(--soft)">{t ? `${t} J.` : 'Start'}</text>)}
      {reihen.map(([j, v]) => <g key={j}><path d={v.map((y, t) => `${t ? 'L' : 'M'}${X(t).toFixed(1)} ${Y(y).toFixed(1)}`).join('')} fill="none" stroke={j === schlimm ? 'var(--ink)' : 'var(--past)'} strokeWidth={j === schlimm ? 2.5 : 1.5} /><text x={R + 6} y={marke[j] + 4} fontSize="12" fill={j === schlimm ? 'var(--ink)' : 'var(--soft)'}>{j}</text></g>)}
    </svg>
  )
}

