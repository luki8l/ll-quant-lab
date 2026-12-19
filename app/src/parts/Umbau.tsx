import { FUNDS } from '../content/funds'
import { exam, variants } from '../lib/data'
import { num, pct } from '../lib/fmt'

interface S { sharpe: number; maxdd: number }
interface Row { alt: S; neu: S; ganz: S }
const NAMES: Record<string, string> = { P1: 'Allwetter', P2: 'Allwetter 70, Trend 30', P3: 'Allwetter 50, Trend 50', K1: 'Allwetter', K2: 'Aktien 40, Allwetter 30, Trend 30', K3: 'Aktien 50, Allwetter 25, Trend 25', K4: '60/40 plus Trend', Q1: 'Branchen und Länder, gleich viel', Q2: 'Branchen und Länder, nach Ruhe', Q3: 'Branchen und Länder, mit Trendfilter', D1: 'Ausbrüche, nur Bitcoin', D2: 'Ausbrüche, Bitcoin und Ether' }
const LO = -0.06, HI = 1, at = (v: number) => `${((v - LO) / (HI - LO)) * 100}%`

/** Alle Bauweisen auf einer Achse: Punkte sind neue Varianten, der Strich ist Version 1.0, die Raute der einfache Vergleich. */
export function Umbau() {
  return (
    <div className="umbau">
      <h3>Sharpe Ratio in den Prüfjahren</h3>
      <ul className="key"><li><i className="dot pick" />ausgewählt</li><li><i className="dot" />andere neue</li><li><i className="bar" />Version 1.0</li><li><i className="dia" />einfacher Vergleich</li></ul>
      <ul className="strips">
        {FUNDS.map((f) => {
          const r = variants.runde1[f.id], rows = r.varianten as unknown as Record<string, Row>, best = rows[r.wahl].neu.sharpe, goal = r.v1?.neu.sharpe ?? r.vergleich.neu.sharpe
          return (
            <li key={f.id} style={{ '--c': `var(${f.color})` } as React.CSSProperties}>
              <span>{f.name}<b>{num(best)} gegen {num(goal)}</b></span>
              <div role="img" aria-label={`${f.name}: ausgewählte Bauweise ${num(best)}, ${r.v1 ? 'Version 1.0' : 'Vergleich'} ${num(goal)}`}>
                {Object.entries(rows).filter(([k]) => k !== r.wahl).map(([k, v]) => <i key={k} className="dot" style={{ left: at(v.neu.sharpe) }} />)}
                <i className="dia" style={{ left: at(r.vergleich.neu.sharpe) }} />
                {r.v1 && <i className="bar" style={{ left: at(r.v1.neu.sharpe) }} />}
                <i className="dot pick" style={{ left: at(best) }} />
              </div>
            </li>
          )
        })}
      </ul>
      <div className="axis" aria-hidden="true">{[0, 0.25, 0.5, 0.75, 1].map((t) => <span key={t} style={{ left: at(t) }}>{num(t, t % 0.5 ? 2 : t === 0.5 ? 1 : 0)}</span>)}</div>
      <p className="note">Ausgewählt wurde mit Daten bis 2016, geprüft ab 2017. Wer in der Auswahl seine Verlustgrenze riss, war raus. Bei Krypto liegt der Schnitt Ende 2020.</p>
      <details>
        <summary>Alle fünfzehn Varianten</summary>
        <table>
          <thead><tr><th>Bauweise</th><th>Auswahl</th><th>Prüfung</th><th>Verlust</th></tr></thead>
          {FUNDS.map((f) => {
            const r = variants.runde1[f.id], rows: [string, Row, boolean][] = Object.entries(r.varianten as unknown as Record<string, Row>).map(([k, v]) => [NAMES[k], v, k === r.wahl])
            if (f.id !== 'digital') rows.push(['Runde zwei: Version 2.1', variants.runde2[f.id].v21, false])
            return <tbody key={f.id}><tr><th colSpan={4}>{f.name}</th></tr>{rows.map(([n, v, won]) => <tr key={n}><td>{n}{won && <em> ausgewählt</em>}</td><td>{num(v.alt.sharpe)}</td><td>{num(v.neu.sharpe)}</td><td>{pct(-v.ganz.maxdd, 0)}</td></tr>)}</tbody>
          })}
        </table>
        <p className="note">Auswahl und Prüfung sind Sharpe Ratios. Verlust ist der größte Rückgang über die ganze Zeit. Runde zwei kannte die Daten schon, ihre Prüfspalte ist deshalb kein echter Test.</p>
      </details>
    </div>
  )
}

/** Dieselben Versionen in bekannten und in ungesehenen Jahren. Rutscht der Punkt hinter den Strich, war es Überanpassung. */
export function Pruefung() {
  const top = 1.2, x = (v: number) => `${(v / top) * 100}%`
  const rows = FUNDS.map((f) => {
    if (f.id === 'digital') { const d = exam.digital; return { f, known: { new: d.bekannt['3.0'], v1: d.bekannt['1.0'], v21: undefined, ref: d.bekannt.halten }, fresh: { new: d.mittel['3.0'], v1: d.mittel['1.0'], v21: undefined, ref: d.mittel.halten }, end: d.endversion } }
    const e = exam[f.id], k = e.bekannt as Record<string, number>, z = e.zahlen as unknown as Record<string, S>
    return { f, known: { new: k['3.0'], v1: k['1.0'], v21: k['2.1'], ref: k.vergleich }, fresh: { new: z['3.0'].sharpe, v1: z['1.0']?.sharpe, v21: z['2.1'].sharpe, ref: z.vergleich.sharpe }, end: e.endversion }
  })
  return (
    <div className="umbau">
      <h3>Sharpe Ratio, bekannte gegen ungesehene Jahre</h3>
      <ul className="key"><li><i className="dot pick" />3.0</li><li><i className="dot" />2.1</li><li><i className="bar" />1.0</li><li><i className="dia" />Vergleich</li></ul>
      <ul className="strips duo">
        {rows.map(({ f, known, fresh, end }) => (
          <li key={f.id} style={{ '--c': `var(${f.color})` } as React.CSSProperties}>
            <span>{f.name}<b>Endversion {end}</b></span>
            {([['bekannt', known], [f.id === 'digital' ? 'fremd' : 'ungesehen', fresh]] as const).map(([n, s]) => (
              <section key={n}><small>{n}</small><div role="img" aria-label={`${f.name}, ${n}: 3.0 ${num(s.new)}${s.v21 == null ? '' : `, 2.1 ${num(s.v21)}`}${s.v1 == null ? '' : `, 1.0 ${num(s.v1)}`}, Vergleich ${num(s.ref)}`}>
                <i className="dia" style={{ left: x(s.ref) }} />
                {s.v21 != null && <i className="dot" style={{ left: x(s.v21) }} />}
                {s.v1 != null && <i className="bar" style={{ left: x(s.v1) }} />}
                <i className="dot pick" style={{ left: x(s.new) }} />
              </div></section>
            ))}
          </li>
        ))}
      </ul>
      <div className="axis duo" aria-hidden="true">{[0, 0.3, 0.6, 0.9, 1.2].map((t) => <span key={t} style={{ left: x(t) }}>{num(t, t ? 1 : 0)}</span>)}</div>
      <p className="note">Bekannt: 2007 bis 2026. Ungesehen: November 1992 bis 2006, mit alten Indexfonds statt ETFs. Fremd: Mittel über neun Coins, die wir vorher nie gerechnet hatten. Es sind nur Coins, die überlebt haben.</p>
    </div>
  )
}
