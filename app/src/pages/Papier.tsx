import { useEffect, useRef, useState } from 'react'
import { day, num, pct } from '../lib/fmt'
import { BLAU, GELB, Glaeser, GRUEN, Wahl, Zahlen } from '../parts/Bilder'
import { Spruenge } from '../parts/Spruenge'

/** Papierdepot: zwei kleine Vorteile laufen vorwärts mit. Alles kommt aus papier.json, das der tägliche Lauf schreibt. */
type Teil = 'ibs' | 'monatsende' | 'zusammen'
type Gewichte = Record<string, number>
interface Probe { belegt: number; widerlegt: number; offen: number; jahre_median: number; jahre_80: number }
interface Basis { n: number; von: string; bis: string; pro_jahr: number; schwankung: number; sharpe: number; t: number; probe: { echt: Probe; nichts: Probe } }
interface Daten {
  stand: string; start: string | null; eintraege: number; tage: string[]; verkauf_am: string; fenster: { kauf: string; verkauf: string }; grenze: number
  heute: { tag: string; geschrieben: string; spanne: Record<string, number | null>; ibs: Gewichte; monatsende: Gewichte; zusammen: Gewichte; hinweis?: string } | null
  teile: Record<Teil, { n: number; summe: number; llr: number; fuellung: number; stand: 'offen' | 'belegt' | 'widerlegt'; nav?: number[] }>
  letzte: { tag: string; zusammen: Gewichte; ergebnis: number | null }[]
  basis: { kosten: Record<string, number>; einsatz_ibs: number; irrtum: number; teile: Record<Teil, Basis> }
}

const NAME: Record<string, string> = { QQQ: 'Nasdaq 100', IWM: 'US-Nebenwerte', EWJ: 'Japan', EWH: 'Hongkong', FXI: 'China', EWU: 'Großbritannien', EWG: 'Deutschland', EWQ: 'Frankreich', EWP: 'Spanien', EWA: 'Australien', EPI: 'Indien', EWD: 'Schweden', EWS: 'Singapur', EWI: 'Italien', EWY: 'Südkorea', IEF: 'US-Staatsanleihen' }
const TEILE: [Teil, string, string][] = [['ibs', 'IBS', BLAU], ['monatsende', 'Monatsende', GELB], ['zusammen', 'Zusammen', GRUEN]]
const tag = (iso: string) => `${['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'][new Date(iso + 'T12:00:00Z').getUTCDay()]}, ${day(iso)}`
const zeit = (iso: string) => new Intl.DateTimeFormat('de-AT', { timeZone: 'Europe/Vienna', hour: '2-digit', minute: '2-digit' }).format(new Date(iso))
/** Datum in Wien: Im Sommer entsteht der Eintrag kurz nach Mitternacht. */
const wien = (iso: string) => day(new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Vienna' }).format(new Date(iso)))
const vz = (x: number, d = 2) => (x >= 0.5 * 10 ** (-d - 2) ? '+' : '') + pct(x, d)
/** Anteil der Normalverteilung unter x (Näherung von Abramowitz und Stegun). */
const unter = (x: number) => { const t = 1 / (1 + 0.2316419 * Math.abs(x)), p = 0.3989423 * Math.exp((-x * x) / 2) * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274)))); return x > 0 ? 1 - p : p }

export function Papier() {
  const [d, setD] = useState<Daten | null>(null), [err, setErr] = useState(false)
  useEffect(() => { fetch('papier.json').then((r) => (r.ok ? r.json() : Promise.reject())).then(setD, () => setErr(true)) }, [])
  if (!d) return <section className="pad"><h1>{err ? 'Das Papierdepot lädt gerade nicht' : 'Hält die Edge auch morgen?'}</h1><p className="lead">{err ? 'Bitte lade die Seite neu.' : 'Einen Moment, die Einträge werden geladen.'}</p></section>
  return <Inhalt d={d} />
}

