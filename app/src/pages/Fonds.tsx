import { useEffect, useMemo, useRef, useState } from 'react'
import { EVENTS, type FundText, FUNDS, type House, HOUSES } from '../content/funds'
import { type Fund, level, type Live, pick, store, variants, weightsAt } from '../lib/data'
import { day, monthYear, num, pct } from '../lib/fmt'
import { BOTTOM, drawGlass, Slosh } from '../lib/glass'
import { useGlass } from '../lib/useGlass'
import { LineChart } from '../parts/LineChart'

export function Fonds({ live }: { live: Live }) {
  const last = live.wochen.length - 1
  const [week, setWeek] = useState(last), [sel, setSel] = useState(1), [play, setPlay] = useState(false), [test, setTest] = useState(() => store.get('test', false))
  useEffect(() => store.set('test', test), [test])
  useEffect(() => {
    if (!play) return
    const id = setInterval(() => setWeek((w) => { if (w >= last) { setPlay(false); return last } return w + 1 }), 26)
    return () => clearInterval(id)
  }, [play, last])
  const go = (w: number) => { setPlay(false); setWeek(w) }
  const idx = (iso: string) => { const i = live.wochen.findIndex((d) => d >= iso); return i < 0 ? last : i }
  const near = EVENTS.find((e) => Math.abs(idx(e.week) - week) < 14)
  const funds = FUNDS.map((f) => pick(live, f.id, test))
  return (
    <>
      <section className="pad hero">
        <div className="top">
          <h1>Wie viel Verlust verträgt ein Fonds noch?</h1>
          <p className="lead">Jedes Glas ist ein simulierter Fonds. Voll heißt Höchststand, leer heißt: Verlustgrenze erreicht. Dreh die Zeit zurück und schau, was Krisen anrichten.</p>
        </div>
        <div className="pickver">
          <div className="seg" role="group" aria-label="Bauweise"><button aria-pressed={!test} onClick={() => setTest(false)}>Version 1.0</button><button aria-pressed={test} onClick={() => setTest(true)}>Version 2.1 im Test</button></div>
          <p>{test ? 'Den Markt halten und einen Trend-Motor obendrauf setzen. Reißt im Rückblick die eigenen Verlustgrenzen und ist deshalb noch nicht Hauptversion.' : 'Die Hauptversion: lieber raus aus fallenden Märkten.'}</p>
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
      <Detail live={live} text={FUNDS[sel]} fund={funds[sel]} week={week} onWeek={go} onTest={() => setTest(true)} />
      <section className="pad">
        <h2>Was wir uns bei den Großen abschauen</h2>
        <div className="houses">{HOUSES.map((h) => <HouseGlass key={h.name} h={h} />)}</div>
      </section>
    </>
  )
}

