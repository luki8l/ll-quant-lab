import { useEffect, useRef, useState } from 'react'
import { MONATE, OFFEN } from '../lib/minifonds'
import { monthYear, num } from '../lib/fmt'

export interface Linie { name: string; farbe: string; werte: number[]; dick?: number }

/** Kurven mit verschlossenem Teil. `bis`: so viele Monate sind sichtbar. Die Skala richtet sich nur nach dem, was man schon sieht, damit sie nichts verrät. */
export function Vorhang({ linien, bis, label }: { linien: Linie[]; bis: number; label: string }) {
  const ref = useRef<SVGSVGElement>(null), [w, setW] = useState(0), [an, setAn] = useState<number | null>(null)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth ?? 0)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const H = Math.max(230, Math.min(330, w * 0.5)), L = 2, R = w - 4, T = 14, B = H - 26, n = MONATE.length
  const sicht = linien.flatMap((l) => l.werte.slice(0, bis + 1)), lo = Math.log(Math.min(...sicht)), hi = Math.log(Math.max(...sicht))
  const X = (i: number) => L + (i / n) * (R - L), Y = (v: number) => B - ((Math.log(v) - lo) / (hi - lo || 1)) * (B - T)
  const jahre = MONATE.map((m, i) => [m, i] as const).filter(([m]) => m.endsWith('-01') && Number(m.slice(0, 4)) % (w < 520 ? 4 : 2) === 0)
  const i = an == null ? bis : Math.min(bis, an), zu = X(Math.max(OFFEN, bis))
  const zeige = (e: React.PointerEvent) => setAn(Math.max(0, Math.min(n, Math.round(((e.clientX - ref.current!.getBoundingClientRect().left - L) / (R - L)) * n))))
  return (
    <div className="chart vorhang">
      <ul className="key">{linien.map((l) => <li key={l.name}><i style={{ background: l.farbe }} />{l.name}<b>{num(l.werte[i], 0)}</b></li>)}</ul>
      <svg ref={ref} height={H} role="img" aria-label={label} onPointerMove={zeige} onPointerDown={zeige} onPointerLeave={() => setAn(null)}>
        <defs><pattern id="streifen" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><rect width="9" height="9" fill="var(--wash)" /><rect width="3" height="9" fill="var(--line)" /></pattern></defs>
        {w > 0 && <>
          <line x1={L} x2={R} y1={B} y2={B} stroke="currentColor" opacity=".3" />
          {jahre.map(([m, k]) => X(k) > 16 && X(k) < R - 16 && <text key={m} x={X(k)} y={H - 7} textAnchor="middle" fontSize="13" fill="var(--soft)">{m.slice(0, 4)}</text>)}
          {linien.map((l) => <path key={l.name} d={l.werte.slice(0, bis + 1).map((v, k) => `${k ? 'L' : 'M'}${X(k).toFixed(1)} ${Y(v).toFixed(1)}`).join('')} fill="none" stroke={l.farbe} strokeWidth={l.dick ?? 2} strokeLinejoin="round" strokeLinecap="round" />).reverse()}
          {bis < n && <><rect x={zu} y={T - 8} width={Math.max(0, R - zu)} height={B - T + 8} fill="url(#streifen)" />{bis <= OFFEN && R - zu > 90 && <text x={(zu + R) / 2} y={(T + B) / 2} textAnchor="middle" fontSize="14" fontWeight="650" fill="var(--ink)" stroke="var(--wash)" strokeWidth="6" paintOrder="stroke">{w < 520 ? 'Noch zu' : 'Verschlossen, bis du dich festlegst'}</text>}</>}
          {bis >= OFFEN && <line x1={X(OFFEN)} x2={X(OFFEN)} y1={T - 8} y2={B} stroke="var(--ink)" strokeWidth="1.5" strokeDasharray="5 4" />}
          {linien.map((l) => <circle key={l.name} cx={X(i)} cy={Y(l.werte[i])} r="4.5" fill={l.farbe} stroke="var(--under)" strokeWidth="2" />)}
        </>}
      </svg>
      <p className="when">{i === 0 ? 'Start mit 100 Dollar' : `Ende ${monthYear(`${MONATE[i - 1]}-01`)}, aus 100 Dollar, nach Kosten`}</p>
    </div>
  )
}
