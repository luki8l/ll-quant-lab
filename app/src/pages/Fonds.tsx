import { useEffect, useMemo, useRef, useState } from 'react'
import { EVENTS, type FundText, FUNDS, type House, HOUSES, LESSONS } from '../content/funds'
import { exam, type Fund, type FundId, level, type Live, pick, store, type Version, weightsAt } from '../lib/data'
import { day, monthYear, num, pct } from '../lib/fmt'
import { BOTTOM, drawGlass, Slosh } from '../lib/glass'
import { useGlass } from '../lib/useGlass'
import { LineChart } from '../parts/LineChart'

export function Fonds({ live }: { live: Live }) {
  const last = live.wochen.length - 1
  const [week, setWeek] = useState(last), [sel, setSel] = useState(2), [play, setPlay] = useState(false), [ver, setVer] = useState<Partial<Record<FundId, Version>>>(() => store.get('versionen', {}))
  useEffect(() => store.set('versionen', ver), [ver])
  useEffect(() => {
    if (!play) return
    const id = setInterval(() => setWeek((w) => { if (w >= last) { setPlay(false); return last } return w + 1 }), 26)
    return () => clearInterval(id)
  }, [play, last])
  const go = (w: number) => { setPlay(false); setWeek(w) }
  const idx = (iso: string) => { const i = live.wochen.findIndex((d) => d >= iso); return i < 0 ? last : i }
  const near = EVENTS.find((e) => Math.abs(idx(e.week) - week) < 14)
  const funds = FUNDS.map((f) => pick(live, f.id, ver[f.id]))
  return (
    <>
      <section className="pad hero">
        <div className="top">
          <h1>Wie viel Verlust verträgt ein Fonds noch?</h1>
          <p className="lead">Jedes Glas ist ein simulierter Fonds. Voll heißt Höchststand, leer heißt: Verlustgrenze erreicht. Dreh die Zeit zurück und schau, was Krisen anrichten.</p>
        </div>
        <Stage live={live} funds={funds} week={week} sel={sel} onSel={setSel} event={near?.name ?? (week === last ? 'Aktueller Stand' : '')} />
        <div className="time">
          <Seismo live={live} week={week} />
          <input id="zeit" type="range" min={0} max={last} value={week} aria-label="Zeitpunkt" aria-valuetext={monthYear(live.wochen[week])} onChange={(e) => go(Number(e.target.value))} />
          <div className="chips">
            <button className="solid" onClick={() => { if (!play && week >= last) setWeek(0); setPlay(!play) }}>{play ? 'Anhalten' : 'Abspielen'}</button>
            {EVENTS.map((e) => <button key={e.week} aria-pressed={week === idx(e.week)} onClick={() => go(idx(e.week))}>{e.short}<span className="wide"> {e.name}</span></button>)}
            <button aria-pressed={week === last} onClick={() => go(last)}>Heute</button>
          </div>
        </div>
      </section>
      <Detail live={live} text={FUNDS[sel]} fund={funds[sel]} week={week} onWeek={go} onVersion={(v) => setVer({ ...ver, [FUNDS[sel].id]: v })} />
      <section className="pad">
        <h2>Was wir uns bei den Großen abschauen</h2>
        <div className="houses">{HOUSES.map((h) => <HouseGlass key={h.name} h={h} />)}</div>
        <ul className="lessons">{LESSONS.map((l) => <li key={l.house}><b>{l.house}</b><p>{l.idea} <a href={l.link.url}>{l.link.label}</a></p><p>Bei uns: {l.ours}</p></li>)}</ul>
      </section>
    </>
  )
}

