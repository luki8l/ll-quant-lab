import { useState } from 'react'
import d from '../../data/studien/schlussdruck.json'
import { day, num, pct } from '../../lib/fmt'
import { Balken, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import { GammaTag, Weg } from '../../parts/Gamma'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, h = k.haupt, vz = (x: number, n = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), n)}`, bp = (x: number) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${num(Math.abs(x), 1)}\u00a0bp`
const TAGE = Object.keys(b.tage) as (keyof typeof b.tage)[], NAME: Record<string, string> = { '2020-03-16': 'Corona-Crash', '2025-04-09': 'Zollpause', '2017-10-05': 'Ruhiger Tag', '2024-08-05': 'Yen-Schock', '2025-04-04': 'Zölle', '2025-12-12': 'Letzter Tag' }
const gross = Math.max(...TAGE.flatMap((t) => b.tage[t].gex.map(Math.abs)))
const stand = (x: number[]) => x.reduce((a, r) => [...a, a.at(-1)! * (1 + r)], [100]).slice(1)
const MIN = Array.from({ length: b.negativ.length }, (_, i) => { const m = 899 + i; return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}` })

function Tage() {
  const [t, setT] = useState<(typeof TAGE)[number]>('2025-04-04'), x = b.tage[t]
  return (
    <>
      <div className="chips" role="group" aria-label="Tag">{TAGE.map((z) => <button key={z} aria-pressed={z === t} onClick={() => setT(z)}>{NAME[z] ?? day(z)}</button>)}</div>
      <p className="note"><b>{day(t)}.</b> {x.kippunkt == null ? 'Kein Kipppunkt in der Nähe.' : `Kipppunkt bei ${vz(x.kippunkt)} gegen den Vortag. Darunter schieben die Händler, darüber bremsen sie.`}</p>
      <GammaTag t={x} gross={gross} />
    </>
  )
}

function Bild() {
  return (
    <div className="bild">
      <h3>Wo die Händler schieben müssen</h3>
      <p className="note">Selbst gerechnet aus der echten SPY-Kette vom Vorabend. Balken je Strike: grün die Calls, bei denen die Händler bremsen, pink die Puts, bei denen sie schieben. Die schwarze Linie ist die Summe für jeden möglichen Kurs, an allen Tagen gleich skaliert. Zieh am Regler.</p>
      <Tage />
      <h3>Die letzte halbe Stunde</h3>
      <Weg minuten={MIN} marke={30} label="Mittlerer Weg von SPY, QQQ und IWM in Richtung des Tages, 14:59 bis 15:59 Uhr" linien={[['Gamma negativ', ROSA, b.negativ], ['Gamma positiv', GRAU, b.positiv]]} />
      <p className="note">In Basispunkten (ein Basispunkt ist 0,01 Prozent), gemessen in Richtung des Tages, 15:29 Uhr ist null. Nach der Linie wird gehandelt. Bei negativem Gamma läuft es im Schnitt {bp(b.negativ.at(-1)!)} weiter, bei positivem {bp(b.positiv.at(-1)!)}. Das ist echt, aber winzig.</p>
      <h3>Vor und nach Kosten</h3>
      <Kurve k={{ start: b.kurven.datum[0].slice(0, 7), reihen: { brutto: stand(b.kurven.brutto), netto: stand(b.kurven.netto) } }} linien={[['brutto', 'Vor Kosten', ROSA], ['netto', 'Nach Kosten', GRAU]]} ab={['2020-06', 'Nach dem Paper']} label="Daytrade in der letzten halben Stunde, vor und nach Kosten seit 2016" />
      <h3>Jahr für Jahr nach Kosten</h3>
      <Balken zeig={(x) => vz(x)} reihen={Object.entries(k.jahre).map(([j, x]) => ({ name: j === '2025' ? '2025 (bis 12. Dez.)' : j, wert: x, farbe: x > 0 ? ROSA : GRAU }))} />
      <h3>Wann man einsteigt</h3>
      <Zahlen liste={Object.entries(k.zeiten).map(([z, x]) => [`ab ${z} Uhr`, vz(x.pro_jahr)])} />
      <p className="note">Gewinn pro Jahr nach Kosten. Wer schon um 15 Uhr einsteigt, hat mehr Strecke vor sich, das hilft ein wenig. Gezählt hat nur 15:30 Uhr wie im Paper.</p>
    </div>
  )
}

const TEXTE = ['Der Vorteil ist nach Kosten sicher größer als null', 'Gamma ist der Grund', 'Er lebt noch, nach dem Ende der Daten im Paper']
export const artikel: Artikel = {
  idee: 'Wer Optionen verkauft, sichert sich mit Aktien ab. Haben die Händler mehr Puts verkauft als Calls, heißt das „short Gamma“: Fällt der Markt, müssen sie verkaufen, steigt er, müssen sie kaufen. Gern kurz vor Schluss. Baltussen, Da, Lammers und Martens fanden: Dann läuft der Markt in der letzten halben Stunde in Richtung des Tages weiter. Wir haben das Gamma für SPY, QQQ und IWM aus jeder einzelnen Option selbst gerechnet und den Daytrade nach ihrer Regel getestet, 2016 bis 2025, mit Minutenkursen.',
  titel: 'Baltussen, Da, Lammers, Martens (2021): Hedging demand and market intraday momentum', url: 'https://academicweb.nd.edu/~zda/intramom.pdf',
  gegen: { label: 'FlashAlpha (2026): Artikel eines Datenanbieters zu GEX und der Schwankung am nächsten Tag' },
  antwort: `Nein. Vor Kosten brachte der Handel ${vz(k.brutto.pro_jahr)} pro Jahr, nach 1 Basispunkt je Seite ${vz(h.pro_jahr)}. Seit Juni 2020, also nach den Daten des Papers, waren es ${vz(k.seit_juni_2020.pro_jahr)}. Der Effekt ist aber nicht erfunden: An Tagen mit negativem Gamma brachte ein Handel im Schnitt ${bp(k.negativ.brutto_bp)}, an Tagen mit positivem ${bp(k.positiv_je.brutto_bp)}.`,
  haken: `${bp(k.negativ.brutto_bp)} je Handel sind weniger als die Kosten für Kauf und Verkauf. Im Paper war die Sharpe Ratio für Futures 1,73, aber vor Kosten und vor allem mit Daten vor 2020. Bei IWM sind die Händler fast immer short Gamma (an ${pct(k.etf.iwm.anteil_negativ, 0)} der Tage), dort trennt das Signal gar nichts. Und wer zu spät kommt, verliert mehr: Ab 15:50 Uhr waren es ${vz(k.zeiten['15:50'].pro_jahr)} pro Jahr.`,
  folge: 'Das Gamma-Bild ist ein gutes Werkzeug, um zu verstehen, warum ein Markt an manchen Tagen so ruckelt. Als Handelsregel für Privatanleger trägt es nicht. In die Fonds kommt nichts.', mehr: { label: 'Zum Swing-Test danach', url: '#rueckprall' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 0 ? `${vz(x.wert)} pro Jahr, nötig über 0` : `t-Wert ${num(x.wert)}, nötig ${x.grenze}`),
  hinweise: ['Gamma: offene Kontrakte vom Vorabend, Volatilität aus den Schlusskursen des Vortags, beides ohne Blick in die Zukunft. Annahme wie im Paper: Händler haben Calls gekauft und Puts verkauft. Das stimmt nicht an jedem Tag.', 'Minutenkurse von Hugging Face (syncster-data), gegen Yahoo geprüft: kein Tag fehlt, der Schluss weicht im Median 0,01\u00a0% ab. Optionsketten aus options-dataset-hist, bis 12. Dezember 2025.', `Halbe Kosten: ${vz(k.halbe_kosten.pro_jahr)} pro Jahr, doppelte: ${vz(k.doppelte_kosten.pro_jahr)}. Immer handeln, egal wie das Gamma steht: ${vz(k.immer.pro_jahr)}.`, 'Vom Gegenpaper kennen wir den Artikel von FlashAlpha. Dort geht es um Schwankung, nicht um Gewinn, und der Anbieter verkauft selbst Gamma-Daten.', 'Ein zweiter Agent hat Gamma, Volatilität und Handel mit eigenem Code nachgerechnet und kam auf dasselbe Urteil: −0,91\u00a0% pro Jahr nach Kosten, t-Wert der Gamma-Differenz 1,71. Sein Gamma hat zu 92 bis 97\u00a0% das gleiche Vorzeichen wie das des Datenanbieters. Mit nur 0,5 Basispunkten Kosten je Seite käme bei ihm knapp „Teils“ heraus, mit t 0,5.'], Bild,
}
