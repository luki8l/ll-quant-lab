import d from '../../data/studien/waehrung.json'
import { num, pct } from '../../lib/fmt'
import { Balken, Glaeser, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, h = k.haupt, vz = (x: number, n = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), n)}`, s2 = (x: number) => num(x, 2)
const MONAT: Record<string, string> = { '2008-10': 'Oktober 2008', '2015-01': 'Januar 2015 (Franken)', '2020-03': 'März 2020', '2024-07': 'Juli 2024', '2024-08': 'August 2024 (Yen)' }

function Bild() {
  return (
    <div className="bild">
      <h3>Aus 100 Dollar</h3>
      <Kurve k={{ start: b.start, reihen: { eq: b.kurve, ohne: b.ohne_dollar } }} linien={[['eq', 'Regel aus dem Paper', ROSA], ['ohne', 'Ohne Wette auf den Dollar', GRAU]]} ab={['2013-09', 'Prüfung']} label="Währungs-Carry mit den zehn großen Währungen seit 1999, nach Kosten" />
      <h3>Meistens eine Wette auf den Dollar</h3>
      <Glaeser liste={[{ name: 'Monate, in denen der Dollar zu den Hochzins-Währungen gehörte', stand: k.dollar_oben, wert: pct(k.dollar_oben, 0), farbe: ROSA }]} />
      <p className="note">Gezählt sind Monate ab 2013, in denen die Regel mindestens sieben von neun Währungen gegen den Dollar leer verkaufte.</p>
      <h3>Jahr für Jahr nach Kosten</h3>
      <Balken zeig={(x) => vz(x)} reihen={Object.entries(k.jahre).filter(([j]) => Number(j) >= 2007).map(([j, x]) => ({ name: j === '2026' ? '2026 (bis 18. Dez.)' : j, wert: x, farbe: x > 0 ? ROSA : GRAU }))} />
      <h3>Die Krisenmonate</h3>
      <Zahlen liste={Object.entries(k.schlimm).map(([m, x]) => [MONAT[m] ?? m, vz(x)])} />
      <h3>Im Depot</h3>
      <Zahlen liste={[['60/40 allein', s2(k.depot.ohne.sharpe)], ['Mit 10 % Carry', s2(k.depot.mit.sharpe)], ['Korrelation', num(k.depot.korrelation)]]} />
      <p className="note">Sharpe Ratio ab September 2013, 60 % SPY und 40 % IEF, dazu Carry mit einem Zehntel des Kapitals. Weil Carry oft gegen Aktien und Anleihen lief, hilft es ein wenig.</p>
    </div>
  )
}

const TEXTE = ['Die Prämie ist nach Kosten sicher', 'Sie hält in beiden Hälften', 'Sie ist keine versteckte Aktienwette']
export const artikel: Artikel = {
  idee: 'Wer sich Geld in Yen oder Franken leiht und es in Austral-Dollar oder Norwegen-Kronen anlegt, kassiert jedes Jahr die Zinsdifferenz. Dafür droht ein Absturz, wenn alle gleichzeitig aussteigen. Das ist die bekannteste Risikoprämie bei Währungen. Daniel, Hodrick und Lu fanden mit den zehn großen Währungen von 1976 bis 2013 eine Sharpe Ratio von 0,78, vor Kosten. Wir prüfen ihre einfachste Regel ab September 2013.',
  titel: 'Daniel, Hodrick, Lu (2017): The Carry Trade, Risks and Drawdowns', url: 'https://business.columbia.edu/sites/default/files-efs/pubfiles/6378/Daniel.Hodrick.Lu.Carry%20Trade.Critical%20Finance%20Review.2017.pdf',
  gegen: { label: 'Dasselbe Paper: Ohne die Wette auf den Dollar bleibt wenig' },
  antwort: `Nein. Nach Kosten brachte die Regel seit September 2013 ${vz(h.pro_jahr)} pro Jahr, Sharpe Ratio ${s2(h.sharpe)}, t-Wert ${num(h.t)}. Ohne die Wette auf den Dollar blieben ${vz(k.varianten.ohne_dollar.pruefung.pro_jahr)} pro Jahr.`,
  haken: `In ${pct(k.dollar_oben, 0)} der Monate gehörte der Dollar selbst zu den Währungen mit hohem Zins. Die Regel hat dann fast alles gegen den Dollar leer verkauft, also auf den Dollar gesetzt. Vor 2013 kam sie mit unseren Daten auf eine Sharpe Ratio von ${s2(k.paperzeit.sharpe)} vor Kosten, aber mit einem Absturz von ${pct(-k.paperzeit.verlust, 0)}.`,
  folge: `Neben einem gemischten Depot half Carry ein wenig, weil es oft gegen Aktien lief (Sharpe Ratio ${s2(k.depot.mit.sharpe)} statt ${s2(k.depot.ohne.sharpe)}). Für einen eigenen Baustein ist das zu wenig. In die Fonds kommt nichts.`, mehr: { label: 'Zu den Anleihe-Auktionen', url: '#auktionen' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 3 ? `t-Wert ${num(x.wert)}, nötig 3` : x.text.includes('Hälften') ? `${vz(x.wert)} pro Jahr in der schwächeren Hälfte` : `${vz(x.wert)} pro Jahr`),
  hinweise: ['Wechselkurse der EZB, Leitzinsen der BIS. Das Paper rechnet mit Termingeschäften und Zinsen am Geldmarkt, wir mit Leitzinsen.', `Mit Dreimonatszinsen der OECD statt Leitzinsen: Sharpe Ratio ${s2(k.geldmarkt.sharpe)}.`, `Kosten 3 Basispunkte je Handel und 1 Basispunkt im Monat für jede offene Position. Doppelte Kosten: Sharpe Ratio ${s2(k.doppelte_kosten.sharpe)}.`, `Drei Währungen mit dem höchsten Zins gegen die drei mit dem tiefsten: Sharpe Ratio ${s2(k.varianten.drei.pruefung.sharpe)}.`, 'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, t-Wert 1,11. Seit 2013 kamen bei ihm 79\u00a0% des Gewinns aus der Zinsdifferenz und nur der Rest aus den Kursen. In drei von vier Monaten lag der Dollarzins über dem Schnitt der anderen Währungen.'], Bild,
}
