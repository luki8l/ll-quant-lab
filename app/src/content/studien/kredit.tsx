import d from '../../data/studien/kredit.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GRAU, GRUEN, Kurve, Stufen, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const h = d.kennzahlen.haupt, z = d.kennzahlen.zweit, b = d.bild
/** Aufschlag, bei dem Kredit und Aktien gleich viel bringen: zwischen den gerechneten Stufen geradlinig geschätzt. */
const i = b.regler.findIndex((r) => r.rendite < h.aktien.rendite), [v, n] = [b.regler[i - 1], b.regler[i]], weg = v.aufschlag + ((v.rendite - h.aktien.rendite) / (v.rendite - n.rendite)) * (n.aufschlag - v.aufschlag)
export const artikel: Artikel = {
  idee: 'Zwei Lager streiten seit 30 Jahren. Die einen sagen: Wer langfristig denkt, hält 100 % Aktien. Die anderen: Nimm 60 % Aktien und 40 % Anleihen und vergrößere das Ganze mit Kredit, hier auf das 1,55-Fache. Das schwankt ähnlich und soll mehr bringen.',
  titel: 'Cliff Asness (1996): Why Not 100 % Equities, nachgerechnet von WisdomTree (2021)', url: 'https://www.wisdomtree.com/us/insights/blog/an-update-to-cliff-asness-s-study-on-the-benefits-of-a-levered-60-40',
  gegen: { label: 'Anarkulova, Cederburg, O’Doherty: 100 % Aktien fürs ganze Leben', url: 'https://www.aeaweb.org/conference/2025/program/paper/EFddaa8b' },
  antwort: `Teils. Seit 1997 brachte das Depot auf Kredit ${pct(h.kredit.rendite)} pro Jahr, reine Aktien ${pct(h.aktien.rendite)}. Auch der größte Verlust war kleiner: ${pct(-h.kredit.maxdd, 0)} statt ${pct(-h.aktien.maxdd, 0)}. Seit Juni 2021 ist es umgekehrt: ${pct(z.kredit.rendite)} gegen ${pct(z.aktien.rendite)}.`,
  haken: `Die Idee lebt davon, dass Anleihen steigen, wenn Aktien fallen. 2022 fielen beide. Dann verliert das Depot auf Kredit mehr: ${pct(-b.krisen[3].kredit, 0)} statt ${pct(-b.krisen[3].aktien, 0)}. Und der Vorteil ist dünn. Kostet der Kredit mehr als rund ${num(weg * 100, 1)} % über dem Geldmarktzins, ist er weg. Würfeln wir die 30 Jahre neu zusammen, liegt das Depot auf Kredit nur in ${pct(d.kennzahlen.bootstrap_mehr_rendite, 0)} der Fälle vorne.`,
  folge: 'Für unsere Fonds ändert sich nichts. Die Frage an Core für 2028 bleibt offen: Mischung vergrößern oder mehr Aktien?', mehr: { label: 'Zu den Fonds', url: '#fonds' },
  kriterien: d.kriterien, zeigt: (x) => `${pct(x.wert)} gegen ${pct(x.grenze!)}`, hinweise: d.hinweise,
  Bild: () => (
    <div className="bild">
      <h3>Seit 1997</h3>
      <Kurve k={b.kurve} linien={[['kredit', '60/40 auf Kredit', BLAU], ['aktien', '100 % Aktien', GRAU], ['gemischt', '60/40 ohne Kredit', GRUEN]]} label="60/40 auf Kredit gegen 100 % Aktien seit 1997" />
      <h3>Was darf der Kredit kosten?</h3>
      <Stufen name="Aufschlag auf den Geldmarktzins" stufen={b.regler} start={1} zeig={(r) => pct(r.aufschlag, 1)} kind={(r) => <Zahlen liste={[['Rendite pro Jahr', pct(r.rendite)], ['Aktien brachten', pct(h.aktien.rendite)], ['Vorsprung', `${num((r.rendite - h.aktien.rendite) * 100, 1)} Punkte`]]} />} />
      <h3>Größter Verlust in vier Krisen</h3>
      <Balken von={-0.6} reihen={b.krisen.flatMap((c) => [{ name: `${c.name}, auf Kredit`, wert: c.kredit, farbe: BLAU }, { name: `Nur Aktien, ${c.name.replace(/^\D*/, '')}`, wert: c.aktien, farbe: GRAU }])} zeig={(x) => pct(x, 0)} />
    </div>
  ),
}
