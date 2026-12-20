import d from '../../data/studien/eindeckung.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, h = k.haupt, vz = (x: number, n = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), n)}`
const NAME = ['Wenigste Tage', '2', '3', '4', '5', '6', '7', '8', '9', 'Meiste Tage']

function Bild() {
  return (
    <div className="bild">
      <h3>Die Richtung stimmt</h3>
      <Balken zeig={(x) => pct(x, 2)} reihen={b.gruppen.map((x, i) => ({ name: NAME[i], wert: x, farbe: i === 0 || i === 9 ? ROSA : GRAU }))} />
      <p className="note">Mittlere Monatsrendite der zehn Gruppen seit 2018, vor Kosten, gleich gewichtet. Aktien, aus denen Leerverkäufer schwer herauskommen, liefen schlechter, aber nur wenig.</p>
      <h3>Aus 100 Dollar</h3>
      <Kurve k={{ start: b.start, reihen: { netto: b.netto, kauf: b.kauf, verkauf: b.verkauf } }} linien={[['netto', 'Regel nach Kosten', ROSA], ['kauf', 'Wenigste Tage gegen alle', GRAU], ['verkauf', 'Alle gegen meiste Tage', 'var(--ink)']]} label="Eindeckungstage: Kauf der wenigsten, Leerverkauf der meisten, seit 2018" />
      <h3>Jahr für Jahr nach Kosten</h3>
      <Balken zeig={(x) => vz(x)} reihen={Object.entries(k.jahre).map(([j, x]) => ({ name: j === '2018' ? '2018 (ab Februar)' : j === '2026' ? '2026 (bis September)' : j, wert: x, farbe: x > 0 ? ROSA : GRAU }))} />
      <h3>Was die Leihe kostet</h3>
      <Zahlen liste={[['Ohne Leihgebühr', vz(k.ohne_leihe.pro_jahr)], ['Mit 3 %', vz(h.pro_jahr)], ['Mit 6 %', vz(k.leihe_6.pro_jahr)]]} />
      <p className="note">Gewinn pro Jahr nach Handelskosten. Wer leer verkauft, muss die Aktien leihen. Bei stark leer verkauften Aktien ist das oft teuer.</p>
    </div>
  )
}

const TEXTE = ['Der Vorteil ist nach Kosten sicher größer als null', 'Er hält in beiden Hälften', 'Er ist kein bekannter Faktor']
export const artikel: Artikel = {
  idee: 'Wer eine Aktie leer verkauft, wettet darauf, dass sie zu teuer ist. Je länger er bräuchte, um wieder herauszukommen, desto sicherer muss er sein. Das misst man mit den Eindeckungstagen: leer verkaufte Aktien geteilt durch den Tagesumsatz. Hong und andere fanden von 1988 bis 2012 einen großen Vorteil, wenn man Aktien mit wenigen Tagen kauft und die mit vielen leer verkauft. Wir haben es mit allen US-Aktien ab 500 Mio. Dollar Börsenwert seit 2018 geprüft.',
  titel: 'Hong, Li, Ni, Scheinkman, Yan (2016): Days to Cover and Stock Returns', url: 'https://core.ac.uk/download/132698382.pdf',
  gegen: { label: 'Jacobs, Müller (2020): Anomalies Across the Globe, nur im Suchergebnis gesehen' },
  antwort: `Nein. Vor Kosten brachte die Regel ${pct(k.vor_kosten.pro_monat, 2)} im Monat, im Paper waren es ohne die kleinsten Firmen 0,79\u00a0%. Nach Kosten und Leihgebühr blieben ${vz(h.pro_jahr)} pro Jahr, t-Wert ${num(h.t)}.`,
  haken: `Die Regel tauscht jeden Monat einen großen Teil der Aktien aus, weil die Eindeckungstage zweimal im Monat neu gemeldet werden. Das kostet. Dazu kommt die Leihgebühr für die leer verkauften Aktien. Und im Januar 2021, als Privatanleger GameStop und Co. nach oben trieben, verlor die Regel ${pct(-k.januar_2021, 1)} in einem Monat.`,
  folge: 'Die Richtung stimmt noch, aber der Abstand ist zu klein für eine eigene Strategie, und vor Kosten ist er nicht sicher von null verschieden. Ein Warnhinweis auf der Aktienseite kommt nur bei „Hält“, also nicht. In die Fonds kommt nichts.', mehr: { label: 'Zum täglichen Leerverkaufsfluss', url: '#leerfluss' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 3 ? `t-Wert ${num(x.wert)}, nötig 3` : `${vz(x.wert)} pro Jahr`),
  hinweise: [`Leer verkaufte Aktien und Eindeckungstage von FINRA, über Hugging Face (syncster-data), zweimal im Monat. Kurse und Börsenwert aus demselben Datensatz, im Schnitt ${num(k.aktien_je_monat, 0)} Aktien je Monat.`, `Die Kurse sind nicht um Splits bereinigt. ${k.splits} Splits haben wir erkannt, weil der Kurs passend sprang und sich die Aktienzahl passend änderte. Lief der Kurs am Tag des Splits stark, erkennt die Regel ihn nicht, etwa bei Apple und Tesla am 31.8.2020. Dividenden fehlen, das wirkt eher gegen die Regel. ${k.verschwunden} Aktien verschwanden während des Tests aus den Daten, danach gilt Bargeld.`, `Nach Börsenwert gewichtet: ${vz(k.wert.pro_jahr)} pro Jahr. Nur Firmen ab 2 Mrd. Dollar: ${vz(k.ab_2_mrd.pro_jahr)}. Leerverkaufsquote statt Eindeckungstagen: ${vz(k.quote.pro_jahr)}.`, 'Die erste Rendite ist die vom Februar 2018. Für Januar gab es noch keinen gemeldeten Stichtag, der zwei Wochen vor dem Monatsende lag.', 'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, −0,03\u00a0% im Monat nach Kosten, t-Wert −0,08. Er fand auch, dass kaum Firmen in den Daten sind, die vom Markt verschwanden: nur 117 von 4.061 Kürzeln enden vor Oktober 2026. Das wirkt gegen die Regel, weil solche Firmen öfter leer verkauft sind.'], Bild,
}
