import { useEffect, useMemo, useRef, useState } from 'react'
import { EVENTS, FUNDS, type FundText } from '../content/funds'
import { type FundId, level, type Live, weightsAt } from '../lib/data'
import { day, monthYear, num, pct } from '../lib/fmt'
import { BOTTOM, drawGlass, Slosh } from '../lib/glass'
import { useGlass } from '../lib/useGlass'
import { LineChart } from '../parts/LineChart'

export function Fonds({ live }: { live: Live }) {
  const last = live.wochen.length - 1
  const [week, setWeek] = useState(last), [sel, setSel] = useState(1), [play, setPlay] = useState(false)
  useEffect(() => {
    if (!play) return
    const id = setInterval(() => setWeek((w) => { if (w >= last) { setPlay(false); return last } return w + 1 }), 26)
    return () => clearInterval(id)
  }, [play, last])
  const go = (w: number) => { setPlay(false); setWeek(w) }
  const idx = (iso: string) => { const i = live.wochen.findIndex((d) => d >= iso); return i < 0 ? last : i }
  const near = EVENTS.find((e) => Math.abs(idx(e.week) - week) < 14)
  return (
    <>
      <section className="pad hero">
        <div className="top">
          <h1>Wie viel Verlust verträgt ein Fonds noch?</h1>
          <p className="lead">Jedes Glas ist ein simulierter Fonds. Voll heißt Höchststand, leer heißt: Verlustgrenze erreicht. Dreh die Zeit zurück und schau, was Krisen anrichten.</p>
        </div>
        <Stage live={live} week={week} sel={sel} onSel={setSel} event={near?.name ?? (week === last ? 'Aktueller Stand' : '')} />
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
      <Detail live={live} text={FUNDS[sel]} week={week} onWeek={go} />
    </>
  )
}

