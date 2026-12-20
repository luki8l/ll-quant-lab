import { useState } from 'react'
import d from '../../data/studien/zwang.json'
import { day, num, pct } from '../../lib/fmt'
import { Balken, GRAU, Kurve, ROSA, Wahl, Zahlen } from '../../parts/Bilder'
import { Weg } from '../../parts/Gamma'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, p = k.pruefung, s = k.suche, pr = b.proben, vz = (x: number, n = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), n)}`
type W = keyof typeof b.wege
const WAHL = (['alle', 'gross', 'klein', '2021', '2022', '2024', '2025', '2026'] as W[]).filter((w) => w in b.wege).map((w) => [w, w === 'alle' ? 'Alle' : w === 'gross' ? 'Große Coins' : w === 'klein' ? 'Kleine' : w] as [W, string])
const STUNDEN = b.wege.alle.coin.map((_, i) => `${i * 2} h`)

function Wege() {
  const [w, setW] = useState<W>('alle'), x = b.wege[w]
  return (
    <>
      <Wahl name="Gruppe" werte={WAHL} an={w} setzen={setW} />
      <Weg minuten={STUNDEN} label="Mittlerer Weg eines Coins und von Bitcoin in den 72 Stunden nach einem Absturz um mindestens 10 Prozent in einer Stunde" zeig={(v) => `${v > 0 ? '+' : ''}${num(v, 1)}\u00a0%`} linien={[['Coin nach dem Absturz', ROSA, x.coin.map((v) => v * 100)], ['Bitcoin in derselben Zeit', GRAU, x.bitcoin.map((v) => v * 100)]]} />
      <p className="note">{x.anzahl} Abstürze. Gemessen vom Schluss der Absturzstunde, vor Kosten. Gekauft werden kann aber erst in der Stunde danach.</p>
    </>
  )
}

function Bild() {
  return (
    <div className="bild">
      <h3>Was nach einem Absturz passiert</h3>
      <Wege />
      <h3>Aus 100 Dollar</h3>
      <Kurve k={b.kurve} linien={[['gewinn', 'Sieger der Suche', ROSA]]} ab={['2023-01', 'Prüfung']} label="Kaufen nach Zwangsverkäufen seit 2020, nach Kosten" />
      <h3>Jahr für Jahr</h3>
      <Balken zeig={(x) => vz(x)} reihen={Object.entries(k.jahre).map(([j, x]) => ({ name: `${j === '2026' ? '2026 (bis November)' : j}, ${x.kaeufe} Käufe`, wert: x.gewinn, farbe: x.gewinn > 0 ? ROSA : GRAU }))} />
      <h3>Wenn man ehrlicher rechnet</h3>
      <Zahlen liste={[['So wie die Regel', vz(p.je_kauf, 2)], ['Eine Stunde später', vz(pr.eine_stunde_spaeter.je_kauf, 2)], ['Doppelte Kosten', vz(pr.kosten_doppelt.je_kauf, 2)], ['10 statt 20 Plätze', vz(pr.zehn_plaetze.je_kauf, 2)], ['Zu zufälligen Stunden', vz(k.zufall, 2)]]} />
      <p className="note">Gewinn je Kauf nach Kosten, ab 2023. Wer eine Stunde zu spät kommt, verliert zwei Drittel.</p>
      <h3>Die schlimmsten und die besten Käufe</h3>
      <Balken zeig={(x) => vz(x, 0)} reihen={[...b.beste.slice(0, 4), ...b.schlechteste.slice(0, 4)].map(([c, t, x]) => ({ name: `${c}, ${day(String(t).slice(0, 10))}`, wert: x as number, farbe: (x as number) > 0 ? ROSA : GRAU }))} />
    </div>
  )
}

const TEXTE = ['Der Vorteil gegen Bitcoin ist echt', 'Er bringt jedes Jahr ein Plus', 'Er hängt nicht an wenigen Glückstreffern']
export const artikel: Artikel = {
  idee: 'Stürzt ein Coin ab, schließt die Börse gehebelte Positionen zwangsweise. Diese Verkäufer achten nicht auf den Preis. Wer ihnen in solchen Momenten abkauft, sollte dafür bezahlt werden, so wie Nagel (2012) es für Aktien fand. Wir haben 36 Regeln bis Ende 2022 verglichen und den Sieger ab 2023 geprüft: mit allen Coins, auch den toten, und mit dem Durchschnittspreis der Stunde nach dem Absturz, nie mit dem Tief.',
  titel: 'Bianchi, Babiak, Dickerson (Riksbank 2022): Trading volume and liquidity provision in cryptocurrency markets', url: 'https://www.riksbank.se/globalassets/media/rapporter/working-papers/2022/no.-413-trading-volume-and-liquidity-provision-in-cryptocurreny-markets.pdf',
  gegen: { label: 'Deanding (2026): Liquidation cascade in crypto, how it works and what happens after', url: 'https://dev.to/deanding/liquidation-cascade-in-crypto-how-it-works-and-what-happens-after-1app' },
  antwort: `Es gibt einen Rückprall, aber er ist nicht sicher genug. Der Sieger kauft nach einem Minus von 10\u00a0% in einer Stunde und verkauft vier Stunden später. Ab 2023 brachte ein Kauf nach Kosten im Schnitt ${vz(p.je_kauf, 2)}, bei ${p.kaeufe} Käufen und ${pct(p.treffer, 0)} Treffern. Das Alpha gegen Bitcoin lag bei ${vz(p.alpha, 0)} pro Jahr, der t-Wert bei ${num(p.t)}. Nötig war 3. Und 2026 lag die Regel im Minus.`,
  haken: 'Der Gewinn kommt von ganz wenigen Tagen. Allein der Massen-Crash vom 10. Oktober 2025 brachte fast die Hälfte. Ohne die fünf besten Tage wäre es ein Minus. Dazu kommt Tempo: Wer erst eine Stunde später kauft, hat nur noch ein Drittel. Im Schnitt war nicht einmal ein Prozent des Kapitals im Einsatz.',
  folge: `Der Grund ist echt: Zu zufälligen Stunden brachten dieselben Coins ${vz(k.zufall, 2)} je Kauf. Aber ein Vorteil, der an einer Handvoll Crash-Tagen hängt, lässt sich vorher nicht von Glück trennen. Im frischen Dezember 2026 brachten ${k.frisch.kaeufe} Käufe ${vz(k.frisch.je_kauf, 1)} je Kauf. In die Fonds kommt nichts.`, mehr: { label: 'Zur Krypto-Carry', url: '#carry' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 3 ? `t-Wert ${num(x.wert)}, nötig 3` : x.text.includes('Jahr') ? `schwächstes Jahr ${vz(x.wert)}` : `${vz(x.wert, 2)} je Kauf`),
  hinweise: [`Daten: offenes Archiv von Binance, Stundenkerzen und Funding von ${k.coins} Coins mit Perp und Spot-Paar, davon ${k.tot} nicht mehr gehandelt. Im Repo stehen nur Ergebnisse.`, `Suche bis 2022: ${s.kaeufe} Käufe, ${vz(s.je_kauf, 2)} je Kauf. Die Rangfolge der 36 Regeln in Suche und Prüfung passte kaum zusammen (Rangkorrelation ${num(k.rang)}).`, 'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: derselbe Sieger, dasselbe Urteil, +1,33\u00a0% je Kauf und t 1,70. Bei ihm machte der 10. Oktober 2025 allein 45\u00a0% des Gewinns aus, ohne die fünf besten Tage wären es −0,21\u00a0% je Kauf gewesen.', `Nur mit Coins, die heute noch leben, sähe es besser aus: ${vz(pr.nur_lebende.je_kauf, 2)} je Kauf.`, 'Vom Paper von Nagel kennen wir nur die Zusammenfassung.'], Bild,
}
