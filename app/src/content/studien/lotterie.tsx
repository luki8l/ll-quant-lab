import { useState } from 'react'
import d from '../../data/studien/lotterie.json'
import { num } from '../../lib/fmt'
import { Balken, BLAU, GRAU, Kurve, ROSA, Wahl } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild
function Bild() {
  const [w, setW] = useState<'alle' | 'ohne_kleinste'>('alle')
  return (
    <div className="bild">
      <h3>Rendite pro Jahr, sortiert nach dem größten Tagessprung im Vormonat</h3>
      <Wahl name="Auswahl" werte={[['alle', 'Alle Aktien'], ['ohne_kleinste', 'Ohne Kleinstfirmen']]} an={w} setzen={setW} />
      <Balken bis={0.17} reihen={b.zehntel[w].map((x, i) => ({ name: i === 0 ? 'Die ruhigsten' : i === 9 ? 'Die wildesten' : `${i + 1}. Zehntel`, wert: x, farbe: i === 9 ? ROSA : i === 0 ? BLAU : GRAU }))} />
      <h3>Aus 100 Dollar seit 2012</h3>
      <Kurve k={b.kurve} linien={[['ruhig', 'Die ruhigsten', BLAU], ['wild', 'Die wildesten', ROSA]]} label="Ruhigstes gegen wildestes Zehntel" />
      <p className="note">Starke Schwankung kostet beim Zinseszins. Deshalb liegen die Kurven weiter auseinander als die Monatsmittel. Daten: Chen, Zimmermann (2022), Open Source Asset Pricing, Oktober 2026, Lizenz CC BY 4.0.</p>
    </div>
  )
}
export const artikel: Artikel = {
  idee: 'Manche Aktien springen an einem Tag um 30 %. Das zieht Leute an, die auf den nächsten Sprung hoffen. Laut Paper zahlen sie dafür zu viel, und die Aktie enttäuscht im Monat darauf.',
  titel: 'Bali, Cakici, Whitelaw (2011): Maxing Out, Stocks as Lotteries', url: 'https://www.nber.org/papers/w14804.pdf',
  gegen: { label: 'Hou, Xue, Zhang (2017): Replicating Anomalies', url: 'https://www.nber.org/papers/w23394.pdf' },
  antwort: `Nicht mehr nachweisbar. Bis 2005 lagen die ruhigen Aktien klar vorne, wenn man alle Aktien nimmt. Das haben wir nachgebaut. Seit 2012 beträgt der Abstand noch ${num(k.A.pro_monat * 100)} % pro Monat. Das ist von Zufall nicht zu unterscheiden: Der t-Wert, der das misst, liegt bei ${num(k.A.t)}, gesichert wäre er ab 2. Ohne Kleinstfirmen bleibt gar nichts übrig.`,
  haken: 'Der Test ist grob. Um sicher zu sein, hätte der Abstand größer sein müssen als im Original. Auffällig ist trotzdem: Bei allen Aktien ist das wildeste Zehntel deutlich schwächer als die acht davor. Das war nur nicht die Frage, die wir vorher gestellt haben.',
  folge: 'Auf der Aktienseite gibt es keine Lotterie-Warnung. Ein großer Sprung macht die Zielzone breiter, aber er verschiebt sie nicht nach unten.',
  kriterien: d.kriterien, zeigt: (x) => `t-Wert ${num(x.wert)}, nötig ${num(x.grenze!, 0)}`, hinweise: [...d.hinweise, 'Die Gruppe „Alle Aktien“ enthält 2025 rund 10.100 Papiere, vermutlich sind auch ETFs und Fonds dabei. Eine Gegenrechnung mit den Portfolios von Kenneth French, sortiert nach Schwankung, kommt zum gleichen Urteil.'], Bild,
}
