import { useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import { ausBits, BREITE, type Gewichte, HOEHE, malen, netz } from '../lib/chartnetz'
import { pct } from '../lib/fmt'

/** Ein Bild aus 32 mal 15 Punkten, so wie das Netz es sieht. */
export function Bildchen({ punkte, label }: { punkte: ArrayLike<number>; label: string }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const c = ref.current!.getContext('2d')!, d = c.createImageData(BREITE, HOEHE)
    for (let i = 0; i < punkte.length; i++) { d.data.fill(Math.round(13 + 242 * punkte[i]), 4 * i, 4 * i + 3); d.data[4 * i + 3] = 255 }
    c.putImageData(d, 0, 0)
  }, [punkte])
  return <canvas ref={ref} className="bildchen" width={BREITE} height={HOEHE} role="img" aria-label={label} />
}

interface Karte { bild: number[]; steigt: boolean; ki: number }
const ZUEGE = 10
/** Zehn echte Testbilder ohne Namen und Datum. Wer liegt öfter richtig? */
export function Duell({ karten }: { karten: Karte[] }) {
  const [runde, setRunde] = useState(0), [tipps, setTipps] = useState<boolean[]>([])
  const stapel = useMemo(() => Array.from({ length: ZUEGE }, (_, i) => karten[(runde * ZUEGE + i) % karten.length]), [karten, runde])
  const n = tipps.length, fertig = n === ZUEGE, k = stapel[Math.min(n, ZUEGE - 1)], letzte = n ? stapel[n - 1] : null
  const du = tipps.filter((t, i) => t === stapel[i].steigt).length, ki = stapel.slice(0, n).filter((x) => x.ki > 0.5 === x.steigt).length
  const bild = useMemo(() => ausBits(k.bild), [k])
  return (
    <div className="duell">
      {fertig ? (
        <div className="stand" aria-live="polite"><p className="preis">{du} zu {ki}</p><p>{du > ki ? 'Du schlägst die KI. Bei zehn Bildern ist das aber vor allem Glück.' : du < ki ? 'Die KI liegt vorn. Bei zehn Bildern ist das aber vor allem Glück.' : 'Gleichstand.'}</p><button onClick={() => { setTipps([]); setRunde(runde + 1) }}>Noch zehn</button></div>
      ) : (
        <><Bildchen punkte={bild} label="Chart von fünf Handelstagen" />
          <div className="stand">
            <p><b>Bild {n + 1} von {ZUEGE}.</b> Steht die Aktie in einer Woche höher?</p>
            <div className="wahl"><button className="solid" onClick={() => setTipps([...tipps, true])}>Höher</button><button className="solid" onClick={() => setTipps([...tipps, false])}>Tiefer</button></div>
            <p className="small" aria-live="polite">{letzte ? `Das letzte Bild ${letzte.steigt ? 'stieg' : 'stieg nicht'}. Die KI hatte ${letzte.ki > 0.5 ? '„höher“' : '„tiefer“'} gesagt. Stand: du ${du}, KI ${ki}.` : 'Drei Spalten sind ein Tag: Eröffnung, Spanne, Schluss. Unten der Umsatz.'}</p>
          </div></>
      )}
    </div>
  )
}

const START = [0.35, 0.5, 0.4, 0.65, 0.55]
/** Fünf Schlusskurse ziehen, das Netz rechnet im Browser mit. */
export function Malen({ g, grenzen }: { g: Gewichte; grenzen: [number, number] }) {
  const [k, setK] = useState(START), rechnen = useMemo(() => netz(g), [g]), svg = useRef<SVGSVGElement>(null), [zieht, setZieht] = useState<number | null>(null), [W, setW] = useState(300), H = 200
  useEffect(() => { const ro = new ResizeObserver(() => setW(svg.current?.clientWidth || 300)); ro.observe(svg.current!); return () => ro.disconnect() }, [])
  const bild = useMemo(() => {
    const c = [0.5, 0.5, 0.5, 0.5, ...k]
    return malen(k.map((x, i) => { const o = c[i + 3]; return { o, c: x, h: Math.max(o, x) + 0.05, l: Math.min(o, x) - 0.05, m: (c[i] + c[i + 1] + c[i + 2] + c[i + 3] + x) / 5, v: 0.6 + Math.abs(x - o) } }))
  }, [k])
  const spaet = useDeferredValue(bild), p = useMemo(() => rechnen(spaet), [rechnen, spaet]), X = (i: number) => ((i + 0.5) / 5) * W, Y = (x: number) => 14 + (1 - x) * (H - 28)
  const setze = (i: number, x: number) => setK((a) => a.map((v, j) => (j === i ? Math.max(0, Math.min(1, x)) : v)))
  const ziehen = (e: React.PointerEvent) => { if (zieht == null) return; const r = svg.current!.getBoundingClientRect(); setze(zieht, 1 - (e.clientY - r.top - 14) / (H - 28)) }
  return (
    <div className="malen">
      <svg ref={svg} height={H} onPointerMove={ziehen} onPointerUp={() => setZieht(null)} onPointerCancel={() => setZieht(null)}>
        <line x1={0} x2={W} y1={Y(0.5)} y2={Y(0.5)} stroke="var(--line)" strokeDasharray="4 4" />
        <polyline points={[[0, Y(0.5)], ...k.map((x, i) => [X(i), Y(x)])].map((q) => q.join(' ')).join(',')} fill="none" stroke="var(--ink)" strokeWidth="2.5" strokeLinejoin="round" />
        {k.map((x, i) => <circle key={i} cx={X(i)} cy={Y(x)} r={zieht === i ? 15 : 12} fill="var(--amber)" stroke="var(--ink)" strokeWidth="2" tabIndex={0} role="slider" aria-label={`Schlusskurs Tag ${i + 1}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(x * 100)}
          onPointerDown={(e) => { (e.target as Element).setPointerCapture(e.pointerId); setZieht(i) }} onKeyDown={(e) => { const d = e.key === 'ArrowUp' ? 0.05 : e.key === 'ArrowDown' ? -0.05 : 0; if (d) { e.preventDefault(); setze(i, x + d) } }} />)}
      </svg>
      <div><Bildchen punkte={bild} label="Dein Chart, wie das Netz ihn sieht" />
        <p aria-live="polite"><b>{p >= grenzen[1] ? 'Das mag die KI.' : p <= grenzen[0] ? 'Das mag sie gar nicht.' : 'Das lässt sie kalt.'}</b> Sie gibt der Aktie {pct(p)} Chance, in einer Woche höher zu stehen.</p></div>
    </div>
  )
}