function Stage({ live, week, sel, onSel, event }: { live: Live; week: number; sel: number; onSel: (i: number) => void; event: string }) {
  const slosh = useRef(FUNDS.map(() => new Slosh(0)))
  const ref = useGlass((c, w, h, phase, calm, css) => {
    const cell = w / 4, s = Math.min((h - 14) / 146, (cell * 1.06) / 100)
    const ink = css('--ink'), soft = css('--soft'), y = h - 7 - BOTTOM * s
    FUNDS.forEach((f, i) => {
      const d = f.id === 'equity' ? null : live.fonds[f.id], t = d ? level(d.dd[week], d.maxDd) : null, sl = slosh.current[i]
      sl.step(t ?? 0, calm)
      const g = d ? weightsAt(d, week) : null, inv = g ? 1 - g[g.length - 1] : 0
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
            const d = f.id === 'equity' ? null : live.fonds[f.id], dd = d?.dd[week]
            return (
              <button key={f.id} aria-pressed={sel === i} onClick={() => onSel(i)} style={{ '--c': `var(${f.color})` } as React.CSSProperties}>
                <b>{f.name}</b>
                <span>{!d ? 'noch leer' : dd == null ? 'ab 2015' : dd <= -d.maxDd ? 'Grenze gerissen' : pct(dd, 0)}</span>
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
  const dd = live.fonds.core.vergleichDd, n = dd.length
  const d = useMemo(() => 'M0 0' + dd.map((v, i) => `L${((i / (n - 1)) * 1000).toFixed(1)} ${(-(v ?? 0) * 120).toFixed(1)}`).join('') + 'L1000 0Z', [dd, n])
  return <svg className="seismo" viewBox="0 0 1000 42" preserveAspectRatio="none" aria-hidden="true"><path d={d} /><rect x={(week / (n - 1)) * 1000 - 1} width="2" height="42" /></svg>
}

function Detail({ live, text, week, onWeek }: { live: Live; text: FundText; week: number; onWeek: (w: number) => void }) {
  const style = { '--c': `var(${text.color})`, '--on': text.on, '--under': `var(${text.color})`, color: text.on } as React.CSSProperties
  if (text.id === 'equity') return (
    <section className="pad fund" style={style} id="detail"><div className="two"><div><h2>{text.name}</h2><p className="job">{text.job}</p></div><div><p>{text.rule}</p><a className="btn" href="#aktien">Zum Aktien-Rechner</a></div></div></section>
  )
  const f = live.fonds[text.id as FundId], g = weightsAt(f, week), z = f.zahlen
  const volOk = z.vola <= f.maxVola, ddOk = -z.maxdd <= f.maxDd
  const from = f.nav.findIndex((v) => v != null), weeks = live.wochen.slice(from)
  const hold = g ? g.map((x, i) => ({ name: f.anlagen[i], x })).filter((h) => h.x > 0.001).sort((a, b) => b.x - a.x) : []
  return (
    <section className="pad fund" style={style} id="detail">
      <div className="two">
        <div>
          <h2>{text.name}</h2>
          <p className="job">{text.job}</p>
          <p className="result">{volOk && ddOk ? 'Hält im Rückblick beide Grenzen.' : `Reißt im Rückblick die Verlustgrenze knapp: ${pct(-z.maxdd)} statt höchstens ${pct(f.maxDd, 0)}.`}{z.rendite < f.vergleich.rendite && ' Der Schutz kostet Rendite.'}</p>
          <Gauge name="Schwankung pro Jahr" v={z.vola} max={f.maxVola} />
          <Gauge name="Größter Verlust" v={-z.maxdd} max={f.maxDd} />
          <dl className="versus">
            <div className="head"><dt>Gegen {text.bench}</dt><dd>Fonds</dd><dd>Vergleich</dd></div>
            <div><dt>Rendite pro Jahr</dt><dd>{pct(z.rendite)}</dd><dd>{pct(f.vergleich.rendite)}</dd></div>
            <div><dt>Größter Verlust</dt><dd>{pct(-z.maxdd)}</dd><dd>{pct(-f.vergleich.maxdd)}</dd></div>
            <div><dt>Sharpe Ratio</dt><dd>{num(z.sharpe)}</dd><dd>{num(f.vergleich.sharpe)}</dd></div>
          </dl>
        </div>
        <div>
          <LineChart label={`Wert von ${text.name} gegen ${text.bench}`} lines={[{ name: text.name, color: text.on, values: f.nav.slice(from), width: 3 }, { name: text.bench!, color: `color-mix(in srgb, ${text.on} 55%, var(${text.color}))`, values: f.vergleichNav.slice(from) }]} labelAt={(i) => `${monthYear(weeks[i])}, Start bei 100, logarithmisch`} yearAt={(i) => Number(weeks[i].slice(0, 4))} cursor={Math.max(0, week - from)} onPick={(i) => onWeek(i + from)} />
        </div>
      </div>
      <div className="two low">
        <div>
          <h3>{week === live.wochen.length - 1 ? 'Gerade im Fonds' : `Im Fonds, ${monthYear(live.wochen[week])}`}</h3>
          {hold.length ? <ul className="hold">{hold.map((h) => <li key={h.name}><span>{h.name}<b>{pct(h.x, 0)}</b></span><i style={{ width: `${h.x * 100}%` }} className={h.name === 'Cash' ? 'cash' : ''} /></li>)}</ul> : <p>Der Fonds startet erst 2015.</p>}
        </div>
        <div>
          <h3>Die Regel</h3>
          <p>{text.rule}</p>
          {text.paper && <a className="btn" href={`#${text.paper.id}`}>Vorlage: {text.paper.label}</a>}
          <h3 className="gap">Vorwärts-Test</h3>
          <p>{f.live.nav.length > 0 ? `Läuft seit ${day(f.live.tage[0])}, aktuell bei ${num(f.live.nav.at(-1)!, 1)} nach Start bei 100. ${f.live.eintraege} Entscheidungen eingefroren.` : `Die erste Entscheidung ist seit ${day(f.live.seit!)} eingefroren: ${pct(f.live.gewichte!.at(-1)!, 0)} Cash. Der erste Kurs dazu kommt mit dem nächsten Handelstag.`}</p>
        </div>
      </div>
    </section>
  )
}

function Gauge({ name, v, max }: { name: string; v: number; max: number }) {
  const top = max * 1.35
  return <div className="gauge"><span>{name}<b>{pct(v)}</b></span><div><i style={{ width: `${Math.min(1, v / top) * 100}%` }} /><em style={{ left: `${(max / top) * 100}%` }} /></div><small style={{ paddingLeft: `${(max / top) * 100}%` }}>max {pct(max, 0)}</small></div>
}
