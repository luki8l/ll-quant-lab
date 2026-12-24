import d from '../../data/studien/steuerfonds.json'
import { day, num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, Glaeser, GRAU, ROSA, Zahlen } from '../../parts/Bilder'
import { Saeulen, WegUmWeihnachten } from '../../parts/Weihnacht'
import type { Artikel } from '../blog'

const k = d.kennzahlen, h = k.haupt, v = k.varianten, f = k.frisch, m = k.monate as Record<string, { mittel: number; t: number }>, j = d.bild.heute, jahre = d.bild.jahre.filter((x) => x.jahr_nr >= 2001)
const p1 = (x: number) => pct(x, 1), p2 = (x: number) => pct(x, 2), s2 = (x: number) => num(x, 2), plus = (x: number) => `${x > 0 ? '+' : ''}${pct(x, 1)}`
const MONATE = ['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'], LANG = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember']
const schlimmer = j.schlimmere_jahre.map((x) => x - 1), letzte = jahre.at(-1)!, minus = jahre.filter((x) => x.brutto < 0)

function Bild() {
  return (
    <div className="bild">
      <h3>Das V rund um Weihnachten</h3>
      <WegUmWeihnachten weg={d.bild.weg} jahre={d.bild.weg_jahre} nachMinus={d.bild.weg_nach_minus} />
      <p className="note">So viel kosten die Fonds, gemessen an dem, was in ihnen steckt. Weihnachten ist null. Im Herbst werden sie billiger, im Januar wieder teurer. Der graue Streifen ist die Haltezeit. Schlecht heißt: Die Kurse lagen vor Weihnachten im Jahr im Minus.</p>
      <h3>Was dabei herauskam</h3>
      <Zahlen liste={[['Schnitt je Januar, vor Kosten', plus(k.roh.mittel)], ['Januare im Plus', `${k.roh.plus} von ${k.roh.n}`], ['Mehr als der Vergleich, nach Kosten', plus(h.mittel)]]} />
      <Saeulen label="Rendite der Fonds von Weihnachten bis Ende Januar, je Jahr" start={jahre.length - 1} jede={5} werte={jahre.map((x) => ({ name: String(x.jahr_nr), wert: x.brutto, farbe: x.brutto < 0 ? ROSA : BLAU }))} text={(i) => { const x = jahre[i]; return `${day(x.kauf)} bis ${day(x.verkauf)}: ${plus(x.brutto)} vor Kosten mit ${x.fonds} Fonds, Vergleich ${plus(x.vergleich)}.` }} />
      <h3>Nur im Januar</h3>
      <Saeulen label="Mehrertrag derselben Regel in jedem Monat" start={0} werte={MONATE.map((n, i) => ({ name: n, wert: m[String(i + 1)].mittel, farbe: i ? GRAU : BLAU }))} text={(i) => `${LANG[i]}: ${mitPlus(m[String(i + 1)].mittel)} gegen den Vergleich, nach Kosten (t = ${s2(m[String(i + 1)].t)}).`} />
      <p className="note">Dieselbe Regel in allen Monaten: fünf Handelstage vor Monatsanfang kaufen, am Monatsende verkaufen. Kein anderer Monat liegt im Plus. Im Herbst verliert man sogar, da läuft der Ausverkauf.</p>
      <h3>So sieht es heute aus</h3>
      <Glaeser liste={[{ name: 'Abschlag, üblich in den letzten 250 Tagen', stand: Math.min(1, -j.abschlag_jahr / .1), wert: pct(-j.abschlag_jahr, 1), farbe: GRAU }, { name: `Abschlag am ${day(j.stand)}`, stand: Math.min(1, -j.abschlag / .1), wert: pct(-j.abschlag, 1), farbe: ROSA }]} />
      <p className="note">Der Abschlag sagt, wie viel billiger ein Fonds an der Börse ist als sein Inhalt. Volles Glas: 10 %. {j.im_minus} von {j.fonds.length} Fonds stehen 2026 im Minus, im Schnitt {p1(-j.jahr_mittel)} ohne Ausschüttungen. Schlimmer war es nur {schlimmer.slice(0, -1).join(', ')} und {schlimmer.at(-1)}.</p>
      <h3>Hält es, wenn man daran dreht?</h3>
      <Balken zeig={p2} reihen={[{ name: 'Unsere Regel', wert: h.mittel, farbe: BLAU }, { name: 'Ohne das beste Jahr', wert: k.ohne_bestes.mittel, farbe: GRAU }, { name: 'Doppelte Kosten', wert: v.doppelte_kosten.mittel, farbe: GRAU }, { name: 'Zehn Tage früher kaufen', wert: v.zehn_tage_frueher.mittel, farbe: GRAU }, { name: 'Nur die Verlierer des Jahres', wert: k.nur_verlierer.mittel, farbe: GELB }, { name: 'Nach Jahren im Minus', wert: k.kursverlust.nach_minus.mittel, farbe: GELB }, { name: 'Nur seit 2020', wert: f.mittel, farbe: ROSA }]} />
      <p className="note">Mehr je Januar als der Vergleich, nach Kosten.</p>
    </div>
  )
}
const mitPlus = (x: number) => `${x > 0 ? '+' : ''}${pct(x, 2)}`

