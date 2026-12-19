import { useEffect, useRef, useState } from 'react'
import { num } from '../lib/fmt'

export interface Line { name: string; color: string; values: (number | null)[]; width?: number }
interface Props { lines: Line[]; labelAt: (i: number) => string; yearAt: (i: number) => number; cut?: { i: number; label: string }; cursor?: number; onPick?: (i: number) => void; height?: number; label: string }

/** Logarithmische Linien, direkt beschriftet, mit Fadenkreuz. */
export function LineChart({ lines, labelAt, yearAt, cut, cursor, onPick, height = 260, label }: Props) {
  const ref = useRef<SVGSVGElement>(null), [w, setW] = useState(0), [hover, setHover] = useState<number | null>(null)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth ?? 0)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const n = lines[0].values.length, L = 2, R = w - 4, T = 14, B = height - 26
  const all = lines.flatMap((l) => l.values.filter((v): v is number => v != null).map(Math.log))
  const lo = Math.min(...all), hi = Math.max(...all)
  const X = (i: number) => L + (i / (n - 1)) * (R - L), Y = (v: number) => B - ((Math.log(v) - lo) / (hi - lo || 1)) * (B - T)
  const path = (v: (number | null)[]) => { let d = '', pen = false; v.forEach((y, i) => { if (y == null) { pen = false; return } d += `${pen ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(y).toFixed(1)}`; pen = true }); return d }
  const years: number[] = []
  for (let i = 1, last = -99; i < n; i++) if (yearAt(i) !== yearAt(i - 1) && yearAt(i) % 5 === 0 && X(i) - last > 48 && X(i) > 18 && X(i) < w - 18) { years.push(i); last = X(i) }
  const at = hover ?? cursor
  const pick = (e: React.PointerEvent) => { const i = Math.round(((e.clientX - ref.current!.getBoundingClientRect().left - L) / (R - L)) * (n - 1)); const c = Math.max(0, Math.min(n - 1, i)); setHover(c); if (e.buttons) onPick?.(c) }
  return (
    <div className="chart">
      <ul className="key">{lines.map((l) => { const v = at != null ? l.values[at] : l.values.at(-1); return <li key={l.name}><i style={{ background: l.color }} />{l.name}<b>{v == null ? 'noch nicht gestartet' : num(v, 0)}</b></li> })}</ul>
      <svg ref={ref} height={height} role="img" aria-label={label} onPointerMove={pick} onPointerDown={pick} onPointerLeave={() => setHover(null)}>
        {w > 0 && <>
          <line x1={L} x2={R} y1={B} y2={B} stroke="currentColor" opacity=".3" />
          {years.map((i) => <text key={i} x={X(i)} y={height - 7} textAnchor="middle" fontSize="13" fill="currentColor" opacity=".7">{yearAt(i)}</text>)}
          {cut && <><rect x={L} y={T} width={Math.max(0, X(cut.i) - L)} height={B - T} fill="currentColor" opacity=".06" /><text x={X(cut.i) > w * 0.6 ? X(cut.i) - 6 : X(cut.i) + 6} y={T + 10} textAnchor={X(cut.i) > w * 0.6 ? 'end' : 'start'} fontSize="13" fill="currentColor" opacity=".75">{cut.label}</text><line x1={X(cut.i)} x2={X(cut.i)} y1={T} y2={B} stroke="currentColor" opacity=".35" /></>}
          {lines.map((l) => <path key={l.name} d={path(l.values)} fill="none" stroke={l.color} strokeWidth={l.width ?? 2} strokeLinejoin="round" strokeLinecap="round" />).reverse()}
          {at != null && <g><line x1={X(at)} x2={X(at)} y1={T} y2={B} stroke="currentColor" strokeWidth="1.5" />{lines.map((l) => l.values[at] != null && <circle key={l.name} cx={X(at)} cy={Y(l.values[at]!)} r="4.5" fill={l.color} stroke="var(--under)" strokeWidth="2" />)}</g>}
        </>}
      </svg>
      <p className="when">{at != null ? labelAt(at) : labelAt(n - 1)}</p>
    </div>
  )
}
