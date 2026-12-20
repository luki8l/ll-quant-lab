import { useEffect, useRef, useState } from 'react'
import { num, pct } from '../lib/fmt'
import { BOTTOM, drawGlass, type Shape, Slosh, TOP } from '../lib/glass'
import { useGlass } from '../lib/useGlass'
import { LineChart } from './LineChart'

export const BLAU = 'var(--blue)', GRAU = 'var(--past)', GRUEN = 'var(--green)', GELB = 'var(--amber)', ROSA = 'var(--pink)'

/** Waagrechte Balken um eine Nulllinie. */
export function Balken({ reihen, von, bis, zeig = (x) => pct(x) }: { reihen: { name: string; wert: number; farbe?: string; notiz?: string }[]; von?: number; bis?: number; zeig?: (x: number) => string }) {
  const lo = von ?? Math.min(0, ...reihen.map((r) => r.wert)), hi = bis ?? Math.max(0, ...reihen.map((r) => r.wert)), at = (x: number) => ((Math.max(lo, Math.min(hi, x)) - lo) / (hi - lo || 1)) * 100
  return (
    <ul className="balken">{reihen.map((r) => {
      const a = at(0), b = at(r.wert)
      return <li key={r.name}><span>{r.name}<b>{zeig(r.wert)}</b></span><div><i style={{ left: `${Math.min(a, b)}%`, width: `${Math.max(0.6, Math.abs(b - a))}%`, background: r.farbe ?? BLAU }} />{lo < 0 && <em style={{ left: `${a}%` }} />}</div>{r.notiz && <small>{r.notiz}</small>}</li>
    })}</ul>
  )
}

interface Reihen { start: string; reihen: Record<string, (number | null)[]> }
/** Monatskurven, 100 zum Start. linien: Schlüssel, Name, Farbe. */
export function Kurve({ k, linien, ab, label, hoehe }: { k: Reihen; linien: [string, string, string][]; ab?: [string, string]; label: string; hoehe?: number }) {
  const [y, m] = k.start.split('-').map(Number), ym = (i: number) => { const t = m - 1 + i; return [y + Math.floor(t / 12), (t % 12) + 1] }
  const cut = ab ? (Number(ab[0].slice(0, 4)) - y) * 12 + Number(ab[0].slice(5, 7)) - m : 0
  return <LineChart label={label} height={hoehe} lines={linien.map(([s, name, color], i) => ({ name, color, values: k.reihen[s], width: i ? 2 : 3 }))} yearAt={(i) => ym(i)[0]} labelAt={(i) => `${String(ym(i)[1]).padStart(2, '0')}/${ym(i)[0]}, 100 zum Start, logarithmisch`} cut={ab && cut > 2 ? { i: cut, label: ab[1] } : undefined} />
}

/** Schieberegler über feste, vorher gerechnete Stufen. */
export function Stufen<T>({ name, stufen, zeig, start, kind, farbe }: { name: string; stufen: T[]; zeig: (t: T) => string; start: number; kind: (t: T) => React.ReactNode; farbe?: string }) {
  const [i, setI] = useState(start)
  return (
    <div className="stufen taps" style={{ '--c': farbe ?? BLAU } as React.CSSProperties}>
      <label><span>{name}<b>{zeig(stufen[i])}</b></span><input type="range" min={0} max={stufen.length - 1} step={1} value={i} aria-valuetext={zeig(stufen[i])} onChange={(e) => setI(Number(e.target.value))} /></label>
      {kind(stufen[i])}
    </div>
  )
}

export const Zahlen = ({ liste }: { liste: [string, string][] }) => <dl className="big">{liste.map(([a, b]) => <div key={a}><dt>{a}</dt><dd>{b}</dd></div>)}</dl>

/** Gläser nebeneinander, Füllstand 0 bis 1. strich: gestrichelte Marke quer über alle Gläser. */
export function Glaeser({ liste, form = 'becher', strich }: { liste: { name: string; stand: number; wert: string; farbe?: string }[]; form?: Shape; strich?: number }) {
  const sl = useRef(liste.map(() => new Slosh(0)))
  const ref = useGlass((c, W, H, phase, calm, css) => {
    const n = liste.length, k = Math.min((H - 14) / 146, (W / n) * 0.9 / 100), y = H - 7 - BOTTOM * k, farbe = (f?: string) => css((f ?? BLAU).replace('var(', '').replace(')', ''))
    liste.forEach((g, i) => { const f = sl.current[i]; f.step(Math.max(0.004, g.stand), calm); drawGlass(c, form, f.level, [{ color: farbe(g.farbe), share: 1 }], { x: (W * (i + 0.5)) / n, y, scale: k, ink: css('--ink'), soft: css('--soft'), phase: phase + i * 2, amp: f.amp * 0.7, bubbles: calm ? 0 : 4 }) })
    if (strich != null) { const z = y + (BOTTOM - strich * (BOTTOM - TOP)) * k; c.strokeStyle = css('--ink'); c.lineWidth = 1.5; c.setLineDash([5, 4]); c.beginPath(); c.moveTo(0, z); c.lineTo(W, z); c.stroke(); c.setLineDash([]) }
    c.fillStyle = css('--ink'); c.fillRect(0, H - 6, W, 6)
  })
  return (
    <div className={liste.length > 4 ? 'reihe viele' : 'reihe'}>
      <canvas ref={ref} role="img" aria-label={liste.map((g) => `${g.name}: ${g.wert}`).join(', ')} />
      <ul style={{ gridTemplateColumns: `repeat(${liste.length}, minmax(0, 1fr))` }}>{liste.map((g) => <li key={g.name}><b>{g.wert}</b>{g.name}</li>)}</ul>
    </div>
  )
}

