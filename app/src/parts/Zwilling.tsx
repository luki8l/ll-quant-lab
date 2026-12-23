import { useEffect, useRef, useState } from 'react'
import { day, num, pct } from '../lib/fmt'
import { BLAU, GELB, Glaeser } from './Bilder'

/** Tag, Aufschlag jetzt, üblicher Aufschlag, Anteil in der ersten Aktie. */
type Woche = [string, number, number, number]
interface Wechsel { tag: string; in: string; luecke: number; mehr: number; offen: boolean }

/** Zwei Aktien einer Firma im Zeitverlauf: wie viel die eine mehr kostet, was üblich ist und welche man gerade hält. */
export function Zwilling({ wochen, wechsel, a, b, stueck }: { wochen: Woche[]; wechsel: Wechsel[]; a: string; b: string; stueck: string }) {
  const svg = useRef<SVGSVGElement>(null), [W, setW] = useState(520), [an, setAn] = useState(wochen.length - 1), [laeuft, setLaeuft] = useState(false)
  useEffect(() => { const ro = new ResizeObserver(() => setW(svg.current?.clientWidth || 520)); ro.observe(svg.current!); return () => ro.disconnect() }, [])
  useEffect(() => {
    if (!laeuft) return
    const t = setInterval(() => setAn((i) => { if (i >= wochen.length - 1) { setLaeuft(false); return i } return Math.min(wochen.length - 1, i + 2) }), 45)
    return () => clearInterval(t)
  }, [laeuft, wochen.length])
  const H = 280, L = 42, R = W - 6, T = 10, B = H - 28, n = wochen.length
  const werte = wochen.flatMap((w) => [w[1], w[2] + .02, w[2] - .02]), lo = Math.floor(Math.min(...werte) * 20) / 20, hi = Math.ceil(Math.max(...werte) * 20) / 20
  const X = (i: number) => L + (i / (n - 1)) * (R - L), Y = (v: number) => B - ((v - lo) / (hi - lo)) * (B - T)
  const band = `M${wochen.map((w, i) => `${X(i).toFixed(1)} ${Y(w[2] + .02).toFixed(1)}`).join('L')}L${wochen.map((w, i) => `${X(i).toFixed(1)} ${Y(w[2] - .02).toFixed(1)}`).reverse().join('L')}Z`
  const farbe = (g: number) => (g === 1 ? BLAU : g === 0 ? GELB : 'var(--past)')
  const stuecke: { g: number; d: string }[] = []
  wochen.forEach((w, i) => { const p = `${X(i).toFixed(1)} ${Y(w[1]).toFixed(1)}`, s = stuecke.at(-1); if (s && s.g === w[3]) s.d += `L${p}`; else { if (s) s.d += `L${p}`; stuecke.push({ g: w[3], d: `M${p}` }) } })
  const jahre = wochen.map((w, i) => [Number(w[0].slice(0, 4)), i] as const).filter(([j, i]) => i > 0 && j !== Number(wochen[i - 1][0].slice(0, 4)) && j % 3 === 0 && X(i) < R - 16)
  const w = wochen[an], fertig = wechsel.filter((_, i) => (wechsel[i + 1]?.tag ?? '9') <= w[0]), gut = fertig.filter((x) => x.mehr > 0).length
  const waehle = (e: React.PointerEvent) => { const r = svg.current!.getBoundingClientRect(); setLaeuft(false); setAn(Math.max(0, Math.min(n - 1, Math.round(((e.clientX - r.left - L) / (R - L)) * (n - 1))))) }
  return (
    <div className="zwilling">
      <Glaeser liste={[{ name: a, stand: w[3], wert: pct(w[3], 0), farbe: BLAU }, { name: b, stand: 1 - w[3], wert: pct(1 - w[3], 0), farbe: GELB }]} />
      <svg ref={svg} height={H} role="img" aria-label={`Aufschlag der ${a} auf ${stueck}, 2011 bis heute, mit ${wechsel.length} Wechseln`} onPointerMove={(e) => (e.pointerType === 'mouse' || e.buttons) && waehle(e)} onPointerDown={waehle}>
        {[-3, -2, -1, 0, 1, 2, 3, 4, 5].map((z) => z / 10).filter((v) => v >= lo && v <= hi).map((v) => <g key={v}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{num(v * 100, 0)}&nbsp;%</text></g>)}
        {jahre.map(([j, i]) => <text key={j} x={X(i)} y={H - 6} textAnchor="middle" fontSize="13" fill="var(--soft)">{j}</text>)}
        <path d={band} fill="var(--ink)" opacity=".1" />
        {stuecke.map((s, i) => <path key={i} d={s.d} fill="none" stroke={farbe(s.g)} strokeWidth="2" strokeLinejoin="round" />)}
        <line x1={X(an)} x2={X(an)} y1={T} y2={B} stroke="var(--ink)" strokeWidth="1.5" />
        <circle cx={X(an)} cy={Y(w[1])} r="6" fill={farbe(w[3])} stroke="var(--bg)" strokeWidth="2" />
      </svg>
      <div className="zeile"><button className="btn" onClick={() => { if (!laeuft && an >= n - 1) setAn(0); setLaeuft(!laeuft) }}>{laeuft ? 'Anhalten' : 'Abspielen'}</button><p className="when">{day(w[0])}: Aufschlag {pct(w[1])}, üblich {pct(w[2])}. {fertig.length ? ` Abgeschlossen: ${fertig.length} Wechsel, ${gut} davon besser als halb und halb.` : ' Noch kein Wechsel abgeschlossen.'}</p></div>
    </div>
  )
}
