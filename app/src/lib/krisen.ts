import d from '../data/studien/krisen.json'
import { exam, type FundId, type Live, pick } from './data'

/** Rechenkern des Krisen-Simulators, derselbe wie verlauf() in lab/studien/krisen.py. */
export const ANLAGEN = ['aktien', 'staat', 'gold', 'rohstoffe', 'cash'] as const
export type Anlage = (typeof ANLAGEN)[number]
export type Krise = keyof typeof d.krisen
export const KRISEN = Object.keys(d.krisen).sort() as Krise[]
export const DAUER = 120
export const tagestief = d.tagestief, ende = d.ende

const nr = (ym: string) => Number(ym.slice(0, 4)) * 12 + Number(ym.slice(5, 7)) - 1, NULL = nr(d.start), N = d.renditen.aktien.length
/** Monat nach t Monaten als JJJJ-MM. */
export const monat = (k: Krise, t: number) => { const m = nr(d.krisen[k]) + t; return `${Math.floor(m / 12)}-${String((m % 12) + 1).padStart(2, '0')}` }
export const laenge = (k: Krise) => Math.min(DAUER, NULL + N - 1 - nr(d.krisen[k]))

/** 100 am Ende des Startmonats, jeden Monat zurück auf den Mix. Nach dem Ausstieg liegt alles in Cash. */
export function verlauf(k: Krise, mix: number[], real: boolean, ausstieg = Infinity): number[] {
  const s = nr(d.krisen[k]) - NULL + 1, summe = mix.reduce((a, b) => a + b, 0) || 1, v = [100]
  for (let t = 0; t < laenge(k); t++) {
    const r = t >= ausstieg ? d.renditen.cash[s + t] : ANLAGEN.reduce((a, x, i) => a + (mix[i] / summe) * d.renditen[x][s + t], 0)
    v.push(v[t] * (1 + r) / (real ? 1 + d.renditen.preise[s + t] : 1))
  }
  return v
}

/** Kurve eines Fonds auf derselben Uhr: ab 2007 aus dem Rücktest, bei 2000 aus der Prüfung auf ungesehenen Daten. null, wo es keine gibt. */
export function fonds(k: Krise, id: FundId, live: Live, real: boolean): (number | null)[] | null {
  const von = nr(d.krisen[k]), f = pick(live, id), n = laenge(k), s = von - NULL + 1
  let wert: (m: number) => number | null | undefined
  if (von >= nr(live.wochen[0])) {
    const letzte = new Map<number, number | null>()
    live.wochen.forEach((w, i) => letzte.set(nr(w), f.nav[i]))
    wert = (m) => letzte.get(m)
  } else {
    const e = (exam as unknown as Record<string, { kurve?: Record<string, number[]>; start?: string }>)[id], c = e.kurve?.[f.version]
    if (!c || von < nr(e.start!)) return null
    wert = (m) => c[m - nr(e.start!)]
  }
  const basis = wert(von)
  if (basis == null) return null
  let preise = 1
  return Array.from({ length: n + 1 }, (_, t) => { if (real && t) preise *= 1 + d.renditen.preise[s + t - 1]; const w = wert(von + t); return w == null ? null : (100 * w) / basis / preise })
}

/** Tiefster Stand, dessen Monat und der erste Monat danach, an dem wieder 100 erreicht sind. */
export function bilanz(v: number[]) {
  let t = 0
  v.forEach((x, i) => { if (x < v[t]) t = i })
  const z = t ? v.findIndex((x, i) => i > t && x >= 100) : 0
  return { tief: v[t], wann: t, zurueck: z < 0 ? null : z, schluss: v[v.length - 1] }
}

/** Was jede Anlage bis zum Tief der Aktien (in Dollar, ohne Inflation) gebracht hat. */
export function helfer(k: Krise, real: boolean) {
  const t = bilanz(verlauf(k, [1, 0, 0, 0, 0], false)).wann
  return { monat: t, werte: ANLAGEN.map((_, i) => verlauf(k, ANLAGEN.map((_, j) => (i === j ? 1 : 0)), real)[t] / 100 - 1) }
}
