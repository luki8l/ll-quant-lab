import { useEffect, useState } from 'react'
import { type Art, type Artikel, type Eintrag, EINTRAEGE, laden, urteilVon } from '../content/blog'
import { PAPERS, type PaperText, QUEUE, VERDICT, type Verdict } from '../content/papers'
import { papers, store } from '../lib/data'
import { day, num, pct } from '../lib/fmt'
import { LineChart } from '../parts/LineChart'
import { Bilanz } from '../parts/Bilanz'
import { Rohr } from '../parts/Rohr'
import { Pruefung, Umbau } from '../parts/Umbau'

type Guess = 'ja' | 'nein' | 'offen'
const points = (g: Guess, v: Verdict) => (g === 'offen' ? 0 : v === 'teils' ? 0.5 : (g === 'ja') === (v === 'haelt') ? 1 : 0)
const ARTEN: Art[] = ['Depot', 'Aktien', 'Krypto', 'Handwerk']

export function Papers({ ziel }: { ziel: string | null }) {
  const [tips, setTips] = useState<Record<string, Guess>>(() => store.get('tipps', {}))
  const tip = (id: string, g: Guess) => { const n = { ...tips, [id]: g }; setTips(n); store.set('tipps', n) }
  const e = EINTRAEGE.find((x) => x.id === ziel)
  return e ? <Beitrag key={e.id} e={e} tip={tips[e.id]} onTip={(g) => tip(e.id, g)} offen={EINTRAEGE.filter((x) => !tips[x.id] && x.id !== e.id)} /> : <Uebersicht tips={tips} neu={() => { setTips({}); store.set('tipps', {}) }} />
}

function Uebersicht({ tips, neu }: { tips: Record<string, Guess>; neu: () => void }) {
  const [art, setArt] = useState<Art | null>(null)
  const played = EINTRAEGE.filter((p) => tips[p.id] && tips[p.id] !== 'offen'), score = played.reduce((a, p) => a + points(tips[p.id], urteilVon(p.id)), 0)
  const liste = EINTRAEGE.filter((e) => !art || e.art === art)
  return (
    <>
      <section className="pad">
        <h1>Hält die Idee?</h1>
        <p className="lead">Wir bauen bekannte Finanzpapers und eigene Ideen nach und prüfen sie mit Daten, die sie nicht kannten. Such dir eine Frage aus, tipp zuerst, dann lösen wir auf.</p>
        <p className="zurbilanz"><button className="plain" onClick={() => document.getElementById('bilanz')?.scrollIntoView({ behavior: 'smooth' })}>Zur Bilanz: Was vom Versprechen übrig bleibt</button><a href="#papierdepot">Zum Papierdepot: Hält die Edge auch morgen?</a></p>
        <div className="score">{played.length ? <><strong>{num(score, score % 1 ? 1 : 0)}</strong><span>von {played.length} {played.length === 1 ? 'Tipp' : 'Tipps'} richtig<br />{EINTRAEGE.length} Fragen im Labor</span></> : <><strong>{EINTRAEGE.length}</strong><span>Fragen warten<br />auf deinen Tipp</span></>}{Object.keys(tips).length > 0 && <button onClick={neu}>Neu starten</button>}</div>
        <div className="chips band" role="group" aria-label="Thema"><button aria-pressed={!art} onClick={() => setArt(null)}>Alle</button>{ARTEN.filter((a) => EINTRAEGE.some((e) => e.art === a)).map((a) => <button key={a} aria-pressed={a === art} onClick={() => setArt(a)}>{a}</button>)}</div>
        <ol className="fragenliste">{liste.map((e) => { const v = tips[e.id] ? urteilVon(e.id) : undefined; return <li key={e.id}><a href={`#${e.id}`}><Rohr urteil={v} /><span><b>{e.frage}</b><small>{e.wer}</small></span><em className={v}>{v ? VERDICT[v] : 'Tippen'}</em></a></li> })}</ol>
        <p className="note">Volles Glas: Die Idee hält. Halb voll: Teils. Fast leer: Sie kippt. Gestrichelt: noch offen.</p>
      </section>
      <Bilanz />
      <section className="pad dark" id="warteschlange">
        <h2>Als Nächstes im Labor</h2>
        <ol className="queue">{QUEUE.map(([t, a, u]) => <li key={t}><b>{t}</b><a href={u}>{a}</a></li>)}</ol>
      </section>
    </>
  )
}

