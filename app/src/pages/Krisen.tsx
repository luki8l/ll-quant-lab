import { useEffect, useMemo, useRef, useState } from 'react'
import { FUNDS } from '../content/funds'
import { MIXE, NAMEN, QUELLEN, TEXTE } from '../content/krisen'
import { FUND_IDS, type Live, store } from '../lib/data'
import { monthYear, num, pct } from '../lib/fmt'
import { BOTTOM, drawGlass, Slosh } from '../lib/glass'
import { ANLAGEN, bilanz, DAUER, ende, fonds, helfer, KRISEN, type Krise, laenge, monat, tagestief, verlauf } from '../lib/krisen'
import { useGlass } from '../lib/useGlass'
import { Glaeser } from '../parts/Bilder'
import { Umschalter } from '../parts/Umschalter'

const TON = ['--t1', '--t2', '--t3', '--t4', '--t5'], STRICH = 0.8, TAKT = 125
const FONDS = FUND_IDS.map((id) => FUNDS.find((f) => f.id === id)!)
const stand = (v: number) => Math.min(0.985, (v / 100) * STRICH)
const monate = (n: number) => (n === 1 ? '1 Monat' : n < 24 ? `${n} Monaten` : `${num(n / 12, n % 12 ? 1 : 0)} Jahren`)

