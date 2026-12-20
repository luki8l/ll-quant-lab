import { useEffect, useMemo, useRef, useState } from 'react'
import { day, num, pct } from '../lib/fmt'

export interface Flaeche { tage: string[]; strikes: number[]; laufzeiten: number[]; vola: number[][]; kurs: number[] }
const TAKT = 70

/** Volatilitäts-Fläche als drehbare 3D-Landschaft mit Zeitregler. Höhe und Farbe zeigen dasselbe: was der Markt an Schwankung erwartet. */
export function Landschaft({ f, marken }: { f: Flaeche; marken: [string, string][] }) {
  const N = f.tage.length, I = f.laufzeiten.length, J = f.strikes.length
  const [i, setI] = useState(() => Math.max(0, f.tage.findIndex((t) => t >= marken[0][0]))), [an, setAn] = useState(false), [punkt, setPunkt] = useState<[number, number]>([1, J - 4])
  const cv = useRef<HTMLCanvasElement>(null), dreh = useRef({ a: 0.66, b: 0.52 }), ist = useRef<number[]>([]), zieh = useRef<{ x: number; y: number; a: number; b: number; weit: boolean } | null>(null), ecken = useRef<[number, number][]>([])
  const voll = useMemo(() => f.vola.map((z) => fuellen(z, I, J)), [f, I, J])
  const sprung = (t: string) => { const k = f.tage.findIndex((x) => x >= t); setAn(false); setI(k < 0 ? N - 1 : k) }
  useEffect(() => { if (!an) return; const z = setInterval(() => setI((x) => { if (x >= N - 1) { setAn(false); return x } return x + 1 }), TAKT); return () => clearInterval(z) }, [an, N])
  const ziel = useRef(voll[i]); ziel.current = voll[i]
  const wahl = useRef(punkt); wahl.current = punkt
  const malen = useRef(() => {})
  useEffect(() => {
    const el = cv.current!, c = el.getContext('2d')!, calm = matchMedia('(prefers-reduced-motion: reduce)').matches
    let raf = 0, sicht = true
    const bild = () => {
      raf = 0
      const W = el.clientWidth, H = el.clientHeight, d = Math.min(2, devicePixelRatio || 1)
      if (!W) return
      if (el.width !== Math.round(W * d) || el.height !== Math.round(H * d)) { el.width = Math.round(W * d); el.height = Math.round(H * d) }
      const css = getComputedStyle(el), ink = css.getPropertyValue('--ink').trim(), soft = css.getPropertyValue('--soft').trim(), linie = css.getPropertyValue('--line').trim()
      if (!ist.current.length) ist.current = ziel.current.slice()
      let weit = 0
      ist.current = ist.current.map((v, k) => { const u = ziel.current[k] - v; weit = Math.max(weit, Math.abs(u)); return calm ? ziel.current[k] : v + u * 0.22 })
      const { a, b } = dreh.current, ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b), m = Math.min((W - 64) / 1.5, H / 1.6)
      const P = (x: number, y: number, z: number): [number, number, number] => { const u = x * ca - y * sa, v = x * sa + y * ca; return [W / 2 + u * m, H * 0.71 + (v * sb - z * cb) * m, v] }
      const X = (j: number) => j / (J - 1) - 0.5, Yy = (k: number) => k / (I - 1) - 0.5, hoch = (v: number) => Math.min(1, v / 1000) * 0.82
      c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, W, H); c.lineJoin = 'round'; c.font = '13px "Onest Variable", sans-serif'
      // Boden und Höhenlinien an der Rückwand
      c.strokeStyle = linie; c.lineWidth = 1
      const strich = (p: number[], q: number[]) => { c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke() }
      for (let j = 0; j < J; j++) strich(P(X(j), -0.5, 0), P(X(j), 0.5, 0))
      for (let k = 0; k < I; k++) strich(P(-0.5, Yy(k), 0), P(0.5, Yy(k), 0))
      const hintenY = ca > 0 ? -0.5 : 0.5, hintenX = sa > 0 ? -0.5 : 0.5
      c.fillStyle = soft
      for (const v of [0, 250, 500, 750, 1000]) {
        strich(P(-0.5, hintenY, hoch(v)), P(0.5, hintenY, hoch(v))); strich(P(hintenX, -0.5, hoch(v)), P(hintenX, 0.5, hoch(v)))
        if (v) { const q = P(hintenX, -hintenY, hoch(v)); c.textAlign = q[0] < W / 2 ? 'right' : 'left'; c.fillText(`${v / 10}\u00a0%`, q[0] + (q[0] < W / 2 ? -5 : 5), q[1] + 4) }
      }
      // Kacheln von hinten nach vorn
      const g: { t: number; p: [number, number, number][]; v: number }[] = []
      const E: [number, number, number][] = []
      for (let k = 0; k < I; k++) for (let j = 0; j < J; j++) E.push(P(X(j), Yy(k), hoch(ist.current[k * J + j])))
      for (let k = 0; k < I - 1; k++) for (let j = 0; j < J - 1; j++) { const q = [k * J + j, k * J + j + 1, (k + 1) * J + j + 1, (k + 1) * J + j]; g.push({ t: q.reduce((s, x) => s + E[x][2], 0), p: q.map((x) => E[x]), v: q.reduce((s, x) => s + ist.current[x], 0) / 4 }) }
      g.sort((x, y) => x.t - y.t)
      for (const q of g) {
        const s = Math.max(0, Math.min(1, (q.v - 80) / 620))
        c.fillStyle = css.getPropertyValue('--bg'); c.beginPath(); q.p.forEach((e, n) => (n ? c.lineTo(e[0], e[1]) : c.moveTo(e[0], e[1]))); c.closePath(); c.globalAlpha = 1; c.fill()
        c.fillStyle = css.getPropertyValue('--pink'); c.globalAlpha = 0.12 + 0.88 * s; c.fill()
        c.globalAlpha = 0.55; c.strokeStyle = ink; c.lineWidth = 0.8; c.stroke(); c.globalAlpha = 1
      }
      ecken.current = E.map((e) => [e[0], e[1]])
      const w = E[wahl.current[0] * J + wahl.current[1]], u = P(X(wahl.current[1]), Yy(wahl.current[0]), 0)
      c.strokeStyle = ink; c.lineWidth = 1.5; c.setLineDash([4, 3]); strich(w, u); c.setLineDash([])
      c.fillStyle = css.getPropertyValue('--bg'); c.lineWidth = 3; c.beginPath(); c.arc(w[0], w[1], 6, 0, 7); c.fill(); c.stroke()
      // Achsen an den vorderen Kanten
      c.fillStyle = soft; c.textAlign = 'center'
      const vornY = -hintenY, vornX = -hintenX, rand = 0.1
      f.strikes.forEach((s, j) => { if (j % 2 === 0) { const q = P(X(j), vornY * (1 + 2 * rand), 0); c.fillText(`${Math.round(s * 100)}\u00a0%`, q[0], q[1] + 4) } })
      f.laufzeiten.forEach((s, k) => { if (k !== 2 && k !== 3) { const q = P(vornX * (1 + 2 * rand), Yy(k), 0); c.fillText(NAME[s] ?? `${s} T.`, q[0], q[1] + 4) } })
      if (sicht && weit > 0.5 && !calm) raf = requestAnimationFrame(bild)
    }
    malen.current = () => { if (!raf) raf = requestAnimationFrame(bild) }
    const ro = new ResizeObserver(() => malen.current()), io = new IntersectionObserver(([e]) => { sicht = e.isIntersecting; if (sicht) malen.current() })
    ro.observe(el); io.observe(el); document.fonts?.ready.then(() => malen.current())
    const mq = matchMedia('(prefers-color-scheme: dark)'), neu = () => malen.current(); mq.addEventListener('change', neu)
    return () => { ro.disconnect(); io.disconnect(); mq.removeEventListener('change', neu); cancelAnimationFrame(raf) }
  }, [f, I, J])
  useEffect(() => malen.current(), [i, punkt])
  const runter = (e: React.PointerEvent) => { zieh.current = { x: e.clientX, y: e.clientY, ...dreh.current, weit: false } }
  const ziehen = (e: React.PointerEvent) => {
    const z = zieh.current
    if (!z) return
    const dx = e.clientX - z.x, dy = e.clientY - z.y
    if (Math.abs(dx) + Math.abs(dy) > 6) { z.weit = true; (e.target as Element).setPointerCapture?.(e.pointerId) }
    if (z.weit) { dreh.current = { a: Math.max(0.12, Math.min(1.4, z.a - dx * 0.008)), b: e.pointerType === 'mouse' ? Math.max(0.15, Math.min(1.2, z.b + dy * 0.006)) : z.b }; malen.current() }
  }
  const hoch = (e: React.PointerEvent) => {
    const z = zieh.current; zieh.current = null
    if (!z || z.weit) return
    const r = cv.current!.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top
    let b = -1, d = 1600
    ecken.current.forEach((q, k) => { const s = (q[0] - x) ** 2 + (q[1] - y) ** 2; if (s < d) { d = s; b = k } })
    if (b >= 0) setPunkt([Math.floor(b / J), b % J])
  }
  const z = voll[i], mitte = f.strikes.indexOf(1), iv = (k: number, j: number) => z[k * J + j] / 1000, kurz = iv(1, mitte), lang = iv(3, mitte), steigt = lang > kurz, roh = f.vola[i][punkt[0] * J + punkt[1]]
  return (
    <div className="landschaft">
      <div className="now"><strong>{day(f.tage[i])}</strong><span>US-Aktien bei {num(f.kurs[i], 0)}, Januar 2008 war 100</span></div>
      <canvas ref={cv} role="img" aria-label={`Volatilitäts-Fläche am ${day(f.tage[i])}: 30 Tage am Geld ${pct(kurz, 0)}, 90 Tage ${pct(lang, 0)}`} onPointerDown={runter} onPointerMove={ziehen} onPointerUp={hoch} onPointerCancel={() => { zieh.current = null }} />
      <p className="when">Ziehen dreht, Antippen wählt: <b>{pct(f.strikes[punkt[1]], 0)} vom Kurs, {LANG[f.laufzeiten[punkt[0]]]}: {roh < 0 ? 'kein Handel' : pct(roh / 1000, 0)}</b></p>
      <label className="zeit"><span className="sr">Woche</span><input type="range" min={0} max={N - 1} value={i} onChange={(e) => { setAn(false); setI(Number(e.target.value)) }} aria-valuetext={day(f.tage[i])} /></label>
      <div className="chips"><button className="solid" onClick={() => { if (i >= N - 1) setI(0); setAn(!an) }}>{an ? 'Pause' : 'Abspielen'}</button>{marken.map(([t, n]) => <button key={t} aria-pressed={f.tage[i] === (f.tage.find((x) => x >= t) ?? f.tage[N - 1])} onClick={() => sprung(t)}>{n}</button>)}</div>
      <p className="kurvenlage"><i style={{ background: steigt ? 'var(--green)' : 'var(--pink)' }} /><span><b>{steigt ? 'Die Kurve steigt.' : 'Die Kurve fällt.'}</b> 30 Tage kosten {pct(kurz)}, 90 Tage {pct(lang)}. {steigt ? 'Das ist der Normalzustand, das Signal steht auf Grün.' : 'Die Angst sitzt vorn, das Signal steht auf Stopp.'}</span></p>
    </div>
  )
}
const NAME: Record<number, string> = { 14: '2 Wo.', 30: '1 Mon.', 180: '6 Mon.', 365: '1 Jahr' }, LANG: Record<number, string> = { 14: 'zwei Wochen', 30: 'ein Monat', 60: 'zwei Monate', 90: 'drei Monate', 180: 'ein halbes Jahr', 365: 'ein Jahr' }

/** Lücken für die Zeichnung schließen: erst entlang der Strikes, dann von der nächsten Laufzeit. */
function fuellen(z: number[], I: number, J: number): number[] {
  const a = z.slice()
  for (let k = 0; k < I; k++) {
    const da = Array.from({ length: J }, (_, j) => j).filter((j) => z[k * J + j] >= 0)
    if (da.length) for (let j = 0; j < J; j++) if (a[k * J + j] < 0) a[k * J + j] = z[k * J + da.reduce((b, x) => (Math.abs(x - j) < Math.abs(b - j) ? x : b))]
  }
  for (let k = 0; k < I; k++) if (a[k * J] < 0) { const q = Array.from({ length: I }, (_, x) => x).filter((x) => a[x * J] >= 0).sort((x, y) => Math.abs(x - k) - Math.abs(y - k))[0]; if (q != null) for (let j = 0; j < J; j++) a[k * J + j] = a[q * J + j] }
  return a.map((v) => Math.max(0, v))
}
