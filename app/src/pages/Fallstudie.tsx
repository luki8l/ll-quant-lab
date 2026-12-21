import { useEffect, useRef, useState } from 'react'
import d from '../data/fallstudie.json'
import lp from '../data/studien/leitplanken.json'
import rp from '../data/studien/risikoplanken.json'
import { varianten } from '../data/preis.json'
import { NAMEN, TEXTE } from '../content/krisen'
import { num, pct, usd } from '../lib/fmt'
import { Glaeser, GRAU, Zahlen } from '../parts/Bilder'

/** Familien-Fallstudie. Regeln in REGELN.md, Zahlen aus lab/fallstudie.py. Die Familie ist erfunden. */
type K = (typeof d.kandidaten)[number]
const f = d.familie, K = d.kandidaten, s = K.find((x) => x.name === d.sieger)!, GRENZE = f.grenze * 100
const KRISEN = Object.keys(K[0].krisen) as (keyof K['krisen'])[]
const ANL = ['aktien', 'staat', 'gold', 'rohstoffe', 'cash'] as const
const mixText = (m: number[]) => { const t = m.reduce((a, b) => a + b, 0); return m.map((x, i) => [x, ANL[i]] as const).filter(([x]) => x).map(([x, a]) => `${pct(x / t, 0)} ${NAMEN[a][1]}`).join(', ') }
const alleSchlimm1929 = K.every((x) => x.schlimmste_krise === '1929')
const ohne1929 = K.filter((x) => KRISEN.every((k) => k === '1929' || x.krisen[k].tief >= GRENZE))
const reichtImmer = K.filter((x) => x.ziel1)
const mitte = K.find((x) => x.name === 'Familienmix')!
const p1 = (x: number) => (x === 1 ? '100\u00a0%' : pct(x, 1))
const ja = (b: boolean) => <i className={b ? 'ja' : undefined} role="img" aria-label={b ? 'Ja' : 'Nein'}>{b ? '✓' : '×'}</i>

