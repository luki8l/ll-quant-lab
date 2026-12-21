import { useEffect, useMemo, useRef, useState } from 'react'
import { FUNDS } from '../content/funds'
import { FUND_IDS, type Live, pick, store } from '../lib/data'
import { num, pct } from '../lib/fmt'
import { BOTTOM, drawGlass, Slosh } from '../lib/glass'
import { commonReturns, futures, mix, summary } from '../lib/math'
import { useGlass } from '../lib/useGlass'

const PRESETS: [string, number[]][] = [['Vorsichtig', [65, 20, 10, 5]], ['Ausgewogen', [25, 35, 30, 10]], ['Mutig', [5, 25, 45, 25]]]
const TX = FUND_IDS.map((id) => FUNDS.find((f) => f.id === id)!)
const YEARS = 10, PATHS = 1000

export function Mischen({ live }: { live: Live }) {
  const [raw, setRaw] = useState<number[]>(() => store.get('mix4', PRESETS[1][1])), [cut, setCut] = useState(() => store.get('abschlag', 50)), [seed, setSeed] = useState(1)
  useEffect(() => store.set('mix4', raw), [raw])
  useEffect(() => store.set('abschlag', cut), [cut])
  const total = raw.reduce((a, b) => a + b, 0), w = raw.map((x) => (total ? x / total : 0))
  const funds = FUND_IDS.map((id) => pick(live, id))
  const { rows, start } = useMemo(() => commonReturns(funds), [live])
  const r = useMemo(() => mix(rows, w), [rows, raw.join()])
  const s = useMemo(() => summary(r), [r])
  const solo = useMemo(() => FUND_IDS.map((_, i) => summary(rows.map((x) => x[i])).vola), [rows])
  const saved = w.reduce((a, x, i) => a + x * solo[i], 0) - s.vola
  const fut = useMemo(() => futures(r, YEARS, PATHS, cut / 100, seed), [r, cut, seed])
  const sl = useRef(new Slosh(0))
  const glass = useGlass((c, W, H, phase, calm, css) => {
    const k = Math.min((H - 14) / 146, W / 104)
    sl.current.step(total ? 0.93 : 0, calm)
    const order = [3, 2, 1, 0]
    drawGlass(c, 'becher', sl.current.level, order.map((i) => ({ color: css(TX[i].color), share: w[i] })), { x: W / 2, y: H - 7 - BOTTOM * k, scale: k, ink: css('--ink'), soft: css('--soft'), phase, amp: sl.current.amp, bubbles: 0, ticks: true })
    c.fillStyle = css('--ink'); c.fillRect(0, H - 6, W, 6)
  })
  const set = (i: number, v: number) => { sl.current.v += 0.004 * Math.sign(v - raw[i] || 1); setRaw(raw.map((x, j) => (j === i ? v : x))) }
  return (
    <>
      <section className="pad">
        <h1>Misch dein Familienportfolio</h1>
        <p className="lead">Vier Fonds, ein Becher. Schieb die Anteile und sieh sofort, was mit Rendite und Risiko passiert.</p>
        <p className="memolink"><a href="#fallstudie">Fallstudie: Eine Familie, ihr Vermögen und drei Ziele, die sich beißen</a> · <a href="#loesung">Die Lösung</a></p>
        <div className="mixer">
          <canvas ref={glass} role="img" aria-label={`Mischung: ${TX.map((t, i) => `${t.name} ${pct(w[i], 0)}`).join(', ')}`} />
          <div className="taps">
            <div className="chips">{PRESETS.map(([n, p]) => <button key={n} aria-pressed={raw.join() === p.join()} onClick={() => { sl.current.amp = 5; setRaw(p) }}>{n}</button>)}</div>
            {TX.map((t, i) => <label key={t.id} style={{ '--c': `var(${t.color})` } as React.CSSProperties}><span>{t.name}<b>{pct(w[i], 0)}</b></span><input id={`mix-${t.id}`} type="range" min={0} max={100} value={raw[i]} onChange={(e) => set(i, Number(e.target.value))} /></label>)}
            <dl className="big">
              <div><dt>Rendite pro Jahr</dt><dd>{pct(s.rendite)}</dd></div>
              <div><dt>Schwankung</dt><dd>{pct(s.vola)}</dd></div>
              <div><dt>Größter Verlust</dt><dd>{pct(s.maxdd)}</dd></div>
            </dl>
            <p className="note">{saved > 0.0005 ? `Die Mischung schwankt ${num(saved * 100, 1)} Punkte weniger als der Schnitt ihrer Teile. Das ist der Gewinn aus Streuung.` : 'Nur ein Fonds im Becher: kein Gewinn aus Streuung.'} Gerechnet ab {live.wochen[start].slice(0, 4)}, wöchentlich auf die Zielanteile zurückgesetzt, ohne Kosten dafür.</p>
            <a className="btn" href="#krisen">Ab in die echten Krisen</a>
          </div>
        </div>
      </section>
      <section className="pad dark">
        <h2>1.000 mögliche Zukünfte</h2>
        <p className="lead">Wir würfeln die Wochen der Vergangenheit neu zusammen und lassen einen Startwert von 100 zehn Jahre laufen.</p>
        <Fan fut={fut} />
        <div className="sim">
          <label><span>Abschlag auf die Rendite<b>{num(cut, 0)} %</b></span><input id="abschlag" type="range" min={0} max={100} step={10} value={cut} onChange={(e) => setCut(Number(e.target.value))} /></label>
          <button className="solid" onClick={() => setSeed(seed + 1)}>Neu würfeln</button>
        </div>
        <dl className="big">
          <div><dt>Mitte aller Verläufe</dt><dd>{num(fut.median.at(-1)!, 0)}</dd></div>
          <div><dt>{'Schlechteste 5\u00a0%'}</dt><dd>unter {num(fut.low.at(-1)!, 0)}</dd></div>
          <div><dt>{'Zwischendurch 20\u00a0% im Minus'}</dt><dd>{pct(fut.share(0.2), 0)}</dd></div>
        </dl>
        <p className="note">Der Abschlag steht anfangs auf 50 %, weil Krypto seit 2015 außergewöhnlich gut lief und Backtests fast immer zu schön sind. Eine Simulation ist keine Prognose.</p>
      </section>
    </>
  )
}

