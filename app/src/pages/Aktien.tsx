import { useEffect, useRef, useState } from 'react'
import { store } from '../lib/data'
import { num, pct } from '../lib/fmt'
import { BOTTOM, drawGlass, Slosh } from '../lib/glass'
import { type Dcf, impliedGrowth, value } from '../lib/math'
import { useGlass } from '../lib/useGlass'

const START = { preis: 180, fcf: 6, zins: 9, ewig: 2.5, dein: 8 }
const LO = -0.05, HI = 0.35, lvl = (g: number) => Math.max(0.004, Math.min(1, (g - LO) / (HI - LO)))

export function Aktien() {
  const [f, setF] = useState(() => store.get('dcf', START)), [txt, setTxt] = useState({ preis: String(f.preis).replace('.', ','), fcf: String(f.fcf).replace('.', ',') })
  useEffect(() => store.set('dcf', f), [f])
  const d: Dcf = { preis: f.preis, fcf: f.fcf, zins: f.zins / 100, ewig: f.ewig / 100, jahre: 10 }
  const g = impliedGrowth(d), fair = d.fcf > 0 ? value(d, f.dein / 100) : null, gap = fair ? fair / d.preis - 1 : null
  const sl = useRef(new Slosh(0))
  const ref = useGlass((c, W, H, phase, calm, css) => {
    const k = Math.min((H - 14) / 146, W / 130), x = W * 0.36, y = H - 7 - BOTTOM * k
    sl.current.step(g == null ? 0 : lvl(g), calm)
    drawGlass(c, 'zylinder', sl.current.level, [{ color: css('--amber'), share: 1 }], { x, y, scale: k, ink: css('--ink'), soft: css('--soft'), phase, amp: sl.current.amp * 0.7, bubbles: calm ? 0 : 4, mark: lvl(f.dein / 100) })
    c.fillStyle = css('--ink'); c.fillRect(0, H - 6, W, 6); c.font = '14px "Onest Variable", sans-serif'; c.textBaseline = 'middle'
    for (const t of [0, 0.1, 0.2, 0.3]) { const yy = y + (BOTTOM - lvl(t) * (BOTTOM - 20)) * k; c.fillRect(x + 25 * k, yy - 0.75, 8, 1.5); c.fillText(pct(t, 0), x + 25 * k + 13, yy) }
  })
  const type = (k: 'preis' | 'fcf', v: string) => { setTxt({ ...txt, [k]: v }); const n = Number(v.replace(',', '.')); if (Number.isFinite(n) && v.trim()) setF({ ...f, [k]: n }) }
  return (
    <>
      <section className="pad">
        <h1>Welches Wachstum steckt schon im Preis?</h1>
        <p className="lead">Statt ein Kursziel zu raten, rechnen wir rückwärts: Wie schnell muss eine Firma zehn Jahre lang wachsen, damit der heutige Kurs stimmt?</p>
        <div className="mixer dcf">
          <canvas ref={ref} role="img" aria-label={g == null ? 'Kein Ergebnis' : `Eingepreistes Wachstum ${pct(g)}`} />
          <div className="taps">
            <p className="read" aria-live="polite">{g == null ? <span>Mit diesen Zahlen gibt es kein sinnvolles Ergebnis. Der Cashflow muss positiv sein.</span> : <><strong>{pct(g)}</strong><span>Wachstum pro Jahr sind eingepreist. Gestrichelt ist deine Schätzung.</span></>}</p>
            <div className="pair">
              <label htmlFor="preis"><span>Kurs je Aktie</span><input id="preis" inputMode="decimal" value={txt.preis} onChange={(e) => type('preis', e.target.value)} /></label>
              <label htmlFor="fcf"><span>Freier Cashflow je Aktie</span><input id="fcf" inputMode="decimal" value={txt.fcf} onChange={(e) => type('fcf', e.target.value)} /></label>
            </div>
            {([['zins', 'Verlangte Rendite pro Jahr', 6, 14, 0.5], ['ewig', 'Wachstum nach zehn Jahren', 0, 4, 0.5], ['dein', 'Dein geschätztes Wachstum', -5, 35, 1]] as const).map(([k, n, a, b, s]) => <label key={k} style={{ '--c': 'var(--amber)' } as React.CSSProperties}><span>{n}<b>{num(f[k], s < 1 ? 1 : 0)} %</b></span><input id={k} type="range" min={a} max={b} step={s} value={f[k]} onChange={(e) => setF({ ...f, [k]: Number(e.target.value) })} /></label>)}
            <p className="note">Startwerte sind eine erfundene Beispielfirma. Trag eigene Zahlen ein, Währung egal.</p>
          </div>
        </div>
      </section>
      <section className="pad fund" style={{ '--c': 'var(--amber)', color: '#0d0d0f' } as React.CSSProperties}>
        <div className="two">
          <div><h2>{gap == null ? 'Noch kein Ergebnis' : Math.abs(gap) < 0.05 ? 'Nach deiner Schätzung fair bewertet' : gap > 0 ? `Nach deiner Schätzung ${pct(gap, 0)} Luft nach oben` : `Nach deiner Schätzung ${pct(-gap, 0)} zu teuer`}</h2>{fair && <p className="job">Wert je Aktie {num(fair, 0)} bei Kurs {num(d.preis, d.preis % 1 ? 2 : 0)}</p>}</div>
          <div>
            <h3>So empfindlich ist das Ergebnis</h3>
            <ul className="hold">{[-2, -1, 0, 1, 2].map((s) => { const z = f.zins + s, i = impliedGrowth({ ...d, zins: z / 100 }); return <li key={s}><span>Verlangte Rendite {num(z, 1)} %<b>{i == null ? 'kein Ergebnis' : `${pct(i)} Wachstum`}</b></span><i style={{ width: `${i == null ? 0 : Math.max(0, Math.min(1, i / HI)) * 100}%` }} /></li> })}</ul>
            <p>Ein bis zwei Punkte bei der verlangten Rendite verschieben alles. Deshalb zeigen wir eine Spanne und nie ein einzelnes Kursziel.</p>
          </div>
        </div>
      </section>
    </>
  )
}
