import { useState } from 'react'
import d from '../../data/studien/auktionen.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Kurve, ROSA, Wahl, Zahlen } from '../../parts/Bilder'
import { Weg } from '../../parts/Gamma'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, h = k.haupt, v = k.varianten, vz = (x: number, n = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), n)}`, bp = (x: number) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${num(Math.abs(x), 1)}\u00a0bp`, s2 = (x: number) => num(x, 2)
const stand = (x: number[]) => x.reduce((a, r) => [...a, a.at(-1)! * (1 + r)], [100]).slice(1)
const TAGE = Array.from({ length: 21 }, (_, i) => (i === 10 ? 'Auktion' : `${i > 10 ? '+' : ''}${i - 10}`))
type L = keyof typeof b.renditeweg
const LZ: [L, string][] = [['2', '2 Jahre'], ['5', '5 Jahre'], ['10', '10 Jahre'], ['30', '30 Jahre']]
const ab13 = v.ab_august_2013, ohne = v.ohne_2009_2011, lv = v.laufzeit_beim_verkauf

function Renditen() {
  const [l, setL] = useState<L>('10'), x = b.renditeweg[l]
  return (
    <>
      <Wahl name="Laufzeit" werte={LZ} an={l} setzen={setL} />
      <Weg minuten={TAGE} marke={10} label={`Mittlere Rendite von ${l}-jährigen Staatsanleihen vor und nach ihren Auktionen`} linien={[['1990 bis Juni 2008', GRAU, x.bis2008.weg], ['Ab Juli 2008', ROSA, x.ab2008.weg]]} />
      <p className="note">Rendite in Basispunkten gegen den Schluss am Auktionstag, {x.bis2008.anzahl} und {x.ab2008.anzahl} Auktionen. Liegt die Linie links unter null, stieg die Rendite in die Auktion hinein, und die Kurse fielen.</p>
    </>
  )
}

function Bild() {
  return (
    <div className="bild">
      <h3>Der Zyklus um jede Auktion</h3>
      <Weg minuten={TAGE} marke={10} label="Mittlere aufsummierte Rendite der Anleihe-ETFs über dem Zins, zehn Tage vor bis zehn Tage nach einer passenden Auktion" linien={[['Ab Juli 2008', ROSA, b.etfweg.ab2008], ['2002 bis Juni 2008', GRAU, b.etfweg.bis2008]]} />
      <p className="note">Aufsummierte Rendite der ETFs über dem Zins in Basispunkten, null ist der Schluss am Auktionstag. Ab 2008 fällt der Kurs in der Woche vor der Auktion und holt danach wieder auf.</p>
      <h3>Dasselbe an der Zinskurve</h3>
      <Renditen />
      <h3>Aus 100 Dollar</h3>
      <Kurve k={{ start: b.datum[0].slice(0, 7), reihen: { regel: stand(b.regel), halten: stand(b.halten) } }} linien={[['regel', 'Regel nach Kosten', ROSA], ['halten', 'Die vier ETFs halten', GRAU]]} label="Vor Auktionen leer verkaufen, danach kaufen, gegen Halten, über dem Zins, seit Juli 2008" />
      <h3>Jahr für Jahr nach Kosten</h3>
      <Balken zeig={(x) => vz(x)} reihen={Object.entries(k.jahre).map(([j, x]) => ({ name: j === '2008' ? '2008 (ab Juli)' : j === '2026' ? '2026 (bis November)' : j, wert: x, farbe: x > 0 ? ROSA : GRAU }))} />
      <h3>Je ETF</h3>
      <Balken zeig={s2} reihen={Object.entries(k.etf).map(([e, x]) => ({ name: `${e}: Regel, ${x.auktionen} Auktionen`, wert: x.sharpe, farbe: ROSA, notiz: `Halten: Sharpe ${s2(x.halten)}. Fünf Tage davor ${bp(x.vor_bp)}, danach ${bp(x.nach_bp)}.` }))} />
      <p className="note">Sharpe Ratio nach Kosten. SHY hält Anleihen mit ein bis drei Jahren, TLT mit über zwanzig. Je länger die Laufzeit, desto stärker schwankt der Kurs um die Auktion.</p>
      <h3>Wie fest das steht</h3>
      <Zahlen liste={[['Vor Kosten', s2(v.vor_kosten.sharpe)], ['Doppelte Kosten', s2(v.doppelte_kosten.sharpe)], ['Nur kaufen', s2(v.nur_kaufen.sharpe)], ['Ohne Monatsende', s2(v.ohne_monatsende.sharpe)], ['3 Tage', s2(v.fenster_3.sharpe)], ['10 Tage', s2(v.fenster_10.sharpe)]]} />
      <p className="note">Sharpe Ratio ab Juli 2008. Nur zur Ansicht, gezählt hat die Regel aus dem Paper mit fünf Tagen.</p>
    </div>
  )
}

