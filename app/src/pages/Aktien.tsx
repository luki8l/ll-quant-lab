import { useEffect, useRef, useState } from 'react'
import { KURZ, MEMOS, memo, URTEIL } from '../content/aktien'
import { type Aktie, aktien, eingepreist, type Fall, geschafft, szenarien, urteil } from '../lib/bewertung'
import { store } from '../lib/data'
import { day, num, pct, usd } from '../lib/fmt'
import { BOTTOM, drawGlass, Slosh, TOP } from '../lib/glass'
import { useGlass } from '../lib/useGlass'
import { Kaufzonen } from '../parts/Kaufzonen'
import { Rechner } from '../parts/Rechner'
import { Zonen } from '../parts/Zonen'

const D = aktien.duelle, ALLE = D.flatMap((d) => [d.gross, d.klein]), HOCH = 0.6, VOLL = 2
const lvl = (g: number) => Math.max(0.004, Math.min(1, g / HOCH))
const amber = { '--c': 'var(--amber)', color: '#0d0d0f' } as React.CSSProperties
const at = (x: number, max: number) => `${Math.max(0, Math.min(1, x / max)) * 100}%`

/** Spanne vom vorsichtigen zum guten Fall, gemessen am heutigen Preis. */
function Spanne({ a, s, max }: { a: Aktie; s: Fall; max: number }) {
  const r = (k: keyof Fall) => s[k] / a.boersenwert, weit = r('gut') > max
  return (
    <div className="spanne">
      <i className={weit ? 'weit' : undefined} style={{ left: at(r('vorsichtig'), max), right: `${100 - Math.min(100, (r('gut') / max) * 100)}%` }} />
      {r('mitte') <= max && <b style={{ left: at(r('mitte'), max) }} />}
      <em style={{ left: at(1, max) }} />
    </div>
  )
}

