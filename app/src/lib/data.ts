import papersJson from '../data/papers.json'
import examJson from '../data/pruefung.json'
import variantsJson from '../data/varianten.json'

export type FundId = 'preserve' | 'core' | 'equity' | 'digital'
export type Version = '1.0' | '2.1' | '3.0'
export interface Stats { von: string; bis: string; rendite: number; vola: number; sharpe: number; maxdd: number; tief: string }
export interface Fund {
  version: Version; maxVola: number; maxDd: number; anlagen: string[]
  nav: (number | null)[]; dd: (number | null)[]; vergleichNav: (number | null)[]; vergleichDd: (number | null)[]; gleichNav: (number | null)[]
  gewichte: [number, number[]][]; zahlen: Stats; vergleich: Stats; gleichesRisiko: Stats; umschlag: number; quellen: { name: string; beitrag: number }[]
  live: { eintraege: number; seit: string | null; signal: string | null; gewichte: number[] | null; tage: string[]; nav: number[] }
}
export interface Live { stand: string; wochen: string[]; haupt: Record<FundId, Version>; fonds: Record<FundId, Partial<Record<Version, Fund>>> }

export const papers = papersJson
export const variants = variantsJson
export const exam = examJson
export const FUND_IDS: FundId[] = ['preserve', 'core', 'equity', 'digital']

/** Die gewünschte Version, sonst die Endversion. */
export const pick = (live: Live, id: FundId, v?: Version): Fund => ((v && live.fonds[id][v]) || live.fonds[id][live.haupt[id]])!

export const loadLive = async (): Promise<Live> => {
  const r = await fetch('live.json')
  if (!r.ok) throw new Error(`live.json: ${r.status}`)
  return r.json()
}

/** Gewichte, die in einer Woche gelten (letzte Entscheidung davor). */
export const weightsAt = (f: Fund, week: number): number[] | null => {
  let hit: number[] | null = null
  for (const [w, g] of f.gewichte) { if (w > week) break; hit = g }
  return hit
}

/** Füllstand: 1 = Höchststand, 0 = Drawdown-Grenze erreicht. */
export const level = (dd: number | null | undefined, maxDd: number) => (dd == null ? null : Math.max(0, Math.min(1, 1 + dd / maxDd)))

export const store = {
  get<T>(k: string, d: T): T { try { const v = localStorage.getItem('llq:' + k); return v ? (JSON.parse(v) as T) : d } catch { return d } },
  set(k: string, v: unknown) { try { localStorage.setItem('llq:' + k, JSON.stringify(v)) } catch { /* Speicher gesperrt: App läuft auch ohne */ } },
}