function Inhalt({ d }: { d: Daten }) {
  const h = d.heute, z = d.basis.teile.zusammen, kosten = d.basis.kosten
  return (
    <>
      <section className="pad papier">
        <p className="krume"><a href="#papers">Alle Fragen</a><span>Stand {wien(d.stand)}, {zeit(d.stand)} Uhr</span></p>
        <div className="two">
          <div>
            <h1>Hält die Edge auch morgen?</h1>
            <p className="lead">Zwei kleine Vorteile haben unsere Tests überlebt: Aktien-ETFs kaufen, die kurz vor Schluss ganz unten stehen, und US-Staatsanleihen nur in den letzten drei Tagen des Monats halten. Ausgesucht haben wir sie, nachdem wir ihre Zahlen kannten. Deshalb laufen sie jetzt mit Spielgeld weiter, und jede Entscheidung wird eingefroren, bevor das Ergebnis bekannt ist. Ab Januar kommt <a href="#papierdepot" onClick={(e) => { e.preventDefault(); document.getElementById('spruenge')?.scrollIntoView({ behavior: 'smooth' }) }}>ein dritter Teil</a> dazu, der bisher nur eine Vermutung ist.</p>
            <Zahlen liste={[['Eingefrorene Tage', num(d.eintraege, 0)], ['Zusammen, über dem Zins', d.tage.length ? vz(d.teile.zusammen.summe) : 'Startet gerade'], ['Läuft seit', d.start ? day(d.start) : 'Heute']]} />
          </div>
          <div>
            <h2>Das Beweisglas</h2>
            <Glaeser form="zylinder" strich={0.5} liste={TEILE.map(([t, n, f]) => ({ name: n, stand: d.teile[t].fuellung, wert: d.teile[t].stand === 'offen' ? pct(d.teile[t].fuellung, 0) : d.teile[t].stand, farbe: f }))} />
            <p className="note">Voll heißt belegt, leer heißt widerlegt, alle starten halb voll. Passt ein neuer Tag besser zu „so gut wie im Rücktest“ als zu „da ist nichts“, steigt der Stand. Sonst fällt er. Der Test stammt von <a href="https://www.doi.org/10.1007/978-1-4612-0919-5_18" target="_blank" rel="noreferrer">Abraham Wald</a>: Man darf jeden Tag hinsehen, ohne ihn zu verfälschen.</p>
          </div>
        </div>
      </section>

      <section className="pad dark papier">
        <div className="two">
          <div>
            <h2>Gerade im Depot</h2>
            {h ? <Position h={h} verkauf={d.verkauf_am} /> : <p>Der erste Eintrag kommt nach dem nächsten US-Börsenschluss.</p>}
            <h3 className="gap">Nächstes Monatsende</h3>
            <p>Anleihen kaufen am {tag(d.fenster.kauf)} zum Schluss, verkaufen am {tag(d.fenster.verkauf)} zum Schluss.</p>
          </div>
          {h && <div><h3>Wo die 15 Märkte um 15:50 Uhr standen</h3><Rohre werte={h.spanne} /></div>}
        </div>
      </section>

      <section className="pad papier">
        <h2>Warum das Jahre dauert</h2>
        <div className="two">
          <div><Faecher d={d} /></div>
          <div>
            <p>Beide Fächer liegen lange übereinander. Solange das so ist, kann niemand sagen, ob der Vorteil echt ist oder Glück. Selbst wenn alles so gut läuft wie im Rücktest, steht das gemeinsame Depot nach einem Jahr mit {pct(unter(-z.sharpe), 0)} Wahrscheinlichkeit im Minus.</p>
            <div className="memotabelle gap" role="table" aria-label="Rücktest und Dauer bis zur Entscheidung">
              <div role="row" className="kopf"><span role="columnheader">Rücktest, über dem Zins</span><span role="columnheader">Pro Jahr</span><span role="columnheader">Sharpe</span><span role="columnheader">Dauer</span></div>
              {TEILE.map(([t, n]) => { const b = d.basis.teile[t]; return <div role="row" key={t}><span role="cell">{n}</span><span role="cell">{pct(b.pro_jahr)}</span><span role="cell">{num(b.sharpe)}</span><span role="cell">{num(b.probe.echt.jahre_median, 0)} Jahre</span></div> })}
            </div>
            <p className="note">Dauer heißt: So lange braucht das Glas im mittleren Fall, wenn der Vorteil echt ist, gewürfelt aus dem Rücktest. Ist gar nichts dran, meldet das gemeinsame Glas in {pct(z.probe.nichts.belegt, 0)} der Fälle trotzdem „belegt“. Rücktest IBS seit 2016, die anderen von Dezember 2019 bis Herbst 2026.</p>
            <p className="note">Zusammen sehen die beiden besser aus als einzeln, weil sie an verschiedenen Tagen verdienen und das Geld sonst im Cash liegt. Das ist aber die Zahl mit dem meisten Rückblick darin.</p>
          </div>
        </div>
      </section>

      <section className="pad papier">
        <div className="two">
          <div>
            <h2>Die letzten Entscheidungen</h2>
            <ol className="journal">{d.letzte.map((e) => <li key={e.tag}><span><b>{tag(e.tag)}</b><small>{Object.keys(e.zusammen).length ? Object.keys(e.zusammen).map((x) => NAME[x] ?? x).join(', ') : 'Nichts gekauft, alles in Cash'}</small></span><em>{e.ergebnis == null ? 'läuft noch' : vz(e.ergebnis)}</em></li>)}</ol>
            <p className="note">Ergebnis bis zum nächsten Schluss, für das ganze Depot, über dem Zins und nach Kosten.</p>
          </div>
          <div>
            <h2>Die Regeln, vorher festgelegt</h2>
            <ul className="regeln">
              <li>IBS: Steht ein ETF um 15:50 Uhr New Yorker Zeit in den untersten {pct(0.1, 0)} seiner Tagesspanne, wird zum Schluss gekauft und am nächsten Tag zum Schluss verkauft.</li>
              <li>Monatsende: Anleihen vom vierten Börsentag vor Monatsende bis zum letzten.</li>
              <li>Zusammen: erst der IBS, Anleihen bekommen den Rest. Kein Kredit.</li>
              <li>Kosten pro Weg: {num(kosten.IBS * 1e4, 0)} Basispunkte beim IBS, {num(kosten.IEF * 1e4, 0)} bei Anleihen. Ein Basispunkt ist ein Hundertstel Prozent.</li>
              <li>Bis ein Glas voll oder leer ist, ändern wir nichts.</li>
            </ul>
            <h3 className="gap">Was daran nicht echt ist</h3>
            <p className="note">Der Eintrag entsteht erst nach Börsenschluss, nutzt aber nur Kurse bis 15:50 Uhr. Er tut so, als wäre die Order rechtzeitig draußen gewesen. Die Kosten sind angenommen, nicht bezahlt. Mit 5 Basispunkten blieb beim IBS schon im Rücktest zu wenig übrig.</p>
            <p className="memolink"><a href="#ibsschluss">Zum IBS um 15:50 Uhr</a></p>
            <p className="memolink"><a href="#monatsende">Zum Monatsende</a></p>
          </div>
        </div>
      </section>

      <Spruenge />
    </>
  )
}

