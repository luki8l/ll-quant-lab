import { useState } from 'react'
import d from '../../data/studien/zone.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, Glaeser, GRAU, ROSA, Wahl } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const b = d.bild, k = d.kennzahlen, H = [['5', 'Woche'], ['21', 'Monat'], ['63', 'drei Monate']] as const, WEGE = { zone: 'Unsere Zone', taschenrechner: 'Faustformel', historie: 'Eigene Geschichte' } as const
type W = keyof typeof WEGE
const vorsprung = 1 - b.winkler['21'].zone / b.winkler['21'].taschenrechner
function Bild() {
  const [w, setW] = useState<W>('zone')
  return (
    <div className="bild">
      <h3>So voll wurde das Glas, bei 80 % sollte es stehen</h3>
      <Wahl name="Methode" werte={Object.entries(WEGE) as [W, string][]} an={w} setzen={setW} />
      <Glaeser liste={H.map(([h, n]) => ({ name: n, stand: b.treffer[h][w], wert: pct(b.treffer[h][w], 0), farbe: w === 'zone' ? GELB : GRAU }))} />
      <p className="note">Anteil der Kurse, die am Ende in der Zone lagen. Im Mittel ist die Monatszone {pct(k['21'].breite[w], 0)} breit. Eng und trotzdem treffsicher ist gut, breit und treffsicher kann jeder.</p>
      <h3>Wenn Quartalszahlen kommen</h3>
      <Balken bis={1} zeig={(x) => pct(x, 0)} reihen={[{ name: 'Woche ohne Zahlen', wert: b.quartal.ohne.zone, farbe: BLAU }, { name: 'Woche mit Zahlen', wert: b.quartal.mit.zone, farbe: ROSA }, { name: 'Woche mit Zahlen, Faustformel', wert: b.quartal.mit.taschenrechner, farbe: GRAU }]} />
      <h3>Jahr für Jahr, ein Monat voraus</h3>
      <Balken bis={1} zeig={(x) => pct(x, 0)} reihen={Object.entries(b.jahre).map(([j, v]) => ({ name: j, wert: v.zone, farbe: v.zone < 0.75 ? ROSA : BLAU }))} />
      <p className="note">2018 beginnt der Test erst im Juni und endet mit dem Absturz im Dezember.</p>
    </div>
  )
}
const TEXTE = ['Wochenzone trifft in 78 bis 82 % der Fälle', 'Monatszone trifft in 77 bis 83 % der Fälle', 'Dreimonatszone trifft in 75 bis 85 % der Fälle', 'Der Vorsprung der Monatszone vor der Faustformel bleibt, wenn man die Wochen 10.000-mal neu mischt', 'Auf keiner Strecke schlechter als Faustformel und eigene Geschichte', 'Paper: Gemeinsame Formel schlägt die eigene Formel je Aktie', 'Paper: Gemeinsame Formel schlägt die Schwankung der letzten drei Monate']
export const artikel: Artikel = {
  idee: 'Wohin eine Aktie läuft, weiß niemand. Wie weit sie laufen kann, lässt sich schätzen: Wer gerade stark schwankt, schwankt meist auch bald noch stark. Die Autoren zeigen an 58 Märkten, dass eine gemeinsame Formel für alle besser schätzt als für jeden Markt eine eigene. Wir haben daraus Zonen für einzelne Aktien gebaut. In 80 von 100 Fällen soll der Kurs am Ende darin liegen.',
  titel: 'Bollerslev, Hood, Huss, Pedersen (2018): Risk Everywhere', url: 'https://pure.au.dk/ws/files/154593513/Bollerslev_2018_Risk_everywhere_VOR.pdf',
  gegen: { label: 'Audrino, Chassot (2024): HARd to Beat, mit 1.445 einzelnen Aktien', url: 'https://arxiv.org/html/2406.08041v1' },
  antwort: `Ja. Nach einem Monat lagen ${pct(b.treffer['21'].zone)} der Kurse in der Zone, versprochen waren 80. Nach einer Woche und nach drei Monaten passt es auch. Getestet haben wir ${b.aktien120.gerechnet} ausgeloste US-Aktien, jeden Freitag seit Juni 2018.`,
  haken: `In Wochen mit Quartalszahlen trifft die Wochenzone nur ${pct(b.quartal.mit.zone, 0)}. Übers Jahr schwankt die Quote zwischen ${pct(Math.min(...Object.values(b.jahre).map((v) => v.zone)), 0)} und ${pct(Math.max(...Object.values(b.jahre).map((v) => v.zone)), 0)}. Auch der Vorsprung ist klein: Eine simple Faustformel (Schwankung der letzten drei Monate mal Wurzel der Zeit) trifft genauso gut, ist nur breiter. Zählt man Breite und Treffer zusammen, sind wir ${pct(vorsprung)} besser. Und für ${120 - b.aktien120.gerechnet} der 120 ausgelosten Firmen gibt es keine Kurse mehr, meist nach Übernahme oder Pleite. In echt sind die Ränder also wilder. Die Frage aus dem Paper blieb ein Patt. Die eigene Formel je Aktie lag nur wegen des Corona-Jahrs 2020 vorn.`,
  folge: `Alle 20 Aktien in der App haben jetzt Zonen für eine Woche, einen Monat und drei Monate. Wir frieren sie jeden Samstag ein und zählen später nach. Ein Kaufsignal ist das nicht. Und Vorsicht mit Stop-Marken: Unterwegs verlassen ${pct(b.unterwegs, 0)} der Kurse die Monatszone, am Ende stehen nur ${pct(1 - b.treffer['21'].zone, 0)} draußen.`, mehr: { label: 'Zu den Zielzonen', url: '#zonen' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze ? `in ${pct(x.wert, 2)} der Mischungen, Grenze ${pct(x.grenze, 0)}` : x.grenze === 0 ? `${x.wert > 0 ? '+' : ''}${pct(x.wert)} Vorsprung` : pct(x.wert)), hinweise: [...d.hinweise ?? [], `Künftige Termine für Quartalszahlen schätzen wir aus dem Vorjahr. ${pct(k.termin_im_erwarteten_fenster, 0)} der echten Termine lagen im erwarteten Fenster.`, `Der Vergleich aus dem Paper, kleiner ist besser: gemeinsame Formel ${num(b.paper.gemeinsam)}, eigene Formel ${num(b.paper.je_aktie)}, letzte drei Monate ${num(b.paper.tage63)}.`], Bild,
}
