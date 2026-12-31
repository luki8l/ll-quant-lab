import { lazy, Suspense, useEffect, useState } from 'react'
import { EINTRAEGE } from './content/blog'
import { type Live, loadLive } from './lib/data'
import { day } from './lib/fmt'
import { Aktien } from './pages/Aktien'
import { Fonds } from './pages/Fonds'
import { Mischen } from './pages/Mischen'
import { Papers } from './pages/Papers'
import { Projekt } from './pages/Projekt'

const Bauen = lazy(() => import('./pages/Bauen').then((m) => ({ default: m.Bauen })))
const Krisen = lazy(() => import('./pages/Krisen').then((m) => ({ default: m.Krisen })))
const MemoCost = lazy(() => import('./content/memos/cost').then((m) => ({ default: m.MemoCost })))
const Fallstudie = lazy(() => import('./pages/Fallstudie').then((m) => ({ default: m.Fallstudie })))
const Loesung = lazy(() => import('./pages/Loesung').then((m) => ({ default: m.Loesung })))
const Papier = lazy(() => import('./pages/Papier').then((m) => ({ default: m.Papier })))
const Entnahme = lazy(() => import('./pages/Entnahme').then((m) => ({ default: m.Entnahme })))

const TABS = [['fonds', 'Fonds', 'M9 3v6L4 19q-1 2 1 2h14q2 0 1-2L15 9V3M7 3h10M6.5 15h11'], ['mischen', 'Mischen', 'M5 3v15q0 3 3 3h8q3 0 3-3V3M3.5 3h17M5 11h14M5 16h14'], ['bauen', 'Bauen', 'M4 21v-6h8v6M12 21v-6h8v6M8 15V9h8v6M3 21h18M10.5 9V4h3v5'], ['krisen', 'Krisen', 'M3 5l5 5 3-3 8 9M19 10v6h-6M3 21h18'], ['papers', 'Papers', 'M6 3h9l4 4v14H6zM9 11h7M9 15h5'], ['aktien', 'Aktien', 'M8 3v16q0 2 2 2h4q2 0 2-2V3M6 3h12M16 8h-3M16 12h-4M16 16h-3']] as const
type Tab = (typeof TABS)[number][0]
const read = (): [Tab, string | null] => {
  const h = location.hash.slice(1)
  if (EINTRAEGE.some((p) => p.id === h) || h === 'warteschlange' || h === 'papierdepot') return ['papers', h]
  if (h === 'zonen' || h === 'kaufzonen' || h === 'memo-cost') return ['aktien', h]
  if (h === 'entnahme') return ['krisen', h]
  if (h === 'projekt') return ['fonds', h]
  if (h === 'fallstudie' || h === 'loesung') return ['mischen', h]
  return [TABS.some((t) => t[0] === h) ? (h as Tab) : 'fonds', null]
}

export function App() {
  const [[tab, target], setRoute] = useState(read), [live, setLive] = useState<Live | null>(null), [err, setErr] = useState(false)
  useEffect(() => { const f = () => setRoute(read()); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f) }, [])
  useEffect(() => { loadLive().then(setLive, () => setErr(true)) }, [])
  useEffect(() => { if (target === 'warteschlange' || target === 'zonen' || target === 'kaufzonen') document.getElementById(target)?.scrollIntoView(); else scrollTo(0, 0) }, [tab, target])
  const projekt = target === 'projekt', fall = target === 'fallstudie', loesung = target === 'loesung', entnahme = tab === 'krisen' && target === 'entnahme', needs = (tab === 'fonds' && !projekt) || (tab === 'mischen' && !fall && !loesung) || (tab === 'krisen' && !entnahme)
  return (
    <>
      <header><div className="kopfzeile"><a className="brand" href="#fonds">LL Quant Lab</a><a className="ueber" href="#projekt" aria-current={projekt ? 'page' : undefined}>Über das Projekt</a></div><nav aria-label="Bereiche">{TABS.map(([id, n, p]) => <a key={id} href={`#${id}`} aria-current={tab === id && !projekt ? 'page' : undefined}><svg viewBox="0 0 24 24" aria-hidden="true"><path d={p} /></svg>{n}</a>)}</nav></header>
      <main>
        {needs && !live && <section className="pad"><h1>{err ? 'Die Fondsdaten fehlen gerade' : 'Das Labor wird aufgebaut'}</h1><p className="lead">{err ? 'Bitte lade die Seite neu.' : 'Einen Moment, die Fondsdaten werden geladen.'}</p></section>}
        {projekt && <Projekt />}
        {live && tab === 'fonds' && !projekt && <Fonds live={live} />}
        {fall && <Suspense fallback={<section className="pad"><h1>Familie Berger</h1></section>}><Fallstudie /></Suspense>}
        {loesung && <Suspense fallback={<section className="pad"><h1>Die Lösung für Familie Berger</h1></section>}><Loesung /></Suspense>}
        {live && tab === 'mischen' && !fall && !loesung && <Mischen live={live} />}
        {tab === 'bauen' && <Suspense fallback={<section className="pad"><h1>Bau deinen Mini-Hedgefonds</h1></section>}><Bauen /></Suspense>}
        {entnahme && <Suspense fallback={<section className="pad"><h1>Wie viel darf die Familie entnehmen?</h1></section>}><Entnahme /></Suspense>}
        {live && tab === 'krisen' && !entnahme && <Suspense fallback={<section className="pad"><h1>Dein Geld in der Krise</h1></section>}><Krisen live={live} /></Suspense>}
        {tab === 'papers' && (target === 'papierdepot' ? <Suspense fallback={<section className="pad"><h1>Hält die Edge auch morgen?</h1></section>}><Papier /></Suspense> : <Papers ziel={target} />)}
        {tab === 'aktien' && (target === 'memo-cost' ? <Suspense fallback={<section className="pad"><h1>Costco</h1></section>}><MemoCost /></Suspense> : <Aktien />)}
      </main>
      <footer className="pad"><p>{entnahme || fall || loesung ? 'Alles simuliert mit US-Monatsdaten seit 1926, in US-Dollar, vor Steuern. Keine Anlageberatung.' : <>{tab === 'krisen' && 'Dein Mix ist ohne Kosten gerechnet, für unsere Fonds gilt: '}Alles simuliert, in US-Dollar, nach Handelskosten und vor Steuern. Kurse von Yahoo Finance{live ? `, Stand ${day(live.stand)}` : ''}. Keine Anlageberatung.</>}</p></footer>
    </>
  )
}