function Position({ h, verkauf }: { h: NonNullable<Daten['heute']>; verkauf: string }) {
  const g = Object.entries(h.zusammen).sort((a, b) => b[1] - a[1]), cash = 1 - g.reduce((a, [, x]) => a + x, 0)
  const zeilen: [string, number, boolean][] = [...g.map(([n, x]): [string, number, boolean] => [NAME[n] ?? n, x, false]), ...(cash > 0.001 ? [['Cash', cash, true] as [string, number, boolean]] : [])]
  return (
    <>
      <p>{g.length ? `Seit dem Schluss am ${tag(h.tag)}. Neu entschieden wird zum Schluss am ${tag(verkauf)}.` : h.hinweis ? 'Alles bleibt bis zum nächsten Schluss in Cash.' : `Am ${tag(h.tag)} stand kein Markt tief genug. Alles bleibt bis zum nächsten Schluss in Cash.`}{h.hinweis ? ` ${h.hinweis}.` : ''}</p>
      <ul className="hold gap">{zeilen.map(([n, x, c]) => <li key={n}><span>{n}<b>{pct(x, 0)}</b></span><i className={c ? 'cash' : ''} style={{ width: `${x * 100}%` }} /></li>)}</ul>
      <p className="note">Eingefroren am {wien(h.geschrieben)} um {zeit(h.geschrieben)} Uhr, vor der nächsten US-Eröffnung.</p>
    </>
  )
}

/** Je Markt ein Röhrchen: Füllstand ist der Abstand vom Tagestief, gemessen an der Tagesspanne. */
function Rohre({ werte }: { werte: Record<string, number | null> }) {
  const [an, setAn] = useState<string | null>(null), da = Object.entries(werte).filter((x): x is [string, number] => x[1] != null), tief = [...da].sort((a, b) => a[1] - b[1])[0], w = an ?? tief?.[0]
  if (!tief) return <p className="note">Für diesen Tag gibt es keine Werte.</p>
  return (
    <>
      <ul className="rohre">{Object.entries(werte).map(([e, x]) => <li key={e}><button aria-label={`${NAME[e]}: ${x == null ? 'keine Kurse' : pct(x, 0)}`} aria-pressed={w === e} onClick={() => setAn(e)} onPointerEnter={() => setAn(e)}><span><i style={{ height: `${Math.max(1.5, (x ?? 0) * 100)}%` }} className={x != null && x < 0.1 ? 'kauf' : ''} /></span><b>{e}</b></button></li>)}</ul>
      <p className="when">{NAME[w]}: {werte[w] == null ? 'keine Kurse' : `${pct(werte[w]!, 0)} über dem Tagestief${w === tief[0] ? ', am nächsten dran' : ''}`}</p>
      <p className="note">Voll heißt am Tageshoch, leer am Tagestief. Unter der gestrichelten Linie bei 10 % kaufen wir. 100 % ist die ganze Spanne des Tages.</p>
    </>
  )
}

