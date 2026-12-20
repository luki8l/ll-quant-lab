import d from '../../data/studien/glueck.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, GRAU, Wolke, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const b = d.bild, l = b.lab, k = d.kennzahlen, V = [...l.verteilung].sort((x, y) => y.sharpe - x.sharpe), ende = (v: (typeof V)[number]) => v.motoren.length === 4 && v.monate === 6
export const artikel: Artikel = {
  idee: 'Wer lange genug probiert, findet immer eine Strategie, die im Rückblick glänzt. Das Paper hat dafür einen Test: Man teilt die Vergangenheit in Stücke, kürt in der einen Hälfte den Sieger und schaut, ob er in der anderen Hälfte versagt. Heraus kommt, wie oft der Sieger danach in der schlechteren Hälfte landet. Wir nennen das Glücks-Wahrscheinlichkeit, im Paper heißt sie PBO.',
  titel: 'Bailey, Borwein, López de Prado, Zhu (2017): The Probability of Backtest Overfitting', url: 'https://escholarship.org/content/qt4w1110bb/qt4w1110bb.pdf',
  gegen: { label: 'Quantopian, 888 Strategien: Die Sharpe Ratio im Rückblick sagt fast nichts über später', url: 'https://quantpedia.com/quantopians-academic-paper-about-in-vs-out-of-sample-performance-of-trading-alg/' },
  antwort: `Teils. Die Warnung hilft etwas: Je höher die Glücks-Wahrscheinlichkeit in unseren 36 Märkten, desto schlechter war später der Platz des Siegers. Nur ist die Formel nicht schlauer als ein einfacher Blick auf die alte Rendite pro Risiko. Beide warnen gleich gut. Das Ergebnis ist außerdem wacklig: Mit einem anderen Handelstag rutscht der Zusammenhang knapp unter unsere Messlatte.`,
  haken: `Die Sieger selbst sind ernüchternd. Im Rückblick hatten sie im Schnitt eine Sharpe Ratio (Rendite pro Risiko) von ${num(b.schnitt.rueckblick)}, danach ${num(b.schnitt.test)}. Mehr als die Hälfte verlor später Geld. Auf reinen Zufallskursen sehen die Sieger fast genauso aus. Einfache Regeln auf einzelnen Märkten sind also kaum mehr als Rauschen.`,
  folge: `Wir haben den Test auch auf uns selbst losgelassen, und die Warnlampe leuchtet: ${pct(l.pbo, 0)} bei Equity Alpha 3.0. Die Lampe bewertet die Auswahl, nicht den Fonds. Alle 45 Varianten lagen vor dem reinen Markt. Aber welche davon die beste ist, lässt sich aus der Vergangenheit nicht ablesen. Die Version bleibt bis Ende 2027 stehen, dann entscheidet der Vorwärts-Test. Und ab jetzt speichern wir jeden Versuch.`, mehr: { label: 'Zu den Fonds', url: '#fonds' },
  kriterien: d.kriterien, zeigt: (x) => `${num(x.wert)}, Grenze ${num(x.grenze!)}`, hinweise: [...d.hinweise, 'Das Paper nennt 5 % als übliche Grenze. Unsere Stufen bei 20 und 40 % sind milder und selbst gesetzt.'],
  Bild: () => (
    <div className="bild">
      <h3>36 Märkte, je 57 einfache Regeln</h3>
      <Wolke label="Glücks-Wahrscheinlichkeit gegen späteren Rang des Siegers" x={[0, 1, 'Glücks-Wahrscheinlichkeit', (v) => pct(v, 0)]} y={[0, 1, 'späterer Platz des Siegers, oben ist gut', (v) => pct(v, 0)]} punkte={Object.values(b.maerkte).map((m) => ({ x: m.pbo, y: m.rang, name: `${m.name}, Sieger war „${m.sieger}“.` }))} />
      <Zahlen liste={[['Sharpe Ratio der Sieger im Rückblick', num(b.schnitt.rueckblick)], ['danach', num(b.schnitt.test)], ['später im Minus', pct(b.anteil_negativ, 0)]]} />
      <h3>Unser eigener Fonds auf dem Prüfstand</h3>
      <p>45 Varianten von Equity Alpha 3.0, mit allen Kombinationen der vier Motoren. Gelb ist die Version, die wirklich läuft.</p>
      <div className="saeulen" role="img" aria-label={`Sharpe Ratios der 45 Varianten, die Endversion liegt auf Platz ${l.platz}`}>{V.map((v, i) => <i key={i} title={`${v.motoren.join(', ')}, ${v.monate} Monate: ${num(v.sharpe)}`} style={{ height: `${(v.sharpe / 0.8) * 100}%`, background: ende(v) ? GELB : BLAU }} />)}<em style={{ bottom: `${(l.sharpe_markt / 0.8) * 100}%` }}><span>nur Markt {num(l.sharpe_markt)}</span></em></div>
      <Balken bis={1} zeig={(x) => pct(x, 0)} reihen={[{ name: 'Glücks-Wahrscheinlichkeit unserer Auswahl', wert: l.pbo, farbe: GELB }, { name: 'Schnitt der 36 Märkte', wert: k.pbo_mittel, farbe: GRAU }]} />
      <p className="note">Bis 20 % hätten wir „unauffällig“ gesagt, ab 40 % leuchtet die Lampe. Sind viele Varianten ähnlich gut, schlägt der Test leichter an. Das ist hier der Fall, sie laufen recht ähnlich.</p>
    </div>
  ),
}
