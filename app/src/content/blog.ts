import type { ReactNode } from 'react'
import urteile from '../data/urteile.json'
import { PAPERS, type Verdict, verdictOf } from './papers'

/** Das Inhaltsverzeichnis des Blogs. Neueste zuerst. Texte der zweiten Runde liegen je Frage in content/studien/<id>.tsx und werden erst beim Öffnen geladen. */
export type Art = 'Depot' | 'Aktien' | 'Krypto' | 'Handwerk'
export interface Eintrag { id: string; frage: string; wer: string; art: Art; datum: string }
export interface Kriterium { text: string; wert: number; grenze: number | null; erfuellt: boolean }
export interface Artikel {
  idee: string; titel: string; url: string; gegen?: { label: string; url?: string }; antwort: string; haken: string; folge: string; mehr?: { label: string; url: string }
  kriterien?: Kriterium[]; zeigt?: (k: Kriterium) => string; hinweise?: string[]; Bild: () => ReactNode
}

const ALT: Record<string, [string, Art]> = { endversion: ['Renaissance, Jim Simons', 'Handwerk'], umbau: ['Bridgewater (2012)', 'Depot'], faber: ['Faber (2007)', 'Depot'], tsmom: ['Moskowitz, Ooi, Pedersen (2012)', 'Depot'], volmanaged: ['Moreira, Muir (2017)', 'Depot'], hrp: ['López de Prado (2016)', 'Handwerk'] }
const NEU: Eintrag[] = []

export const EINTRAEGE: Eintrag[] = [...NEU.filter((e) => e.id in urteile), ...PAPERS.map((p) => ({ id: p.id, frage: p.frage, wer: ALT[p.id][0], art: ALT[p.id][1], datum: '2026-12-19' }))]
export const urteilVon = (id: string): Verdict => (urteile as Record<string, Verdict>)[id] ?? verdictOf(id as never)

const MODULE = import.meta.glob<{ artikel: Artikel }>('./studien/*.tsx')
export const laden = (id: string) => MODULE[`./studien/${id}.tsx`]?.().then((m) => m.artikel)