export function Krisen({ live }: { live: Live }) {
  const [k, setK] = useState<Krise>('2008'), [mix, setMix] = useState<number[]>(() => store.get('krisenmix', MIXE[1][1])), [real, setReal] = useState(false)
  const [t, setT] = useState(0), [an, setAn] = useState(false), [raus, setRaus] = useState<number | null>(null), [misch, setMisch] = useState(false)
  useEffect(() => store.set('krisenmix', mix), [mix])
  const x = TEXTE[k], n = laenge(k), summe = mix.reduce((a, b) => a + b, 0)
  const halten = useMemo(() => verlauf(k, mix, real), [k, mix.join(), real]), mein = useMemo(() => (raus == null ? halten : verlauf(k, mix, real, raus)), [halten, raus])
  const unsere = useMemo(() => FONDS.map((f) => fonds(k, f.id, live, real)), [k, real, live])
  const fertig = t >= n, buehne = useRef<HTMLDivElement>(null)
  useEffect(() => { if (!an) return; const i = setInterval(() => setT((s) => Math.min(n, s + 1)), TAKT); return () => clearInterval(i) }, [an, n])
  useEffect(() => { if (fertig) setAn(false) }, [fertig])
  const zurueck = () => { setT(0); setAn(false); setRaus(null) }
  const los = () => {
    if (fertig || t === 0) { setT(0); setRaus(null) }
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { setT(n); return }
    setAn(true)
    const r = buehne.current!.getBoundingClientRect()
    if (r.top < 56 || r.top > 90) scrollTo({ top: scrollY + r.top - 58, behavior: 'smooth' })
  }
  const jetzt = monat(k, t), v = mein[t], hoch = Math.max(...mein.slice(0, t + 1))
  const ereignis = Object.entries(x.passiert).filter(([m]) => m <= jetzt && m > monat(k, 0)).at(-1)
  const sl = useRef(new Slosh(0))
  const glas = useGlass((c, W, H, phase, calm, css) => {
    const z = Math.min((H - 14) / 146, W / 104), cash = raus != null && t > raus
    sl.current.step(summe ? stand(v) : 0, calm)
    drawGlass(c, 'becher', sl.current.level, (cash ? [4] : [4, 3, 2, 1, 0]).map((i) => ({ color: css(TON[i]), share: cash ? 1 : mix[i] })), { x: W / 2, y: H - 7 - BOTTOM * z, scale: z, ink: css('--ink'), soft: css('--soft'), phase, amp: sl.current.amp, bubbles: 0, mark: STRICH })
    c.fillStyle = css('--ink'); c.fillRect(0, H - 6, W, 6)
  })
  const fl = useRef(FONDS.map(() => new Slosh(0)))
  const reihe = useGlass((c, W, H, phase, calm, css) => {
    const z = Math.min((H - 14) / 146, (W / 4) * 0.9 / 100)
    FONDS.forEach((f, i) => {
      const s = fl.current[i], w = letzter(unsere[i], t)
      s.step(w == null ? 0 : stand(w), calm)
      drawGlass(c, f.shape, s.level, [{ color: css(f.color), share: 1 }], { x: (W * (i + 0.5)) / 4, y: H - 7 - BOTTOM * z, scale: z, ink: css('--ink'), soft: css('--soft'), phase: phase + i, amp: s.amp, bubbles: 0, mark: STRICH, empty: w == null })
    })
    c.fillStyle = css('--ink'); c.fillRect(0, H - 6, W, 6)
  })
  return (
    <div className="krisenseite">
      <section className="pad">
        <Umschalter an="krisen" />
        <h1>Dein Geld in der Krise</h1>
        <p className="lead">Such eine Krise und einen Mix aus, dann drück auf Start. Im Glas siehst du jeden Monat, was von 100 Dollar übrig ist. Aussteigen darfst du nur einmal.</p>
        <div className="krisenwahl" role="group" aria-label="Krise">{KRISEN.map((q) => <button key={q} aria-pressed={q === k} onClick={() => { setK(q); zurueck() }}><b>{TEXTE[q].jahr}</b>{TEXTE[q].name}</button>)}</div>
        <p className="krisensatz">{x.satz}</p>
        <div className="chips" role="group" aria-label="Dein Mix">
          {MIXE.map(([name, m]) => <button key={name} aria-pressed={mix.join() === m.join()} onClick={() => { setMix(m); zurueck() }}>{name}</button>)}
          <button aria-expanded={misch} aria-pressed={!MIXE.some(([, m]) => m.join() === mix.join())} onClick={() => setMisch(!misch)}>Selbst mischen</button>
        </div>
        {misch && <div className="taps regler">{ANLAGEN.map((a, i) => <label key={a} style={{ '--c': `var(${TON[i]})` } as React.CSSProperties}><span>{NAMEN[a][0]}<b>{pct(summe ? mix[i] / summe : 0, 0)}</b></span><input id={`krise-${a}`} type="range" min={0} max={100} step={5} value={mix[i]} onChange={(e) => { setMix(mix.map((y, j) => (j === i ? Number(e.target.value) : y))); zurueck() }} /></label>)}</div>}
        <div className="krise" ref={buehne}>
          <div className="krisenbuehne">
            <canvas ref={glas} role="img" aria-label={`Dein Glas: ${num(v, 0)} von 100 Dollar`} />
            <div>
              <p className="wann">{monthYear(`${jetzt}-01`)}</p>
              <p className="reststand"><strong>{num(v, 0)}</strong> von 100</p>
              <p className="hoch">{t === 0 ? 'Startklar' : hoch - v < 0.5 ? 'So viel wie nie zuvor' : `${pct(v / hoch - 1, 0)} seit dem Hoch`}</p>
              <p className="ereignis" key={ereignis?.[0]}>{ereignis ? <><b>{monthYear(`${ereignis[0]}-01`)}:</b> {ereignis[1]}</> : `Der S&P 500 verlor nach Tageskursen bis zu ${pct(-tagestief[k], 0)}.`}</p>
            </div>
          </div>
          <div className="chips tasten">
            {an && raus == null ? <button className="solid" onClick={() => setRaus(t)}>Aussteigen</button> : !an && <button className="solid" disabled={!summe} onClick={los}>{fertig ? 'Nochmal' : t ? 'Weiter' : 'Start'}</button>}
            {an && <button onClick={() => setAn(false)}>Pause</button>}
            <button aria-pressed={real} onClick={() => setReal(!real)}>In Kaufkraft</button>
          </div>
          <Kurve halten={halten} mein={mein} raus={raus} unsere={unsere} t={t} k={k} n={n} />
          {fertig && <Ergebnis k={k} halten={halten} mein={mein} raus={raus} real={real} />}
          <div className="reihe unsere">
            <h3>Und unsere Fonds?</h3>
            <canvas ref={reihe} role="img" aria-label={FONDS.map((f, i) => `${f.name}: ${letzter(unsere[i], t) == null ? 'gab es noch nicht' : num(letzter(unsere[i], t)!, 0)}`).join(', ')} />
            <ul style={{ gridTemplateColumns: 'repeat(4, minmax(0, 1fr))' }}>{FONDS.map((f, i) => { const w = letzter(unsere[i], t); return <li key={f.id}><b>{w == null ? '–' : num(w, 0)}</b>{f.name}</li> })}</ul>
            <p className="note">{unsere.every((u) => !u) ? 'Für diese Zeit gibt es keine Fondskurven, die ETFs darin waren noch nicht erfunden.' : k === '2000' ? 'Aus der einmaligen Prüfung auf Daten, die wir beim Bauen nicht kannten. Die Kurven enden 2006 und bleiben dann stehen.' : 'Aus dem Rücktest. Diese Krise kannten wir beim Bauen schon, deshalb sehen die Fonds hier eher zu gut aus.'}{unsere.some((u) => u) && unsere.some((u) => !u) ? ' Leere Gläser: Der Fonds hat so weit zurück keine Daten.' : ''}</p>
          </div>
        </div>
      </section>
      <section className="pad dark">
        <h2>Dein Mix in allen sieben Krisen</h2>
        <p className="lead">So leer war das Glas am Tiefpunkt. Die Linie sind die 100 Dollar vom Anfang{real ? ', gerechnet in Kaufkraft' : ''}.</p>
        <Uebersicht mix={mix} real={real} />
      </section>
      <section className="pad">
        <h2>Was hat geholfen?</h2>
        <p className="lead">Gewinn oder Verlust jeder Anlage vom Start bis zum Tiefpunkt der Aktien{real ? ', in Kaufkraft' : ''}. Staatsanleihen und Gold halfen oft, 2022 aber nicht.</p>
        <Helfer real={real} />
        <h3 className="gap">Was du dabei wissen musst</h3>
        <ul className="punkte">
          <li>Gerechnet wird mit Monatsmitteln. Die glätten: Die Tiefs einzelner Tage lagen darunter.</li>
          <li>Alles sind US-Anlagen in Dollar, ohne Kosten und Steuern. Die USA waren im Rückblick ein Gewinner, anderswo lief es oft schlechter.</li>
          <li>Rohstoffe sind hier reine Preise, vor 1960 Großhandelspreise. So konnte man sie nicht kaufen.</li>
          <li>Der Goldpreis war bis 1968 amtlich festgelegt. US-Bürger durften von 1933 bis 1974 kein Anlagegold halten.</li>
          <li>Nach dem Ausstieg liegt alles in Cash, bis zum Schluss. Gezeigt werden höchstens zehn Jahre, die Daten enden im {monthYear(`${ende}-01`)}.</li>
        </ul>
        <p className="note">Daten: {QUELLEN.map(([name, u], i) => <span key={u}>{i ? ', ' : ''}<a href={u} target="_blank" rel="noreferrer">{name}</a></span>)}.</p>
      </section>
    </div>
  )
}

