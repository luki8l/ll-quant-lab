import { useState } from 'react'
import d from '../../data/studien/technik.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, Glaeser, GRAU, ROSA, Wahl } from '../../parts/Bilder'
import type { Artikel } from '../blog'

type W = 'elliott' | 'halt' | 'blase'
const b = d.bild, v = b.verfahren, e = b.eichtest, k = d.kennzahlen, NAME: Record<W, string> = { elliott: 'Elliott', halt: 'Haltezonen', blase: 'Blasen-Formel' }
const punkte = (x: number, s = 1) => `${x >= 0.0005 ? '+' : ''}${num(100 * x, s)}`, daneben = Math.max(...Object.values(e.erreichen).map((g) => Math.abs(g.erwartet - g.echt)))
const proVersuch = 2 * v.halt.vorsprung * k.d_median, oben = b.blase.seiten.oben, unten = b.blase.seiten.unten
const WELLEN: [keyof typeof b.ansicht.wellen, string][] = [['W2', 'Ende von Welle 2'], ['W3', 'Ziel von Welle 3'], ['W4', 'Ende von Welle 4'], ['W5', 'Ziel von Welle 5'], ['N5', 'Rücklauf nach Welle 5']]

/** Vorsprung mit 95-%-Spanne um die Nulllinie, in Punkten. */
function Spannen({ reihen, weite }: { reihen: { name: string; vorsprung: number; von: number; bis: number; farbe: string }[]; weite: number }) {
  const at = (x: number) => 50 + (50 * Math.max(-weite, Math.min(weite, x))) / weite
  return (
    <ul className="balken">{reihen.map((r) => (
      <li key={r.name}><span>{r.name}<b>{punkte(r.vorsprung)}</b></span>
        <div><i style={{ left: `${at(r.von)}%`, width: `${at(r.bis) - at(r.von)}%`, background: r.farbe }} /><i style={{ left: `calc(${at(r.vorsprung)}% - 1.5px)`, width: 3, background: 'var(--bg)', borderRadius: 0 }} /><em style={{ left: `${at(0)}%` }} /></div>
        <small>{punkte(r.von)} bis {punkte(r.bis)} Punkte</small></li>
    ))}</ul>
  )
}

function Bild() {
  const [w, setW] = useState<W>('elliott'), x = v[w]
  return (
    <div className="bild">
      <h3>So oft drehte der Kurs an der Marke</h3>
      <Wahl name="Verfahren" werte={Object.entries(NAME) as [W, string][]} an={w} setzen={setW} />
      <Glaeser liste={[{ name: w === 'blase' ? 'nach dem Alarm' : 'an der Zone', stand: x.echt, wert: pct(x.echt), farbe: GELB }, { name: w === 'blase' ? 'ähnliche Aktien ohne Alarm' : 'an Zufallsmarken', stand: x.zufall, wert: pct(x.zufall), farbe: GRAU }]} />
      <p className="note">{w === 'blase' ? `${num(x.zonen, 0)} Aktienwochen mit Alarm. Gedreht heißt hier: Der Kurs lief zuerst gegen die Blase.` : `${num(x.beruehrt, 0)} berührte Zonen aus ${k.wochen} Wochen. Für die Zufallsmarken haben wir die Abstände zwischen den Aktien vertauscht.`}</p>
      <h3>Vorsprung vor dem Zufall, in Punkten</h3>
      <Spannen weite={0.08} reihen={(Object.keys(NAME) as W[]).map((n) => ({ name: NAME[n], ...v[n], farbe: v[n].besteht ? BLAU : ROSA }))} />
      <p className="note">Der schwarze Strich ist null. Zum Bestehen müsste der ganze Balken rechts davon liegen und der Wert mindestens +2 sein.</p>
      <h3>Jede Welle einzeln</h3>
      <Spannen weite={0.08} reihen={WELLEN.map(([n, name]) => ({ name, ...b.ansicht.wellen[n], farbe: GRAU }))} />
      <p className="note">Nur zum Anschauen. Bei fünf Versuchen sieht fast immer einer gut aus.</p>
      <h3>Wie oft die Blasen-Formel bei reinem Münzwurf anschlägt</h3>
      <Balken bis={0.4} zeig={(y) => pct(y, 0)} reihen={Object.entries(b.blase.muenzwurf).map(([t, y]) => ({ name: `Fenster von ${t} Tagen`, wert: y, farbe: ROSA }))} />
      <h3>Wie oft der Kurs die Zone überhaupt erreicht</h3>
      <Balken bis={1} zeig={(y) => pct(y, 0)} reihen={Object.entries(e.erreichen).flatMap(([n, g]) => [{ name: `Abstand ${n.replace(' d', '')}, geschätzt`, wert: g.erwartet, farbe: GRAU }, { name: `Abstand ${n.replace(' d', '')}, wirklich`, wert: g.echt, farbe: BLAU }])} />
      <p className="note">In drei Monaten. Abstand gemessen in üblichen Monatsbewegungen der Aktie. Geschätzt mit den Jahren bis 2021, gezählt ab 2022.</p>
    </div>
  )
}

