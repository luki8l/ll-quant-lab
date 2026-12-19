import d from '../../data/studien/versicherung.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GRAU, GRUEN, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const b = d.bild, s = b.seiten, c = b.krisen, a = b.seit1990
export const artikel: Artikel = {
  idee: 'Eine Put-Option ist eine Versicherung: Fällt die Börse, zahlt sie aus. Dafür kostet sie jeden Monat eine Prämie. Das Paper sagt: Spar dir die Prämie und halte einfach weniger Aktien. Wir lassen beides gegeneinander laufen, mit ungefähr gleichem Marktrisiko.',
  titel: 'Roni Israelov, AQR (2019): Pathetic Protection', url: 'https://www.aqr.com/insights/research/white-papers/pathetic-protection-the-elusive-benefits-of-protective-puts?aqrPDF=1',
  gegen: { label: 'Dew-Becker, Giglio (2025): Versicherungen sind seit 2012 kaum noch überteuert', url: 'https://www.chicagofed.org/-/media/publications/working-papers/2025/wp2025-17.pdf?sc_lang=en' },
  antwort: `Seit 2019 nicht. Die Versicherung brachte ${pct(s.put.rendite)} pro Jahr, weniger Aktien ${pct(s.weniger.rendite)}. Der größte Verlust war mit ${pct(-s.put.maxdd, 0)} auch etwas kleiner als die ${pct(-s.weniger.maxdd, 0)} mit weniger Aktien. Nur pro Risiko lag weniger Aktien knapp vorne.`,
  haken: `Knapp ist kein Ausdruck: Der Unterschied bei der Rendite ist statistisch nichts. Und alles hängt am März 2020, einem blitzschnellen Absturz. 2022 fiel der Markt langsam, da versagte die Versicherung: ${pct(-c['2022'].put.verlust, 0)} Verlust gegen ${pct(-c['2022'].weniger.verlust, 0)} mit weniger Aktien. Von 1990 bis 2018 lag sie ${num(a.preis * 100, 1)} Prozentpunkte pro Jahr hinter weniger Aktien, bei fast gleichem größten Verlust. Und ganz fair ist das Duell nicht: Die Versicherung trug im Test weniger Marktrisiko (${num(d.kennzahlen.beta_im_test)}) als die Gegenseite (${num(b.quote)}).`,
  folge: 'Preserve bleibt bei Cash statt Versicherung. Im März 2020 halfen Puts, 2022 nicht. Ob der nächste Absturz schnell oder langsam kommt, weiß kein Test.', mehr: { label: 'Zu Preserve', url: '#fonds' },
  kriterien: d.kriterien, zeigt: (x) => `${num(x.wert * 100, 1)} Prozentpunkte`, hinweise: [...d.hinweise, 'Vom Paper war nur die Übersicht von AQR frei zugänglich, nicht der ganze Text.'],
  Bild: () => (
    <div className="bild">
      <h3>Zwei Krisen, zwei Antworten</h3>
      {(['2020', '2022'] as const).map((j) => <div key={j}><p className="note">{j === '2020' ? '2020, schneller Absturz: größter Verlust' : '2022, langsames Abrutschen: größter Verlust'}</p><Balken von={-0.36} reihen={[{ name: 'Mit Versicherung', wert: c[j].put.verlust, farbe: BLAU }, { name: 'Weniger Aktien', wert: c[j].weniger.verlust, farbe: GRUEN }, { name: '100 % Aktien', wert: c[j].voll.verlust, farbe: GRAU }]} zeig={(x) => pct(x, 0)} /></div>)}
      <h3>Rendite pro Jahr</h3>
      <Balken bis={0.17} reihen={[{ name: 'Versicherung, seit 2019', wert: s.put.rendite, farbe: BLAU }, { name: 'Weniger Aktien, seit 2019', wert: s.weniger.rendite, farbe: GRUEN }, { name: 'Versicherung, 1990 bis 2018', wert: a.seiten.put.rendite, farbe: BLAU }, { name: 'Weniger Aktien, 1990 bis 2018', wert: a.seiten.weniger.rendite, farbe: GRUEN }]} />
      <Zahlen liste={[['Aktienquote der Gegenseite', pct(b.quote, 0)], ['21-Tage-Fenster, in denen weniger Aktien weniger verlor', pct(b.fenster['21'], 0)]]} />
      <p className="note">Die meisten Monate sind ruhig. Dann zahlt die Versicherung nichts und kostet nur. Daten: PPUT-Index der Cboe, S&amp;P 500 mit Dividenden.</p>
    </div>
  ),
}