function Stage({ live, funds, week, sel, onSel, event }: { live: Live; funds: (Fund | null)[]; week: number; sel: number; onSel: (i: number) => void; event: string }) {
  const slosh = useRef(FUNDS.map(() => new Slosh(0)))
  const ref = useGlass((c, w, h, phase, calm, css) => {
    const cell = w / 4, s = Math.min((h - 14) / 146, (cell * 1.06) / 100)
    const ink = css('--ink'), soft = css('--soft'), y = h - 7 - BOTTOM * s
    FUNDS.forEach((f, i) => {
      const d = funds[i], t = d ? level(d.dd[week], d.maxDd) : null, sl = slosh.current[i]
      sl.step(t ?? 0, calm)
      const g = d ? weightsAt(d, week) : null, inv = g ? Math.min(1, g.slice(0, -1).reduce((a, x) => a + Math.abs(x), 0)) : 0
      drawGlass(c, f.shape, sl.level, [{ color: css(f.color), share: 1 }], { x: cell * (i + 0.5), y, scale: s, ink, soft, phase: phase + i * 1.7, amp: sl.amp, bubbles: calm ? 0 : Math.round(inv * 12), mark: d ? level(d.vergleichDd[week], d.maxDd) : null, empty: t == null, ticks: true })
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
            const d = funds[i], dd = d?.dd[week]
            return (
              <button key={f.id} aria-pressed={sel === i} onClick={() => onSel(i)} style={{ '--c': `var(${f.color})` } as React.CSSProperties}>
                <b>{f.name}</b>
                <span>{!d ? 'noch leer' : dd == null ? `ab ${d.zahlen.von.slice(0, 4)}` : dd <= -d.maxDd ? 'Grenze gerissen' : pct(dd, 0)}</span>
                <small>{d ? `max ${pct(-d.maxDd, 0)}` : 'in Arbeit'}</small>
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
  const dd = pick(live, 'core')!.vergleichDd, n = dd.length
  const d = useMemo(() => 'M0 0' + dd.map((v, i) => `L${((i / (n - 1)) * 1000).toFixed(1)} ${(-(v ?? 0) * 120).toFixed(1)}`).join('') + 'L1000 0Z', [dd, n])
  return <svg className="seismo" viewBox="0 0 1000 42" preserveAspectRatio="none" aria-hidden="true"><path d={d} /><rect x={(week / (n - 1)) * 1000 - 1} width="2" height="42" /></svg>
}

function Detail({ live, text, fund: f, week, onWeek, onTest }: { live: Live; text: FundText; fund: Fund | null; week: number; onWeek: (w: number) => void; onTest: () => void }) {
  const [fair, setFair] = useState(true)
  const style = { '--c': `var(${text.color})`, '--on': text.on, '--under': `var(${text.color})`, color: text.on } as React.CSSProperties
  const recipe = text.rules[f?.version ?? '1.0']!, link = recipe.paper && <a className="btn" href={`#${recipe.paper.id}`}>{f ? 'Vorlage: ' : ''}{recipe.paper.label}</a>
  if (!f) return (
    <section className="pad fund" style={style} id="detail"><div className="two"><div><h2>{text.name}</h2><p className="job">{text.job}</p></div><div><p>{recipe.rule}</p><div className="chips">{link}<button className="btn" onClick={onTest}>Version 2.1 ansehen</button></div></div></div></section>
  )
  const g = weightsAt(f, week), z = f.zahlen, e = f.gleichesRisiko, diff = z.rendite - e.rendite
  const volOk = z.vola <= f.maxVola, ddOk = -z.maxdd <= f.maxDd
  const from = f.nav.findIndex((v) => v != null), weeks = live.wochen.slice(from)
  const hold = g ? g.map((x, i) => ({ name: i === g.length - 1 && x < 0 ? 'Kredit' : f.anlagen[i], x, cash: i === g.length - 1 })).filter((h) => Math.abs(h.x) > 0.004).sort((a, b) => b.x - a.x) : []
  const widest = Math.max(1, ...hold.map((h) => Math.abs(h.x)))
  const proof = f.version === '2.1' ? variants.runde2[text.id as 'preserve' | 'core' | 'equity'].vorsprung.vorne : null
  const versus = fair ? { name: `${text.short}, gleiches Risiko`, values: f.gleichNav } : { name: text.bench, values: f.vergleichNav }
  return (
    <section className="pad fund" style={style} id="detail">
      <div className="two">
        <div>
          <h2>{text.name} <small>{f.version}</small></h2>
          <p className="job">{text.job}</p>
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
          <div className="seg" role="group" aria-label="Vergleichslinie"><button aria-pressed={fair} onClick={() => setFair(true)}>Gleiches Risiko</button><button aria-pressed={!fair} onClick={() => setFair(false)}>Ohne Regeln</button></div>
          <LineChart label={`Wert von ${text.name} gegen ${versus.name}`} lines={[{ name: text.name, color: text.on, values: f.nav.slice(from), width: 3 }, { name: versus.name, color: `color-mix(in srgb, ${text.on} 55%, var(${text.color}))`, values: versus.values.slice(from) }]} labelAt={(i) => `${monthYear(weeks[i])}, Start bei 100, logarithmisch`} yearAt={(i) => Number(weeks[i].slice(0, 4))} cursor={Math.max(0, week - from)} onPick={(i) => onWeek(i + from)} />
          <div className="gauges"><Gauge name="Schwankung pro Jahr" v={z.vola} max={f.maxVola} /><Gauge name="Größter Verlust" v={-z.maxdd} max={f.maxDd} /></div>
        </div>
      </div>
      <div className="two low">
        <div>
          {f.quellen.length > 0 && <Sources f={f} />}
          <h3 className={f.quellen.length ? 'gap' : ''}>{week === live.wochen.length - 1 ? 'Gerade im Fonds' : `Im Fonds, ${monthYear(live.wochen[week])}`}</h3>
          {hold.length ? <ul className="hold">{hold.map((h) => <li key={h.name}><span>{h.name}<b>{pct(h.x, 0)}</b></span><i style={{ width: `${(Math.abs(h.x) / widest) * 100}%` }} className={h.cash || h.x < 0 ? 'cash' : ''} /></li>)}</ul> : <p>Der Fonds startet erst {monthYear(z.von)}.</p>}
          {hold.some((h) => h.x < 0 && !h.cash) && <p className="small">Minus heißt: Der Fonds setzt auf fallende Kurse. Schraffiert sind diese Wetten und der Kredit.</p>}
        </div>
        <div>
          <h3>Die Regel</h3>
          <p>{recipe.rule}</p>
          {link}
          {proof != null && <><h3 className="gap">Wie sicher ist der Vorsprung?</h3><p>Nicht sehr. Würfeln wir die Monate der Vergangenheit 10.000-mal neu zusammen, hat der Fonds nur in {pct(proof, 0)} der Fälle die bessere Sharpe Ratio. Außerdem kannten wir die Daten schon, als wir Version 2.1 gebaut haben.</p></>}
          <h3 className="gap">Vorwärts-Test</h3>
          <p>{f.live.nav.length > 0 ? `Läuft seit ${day(f.live.tage[0])}, aktuell bei ${num(f.live.nav.at(-1)!, 1)} nach Start bei 100. ${f.live.eintraege} ${f.live.eintraege === 1 ? 'Entscheidung' : 'Entscheidungen'} eingefroren.` : f.live.seit ? `Die erste Entscheidung ist seit ${day(f.live.seit)} eingefroren. Der erste Kurs dazu kommt mit dem nächsten Handelstag.` : 'Die erste Entscheidung kommt mit dem nächsten Nachtlauf.'}{f.version === '2.1' && ' Am 31. Dez 2027 vergleichen wir beide Versionen nur mit diesen Einträgen.'}</p>
        </div>
      </div>
    </section>
  )
}

/** Rendite pro Jahr nach Quelle: Teile ergeben zusammen genau die Fondsrendite. */
function Sources({ f }: { f: Fund }) {
  const parts = ['Cash', 'Markt', 'Trend', 'Kosten'].map((n) => f.quellen.find((q) => q.name === n)!), top = Math.max(...parts.map((p) => Math.abs(p.beitrag)))
  const sub: Record<string, string> = { Cash: 'Zins ohne Risiko', Markt: 'Aktien und Anleihen halten', Trend: 'Long und short nach Trend', Kosten: 'Handel und Kredit' }
  return (
    <>
      <h3>Woher die {pct(f.zahlen.rendite)} pro Jahr kommen</h3>
      <ul className="hold">{parts.map((p) => <li key={p.name}><span><span>{p.name}<small>{sub[p.name]}</small></span><b>{p.beitrag > 0 ? '+' : ''}{num(p.beitrag * 100, 1)}</b></span><i className={p.beitrag < 0 ? 'cash' : ''} style={{ width: `${(Math.abs(p.beitrag) / top) * 100}%` }} /></li>)}</ul>
    </>
  )
}

function HouseGlass({ h }: { h: House }) {
  const tones = ['--t1', '--t2', '--t3', '--t4'], sl = useRef(new Slosh(0))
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
        <ul>{h.layers.map(([n, x], i) => <li key={n}><i style={{ background: `var(${tones[i]})` }} />{n}<b>{num(x, 0)} %</b></li>)}</ul>
      </div>
      <p>{h.text} <a href={h.link.url}>{h.link.label}</a></p>
    </article>
  )
}

function Gauge({ name, v, max }: { name: string; v: number; max: number }) {
  const top = max * 1.35
  return <div className="gauge"><span>{name}<b>{pct(v)}</b></span><div><i style={{ width: `${Math.min(1, v / top) * 100}%` }} /><em style={{ left: `${(max / top) * 100}%` }} /></div><small style={{ paddingLeft: `${(max / top) * 100}%` }}>max {pct(max, 0)}</small></div>
}
