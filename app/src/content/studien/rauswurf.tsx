import d from '../../data/studien/rauswurf.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import { Weg } from '../../parts/Gamma'
import { KIPPT_ZAHLER, N_ZAHLER, Zahler } from '../../parts/Zahler'
import type { Artikel } from '../blog'

const a = d.alle, s = d.seit_2010, f = d.bis_2009, j = d.je_aktie_seit_2010, v = d.varianten, vz = (x: number, n = 1) => `${x >= 0.5 * 10 ** (-n - 2) ? '+' : ''}${pct(x, n)}`, t2 = (x: number) => num(x, 2), null_ = d.pfad.tage.indexOf(0)
const NAME: Record<string, string> = { AMR: 'American Airlines', DDR: 'DDR', JNY: 'Jones Apparel', ACAS: 'American Capital', ENE: 'Enron', WCOM: 'WorldCom', DAL: 'Delta', CC: 'Circuit City', CIT: 'CIT', BTU: 'Peabody', CPRI: 'Capri', M: 'Macy’s' }

function Bild() {
  return (
    <div className="bild">
      <h3>Das Jahr nach dem Rauswurf</h3>
      <Weg minuten={d.pfad.tage.slice(null_).map((t) => `Tag ${t}`)} label="Mittlerer Weg nach dem Rauswurf aus dem S&P 500, verglichen mit kleinen, billigen US-Aktien" zeig={(x) => `${x > 0 ? '+' : ''}${num(x, 0)}\u00a0%`} linien={[['Rauswürfe bis 2009', GELB, d.pfad.bis_2009.slice(null_).map((x) => x * 100)], ['Rauswürfe seit 2010', ROSA, d.pfad.seit_2010.slice(null_).map((x) => x * 100)]]} />
      <p className="note">Kurs gegen den ETF IWN auf kleine, billige US-Aktien. Vor 2010 zogen wenige riesige Gewinner den Schnitt hoch. Seit 2010 kommt nichts mehr.</p>
      <h3>Aus 100 Dollar</h3>
      <Kurve k={{ start: d.kurve.monate[0], reihen: { depot: d.kurve.depot.map((x) => x * 100), iwn: d.kurve.iwn.map((x) => x * 100), spy: d.kurve.spy.map((x) => x * 100) } }} linien={[['depot', 'Rauswürfe', ROSA], ['iwn', 'Kleine, billige Aktien', GRAU], ['spy', 'S&P 500', BLAU]]} ab={['2010-01', 'Effekt weg']} label="Alle Rauswürfe der letzten zwölf Monate halten, nach Kosten" />
      <Zahlen liste={[['Rauswürfe seit 2010', `${vz(s.pro_jahr)} im Jahr`], ['Kleine, billige Aktien', `${vz(s.iwn_pro_jahr)} im Jahr`], ['S&P 500', `${vz(s.spy_pro_jahr)} im Jahr`]]} />
      <h3>Fast nur Extreme</h3>
      <Balken zeig={(x) => vz(x, 0)} reihen={[...d.beste.filter((x) => x.sym in NAME).slice(0, 4), ...d.schlimmste.filter((x) => x.sym in NAME).slice(0, 4)].map((x) => ({ name: `${NAME[x.sym]}, ${x.tag.slice(0, 4)}`, wert: x.rendite, farbe: x.rendite > 0 ? GELB : ROSA }))} />
      <p className="note">Rendite in den zwölf Monaten nach dem Rauswurf. {d.je_aktie.tot} von {d.je_aktie.n} Aktien endeten im Totalverlust, alle vor 2010.</p>
      <h3>Wer bezahlt uns eigentlich?</h3>
      <Zahler />
      <p className="note">So viele unserer Fragen hatten einen klaren Zahler: jemanden, der einen Grund hat, uns Geld zu lassen. Was davon hielt, ist meist klein oder umständlich.</p>
    </div>
  )
}