function Stage({ live, funds, week, sel, onSel, event }: { live: Live; funds: Fund[]; week: number; sel: number; onSel: (i: number) => void; event: string }) {
  const slosh = useRef(FUNDS.map(() => new Slosh(0)))
  const ref = useGlass((c, w, h, phase, calm, css) => {
    const cell = w / 4, s = Math.min((h - 14) / 146, (cell * 1.06) / 100)
    const ink = css('--ink'), soft = css('--soft'), y = h - 7 - BOTTOM * s
    FUNDS.forEach((f, i) => {
      const d = funds[i], t = level(d.dd[week], d.maxDd), sl = slosh.current[i]
      sl.step(t ?? 0, calm)
      const g = weightsAt(d, week), inv = g ? Math.min(1, g.slice(0, -1).reduce((a, x) => a + Math.abs(x), 0)) : 0
      drawGlass(c, f.shape, sl.level, [{ color: css(f.color), share: 1 }], { x: cell * (i + 0.5), y, scale: s, ink, soft, phase: phase + i * 1.7, amp: sl.amp, bubbles: calm ? 0 : Math.round(inv * 12), mark: level(d.vergleichDd[week], d.maxDd), empty: t == null, ticks: true })
    })
    c.fillStyle = ink; c.fillRect(0, h - 6, w, 6)
  })
  return (
    <>
      <div className="stage">
        <div className="now"><strong>{monthYear(live.wochen[week])}</strong><span>{event}</span></div>
        <canvas ref={ref} role="img" aria-label="Füllstände der vier Fonds zum gewählten Zeitpunkt" />
        <div className="cells">
          {FUNDS.map((f, i) => {
            const d = funds[i], dd = d.dd[week]
            return (
              <button key={f.id} aria-pressed={sel === i} onClick={() => onSel(i)} style={{ '--c': `var(${f.color})` } as React.CSSProperties}>
                <b>{f.name}</b>
                <span>{dd == null ? `ab ${d.zahlen.von.slice(0, 4)}` : dd <= -d.maxDd ? 'Grenze gerissen' : pct(dd, 0)}</span>
                <small>max {pct(-d.maxDd, 0)}</small>
              </button>
            )
          })}
        </div>
      </div>
      <p className="note">Gestrichelt: derselbe Verlustspielraum ohne unsere Regeln. Blasen: so viel Geld ist gerade investiert.</p>
    </>
  )
}

/** Krisen sichtbar machen: Verlust des 60/40-Portfolios als Fläche über dem Regler. */
function Seismo({ live, week }: { live: Live; week: number }) {
  const dd = pick(live, 'core').vergleichDd, n = dd.length
  const d = useMemo(() => 'M0 0' + dd.map((v, i) => `L${((i / (n - 1)) * 1000).toFixed(1)} ${(-(v ?? 0) * 120).toFixed(1)}`).join('') + 'L1000 0Z', [dd, n])
  return <svg className="seismo" viewBox="0 0 1000 42" preserveAspectRatio="none" aria-hidden="true"><path d={d} /><rect x={(week / (n - 1)) * 1000 - 1} width="2" height="42" /></svg>
}

type Mode = 'gleich' | 'pur' | 'alt'
interface Row { rendite: number; sharpe: number; maxdd: number; vola: number }

