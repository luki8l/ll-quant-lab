import { useEffect, useRef, useState } from 'react'
import { KURZ } from '../content/aktien'
import json from '../data/technik.json'
import { day, num, pct } from '../lib/fmt'

type Seite = 'kauf' | 'verkauf'
type Weg = 'elliott' | 'halt' | 'schwankung'
interface Chance { p: number; spanne90: [number, number] }
interface Zone { verfahren: Weg; seite: Seite; art: string; trend: number; punkte: number; nah: number; fern: number; dollar: [number, number]; gedreht: number; gebrochen: number; erreichen: Chance; drehen: Chance; zufall: number }
interface Aktie { monat: number; zonen: Zone[]; wellen: { trend: number; gezaehlt: number; linie: [number, number][] }; blase: { oben: number | null; unten: number | null; fenster: number; alarm: 'oben' | 'unten' | null } }
interface Lauf { ticker: string; verfahren: Weg; seite: Seite; stand: string; am: string; dollar: [number, number]; gedreht: number; gebrochen: number }
interface Test { echt: number; zufall: number; vorsprung: number; besteht: boolean }
const T = json as unknown as { stand: string; seit: string; test: Record<Weg | 'blase', Test>; eichtest: { erreichen_ok: boolean; drehen_ok: boolean }; aktien: Record<string, Aktie>; kontrolle: Record<Weg, Record<'offen' | 'nicht erreicht' | 'berührt' | 'gedreht' | 'gebrochen', number>>; laeuft: Lauf[] }

const NAME = { kauf: 'Kaufzone', verkauf: 'Verkaufszone' } as const, FARBE = { kauf: 'var(--green)', verkauf: 'var(--pink)' } as const, WEG = { elliott: 'Elliott', halt: 'Haltezone', schwankung: 'Schwankungsmarke' } as const
const ART: Record<string, string> = { W2: 'hier könnte Welle 2 enden', W3: 'Ziel von Welle 3', W4: 'hier könnte Welle 4 enden', W5: 'Ziel von Welle 5', N5: 'Rücklauf nach fünf Wellen' }
const stellen = (x: number[]) => (x.every((v) => Math.abs(v - Math.round(v)) < 1e-6) ? 0 : 2)
const bereich = (d: [number, number]) => `${num(d[0], stellen(d))} bis ${num(d[1], stellen(d))}`
const dollar = (x: number) => `${num(x, stellen([x]))}\u00a0$`
const weg = (x: number) => pct(Math.abs(x), 0)

/** Die gezählten Wellen und rechts daneben die Zonen, je Verfahren eine Spalte. */
function Wellen({ a }: { a: Aktie }) {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(340)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 340)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const H = W < 480 ? 310 : 350, oben = 30, unten = H - 42, l = a.wellen.linie, n = a.wellen.gezaehlt, spalte = Math.min(112, (W - 12) * 0.275), heute = W - 2 * spalte - 10
  const log = (p: number) => Math.log1p(p), alle = [0, ...l.map(([, p]) => log(p / 100)), ...a.zonen.flatMap((z) => [log(z.nah), log(z.fern)])], lo = Math.min(...alle), hi = Math.max(...alle)
  const Y = (p: number) => unten - ((log(p) - lo) / (hi - lo)) * (unten - oben), von = Math.min(...l.map(([t]) => t)), X = (t: number) => 8 + (1 - t / von) * (heute - 8)
  const pfad = [...l.map(([t, p]) => [X(t), Y(p / 100)]), ...(l[l.length - 1][0] < 0 ? [[heute, Y(0)]] : [])]
  return (
    <svg ref={ref} className="kegel" height={H} role="img" aria-label={`${n ? `${n - 1} Wellen gezählt, ${a.wellen.trend > 0 ? 'aufwärts' : 'abwärts'}. ` : ''}${a.zonen.map((z) => `${NAME[z.seite]} ${WEG[z.verfahren]}: ${bereich(z.dollar)} Dollar`).join('. ')}`}>
      <line x1={8} x2={W} y1={Y(0)} y2={Y(0)} stroke="var(--ink)" strokeWidth="1.5" strokeDasharray="5 4" />
      <polyline points={pfad.map((p) => p.join(' ')).join(',')} fill="none" stroke="var(--ink)" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
      {n > 0 && l.slice(0, n).map(([t, p], i) => { const hoch = l[i + 1] ? l[i + 1][1] < p : p > 0; return <text key={i} x={i ? X(t) : 0} y={Y(p / 100) + (hoch ? -10 : 21)} textAnchor={i ? 'middle' : 'start'} fontSize="15" fontWeight="700" fill="var(--ink)">{i || 'Start'}</text> })}
      <circle cx={heute} cy={Y(0)} r="5.5" fill="var(--ink)" stroke="var(--bg)" strokeWidth="2" />
      {a.zonen.map((z) => {
        const x = heute + 10 + (z.verfahren === 'halt' ? spalte : 0), nur = z.verfahren === 'schwankung', y1 = Y(Math.max(z.nah, z.fern)), h = Math.max(9, Y(Math.min(z.nah, z.fern)) - y1), auf = z.seite === 'verkauf'
        return <g key={z.verfahren + z.seite}><rect x={nur ? x + 1 : x} y={y1} width={nur ? 2 * spalte - 8 : spalte - 6} height={h} rx="3" fill={nur ? 'var(--bg)' : FARBE[z.seite]} stroke={nur ? FARBE[z.seite] : undefined} strokeWidth="2" /><text x={x} y={auf ? y1 - 7 : y1 + h + 16} fontSize="13" fontWeight="650" fill="var(--ink)">{`${num(z.dollar[0], stellen(z.dollar))}–${num(z.dollar[1], stellen(z.dollar))}`}</text></g>
      })}
      <text x={8} y={H - 4} fontSize="13" fill="var(--soft)">{l.length ? `vor ${Math.round(-von / 21) || 1} Monat${Math.round(-von / 21) > 1 ? 'en' : ''}` : ''}</text>
      <text x={heute} y={H - 4} fontSize="13" textAnchor="end" fill="var(--soft)">heute</text>
      {(['elliott', 'halt'] as const).map((w, i) => <text key={w} x={heute + 10 + i * spalte} y={H - 4} fontSize="13" fill="var(--soft)">{WEG[w]}</text>)}
    </svg>
  )
}