const letzter = (u: (number | null)[] | null, t: number) => { if (!u) return null; for (let i = t; i >= 0; i--) if (u[i] != null) return u[i]; return null }

function Kurve({ halten, mein, raus, unsere, t, k, n }: { halten: number[]; mein: number[]; raus: number | null; unsere: ((number | null)[] | null)[]; t: number; k: Krise; n: number }) {
  const svg = useRef<SVGSVGElement>(null), [W, setW] = useState(340), H = W > 600 ? 220 : 132, R = W - 34, T = 10, B = H - 24
  useEffect(() => { const ro = new ResizeObserver(() => setW(svg.current?.clientWidth || 340)); ro.observe(svg.current!); return () => ro.disconnect() }, [])
  const alle = [mein, halten, ...unsere.filter((u) => u != null)], bis = alle.flatMap((u) => u.slice(0, t + 1)).filter((y): y is number => y != null)
  const oben = Math.max(125, ...bis) * 1.04, X = (i: number) => (i / n) * R, Y = (y: number) => B - (y / oben) * (B - T)
  const weg = (u: (number | null)[], von = 0) => u.slice(0, t + 1).map((y, i) => (y == null || i < von ? '' : `${i === von ? 'M' : 'L'}${X(i).toFixed(1)} ${Y(y).toFixed(1)}`)).join('')
  const jahre = Math.round(n / 12)
  return (
    <svg ref={svg} className="krisenkurve" height={H} role="img" aria-label={`Verlauf bis ${monthYear(`${monat(k, t)}-01`)}: dein Mix bei ${num(mein[t], 0)}`}>
      <line x1={0} x2={R} y1={B} y2={B} stroke="var(--ink)" strokeWidth={1.5} />
      <line x1={0} x2={R} y1={Y(100)} y2={Y(100)} stroke="var(--ink)" strokeWidth={1.2} strokeDasharray="5 4" />
      <text x={R + 6} y={Y(100) + 4}>100</text>
      {oben > 260 && <text x={R + 6} y={Y(Math.floor(oben / 100) * 100) + 4}>{Math.floor(oben / 100) * 100}</text>}
      {Array.from({ length: jahre + 1 }, (_, j) => j).filter((j) => j % (jahre > 5 ? 2 : 1) === 0).map((j) => <text key={j} x={Math.min(X(j * 12), R)} y={H - 6} textAnchor={j ? 'middle' : 'start'}>{Number(monat(k, 0).slice(0, 4)) + j}</text>)}
      {unsere.map((u, i) => u && <path key={i} d={weg(u)} fill="none" stroke={`var(${FONDS[i].color})`} strokeWidth={2} strokeLinejoin="round" />)}
      {raus != null && <path d={weg(halten, raus)} fill="none" stroke="var(--ink)" strokeWidth={1.6} strokeDasharray="2 4" strokeLinecap="round" />}
      <path d={weg(mein)} fill="none" stroke="var(--ink)" strokeWidth={3.4} strokeLinejoin="round" strokeLinecap="round" />
      {raus != null && <circle cx={X(raus)} cy={Y(mein[raus])} r={6} fill="var(--bg)" stroke="var(--ink)" strokeWidth={3} />}
      <circle cx={X(t)} cy={Y(mein[t])} r={4.5} fill="var(--ink)" />
    </svg>
  )
}