function Detail({ live, text, fund: f, week, onWeek, onVersion }: { live: Live; text: FundText; fund: Fund; week: number; onWeek: (w: number) => void; onVersion: (v: Version) => void }) {
  const [want, setMode] = useState<Mode>('gleich')
  const old = text.id === 'digital' ? null : exam[text.id], mode: Mode = want === 'alt' && !old ? 'gleich' : want, end = live.haupt[text.id]
  const style = { '--c': `var(${text.color})`, '--on': text.on, '--under': `var(${text.color})`, color: text.on } as React.CSSProperties
  const recipe = text.rules[f.version]!, soft = `color-mix(in srgb, ${text.on} 55%, var(${text.color}))`
  const g = weightsAt(f, week), z = f.zahlen, e = f.gleichesRisiko, diff = z.rendite - e.rendite
  const volOk = z.vola <= f.maxVola, ddOk = -z.maxdd <= f.maxDd
  const from = f.nav.findIndex((v) => v != null), weeks = live.wochen.slice(from)
  const hold = g ? g.map((x, i) => ({ name: i === g.length - 1 && x < 0 ? 'Kredit' : f.anlagen[i], x, cash: i === g.length - 1 })).filter((h) => Math.abs(h.x) > 0.004).sort((a, b) => b.x - a.x) : []
  const widest = Math.max(1, ...hold.map((h) => Math.abs(h.x)))
  const versus = mode === 'gleich' ? { name: `${text.short}, gleiches Risiko`, values: f.gleichNav } : { name: text.bench, values: f.vergleichNav }
  const shown = mode === 'alt' && old ? (old.zahlen as unknown as Record<string, Row>)[f.version] : z
  const big = [...hold].sort((a, b) => Math.abs(b.x) - Math.abs(a.x)).slice(0, 7).map((h) => h.name), few = hold.length > 9 ? hold.filter((h) => big.includes(h.name)) : hold, rest = hold.filter((h) => !few.includes(h))
  const vs = (Object.keys(live.fonds[text.id]) as Version[]).sort()
  return (
    <section className="pad fund" style={style} id="detail">
      <div className="two">
        <div>
          <h2>{text.name}</h2>
          <p className="job">{text.job}</p>
          <div className="seg slim vers" role="group" aria-label="Version">{vs.map((v) => <button key={v} aria-pressed={v === f.version} onClick={() => onVersion(v)}>{v === end ? `Endversion ${v}` : v}</button>)}</div>
          <p className="result">{Math.abs(diff) < 0.0015 ? `Bei gleichem Risiko so gut wie ${text.short}: ${pct(z.rendite)} gegen ${pct(e.rendite)} pro Jahr.` : `Bei gleichem Risiko ${diff > 0 ? 'mehr' : 'weniger'} Rendite als ${text.short}: ${pct(z.rendite)} statt ${pct(e.rendite)} pro Jahr.`} {volOk && ddOk ? 'Hält im Rückblick beide Grenzen.' : `Reißt im Rückblick die eigene Verlustgrenze: ${pct(-z.maxdd)} statt höchstens ${pct(f.maxDd, 0)}.`}</p>
          <dl className="versus">
            <div className="head"><dt>Gegen {text.bench}</dt><dd>Fonds</dd><dd>gleiches Risiko</dd><dd>ohne Regeln</dd></div>
            <div><dt>Rendite pro Jahr</dt><dd>{pct(z.rendite)}</dd><dd>{pct(e.rendite)}</dd><dd>{pct(f.vergleich.rendite)}</dd></div>
            <div><dt>Größter Verlust</dt><dd>{pct(-z.maxdd)}</dd><dd>{pct(-e.maxdd)}</dd><dd>{pct(-f.vergleich.maxdd)}</dd></div>
            <div><dt>Schwankung</dt><dd>{pct(z.vola)}</dd><dd>{pct(e.vola)}</dd><dd>{pct(f.vergleich.vola)}</dd></div>
            <div><dt>Sharpe Ratio</dt><dd>{num(z.sharpe)}</dd><dd>{num(e.sharpe)}</dd><dd>{num(f.vergleich.sharpe)}</dd></div>
          </dl>
          <p className="small">Gleiches Risiko heißt: Der Vergleich wird so weit mit Cash gemischt, bis er genauso stark schwankt wie der Fonds. Die Sharpe Ratio misst Rendite über Cash pro Schwankung.</p>
        </div>
        <div>
          <div className="seg slim" role="group" aria-label="Zeitraum und Vergleich">{([['gleich', 'Gleiches Risiko'], ['pur', 'Ohne Regeln'], ...(old ? [['alt', 'Vor 2007']] : [])] as [Mode, string][]).map(([m, n]) => <button key={m} aria-pressed={mode === m} onClick={() => setMode(m)}>{n}</button>)}</div>
          {mode === 'alt' && old ? <OldChart text={text} version={f.version} soft={soft} /> : <LineChart label={`Wert von ${text.name} gegen ${versus.name}`} lines={[{ name: `${text.name} ${f.version}`, color: text.on, values: f.nav.slice(from), width: 3 }, { name: versus.name, color: soft, values: versus.values.slice(from) }]} labelAt={(i) => `${monthYear(weeks[i])}, Start bei 100, logarithmisch`} yearAt={(i) => Number(weeks[i].slice(0, 4))} cursor={Math.max(0, week - from)} onPick={(i) => onWeek(i + from)} />}
          <div className="gauges"><Gauge name="Schwankung pro Jahr" v={shown.vola} max={f.maxVola} /><Gauge name="Größter Verlust" v={-shown.maxdd} max={f.maxDd} /></div>
        </div>
      </div>
      <div className="two low">
        <div>
          {f.quellen.length > 0 && <Sources f={f} />}
          <h3 className={f.quellen.length ? 'gap' : ''}>{week === live.wochen.length - 1 ? 'Gerade im Fonds' : `Im Fonds, ${monthYear(live.wochen[week])}`}</h3>
          {hold.length ? <Holdings rows={few} widest={widest} /> : <p>Der Fonds startet erst {monthYear(z.von)}.</p>}
          {rest.length > 0 && <details><summary>{rest.length} kleinere Positionen</summary><Holdings rows={rest} widest={widest} /></details>}
          {hold.some((h) => h.x < 0 && !h.cash) && <p className="small">Minus heißt: Der Fonds setzt auf fallende Kurse. Schraffiert sind diese Wetten und der Kredit.</p>}
        </div>
        <div>
          <h3>Die Regel</h3>
          <p>{recipe.rule}</p>
          {recipe.warnung && <p className="small">{recipe.warnung.text} <a href={`#${recipe.warnung.id}`}>{recipe.warnung.label}</a></p>}
          {recipe.paper && <a className="btn" href={`#${recipe.paper.id}`}>{recipe.paper.id === 'endversion' ? '' : 'Vorlage: '}{recipe.paper.label}</a>}
          <Exam text={text} version={f.version} />
          <h3 className="gap">Vorwärts-Test</h3>
          <p>{f.live.nav.length > 0 ? `Läuft seit ${day(f.live.tage[0])}, aktuell bei ${num(f.live.nav.at(-1)!, 1)} nach Start bei 100. ${f.live.eintraege} ${f.live.eintraege === 1 ? 'Entscheidung' : 'Entscheidungen'} eingefroren.` : f.live.seit ? `Die erste Entscheidung ist seit ${day(f.live.seit)} eingefroren. Der erste Kurs dazu kommt mit dem nächsten Handelstag.` : 'Die erste Entscheidung kommt mit dem nächsten Nachtlauf.'} Am 31. Dez 2027 vergleichen wir alle Versionen nur mit diesen Einträgen.</p>
        </div>
      </div>
    </section>
  )
}