export const artikel: Artikel = {
  idee: 'Fliegt eine Firma aus dem S&P 500, müssen alle Indexfonds sie am selben Abend verkaufen. Der Preis ist ihnen egal. Wer dann kauft, gibt ihnen Geld genau in dem Moment, in dem es sonst keiner tut. Ein besserer Grund für einen Vorteil ist schwer zu finden. Wir kaufen jeden Rauswurf seit 2001 einen Tag nach den Indexfonds und halten ihn zwölf Monate, mit allen Pleiten.',
  titel: 'Arnott, Brightman, Kalesnik, Wu (2023): Earning Alpha by Avoiding the Index Rebalancing Crowd', url: 'https://rpc.cfainstitute.org/research/financial-analysts-journal/2023/earning-alpha-by-avoiding-the-index-rebalancing-crowd',
  gegen: { label: 'Greenwood, Sammon (2025): The Disappearing Index Effect', url: 'https://www.nber.org/system/files/working_papers/w30748/w30748.pdf' },
  antwort: `Nicht mehr. Seit 2010 brachten die Rauswürfe ${pct(s.pro_jahr)} im Jahr, kleine, billige Aktien ${pct(s.iwn_pro_jahr)} und der S&P 500 ${pct(s.spy_pro_jahr)}. Gegen einen fairen Vergleich sind das ${pct(-s.alpha, 0)} im Jahr zu wenig (t = ${t2(s.t)}). Nur ${pct(j.besser_iwn, 0)} schlugen kleine, billige Aktien. Bis 2009 sah es glänzend aus, mit ${vz(f.alpha, 0)} im Jahr, aber selbst das war nicht von Zufall zu trennen (t = ${t2(f.t)}).`,
  haken: `Das Plus vor 2010 hing an wenigen Aktien, die nach dem Crash 2009 auf das Vier- bis Sechsfache stiegen. Gleichzeitig gingen ${d.je_aktie.tot} Firmen ganz unter. Mit nur rund ${num(d.im_depot, 0)} Aktien im Depot schwankt das enorm: Einmal waren ${pct(-a.rueckgang, 0)} weg. Deshalb ist der Test auch grob: Einen Vorteil von 5 % im Jahr könnte er nicht sicher erkennen. Dass es seit 2010 klar in die falsche Richtung geht, sieht er aber.`,
  folge: `In Indexfonds steckt heute viel mehr Geld als früher, nur wissen das alle. Andere stehen schon bereit, und der Kurs fällt beim Rauswurf kaum noch. Wo nichts gedrückt wird, kann sich nichts erholen. In die Fonds und ins Papierdepot kommt nichts. ${KIPPT_ZAHLER} von ${N_ZAHLER} Ideen mit einem klaren Zahler sind bei uns gekippt. Ein guter Grund reicht also nicht. Es braucht auch einen Grund, warum die Großen das Geld liegen lassen.`,
  mehr: { label: 'Zur Prämie bei Übernahmen', url: '#uebernahme' },
  kriterien: [{ text: 'Seit 2002: mehr, als Markt, Größe und Preis erklären, t ≥ 3', wert: a.t, grenze: 3, erfuellt: d.fragen[0] }, { text: 'Auch seit 2010, t ≥ 2', wert: s.t, grenze: 2, erfuellt: d.fragen[1] }], zeigt: (x) => `t = ${t2(x.wert)}`,
  hinweise: [
    'Dritter und letzter Versuch zur selben Frage, nach Nr. 50 und Nr. 51. Deshalb galt ein t-Wert von 3 statt 2.',
    `${d.gezaehlt.gekauft} Rauswürfe ließen sich kaufen. ${d.gezaehlt['am ersten Tag kein Börsenkurs mehr']} nicht, weil sie am ersten Tag danach nicht mehr an der Börse waren, etwa Washington Mutual und die Silicon Valley Bank.`,
    'Warum finden Arnott und Kollegen ein Plus? Ihr Zeitraum beginnt 1989. Bei uns kommt fast das ganze Plus aus Käufen rund um den Crash 2008 und 2009. Ohne die zehn besten Aktien war der Vorsprung auf den S&P 500 schon vor 2010 weg.',
    `Neuaufnahmen liefen auch nicht besser: Sie blieben seit 2002 ${pct(-d.aufnahmen.alle.alpha)} im Jahr hinter dem fairen Vergleich (t = ${t2(d.aufnahmen.alle.t)}). Der Unterschied zwischen Rauswurf und Aufnahme, um den es im Paper geht, war seit 2010 ${vz(d.aufnahmen.unterschied.seit_2010)} im Jahr (t = ${t2(d.aufnahmen.unterschied.t_seit_2010)}).`,
    `Auch 24, 36 oder 60 Monate halten half nicht: Seit 2010 lag das Alpha bei ${vz(v['24 Monate halten'].seit_2010.alpha)}, ${vz(v['36 Monate halten'].seit_2010.alpha)} und ${vz(v['60 Monate halten'].seit_2010.alpha)} im Jahr.`,
    'Unser erster Lauf war falsch: Zusammengelegte Aktien sahen wie Vervielfacher aus, Unisys stand mit über 4.000 % in der Liste. Ein zu grober Filter löschte danach echte Kursstürze von 2008. Beides ist behoben und in den Regeln vermerkt. Ein zweiter Agent fand dann noch drei Pleiten, die still aus der Rechnung gefallen waren: Lehman, Delphi und Dana. Alle Läufe endeten mit demselben Urteil, sein eigener auch (seit 2010 −11 % im Jahr, t = −2,56).',
    `Liste der Änderungen: fja05680/sp500 (MIT-Lizenz). Kurse aus der freien Sammlung mito0o852/OHLCV-1m bis März 2026, bei ${d.quellen.yahoo} noch lebenden Aktien mit Dividenden von Yahoo. Liegt der letzte Kurs einer verschwundenen Firma unter 2 Dollar, rechnen wir mit Totalverlust.`,
    'Von beiden Papers haben wir Zusammenfassung und Auszüge gelesen.',
  ], Bild,
}
