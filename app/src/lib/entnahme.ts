import d from '../data/studien/krisen.json'

/** Rechenkern des Entnahme-Rechners, derselbe wie in lab/entnahme.py. Regeln in REGELN.md. */
export const ANLAGEN = ['aktien', 'staat', 'gold', 'rohstoffe', 'cash'] as const
export type Regel = 'betrag' | 'anteil'
export interface Wahl { mix: number[]; satz: number; jahre: number; kosten: number; regel: Regel }
export interface Lauf { weg: number | null; ende: number; tief: number }

const R = d.renditen, P = R.preise, N = R.aktien.length
const [J0, M0] = d.start.split('-').map(Number)
/** Startmonat i als JJJJ-MM. */
export const monat = (i: number) => { const t = M0 - 1 + i; return `${J0 + Math.floor(t / 12)}-${String((t % 12) + 1).padStart(2, '0')}` }
export const ende = d.ende

export function mischen(mix: number[]): Float64Array {
  const s = mix.reduce((a, b) => a + b, 0) || 1, m = new Float64Array(N)
  for (let i = 0; i < N; i++) { let r = 0; for (let j = 0; j < ANLAGEN.length; j++) r += (mix[j] / s) * R[ANLAGEN[j]][i]; m[i] = r }
  return m
}

/** Ein Start im Monat i0, 100 am Start. Mit pfad: Vermögen in Kaufkraft am Anfang jedes Monats und Einkommen im Verhältnis zum ersten Monat. */
export function lauf(m: Float64Array, i0: number, n: number, satz: number, kosten: number, regel: Regel, pfad?: { wert: number[]; einkommen: number[] }): Lauf {
  let w = 100, preis = 1, tief = 1
  const a0 = (100 * satz) / 12
  for (let t = 0; t < n; t++) {
    const a = regel === 'betrag' ? a0 * preis : (w * satz) / 12
    pfad?.wert.push(w / preis)
    if (regel === 'betrag' && w < a - 1e-9) return { weg: t, ende: 0, tief }
    pfad?.einkommen.push(a0 > 0 ? a / preis / a0 : 0)
    if (regel === 'anteil' && a0 > 0) tief = Math.min(tief, a / preis / a0)
    w = (w - a) * (1 + m[i0 + t]) * (1 - kosten / 12)
    preis *= 1 + P[i0 + t]
  }
  pfad?.wert.push(w / preis)
  return { weg: null, ende: w / preis, tief }
}

export const startzahl = (jahre: number) => N - jahre * 12 + 1

/** Anteil der Starts, bei denen der feste Betrag reicht. */
function reicht(m: Float64Array, n: number, k: number, kosten: number) {
  const s = N - n + 1
  let ok = 0
  for (let i = 0; i < s; i++) if (lauf(m, i, n, k / 1000, kosten, 'betrag').weg === null) ok++
  return ok / s
}

/** Größter Satz in Zehntelprozent, bei dem der feste Betrag in mindestens diesem Anteil der Starts reicht. */
function hoechster(m: Float64Array, n: number, kosten: number, quote: number) {
  let lo = 0, hi = 200
  while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (reicht(m, n, mid, kosten) >= quote) lo = mid; else hi = mid - 1 }
  return lo / 1000
}

export function auswerten(w: Wahl) {
  const m = mischen(w.mix), n = w.jahre * 12, s = N - n + 1
  const laeufe: Lauf[] = [], betrag: Lauf[] = []
  for (let i = 0; i < s; i++) {
    const x = lauf(m, i, n, w.satz, w.kosten, w.regel)
    laeufe.push(x)
    betrag.push(w.regel === 'betrag' ? x : lauf(m, i, n, w.satz, w.kosten, 'betrag'))
  }
  let schlimmster = 0
  const rang = (i: number) => [betrag[i].weg ?? n + 1, betrag[i].ende]
  for (let i = 1; i < s; i++) { const [a, b] = rang(i), [c, e] = rang(schlimmster); if (a < c || (a === c && b < e)) schlimmster = i }
  const enden = laeufe.map((x) => x.ende).sort((a, b) => a - b)
  return {
    m, n, laeufe, betrag,
    starts: s,
    reicht: betrag.filter((x) => x.weg === null).length / s,
    erhalten: laeufe.filter((x) => x.ende >= 100).length / s,
    sicher: hoechster(m, n, w.kosten, 1),
    sicher90: hoechster(m, n, w.kosten, 0.9),
    schlimmster,
    schlimmster_weg: betrag[schlimmster].weg,
    mitte_ende: enden[Math.floor(s / 2)],
    tief: Math.min(...laeufe.map((x) => x.tief)),
  }
}