/** Chance mit 90-%-Spanne auf einer Skala von 0 bis 100 %. Der Strich quer ist der Zufall. */
function Quote({ name, c, zufall }: { name: string; c: Chance; zufall?: number }) {
  const [u, o] = c.spanne90, at = (x: number) => `${100 * x}%`
  return (
    <div className="quote">
      <span>{name}<b>{pct(c.p, 0)}</b></span>
      <div role="img" aria-label={`${pct(c.p, 0)}, wahrscheinlich zwischen ${pct(u, 0)} und ${pct(o, 0)}${zufall == null ? '' : `, Zufall ${pct(zufall, 0)}`}`}><i style={{ left: at(u), right: at(1 - o) }} /><b style={{ left: at(c.p) }} />{zufall != null && <em style={{ left: at(zufall) }} />}</div>
      <small>{num(100 * u, 0)} bis {pct(o, 0)}{zufall != null && `, an Zufallsmarken ${pct(zufall, 0)}`}</small>
    </div>
  )
}

function Seiten({ a, seite }: { a: Aktie; seite: Seite }) {
  const liste = a.zonen.filter((z) => z.seite === seite).sort((x, y) => Math.abs(x.nah) - Math.abs(y.nah)), fehlt = (['elliott', 'halt'] as const).filter((w) => !liste.some((z) => z.verfahren === w))
  return (
    <div className="seite" style={{ '--c': FARBE[seite] } as React.CSSProperties}>
      <h3>{NAME[seite]}</h3>
      {liste.map((z) => (
        <div key={z.verfahren} className="zk">
          <p className="preis">{bereich(z.dollar)}&nbsp;$</p>
          <p className="woher">{weg(z.nah)} {seite === 'kauf' ? 'unter' : 'über'} dem Kurs. {z.verfahren === 'halt' ? `Haltezone, dort hat der Kurs schon ${z.punkte}-mal gedreht.` : z.verfahren === 'schwankung' ? 'Nur eine Schwankungsmarke, eine übliche Monatsbewegung entfernt. Elliott und Haltezonen liefern hier gerade nichts.' : `Elliott, ${ART[z.art]}${z.trend < 0 ? ' (abwärts gezählt)' : ''}.`}</p>
          <Quote name="Kommt in drei Monaten hin" c={z.erreichen} />
          <Quote name="Dreht dort" c={z.drehen} zufall={z.verfahren === 'schwankung' ? undefined : z.zufall} />
          <p className="small">Gedreht heißt: Schlusskurs {seite === 'kauf' ? 'über' : 'unter'} {dollar(z.gedreht)}. Gebrochen: {seite === 'kauf' ? 'unter' : 'über'} {dollar(z.gebrochen)}.</p>
        </div>
      ))}
      {fehlt.length === 1 && <p className="small">{fehlt[0] === 'elliott' ? 'Elliott liefert hier gerade keine Zone.' : 'Keine Haltezone in Reichweite.'}</p>}
    </div>
  )
}