const TEXTE = ['26 Januare seit 2001: mehr als der Vergleich nach Kosten, t ≥ 2', 'Die Verlierer des Jahres schlagen die Gewinner, t ≥ 2', 'Die sieben Januare seit 2020: im Schnitt über null, mindestens fünf im Plus']
export const artikel: Artikel = {
  idee: 'Amerikaner verkaufen im Dezember gern, was im Minus steht. Der Verlust senkt ihre Steuer. Besonders trifft es börsengehandelte Fonds für Kommunalanleihen: Sie gehören fast nur Privatleuten, die auf Steuern achten. Der Preis fällt dann unter den Wert dessen, was im Fonds steckt. Wir kaufen am letzten Handelstag vor Weihnachten und verkaufen Ende Januar.',
  titel: 'Starks, Yong, Zheng (2006): Tax-Loss Selling and the January Effect', url: 'https://www.bus.umich.edu/pdf/mitsui/workshopdocs/ZhengJanuaryEffect.pdf',
  gegen: { label: 'Carrion, Zhang (2024): derselbe Effekt, 19 Jahre später', url: 'https://bondcasebriefs.com/wp-content/uploads/2021/08/SSRN-id3907044.pdf' },
  antwort: `Ja. In ${h.n} Januaren brachten die Fonds im Schnitt ${p1(k.roh.mittel)}, ${k.roh.plus} Mal gab es ein Plus. Nach Kosten waren das ${p2(h.mittel)} mehr als Kommunalanleihen mit demselben Hebel (t = ${s2(h.t)}). Den größten Sprung machten die Verlierer des Jahres. In keinem anderen Monat funktioniert es.`,
  haken: `Seit 2020 ist der Vorsprung dünn: ${f.plus} von ${f.n} Januaren im Plus, im Schnitt aber nur ${p2(f.mittel)}. Schuld ist vor allem Januar 2022, als die Zinsen sprangen und die Fonds ${p1(-jahre.find((x) => x.jahr_nr === 2022)!.brutto)} verloren. Diese Fonds arbeiten mit Kredit, das trifft sie doppelt. ${pct(h.bestes / (h.n * h.mittel), 0)} des Vorsprungs stammen allein aus Januar 2009, nach der Finanzkrise. Und geheim ist das Ganze nicht, darüber schreiben jedes Jahr US-Magazine.`,
  folge: 'Die Liste für dieses Weihnachten liegt seit heute fest im Repo, bevor die Börse schließt. Ende Januar 2027 rechnen wir ab, egal wie es ausgeht. In die Fonds kommt es nicht, die sind bis Ende 2027 eingefroren. Für Privatanleger in Österreich lohnt es sich kaum: Wer einen Fonds ohne Steuermeldung am 31. Dezember hält, zahlt pauschal mindestens 2,75 % seines Werts an Steuer. Das ist mehr als der ganze Vorsprung.',
  mehr: { label: 'Zum Vorteil für geduldige Besitzer', url: '#zwillinge' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.text === TEXTE[2] ? `${num(x.wert, 0)} von ${f.n}, im Schnitt ${p2(f.mittel)}` : `t = ${s2(x.wert)}`),
  hinweise: [
    'Es war einer von drei Versuchen rund um Weihnachten. Die Zwillingsaktien (Nr. 44) und der WM-Trade (Nr. 46) sind die beiden anderen.',
    `Der Vergleich ist 1,6-mal ein offener Fonds für lange Kommunalanleihen (VWLTX) minus 0,6-mal Geldmarkt, weil die Fonds meist rund 38 % Kredit nutzen. Ohne diesen Abzug wäre der Vorsprung ${p2(v.vergleich_ohne_hebel.mittel)}.`,
    `Der Preis stieg im Januar im Schnitt ${p2(k.abschlag.mittel)} stärker als das Fondsvermögen (t = ${s2(k.abschlag.t)}, ab 2002). Der Gewinn kommt also aus dem schrumpfenden Abschlag, nicht aus den Anleihen.`,
    `Bei ${d.fonds.uebrige} anderen börsengehandelten Fonds (Aktien, Hochzins und so weiter) waren es ${p2(k.uebrige.mittel)} (t = ${s2(k.uebrige.t)}).`,
    `${minus.length} Januare endeten im Minus: ${minus.map((x) => `${x.jahr_nr} mit ${p1(x.brutto)}`).join(', ')}. Zuletzt, im Januar ${letzte.jahr_nr}, waren es ${plus(letzte.brutto)}.`,
    `Zehn der ${h.n + k.vor_2001.n} Jahre liegen vor 2001 und stecken schon im Original. Dort waren es ${p2(k.vor_2001.mittel)} mehr als der Vergleich.`,
    'Yahoo führt nur Fonds, die es noch gibt. Von 180 Kürzeln haben 68 Kurse. Hätten die fehlenden gar keinen Vorteil gehabt, blieben 0,55 % übrig. Zwölf Kürzel gehören heute anderen Firmen, etwa dem Autobauer NIO. Sie sind entfernt.',
    `Ein zweiter Agent hat unabhängig nachgerechnet, mit eigenem Code. Er kommt auf dieselben Zahlen und dasselbe Urteil. Sein Einwand: Frage 3 ist knapp bestanden. Rechnet man mit Hebel 2 statt 1,6, sinkt der Vorsprung über alle Jahre auf ${p2(v.hebel_2.mittel)} (t = ${s2(v.hebel_2.t)}), und seit 2020 bliebe nichts übrig.`,
    'Die Fonds sind klein. Im Median werden rund eine Million Dollar am Tag gehandelt. Mit großen Beträgen bewegt man den Kurs selbst.',
    'Das ist eine Rückrechnung, keine Anlage- oder Steuerberatung und keine Empfehlung, diese Fonds zu kaufen.',
  ], Bild,
}