export function Fallstudie() {
  return (
    <article className="fallstudie">
      <section className="pad">
        <p className="kicker">Fallstudie · Familie erfunden, Zahlen echt</p>
        <h1>Familie Berger und ihre {num(f.vermoegen / 1e6, 0)} Millionen</h1>
        <p className="lead">Die Bergers haben ihre Firma verkauft. Jetzt liegen {usd(f.vermoegen)} auf dem Konto. Davon wollen sie leben, und ihre Kinder sollen später auch noch etwas haben. Wir schreiben ihnen eine Anlagerichtlinie, so wie ein Family Office das tun würde.</p>
        <Zahlen liste={[['Vermögen', `${num(f.vermoegen / 1e6, 0)} Mio.`], ['Bedarf pro Jahr', `${num(f.bedarf / 1e6, 1)} Mio.`], ['Horizont', `${f.jahre} Jahre`]]} />
        <p className="note">Alles in Dollar. Der Bedarf ist {pct(f.satz, 1)} vom Vermögen und steigt jedes Jahr mit den Preisen. Kosten für Verwaltung und Produkte: {pct(f.kosten, 1)} pro Jahr. Gerechnet mit US-Monatsdaten seit 1926, vor Steuern.</p>
        <h2 className="gap">Drei Ziele, in dieser Reihenfolge</h2>
        <ol className="ziele">
          <li><b>Das Geld reicht.</b> Mit {pct(f.satz, 1)} Entnahme reicht es {f.jahre} Jahre lang, egal in welchem Monat seit 1926 man angefangen hätte.</li>
          <li><b>Die Schmerzgrenze hält.</b> In keiner der sieben großen Krisen zeigt der Depotauszug in den ersten fünf Jahren weniger als {pct(f.grenze, 0)} des Startwerts. Gerechnet in Dollar, nach Entnahmen und Kosten.</li>
          <li><b>Die nächste Generation bekommt etwas.</b> Möglichst oft ist nach {f.jahre} Jahren in Kaufkraft noch mindestens so viel da wie am Anfang.</li>
        </ol>
        <p className="note">Die Ziele, die sechs Mixe und die Regel, nach der gewählt wird, standen fest, bevor wir gerechnet haben (REGELN.md).</p>
      </section>

      <section className="pad dark">
        <h2>Sechs Mixe im Test</h2>
        <div className="memotabelle kandidaten" role="table" aria-label="Sechs Mixe gegen drei Ziele">
          <div role="row" className="kopf"><span role="columnheader">Mix</span><span role="columnheader">Reicht</span><span role="columnheader">Krise</span><span role="columnheader">Erhalten</span></div>
          {K.map((x) => <div role="row" key={x.name} className={x.name === s.name ? 'sieger' : undefined}><span role="cell"><b>{x.name}</b><small>{mixText(x.mix)}</small></span><span role="cell">{ja(x.ziel1)} {p1(x.reicht)}</span><span role="cell">{ja(x.ziel2)} {num(x.krisentief, 0)}</span><span role="cell">{pct(x.erhalten, 0)}</span></div>)}
        </div>
        <p className="note">Reicht: Anteil der Startmonate, bei denen das Geld {f.jahre} Jahre gereicht hat. Krise: tiefster Depotauszug in einer der sieben Krisen, 100 am Start. Erhalten: wie oft nach {f.jahre} Jahren noch die Kaufkraft vom Start da war.</p>
        <div className="kasten">
          <h3>Was die Regel sagt</h3>
          <p>{d.weg === 'beide' ? `${s.name} erfüllt die ersten beiden Ziele und erhält das Vermögen am öftesten.` : d.weg === 'nur_ziel2' ? `Kein Mix schafft die ersten beiden Ziele zusammen. ${s.name} hält die Schmerzgrenze, und dabei reicht das Geld am öftesten.` : `Kein Mix hält die Schmerzgrenze. Dann gewinnt nach der Regel der Mix mit dem besten schlimmsten Stand: ${s.name}, mit ${num(s.krisentief, 0)} von 100.`}</p>
          {d.weg === 'keiner' && <p>Das ist eine Notlösung. Mit {s.name} hätte das Geld nur in {p1(s.reicht)} der Fälle {f.jahre} Jahre gereicht, und nur in {pct(s.erhalten, 0)} wäre die Kaufkraft erhalten geblieben. Für die Bergers wäre das die falsche Wahl.</p>}
        </div>
      </section>

      <section className="pad">
        <h2>Die Ziele beißen sich</h2>
        <p className="lead">Jeder Punkt ist ein Mix. Weiter rechts: Der Depotauszug fiel in der schlimmsten Krise weniger tief. Weiter oben: Das Vermögen blieb öfter erhalten. Rechts der Linie wäre die Schmerzgrenze gehalten.</p>
        <Streuung />
        <p>{alleSchlimm1929 ? 'Bei allen sechs Mixen war 1929 die schlimmste Krise.' : 'Die schlimmste Krise war nicht bei allen Mixen dieselbe.'} {TEXTE['1929'].satz} Wer damals {pct(f.satz, 0)} im Jahr entnommen hat, hat zusätzlich in fallende Kurse hinein verkauft.</p>
        <h3 className="gap">Jede Krise einzeln</h3>
        <div className="memotabelle krisentabelle" role="table" aria-label="Tiefster Depotauszug je Mix und Krise">
          <div role="row" className="kopf"><span role="columnheader">Mix</span>{KRISEN.map((k) => <span key={k} role="columnheader">{k}</span>)}</div>
          {K.map((x) => <div role="row" key={x.name}><span role="cell">{x.name}</span>{KRISEN.map((k) => <span key={k} role="cell" className={x.krisen[k].tief < GRENZE ? 'unter' : undefined}>{Math.floor(x.krisen[k].tief)}</span>)}</div>)}
        </div>
        <p className="note">Tiefster Depotauszug in den ersten fünf Jahren, 100 am Start, abgerundet. Hinterlegt: unter der Schmerzgrenze von {num(GRENZE, 0)}.{ohne1929.length ? ` Nur zum Verstehen, die Regel bleibt, wie sie ist: Ohne 1929 hätten ${ohne1929.map((x) => x.name).join(', ')} die Schmerzgrenze gehalten.` : ''}</p>
      </section>

      <section className="pad dark">
        <h2>Was die Familie entscheiden muss</h2>
        <p className="lead">Alle drei Ziele zugleich gehen nicht. Ein Family Office würde die Wahl nicht allein treffen, sondern der Familie zeigen, was jede Möglichkeit kostet.</p>
        <ul className="stuecke optionen">
          {reichtImmer.map((x) => <li key={x.name}><div><strong>Mehr Schwankung aushalten: {x.name}</strong><span>Das Geld reicht in allen Startmonaten, in {pct(x.erhalten, 0)} bleibt die Kaufkraft erhalten. Dafür fiel der Depotauszug in der schlimmsten Krise bis auf {num(x.krisentief, 0)} von 100.</span></div></li>)}
          <li><div><strong>Weniger entnehmen: {s.name}</strong><span>Das Depot fällt in Krisen am wenigsten. Damit das Geld immer reicht, dürfte die Familie aber nur {pct(s.sicher, 1)} entnehmen, also {usd(s.sicher * f.vermoegen)} statt {usd(f.bedarf)} im ersten Jahr.</span></div></li>
          <li><div><strong>Der Mittelweg: {mitte.name}</strong><span>{mixText(mitte.mix)}. Das Geld reicht in {pct(mitte.reicht, 1)} der Starts, die Kaufkraft bleibt in {pct(mitte.erhalten, 0)} erhalten. Der schlimmste Stand: {num(mitte.krisentief, 0)} von 100. Sicher wären {pct(mitte.sicher, 1)} Entnahme.</span></div></li>
        </ul>
        {[K.slice(0, 3), K.slice(3)].map((reihe, r) => <Glaeser key={r} liste={reihe.map((x) => ({ name: x.name, stand: x.reicht, wert: p1(x.reicht), farbe: GRAU }))} />)}
        <p className="note">Gläser: Anteil der Startmonate, in denen das Geld {f.jahre} Jahre gereicht hat.</p>
      </section>

      <section className="pad">
        <h2>Und mit Leitplanken?</h2>
        <p className="lead">Nachgetragen am 21.12.2026, die Regel oben bleibt, wie sie war. Wir haben eine bekannte Entnahmeregel getestet, die in schlechten Jahren kürzt und in guten mehr auszahlt.</p>
        <p>{lp.familie.kandidaten.every((x) => x.ziel1) ? 'Mit Leitplanken reicht das Geld bei allen sechs Mixen in jedem Startmonat.' : 'Mit Leitplanken reicht das Geld öfter.'} Die Schmerzgrenze hält aber weiter keiner, beim besten Mix fiel der Depotauszug 1929 auf {num(Math.max(...lp.familie.kandidaten.map((x) => x.krisentief)), 0)}. Und das Einkommen fiel bei jedem Mix irgendwann tief, im besten Fall auf {pct(Math.max(...lp.familie.kandidaten.map((x) => x.tief)), 0)} des ersten Jahres. {lp.familie.antwort ? `Alles schafft: ${lp.familie.welche.join(', ')}.` : 'Ein Mix, der alles schafft, ist auch damit nicht dabei.'}</p>
        <p>Auch Leitplanken nach dem Risiko des Plans helfen nicht. Sie zielen darauf, das Geld bis zum Schluss auszugeben: Das Vermögen blieb damit im besten Fall in {pct(Math.max(...rp.familie.kandidaten.map((x) => x.erhalten)), 0)} der Starts erhalten.{rp.familie.antwort ? '' : ' Alle drei Ziele schafft auch damit kein Mix.'}</p>
        <p className="memolink"><a href="#leitplanken">Zur Studie über Leitplanken</a> · <a href="#risikoplanken">Leitplanken nach Risiko</a></p>
      </section>

      <section className="pad dark">
        <p className="kicker">Teil 2 bis 4</p>
        <h2>Die Lösung</h2>
        <p className="lead">Wir haben einen Notausgang für den Crash getestet und danach jeden Mix, den es gibt: {num(varianten, 0)} Varianten. Dabei kam heraus, wie viel weniger die Familie entnehmen oder wie viel mehr sie aushalten müsste, auch nur mit Anlagen, die man kaufen konnte.</p>
        <p className="memolink teil2"><a href="#loesung">Zu Teil 2 bis 4: Die Lösung für Familie Berger</a></p>
      </section>

      <section className="pad">
        <h2>Entwurf der Anlagerichtlinie</h2>
        <p className="lead">So sähe das Papier aus, das die Bergers unterschreiben. Ein Punkt bleibt offen, bis sie sich entschieden haben.</p>
        <dl className="richtlinie">
          <div><dt>Zweck</dt><dd>Lebensunterhalt der Familie heute und ein Vermögen für die nächste Generation.</dd></div>
          <div><dt>Entnahme</dt><dd>{usd(f.bedarf)} im ersten Jahr, danach mit den Verbraucherpreisen. Jährlich, in zwölf Raten.</dd></div>
          <div><dt>Mix</dt><dd><b>Offen.</b> Nach der Regel {s.name}. Wenn die Familie die Schmerzgrenze lockert: {reichtImmer.map((x) => x.name).join(' oder ') || 'ein Mix mit mehr Aktien'}. Wenn sie weniger entnimmt: höchstens {pct(s.sicher, 1)} mit {s.name}. Wie die Familie entscheidet: <a href="#loesung">Teil 2 bis 4</a>.</dd></div>
          <div><dt>Schmerzgrenze</dt><dd>Der Depotauszug soll in einer schweren Krise nicht unter {pct(f.grenze, 0)} des Startwerts fallen. In der Geschichte seit 1926 hat das kein Mix mit dieser Entnahme geschafft.</dd></div>
          <div><dt>Kosten</dt><dd>Höchstens {pct(f.kosten, 1)} pro Jahr, alles zusammen.</dd></div>
          <div><dt>Zurück auf den Mix</dt><dd>Vorschlag: sobald eine Anlage mehr als 5 Prozentpunkte vom Ziel abweicht. In unserer Rechnung geschieht das jeden Monat.</dd></div>
          <div><dt>Überprüfung</dt><dd>Vorschlag: einmal im Jahr und nach jedem Verlust von mehr als 20 %. Geprüft werden Bedarf, Mix und ob die Ziele noch stimmen.</dd></div>
        </dl>
      </section>

      <section className="pad">
        <h2>Was du dabei wissen musst</h2>
        <ul className="punkte">
          <li>Die Familie ist erfunden, die Renditen sind echt: US-Daten seit 1926, Monatsmittel, keine Steuern.</li>
          <li>1929 ist ein einziges Ereignis. Ob man sein Vermögen danach ausrichtet, ist eine Frage an die Familie, nicht an die Daten.</li>
          <li>Die Startmonate überlappen sich. Über {f.jahre} Jahre gibt es nur wenige wirklich verschiedene Zeitalter.</li>
          <li>Die sechs Mixe standen vorher fest. Ein Mix, den wir erst nach dem Ergebnis gebaut hätten, wäre geschönt.</li>
          <li>Nichts davon ist eine Anlageberatung.</li>
        </ul>
        <p className="note">Weiter: <a href="#entnahme">Entnahme-Rechner</a>, um eigene Mixe zu prüfen, und <a href="#krisen">Krisen-Simulator</a>, um 1929 Monat für Monat zu erleben.</p>
      </section>
    </article>
  )
}

