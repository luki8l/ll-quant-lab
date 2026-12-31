import alle from '../data/studien/minifonds_alle.json'

/** Alle 880 Fonds aus Nr. 53. Monatsrenditen stehen als 16-Bit-Zahlen in Basispunkten im JSON, gerechnet in lab/studien/minifonds.py. */
export const SORTEN = ['Momentum', 'Value', 'Quality'] as const
export const PLAETZE = [2, 5, 10, 20, 40] as const
export interface Bau { mischung: number[]; plaetze: number; note: boolean; tricks: boolean[] }
export const ORIGINAL: Bau = { mischung: [0, 1, 2], plaetze: 2, note: false, tricks: [false, false, false, false] }

const lesen = (t: string) => { const b = atob(t), x = new DataView(new ArrayBuffer(b.length)); for (let i = 0; i < b.length; i++) x.setUint8(i, b.charCodeAt(i)); return Float64Array.from({ length: b.length / 2 }, (_, i) => x.getInt16(i * 2, true) / 1e4) }
export const MONATE = alle.monate, M = MONATE.length, OFFEN = alle.offen, N = alle.fonds.length
const NETTO = lesen(alle.netto)
export const VERGLEICH = lesen(alle.vergleich), SPY = lesen(alle.spy), CASH = lesen(alle.cash)
export const reihe = (i: number) => NETTO.subarray(i * M, (i + 1) * M)

const schluessel = (m: number[], n: number, g: number, t: number[]) => `${m.join('')}|${n}|${g}|${t.join('')}`
const NR = new Map(alle.fonds.map((f, i) => { const [m, n, g, t] = f as [number[], number, number, number[]]; return [schluessel(m, n, g, t), i] }))
export const nummer = (b: Bau) => NR.get(schluessel([...b.mischung].sort(), b.plaetze, b.note && b.mischung.length > 1 ? 1 : 0, b.tricks.map(Number)))!
export const bau = (i: number): Bau => { const [m, n, g, t] = alle.fonds[i] as [number[], number, number, number[]]; return { mischung: m, plaetze: n, note: !!g, tricks: t.map(Boolean) } }

/** Mittlerer Vorsprung vor dem Vergleich, aufs Jahr gerechnet. */
const vorsprung = (i: number, a: number, b: number) => { const r = reihe(i); let s = 0; for (let j = a; j < b; j++) s += r[j] - VERGLEICH[j]; return (s / (b - a)) * 12 }
const spalte = (a: number, b: number) => Array.from({ length: N }, (_, i) => vorsprung(i, a, b))
export const VORHER = spalte(0, OFFEN), NACHHER = spalte(OFFEN, M)
const raenge = (x: number[]) => { const r = new Array<number>(N); x.map((v, i) => [v, i]).sort((p, q) => q[0] - p[0]).forEach(([, i], k) => { r[i] = k + 1 }); return r }
export const RANG_VORHER = raenge(VORHER), RANG_NACHHER = raenge(NACHHER)

export const proJahr = (r: ArrayLike<number>, a: number, b: number) => { let k = 1; for (let j = a; j < b; j++) k *= 1 + r[j]; return k ** (12 / (b - a)) - 1 }
/** Aus 100 Dollar, ein Wert mehr als Monate. */
export const kurve = (r: ArrayLike<number>) => { const k = [100]; for (let j = 0; j < M; j++) k.push(k[j] * (1 + r[j])); return k }
export const rueckgang = (r: ArrayLike<number>, a: number, b: number) => { let k = 1, h = 1, t = 0; for (let j = a; j < b; j++) { k *= 1 + r[j]; h = Math.max(h, k); t = Math.min(t, k / h - 1) } return t }

/** Von den besten k vorher: wie viele waren nachher wieder unter den besten k, und wie viele wären es bei reinem Zufall. */
export const wieder = (k: number) => ({ n: RANG_VORHER.filter((r, i) => r <= k && RANG_NACHHER[i] <= k).length, zufall: (k * k) / N })

// --- Das Original Monat für Monat, für das Kontobuch ---
/** Kürzel, Wert der Rangliste, Rendite im Monat danach, 1 wenn die Aktie im Monat verschwand, Name der Kursreihe (bleibt bei Umbenennungen gleich). */
export type Zeile = [string, number, number, number, string]
export interface Posten { aktie: string; name: string; von: boolean[]; summe: number; ziel: number; davor: number; rendite: number; weg: boolean }
export interface Monat { monat: string; listen: Zeile[][]; posten: Posten[]; start: number; cash: number; gehandelt: number; kosten: number; zins: number; ende: number }
const NAMEN = alle.namen as unknown as Record<string, [string, string][]>
export const firma = (k: string, monat: string) => { const n = NAMEN[k]; return n ? (n.filter(([ab]) => ab.slice(0, 7) <= monat).at(-1) ?? n[0])[1] : k }
const ANTEIL = 0.15, DECKEL = 0.3, KOSTEN = 0.001

export const KONTO: Monat[] = (() => {
  const aus: Monat[] = []
  let stand = 100000, alt = new Map<string, [number, string]>()
  alle.raenge.forEach((roh, j) => {
    const listen = roh as unknown as Zeile[][], monat = MONATE[j], p = new Map<string, Posten>()
    listen.forEach((l, s) => l.slice(0, 2).forEach(([a, , r, weg, id]) => { const x = p.get(id) ?? { aktie: a, name: firma(a, monat), von: [false, false, false], summe: 0, ziel: 0, davor: 0, rendite: r, weg: !!weg }; x.von[s] = true; x.summe += ANTEIL; x.ziel = Math.min(DECKEL, x.summe); p.set(id, x) }))
    for (const [id, [w, a]] of alt) { const x = p.get(id); if (x) x.davor = w; else p.set(id, { aktie: a, name: firma(a, monat), von: [false, false, false], summe: 0, ziel: 0, davor: w, rendite: 0, weg: false }) }
    const posten = [...p.values()].sort((a, b) => b.ziel - a.ziel || b.summe - a.summe || b.davor - a.davor), gehandelt = posten.reduce((s, x) => s + Math.abs(x.ziel - x.davor), 0), cash = 1 - posten.reduce((s, x) => s + x.ziel, 0)
    const kosten = KOSTEN * gehandelt * stand, brutto = posten.reduce((s, x) => s + x.ziel * x.rendite, 0) + cash * CASH[j], ende = (stand - kosten) * (1 + brutto)
    aus.push({ monat, listen, posten, start: stand, cash, gehandelt: gehandelt * stand, kosten, zins: cash * CASH[j] * (stand - kosten), ende })
    alt = new Map([...p].filter(([, x]) => x.ziel > 0 && !x.weg).map(([id, x]) => [id, [(x.ziel * (1 + x.rendite)) / (1 + brutto), x.aktie]]))  // Geld aus verschwundenen Aktien liegt danach in Cash
    stand = ende
  })
  return aus
})()