export function Aktien() {
  const [t, setT] = useState(() => store.get('aktie', 'NVDA')), gewaehlt = ALLE.find((a) => a.ticker === t) ?? ALLE[0]
  const duell = D.find((d) => d.gross === gewaehlt || d.klein === gewaehlt)!, seiten = [duell.gross, duell.klein]
  const [eigen, setEigen] = useState<{ reif: number; zins: number } | null>(null)
  const a = gewaehlt, reif = eigen?.reif ?? a.reif, zins = eigen?.zins ?? a.zins
  const g = eigen ? eingepreist(a, reif, zins) : a.eingepreist, s = eigen ? szenarien(a, reif, zins) : a.szenarien, u = urteil(a.boersenwert, s)
  const basis = g == null ? null : geschafft(a.umsatz, g)
  const gW = seiten.map((x) => (x === a ? g : x.eingepreist))
  const waehle = (neu: string) => { setT(neu); store.set('aktie', neu); setEigen(null) }
  const buehne = useRef<HTMLElement>(null), band = useRef<HTMLDivElement>(null)
  useEffect(() => { const b = band.current!, c = b.querySelector<HTMLElement>('[aria-pressed=true]')!; b.scrollTo({ left: c.offsetLeft - (b.clientWidth - c.offsetWidth) / 2 }) }, [duell])

  const sl = useRef([new Slosh(0), new Slosh(0)])
  const ref = useGlass((c, W, H, phase, calm, css) => {
    const k = Math.min((H - 14) / 146, W / 250), y = H - 7 - BOTTOM * k, dx = Math.min(W * 0.27, 190)
    seiten.forEach((x, i) => {
      const f = sl.current[i], wert = gW[i]
      f.step(wert == null ? 0 : lvl(wert), calm)
      drawGlass(c, i ? 'rohr' : 'becher', f.level, [{ color: css('--amber'), share: 1 }], { x: W / 2 + (i ? dx : -dx), y, scale: k, ink: css('--ink'), soft: css('--soft'), phase: phase + i * 2, amp: f.amp * 0.7, bubbles: calm ? 0 : i ? 3 : 6, mark: lvl(x.wachstum3) })
    })
    c.fillStyle = css('--ink'); c.fillRect(0, H - 6, W, 6); c.font = '13px "Onest Variable", sans-serif'; c.textBaseline = 'middle'; c.textAlign = 'center'
    for (const z of [0, 0.2, 0.4, 0.6]) { const yy = y + (BOTTOM - (z / HOCH) * (BOTTOM - TOP)) * k - (z ? 0 : 5); c.fillText(pct(z, 0), W / 2, yy); c.fillRect(W / 2 - 34, yy - 0.75, 9, 1.5); c.fillRect(W / 2 + 25, yy - 0.75, 9, 1.5) }
  })

  const kap = a.eigenkapital + a.schulden - a.cash, netto = a.schulden - a.cash
  const fragen: [boolean, string, string][] = [
    [a.qualitaet.verdient, 'Verdient Geld, auch nach Aktienlöhnen', `${pct(a.fcf / a.umsatz, Math.abs(a.fcf / a.umsatz) < 0.01 ? 1 : 0)} vom Umsatz`],
    [a.qualitaet.rendite, 'Verdient genug auf das eingesetzte Kapital', kap <= 0 ? 'braucht kaum Kapital' : `${pct((a.ebit * 0.79) / kap, 0)}, nötig ${pct(a.zins)}`],
    [a.qualitaet.marge, 'Operative Marge hält oder steigt', `${pct(a.ebit_marge_vor3, 0)} → ${pct(a.ebit / a.umsatz, 0)}`],
    [a.qualitaet.schulden, 'Schulden im Griff', netto <= 0 ? 'mehr Cash als Schulden' : a.ebitda > 0 ? `${num(netto / a.ebitda, 1)}-mal der Jahresgewinn vor Abschreibungen, Grenze 2` : 'kein Gewinn'],
    [a.qualitaet.aktien, 'Verwässert Aktionäre kaum', `${a.aktien_wachstum > 0.0005 ? '+' : ''}${pct(a.aktien_wachstum)} Aktien pro Jahr, Grenze 1 %`],
  ]
  const rang = [...ALLE].sort((x, y) => y.szenarien.mitte / y.boersenwert - x.szenarien.mitte / x.boersenwert)
  const gruppen = (['guenstig', 'fair', 'ambitioniert', 'hoffnung'] as const).map((k) => [k, rang.filter((x) => x.urteil === k)] as const).filter(([, l]) => l.length)
  const proDollar = (x: Aktie) => x.szenarien.mitte / x.boersenwert, [vorn, hinten] = [...seiten].sort((x, y) => proDollar(y) - proDollar(x))
  const weiter = D[(D.indexOf(duell) + 1) % D.length], voll = basis ? Math.round(basis.anteil * 100) : 0, max = Math.max(1.25, Math.min(6, (s.gut / a.boersenwert) * 1.08))

  return (
    <>
      <section className="pad hero" ref={buehne}>
        <div className="top"><h1>Wie viel Hoffnung steckt im Preis?</h1><p className="lead">Zehn Branchen, je ein Großer gegen einen Kleinen. Das Glas zeigt, um wie viel Prozent der Umsatz zehn Jahre lang jedes Jahr wachsen muss, damit der heutige Preis stimmt. Gestrichelt ist, was die Firma in den letzten drei Jahren geschafft hat.</p></div>
        <div className="chips band" ref={band} role="group" aria-label="Branche">{D.map((d) => <button key={d.id} aria-pressed={d === duell} onClick={() => waehle(d.gross.ticker)}>{d.name}</button>)}</div>
        <div className="buehne"><canvas ref={ref} role="img" aria-label={seiten.map((x, i) => `${KURZ[x.ticker]}: ${gW[i] == null ? 'kein Ergebnis' : pct(gW[i]!)} Wachstum eingepreist, ${pct(x.wachstum3)} geliefert`).join('. ')} /></div>
        <div className="cells zwei">{seiten.map((x, i) => <button key={x.ticker} aria-pressed={x === a} onClick={() => waehle(x.ticker)}><b>{KURZ[x.ticker]}</b><span>{gW[i] == null ? 'kein Ergebnis' : `${pct(gW[i]!)} nötig`}</span><small>{pct(x.wachstum3)} geschafft</small><small className="marke">{URTEIL[x === a ? u : x.urteil][0]}</small></button>)}</div>
        <p className="note">Im Duell vorn: {KURZ[vorn.ticker]}. In jedem Dollar Preis steckt im mittleren Fall {num(proDollar(vorn))} Dollar Wert, bei {KURZ[hinten.ticker]} {num(proDollar(hinten))}.{seiten.some((x, i) => Math.max(gW[i] ?? 0, x.wachstum3) > HOCH) && ` Das Glas endet bei ${pct(HOCH, 0)}, darüber zeigt es nicht mehr an.`}</p>
      </section>

      <section className="pad fund" style={amber}>
        <div className="two">
          <div>
            <h2>{KURZ[a.ticker]} <small>{a.ticker}</small></h2>
            <p className="job">{MEMOS[a.ticker].was}</p>
            {a.ticker === 'COST' && <p className="memolink"><a href="#memo-cost">Das lange Memo zu Costco lesen</a></p>}
            <p className="siegel" aria-live="polite">{URTEIL[u][0]}</p>
            <p className="result">{URTEIL[u][1]}{eigen && ' Gerechnet mit deinen Annahmen.'}</p>
            <p>{memo(a.ticker)}</p>
            {MEMOS[a.ticker].quelle && <p className="small">Quelle: <a href={MEMOS[a.ticker].quelle![1]} target="_blank" rel="noreferrer">{MEMOS[a.ticker].quelle![0]}</a></p>}
            <dl>
              <div><dt>Börsenwert</dt><dd>{usd(a.boersenwert)}</dd></div>
              <div><dt>Umsatz in zwölf Monaten</dt><dd>{usd(a.umsatz)}</dd></div>
              <div><dt>Letztes Quartal gegen Vorjahr</dt><dd>{pct(a.wachstum_quartal)}</dd></div>
            </dl>
          </div>
          <div>
            <h3>Wert in drei Fällen</h3>
            <Spanne a={a} s={s} max={max} />
            <ul className="faelle"><li>Vorsichtig<b>{usd(s.vorsichtig)}</b></li><li>Mitte<b>{usd(s.mitte)}</b></li><li>Gut<b>{usd(s.gut)}</b></li></ul>
            <p className="small">Der senkrechte Strich ist der heutige Börsenwert.</p>
            <div className="taps gap">
              <label><span>Reife Marge<b>{pct(reif, 0)}</b></span><input type="range" min={2} max={45} step={1} value={Math.round(reif * 100)} onChange={(e) => setEigen({ reif: Number(e.target.value) / 100, zins })} /></label>
              <label><span>Verlangte Rendite pro Jahr<b>{pct(zins)}</b></span><input type="range" min={7} max={15} step={0.5} value={zins * 100} onChange={(e) => setEigen({ reif, zins: Number(e.target.value) / 100 })} /></label>
            </div>
            {eigen ? <button onClick={() => setEigen(null)}>Zurück zu unseren Annahmen</button> : <p className="small">{a.urteil === a.gegenprobe.urteil ? 'Auch' : 'Achtung,'} mit {a.fcf <= 0 ? 'nur der halben Marge von' : a.fcf / a.umsatz > a.gegenprobe.marge ? 'unserem Höchstwert bei der Marge,' : 'der heutigen Marge von'} {pct(a.gegenprobe.marge, a.gegenprobe.marge < 0.01 ? 1 : 0)}{a.fcf / a.umsatz > a.gegenprobe.marge && ','} {a.urteil === a.gegenprobe.urteil ? `bleibt es bei „${URTEIL[a.urteil][0]}“.` : `kippt das Urteil auf „${URTEIL[a.gegenprobe.urteil][0]}“.`} Schieb selbst an den Reglern.</p>}
          </div>
        </div>
      </section>

      <section className="pad">
        <div className="two">
          <div>
            <h3>So viele von 100 Firmen haben das geschafft</h3>
            <div className="hundert" role="img" aria-label={basis ? `${pct(basis.anteil)} ähnlich großer Firmen` : 'kein Ergebnis'}>{Array.from({ length: 100 }, (_, i) => <i key={i} className={i < voll ? 'da' : undefined} />)}</div>
            <p>{basis == null || g == null ? 'Mit diesen Annahmen gibt es kein sinnvolles Ergebnis.' : basis.anteil < 0.0005 ? `Praktisch keine Firma dieser Größe wuchs zehn Jahre lang ${pct(g)} im Jahr. Die Quelle rundet auf 0,0 %.` : basis.offen ? `${pct(g)} im Jahr sind so viel, dass die Quelle nicht mehr genauer zählt. Höchstens ${pct(basis.anteil)} der Firmen dieser Größe kamen dorthin.` : `${pct(basis.anteil)} der Firmen dieser Größe wuchsen zehn Jahre lang mindestens ${pct(g)} im Jahr.`}</p>
            <p className="src">Weltweit, 1950 bis 2015. Quelle: The Base Rate Book von Mauboussin, Callahan und Majd (2016).</p>
          </div>
          <div>
            <h3>Qualität: {a.punkte} von 5</h3>
            <ul className="fragen">{fragen.map(([ja, n, z]) => <li key={n}><i className={ja ? 'ja' : undefined} aria-label={ja ? 'Ja' : 'Nein'} role="img">{ja ? '✓' : '×'}</i><span>{n}<small>{z}</small></span></li>)}</ul>
            <p className="src">Die Grenze von 1 % bei neuen Aktien haben wir gesetzt. In unserem <a href="#verwaesserung">Paper-Test</a> war der Effekt da, aber zu klein, um sie zu belegen.</p>
          </div>
        </div>
        {a.these && aktien.these && <p className="these"><b>Eingefroren mit Kursen vom {day(aktien.these)}: {URTEIL[a.these.urteil][0]}.</b> {a.start > 0.005 ? `Liegt der Jahresumsatz in zwölf Monaten unter ${usd(a.these.ziel12[0])}, war sogar unser vorsichtiger Fall zu optimistisch. Beim Start waren es ${usd(a.these.umsatz)}.` : `Wir nehmen kein Wachstum an. Fällt der Jahresumsatz in zwölf Monaten unter ${usd(a.these.ziel12[0])}, war sogar das zu optimistisch.`}</p>}
        <button className="gap" onClick={() => { waehle(weiter.gross.ticker); buehne.current?.scrollIntoView() }}>Nächstes Duell: {weiter.name}</button>
      </section>

      <Kaufzonen ticker={a.ticker} waehle={(t) => { waehle(t); document.getElementById('kaufzonen')?.scrollIntoView() }} />

      <Zonen ticker={a.ticker} zins={a.zins} />

      <section className="pad alle">
        <h2>Alle zwanzig im Vergleich</h2>
        <p className="lead">Der Balken ist die Spanne vom vorsichtigen zum guten Fall. Berührt er den Strich, ist der heutige Preis erklärbar. Tippe eine Firma an.</p>
        {gruppen.map(([k, liste]) => (
          <div key={k} className="gruppe">
            <h3>{URTEIL[k][0]} <small>{liste.length} von {ALLE.length}</small></h3>
            <ul>{liste.map((x) => <li key={x.ticker}><button onClick={() => { waehle(x.ticker); buehne.current?.scrollIntoView() }}><span>{KURZ[x.ticker]}{x.gegenprobe.urteil !== x.urteil && <small>heutige Marge: {URTEIL[x.gegenprobe.urteil][0]}</small>}</span><Spanne a={x} s={x.szenarien} max={VOLL} /></button></li>)}</ul>
          </div>
        ))}
        <div className="two gap">
          <div><h3>Warum so viel Hoffnung?</h3><p>Unsere Regel ist streng. Wir verlangen {pct(D[0].gross.zins)} Rendite bei Großen und {pct(D[0].klein.zins)} bei Kleinen, ziehen Aktienlöhne ab und lassen jedes Wachstum auslaufen. „Viel Hoffnung“ heißt nicht, dass die Aktie fällt. Es heißt, dass mehr gut gehen muss als in unserem guten Fall.</p></div>
          <div><h3>Was du wissen solltest</h3><p>Die Großen sind von Hand gewählt, die Kleinen nach einer festen Regel. Das ist kein Fonds und kein Backtest. Die Margen sind Annahmen, deshalb die Gegenprobe. Umsatz, Cashflow und Aktienlöhne des letzten Geschäftsjahres sind mit den Berichten der US-Börsenaufsicht SEC abgeglichen. Stand {day(aktien.stand)}.</p></div>
        </div>
      </section>
      <Rechner />
    </>
  )
}