/** Sechs Punkte mit Namen: schlimmster Krisenstand gegen Anteil erhaltenes Vermögen. */
function Streuung() {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(640)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 640)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const H = 300, L = 44, R = W - 12, T = 14, B = H - 40
  const X = (v: number) => L + (v / 100) * (R - L), Y = (v: number) => B - v * (B - T)
  return (
    <svg ref={ref} className="streuung" height={H} role="img" aria-label={K.map((x) => `${x.name}: schlimmster Stand ${num(x.krisentief, 0)}, erhalten ${pct(x.erhalten, 0)}`).join('. ')}>
      {[0, 25, 50, 75, 100].map((v) => <g key={v}><line x1={X(v)} x2={X(v)} y1={T} y2={B} stroke="var(--line)" /><text x={X(v)} y={B + 17} textAnchor="middle" fontSize="13" fill="var(--soft)">{v}</text></g>)}
      {[0, 0.5, 1].map((v) => <g key={v}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{pct(v, 0)}</text></g>)}
      <rect x={X(GRENZE)} y={T} width={X(100) - X(GRENZE)} height={B - T} fill="var(--line)" opacity={0.35} />
      <line x1={X(GRENZE)} x2={X(GRENZE)} y1={T} y2={B} stroke="var(--ink)" strokeDasharray="5 4" strokeWidth={1.5} />
      <text x={X(GRENZE) + 6} y={T + 14} fontSize="12" fill="var(--soft)">Schmerzgrenze</text>
      {K.map((x: K) => { const cx = X(x.krisentief), cy = Y(x.erhalten), links = cx + 14 + x.name.length * 7.5 > X(GRENZE); return <g key={x.name}><circle cx={cx} cy={cy} r={6} fill={x.name === s.name ? 'var(--ink)' : 'var(--past)'} stroke="var(--bg)" strokeWidth={2} /><text x={links ? cx - 10 : cx + 10} y={cy + 4} textAnchor={links ? 'end' : 'start'} fontSize="13" fill="var(--ink)">{x.name}</text></g> })}
      <text x={(L + R) / 2} y={H - 4} textAnchor="middle" fontSize="13" fill="var(--soft)">Schlimmster Depotauszug in einer Krise, 100 am Start</text>
    </svg>
  )
}
