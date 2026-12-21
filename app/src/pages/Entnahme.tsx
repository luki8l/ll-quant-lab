import { useEffect, useMemo, useRef, useState } from 'react'
import { MIXE, NAMEN, QUELLEN } from '../content/krisen'
import { store } from '../lib/data'
import { ANLAGEN, auswerten, ende, lauf, monat, type Regel, type Wahl as Einstellung } from '../lib/entnahme'
import { monthYear, num, pct } from '../lib/fmt'
import { Glaeser, GRAU, Wahl, Zahlen } from '../parts/Bilder'
import { Umschalter } from '../parts/Umschalter'

const TON = ['--t1', '--t2', '--t3', '--t4', '--t5']
const START: Einstellung = { mix: [60, 40, 0, 0, 0], satz: 0.04, jahre: 30, kosten: 0.005, regel: 'betrag' }
const DAUERN: ['20' | '30' | '40' | '50', string][] = [['20', '20 Jahre'], ['30', '30 Jahre'], ['40', '40 Jahre'], ['50', '50 Jahre']]
const jahre = (monate: number) => `${num(monate / 12, monate % 12 ? 1 : 0)} Jahren`

export function Entnahme() {
  const [w, setW] = useState<Einstellung>(() => ({ ...START, ...store.get('entnahme', {}) }))
  const [misch, setMisch] = useState(false), [wahl, setWahl] = useState<number | null>(null)
  useEffect(() => store.set('entnahme', w), [w])
  const e = useMemo(() => auswerten(w), [w.mix.join(), w.satz, w.jahre, w.kosten, w.regel])
  const summe = w.mix.reduce((a, b) => a + b, 0), i = wahl != null && wahl < e.starts ? wahl : e.schlimmster
  const setze = (x: Partial<Einstellung>) => { setW({ ...w, ...x }); setWahl(null) }
  const anteil = w.regel === 'anteil'
  return (
    <div className="entnahmeseite">
      <section className="pad">
        <Umschalter an="entnahme" />
        <h1>Wie viel darf die Familie entnehmen?</h1>
        <p className="lead">Du hast 100 Dollar und nimmst jedes Jahr einen Teil heraus. Wir spielen das für jeden Startmonat seit 1926 durch. So siehst du, wie oft das Geld gereicht hätte.</p>
        <div className="entnahmewahl">
          <div>
            <h3>Dein Mix</h3>
            <div className="chips" role="group" aria-label="Dein Mix">
              {MIXE.map(([name, m]) => <button key={name} aria-pressed={w.mix.join() === m.join()} onClick={() => setze({ mix: m })}>{name}</button>)}
              <button aria-expanded={misch} aria-pressed={!MIXE.some(([, m]) => m.join() === w.mix.join())} onClick={() => setMisch(!misch)}>Selbst mischen</button>
            </div>
            {misch && <div className="taps regler">{ANLAGEN.map((a, j) => <label key={a} style={{ '--c': `var(${TON[j]})` } as React.CSSProperties}><span>{NAMEN[a][0]}<b>{pct(summe ? w.mix[j] / summe : 0, 0)}</b></span><input type="range" min={0} max={100} step={5} value={w.mix[j]} onChange={(ev) => setze({ mix: w.mix.map((y, k) => (k === j ? Number(ev.target.value) : y)) })} /></label>)}</div>}
          </div>
          <div>
            <h3>So wird entnommen</h3>
            <Wahl<Regel> name="Regel" werte={[['betrag', 'Fester Betrag'], ['anteil', 'Fester Anteil']]} an={w.regel} setzen={(regel) => setze({ regel })} />
            <p className="note">{anteil ? 'Jeden Monat ein Zwölftel des Satzes vom aktuellen Vermögen. Das Geld geht nie aus, dafür schwankt das Einkommen.' : 'Im ersten Jahr der Satz vom Startvermögen. Danach steigt der Betrag mit den Preisen, damit die Kaufkraft gleich bleibt.'}</p>
          </div>
          <div className="taps">
            <label style={{ '--c': 'var(--ink)' } as React.CSSProperties}><span>Entnahme pro Jahr<b>{pct(w.satz, 1)}</b></span><input type="range" min={10} max={100} step={1} value={Math.round(w.satz * 1000)} aria-valuetext={pct(w.satz, 1)} onChange={(ev) => setze({ satz: Number(ev.target.value) / 1000 })} /></label>
            <label style={{ '--c': 'var(--ink)' } as React.CSSProperties}><span>Kosten pro Jahr<b>{pct(w.kosten, 1)}</b></span><input type="range" min={0} max={20} step={1} value={Math.round(w.kosten * 1000)} aria-valuetext={pct(w.kosten, 1)} onChange={(ev) => setze({ kosten: Number(ev.target.value) / 1000 })} /></label>
          </div>
          <div>
            <h3>Wie lange</h3>
            <Wahl name="Dauer" werte={DAUERN} an={String(w.jahre) as '30'} setzen={(j) => setze({ jahre: Number(j) })} />
          </div>
        </div>
        {!summe ? <p className="lead">Wähl mindestens eine Anlage.</p> : <>
          <Glaeser liste={[
            anteil ? { name: 'Einkommen im schlechtesten Monat', stand: e.tief, wert: pct(e.tief, 0), farbe: GRAU } : { name: 'Geld reicht', stand: e.reicht, wert: pct(e.reicht, 0), farbe: GRAU },
            { name: 'Vermögen erhalten', stand: e.erhalten, wert: pct(e.erhalten, 0), farbe: GRAU },
          ]} />
          <p className="note">{anteil ? `Links: Wie weit das Einkommen in Kaufkraft im schlimmsten Monat unter dem ersten Monat lag, über alle ${num(e.starts, 0)} Starts.` : `Links: Bei wie vielen der ${num(e.starts, 0)} Starts das Geld ${w.jahre} Jahre lang gereicht hat.`} Rechts: Wie oft am Ende in Kaufkraft noch mindestens die 100 Dollar vom Start da waren. Das ist das Ziel, wenn das Vermögen auch die nächste Generation tragen soll.</p>
          <Zahlen liste={[['Höchster sicherer Satz', pct(e.sicher, 1)], ['Reicht in 90 % der Fälle', pct(e.sicher90, 1)], ['Schlechtester Start', monthYear(`${monat(e.schlimmster)}-01`)]]} />
          <p className="note">{anteil ? 'Diese drei Zahlen gelten zum Vergleich für den festen Betrag. ' : ''}Sicher heißt hier: Mit festem Betrag hätte das Geld bei jedem Start seit 1926 {w.jahre} Jahre gereicht, mit diesem Mix und diesen Kosten. {e.schlimmster_weg == null ? 'Beim schlechtesten Start war am Ende am wenigsten übrig.' : `Beim schlechtesten Start war das Geld nach ${jahre(e.schlimmster_weg)} weg.`}</p>
        </>}
      </section>
      {summe > 0 && <section className="pad dark">
        <h2>Jeder Startmonat einzeln</h2>
        <p className="lead">Jeder Strich ist ein Start. Nach oben: was nach {w.jahre} Jahren in Kaufkraft übrig war. Nach unten: wie viele Jahre gefehlt haben, als das Geld weg war. Tipp auf einen Strich.</p>
        <Streifen e={e} n={e.n} i={i} waehle={setWahl} />
        <p className="note">Graue Striche nach oben: Das Geld hat gereicht. Kräftige Striche nach unten: Das Geld war weg, die Länge zeigt die fehlenden Jahre. Gestrichelt: 100, so viel wie am Start.</p>
        <Pfad e={e} w={w} i={i} />
      </section>}
      <section className="pad">
        <h2>Was du dabei wissen musst</h2>
        <ul className="punkte">
          <li>Nur US-Daten. Die USA waren im 20. Jahrhundert einer der besten Märkte der Welt. In anderen Ländern wäre weniger gegangen.</li>
          <li>Die Starts überlappen sich. {num(e.starts, 0)} Starts über {w.jahre} Jahre sind keine {num(e.starts, 0)} unabhängigen Versuche, sondern nur wenige verschiedene Zeitalter.</li>
          <li>Monatsmittel glätten, keine Steuern. Gold und Rohstoffe wie im Krisen-Simulator, Rohstoffe als reine Preise.</li>
          <li>Kosten sind alles, was jedes Jahr abgeht: Fonds, Depot, Beratung. Ein Prozentpunkt Kosten kostet fast einen Prozentpunkt Entnahme.</li>
          <li>Die Rechnung im Browser ist gegen eine zweite in Python geprüft. Die Regeln standen fest, bevor wir die erste Zahl gesehen haben.</li>
        </ul>
        <p className="note">Quellen: {QUELLEN.map(([n, u], k) => <span key={u}>{k ? ', ' : ''}<a href={u}>{n}</a></span>)}. Daten bis {monthYear(`${ende}-01`)}. Keine Anlageberatung.</p>
      </section>
    </div>
  )
}