function Holdings({ rows, widest }: { rows: { name: string; x: number; cash: boolean }[]; widest: number }) {
  return <ul className="hold">{rows.map((h) => <li key={h.name}><span>{h.name}<b>{pct(h.x, 0)}</b></span><i style={{ width: `${(Math.abs(h.x) / widest) * 100}%` }} className={h.cash || h.x < 0 ? 'cash' : ''} /></li>)}</ul>
}

/** Prüfung auf Daten, die der Fonds beim Bauen nicht kannte. */
function Exam({ text, version }: { text: FundText; version: Version }) {
  if (text.id === 'digital') {
    const m = exam.digital.mittel
    return <><h3 className="gap">Prüfung an fremden Coins</h3><p>Dieselbe Regel auf neun Coins, die wir vorher nie gerechnet hatten: im Mittel eine Sharpe Ratio von {num(m[version as '1.0' | '3.0'])}, Kaufen und Halten kommt auf {num(m.halten)}. Ausgewählt sind nur Coins, die überlebt haben.</p></>
  }
  const e = exam[text.id], s = e.zahlen as unknown as Record<string, Row>, a = s[version], b = s.vergleich, sure = (e.vorsprung as Record<string, number>)[version]
  return (
    <>
      <h3 className="gap">Prüfung vor 2007</h3>
      <p>Von November 1992 bis 2006, mit alten Indexfonds statt ETFs: {pct(a.rendite)} pro Jahr gegen {pct(b.rendite)} beim Vergleich. Sharpe Ratio {num(a.sharpe)} gegen {num(b.sharpe)}. Würfeln wir die Monate 10.000-mal neu, liegt der Fonds in {pct(sure, 0)} der Fälle vorne. Sicher wäre etwa ab 95 %.</p>
      <dl className="crises">
        <div className="head"><dt>Krisen</dt><dd>Fonds</dd><dd>Vergleich</dd></div>
        {Object.entries(e.krisen).map(([n, k]) => { const v = k as unknown as Record<string, number>; return <div key={n}><dt>{n}</dt><dd>{pct(v[version], 0)}</dd><dd>{pct(v.vergleich, 0)}</dd></div> })}
      </dl>
    </>
  )
}

