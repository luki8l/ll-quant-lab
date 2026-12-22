import d from '../../data/studien/monatsende.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, f1 = k.frage1, f2 = k.frage2, ief = k.neu.IEF, tlt = k.neu_kosten.TLT, n10 = k.nachbau['10']
const s2 = (x: number) => num(x, 2)
const bp = (x: number) => `${num(x, 0)} bp`
const MONATE = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember']
type M = { mittel_bp: number; t: number; sharpe: number }
const ZEILEN: [string, M][] = [['1971 bis 1989, vor dem Paper', f1], ['1990 bis 2018, wie im Paper', n10.n3], ['IEF seit Dezember 2019', f2], ['TLT seit Dezember 2019', tlt.k1]]
const TAGE = ['-5', '-4', '-3', '-2', '-1', '+1', '+2', '+3'] as const
const tagName = (t: string) => (t === '-1' ? 'Letzter Handelstag' : t.startsWith('-') ? `${t.slice(1)}. Tag vor Schluss` : `${t.slice(1)}. Tag im neuen Monat`)

function Bild() {
  return (
    <div className="bild">
      <h3>Drei Tage tragen, der Rest verliert</h3>
      <Zahlen liste={[['Letzte drei Tage, je Monat', bp(f2.mittel_bp)], ['Alle übrigen Tage, je Monat', bp(ief.rest.mittel_bp)], ['Sharpe der drei Tage', s2(f2.sharpe)]]} />
      <p className="note">IEF, ein ETF auf US-Staatsanleihen mit sieben bis zehn Jahren Laufzeit, über dem Zins. {num(f2.monate, 0)} Monate seit Dezember 2019, also nach der Veröffentlichung. Die drei Tage nach Kosten von 1 Basispunkt pro Weg.</p>
      <h3>Vier Zeiträume</h3>
      <div className="memotabelle" role="table" aria-label="Rendite der letzten drei Handelstage in vier Zeiträumen">
        <div role="row" className="kopf"><span role="columnheader">Letzte drei Tage</span><span role="columnheader">Je Monat</span><span role="columnheader">Sharpe</span><span role="columnheader">t</span></div>
        {ZEILEN.map(([n, x]) => <div role="row" key={n}><span role="cell">{n}</span><span role="cell">{bp(x.mittel_bp)}</span><span role="cell">{s2(x.sharpe)}</span><span role="cell">{s2(x.t)}</span></div>)}
      </div>
      <p className="note">Oben eine gerechnete zehnjährige Nullkuponanleihe ohne Kosten, unten echte ETFs mit Kosten. TLT hält Anleihen mit über zwanzig Jahren Laufzeit. Paper für 1990 bis 2018: 25 Basispunkte, Sharpe 0,88.</p>
      <h3>In Fünf-Jahres-Schritten</h3>
      <Balken zeig={bp} reihen={Object.entries(d.bild.fuenf_jahre).map(([j, x]) => ({ name: j === '2025' ? '2025 und 2026' : `${j} bis ${Number(j) + 4}`, wert: x.mittel_bp, farbe: GRAU, notiz: `t = ${s2(x.t)}` }))} />
      <p className="note">Zehnjährige Nullkuponanleihe, mittlere Rendite über dem Zins je Monatsende. Der erste Balken beginnt im August 1971.</p>
      <h3>Tag für Tag seit Dezember 2019</h3>
      <Balken zeig={(x) => `${num(x, 1)} bp`} reihen={TAGE.map((t) => ({ name: tagName(t), wert: (ief.tage as Record<string, { bp: number }>)[t].bp, farbe: GRAU }))} />
      <p className="note">IEF ohne Kosten, mittlere Tagesrendite über dem Zins.</p>
      <h3>Jahr für Jahr seit der Veröffentlichung</h3>
      <Balken zeig={(x) => pct(x, 1)} reihen={Object.entries(d.bild.jahre).filter(([, x]) => x.monate > 6).map(([j, x]) => ({ name: j, wert: x.summe, farbe: GRAU }))} />
      <p className="note">Summe der Monatsenden mit IEF nach Kosten. 2026 bis November.</p>
    </div>
  )
}