type Ergebnis = ReturnType<typeof auswerten>

/** Ein Strich je Start: oben der Endwert in Kaufkraft, unten die fehlenden Jahre. */
function Streifen({ e, n, i, waehle }: { e: Ergebnis; n: number; i: number; waehle: (i: number) => void }) {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(640)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 640)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const H = 240, NULL = 166, OBEN = 26, UNTEN = H - 22, s = e.starts
  const enden = e.laeufe.map((x) => x.ende), grenze = Math.min(1000, Math.max(200, Math.ceil([...enden].sort((a, b) => a - b)[Math.floor(s * 0.95)] / 100) * 100))
  const x = (k: number) => 2 + (k / Math.max(1, s - 1)) * (W - 4)
  const y = (v: number) => NULL - (Math.min(v, grenze) / grenze) * (NULL - OBEN)
  const fehlt = (k: number) => { const g = e.laeufe[k].weg; return g == null ? 0 : (n - g) / n }
  let gut = '', weg = ''
  for (let k = 0; k < s; k++) {
    const X = x(k).toFixed(1), f = fehlt(k)
    if (e.laeufe[k].weg == null) gut += `M${X} ${NULL}V${y(enden[k]).toFixed(1)}`
    else weg += `M${X} ${NULL}V${(NULL + f * (UNTEN - NULL - 6)).toFixed(1)}`
  }
  const jahre = [1930, 1940, 1950, 1960, 1970, 1980, 1990, 2000, 2010].filter((j) => { const k = (j - 1926) * 12; return k >= 0 && k < s })
  const pick = (ev: React.PointerEvent<SVGSVGElement>) => { const r = ev.currentTarget.getBoundingClientRect(); waehle(Math.max(0, Math.min(s - 1, Math.round(((ev.clientX - r.left - 2) / (r.width - 4)) * (s - 1))))) }
  const strich = Math.max(1, (W - 4) / s)
  return (
    <svg ref={ref} className="streifen" height={H} role="img" aria-label={`${num(s, 0)} Startmonate. ${pct(e.reicht, 0)} reichten, ${pct(e.erhalten, 0)} erhielten das Vermögen.`} onPointerMove={pick} onPointerDown={pick}>
      <path d={gut} stroke="var(--past)" strokeWidth={strich} />
      <path d={weg} stroke="var(--ink)" strokeWidth={strich} />
      <line x1={0} x2={W} y1={y(100)} y2={y(100)} stroke="var(--ink)" strokeDasharray="4 4" strokeWidth={1} />
      <text x={2} y={12} fontSize="12" fill="var(--soft)">Übrig nach {e.n / 12} Jahren, oben abgeschnitten bei {grenze}</text>
      <line x1={0} x2={W} y1={OBEN} y2={OBEN} stroke="var(--line)" strokeDasharray="2 4" />
      <line x1={0} x2={W} y1={NULL} y2={NULL} stroke="var(--line)" />
      <line x1={x(i)} x2={x(i)} y1={OBEN - 6} y2={UNTEN} stroke="var(--ink)" strokeWidth={2} />
      <circle cx={x(i)} cy={e.laeufe[i].weg == null ? y(enden[i]) : NULL} r={5} fill="var(--bg)" stroke="var(--ink)" strokeWidth={2} />
      {jahre.map((j) => <text key={j} x={x((j - 1926) * 12)} y={H - 6} textAnchor="middle" fontSize="12" fill="var(--soft)">{j}</text>)}
    </svg>
  )
}

