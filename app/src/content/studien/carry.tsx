import { useState } from 'react'
import d from '../../data/studien/carry.json'
import { num, pct } from '../../lib/fmt'
import { Balken, Glaeser, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, p = k.pruefung, s = k.suche, pr = b.proben, vz = (x: number, n = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), n)}`
const sieger = b.alle.find((x) => x.name === k.sieger)!, JAHRE = Object.keys(b.funding) as (keyof typeof b.funding)[]
const hoch = Math.max(...JAHRE.flatMap((j) => [b.funding[j].btc, b.funding[j].eth]))

function Funding() {
  const [j, setJ] = useState<(typeof JAHRE)[number]>('2021'), f = b.funding[j]
  return (
    <>
      <div className="chips" role="group" aria-label="Jahr">{JAHRE.map((x) => <button key={x} aria-pressed={x === j} onClick={() => setJ(x)}>{x}</button>)}</div>
      <Glaeser liste={[{ name: 'Bitcoin', stand: f.btc / hoch, wert: pct(f.btc, 0), farbe: ROSA }, { name: 'Ether', stand: f.eth / hoch, wert: pct(f.eth, 0), farbe: ROSA }, { name: 'Median der Coins', stand: f.median / hoch, wert: pct(f.median, 0), farbe: GRAU }]} />
      <p className="note lage"><b>{j}.</b> So viel zahlten gehebelte Käufer im Schnitt pro Jahr an die Verkäufer. {Number(j) >= 2025 ? 'Weniger, als Staatspapiere ohne jedes Risiko brachten.' : Number(j) === 2021 ? 'Das goldene Jahr: Alle wollten mit Hebel dabei sein.' : ''}</p>
    </>
  )
}

function Bild() {
  return (
    <div className="bild">
      <h3>Was die Käufer zahlten</h3>
      <p className="note">Ein volles Glas heißt: so viel wie im besten Jahr. Tippe die Jahre an.</p>
      <Funding />
      <h3>Aus 100 Dollar</h3>
      <Kurve k={b.kurve} linien={[['carry', 'Sieger der Suche', ROSA], ['zins', 'Staatspapiere', GRAU]]} ab={['2023-01', 'Prüfung']} label="Carry mit Bitcoin und Ether gegen den sicheren Zins seit Juli 2020" />
      <p className="note">Bis Ende 2022 wurde gesucht, danach nur noch geprüft. Ab 2023 laufen die zwei Linien fast genau gleich.</p>
      <h3>Jahr für Jahr über dem Zins</h3>
      <Balken zeig={(x) => vz(x)} reihen={Object.entries(sieger.jahre).map(([j, x]) => ({ name: j === '2020' ? '2020 (ab Juli)' : j === '2026' ? '2026 (bis November)' : j, wert: x, farbe: x > 0 ? ROSA : GRAU }))} />
      <h3>Ehrliche Stellschrauben</h3>
      <Zahlen liste={[['Halbe Kosten', vz(pr.kosten_halb.pruefung.vorsprung)], ['Doppelte Kosten', vz(pr.kosten_doppelt.pruefung.vorsprung)], ['Mehr Sicherheit', vz(pr.mehr_sicherheit.pruefung.vorsprung)], ['Einen Tag später', vz(pr.ein_tag_spaeter.pruefung.vorsprung, 2)]]} />
      <p className="note">Rendite über dem Zins pro Jahr ab 2023. Auch mit halben Kosten bleibt nur ein halbes Prozent, und das ohne das Risiko, dass die Börse pleitegeht.</p>
    </div>
  )
}

const TEXTE = ['Der Vorsprung vor dem Zins ist sicher größer als null', 'Er lebt noch, auch 2025 und 2026', 'Er ist keine versteckte Bitcoin-Wette']
export const artikel: Artikel = {
  idee: 'Wer mit Hebel auf steigende Coins wettet, zahlt seinem Gegenüber laufend eine Gebühr, das Funding. Wer den Coin kauft und gleich viel davon auf Termin (als Perp) verkauft, hat kein Kursrisiko und kassiert diese Gebühr. He, Manela, Ross und von Wachter fanden damit sehr hohe Sharpe Ratios, also viel Rendite je Schwankung, aber jedes Jahr kleinere Abstände. Wir haben 14 Regeln in den Jahren bis 2022 verglichen und die beste ab 2023 geprüft, mit allen Kosten, Sicherheiten und auch mit Coins, die es nicht mehr gibt.',
  titel: 'He, Manela, Ross, von Wachter (2022): Fundamentals of Perpetual Futures', url: 'https://arxiv.org/html/2212.06888v7',
  gegen: { label: 'Schmeling, Schrimpf, Todorov (BIS 2023): Crypto Carry', url: 'https://www.bis.org/publ/work1087.pdf' },
  antwort: `Nein, nicht mehr. Der Sieger der Suche hält Bitcoin und Ether nur, wenn das Funding über 5\u00a0% pro Jahr liegt. Bis 2022 brachte er ${pct(s.rendite, 1)} pro Jahr bei einer Sharpe Ratio von ${num(s.sharpe, 1)}. Ab 2023 waren es ${pct(p.rendite, 1)}, der sichere Zins brachte ${pct(p.zins, 1)}. Seit 2025 liegt die Regel ${pct(-k.neu.vorsprung, 1)} pro Jahr hinter dem Zins.`,
  haken: `Der Grund ist einfach: Die Käufer zahlen weniger. Bitcoin brachte 2021 im Schnitt ${pct(b.funding['2021'].btc, 0)} Funding pro Jahr, 2026 nur noch ${pct(b.funding['2026'].btc, 0)}. Gleichzeitig zahlen Staatspapiere wieder rund 4\u00a0%. Und jedes Paar bindet 1,50 Dollar für einen Dollar Coin, weil für den Perp eine Sicherheit hinterlegt werden muss, die keine Zinsen bringt. Dazu kommt das Risiko, dass die Börse pleitegeht wie FTX. Das steht in keinem Kurs.`,
  folge: 'Ein Vorteil mit echtem Grund kann verschwinden, wenn genug Leute ihn kennen. Genau das hatten He und Kollegen schon gesehen: Der Abstand wird Jahr für Jahr kleiner. In die Fonds kommt nichts.', mehr: { label: 'Zum Glücks-Test', url: '#glueck' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 2 ? `t-Wert ${num(x.wert)}, nötig 2` : `${vz(x.wert)} pro Jahr, nötig über 0`),
  hinweise: [`Daten: offenes Archiv von Binance, ${k.coins} Coins mit Perp und Spot-Paar, auch die toten. Im Repo stehen nur Ergebnisse.`, `Alle 14 Regeln waren ab 2023 im Bereich von ${vz(Math.min(...b.alle.map((x) => x.pruefung.vorsprung)))} bis ${vz(Math.max(...b.alle.map((x) => x.pruefung.vorsprung)))} pro Jahr über dem Zins. Keine hätte gehalten.`,
    `Kosten: 15 Basispunkte je Seite beim Coin, 10 beim Perp. Pro Jahr kosteten Handel und Anpassungen ${pct(k.kosten, 1)}.`, 'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet. Er kam auf +0,06\u00a0% statt −0,04\u00a0% pro Jahr über dem Zins. Nach der Regel wäre das knapp „Teils“. Beides heißt dasselbe: Es bleibt nichts übrig. Mit Kosten nahe null käme bei ihm „Hält“ heraus, mit etwas mehr Kosten „Kippt“.', 'Steuern und das Risiko, dass USDT seinen Wert verliert, fehlen.'], Bild,
}