const TEXTE = ['Zehn Jahre Laufzeit, 1971 bis 1989: Mittel über null, t ≥ 2', 'IEF seit Dezember 2019, 1 Basispunkt pro Weg: Mittel über null, t ≥ 2']
export const artikel: Artikel = {
  idee: 'Neue US-Staatsanleihen kommen am Monatsende in die großen Anleihe-Indizes. Wer einen solchen Index nachbildet, muss sie dann kaufen, egal zu welchem Preis. Auch Versicherer kaufen um diese Zeit. Hartley und Schwarz zeigten 2019: Fast die ganze Rendite über dem Zins fällt in die letzten Handelstage des Monats. Wer kurz vorher kauft und den Käufern am letzten Tag verkauft, wird dafür bezahlt.',
  titel: 'Hartley, Schwarz (2019): Predictable End-of-Month Treasury Returns', url: 'https://www.kristaschwarz.com/EOM.pdf',
  gegen: { label: 'argon-v2, Test mit Futures (November 2026)', url: 'https://github.com/drusiyani/argon-v2/issues/7' },
  antwort: `Teils, nach unserer Regel. Die wichtigere Hälfte ist ein Ja: Seit das Paper veröffentlicht ist, brachten die letzten drei Tage im Monat mit IEF nach Kosten im Mittel ${num(f2.mittel_bp, 0)} Basispunkte (t = ${s2(f2.t)}). An allen übrigen Tagen zusammen verlor IEF gegen den Zins ${num(-ief.rest.mittel_bp, 0)} Basispunkte im Monat. In den Jahren 1971 bis 1989 gab es das Muster dagegen nicht (t = ${s2(f1.t)}).`,
  haken: `Es ist hauchdünn. Schon ab ${num(k.zusatz.t2_bis_bp, 1)} Basispunkten pro Weg reicht es nicht mehr für t = 2, und ohne den besten Monat, ${MONATE[Number(k.zusatz.bester_monat.slice(5)) - 1]} ${k.zusatz.bester_monat.slice(0, 4)}, sind es nur ${s2(k.zusatz.ohne_besten.t)}. Mit TLT, den ganz langen Anleihen, sind es nur ${s2(tlt.k1.t)}. Und die gerechnete Nullkuponanleihe kommt seit 2019 auf ${s2(k.neu.nullkupon10.n3.t)}. Bis Mitte der 1980er ist nichts zu sehen, danach liegt jeder Fünf-Jahres-Schritt im Plus. Das würde zur Erklärung passen, wenn die Index-Käufer erst ab dann wichtig wurden. Belegt haben wir das nicht.`,
  folge: `Das ist ein Vorteil mit klarem Zahler, zwölf Käufen im Jahr und einem sehr liquiden ETF. Er bringt aber nur rund ${pct(f2.pro_jahr, 1)} im Jahr über dem Zins, weil man fast immer in Cash sitzt. Für sich allein trägt er kein Depot. Interessant wird er als Baustein neben anderen, die an anderen Tagen verdienen, zum Beispiel dem IBS um 15:50 Uhr. Die Fonds bleiben bis Ende 2027 eingefroren.`,
  mehr: { label: 'Läuft live mit: zum Papierdepot', url: '#papierdepot' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `t = ${s2(x.wert)}`,
  hinweise: [
    `Der Nachbau trifft das Paper: 1990 bis 2018 kommen wir für zehn Jahre Laufzeit auf ${num(n10.n3.mittel_bp, 0)} Basispunkte und ein Sharpe-Verhältnis von ${s2(n10.n3.sharpe)}.`,
    `Fünf statt drei Tage: seit Dezember 2019 mit IEF ${num(ief.n5.mittel_bp, 0)} Basispunkte je Monat ohne Kosten, t = ${s2(ief.n5.t)}.`,
    'Die Gegenstimme ist kein Paper, sondern ein offenes Projekt auf GitHub. Es hat dieselbe Idee mit Futures und einem Tag mehr verworfen, weil seit 2022 nichts mehr übrig war. Bei uns lagen 2022 bis 2025 alle Jahre im Plus. Woran der Unterschied liegt, wissen wir nicht.',
    'Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil. Er fand, dass an Tagen, an denen nur der Anleihemarkt zu ist, ein Tageszins fehlte. Behoben, am Urteil änderte das nichts. Fünf-Jahres-Schritte und der Test ohne den besten Monat kamen danach dazu (siehe Nachtrag).',
    'Nullkuponrenditen von Gürkaynak, Sack und Wright (Fed), Zins von Ken French, ETFs von Yahoo, bereinigt um Ausschüttungen.',
  ], Bild,
}