function Ergebnis({ k, halten, mein, raus, real }: { k: Krise; halten: number[]; mein: number[]; raus: number | null; real: boolean }) {
  const b = bilanz(halten), am = (t: number) => monthYear(`${monat(k, t)}-01`), geld = real ? ' in Kaufkraft' : ''
  const weg = b.wann === 0 ? 'Dein Mix war nie unter 100.' : `Tiefster Stand ${num(b.tief, 0)} im ${am(b.wann)}. ${b.zurueck == null ? `Bis ${am(halten.length - 1)} war er nicht wieder bei 100.` : `Wieder bei 100 nach ${monate(b.zurueck)}.`}`
  if (raus == null) return <p className="fazit" aria-live="polite"><b>Durchgehalten. Am Ende {num(b.schluss, 0)}{geld}.</b> {weg}</p>
  const s = mein[mein.length - 1], diff = Math.round(s) - Math.round(b.schluss)
  return <p className="fazit" aria-live="polite"><b>Ausgestiegen im {am(raus)} bei {num(mein[raus], 0)}. Am Ende {num(s, 0)}{geld}.</b> Durchhalten hätte {num(b.schluss, 0)} gebracht. {Math.abs(diff) < 1 ? 'Es war am Ende egal.' : diff > 0 ? `Dein Ausstieg war ${num(diff, 0)} Dollar wert.` : `Dein Ausstieg hat ${num(-diff, 0)} Dollar gekostet.`}</p>
}

function Uebersicht({ mix, real }: { mix: number[]; real: boolean }) {
  const z = KRISEN.map((k) => ({ k, ...bilanz(verlauf(k, mix, real)) }))
  return (
    <>
      <Glaeser liste={z.map((q) => ({ name: TEXTE[q.k].jahr, stand: stand(q.tief), wert: num(q.tief, 0), farbe: '--t3' }))} strich={STRICH} />
      <table className="krisentafel"><thead><tr><th>Krise</th><th>Tief</th><th>Wieder bei 100</th><th>Am Ende</th></tr></thead>
        <tbody>{z.map((q) => <tr key={q.k}><th scope="row">{TEXTE[q.k].name}</th><td>{num(q.tief, 0)}</td><td>{q.wann === 0 ? 'nie darunter' : q.zurueck == null ? (laenge(q.k) < DAUER ? 'noch nicht' : 'nicht in 10 Jahren') : `nach ${monate(q.zurueck)}`}</td><td>{num(q.schluss, 0)}</td></tr>)}</tbody></table>
      <p className="note">„Am Ende“ heißt nach zehn Jahren, bei Corona und Zinsschock nach {num(laenge('2020') / 12, 1)} und {num(laenge('2022') / 12, 1)} Jahren.</p>
    </>
  )
}

function Helfer({ real }: { real: boolean }) {
  const z = KRISEN.map((k) => ({ k, ...helfer(k, real) }))
  return (
    <table className="krisentafel helfer"><thead><tr><th>Krise</th>{ANLAGEN.map((a) => <th key={a}>{NAMEN[a][1]}</th>)}</tr></thead>
      <tbody>{z.map((q) => <tr key={q.k}><th scope="row">{TEXTE[q.k].jahr}<small>{q.monat} Monate</small></th>{q.werte.map((w, i) => { const s = Math.min(1, Math.abs(w) / 0.4); return <td key={ANLAGEN[i]}><span style={{ background: `color-mix(in srgb, var(${w >= 0 ? '--green' : '--pink'}) ${Math.round(12 + s * 48)}%, transparent)` }}>{w > 0.005 ? '+' : ''}{pct(w, 0)}</span></td> })}</tr>)}</tbody></table>
  )
}
