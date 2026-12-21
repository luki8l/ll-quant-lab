import { useEffect, useRef, useState } from 'react'
import d from '../../data/studien/korrelation.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, e = k.etf_alles, f = k.french_vor_etf, fe = k.french_etf_zeit, nv = k.etf_nach_veroeffentlichung
const s2 = (x: number) => num(x, 2)
const xs = Object.keys(e.je_x)
const tE = xs.map((x) => e.je_x[x as keyof typeof e.je_x].t), tF = xs.map((x) => f.je_x[x as keyof typeof f.je_x].t)
const imBereich = (x: string) => Number(x) >= k.bereich[0] - 1e-9
const tiefF = Math.min(...xs.filter(imBereich).map((x) => f.je_x[x as keyof typeof f.je_x].t))
const fruehF = Math.max(...xs.filter((x) => Number(x) <= 1.02).map((x) => f.je_x[x as keyof typeof f.je_x].t))
const fruehE = Math.max(...xs.filter((x) => Number(x) <= 1.02).map((x) => e.je_x[x as keyof typeof e.je_x].t))
const ueber = (r: number, tage: number) => (1 + r) ** (tage / 252) - 1

/** t-Wert des Alphas für jedes X, ETFs und Branchen vor 1998, ohne Kosten. */
function JeX() {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(640)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 640)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const H = 240, L = 34, R = W - 58, T = 14, B = H - 30
  const lo = Math.min(-3, ...tE, ...tF), hi = Math.max(3, ...tE, ...tF)
  const X = (i: number) => L + (i / (xs.length - 1)) * (R - L), Y = (t: number) => B - ((t - lo) / (hi - lo)) * (B - T)
  const pfad = (v: number[]) => v.map((t, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(t).toFixed(1)}`).join('')
  const b0 = xs.findIndex(imBereich)
  return (
    <figure className="pfade">
      <svg ref={ref} height={H} role="img" aria-label={`t-Wert des Alphas je X. ETFs: ${xs.map((x, i) => `${x} ${s2(tE[i])}`).join(', ')}. Vor 1998: ${xs.map((x, i) => `${x} ${s2(tF[i])}`).join(', ')}`}>
        <rect x={X(b0)} y={T} width={X(xs.length - 1) - X(b0)} height={B - T} fill="var(--line)" opacity={0.5} />
        {[-2, 0, 2].map((t) => <g key={t}><line x1={L} x2={R} y1={Y(t)} y2={Y(t)} stroke={t ? 'var(--soft)' : 'var(--line)'} strokeDasharray={t ? '4 4' : undefined} /><text x={L - 6} y={Y(t) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{num(t, 0)}</text></g>)}
        <path d={pfad(tF)} fill="none" stroke={GRAU} strokeWidth={2} />
        <path d={pfad(tE)} fill="none" stroke="var(--ink)" strokeWidth={2} />
        {tF.map((t, i) => <circle key={`f${i}`} cx={X(i)} cy={Y(t)} r={3} fill={GRAU} />)}
        {tE.map((t, i) => <circle key={`e${i}`} cx={X(i)} cy={Y(t)} r={3} fill="var(--ink)" />)}
        <text x={R + 6} y={Y(tE[tE.length - 1]) + 4} fontSize="13" fill="var(--ink)">ETFs</text>
        <text x={R + 6} y={Y(tF[tF.length - 1]) + 4} fontSize="13" fill="var(--soft)">bis 1998</text>
        {xs.map((x, i) => (i % 5 === 0) && <text key={x} x={X(i)} y={B + 18} textAnchor="middle" fontSize="13" fill="var(--soft)">{num(Number(x), 2)}</text>)}
      </svg>
      <figcaption className="note"><span className="punkt dunkel" style={{ opacity: 1 }} aria-hidden="true" /> ETFs ab 1999 <span className="punkt grau" aria-hidden="true" /> Branchen von French bis 1998. t-Wert des Alphas gegen den Markt für jedes X, ohne Kosten. Grau hinterlegt: der Bereich {num(k.bereich[0], 2)} bis {num(k.bereich[1], 2)}, den das Paper robust nennt. Gestrichelt: t = 2 und −2.</figcaption>
    </figure>
  )
}

const FENSTER: [string, { t: number }, { t: number }][] = [['20 gegen 60 Tage, die Regel', e.bereich_k0, f.bereich_k0], ['10 gegen 60 Tage', e.fenster_10_60, f.fenster_10_60], ['60 gegen 252 Tage', e.fenster_60_252, f.fenster_60_252]]

function Bild() {
  return (
    <div className="bild">
      <h3>Wie im Paper, aber ohne sicheres Alpha</h3>
      <Zahlen liste={[['ETFs, Sharpe mit Absicherung', s2(e.bereich_k2.sharpe)], ['SPY allein', s2(e.markt.sharpe)], ['Alpha vor 1998, t', s2(f.bereich_k0.t)]]} />
      <p className="note">Paper: 0,52 bis 0,60 mit Absicherung, SPY 0,52. Unsere Regel nimmt alle 14 Werte von X im Bereich zusammen, mit 2 Basispunkten pro Weg. Im Schnitt ist auf den ETFs {pct(e.abgesichert_anteil, 0)} des Depots abgesichert.</p>
      <h3>Jedes X für sich</h3>
      <JeX />
      <h3>Der Tag nach dem Signal</h3>
      <Balken zeig={(x) => `${num(x, 1)} bp`} reihen={[['ETFs, nach einem Signal', e.markt_nach_signal.mit_bp], ['ETFs, übrige Tage', e.markt_nach_signal.ohne_bp], ['Bis 1998, nach einem Signal', f.markt_nach_signal.mit_bp], ['Bis 1998, übrige Tage', f.markt_nach_signal.ohne_bp]].map(([name, x]) => ({ name: name as string, wert: x as number, farbe: GRAU }))} />
      <p className="note">Mittlere Tagesrendite des Marktes in Basispunkten. Auch nach einem Signal steigt er im Schnitt, nur weniger. t-Wert des Unterschieds: {s2(e.markt_nach_signal.t_unterschied)} auf den ETFs, {s2(f.markt_nach_signal.t_unterschied)} bis 1998.</p>
      <h3>Andere Fenster</h3>
      <div className="memotabelle kipp" role="table" aria-label="t-Werte des Alphas für andere Fenster">
        <div role="row" className="kopf"><span role="columnheader">t-Wert, ohne Kosten</span><span role="columnheader">ETFs</span><span role="columnheader">Bis 1998</span></div>
        {FENSTER.map(([name, a, b]) => <div role="row" key={name}><span role="cell">{name}</span><span role="cell">{s2(a.t)}</span><span role="cell">{s2(b.t)}</span></div>)}
      </div>
      <p className="note">Das Paper nennt diese Fenster, zeigt aber keine Zahlen dazu. Keines erreicht t = 2.</p>
    </div>
  )
}

const TEXTE = ['Branchen von French bis 1998, ohne Kosten: Alpha über null, t ≥ 2', 'Sektor-ETFs bis heute, mit 2 Basispunkten: Alpha über null, t ≥ 2']
export const artikel: Artikel = {
  idee: 'Wenn Sektoren, die sonst verschieden laufen, plötzlich alle gleich laufen, ist oft Stress im Markt. Mesicek misst das so: Steigt die mittlere Korrelation der neun Sektor-ETFs über 20 Tage auf mehr als das X-Fache der über 60 Tage, ist man am nächsten Tag nicht im Markt. Korrelation heißt, wie stark zwei Kurse am selben Tag in dieselbe Richtung gehen. Für X von 1,12 bis 1,25 kommt SPY so auf ein Sharpe-Verhältnis von 0,52 bis 0,60, ohne Absicherung auf 0,52.',
  titel: 'Quantpedia (2026): Correlation Acceleration', url: 'https://quantpedia.com/correlation-acceleration-detecting-market-stress-through-rising-etf-correlations/',
  gegen: { label: 'Pollet, Wilson (2010): Average Correlation and Stock Market Returns', url: 'https://econpapers.repec.org/RePEc:eee:jfinec:v:96:y:2010:i:3:p:364-380' },
  antwort: `Kippt, nach unserer Regel. Auf den ETFs sieht es aus wie im Paper: Der robuste Bereich kommt mit Kosten auf ein Sharpe-Verhältnis von ${s2(e.bereich_k2.sharpe)}, SPY allein auf ${s2(e.markt.sharpe)}. Das Alpha gegen SPY ist aber nicht sicher von null zu unterscheiden (t = ${s2(e.bereich_k2.t)}). Vor 1998, auf den zwölf Branchen von French, schadet dieselbe Regel sogar: Alpha ${pct(f.bereich_k0.alpha_jahr, 1)} im Jahr, t = ${s2(f.bereich_k0.t)}.`,
  haken: `Mitten im Bereich, den das Paper robust nennt, ist das Alpha vor 1998 deutlich negativ (t bis ${s2(tiefF)}). Das passt zu Pollet und Wilson: Steigt die Korrelation, steigt das Risiko, und dafür wird man bezahlt. Wer aussteigt, verpasst einen Teil davon. Auch auf den ETFs steigt der Markt am Tag nach einem Signal im Schnitt noch, nur weniger. Was die Regel dort besser aussehen lässt, ist vor allem der kleinere größte Verlust: ${pct(e.bereich_k2.max_verlust, 0)} statt ${pct(e.markt.max_verlust, 0)}. Vor 1998 hat dasselbe Signal fast nichts gespart (${pct(f.bereich_k0.max_verlust, 0)} statt ${pct(f.markt.max_verlust, 0)}).`,
  folge: 'Für unsere Fonds ändert sich nichts. Weniger Schwankung bekommt man auch billiger, mit weniger Aktien. Für einen Händler ist die Korrelation ein Warnlicht, das man anschauen kann, aber keine Regel, an der man Geld verdient.',
  mehr: { label: 'Zur VIX-Kurve, die ruhige Märkte abpassen wollte', url: '#vixkurve' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `t = ${s2(x.wert)}`,
  hinweise: [
    `Nach der Veröffentlichung am 6.11.2026 gab es nur ${num(nv.markt.tage, 0)} Handelstage, an fast allen war das Signal an. SPY verlor in dieser Zeit ${pct(-ueber(nv.markt.rendite, nv.markt.tage), 1)}, das abgesicherte Depot gewann ${pct(ueber(nv.bereich_k2.rendite, nv.bereich_k2.tage), 1)}. Das ist viel zu kurz für ein Urteil.`,
    `Bei X von 1,00 bis 1,02, also schon bei jedem leichten Anstieg, hatte die Regel vor 1998 ein deutliches Alpha (t bis ${s2(fruehF)}), auf den ETFs danach nicht (t bis ${s2(fruehE)}). Das war nicht unsere Frage, und unter 26 Werten findet man so etwas leicht.`,
    `Mit den Branchen von French statt der ETFs ist das Alpha in denselben Jahren noch schwächer (t = ${s2(fe.bereich_k0.t)}). Bei French sind es zwölf Branchen und 66 Paare statt neun Sektoren und 36 Paare.`,
    'Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil und dieselben Zahlen.',
    'Tageskurse von Yahoo, bereinigt um Dividenden. Daten von Ken French nur als Kennzahlen.',
  ], Bild,
}