function OldChart({ text, version, soft }: { text: FundText; version: Version; soft: string }) {
  const e = exam[text.id as 'core'], c = e.kurve as unknown as Record<string, number[]>, [y, m] = e.start.split('-').map(Number)
  const ym = (i: number) => { const t = m - 1 + i; return [y + Math.floor(t / 12), (t % 12) + 1] }
  return <LineChart label={`${text.name} gegen ${text.bench} in der Prüfung von 1992 bis 2006`} lines={[{ name: `${text.name} ${version}`, color: text.on, values: c[version], width: 3 }, { name: text.bench, color: soft, values: c.vergleich }]} labelAt={(i) => `${monthYear(`${ym(i)[0]}-${String(ym(i)[1]).padStart(2, '0')}-01`)}, Start bei 100, logarithmisch`} yearAt={(i) => ym(i)[0]} />
}

/** Rendite pro Jahr nach Quelle: Teile ergeben zusammen genau die Fondsrendite. */
function Sources({ f }: { f: Fund }) {
  const last = ['Kosten'], first = ['Cash'], parts = [...f.quellen].sort((a, b) => Number(first.includes(b.name)) - Number(first.includes(a.name)) || Number(last.includes(a.name)) - Number(last.includes(b.name))), top = Math.max(...parts.map((p) => Math.abs(p.beitrag)))
  const sub: Record<string, string> = { Cash: 'Zins ohne Risiko', Markt: 'Aktien und Anleihen halten', Trend: 'Long und short nach Trend', Defensiv: 'Ruhige gegen wilde Branchen', Zinskurve: 'Anleihen nach Zinsgefälle', Gold: 'Immer dabei', Bitcoin: 'Nach Trend', Ether: 'Nach Trend', Kosten: 'Handel und Kredit' }
  return (
    <>
      <h3>Woher die {pct(f.zahlen.rendite)} pro Jahr kommen</h3>
      <ul className="hold">{parts.map((p) => <li key={p.name}><span><span>{p.name}<small>{sub[p.name]}</small></span><b>{p.beitrag > 0 ? '+' : ''}{num(p.beitrag * 100, 1)}</b></span><i className={p.beitrag < 0 ? 'cash' : ''} style={{ width: `${(Math.abs(p.beitrag) / top) * 100}%` }} /></li>)}</ul>
    </>
  )
}

function HouseGlass({ h }: { h: House }) {
  const tones = ['--t1', '--t2', '--t3', '--t4', '--t5'], sl = useRef(new Slosh(0))
  const ref = useGlass((c, W, H, phase, calm, css) => {
    const k = (H - 12) / 146
    sl.current.step(0.94, calm)
    drawGlass(c, 'becher', sl.current.level, h.layers.map((l, i) => ({ color: css(tones[i]), share: l[1] })), { x: W / 2, y: H - 5 - BOTTOM * k, scale: k, ink: css('--ink'), soft: css('--soft'), phase, amp: sl.current.amp * 0.6, bubbles: 0 })
  })
  return (
    <article>
      <canvas ref={ref} role="img" aria-label={`${h.name}: ${h.layers.map(([n, x]) => `${n} ${x} %`).join(', ')}`} />
      <div>
        <h3>{h.name}</h3>
        <p className="small">So wird das {h.unit} verteilt</p>
        <ul>{h.layers.map(([n, x], i) => <li key={n}><i style={{ background: `var(${tones[i]})` }} />{n}<b>{num(x, x % 1 ? 1 : 0)} %</b></li>)}</ul>
      </div>
      <p>{h.text} <a href={h.link.url}>{h.link.label}</a></p>
    </article>
  )
}

function Gauge({ name, v, max }: { name: string; v: number; max: number }) {
  const top = max * 1.35
  return <div className="gauge"><span>{name}<b>{pct(v)}</b></span><div><i style={{ width: `${Math.min(1, v / top) * 100}%` }} /><em style={{ left: `${(max / top) * 100}%` }} /></div><small style={{ paddingLeft: `${(max / top) * 100}%` }}>max {pct(max, 0)}</small></div>
}
