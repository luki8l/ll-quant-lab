import { useState } from 'react'
import b from '../data/bilanz.json'
import { num, pct } from '../lib/fmt'
import { Glaeser, GELB, GRUEN, ROSA, Zahlen } from './Bilder'

const FARBE: Record<string, string> = { haelt: GRUEN, teils: GELB, kippt: ROSA }
const wert = (x: number, e: string) => (e === 'Sharpe' ? num(x, 2) : `${num(x, 2)} ${e}`)
const vz = (x: number) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), 1)}`

/** Wie viel vom Vorteil aus dem Paper in unserem Test vor Kosten übrig blieb. Zahlen aus lab/bilanz.py. */
export function Bilanz() {
  const [auf, setAuf] = useState(false), z = b.zeilen, halb = Math.ceil(z.length / 2)
  const glas = (x: (typeof z)[number]) => ({ name: x.name, stand: Math.min(x.rest, 1), wert: pct(x.rest, 0), farbe: FARBE[x.urteil] })
  return (
    <section className="pad bilanz" id="bilanz">
      <h2>Was vom Versprechen übrig bleibt</h2>
      <p className="lead">Für {z.length} Strategien kennen wir die Zahl aus dem Paper. Wir haben dieselbe Regel auf Jahre gerechnet, die das Paper nicht kannte. Jedes Glas zeigt, wie viel vom Vorteil vor Kosten übrig blieb.</p>
      {!auf ? <button className="btn" onClick={() => setAuf(true)}>Bilanz zeigen (verrät {z.length} Ergebnisse)</button> : <>
        <Zahlen liste={[['Im Mittel übrig', pct(b.median_rest, 0)], ['Nach Kosten im Plus', `${b.nach_kosten_plus} von ${z.length}`], [`${b.verfall_signale} Signale, Frage 1`, pct(b.verfall_rest, 0)]]} />
        <Glaeser liste={z.slice(0, halb).map(glas)} strich={b.verfall_rest} />
        <Glaeser liste={z.slice(halb).map(glas)} strich={b.verfall_rest} />
        <p className="note">Volles Glas: Alles, was das Paper versprach, ist noch da. Gestrichelt: der Rest bei {b.verfall_signale} Aktien-Signalen nach der Veröffentlichung, aus Frage 1. Farbe: unser Urteil, nach Kosten.</p>
        <ul className="bilanzliste">{z.map((x) => <li key={x.id}><a href={`#${x.id}`}><i style={{ background: FARBE[x.urteil] }} /><span><b>{x.name}</b><small>{x.wie}, vor Kosten: Paper {wert(x.paper, x.einheit)}, wir {wert(x.wir, x.einheit)}. Nach Kosten bei uns {vz(x.netto)} pro Jahr.</small></span></a></li>)}</ul>
        <p className="note">Unsere acht eigenen Tests landen fast genau dort, wo Frage 1 für {b.verfall_signale} Signale lag. Ein veröffentlichter Vorteil ist selten erfunden, aber meist zu zwei Dritteln weg, und den Rest fressen oft die Kosten.</p>
      </>}
    </section>
  )
}