const TEXTE = ['Der Vorteil ist nach Kosten sicher größer als null', 'Er hält in beiden Hälften', 'Die Auktion ist der Grund']
export const artikel: Artikel = {
  idee: 'Fast jede Woche verkauft der US-Staat neue Anleihen, oft für 50 Milliarden Dollar und mehr. Händler müssen sie übernehmen und verkaufen vorher, um sich abzusichern. Lou, Yan und Zhang fanden: Von 1980 bis 2008 fielen die Kurse in den Tagen vor einer Auktion und erholten sich danach. Wir haben ihre Regel mit vier Anleihe-ETFs getestet, die jeder kaufen kann, und nur mit Jahren ab Juli 2008, die sie nicht kannten.',
  titel: 'Lou, Yan, Zhang (2013): Anticipated and Repeated Shocks in Liquid Markets', url: 'https://ifr.hkust.edu.hk/uploads/upload/files/20250212/f5cba4b7e2aa3ada8477ad2fc38fab02.pdf',
  gegen: { label: 'Somogyi, Wallen, Xu (2025): What Treasury Auctions Reveal About Investor Demand', url: 'https://finance.darden.virginia.edu/wp-content/uploads/2025/12/Somogyi_Wallen_Xu_2025_What_Treasury_Auctions_Reveal_About_Investor_Demand.pdf' },
  antwort: `Zum Teil, und das ist das beste Ergebnis seit Langem. Vor jeder Auktion leer verkaufen und danach kaufen brachte nach Kosten ${vz(h.pro_jahr)} pro Jahr über dem Zins, bei einer Sharpe Ratio von ${s2(h.sharpe)}. Die ETFs einfach zu halten kam auf ${s2(k.halten.sharpe)}. In den fünf Tagen bis zur Auktion lagen die ETFs im Schnitt bei ${bp(k.vor_bp)}, in den fünf Tagen danach bei ${bp(k.nach_bp)}. Für „Hält“ fehlte wenig: Der t-Wert lag bei ${num(h.t)}, nötig war 3.`,
  haken: `Seit das Paper im August 2013 erschien, ist fast nichts mehr übrig: ${vz(ab13.pro_jahr)} pro Jahr, Sharpe Ratio ${s2(ab13.sharpe)}, t-Wert ${num(ab13.t)}. Am stärksten war es 2009 bis 2011, als die Fed selbst massenhaft Anleihen kaufte. Ohne diese drei Jahre bleibt eine Sharpe Ratio von ${s2(ohne.sharpe)}. Bei den kurzen Anleihen (SHY) blieb gar nichts, und das meiste kommt aus dem Leerverkauf vor der Auktion: Nur kaufen danach brachte ${s2(v.nur_kaufen.sharpe)}.`,
  folge: 'Das ist eine echte Prämie: Händler tragen ein Risiko, das der Staat loswerden will, und das sieht man im Kurs. Seit sie bekannt ist, ist sie aber fast verschwunden, so wie es die Gegenseite beschreibt. In die Fonds kommt sie nicht. Wir behalten sie im Blick, mehr nicht.', mehr: { label: 'Zur Währungs-Carry', url: '#waehrung' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 0 ? `${vz(x.wert)} pro Jahr in der schwächeren Hälfte` : `t-Wert ${num(x.wert)}, nötig ${x.grenze}`),
  hinweise: [`Auktionen von TreasuryDirect: ${k.auktionen_gesamt} Notes und Bonds seit 1990, ohne inflationsgeschützte und variable. Die Termine stehen Monate vorher im Plan des Finanzministeriums, die Beträge etwa eine Woche vorher.`, 'Kurse der ETFs SHY, IEI, IEF und TLT von Yahoo, Renditen der Zinskurve von home.treasury.gov. Kosten 1 Basispunkt je Handel und 0,5 % pro Jahr Leihgebühr für leer verkaufte ETFs.', `In der Zeit des Papers (2002 bis Juni 2008, mit ETFs statt einzelnen Anleihen) war die Regel schwächer: Sharpe Ratio ${s2(k.paperzeit.sharpe)}.`, `Mit der Regel ist man fast immer investiert, mal lang, mal leer verkauft. Mit dem Halten der ETFs hängt sie kaum zusammen (Korrelation ${num(k.korrelation_halten)}).`, `Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: dasselbe Urteil, t-Wert 2,98, Sharpe Ratio 0,62. Er fand auch, dass manche Zwei- und Fünfjährigen als Aufstockung alter Siebenjähriger verkauft werden. Ordnet man nach der Laufzeit beim Verkauf statt nach der ursprünglichen, bleibt es bei „Teils“ (t-Wert ${num(lv.t)}). Wer erst nach der Ankündigung leer verkauft, kam bei ihm auf eine Sharpe Ratio von 0,51.`, 'Die Gegenseite fand mit Renditen von zehnjährigen Anleihen, dass sie nach Auktionen seit 2010 nicht mehr fallen. Bei uns ist vor allem der Rückgang der Kurse vor der Auktion geblieben.'], Bild,
}
