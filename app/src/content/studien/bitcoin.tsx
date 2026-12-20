import { useState } from 'react'
import d from '../../data/studien/bitcoin.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Kurve, ROSA, Stufen, Wahl, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild
function Bild() {
  const [w, setW] = useState<'alles' | 'ab2021'>('alles')
  return (
    <div className="bild">
      <h3>Wie viel Bitcoin?</h3>
      <Wahl name="Zeitraum" werte={[['alles', 'Seit 2016'], ['ab2021', 'Seit 2021']]} an={w} setzen={setW} />
      <Stufen key={w} name="Anteil Bitcoin im Depot" farbe={ROSA} stufen={b.regler[w]} start={3} zeig={(r) => pct(r.anteil, r.anteil === 0.075 ? 1 : 0)} kind={(r) => <>
        <Zahlen liste={[['Rendite pro Jahr', pct(r.rendite)], ['größter Verlust', pct(-r.maxdd, 0)], ['Sharpe Ratio', num(r.sharpe)]]} />
        <Balken bis={1} reihen={[{ name: 'Anteil am Geld', wert: r.anteil, farbe: GRAU }, { name: 'Anteil am Risiko', wert: r.risikoanteil, farbe: ROSA }]} zeig={(x) => pct(x, 0)} /></>} />
      <h3>60/40 mit und ohne 3 % Bitcoin</h3>
      <Kurve k={b.kurve} linien={[['mit3', 'Mit 3 % Bitcoin', ROSA], ['basis', '60/40 ohne', GRAU]]} label="60/40 mit und ohne 3 % Bitcoin" ab={['2021-01', 'ab 2021']} />
      <p className="note">Sharpe Ratio heißt: Rendite über dem Geldmarkt, geteilt durch die Schwankung. Mehr ist besser.</p>
    </div>
  )
}
export const artikel: Artikel = {
  idee: 'Ein Paper mit Daten bis 2013 rechnete vor: 3 % Bitcoin machen ein breites Depot pro Risiko doppelt so gut. Dieselbe Tabelle warnt aber: Rechnet man Extremfälle ein, kippt das Ergebnis ins Minus. Wir nehmen genau diese 3 %, mischen sie in 60 % Aktien und 40 % Anleihen und schauen, was seit 2016 daraus wurde.',
  titel: 'Brière, Oosterlinck, Szafarz (2015): Virtual Currency, Tangible Return', url: 'https://scispace.com/pdf/virtual-currency-tangible-return-portfolio-diversification-8evsh1ii8j.pdf',
  gegen: { label: 'Borri, Liu, Tsyvinski, Wu (2026): Coming of Age', url: 'https://arxiv.org/pdf/2510.14435' },
  antwort: `Teils. Seit 2016 stieg die Rendite von ${pct(k.alles.basis.rendite)} auf ${pct(k.alles.mit3.rendite)} pro Jahr, auch pro Risiko war es klar besser. Seit 2021 ist der Vorteil winzig: Sharpe Ratio ${num(k.ab2021.mit3.sharpe)} statt ${num(k.ab2021.basis.sharpe)}. Und der größte Verlust wurde etwas tiefer, als unsere Messlatte erlaubt.`,
  haken: `Das alte Argument bröckelt. Früher hing Bitcoin nur lose am restlichen Depot, jetzt stärker: Die Korrelation stieg von ${num(b.korrelation.vor2021)} auf ${num(b.korrelation.ab2021)}. Null hieße kein Zusammenhang, eins Gleichschritt. Bei so wenigen Jahren kann auch der Anstieg Zufall sein. Und 3 % vom Geld sind mehr als 3 % vom Risiko. Seit 2016 waren es ${pct(b.regler.alles[3].risikoanteil, 0)}.`,
  folge: `Für ein Familienvermögen ist die nützlichste Zahl eine andere: Bitcoin müsste im Schnitt rund ${pct(b.mindest.rendite, 0)} pro Jahr bringen, damit sich schon eine kleine Beimischung lohnt, bei 3 % noch etwas mehr. Gemeint ist das Mittel der Monate mal zwölf. Seit 2021 waren das ${pct(b.mindest.bitcoin_mittel_ab2021, 0)}, mit Zinseszins aber nur ${pct(k.ab2021.bitcoin.rendite, 0)}. In Core kommt Bitcoin vorerst nicht.`,
  kriterien: d.kriterien, zeigt: (x) => (Math.abs(x.wert) < 0.3 ? `${pct(x.wert)}, Grenze ${pct(x.grenze!)}` : `${num(x.wert)} gegen ${num(x.grenze!)}`), hinweise: d.hinweise, Bild,
}
