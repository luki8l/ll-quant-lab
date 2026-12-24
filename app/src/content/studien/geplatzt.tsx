import { useState } from 'react'
import d from '../../data/studien/geplatzt.json'
import { day, num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, GRAU, ROSA, Wahl, Zahlen } from '../../parts/Bilder'
import { Weg } from '../../parts/Gamma'
import type { Artikel } from '../blog'

const a = d.alle, n = d.seit_2016, v = d.varianten, vz = (x: number, s = 1) => `${x >= 0.5 * 10 ** (-s - 2) ? '+' : ''}${pct(x, s)}`, t2 = (x: number) => num(x, 2), nach = [...d.trades].sort((x, y) => y.mehr - x.mehr)
type W = 'alle' | 'bis_2015' | 'seit_2016'

function Wege() {
  const [w, setW] = useState<W>('alle'), p = d.pfad[w], bis = d.pfad.tage.indexOf(60) + 1
  return (
    <>
      <Wahl name="Zeitraum" werte={[['alle', 'Alle'], ['bis_2015', 'Bis 2015'], ['seit_2016', 'Seit 2016']] as [W, string][]} an={w} setzen={setW} />
      <Weg minuten={d.pfad.tage.slice(0, bis).map((t) => `Tag ${t}`.replace('-', '−'))} marke={d.pfad.tage.indexOf(1)} label="Mittlerer Weg der Aktie rund um den Tag, an dem der Deal platzt, verglichen mit kleinen US-Aktien" zeig={(x) => `${x > 0 ? '+' : ''}${num(x, 0)}\u00a0%`} linien={[['Schnitt', ROSA, p.mehr.slice(0, bis).map((x) => x * 100)], ['Mittlerer Fall', GRAU, p.median.slice(0, bis).map((x) => x * 100)]]} />
      <p className="note">Kurs gegen den ETF IWM, der Tag vor dem Sturz ist null. An der gestrichelten Linie kaufen wir. Käme ein Rückprall, müssten die Linien danach steigen.</p>
    </>
  )
}

function Bild() {
  return (
    <div className="bild">
      <h3>Der Sturz bleibt, wo er ist</h3>
      <Wege />
      <Zahlen liste={[['Klare Fälle', `${a.n} in 25 Jahren`], ['Mittlerer Sturz am Tag', pct(d.sturz_median, 0)], ['Umsatz an dem Tag', `${num(d.faktor_median, 0)}-mal so hoch`]]} />
      <h3>Egal, wie lange man wartet</h3>
      <Balken zeig={(x) => vz(x)} reihen={(['1 Tage halten', '5 Tage halten', '10 Tage halten', 'Regel', '40 Tage halten', '60 Tage halten', 'Ohne die fünf besten'] as const).map((s) => ({ name: s === 'Regel' ? '20 Tage halten (Regel)' : s.replace('1 Tage', '1 Tag'), wert: v[s].mittel, farbe: s === 'Regel' ? BLAU : s.startsWith('Ohne') ? ROSA : GRAU }))} />
      <p className="note">Mehrertrag je Trade gegen den IWM, nach Kosten. Kein t-Wert erreicht 2.</p>
      <h3>Reines Glücksspiel</h3>
      <Balken zeig={(x) => vz(x, 0)} reihen={[...nach.slice(0, 3), ...nach.slice(-3)].map((t) => ({ name: `${t.sym}, ${day(t.sturztag)}`, wert: t.mehr, farbe: t.mehr > 0 ? GELB : ROSA }))} />
    </div>
  )
}

export const artikel: Artikel = {
  idee: 'Platzt eine Übernahme, stürzt die Aktie ab. Sie liegt dann vor allem bei Fonds, die nur auf den Abschluss gewartet haben. Die müssen alle zugleich verkaufen, egal zu welchem Preis. Drücken sie den Kurs zu tief, müsste er sich danach erholen, und wer am Tag nach dem Sturz kauft, würde dafür bezahlt.',
  titel: 'Mitchell, Pedersen, Pulvino (2007): Slow Moving Capital', url: 'https://www.aqr.com/-/media/AQR/Documents/Insights/Journal-Article/Slow-Moving-Capital-AEA-972215.pdf',
  gegen: { label: 'Malmendier, Opp, Saidi (2016): Target Revaluation after Failed Takeover Attempts', url: 'https://www.nber.org/papers/w18211' },
  antwort: `Nein. In ${num(d.deals, 0)} Verträgen fanden wir nur ${a.n} klare Fälle mit einem echten Kurssturz. Wer am Tag danach kaufte und 20 Tage hielt, lag im Schnitt ${pct(a.mittel)} vor kleinen US-Aktien. Bei so wilden Kursen ist das nichts (t = ${t2(a.t)}, nötig war 3). Nur ${pct(a.besser, 0)} der Trades schlugen den Vergleich, seit 2016 sogar nur ${pct(n.besser, 0)}.`,
  haken: `Die Zahl der Fälle ist klein, ein bis zwei im Jahr. Ein kleiner Vorteil könnte sich darin verstecken. Aber ohne die fünf besten Trades bleibt ein Minus von ${pct(-v['Ohne die fünf besten'].mittel)}, und der Kurs bewegt sich nach dem Sturz im Schnitt kaum noch. Der neue Preis ist sofort da.`,
  folge: 'In die Fonds und ins Papierdepot kommt nichts. Beim Crash 1987 wurden die Übernahme-Händler alle zugleich zu Verkäufern, und der Druck hielt monatelang an. Bei einem einzelnen geplatzten Deal stehen offenbar genug andere Käufer bereit.', mehr: { label: 'Zur Prämie fürs Warten', url: '#uebernahme' },
  kriterien: [{ text: 'Mehrertrag über 20 Tage über null, t ≥ 3', wert: a.t, grenze: 3, erfuellt: d.fragen[0] }, { text: 'Seit 2016 im Plus, und mehr als die Hälfte der Trades schlägt den Vergleich', wert: n.besser, grenze: 0.5, erfuellt: d.fragen[1] }], zeigt: (x) => (x.grenze === 3 ? `t = ${t2(x.wert)}, nötig 3` : `${pct(x.wert, 0)} der Trades besser, im Schnitt ${vz(n.mittel)}`),
  hinweise: [
    'Zweiter von drei Versuchen zur selben Frage und auf denselben Daten wie Nr. 50. Deshalb galt ein t-Wert von 3 statt 2.',
    'Ein Sturz zählt ab 10 % Tagesverlust bei mindestens dreifachem Umsatz, wenn die Aktie am Vortag noch bei mindestens 75 % des Kaufpreises stand. Auch bei 7,5, 15 oder 20 % kommt nichts anderes heraus.',
    'Malmendier und Kollegen finden, dass Firmen nach einem gescheiterten Bargeld-Angebot dauerhaft mehr wert bleiben als vorher. Das passt dazu: Der Kurs fällt auf einen neuen fairen Preis und nicht darunter.',
    'Ein zweiter Agent fand acht Ereignisse, die gar keine geplatzten Deals waren, zum Beispiel Abspaltungen beim Abschluss. Sie sind entfernt. Vorher waren es 52 Fälle mit t = 0,54. Sein eigener Nachbau kommt auf 45 Fälle und t = 0,66.',
    'Von beiden Papers haben wir nur Zusammenfassung und Auszüge gelesen.',
  ], Bild,
}