const ja = (Object.keys(NAME) as W[]).filter((n) => v[n].besteht)
export const artikel: Artikel = {
  idee: 'Elliott-Wellen, Fibonacci, Unterstützung und Widerstand: Viele Trader glauben, dass der Kurs an bestimmten Marken dreht. Carol Osler hat das im Jahr 2000 für die New Yorker Fed geprüft, mit den Marken von sechs Devisenhäusern. Der Kurs drehte dort in 60,8 % der Fälle, an zufälligen Marken in 56,2 %. Wir machen denselben Test mit Aktien. Ein Programm zählt die Wellen, sucht alte Wendepunkte und lässt dazu die Blasen-Formel aus der Gruppe um Didier Sornette laufen.',
  titel: 'Osler (2000): Support for Resistance', url: 'https://resources.newyorkfed.org/medialibrary/media/research/epr/00v06n2/0007osle.pdf',
  gegen: { label: 'Kempen, Maier-Paape (2016): keine bevorzugten Fibonacci-Marken in 27 Jahren Tageskursen', url: 'https://arxiv.org/pdf/1605.03559' },
  antwort: `${ja.length ? `Teilweise. Besser als Zufall: ${ja.map((n) => NAME[n]).join(', ')}.` : 'Nein.'} An Elliott-Zonen drehte der Kurs in ${pct(v.elliott.echt)} der Fälle, an Zufallsmarken in ${pct(v.elliott.zufall)}. Haltezonen, also Marken mit mindestens zwei alten Wendepunkten, kamen auf ${pct(v.halt.echt)} gegen ${pct(v.halt.zufall)}. Nach einem Alarm der Blasen-Formel drehte der Kurs in ${pct(v.blase.echt)} der Fälle, bei ähnlichen Aktien ohne Alarm in ${pct(v.blase.zufall)}. Getestet an ${k.aktien} ausgelosten US-Aktien, jede Woche von Juni 2018 bis Juni 2026.`,
  haken: `Bei den Haltezonen könnte ein kleiner Rest echt sein, die Spanne reicht von ${punkte(v.halt.von)} bis ${punkte(v.halt.bis)} Punkte. Das bringt bei üblicher Schwankung aber nur rund ${pct(proVersuch)} pro Versuch, vor Kosten. Unser Programm zählt Elliott stur nach Regeln. Ein Mensch zählt mit Gefühl und sieht manches anders, nur kann man das nicht testen. Und wir haben Tageskurse: Garzarelli und andere fanden ein Gedächtnis des Kurses bei Sekundenkursen, nach etwa einer Minute war es weg.`,
  folge: `Auf der Aktienseite stehen die Zonen trotzdem, mit der Zufallsquote direkt daneben. Nützlich ist eine andere Zahl: Wie oft der Kurs eine Marke in drei Monaten erreicht, stimmte im Test auf ${num(100 * daneben, 1)} Punkte genau. In einen Fonds kommt davon nichts.`, mehr: { label: 'Zu den Kauf- und Verkaufszonen', url: '#kaufzonen' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: `${Object.values(NAME)[i]}: mindestens 2 Punkte besser als Zufall, ganze Spanne über null` })), zeigt: (x) => `${punkte(x.wert)} Punkte`,
  hinweise: [...d.hinweise, `Nach einem Alarm für eine Blase nach oben fiel der Kurs in ${pct(oben.echt, 0)} der Fälle zuerst, bei den Vergleichsaktien in ${pct(oben.zufall, 0)}. Nach einem Ausverkaufs-Alarm stieg er in ${pct(unten.echt, 0)} gegen ${pct(unten.zufall, 0)} der Fälle zuerst. Beides passt noch zum Zufall.`,
    'Die Formel für Blasen folgt Shu und Zhu (2019). Einen ihrer Filter, den Lomb-Test, haben wir weggelassen und das Suchraster gröber gemacht.', 'Auch Tsinaslanidis, Guijarro und Voukelatos (2022) fanden keinen Unterschied zwischen Fibonacci- und anderen Zonen. Von dieser Arbeit kennen wir nur die Zusammenfassung.', 'Ein zweiter Agent hat alles ohne unseren Code nachgerechnet und kam auf dasselbe Urteil. Er fand zwei Fehler, beide sind behoben. Die Spannen je Aktie haben wir nach dem ersten Lauf breiter gerechnet.'], Bild,
}