/** Punktwolke mit zwei Achsen. Diagonale oder Nulllinien als Hilfe. */
export function Wolke({ punkte, x, y, diagonale, label, hoehe = 300 }: { punkte: { x: number; y: number; farbe?: string; name?: string }[]; x: [number, number, string, (v: number) => string]; y: [number, number, string, (v: number) => string]; diagonale?: boolean; label: string; hoehe?: number }) {
  const [an, setAn] = useState<number | null>(null), svg = useRef<SVGSVGElement>(null), [W, setW] = useState(520), L = 46, R = W - 20, T = 12, B = hoehe - 40
  useEffect(() => { const ro = new ResizeObserver(() => setW(svg.current?.clientWidth || 520)); ro.observe(svg.current!); return () => ro.disconnect() }, [])
  const X = (v: number) => L + ((Math.max(x[0], Math.min(x[1], v)) - x[0]) / (x[1] - x[0])) * (R - L), Y = (v: number) => B - ((Math.max(y[0], Math.min(y[1], v)) - y[0]) / (y[1] - y[0])) * (B - T)
  const ticks = (a: number, b: number) => [0, 0.25, 0.5, 0.75, 1].map((t) => a + t * (b - a)), p = an == null ? null : punkte[an]
  const naechster = (e: React.PointerEvent<SVGSVGElement>) => { const r = e.currentTarget.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * W, py = ((e.clientY - r.top) / r.height) * hoehe; let b = -1, d = 900; punkte.forEach((q, i) => { const s = (X(q.x) - px) ** 2 + (Y(q.y) - py) ** 2; if (s < d) { d = s; b = i } }); setAn(b < 0 ? null : b) }
  return (
    <div className="wolke">
      <svg ref={svg} height={hoehe} role="img" aria-label={label} onPointerMove={naechster} onPointerDown={naechster} onPointerLeave={() => setAn(null)}>
        {ticks(x[0], x[1]).map((t) => <g key={t}><line x1={X(t)} x2={X(t)} y1={T} y2={B} stroke="var(--line)" /><text x={X(t)} y={B + 17} textAnchor="middle" fontSize="13" fill="var(--soft)">{x[3](t)}</text></g>)}
        {ticks(y[0], y[1]).map((t) => <g key={t}><line x1={L} x2={R} y1={Y(t)} y2={Y(t)} stroke="var(--line)" /><text x={L - 6} y={Y(t) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{y[3](t)}</text></g>)}
        <text x={(L + R) / 2} y={hoehe - 4} textAnchor="middle" fontSize="13" fill="var(--soft)">{x[2]}</text>
        {diagonale && <line x1={X(Math.max(x[0], y[0]))} y1={Y(Math.max(x[0], y[0]))} x2={X(Math.min(x[1], y[1]))} y2={Y(Math.min(x[1], y[1]))} stroke="var(--ink)" strokeWidth="1.5" strokeDasharray="5 4" />}
        {punkte.map((q, i) => <circle key={i} cx={X(q.x)} cy={Y(q.y)} r={i === an ? 8 : 5.5} fill={q.farbe ?? BLAU} stroke="var(--bg)" strokeWidth="1.5" />)}
      </svg>
      <p className="when">{p ? `${p.name ?? ''} ${x[2]}: ${x[3](p.x)}, ${y[2]}: ${y[3](p.y)}` : `Senkrecht: ${y[2]}`}</p>
    </div>
  )
}

/** Umschalter. */
export function Wahl<T extends string>({ name, werte, an, setzen }: { name: string; werte: [T, string][]; an: T; setzen: (t: T) => void }) {
  return <div className="chips" role="group" aria-label={name}>{werte.map(([k, n]) => <button key={k} aria-pressed={k === an} onClick={() => setzen(k)}>{n}</button>)}</div>
}
export const bp = (x: number) => `${num(x * 10000, 1)} Basispunkte`
