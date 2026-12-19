import { useState } from 'react'
import { PAPERS, type PaperText, QUEUE, VERDICT, type Verdict, verdictOf } from '../content/papers'
import { papers, store } from '../lib/data'
import { num, pct } from '../lib/fmt'
import { LineChart } from '../parts/LineChart'
import { Pruefung, Umbau } from '../parts/Umbau'

type Guess = 'ja' | 'nein' | 'offen'
const points = (g: Guess, v: Verdict) => (g === 'offen' ? 0 : v === 'teils' ? 0.5 : (g === 'ja') === (v === 'haelt') ? 1 : 0)

export function Papers() {
  const [tips, setTips] = useState<Record<string, Guess>>(() => store.get('tipps', {}))
  const tip = (id: string, g: Guess) => { const n = { ...tips, [id]: g }; setTips(n); store.set('tipps', n) }
  const played = PAPERS.filter((p) => tips[p.id] && tips[p.id] !== 'offen'), score = played.reduce((a, p) => a + points(tips[p.id], verdictOf(p.id)), 0)
  return (
    <>
      <section className="pad">
        <h1>Hält die Idee?</h1>
        <p className="lead">Wir bauen bekannte Finanzpapers und eigene Ideen nach und prüfen sie mit Daten, die sie nicht kannten. Tipp zuerst, dann lösen wir auf.</p>
        <div className="score">{played.length ? <><strong>{num(score, score % 1 ? 1 : 0)}</strong><span>von {played.length} {played.length === 1 ? 'Tipp' : 'Tipps'} richtig<br />{PAPERS.length} Fragen im Labor</span></> : <><strong>{PAPERS.length}</strong><span>Fragen warten<br />auf deinen Tipp</span></>}{Object.keys(tips).length > 0 && <button onClick={() => { setTips({}); store.set('tipps', {}) }}>Neu starten</button>}</div>
      </section>
      {PAPERS.map((p) => <Card key={p.id} p={p} tip={tips[p.id]} onTip={(g) => tip(p.id, g)} />)}
      <section className="pad dark" id="warteschlange">
        <h2>Als Nächstes im Labor</h2>
        <ol className="queue">{QUEUE.map(([t, a, u]) => <li key={t}><b>{t}</b><a href={u}>{a}</a></li>)}</ol>
      </section>
    </>
  )
}

function Card({ p, tip, onTip }: { p: PaperText; tip?: Guess; onTip: (g: Guess) => void }) {
  const v = verdictOf(p.id), pt = tip ? points(tip, v) : 0
  return (
    <article className="pad paper" id={p.id}>
      <div className="two">
        <div>
          <h2>{p.frage}</h2>
          <p>{p.idee}</p>
          <p className="src"><a href={p.url}>{p.autoren}</a>: {p.titel}</p>
        </div>
        {!tip ? (
          <div className="guess"><p>Was glaubst du?</p><div><button className="solid" onClick={() => onTip('ja')}>Ja</button><button className="solid" onClick={() => onTip('nein')}>Nein</button></div><button className="plain" onClick={() => onTip('offen')}>Ohne Tipp auflösen</button></div>
        ) : (
          <div className="reveal" aria-live="polite">
            <p className={`stamp ${v}`}>{VERDICT[v]}</p>
            {tip !== 'offen' && <p className="pt">{pt === 1 ? 'Richtig getippt.' : pt ? 'Halber Punkt: Beides stimmt ein bisschen.' : 'Daneben. Genau deshalb testen wir.'}</p>}
            <p>{p.antwort}</p>
          </div>
        )}
      </div>
      {tip && <div className="two proof">
        {p.id === 'endversion' ? <Pruefung /> : p.id === 'umbau' ? <Umbau /> : p.id === 'hrp' ? <Hrp /> : <PaperChart id={p.id} p={p} />}
        <div><h3>Der Haken</h3><p>{p.haken}</p><h3 className="gap">Was daraus wird</h3><p>{p.folge}</p>{p.mehr && <a className="btn" href={p.mehr.url}>{p.mehr.label}</a>}{p.gegen && <p className="src">Gegenpaper: <a href={p.gegen.url}>{p.gegen.label}</a></p>}</div>
      </div>}
    </article>
  )
}

function PaperChart({ id, p }: { id: 'faber' | 'tsmom' | 'volmanaged'; p: PaperText }) {
  const k = papers[id].kurve, [y, m] = k.start.split('-').map(Number), [cy, cm] = k.schnitt.split('-').map(Number)
  const ym = (i: number) => { const t = m - 1 + i; return [y + Math.floor(t / 12), (t % 12) + 1] }
  const cut = (cy - y) * 12 + cm - m
  return <LineChart label={`${p.regel} gegen ${p.halten}`} lines={[{ name: p.regel!, color: 'var(--blue)', values: k.regel, width: 3 }, { name: p.halten!, color: 'var(--past)', values: k.halten }]} yearAt={(i) => ym(i)[0]} labelAt={(i) => `${String(ym(i)[1]).padStart(2, '0')}/${ym(i)[0]}, 100 zum Teststart, logarithmisch`} cut={cut > 2 ? { i: cut, label: 'erschienen' } : undefined} />
}

const M = [['hrp', 'Cluster (HRP)'], ['ivp', 'Einfache Formel'], ['minvar', 'Minimum-Varianz'], ['gleich', 'Alles gleich']] as const
function Hrp() {
  const [m, setM] = useState<(typeof M)[number][0]>('hrp'), h = papers.hrp, s = h.methoden[m], max = Math.max(...Object.values(h.methoden).flatMap((x) => x.gewichte))
  const rows: [string, number][] = [['Im Labor, simulierte Daten', h.simulation.gegen_ivp], ['Echte ETFs seit Juli 2016', h.echt.gegen_ivp]]
  return (
    <div className="hrp">
      <h3>Varianz der Cluster-Methode gegen die einfache Formel</h3>
      {rows.map(([n, v]) => <div className="split" key={n}><span>{n}<b>{v > 0 ? '+' : ''}{pct(v, 0)}</b></span><div><i className={v > 0 ? 'bad' : 'good'} style={{ width: `${Math.abs(v) * 130}%`, [v > 0 ? 'left' : 'right']: '50%' }} /></div></div>)}
      <h3 className="gap">So verteilt jede Methode das Geld</h3>
      <div className="chips">{M.map(([k, n]) => <button key={k} aria-pressed={k === m} onClick={() => setM(k)}>{n}</button>)}</div>
      <ul className="morph">{h.anlagen.map((a, i) => <li key={a}><span>{a}</span><i style={{ width: `${(s.gewichte[i] / max) * 100}%` }} /><b>{pct(s.gewichte[i], 0)}</b></li>)}</ul>
      <p className="note">Schwankung {pct(s.vola)}, größter Verlust {pct(s.maxdd, 0)}, Rendite {pct(s.rendite)} pro Jahr. Durchschnittliche Gewichte seit Juli 2016.</p>
    </div>
  )
}
