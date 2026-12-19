import type { Fund } from './data'

/** Gemeinsame Wochenrenditen mehrerer Fonds ab dem ersten gemeinsamen Kurs. */
export function commonReturns(funds: Fund[]) {
  const n = funds[0].nav.length
  let s = 0
  while (s < n && funds.some((f) => f.nav[s] == null)) s++
  return { start: s, rows: Array.from({ length: n - s - 1 }, (_, i) => funds.map((f) => f.nav[s + i + 1]! / f.nav[s + i]! - 1)) }
}

export const mix = (rows: number[][], w: number[]) => rows.map((r) => r.reduce((a, x, i) => a + x * w[i], 0))

export function summary(r: number[]) {
  const m = r.reduce((a, b) => a + b, 0) / r.length
  const sd = Math.sqrt(r.reduce((a, b) => a + (b - m) ** 2, 0) / (r.length - 1))
  let v = 1, peak = 1, dd = 0
  for (const x of r) { v *= 1 + x; peak = Math.max(peak, v); dd = Math.min(dd, v / peak - 1) }
  return { rendite: v ** (52.1775 / r.length) - 1, vola: sd * Math.sqrt(52.1775), maxdd: dd, mean: m }
}

function rng(seed: number) {
  let a = seed >>> 0
  return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296 }
}

/** Block-Bootstrap: Blöcke von im Schnitt 8 Wochen aus der Historie, neu zusammengewürfelt. Punkte je Quartal. */
export function futures(r: number[], years: number, paths: number, haircut: number, seed: number) {
  const rand = rng(seed), m = r.reduce((a, b) => a + b, 0) / r.length, x = r.map((v) => v - haircut * Math.max(0, m))
  const weeks = years * 52, step = 13, lines: Float32Array[] = [], maxdd: number[] = []
  for (let p = 0; p < paths; p++) {
    const line = new Float32Array(weeks / step + 1)
    line[0] = 100
    let v = 100, peak = 100, dd = 0, i = 0
    for (let t = 1; t <= weeks; t++) {
      i = t === 1 || rand() < 1 / 8 ? Math.floor(rand() * x.length) : (i + 1) % x.length
      v *= 1 + x[i]; peak = Math.max(peak, v); dd = Math.min(dd, v / peak - 1)
      if (t % step === 0) line[t / step] = v
    }
    lines.push(line); maxdd.push(dd)
  }
  const q = (a: number[], p: number) => [...a].sort((c, d) => c - d)[Math.min(a.length - 1, Math.floor(p * a.length))]
  const at = (k: number, p: number) => q(lines.map((l) => l[k]), p)
  const ks = Array.from({ length: weeks / step + 1 }, (_, k) => k)
  return { lines, maxdd, median: ks.map((k) => at(k, 0.5)), low: ks.map((k) => at(k, 0.05)), high: ks.map((k) => at(k, 0.95)), ddMedian: q(maxdd, 0.5), share: (limit: number) => maxdd.filter((d) => d <= -limit).length / paths }
}

export interface Dcf { preis: number; fcf: number; zins: number; ewig: number; jahre: number }
/** Wert je Aktie: Free Cashflow wächst `jahre` lang mit g, danach ewig mit `ewig`. */
export function value(d: Dcf, g: number) {
  let cf = d.fcf, v = 0
  for (let t = 1; t <= d.jahre; t++) { cf *= 1 + g; v += cf / (1 + d.zins) ** t }
  return v + (cf * (1 + d.ewig)) / (d.zins - d.ewig) / (1 + d.zins) ** d.jahre
}
/** Das Wachstum, bei dem der Wert genau dem Preis entspricht. */
export function impliedGrowth(d: Dcf) {
  if (!(d.fcf > 0) || !(d.preis > 0) || d.zins <= d.ewig) return null
  let lo = -0.9, hi = 2
  if (value(d, lo) > d.preis || value(d, hi) < d.preis) return null
  for (let i = 0; i < 80; i++) { const m = (lo + hi) / 2; if (value(d, m) < d.preis) lo = m; else hi = m }
  return (lo + hi) / 2
}
