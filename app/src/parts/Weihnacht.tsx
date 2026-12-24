import { useEffect, useRef, useState } from 'react'
import { num, pct } from '../lib/fmt'
import { BLAU, GELB, ROSA } from './Bilder'

function useBreite() {
  const svg = useRef<SVGSVGElement>(null), [W, setW] = useState(520)
  useEffect(() => { const ro = new ResizeObserver(() => setW(svg.current?.clientWidth || 520)); ro.observe(svg.current!); return () => ro.disconnect() }, [])
  return [svg, W] as const
}
const mit = (x: number, d = 1) => `${x > 0 ? '+' : ''}${pct(x, d)}`

/** Säulen über und unter der Nulllinie. Antippen zeigt den Wert. */
export function Saeulen({ werte, label, start, text, jede = 1 }: { werte: { name: string; wert: number; farbe?: string }[]; label: string; start: number; text: (i: number) => string; jede?: number }) {
  const [svg, W] = useBreite(), [an, setAn] = useState(start)
  const H = 230, L = 40, R = W - 4, T = 10, B = H - 26, n = werte.length, hi = Math.ceil(Math.max(...werte.map((w) => w.wert), 0) * 50) / 50, lo = Math.floor(Math.min(...werte.map((w) => w.wert), 0) * 50) / 50
  const Y = (v: number) => B - ((v - lo) / (hi - lo)) * (B - T), s = (R - L) / n, schritt = hi - lo > .09 ? .04 : .02
  const waehle = (e: React.PointerEvent) => { const r = svg.current!.getBoundingClientRect(); setAn(Math.max(0, Math.min(n - 1, Math.floor((e.clientX - r.left - L) / s)))) }
  return (
    <div className="wolke">
      <svg ref={svg} height={H} role="img" aria-label={label} onPointerMove={(e) => (e.pointerType === 'mouse' || e.buttons) && waehle(e)} onPointerDown={waehle}>
        {Array.from({ length: Math.round((hi - lo) / schritt) + 1 }, (_, i) => Math.ceil(lo / schritt - 1e-9) * schritt + i * schritt).filter((v) => v <= hi + 1e-9).map((v) => <g key={v.toFixed(3)}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke={Math.abs(v) < 1e-9 ? 'var(--ink)' : 'var(--line)'} /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{num(v * 100, 0)}&nbsp;%</text></g>)}
        {werte.map((w, i) => <rect key={w.name} x={L + i * s + 1} width={Math.max(1, s - 2)} y={Math.min(Y(0), Y(w.wert))} height={Math.max(1.5, Math.abs(Y(w.wert) - Y(0)))} rx={Math.min(3, s / 5)} fill={w.farbe ?? BLAU} opacity={i === an ? 1 : .62} />)}
        {werte.map((w, i) => (i % jede === 0 ? <text key={w.name} x={L + (i + .5) * s} y={H - 6} textAnchor={i === n - 1 && jede > 1 ? 'end' : 'middle'} dx={i === n - 1 && jede > 1 ? s / 2 : 0} fontSize="12" fill="var(--soft)">{w.name}</text> : null))}
      </svg>
      <p className="when">{text(an)}</p>
    </div>
  )
}

interface Schritt { tag: number; alle: number; nach_minus: number; jetzt: number | null }
/** Preis gegen Fondsvermögen rund um Weihnachten, Kauftag = 0. Regler und Zeiger zeigen denselben Tag. */
export function WegUmWeihnachten({ weg, jahre, nachMinus }: { weg: Schritt[]; jahre: number; nachMinus: number }) {
  const [svg, W] = useBreite(), [an, setAn] = useState(weg.length - 1)
  const H = 300, L = 40, R = W - 6, T = 14, B = H - 28, n = weg.length, X = (i: number) => L + (i / (n - 1)) * (R - L)
  const alle = weg.flatMap((w) => [w.alle, w.nach_minus, w.jetzt ?? 0]), lo = Math.floor(Math.min(...alle) * 100) / 100, hi = Math.ceil(Math.max(...alle) * 100) / 100, Y = (v: number) => B - ((v - lo) / (hi - lo)) * (B - T)
  const linie = (f: (w: Schritt) => number | null) => weg.map((w, i) => [i, f(w)] as const).filter((p) => p[1] != null).map(([i, v], z) => `${z ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v!).toFixed(1)}`).join('')
  const null_ = weg.findIndex((w) => w.tag === 0), w = weg[an], ende = weg.findIndex((x) => x.tag === 24)
  const waehle = (e: React.PointerEvent) => { const r = svg.current!.getBoundingClientRect(); setAn(Math.max(0, Math.min(n - 1, Math.round(((e.clientX - r.left - L) / (R - L)) * (n - 1))))) }
  const wann = w.tag === 0 ? 'Weihnachten, Kauftag' : `${Math.abs(w.tag)} Handelstage ${w.tag < 0 ? 'vor' : 'nach'} Weihnachten`
  return (
    <div className="zwilling">
      <p className="legende"><span><i style={{ background: BLAU }} />Schnitt aus {jahre} Jahren</span><span><i style={{ background: GELB }} />Schnitt nach {nachMinus} schlechten Jahren</span><span><i style={{ background: ROSA }} />2026 bis heute</span></p>
      <svg ref={svg} height={H} role="img" aria-label="Preis der Fonds gemessen an ihrem Vermögen, von 60 Handelstagen vor bis 45 nach Weihnachten" onPointerMove={(e) => (e.pointerType === 'mouse' || e.buttons) && waehle(e)} onPointerDown={waehle}>
        {ende > 0 && <rect x={X(null_)} width={X(ende) - X(null_)} y={T} height={B - T} fill="var(--ink)" opacity=".07" />}
        {Array.from({ length: Math.round((hi - lo) * 100) + 1 }, (_, i) => lo + i / 100).filter((_, i, a) => a.length < 8 || i % 2 === 0).map((v) => <g key={v.toFixed(3)}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke={Math.abs(v) < 1e-9 ? 'var(--ink)' : 'var(--line)'} /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{num(v * 100, 0)}&nbsp;%</text></g>)}
        <text x={X(null_)} y={H - 6} textAnchor="middle" fontSize="13" fill="var(--soft)">Weihnachten</text><text x={L} y={H - 6} fontSize="13" fill="var(--soft)">Ende Sept.</text><text x={R} y={H - 6} textAnchor="end" fontSize="13" fill="var(--soft)">Ende Feb.</text>
        <path d={linie((x) => x.alle)} fill="none" stroke={BLAU} strokeWidth="2.5" strokeLinejoin="round" /><path d={linie((x) => x.nach_minus)} fill="none" stroke={GELB} strokeWidth="2.5" strokeLinejoin="round" /><path d={linie((x) => x.jetzt)} fill="none" stroke={ROSA} strokeWidth="1.6" strokeLinejoin="round" />
        <line x1={X(an)} x2={X(an)} y1={T} y2={B} stroke="var(--ink)" strokeWidth="1.5" />
        {([[w.alle, BLAU], [w.nach_minus, GELB], [w.jetzt, ROSA]] as const).map(([v, f]) => v != null && <circle key={f} cx={X(an)} cy={Y(v)} r="5" fill={f} stroke="var(--bg)" strokeWidth="2" />)}
      </svg>
      <p className="when">{wann}: im Schnitt {mit(w.alle)}, nach schlechten Jahren {mit(w.nach_minus)}{w.jetzt != null ? `, dieses Jahr ${mit(w.jetzt)}` : ''}.</p>
    </div>
  )
}
