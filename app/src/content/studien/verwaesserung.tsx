import d from '../../data/studien/verwaesserung.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GRAU, ROSA, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const b = d.bild, w = d.kennzahlen.aufbau.aktienwachstum as Record<string, number>, T: [keyof typeof b.gruppen.test, string][] = [['NI < 0', 'Kaufen Aktien zurück'], ['Fünftel 1', 'Geben ganz wenig aus'], ['Fünftel 2', 'Geben wenig aus'], ['Fünftel 3', 'Mittel'], ['Fünftel 4', 'Geben viel aus'], ['Fünftel 5', 'Geben am meisten aus']]
export const artikel: Artikel = {
  idee: 'Gibt eine Firma ständig neue Aktien aus, gehört jedem Aktionär ein kleineres Stück. Das Paper zeigt: Solche Firmen laufen schlechter. Wer Aktien zurückkauft, läuft besser. Genau das steckt auch in unserer fünften Qualitätsfrage.',
  titel: 'Pontiff, Woodgate (2008): Share Issuance and Cross-sectional Returns', url: 'https://econpapers.repec.org/RePEc:bla:jfinan:v:63:y:2008:i:2:p:921-945',
  gegen: { label: 'Linnainmaa, Roberts (2016): Nach dem Ende der Originaldaten blieb fast nichts', url: 'https://www.nber.org/papers/w22894.pdf' },
  antwort: `Teils. Die Richtung stimmt noch: Rückkäufer brachten seit 2008 ${num(b.differenz.test.monat * 100)} % pro Monat mehr als die größten Ausgeber. Früher war es doppelt so viel. Sicher von Zufall unterscheiden lässt es sich nicht mehr: Der t-Wert misst, wie deutlich ein Ergebnis aus dem Rauschen ragt, und ab 2 gilt es als gesichert. Hier sind es ${num(b.differenz.test.t)}. Rechnet man heraus, dass Rückkäufer weniger mit dem Markt schwanken, sind es ${num(b.alpha.test.t, 1)}. Unsere Regel zählt aber den einfachen Abstand.`,
  haken: `Die Rückkäufer selbst waren kaum besser als der Markt. Schwach ist vor allem das Ende der Liste: Firmen, deren Aktienzahl im Jahr davor im Schnitt um ${pct(w['Fünftel 5'], 0)} gewachsen ist. Eine klare Reihe gibt es aber nicht: Wer ganz wenig ausgibt, lag mit ${pct(b.gruppen.test['Fünftel 1'])} auch unter dem Markt (${pct(b.markt.test)}).`,
  folge: 'Unsere Qualitätsfrage zieht die Grenze bei 1 % neuen Aktien pro Jahr. Eine genaue Grenze stützt dieser Test nicht. Die eingefrorenen Bewertungen bleiben, aber neben der Frage steht jetzt ein Hinweis darauf.', mehr: { label: 'Zu den Aktien', url: '#aktien' },
  kriterien: d.kriterien, zeigt: (x) => (x.grenze ? `${num(x.wert)}, nötig ${num(x.grenze, 0)}` : `${num(x.wert * 100)} %`), hinweise: d.hinweise,
  Bild: () => (
    <div className="bild">
      <h3>Rendite pro Jahr seit Juli 2008</h3>
      <Balken bis={0.18} reihen={T.map(([g, name]) => ({ name, wert: b.gruppen.test[g], farbe: g === 'NI < 0' ? BLAU : g === 'Fünftel 5' ? ROSA : GRAU, notiz: `Aktienzahl im Jahr davor: ${w[g] > 0 ? '+' : ''}${pct(w[g])}` }))} />
      <Zahlen liste={[['Gesamtmarkt', pct(b.markt.test)], ['Abstand pro Monat, Juli 1970 bis 2003', `${num(b.differenz.original.monat * 100)} %`], ['seit 2008', `${num(b.differenz.test.monat * 100)} %`]]} />
      <p className="note">US-Aktien, nach Börsenwert gewichtet, Mittel der Monate mal zwölf. Gerechnet mit den Portfolios von Kenneth R. French.</p>
    </div>
  ),
}