/** Der gewählte Start: Vermögen in Kaufkraft, beim festen Anteil auch das Einkommen. 100 heißt so viel wie am Start. */
function Pfad({ e, w, i }: { e: Ergebnis; w: Einstellung; i: number }) {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(640)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 640)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const p = { wert: [] as number[], einkommen: [] as number[] }, x0 = lauf(e.m, i, e.n, w.satz, w.kosten, w.regel, p)
  const H = 200, T = 14, B = H - 24, anteil = w.regel === 'anteil', alle = [...p.wert, ...(anteil ? p.einkommen.map((v) => v * 100) : []), 120]
  const hoch = Math.max(...alle), X = (t: number) => 2 + (t / e.n) * (W - 4), Y = (v: number) => B - (v / hoch) * (B - T)
  const linie = (v: number[]) => v.map((y, t) => `${t ? 'L' : 'M'}${X(t).toFixed(1)} ${Y(y).toFixed(1)}`).join('')
  const s = monat(i)
  const satz = x0.weg != null ? `Das Geld war nach ${jahre(x0.weg)} weg, im ${monthYear(`${monat(i + x0.weg)}-01`)}.` : `Nach ${w.jahre} Jahren waren noch ${num(x0.ende, 0)} von 100 übrig, in Kaufkraft.${anteil ? ` Das Einkommen fiel bis auf ${pct(x0.tief, 0)} vom ersten Monat.` : ''}`
  return (
    <div className="pfad">
      <p className="lage"><b>Start {monthYear(`${s}-01`)}:</b> {satz}{i === e.schlimmster ? ' Das war der schlechteste Start.' : ''}</p>
      <svg ref={ref} height={H} role="img" aria-label={`Start ${monthYear(`${s}-01`)}. ${satz}`}>
        <line x1={0} x2={W} y1={Y(100)} y2={Y(100)} stroke="var(--line)" strokeDasharray="4 4" />
        {anteil && <path d={linie(p.einkommen.map((v) => v * 100))} fill="none" stroke="var(--past)" strokeWidth={2} />}
        <path d={linie(p.wert)} fill="none" stroke="var(--ink)" strokeWidth={2.5} />
        {x0.weg != null && <circle cx={X(x0.weg)} cy={Y(0)} r={5} fill="var(--ink)" />}
        {[0, 10, 20, 30, 40, 50].filter((j) => j <= w.jahre).map((j) => <text key={j} x={X(j * 12)} y={H - 6} textAnchor={j ? (j === w.jahre ? 'end' : 'middle') : 'start'} fontSize="12" fill="var(--soft)">{j ? `${j} J.` : s.slice(0, 4)}</text>)}
      </svg>
      <p className="note">Dunkel: Vermögen in Kaufkraft{anteil ? '. Grau: Einkommen im Vergleich zum ersten Monat' : ''}. Gestrichelt: 100, so viel wie am Start.</p>
    </div>
  )
}
