import { useState } from 'react'
import d from '../../data/studien/nacht.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, GRAU, Kurve, Stufen, Wahl, Zahlen } from '../../parts/Bilder'
import { KURZ } from '../aktien'
import type { Artikel } from '../blog'

const b = d.bild, k = d.kennzahlen, v = k.vorher.kosten['0']
function Bild() {
  const [t, setT] = useState<'0' | '1' | '10'>('0')
  const a = Object.entries(b.aktien).map(([s, x]) => ({ s, ...x })).sort((x, y) => (y.nacht - y.tag) - (x.nacht - x.tag))
  return (
    <div className="bild">
      <h3>S&amp;P 500 seit 1993, nur Nacht gegen nur Tag</h3>
      <Kurve k={b.kurve} linien={[['nacht', 'Nur nachts', BLAU], ['tag', 'Nur tagsüber', GELB], ['halten', 'Immer dabei', GRAU]]} ab={['2022-07', 'Test']} label="Nacht, Tag und Halten seit 1993 ohne Kosten" />
      <h3>Aus 1 Dollar seit Juli 2022</h3>
      <Wahl name="Kosten je Trade" werte={[['0', 'Ohne Kosten'], ['1', '0,01 % je Trade'], ['10', '0,1 % je Trade']]} an={t} setzen={setT} />
      <Zahlen liste={[['nur nachts', `${num(b.test[t].nacht)} $`], ['nur tagsüber', `${num(b.test[t].tag)} $`], ['immer dabei', `${num(b.test[t].halten)} $`]]} />
      <h3>Unsere zwanzig Aktien</h3>
      <Stufen name="Aktie" stufen={a} start={a.findIndex((y) => y.s === 'SOUN')} zeig={(y) => KURZ[y.s]} kind={(y) => <Balken von={-0.7} bis={1.2} reihen={[{ name: 'Nachts, pro Jahr', wert: y.nacht, farbe: BLAU }, { name: 'Tagsüber, pro Jahr', wert: y.tag, farbe: GELB }]} zeig={(z) => pct(z, 0)} />} />
      <p className="note">Links stehen die Nachtaktien, rechts die Tagaktien. Nur eine Beschreibung seit Juli 2022, kein Signal. GE Vernova gibt es erst seit April 2024.</p>
    </div>
  )
}
export const artikel: Artikel = {
  idee: 'Die Börse in New York ist sechseinhalb Stunden am Tag offen. Trotzdem soll fast der ganze Gewinn von Aktien in der Nacht entstehen, zwischen Schluss und Eröffnung. Das wäre eine der seltsamsten Regeln am Markt.',
  titel: 'Haghani, Ragulin, Dewey (2022): Night Moves', url: 'https://elmwealth.com/?p=5383',
  gegen: { label: 'Zwei Nacht-ETFs schlossen nach gut einem Jahr', url: 'https://www.wealthmanagement.com/etfs/night-effect-etfs-shut-down-overnight-stock-returns-elusive' },
  antwort: `Teils. Von 1993 bis Juni 2022 wurden aus 1 Dollar nachts ${num(v.nacht.endwert, 1)}, tagsüber ${num(v.tag.endwert)}, ohne Handelskosten gerechnet. Seit dem Paper liegt die Nacht noch vorne, aber knapp. Als Strategie taugt es nicht: Wer seitdem einfach gehalten hat, steht besser da, auch ohne jede Gebühr.`,
  haken: `Der Vorsprung seit 2022 kann gut Zufall sein. Würfeln wir die Monate neu zusammen, liegt die Nacht in ${pct(b.bootstrap.p, 0)} der Fälle vorne. Ein Münzwurf hätte 50 %. Und wer nur nachts dabei ist, handelt 500-mal im Jahr. Ab ${num(k.kosten_bis_null_bp / 100, 2)} % je Trade ist alles weg.`,
  folge: `Schöne Geschichte, keine Strategie. Im Bild siehst du, wie unterschiedlich unsere zwanzig Aktien ticken. SoundHound stieg nachts um ${pct(b.aktien.SOUN.nacht, 0)} pro Jahr und verlor tagsüber ${pct(-b.aktien.SOUN.tag, 0)}. Zusammen blieb fast nichts. Bei Apple kam der ganze Gewinn tagsüber.`,
  kriterien: d.kriterien, zeigt: (x) => (Math.abs(x.wert) < 0.01 ? `${num(x.wert * 100, 3)} % je Handelstag` : num(x.wert)), hinweise: d.hinweise, Bild,
}
