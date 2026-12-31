import { useEffect, useState } from 'react'
import { day, monthYear, num, pct } from '../lib/fmt'
import { firma } from '../lib/minifonds'
import { Wahl } from './Bilder'

type Name = 'original' | 'sieger' | 'forum'
interface Stand { wert: number; bar: number; positionen: { aktie: string; anteil: number; seit: number | null }[]; monate: { monat: string; rendite: number; fertig: boolean }[] }
interface Daten { stand: string; eintraege: number; bis?: string; letzter: { tag: string; kauf: string; monat: string } | null; fonds?: Record<Name, Stand> & { gleich: { wert: number }; spy: { wert: number } } }
const FONDS: [Name, string, string][] = [['original', 'Original', 'Je zwei Aktien aus Momentum, Value und Quality, wie im Post.'], ['sieger', 'Sieger bis 2020', 'Je zwei Aktien aus Momentum und Quality, mit Halteband, je Strategie aus zwei Branchen, ruhige Aktien höher gewichtet.'], ['forum', 'Fünf aus dem Forum', 'Die fünf Aktien am weitesten über ihrem 200-Tage-Schnitt. Gewinner werden nicht gekürzt.']]
const vz = (x: number) => `${x >= 0.0005 ? '+' : ''}${pct(x)}`

/** Papierdepot, Teil 4. Alles kommt aus mini.json, das der tägliche Lauf schreibt. */
export function MiniLive() {
  const [d, setD] = useState<Daten | null>(null), [n, setN] = useState<Name>('original')
  useEffect(() => { fetch('mini.json').then((r) => (r.ok ? r.json() : Promise.reject())).then(setD, () => {}) }, [])
  const f = d?.fonds, x = f?.[n], gekauft = d?.letzter && d.bis && d.bis >= d.letzter.kauf
  return (
    <section className="pad dark" id="minilive">
      <h2>Jetzt live</h2>
      <p className="lead">Ein Rückblick kann sich selbst belügen, die Zukunft nicht. Drei Fonds laufen ab dem 4. Januar 2027 mit Spielgeld weiter. Am letzten Handelstag jedes Monats wird die Auswahl eingefroren, gekauft wird zur nächsten Eröffnung.</p>
      {!f || !x || !d.letzter ? <p className="satz gap">Die erste Auswahl fällt nach Börsenschluss am 31. Dezember 2026.</p> : <>
        <dl className="big vier">{FONDS.map(([k, name]) => <div key={k}><dt>{name}</dt><dd>{vz(f[k].wert / 100 - 1)}</dd></div>)}<div><dt>S&P 500</dt><dd>{vz(f.spy.wert / 100 - 1)}</dd></div></dl>
        <p className="note">{gekauft ? `Seit 4. Januar 2027, Stand ${day(d.bis!)}. Alle Aktien zu gleichen Teilen: ${vz(f.gleich.wert / 100 - 1)}.` : `Ausgewählt am ${day(d.letzter.tag)}, gekauft wird am ${day(d.letzter.kauf)} zur Eröffnung.`}</p>
        <div className="gap"><Wahl name="Fonds" an={n} setzen={setN} werte={FONDS.map(([k, name]) => [k, name])} /></div>
        <p className="note">{FONDS.find(([k]) => k === n)![2]} Auswahl für {monthYear(`${d.letzter.monat}-01`)}:</p>
        <ul className="liveliste">{x.positionen.map((p) => <li key={p.aktie}><b>{p.aktie}</b><span>{firma(p.aktie.replace('-', '.'), d.letzter!.monat)}</span><i style={{ width: `${Math.min(100, p.anteil * 250)}%` }} /><em>{pct(p.anteil, 0)}</em><strong>{p.seit == null || !gekauft ? '' : vz(p.seit)}</strong></li>)}{x.bar > 0.002 && <li><b>Cash</b><span /><i className="cash" style={{ width: `${Math.min(100, x.bar * 250)}%` }} /><em>{pct(x.bar, 0)}</em><strong /></li>}</ul>
        <p className="note">Kein Kaufsignal. {num(d.eintraege, 0)} {d.eintraege === 1 ? 'Monat' : 'Monate'} eingefroren, nachträglich geändert wird nichts.</p>
      </>}
    </section>
  )
}
