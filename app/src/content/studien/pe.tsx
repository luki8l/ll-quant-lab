import { useState } from 'react'
import d from '../../data/studien/pe.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, Glaeser, GRAU, Kurve, ROSA, Stufen, Wahl } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, z = k.depots, c = k.cambridge, h = k.halbjahr_2022, v = d.bild.kurven, luecke = (k.latte - z.B.markt.rendite) * 100
const BUCH = { markt: 'Zum Börsenkurs', buch: 'Zum Kaufpreis' } as const, WER = [['A', 'nah am Paper', BLAU], ['B', 'kaufbar', GELB], ['SP', 'S&P 500', GRAU]] as const
type Buchung = keyof typeof BUCH
const rest = (x: { maxdd: number }) => 1 + x.maxdd
function Bild() {
  const [b, setB] = useState<Buchung>('markt')
  return (
    <div className="bild">
      <h3>Wie viel war am tiefsten Punkt noch da?</h3>
      <Wahl name="Buchung" werte={Object.entries(BUCH) as [Buchung, string][]} an={b} setzen={setB} />
      <Glaeser liste={WER.map(([n, name, farbe]) => ({ name, stand: rest(z[n][b]), wert: pct(rest(z[n][b]), 0), farbe }))} />
      <Kurve k={{ start: d.bild.start, reihen: { A: v.A[b], B: v.B[b], SP: v.SP[b] } }} linien={WER.map(([n, name, farbe]) => [n, name, farbe])} label={`Drei Depots ${BUCH[b].toLowerCase()} gebucht, 2016 bis 2025`} />
      <p className="note">Dieselben Depots, zwei Arten zu buchen. Zum Kaufpreis heißt: Jede Aktie steht bis zum Verkauf mit dem im Buch, was sie gekostet hat. Nachbau mit {num(2, 0)}-fachem Einsatz, S&P 500 ohne Kredit, 2016 bis 2025.</p>
      <h3>Was der Kredit macht</h3>
      <Stufen name="Einsatz je Euro Eigenkapital" stufen={k.regler.A.map((_, i) => i)} start={4} farbe={GELB} zeig={(i) => `${num(k.regler.A[i].einsatz, 2)}x`} kind={(i) => <>
        <Glaeser liste={WER.map(([n, name, farbe]) => { const r = k.regler[n][i]; return { name, stand: r.pleite ? 0 : rest(r), wert: r.pleite ? 'pleite' : pct(r.rendite, 1), farbe } })} />
        <p className="note">Zahl: Rendite pro Jahr. Füllstand: was am tiefsten Punkt übrig war, zum Börsenkurs.{k.regler.A[i].pleite ? ' Nah am Paper war das Geld im März 2020 weg.' : ''}</p>
      </>} />
      <h3>Erstes Halbjahr 2022</h3>
      <Balken von={-0.3} bis={0.1} reihen={[{ name: 'S&P 500', wert: h.SP, farbe: GRAU }, { name: 'Nachbau, kaufbar', wert: h.B, farbe: GELB }, { name: 'Derselbe Nachbau zum Kaufpreis', wert: h.B_buch, farbe: GELB }, { name: 'Private Equity, wie gemeldet', wert: c.halbjahr_2022, farbe: ROSA }]} />
      <p className="note">Gemeldete Zahl: <a href="https://www.cambridgeassociates.com/insight/us-pe-vc-benchmark-commentary-first-half-2022/">Cambridge Associates</a>. Echte Fonds buchen nicht stur zum Kaufpreis, sie schätzen. Schnell nach unten schätzen sie aber offenbar nicht.</p>
    </div>
  )
}
export const artikel: Artikel = {
  idee: 'Private-Equity-Fonds kaufen ganze Firmen, meist mit viel Kredit, und verkaufen sie nach ein paar Jahren. Family Offices mögen das: gute Rendite, scheinbar kaum Schwankung, dafür hohe Gebühren. Stafford sagt: Das geht auch selbst. Kleine, billige Börsenfirmen kaufen, die Hälfte davon auf Kredit, vier Jahre liegen lassen. Und die ruhige Kurve kommt daher, dass niemand jeden Tag auf den Preis schaut.',
  titel: 'Stafford (2022): Replicating Private Equity, gelesen in der Fassung von 2016', url: 'https://conference.nber.org/conf_papers/f88021/f88021.pdf',
  gegen: { label: 'Akers, Arya (2025): Große Buyout-Fonds schlugen auch kleine Aktien auf Kredit', url: 'https://assets.contentstack.io/v3/assets/bltabf2a7413d5a8f05/bltfed99ed2863b9190/6887a3831e1a967c28f22262/Taking-the-private-out-of-private-equity.pdf' },
  antwort: `Teils, und es ist fast ein Münzwurf. US-Fonds brachten von 2016 bis 2025 nach Gebühren ${pct(c.zehn_jahre)} pro Jahr, kaum mehr als der S&P 500. Unser Nachbau nah am Paper schaffte ${pct(z.A.markt.rendite)}. Die Fassung, die man wirklich kaufen kann, kam auf ${pct(z.B.markt.rendite)}. Damit verfehlte sie unsere Messlatte, den S&P 500 plus ${num((c.zehn_jahre - c.sp500_gleiche_zahlungen) * 100, 1)} Punkte, um ${num(luecke, 2)} Punkte.`,
  haken: `Angefühlt hätte sich das schrecklich. Im Corona-Crash stand der kaufbare Nachbau zeitweise ${pct(-k.taeglich_B.maxdd, 0)} unter seinem Hoch. Vermutlich hätte der Broker vorher alles verkauft. Die Fassung nah am Paper wäre mit Start in den Achtzigern im Februar 2009 pleite gewesen. Und der Gewinn kam vom Kredit, nicht von der Aktienwahl: Ohne Kredit brachten die kleinen billigen Firmen nur ${pct(k.ohne_kredit.B.rendite)}. Der S&P 500 mit demselben Kredit kam auf ${pct(k.regler.SP[4].rendite)}. Wer den Einsatz jeden Monat zurückstellt, verfehlt die Messlatte mit beiden Fassungen.`,
  folge: `In die Fonds kommt davon nichts. Mitnehmen kann man die Sache mit der Buchung: Derselbe Nachbau schwankt zum Börsenkurs ${pct(z.B.markt.vola, 0)} pro Jahr, zum Kaufpreis gebucht nur ${pct(z.B.buch.vola, 0)}. Sogar der S&P 500 sähe so aus wie ein Sparbuch. Zeigt dir also jemand eine ruhige Private-Equity-Kurve, frag zuerst, wer die Preise schätzt.`, mehr: { label: 'Zu den Fonds', url: '#fonds' },
  kriterien: d.kriterien, zeigt: (x) => `${pct(x.wert, 2)}, Messlatte ${pct(x.grenze!, 2)}`,
  hinweise: [`Messlatte ist die Rendite des S&P 500 plus ${num((c.zehn_jahre - c.sp500_gleiche_zahlungen) * 100, 1)} Punkte. So groß war der Vorsprung der Fonds laut Cambridge Associates (Juli 2026) bei gleichen Ein- und Auszahlungen.`, `So knapp ist es: Ohne Handelskosten käme der kaufbare Nachbau auf ${pct(k.knapp.B_ohne_kosten, 2)}, mit einem anderen ETF auf denselben Index auf ${pct(k.knapp.SLYV, 2)}. Beides läge über der Messlatte. Das Urteil bleibt trotzdem bei der Regel von vorher.`, `Würfelt man die Monate neu, schafft der kaufbare Nachbau die Messlatte in ${pct(k.geschafft.B, 0)} der Fälle, die Fassung nah am Paper in ${pct(k.geschafft.A, 0)}.`, `US-Broker verlangen laut FINRA mindestens 25 % Eigenkapital. Am Tiefpunkt waren es beim kaufbaren Nachbau nur noch ${pct(1 / k.taeglich_B.einsatz_max, 0)}.`, `Gegenprobe 1986 bis 2015 mit nachgestelltem Einsatz: Schwankung und Verlust passen zum Paper, unsere Rendite liegt aber viel höher. Der Korb nah am Paper rechnet sich also zu schön.`, ...d.hinweise], Bild,
}
