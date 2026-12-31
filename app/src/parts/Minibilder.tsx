import { useEffect, useRef, useState } from 'react'
import d from '../data/studien/minifonds.json'
import { num, pct } from '../lib/fmt'
import { bau, N, NACHHER, RANG_NACHHER, RANG_VORHER, SORTEN, VORHER } from '../lib/minifonds'
import { Wahl } from './Bilder'

const vz = (x: number, n = 1) => `${x >= 0.5 * 10 ** (-n - 2) ? '+' : ''}${pct(x, n)}`
const breite = (el: React.RefObject<SVGSVGElement | null>, setzen: (w: number) => void) => { const ro = new ResizeObserver(() => setzen(el.current?.clientWidth ?? 0)); ro.observe(el.current!); return () => ro.disconnect() }
const KURZ = ['Bremse', 'Halteband', 'Branchen-Deckel', 'Ruhig wiegt mehr']
const beschreibe = (i: number) => { const b = bau(i), t = KURZ.filter((_, k) => b.tricks[k]); return `${b.mischung.map((s) => SORTEN[s]).join(' + ')}, je ${b.plaetze}${b.note ? ', gemeinsame Note' : ''}${t.length ? `, ${t.join(', ')}` : ''}` }

/** Alle 880 Fonds: Vorsprung vor dem Vergleich vorher und nachher. */
export function Wolke880({ mein, zeigMein, original, sieger }: { mein: number; zeigMein: boolean; original: number; sieger: number }) {
  const ref = useRef<SVGSVGElement>(null), [w, setW] = useState(0), [an, setAn] = useState<number | null>(null)
  useEffect(() => breite(ref, setW), [])
  const H = Math.max(320, Math.min(480, w * 0.52)), L = 50, R = w - 14, T = 16, B = H - 42
  const g = (x: number[]) => { const a = Math.min(...x), b = Math.max(...x), p = (b - a) * 0.05; return [Math.min(a - p, -0.01), Math.max(b + p, 0.01)] }, [x0, x1] = g(VORHER), [y0, y1] = g(NACHHER)
  const X = (v: number) => L + ((v - x0) / (x1 - x0)) * (R - L), Y = (v: number) => B - ((v - y0) / (y1 - y0)) * (B - T)
  const ticks = (a: number, b: number, s: number) => { const t = []; for (let v = Math.ceil(a / s) * s; v <= b; v += s) t.push(Math.round(v * 1000) / 1000); return t }
  const suche = (e: React.PointerEvent) => { const q = ref.current!.getBoundingClientRect(), px = e.clientX - q.left, py = e.clientY - q.top; let b = -1, s = 500; for (let i = 0; i < N; i++) { const k = (X(VORHER[i]) - px) ** 2 + (Y(NACHHER[i]) - py) ** 2; if (k < s) { s = k; b = i } } setAn(b < 0 ? null : b) }
  const marken: [number, string, string][] = [[original, 'Original', 'var(--pink)'], [sieger, 'Bester bis 2020', 'var(--amber)'], ...(zeigMein && mein !== original && mein !== sieger ? [[mein, 'Deiner', 'var(--blue)'] as [number, string, string]] : [])]
  const p = an ?? (zeigMein ? mein : sieger)
  return (
    <div className="wolke gap">
      <svg ref={ref} height={H} role="img" aria-label={`Vorsprung von ${N} Fonds bis 2020 und danach`} onPointerMove={suche} onPointerDown={suche} onPointerLeave={() => setAn(null)}>
        {w > 0 && <>
          {ticks(x0, x1, w < 520 ? 0.1 : 0.05).map((t) => <text key={`x${t}`} x={X(t)} y={B + 18} textAnchor="middle" fontSize="13" fill="var(--soft)">{pct(t, 0)}</text>)}
          {ticks(y0, y1, 0.05).map((t) => <text key={`y${t}`} x={L - 8} y={Y(t) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{pct(t, 0)}</text>)}
          <line x1={X(0)} x2={X(0)} y1={T} y2={B} stroke="var(--ink)" strokeWidth="1.5" /><line x1={L} x2={R} y1={Y(0)} y2={Y(0)} stroke="var(--ink)" strokeWidth="1.5" />
          <text x={(L + R) / 2} y={H - 4} textAnchor="middle" fontSize="13" fill="var(--soft)">Vorsprung pro Jahr bis 2020</text>
          <text x={L + 4} y={T - 3} fontSize="13" fill="var(--soft)">Vorsprung pro Jahr ab 2021</text>
          {VORHER.map((v, i) => <circle key={i} cx={X(v)} cy={Y(NACHHER[i])} r={w < 520 ? 2.6 : 3.4} fill="var(--past)" opacity=".62" />)}
          {marken.map(([i, n, f]) => { const x = X(VORHER[i]), y = Y(NACHHER[i]), rechts = x > R - 120, hoch = rechts && i === sieger; return <g key={n}><circle cx={x} cy={y} r="8" fill={f} stroke="var(--bg)" strokeWidth="2.5" /><text x={hoch ? Math.min(R, x + 24) : rechts ? x - 13 : x + 13} y={hoch ? y - 15 : y + 5} textAnchor={rechts ? 'end' : 'start'} fontSize="15" fontWeight="700" fill="var(--ink)" stroke="var(--bg)" strokeWidth="5" paintOrder="stroke">{n}</text></g> })}
          {an != null && <circle cx={X(VORHER[an])} cy={Y(NACHHER[an])} r="7" fill="none" stroke="var(--ink)" strokeWidth="2.5" />}
        </>}
      </svg>
      <p className="when">{beschreibe(p)}. Bis 2020 {vz(VORHER[p])} im Jahr gegen den Vergleich (Platz {RANG_VORHER[p]}), danach {vz(NACHHER[p])} (Platz {RANG_NACHHER[p]}).</p>
    </div>
  )
}

type Zeit = 'alles' | 'offen' | 'zu'
/** Verteilung der Zufallsfonds, das Original als Strich. */
export function Affen() {
  const [z, setZ] = useState<Zeit>('alles'), ref = useRef<SVGSVGElement>(null), [w, setW] = useState(0), a = d.affen[z]
  useEffect(() => breite(ref, setW), [])
  const von = Math.min(...Object.values(d.affen).map((x) => x.ab)), nach = Math.max(...Object.values(d.affen).map((x) => x.ab + x.zahl.length * 0.01)), H = 230, B = H - 26, hoch = Math.max(...a.zahl), X = (v: number) => ((v - von) / (nach - von)) * w, bw = (0.01 / (nach - von)) * w
  const strich = (v: number, n: string, f: string, y: number) => { const links = X(v) > w * 0.6; return <g key={n}><line x1={X(v)} x2={X(v)} y1={y} y2={B} stroke={f} strokeWidth="3" /><text x={links ? X(v) - 7 : X(v) + 7} y={y + 11} textAnchor={links ? 'end' : 'start'} fontSize="14" fontWeight="650" fill="var(--ink)" stroke="var(--bg)" strokeWidth="5" paintOrder="stroke">{n} {pct(v)}</text></g> }
  return (
    <div className="affen">
      <Wahl name="Zeitraum" an={z} setzen={setZ} werte={[['alles', 'Alles'], ['offen', 'Bis 2020'], ['zu', 'Ab 2021']]} />
      <svg ref={ref} height={H} role="img" aria-label={`Rendite von 5.000 Zufallsfonds, das Original schlägt ${pct(a.geschlagen, 0)}`}>
        {w > 0 && <>{a.zahl.map((n, i) => <rect key={i} x={X(a.ab + i * 0.01) + 1} width={Math.max(1, bw - 2)} y={B - (n / hoch) * (B - 66)} height={(n / hoch) * (B - 66)} fill="var(--past)" rx="1.5" />)}<line x1="0" x2={w} y1={B} y2={B} stroke="var(--ink)" opacity=".5" />{strich(a.original, 'Original', 'var(--pink)', 4)}{strich(a.spy, 'S&P 500', 'var(--ink)', 26)}
          {[0, 0.1, 0.2, 0.3].filter((t) => t > von && t < nach).map((t) => <text key={t} x={X(t)} y={H - 6} textAnchor="middle" fontSize="13" fill="var(--soft)">{pct(t, 0)}</text>)}</>}
      </svg>
      <p className="satz">Das Original schlägt {pct(a.geschlagen, 0)} der Affen.</p>
      <p className="note">Rendite pro Jahr vor Gebühren. Der mittlere Affe schafft {pct(a.median)}, der beste {pct(a.bester)}, der schlechteste {pct(a.schlechtester)}.</p>
    </div>
  )
}

const PAAR: [keyof typeof d.tricks, string][] = [['bremse', 'Bremse'], ['band', 'Halteband'], ['branche', 'Branchen-Deckel'], ['ruhig', 'Ruhig wiegt mehr'], ['gesamtnote', 'Gemeinsame Note']]
/** Wirkung jedes Tricks im Paarvergleich, bis 2020 und danach. */
export function Paarvergleich() {
  const [w, setW] = useState<'vorsprung' | 'rueckgang'>('vorsprung')
  const alle = PAAR.flatMap(([k]) => [d.tricks[k][`${w}_offen`], d.tricks[k][`${w}_zu`]]), m = Math.max(...alle.flatMap((x) => [Math.abs(x.q10), Math.abs(x.q90)])), at = (x: number) => 50 + (x / m) * 50
  return (
    <div className="paarbild">
      <Wahl name="Maß" an={w} setzen={setW} werte={[['vorsprung', 'Rendite pro Jahr'], ['rueckgang', 'Größter Rückgang']]} />
      <ul>{PAAR.map(([k, n]) => <li key={k}><b>{n}</b>{(['offen', 'zu'] as const).map((z) => { const x = d.tricks[k][`${w}_${z}`]; return <div key={z}><small>{z === 'offen' ? 'bis 2020' : 'ab 2021'}</small><span><i style={{ left: `${at(x.q10)}%`, width: `${at(x.q90) - at(x.q10)}%` }} /><em style={{ left: `${at(x.mittel)}%`, background: x.mittel >= 0 ? 'var(--green)' : 'var(--pink)' }} /></span><strong>{x.mittel > 0 ? '+' : ''}{num(x.mittel * 100, 1)}</strong><small>besser in {pct(x.besser, 0)}</small></div> })}</li>)}</ul>
      <p className="note">Prozentpunkte. Der Punkt ist der Schnitt, der Balken reicht vom schlechtesten bis zum besten Zehntel der Paare. {w === 'vorsprung' ? 'Rechts heißt mehr Rendite.' : 'Rechts heißt, der größte Verlust war kleiner.'}</p>
    </div>
  )
}

/** Dasselbe Rezept, gehandelt am 1. bis 20. Handelstag. */
export function Kalender() {
  const k = d.kalender, [an, setAn] = useState(0), hi = Math.max(...k.map((x) => x.pro_jahr)), lo = Math.min(0, ...k.map((x) => x.pro_jahr))
  return (
    <div className="kalender">
      <div role="group" aria-label="Handelstag im Monat">{k.map((x, i) => <button key={x.tag} aria-pressed={i === an} aria-label={`${x.tag}. Handelstag: ${pct(x.pro_jahr)}`} onClick={() => setAn(i)} onPointerEnter={() => setAn(i)}><i style={{ height: `${((x.pro_jahr - lo) / (hi - lo)) * 100}%` }} /></button>)}</div>
      <p className="when"><span>1. Handelstag</span><span>20.</span></p>
      <p className="satz">Am {k[an].tag}. Handelstag: {vz(k[an].pro_jahr)} im Jahr.</p>
      <p className="note">Gleiche Regeln, gleiche Aktien, nur an einem anderen Tag umgebaut. Zwischen bestem und schlechtestem Tag liegen {num((hi - Math.min(...k.map((x) => x.pro_jahr))) * 100, 1)} Prozentpunkte im Jahr.</p>
    </div>
  )
}