function Fan({ fut }: { fut: ReturnType<typeof futures> }) {
  const ref = useRef<HTMLCanvasElement>(null), [w, setW] = useState(0)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth ?? 0)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  useEffect(() => {
    const el = ref.current!, c = el.getContext('2d')!, h = el.clientHeight, d = Math.min(2, devicePixelRatio || 1)
    if (!w) return
    el.width = w * d; el.height = h * d
    const n = fut.median.length, ends = fut.lines.map((l) => l[n - 1]).sort((a, b) => a - b)
    const lo = Math.log(Math.min(60, ends[5])), hi = Math.log(Math.max(160, ends[Math.floor(ends.length * 0.985)]))
    const R = w - 50, X = (i: number) => 2 + (i / (n - 1)) * (R - 2), Y = (v: number) => h - 26 - ((Math.log(v) - lo) / (hi - lo)) * (h - 40)
    const calm = matchMedia('(prefers-reduced-motion: reduce)').matches, css = getComputedStyle(el), ink = css.color, hot = css.getPropertyValue('--amber').trim()
    let raf = 0, t0 = 0
    const frame = (t: number) => {
      t0 ||= t
      const k = calm ? 1 : Math.min(1, (t - t0) / 1100), upto = Math.max(1, Math.round(k * (n - 1)))
      c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, w, h)
      c.save(); c.beginPath(); c.rect(0, 0, R + 2, h - 24); c.clip()
      c.strokeStyle = ink; c.globalAlpha = 0.07; c.lineWidth = 1; c.beginPath()
      for (let p = 0; p < fut.lines.length; p += 2) { const l = fut.lines[p]; c.moveTo(X(0), Y(100)); for (let i = 1; i <= upto; i++) c.lineTo(X(i), Y(l[i])) }
      c.stroke(); c.globalAlpha = 1
      const line = (v: number[], color: string, lw: number, dash: number[]) => { c.strokeStyle = color; c.lineWidth = lw; c.setLineDash(dash); c.beginPath(); for (let i = 0; i <= upto; i++) c.lineTo(X(i), Y(v[i])); c.stroke(); c.setLineDash([]) }
      line(fut.low, ink, 1.5, [5, 4]); line(fut.high, ink, 1.5, [5, 4]); line(fut.median, hot, 3.5, [])
      c.restore()
      c.font = '13px "Onest Variable", sans-serif'; c.fillStyle = ink; c.textAlign = 'center'
      for (let y = 0; y <= YEARS; y += 5) c.fillText(y ? `${y} Jahre` : 'heute', Math.max(18, Math.min(R - 18, X(y * 4))), h - 6)
      c.textAlign = 'left'
      if (k === 1) for (const v of [fut.low.at(-1)!, fut.median.at(-1)!, fut.high.at(-1)!]) c.fillText(num(v, 0), R + 8, Y(v) + 4)
      if (k < 1) raf = requestAnimationFrame(frame)
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [fut, w])
  return <canvas className="fan" ref={ref} role="img" aria-label={`Fächer aus 1.000 Verläufen. Mitte bei ${num(fut.median.at(-1)!, 0)} nach zehn Jahren.`} />
}