const JAHRE = 5, Z80 = 1.2816
/** Zwei Fächer: wohin das Depot in 80 % der Fälle läuft, wenn der Vorteil echt ist und wenn nichts dran ist. */
function Faecher({ d }: { d: Daten }) {
  const [t, setT] = useState<Teil>('zusammen'), svg = useRef<SVGSVGElement>(null), [W, setW] = useState(520)
  useEffect(() => { const ro = new ResizeObserver(() => setW(svg.current?.clientWidth || 520)); ro.observe(svg.current!); return () => ro.disconnect() }, [])
  const b = d.basis.teile[t], mu = b.pro_jahr, s = b.schwankung, H = 300, L = 46, R = W - 8, T = 10, B = H - 34
  const oben = mu * JAHRE + Z80 * s * JAHRE ** 0.5, unten = -Z80 * s * JAHRE ** 0.5, X = (j: number) => L + (j / JAHRE) * (R - L), Y = (v: number) => B - ((v - unten) / (oben - unten)) * (B - T)
  const xs = Array.from({ length: 61 }, (_, i) => JAHRE * (i / 60) ** 2)
  const band = (m: number) => `M${xs.map((j) => `${X(j).toFixed(1)} ${Y(m * j + Z80 * s * j ** 0.5).toFixed(1)}`).join('L')}L${[...xs].reverse().map((j) => `${X(j).toFixed(1)} ${Y(m * j - Z80 * s * j ** 0.5).toFixed(1)}`).join('L')}Z`
  const schritt = [0.02, 0.05, 0.1, 0.2].find((q) => (oben - unten) / q <= 6) ?? 0.2, marken = Array.from({ length: 13 }, (_, i) => (i - 6) * schritt).filter((v) => v >= unten && v <= oben)
  const nav = d.teile[t].nav ?? [], echt = nav.map((v, i) => `${X((i + 1) / 252).toFixed(1)} ${Y(v / 100 - 1).toFixed(1)}`)
  const letzte = nav.length ? [X(nav.length / 252), Y(nav[nav.length - 1] / 100 - 1)] : [X(0), Y(0)]
  return (
    <div className="faecher">
      <Wahl name="Teil" werte={TEILE.map(([k, n]) => [k, n])} an={t} setzen={setT} />
      <ul className="key"><li><i style={{ background: BLAU }} />Vorteil echt</li><li><i style={{ background: 'var(--past)' }} />Nichts dran</li><li><i style={{ background: 'var(--ink)' }} />Unser Depot</li></ul>
      <svg ref={svg} height={H} role="img" aria-label={`Erwarteter Verlauf über ${JAHRE} Jahre. Mit echtem Vorteil im Mittel ${pct(mu * JAHRE, 0)}, ohne Vorteil null. In 80 % der Fälle bis zu ${pct(Z80 * s * JAHRE ** 0.5, 0)} darüber oder darunter.`}>
        {marken.map((v) => <g key={v}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" /><text x={L - 10} y={Y(v) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{pct(v, 0)}</text></g>)}
        <path d={band(0)} fill="var(--past)" opacity=".3" /><path d={band(mu)} fill={BLAU} opacity=".3" />
        <line x1={X(0)} y1={Y(0)} x2={X(JAHRE)} y2={Y(0)} stroke="var(--past)" strokeWidth="2.5" /><line x1={X(0)} y1={Y(0)} x2={X(JAHRE)} y2={Y(mu * JAHRE)} stroke={BLAU} strokeWidth="2.5" />
        {echt.length > 1 && <path d={`M${X(0)} ${Y(0)}L${echt.join('L')}`} fill="none" stroke="var(--ink)" strokeWidth="2.5" strokeLinejoin="round" />}
        <circle cx={letzte[0]} cy={letzte[1]} r="6" fill="var(--ink)" stroke="var(--bg)" strokeWidth="2" />
        {Array.from({ length: JAHRE + 1 }, (_, j) => <text key={j} x={X(j)} y={H - 12} textAnchor={j === 0 ? 'start' : j === JAHRE ? 'end' : 'middle'} fontSize="13" fill="var(--soft)">{j === 0 ? 'Start' : j === JAHRE ? `${j} Jahre` : j}</text>)}
      </svg>
      <p className="note">Rendite über dem Zins, nach Kosten. Jeder Fächer zeigt, wo das Depot in acht von zehn Fällen landet.</p>
    </div>
  )
}