const ausPaper = (p: PaperText): Artikel => ({ ...p, titel: `${p.autoren}: ${p.titel}`, Bild: () => (p.id === 'endversion' ? <Pruefung /> : p.id === 'umbau' ? <Umbau /> : p.id === 'hrp' ? <Hrp /> : <PaperChart id={p.id} p={p} />) })

function Beitrag({ e, tip, onTip, offen }: { e: Eintrag; tip?: Guess; onTip: (g: Guess) => void; offen: Eintrag[] }) {
  const alt = PAPERS.find((p) => p.id === e.id), [a, setA] = useState<Artikel | null>(() => (alt ? ausPaper(alt) : null)), [fehler, setFehler] = useState(false)
  useEffect(() => { if (!alt) (laden(e.id) ?? Promise.reject()).then(setA, () => setFehler(true)) }, [alt, e.id])
  const v = urteilVon(e.id), pt = tip ? points(tip, v) : 0, weiter = offen[0] ?? EINTRAEGE[(EINTRAEGE.findIndex((x) => x.id === e.id) + 1) % EINTRAEGE.length]
  return (
    <article className="paper offen">
      <div className="pad">
        <p className="krume"><a href="#papers">Alle Fragen</a><span>{e.art}, {day(e.datum)}</span></p>
        <div className="two">
          <div>
            <h1>{e.frage}</h1>
            {a && <p className="idee">{a.idee}</p>}
            {a && <p className="src"><a href={a.url} target="_blank" rel="noreferrer">{a.titel}</a></p>}
            {fehler && <p className="idee">Dieser Beitrag lädt gerade nicht. Bitte versuch es noch einmal.</p>}
          </div>
          {!tip ? (
            <div className="guess"><p>Was glaubst du?</p><div><button className="solid" onClick={() => onTip('ja')}>Ja</button><button className="solid" onClick={() => onTip('nein')}>Nein</button></div><button className="plain" onClick={() => onTip('offen')}>Ohne Tipp auflösen</button></div>
          ) : (
            <div className="reveal" aria-live="polite">
              <p className={`stamp ${v}`}>{VERDICT[v]}</p>
              {tip !== 'offen' && <p className="pt">{pt === 1 ? 'Richtig getippt.' : pt ? 'Halber Punkt: Beides stimmt ein bisschen.' : 'Daneben. Genau deshalb testen wir.'}</p>}
              {a && <p>{a.antwort}</p>}
            </div>
          )}
        </div>
        {tip && a && <div className="two proof">
          <a.Bild />
          <div>
            <h3>Der Haken</h3><p>{a.haken}</p>
            <h3 className="gap">Was daraus wird</h3><p>{a.folge}</p>{a.mehr && <a className="btn" href={a.mehr.url}>{a.mehr.label}</a>}
            {a.kriterien && <><h3 className="gap">Unsere Messlatte, vorher festgelegt</h3><ul className="fragen">{a.kriterien.map((k) => <li key={k.text}><i className={k.erfuellt ? 'ja' : undefined} role="img" aria-label={k.erfuellt ? 'Erfüllt' : 'Nicht erfüllt'}>{k.erfuellt ? '✓' : '×'}</i><span>{k.text}{a.zeigt && <small>{a.zeigt(k)}</small>}</span></li>)}</ul></>}
            {a.hinweise?.length ? <details><summary>Zu den Daten</summary><ul className="punkte">{a.hinweise.map((h) => <li key={h}>{h}</li>)}</ul></details> : null}
            {a.gegen && <p className="src">Gegenpaper: {a.gegen.url ? <a href={a.gegen.url} target="_blank" rel="noreferrer">{a.gegen.label}</a> : a.gegen.label}</p>}
          </div>
        </div>}
        {tip && <p className="weiter"><a className="btn" href={`#${weiter.id}`}>Nächste Frage</a><span>{weiter.frage}</span></p>}
      </div>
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
