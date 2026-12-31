import { useEffect, useState } from 'react'
import { monthYear, num, pct } from '../lib/fmt'
import { KONTO, SORTEN } from '../lib/minifonds'

const FARBE = ['var(--pink)', 'var(--amber)', 'var(--green)'], FRAGE = ['Kurs seit einem Jahr, ohne den letzten Monat', 'Gewinn je Dollar Aktienkurs', 'Rohgewinn je Dollar Vermögen']
const dollar = (x: number) => `${x < -0.5 ? '−' : ''}${num(Math.abs(x), 0)}\u00a0$`, plus = (x: number) => `${x > 0.5 ? '+' : ''}${dollar(x)}`

/** Das Original aus dem Post, Monat für Monat mit echten Aktien: drei Listen, Stimmen, Aufträge, Ergebnis. */
export function Kontobuch({ start }: { start: number }) {
  const [j, setJ] = useState(start), [an, setAn] = useState(false), m = KONTO[j], n = KONTO.length
  useEffect(() => { if (!an) return; const i = setInterval(() => setJ((x) => { if (x >= n - 1) { setAn(false); return x } return x + 1 }), 700); return () => clearInterval(i) }, [an, n])
  const halten = m.posten.filter((x) => x.ziel > 0), handel = m.posten.filter((x) => Math.abs(x.ziel - x.davor) * m.start >= 50), basis = m.start - m.kosten
  return (
    <div className="konto">
      <div className="kontokopf">
        <p><strong>{monthYear(`${m.monat}-01`)}</strong></p>
        <p>Kontostand am ersten Handelstag <b>{dollar(m.start)}</b></p>
      </div>
      <input type="range" min={0} max={n - 1} value={j} aria-label="Monat" aria-valuetext={monthYear(`${m.monat}-01`)} onChange={(e) => { setAn(false); setJ(Number(e.target.value)) }} />
      <div className="chips"><button onClick={() => { if (j >= n - 1) setJ(0); setAn(!an) }}>{an ? 'Anhalten' : 'Abspielen'}</button><button disabled={j >= n - 1} onClick={() => { setAn(false); setJ(j + 1) }}>Nächster Monat</button></div>
      <h3>Drei Ranglisten, je zwei Gewinner</h3>
      <div className="listen">{m.listen.map((l, s) => <section key={s} style={{ '--c': FARBE[s] } as React.CSSProperties}><h4>{SORTEN[s]}</h4><small>{FRAGE[s]}</small><ol>{l.slice(0, 5).map(([a, wert], k) => <li key={a} className={k < 2 ? 'dabei' : undefined}><span>{a}</span><b>{pct(wert, wert >= 1 ? 0 : s ? 1 : 0)}</b></li>)}</ol></section>)}</div>
      <h3>Stimmen zusammenlegen, bei 30 % ist Schluss</h3>
      <ul className="stimmen">{halten.map((x) => <li key={x.aktie}><span><b>{x.aktie}</b> {x.name}</span><div>{x.von.map((v, s) => v && <i key={s} style={{ background: FARBE[s], opacity: x.summe > x.ziel && s === x.von.lastIndexOf(true) ? 0.3 : 1 }} />)}</div><b>{pct(x.ziel, 0)}</b></li>)}<li className="bar"><span>Cash</span><div><i style={{ width: `${(m.cash / 0.45) * 100}%` }} /></div><b>{pct(m.cash, 0)}</b></li></ul>
      <div className="two">
        <div>
          <h3>Aufträge zur Eröffnung</h3>
          <table><tbody>{handel.map((x) => { const d = (x.ziel - x.davor) * m.start; return <tr key={x.aktie}><td>{x.aktie}</td><td>{x.davor === 0 ? 'neu kaufen' : x.ziel === 0 ? 'ganz verkaufen' : d > 0 ? 'nachkaufen' : 'teilweise verkaufen'}</td><td>{dollar(Math.abs(d))}</td></tr> })}<tr><td>Gebühren</td><td>0,10 % auf {dollar(m.gehandelt)}</td><td>{plus(-m.kosten)}</td></tr></tbody></table>
        </div>
        <div>
          <h3>Was am Monatsende dasteht</h3>
          <table><tbody>{[...halten].sort((a, b) => b.ziel * b.rendite - a.ziel * a.rendite).map((x) => <tr key={x.aktie}><td>{x.aktie}</td><td>{x.weg ? 'von der Börse, ' : ''}{x.rendite > 0 ? '+' : ''}{pct(x.rendite)}</td><td>{plus(basis * x.ziel * x.rendite)}</td></tr>)}<tr><td>Zinsen, Gebühren</td><td /><td>{plus(m.zins - m.kosten)}</td></tr><tr className="summe"><td>Neuer Stand</td><td>{m.ende >= m.start ? '+' : ''}{pct(m.ende / m.start - 1)}</td><td>{dollar(m.ende)}</td></tr></tbody></table>
        </div>
      </div>
    </div>
  )
}
