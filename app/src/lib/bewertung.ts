/** Derselbe Rechenkern wie in lab/aktien.py, damit die Regler im Browser live rechnen. Regeln: REGELN.md, Aktien-Duelle. */
import json from '../data/aktien.json'

export type Urteil = 'guenstig' | 'fair' | 'ambitioniert' | 'hoffnung'
export type Fall = Record<'vorsichtig' | 'mitte' | 'gut', number>
export interface Aktie {
  ticker: string; name: string; boersenwert: number; umsatz: number; bilanz: string; fcf: number
  fcf_teile: { betrieb: number; investiert: number; aktienloehne: number }; fcf_margen: (number | null)[]
  wachstum3: number; wachstum_quartal: number; ebit: number; ebitda: number; cash: number; schulden: number; eigenkapital: number; aktien_wachstum: number; ebit_marge_vor3: number
  zins: number; reif: number; reif_quelle: 'eigene' | 'gross' | 'annahme'; start: number; eingepreist: number | null; geschafft: number | null; szenarien: Fall; urteil: Urteil
  gegenprobe: { marge: number; eingepreist: number | null; urteil: Urteil }; qualitaet: Record<'verdient' | 'rendite' | 'marge' | 'schulden' | 'aktien', boolean>; punkte: number
  these?: { boersenwert: number; umsatz: number; urteil: Urteil; ziel12: number[] }
}
export interface Duell { id: string; name: string; gross: Aktie; klein: Aktie }
export const aktien = json as unknown as { stand: string; these: string | null; grundrate: { kanten: number[]; groessen: number[]; anteile: number[][]; preise: number; inflation: number }; duelle: Duell[] }

export const EWIG = 0.025, JAHRE = 10, UMBAU = 5
const zufluss = (a: Aktie, reif: number, w: number[]) => {
  let r = a.umsatz
  const m = a.fcf / a.umsatz
  return w.map((g, i) => { r *= 1 + g; const k = Math.min(1, (i + 1) / UMBAU); return a.fcf > 0 ? r * (m + (reif - m) * k) : a.fcf * (1 - k) + r * reif * k })
}
const barwert = (cf: number[], z: number) => cf.reduce((s, c, i) => s + c / (1 + z) ** (i + 1), 0) + (cf[cf.length - 1] * (1 + EWIG)) / (z - EWIG) / (1 + z) ** cf.length

export function eingepreist(a: Aktie, reif: number, z: number) {
  const ziel = a.boersenwert - a.cash + a.schulden, wert = (g: number) => barwert(zufluss(a, reif, Array(JAHRE).fill(g)), z)
  let lo = -0.5, hi = 3
  if (!(wert(lo) < ziel && ziel < wert(hi))) return null
  for (let i = 0; i < 80; i++) { const m = (lo + hi) / 2; if (wert(m) < ziel) lo = m; else hi = m }
  return (lo + hi) / 2
}

export function szenarien(a: Aktie, reif: number, z: number): Fall {
  const f = (start: number, m: number) => Math.max(0, barwert(zufluss(a, m, Array.from({ length: JAHRE }, (_, t) => start + ((EWIG - start) * t) / (JAHRE - 1))), z) + a.cash - a.schulden)
  return { vorsichtig: f(a.start / 2, 0.75 * reif), mitte: f(a.start, reif), gut: f(Math.min(0.6, 1.5 * a.start), Math.min(0.4, 1.25 * reif)) }
}

export const urteil = (preis: number, s: Fall): Urteil => (preis < s.vorsichtig ? 'guenstig' : preis <= s.mitte ? 'fair' : preis <= s.gut ? 'ambitioniert' : 'hoffnung')

/** Anteil ähnlich großer Firmen mit mindestens diesem Wachstum über zehn Jahre. `offen`: Die Quelle zählt ab 45 % nicht mehr genauer, der Anteil ist dann eine Obergrenze. */
export function geschafft(umsatz: number, g: number) {
  const { kanten, groessen, anteile, preise, inflation } = aktien.grundrate
  const u = umsatz / 1e6 / preise, zeile = anteile[groessen.filter((x) => x <= u).length], real = ((1 + g) / (1 + inflation) - 1) * 100
  if (real <= 0) return { anteil: zeile.reduce((a, b) => a + b, 0) / 100, offen: false }
  const k = Math.min(kanten.filter((x) => x <= real).length - 1, kanten.length - 1), offen = k === kanten.length - 1
  return { anteil: (zeile.slice(k + 1).reduce((a, b) => a + b, 0) + (offen ? zeile[k] : zeile[k] * (1 - (real - kanten[k]) / 5))) / 100, offen }
}
