import d from '../../data/studien/rueckprall.json'
import { num, pct } from '../../lib/fmt'
import { Balken, Glaeser, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, v = k.varianten, p = v[k.sieger as keyof typeof v].pruefung, s = v[k.sieger as keyof typeof v].suche, hp = k.halten.pruefung
const vz = (x: number, n = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), n)}`, s2 = (x: number) => num(x, 2)
const stand = (x: number[]) => x.reduce((a, r) => [...a, a.at(-1)! * (1 + r)], [100]).slice(1)

function Bild() {
  return (
    <div className="bild">
      <h3>Selten im Markt, viel weniger Risiko</h3>
      <Glaeser liste={[{ name: 'Zeit im Markt mit der Regel', stand: k.im_markt, wert: pct(k.im_markt, 0), farbe: ROSA }, { name: 'Zeit im Markt beim Halten', stand: 1, wert: '100\u00a0%', farbe: GRAU }]} />
      <Zahlen liste={[['Sharpe Regel', s2(p.sharpe)], ['Sharpe Halten', s2(hp.sharpe)], ['Größter Verlust', pct(p.verlust, 0)], ['beim Halten', pct(hp.verlust, 0)]]} />
      <p className="note">Ab 2017, je ein Drittel SPY, QQQ und IWM, über dem sicheren Zins. Die Regel wartet, bis ein ETF ganz unten in seiner Tagesspanne schließt und die Optionshändler short Gamma sind, kauft zum Schluss und hält drei Tage.</p>
      <h3>Aus 100 Dollar</h3>
      <Kurve k={{ start: b.datum[0].slice(0, 7), reihen: { regel: stand(b.regel), ohne: stand(b.ohne_gamma), halten: stand(b.halten) } }} linien={[['regel', 'Regel mit Gamma', ROSA], ['ohne', 'Ohne Gamma-Filter', GRAU], ['halten', 'Halten', 'var(--ink)']]} label="Kaufen nach Druck gegen Halten, seit 2017" />
      <h3>Jahr für Jahr</h3>
      <Balken zeig={(x) => vz(x, 0)} reihen={Object.entries(k.jahre).flatMap(([j, [r, h]]) => [{ name: `${j} Regel`, wert: r, farbe: ROSA }, { name: `${j} Halten`, wert: h, farbe: GRAU }])} />
      <h3>Klappt es auch woanders?</h3>
      <Balken zeig={(x) => s2(x)} reihen={Object.entries(k.woanders).map(([t, x]) => ({ name: `${x.name} (${t})`, wert: x.sharpe - x.halten, farbe: x.sharpe > x.halten ? ROSA : GRAU }))} />
      <p className="note">Sharpe Ratio der Regel minus Sharpe beim Halten, mit dem Gamma von SPY als Signal. Über null heißt: mehr Rendite je Schwankung als stures Halten.</p>
    </div>
  )
}

const TEXTE = ['Der Vorteil gegen Halten ist sicher', 'Er hält in beiden Hälften', 'Gamma hilft beim Auswählen']
export const artikel: Artikel = {
  idee: 'Dieselbe Idee wie beim Daytrade, von der anderen Seite: Wenn Händler und gehebelte Fonds zum Schluss verkaufen müssen, ist der Kurs danach eine Spur zu tief. Wir haben 24 Swing-Regeln in den Jahren bis 2016 verglichen, den Sieger eingefroren und gepusht, und erst dann die Jahre ab 2017 angeschaut.',
  titel: 'Baltussen, Da, Lammers, Martens (2021): Hedging demand and market intraday momentum', url: 'https://academicweb.nd.edu/~zda/intramom.pdf',
  gegen: { label: 'Baltussen, van Bekkum, Da (2019): Indexing and stock market serial dependence around the world' },
  antwort: `Fast, aber nicht sicher genug. Die Regel kam ab 2017 auf eine Sharpe Ratio von ${s2(p.sharpe)}, Halten auf ${s2(hp.sharpe)}, bei nur ${pct(k.im_markt, 0)} der Zeit im Markt und einem größten Verlust von ${pct(-p.verlust, 0)} statt ${pct(-hp.verlust, 0)}. In Summe brachte sie aber viel weniger: ${pct(p.pro_jahr, 1)} pro Jahr über dem Zins, Halten ${pct(hp.pro_jahr, 1)}. Je Kauf blieben in drei Tagen im Schnitt ${pct(k.je_kauf.negativ.im_schnitt, 2)} über dem Zins, an einem beliebigen Tag waren es ${pct(k.je_kauf.jeder_tag, 2)}. Das Alpha gegen Halten lag bei ${vz(p.alpha)} pro Jahr, mit einem t-Wert von ${num(p.t)}. Nötig war 3.`,
  haken: `Gamma war kaum der Grund. In der Suche lag die Regel ohne Gamma-Filter fast gleichauf, ab 2017 war sie sogar etwas besser (Sharpe ${s2(v.tief_egal_3_kauf.pruefung.sharpe)}). Was bleibt, ist ein alter Effekt: Index-ETFs, die ganz unten schließen, holen oft auf. Und in Abstürzen kauft die Regel zu früh: der schlechteste Tag war der ${Object.keys(k.schlechteste_tage)[0].split('-').reverse().join('.')} mit ${pct(Object.values(k.schlechteste_tage)[0], 1)}.`,
  folge: 'Ein Kandidat für später, kein Fonds-Baustein. Bei anderen ETFs war es gemischt, bei Versorgern und Europa schlechter als Halten. In die Fonds kommt nichts.', mehr: { label: 'Zum Daytrade', url: '#schlussdruck' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 3 ? `t-Wert ${num(x.wert)}, nötig 3` : x.text.includes('Hälfte') ? `${vz(x.wert)} pro Jahr in der schwächeren Hälfte` : `${pct(x.wert, 2)} mehr je Kauf`),
  hinweise: [`Suche bis 2016: Sharpe ${s2(s.sharpe)}. Die Rangfolge der 24 Regeln in Suche und Prüfung passte mäßig zusammen (Rangkorrelation ${num(k.rangkorrelation)}).`, `Signal schon um 15:50 Uhr aus Minutenkursen: Sharpe ${s2(k.um_1550.sharpe)}. Kauf erst am nächsten Morgen: ${s2(k.kauf_am_morgen.sharpe)}. Doppelte Kosten: ${s2(k.doppelte_kosten.sharpe)}.`, 'Die Hürde ist hart: t ab 3 gegen Halten, weil wir gerade viele Ideen testen. Mit der üblichen Hürde 2 wäre es auch nicht gegangen.', 'Vom Gegenpaper kennen wir nur die Zusammenfassung.', 'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, Alpha 1,65\u00a0% pro Jahr, t 1,32, Sharpe 0,77 gegen 0,67. Kauft man erst am nächsten Morgen, fällt der t-Wert bei ihm auf 0,58. Ein guter Teil des Vorteils ist also der Sprung über Nacht.'], Bild,
}