export function Kaufzonen({ ticker, waehle }: { ticker: string; waehle: (t: string) => void }) {
  const a = T.aktien[ticker]
  if (!a) return null
  const meine = T.laeuft.filter((x) => x.ticker === ticker), b = a.blase, v = T.test, k = T.kontrolle, summe = (s: keyof typeof k.elliott) => k.elliott[s] + k.halt[s], fertig = summe('gedreht') + summe('gebrochen')
  const nah = (s: Seite) => Object.entries(T.aktien).flatMap(([t, x]) => x.zonen.filter((z) => z.seite === s && z.verfahren !== 'schwankung').map((z) => ({ t, z }))).sort((x, y) => Math.abs(x.z.nah) - Math.abs(y.z.nah)).filter((x, i, l) => l.findIndex((y) => y.t === x.t) === i).slice(0, 5)
  return (
    <section className="pad zonen" id="kaufzonen">
      <h2>Kauf- und Verkaufszonen für {KURZ[ticker]}</h2>
      <p className="lead">Aus dem Chart gerechnet, nach festen Regeln: Elliott-Wellen und Marken, an denen der Kurs schon öfter gedreht hat. Stand {day(T.stand)}.</p>
      <Wellen a={a} />
      <p className="note">{a.wellen.gezaehlt ? `Die Linie zeigt die Wellen, wie die Regel sie ${a.wellen.trend > 0 ? 'aufwärts' : 'abwärts'} zählt.` : 'Die Linie zeigt die letzten Wendepunkte, eine Elliott-Zone in Reichweite gibt es gerade nicht.'} Elliott sieht in jedem Trend fünf Wellen: drei mit ihm, zwei dagegen. Grün sind Kaufzonen, pink Verkaufszonen, in Dollar.{a.zonen.some((z) => z.verfahren === 'schwankung') && ' Nur umrandet: eine reine Schwankungsmarke.'}</p>
      {meine.map((x) => <p key={x.verfahren + x.seite} className="these"><b>Läuft gerade:</b> Die {NAME[x.seite]} {bereich(x.dollar)} $ vom {day(x.stand)} ({WEG[x.verfahren]}) wurde am {day(x.am)} berührt. Gedreht {x.seite === 'kauf' ? 'über' : 'unter'} {dollar(x.gedreht)}, gebrochen {x.seite === 'kauf' ? 'unter' : 'über'} {dollar(x.gebrochen)}.</p>)}
      <div className="seiten"><Seiten a={a} seite="kauf" /><Seiten a={a} seite="verkauf" /></div>
      <div className="two gap">
        <div>
          <h3>Was die Zonen taugen</h3>
          <p>{!v.elliott.besteht && !v.halt.besteht ? 'Wie oft der Kurs hinkommt, schätzen wir gut. Ob er dort dreht, ist ein Münzwurf.' : 'Im Test war mindestens eines der beiden Verfahren besser als Zufall.'} An 85 Aktien seit 2018 drehte der Kurs an Elliott-Zonen in {pct(v.elliott.echt)} der Fälle, an zufälligen Marken in {pct(v.elliott.zufall)}. An Haltezonen waren es {pct(v.halt.echt)} gegen {pct(v.halt.zufall)}. <a href="#technik">Zum Test</a></p>
          <p className="note">Der farbige Balken ist die Spanne, in der die wahre Chance in 9 von 10 Fällen liegt, der schwarze Strich die Zufallsquote.{!T.eichtest.drehen_ok && ' Bei „Dreht dort“ waren die Spannen im Test etwas zu eng.'} Eine Zone ist kein Rat zum Kauf oder Verkauf.</p>
          <p className="note">{b.oben == null ? 'Für die Blasen-Formel ist der Kurs noch zu jung.' : `Blasen-Formel: ${b.oben} von ${b.fenster} Zeitfenstern sehen eine Blase, ${b.unten} einen Ausverkauf. ${b.alarm ? `Das ist ein Alarm nach ${b.alarm}. Im Test war so ein Alarm nicht besser als Zufall.` : 'Kein Alarm.'}`}</p>
          <p className="note">{fertig ? `Seit dem ${day(T.seit)} nachgezählt: ${summe('gedreht')} von ${fertig} berührten Zonen haben gedreht.` : `Jeden Samstag frieren wir die Zonen ein und zählen später nach. Die ersten sind vom ${day(T.seit)}.`}</p>
        </div>
        <div>
          <h3>Wo es gerade knapp ist</h3>
          <div className="knapp">{(['kauf', 'verkauf'] as const).map((s) => <div key={s}><p className="small">Nächste {NAME[s]}</p><ul>{nah(s).map(({ t, z }) => <li key={t}><button onClick={() => waehle(t)}><i style={{ background: FARBE[s] }} /><span>{KURZ[t]}<small>{bereich(z.dollar)} $</small></span><b>{z.nah > 0 ? '+' : '−'}{weg(z.nah)}</b></button></li>)}</ul></div>)}</div>
        </div>
      </div>
    </section>
  )
}
