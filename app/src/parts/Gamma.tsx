import { useEffect, useRef, useState } from 'react'
import { num } from '../lib/fmt'
import { Glaeser, GRUEN, ROSA } from './Bilder'

/** Gamma eines Tages: Balken je Strike (Calls nach oben, Puts nach unten), Linie GEX über dem möglichen Kurs, Regler zum Verschieben. */
export interface Tag { x: number[]; gex: number[]; strikes: number[]; calls: number[]; puts: number[]; kippunkt: number | null; tag: number; danach: number }
const vz = (x: number, d = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${num(Math.abs(x) * 100, d)}\u00a0%`

function breite(ref: React.RefObject<SVGSVGElement | null>) {
  const [w, setW] = useState(520)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 520)); ro.observe(ref.current!); return () => ro.disconnect() }, [ref])
  return w
}

export function GammaTag({ t, gross }: { t: Tag; gross: number }) {
  const svg = useRef<SVGSVGElement>(null), W = breite(svg), H = 270, L = 8, R = W - 8, T = 24, B = H - 46, M = (T + B) / 2
  const start = t.x.reduce((b, x, i) => (Math.abs(x - t.tag) < Math.abs(t.x[b] - t.tag) ? i : b), 0)
  const [i, setI] = useState(start)
  useEffect(() => setI(start), [start])
  const X = (x: number) => L + ((x - t.x[0]) / (t.x.at(-1)! - t.x[0])) * (R - L), Y = (g: number) => M - (g / gross) * (M - T)
  const hoch = Math.max(1e-9, ...t.calls, ...t.puts.map(Math.abs)), Yb = (g: number) => M - (g / hoch) * (M - T) * 0.9
  const balken = Math.max(3, ((R - L) / t.strikes.length) * 0.62), g = t.gex[i]
  const linie = t.x.map((x, j) => `${j ? 'L' : 'M'}${X(x).toFixed(1)} ${Y(Math.max(-gross, Math.min(gross, t.gex[j]))).toFixed(1)}`).join('')
  const wann = g < 0 ? 'mit dem Markt' : 'gegen den Markt'
  return (
    <div className="gx">
      <svg ref={svg} height={H} role="img" aria-label="Gamma der Optionshändler je Strike und über dem möglichen Kurs">
        <line x1={L} x2={R} y1={M} y2={M} stroke="var(--line)" />
        {t.strikes.map((s, j) => <g key={s}>
          <rect x={X(s) - balken / 2} width={balken} y={Yb(t.calls[j])} height={Math.max(0, M - Yb(t.calls[j]))} rx="2" fill={GRUEN} opacity=".55" />
          <rect x={X(s) - balken / 2} width={balken} y={M} height={Math.max(0, Yb(t.puts[j]) - M)} rx="2" fill={ROSA} opacity=".55" />
        </g>)}
        <path d={linie} fill="none" stroke="var(--ink)" strokeWidth="2.5" strokeLinejoin="round" />
        {t.kippunkt != null && Math.abs(t.kippunkt) <= 0.1 && <g><line x1={X(t.kippunkt)} x2={X(t.kippunkt)} y1={T} y2={B} stroke="var(--ink)" strokeDasharray="4 4" opacity=".6" /><text x={X(t.kippunkt) + (X(t.kippunkt) > W * 0.7 ? -5 : 5)} y={T + 10} textAnchor={X(t.kippunkt) > W * 0.7 ? 'end' : 'start'} fontSize="12" fill="var(--soft)">Kipppunkt</text></g>}
        <line x1={X(0)} x2={X(0)} y1={T} y2={B} stroke="var(--soft)" opacity=".5" />
        <circle cx={X(t.x[i])} cy={Y(Math.max(-gross, Math.min(gross, g)))} r="7" fill={g < 0 ? ROSA : GRUEN} stroke="var(--bg)" strokeWidth="2" />
        {[-0.1, -0.05, 0, 0.05, 0.1].map((x) => <text key={x} x={X(x)} y={H - 8} textAnchor={x < -0.09 ? 'start' : x > 0.09 ? 'end' : 'middle'} fontSize="13" fill="var(--soft)">{x === 0 ? 'Vortag' : vz(x, 0)}</text>)}
        <text x={L + 2} y={14} fontSize="12" fill="var(--soft)">↑ Händler bremsen</text>
        <text x={L + 2} y={B + 16} fontSize="12" fill="var(--soft)">↓ Händler schieben</text>
      </svg>
      <div className="stufen taps" style={{ '--c': g < 0 ? ROSA : GRUEN } as React.CSSProperties}>
        <label><span>Kurs gegen den Vortag<b>{vz(t.x[i])}</b></span><input type="range" min={0} max={t.x.length - 1} step={1} value={i} aria-valuetext={vz(t.x[i])} onChange={(e) => setI(Number(e.target.value))} /></label>
      </div>
      <Glaeser liste={[{ name: `Dollar, die Händler je 1\u00a0% ${wann} handeln`, stand: Math.min(1, Math.abs(g) / gross), wert: `${num(Math.abs(g), 1)} Mrd.`, farbe: g < 0 ? ROSA : GRUEN }]} />
      <p className="note lage">Steht SPY {vz(t.x[i])} gegen den Vortag, müssen die Händler bei jedem weiteren Prozent nach unten rund {num(Math.abs(g), 1)} Mrd. Dollar {g < 0 ? 'verkaufen' : 'kaufen'}, nach oben {g < 0 ? 'kaufen' : 'verkaufen'}. {g < 0 ? 'Sie schieben also in die Richtung, in die es ohnehin geht.' : 'Sie bremsen also.'} Um 15:29 Uhr stand SPY {vz(t.tag)}, bis zum Schluss kamen {vz(t.danach, 2)} dazu.</p>
    </div>
  )
}

/** Mittlerer Weg in Basispunkten über Minuten, mehrere Linien. */
export function Weg({ minuten, linien, label, marke, zeig = (v) => `${num(v, 1)}\u00a0bp` }: { minuten: string[]; linien: [string, string, number[]][]; label: string; marke?: number; zeig?: (v: number) => string }) {
  const svg = useRef<SVGSVGElement>(null), W = breite(svg), H = 220, L = 40, R = W - 10, T = 12, B = H - 28
  const alle = linien.flatMap((l) => l[2]), lo = Math.min(0, ...alle), hi = Math.max(0, ...alle), n = minuten.length
  const X = (j: number) => L + (j / (n - 1)) * (R - L), Y = (v: number) => B - ((v - lo) / (hi - lo || 1)) * (B - T)
  const stufen = [lo, (lo + hi) / 2, hi]
  return (
    <div className="gx">
      <ul className="key">{linien.map(([n2, c, v]) => <li key={n2}><i style={{ background: c }} />{n2}<b>{zeig(v.at(-1)!)}</b></li>)}</ul>
      <svg ref={svg} height={H} role="img" aria-label={label}>
        {stufen.map((s) => <g key={s}><line x1={L} x2={R} y1={Y(s)} y2={Y(s)} stroke="var(--line)" /><text x={L - 6} y={Y(s) + 4} textAnchor="end" fontSize="12" fill="var(--soft)">{num(s, 1)}</text></g>)}
        <line x1={L} x2={R} y1={Y(0)} y2={Y(0)} stroke="var(--soft)" opacity=".6" />
        {marke != null && <line x1={X(marke)} x2={X(marke)} y1={T} y2={B} stroke="var(--ink)" strokeDasharray="4 4" opacity=".5" />}
        {linien.map(([n2, c, v]) => <path key={n2} d={v.map((y, j) => `${j ? 'L' : 'M'}${X(j).toFixed(1)} ${Y(y).toFixed(1)}`).join('')} fill="none" stroke={c} strokeWidth="2.5" strokeLinejoin="round" />)}
        {minuten.map((m, j) => j % Math.round((n - 1) / 4) === 0 && <text key={m} x={X(j)} y={H - 8} textAnchor={j === 0 ? 'start' : j === n - 1 ? 'end' : 'middle'} fontSize="13" fill="var(--soft)">{m}</text>)}
      </svg>
    </div>
  )
}
