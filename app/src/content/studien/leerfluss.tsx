import d from '../../data/studien/leerfluss.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, h = k.haupt, vz = (x: number, n = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), n)}`, bp = (x: number) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${num(Math.abs(x), 1)}\u00a0bp`

function Bild() {
  return (
    <div className="bild">
      <h3>Vor und nach Kosten</h3>
      <Kurve k={{ start: b.start, reihen: { brutto: b.brutto, netto: b.netto } }} linien={[['brutto', 'Vor Kosten', ROSA], ['netto', 'Nach Kosten', GRAU]]} label="Wenig leer verkaufte Aktien kaufen, viel leer verkaufte leer verkaufen, seit Oktober 2018" />
      <h3>Jahr für Jahr nach Kosten</h3>
      <Balken zeig={(x) => vz(x)} reihen={Object.entries(k.jahre).map(([j, x]) => ({ name: j === '2018' ? '2018 (ab Oktober)' : j === '2026' ? '2026 (bis 20. Okt.)' : j, wert: x, farbe: x > 0 ? ROSA : GRAU }))} />
      <h3>Wo es hakt</h3>
      <Zahlen liste={[['Vor Kosten, je Tag', bp(k.vor_kosten.pro_tag_bp)], ['Nach Kosten, je Tag', bp(h.pro_tag_bp)], ['Umschlag je Tag', pct(k.dreh_je_tag, 0)], ['Nur 5 Tage halten', vz(k.fuenf_tage.pro_jahr)]]} />
      <p className="note">Jeden Tag kommt eine neue Tranche dazu, und eine alte geht. So wird täglich rund {pct(k.dreh_je_tag, 0)} des Depots getauscht. Handel und Leihgebühr kosten zusammen {num(k.vor_kosten.pro_tag_bp - h.pro_tag_bp, 1)} bp am Tag, etwa doppelt so viel, wie die Regel vor Kosten bringt.</p>
    </div>
  )
}

const TEXTE = ['Der Vorteil ist nach Kosten sicher größer als null', 'Er hält in beiden Hälften', 'Er ist kein bekannter Faktor']
export const artikel: Artikel = {
  idee: 'Die Börsenaufsicht FINRA veröffentlicht jeden Abend, wie viel vom Umsatz jeder Aktie Leerverkäufe waren. Wang, Yan und Zheng fanden für 2010 bis 2015: Aktien mit hohem Anteil laufen in den 20 Tagen danach deutlich schlechter als die mit tiefem, obwohl die Zahlen öffentlich sind. Bei großen Firmen waren es 2,2 Basispunkte am Tag. Wir haben ihre Regel ab Oktober 2018 geprüft.',
  titel: 'Wang, Yan, Zheng (2020): Shorting flows, public disclosure, and market efficiency', url: 'https://www.lehigh.edu/~xuy219/research/Short_Final_Version.pdf',
  gegen: { label: 'Dasselbe Paper: Plötzliche Sprünge im Anteil sagen nichts' },
  antwort: `Nein. Vor Kosten waren es ${bp(k.vor_kosten.pro_tag_bp)} am Tag, also etwa die Hälfte vom Paper. Nach Kosten und Leihgebühr blieben ${vz(h.pro_jahr)} pro Jahr, t-Wert ${num(h.t)}.`,
  haken: `Die Kaufseite allein lief gut, weil der Markt stieg: ${vz(k.kauf.pro_jahr)} pro Jahr. Aber die leer verkaufte Seite stieg fast genauso (${vz(k.verkauf.pro_jahr)}). Der Unterschied ist zu klein für die vielen Handel. Unsere Daten zählen außerdem nur Geschäfte, die bei der FINRA gemeldet werden, nicht die an den Börsen selbst. Das Paper hatte beides.`,
  folge: 'Vor Kosten zeigt der Fluss noch in die richtige Richtung, aber nicht einmal das ist sicher. Für einen Handel nach Kosten reicht es nicht. In die Fonds kommt nichts.', mehr: { label: 'Zu den Insider-Käufen', url: '#insider' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 3 ? `t-Wert ${num(x.wert)}, nötig 3` : `${vz(x.wert)} pro Jahr`),
  hinweise: [`Tägliches Leerverkaufs- und Gesamtvolumen von FINRA, über Hugging Face (syncster-data). Im Schnitt waren ${pct(k.anteil_median, 0)} des gemeldeten Umsatzes Leerverkäufe, das meiste davon von Händlern, die nur kurz vermitteln.`, `Kurse wie bei den Eindeckungstagen, mit derselben Lücke bei Splits an Tagen, an denen der Kurs stark lief. Rund ${num(k.aktien_je_gruppe, 0)} Aktien je Gruppe. Nur Firmen ab 2 Mrd. Dollar: ${vz(k.ab_2_mrd.pro_jahr)} pro Jahr.`, `Ohne den übersprungenen Tag: ${vz(k.ohne_sprung.pro_jahr)} pro Jahr.`, 'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, −1,16 Basispunkte am Tag nach Kosten, t-Wert −1,46. Die Hälfte Eindeckungstage und die Hälfte Leerverkaufsfluss zusammen brachten bei ihm nach Kosten −0,04\u00a0% im Monat. Die beiden Regeln laufen eng zusammen.'], Bild,
}
