import d from '../../data/studien/zwillinge.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import { Zwilling } from '../../parts/Zwilling'
import type { Artikel } from '../blog'

const k = d.kennzahlen, h = k.haupt, ko = k.kontrolle, v = k.varianten.haupt, wa = k.wechsel_haupt, wc = k.wechsel_ch, hw = k.wechsel.haupt
const lindt = d.bild.beispiele['LISN.SW/LISP.SW'], schindler = d.bild.beispiele['SCHN.SW/SCHP.SW'], swatch = d.bild.beispiele['UHR.SW/UHRN.SW']
const p1 = (x: number) => pct(x, 1), p2 = (x: number) => pct(x, 2), s2 = (x: number) => num(x, 2), hundert = (x: number) => num(x * 100, 0)
const besser = (l: { mehr: number }[]) => l.filter((x) => x.mehr > 0).length
const auf = lindt.aufschlag.map((x) => Number(x[1]))
const firma = (n: string) => d.bild.firmen.haupt.find((x) => x.paar === n)!
const schlecht = d.bild.firmen.haupt.at(-1)!, platz = d.bild.firmen.haupt.findIndex((x) => x.paar === 'LISN.SW/LISP.SW') + 1
const reihe = (l: (string | number)[][]) => [100, ...l.map((x) => 100 * (1 + Number(x[1])))]
const HAND: [string, typeof lindt | typeof schindler | typeof swatch][] = [['Lindt', lindt], ['Schindler', schindler], ['Swatch', swatch]]

function Bild() {
  return (
    <div className="bild">
      <h3>Lindt: dieselbe Schokolade, zwei Preise</h3>
      <Zwilling a="Namenaktie" b="Partizipationsschein" stueck="zehn Partizipationsscheine" wochen={lindt.aufschlag as [string, number, number, number][]} wechsel={lindt.wechsel} />
      <p className="note">Eine Namenaktie entspricht nach Nennwert und Dividende zehn Partizipationsscheinen. Die Linie zeigt, wie viel mehr sie kostet. Blau: Wir halten die Aktie. Gelb: Wir halten den Schein. Das graue Band ist das Übliche der letzten 250 Tage, plus und minus 2 %. Verlässt die Linie das Band, wird am nächsten Tag gewechselt.</p>
      <h3>Aus 100 Franken wurden</h3>
      <div className="memotabelle" role="table" aria-label="Aus 100 Franken seit Januar 2011, mit Dividenden und nach Kosten">
        <div role="row" className="kopf"><span role="columnheader">Seit 2011, mit Dividenden</span><span role="columnheader">Halb und halb</span><span role="columnheader">Wechseln</span><span role="columnheader">Treffer</span></div>
        {HAND.map(([n, x]) => <div role="row" key={n}><span role="cell">{n}</span><span role="cell">{hundert(x.halb)}</span><span role="cell">{hundert(x.regel)}</span><span role="cell">{besser(x.wechsel)} von {x.wechsel.length}</span></div>)}
      </div>
      <p className="note">Nach Kosten von 0,1 % je Kauf und je Verkauf, vor Steuern. Treffer: Wechsel, die mehr brachten als halb und halb. Lindt haben wir gezeigt, weil jeder es kennt. Es ist die Nummer {platz} von {hw.firmen} Firmen, also kein typischer Fall.</p>
      <h3>Alle {hw.firmen} Firmen zusammen</h3>
      <Zahlen liste={[['Mehr pro Jahr, nach Kosten', p2(h.netto)], ['Treffer', `${num(wa.besser, 0)} von ${num(wa.zahl, 0)}`], ['Zufall, bester von 500', p2(k.zufall.max)]]} />
      <Kurve label="Vorsprung der Wechselregel gegen halb und halb nach Kosten" k={{ start: '2010-12', reihen: { alle: reihe(d.bild.linie.alle), ch: reihe(d.bild.linie.CH) } }} linien={[['alle', `${hw.firmen} Firmen`, BLAU], ['ch', 'Lindt, Schindler, Swatch', GELB]]} />
      <p className="note">Vorsprung gegen halb und halb. Seit 2022 läuft die blaue Linie fast waagrecht: Es kamen nur noch {p2(v.ab_2022.netto)} im Jahr dazu. Zufall heißt: dieselben Wechsel, {num(k.zufall.zuege, 0)} Mal auf falsche Tage verschoben, mit denselben Kosten.</p>
      <h3>Wo es klappt und wo nicht</h3>
      <Balken zeig={p2} reihen={[{ name: 'Schweiz, 3 Firmen', wert: v.land_CH.netto, farbe: GELB }, { name: 'Europa und Nordamerika', wert: h.netto, farbe: BLAU }, { name: 'Nur Paare ab 10 Mio. Euro Umsatz am Tag', wert: v.ab_10_mio.netto, farbe: GRAU }, { name: 'Als Paar-Handel mit Leerverkauf', wert: h.paarhandel.pro_jahr, farbe: GRAU }, { name: 'Brasilien und Korea', wert: ko.netto, farbe: ROSA }]} />
      <p className="note">Mehr pro Jahr, nach Kosten. Beim Paar-Handel kauft man die billige Aktie, leiht sich die teure und verkauft sie. Die Leihe kostet hier 1 % im Jahr.</p>
    </div>
  )
}

const TEXTE = ['Europa und Nordamerika seit 2011: Mehrertrag nach Kosten über null, t ≥ 2', 'Brasilien und Korea seit 2011: Mehrertrag nach Kosten über null, t ≥ 2']
export const artikel: Artikel = {
  idee: 'Manche Firmen haben zwei Aktien an der Börse, meist mit und ohne Stimmrecht. Beide hängen am selben Gewinn. Trotzdem laufen die Kurse immer wieder ein paar Prozent auseinander. Wer die Firma ohnehin halten will, kann dann in die gerade günstigere wechseln und warten, bis sich die Lücke schließt. Das Risiko bleibt dasselbe, nur die Hülle ändert sich.',
  titel: 'Schultz, Shive (2010): Mispricing of dual-class shares', url: 'https://papers.ssrn.com/abstract=1338885',
  antwort: `Teils. In Europa und Nordamerika ja: im Schnitt ${p2(h.netto)} mehr im Jahr als halb und halb, nach Kosten und ohne zusätzliches Marktrisiko (t = ${s2(h.t)}). ${num(wa.besser, 0)} von ${num(wa.zahl, 0)} Wechseln gingen auf. In Brasilien und Korea nein: dort kostete das Wechseln ${p2(-ko.netto)} im Jahr (t = ${s2(ko.t)}).`,
  haken: `Der Vorteil wird kleiner. Seit 2019 sind es ${p2(v.ab_2019.netto)} im Jahr (t = ${s2(v.ab_2019.t)}), seit 2022 im Schnitt nur noch ${p2(v.ab_2022.netto)}. Bei den meistgehandelten Paaren war schon immer wenig zu holen. Und manchmal schließt sich die Lücke nicht: Bei ${schlecht.paar === 'GEF/GEF-B' ? 'Greif, einem US-Verpackungshersteller,' : schlecht.paar} kostete die Regel ${p1(-schlecht.netto)} im Jahr, gerechnet über ${num(schlecht.monate, 0)} Monate. Wer Kursgewinne versteuern muss, zahlt bei jedem Wechsel womöglich früher Steuern.`,
  folge: `Das ist ein Vorteil für geduldige Besitzer, nicht für schnelle Händler. Ein Hedgefonds muss die teure Aktie leihen, und dann ist der Gewinn nicht mehr von Zufall zu unterscheiden (t = ${s2(h.paarhandel.t)}). Eine Familie, die Lindt oder Schindler sowieso über Jahre hält, braucht weder Kredit noch Leerverkauf. Sie muss nur ab und zu prüfen, ob sie die richtige der beiden Aktien hat. In die Fonds kommt es nicht, die sind bis Ende 2027 eingefroren.`,
  mehr: { label: 'Zum Vorteil für Kleine bei Rückkaufangeboten', url: '#kleinvorrang' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `t = ${s2(x.wert)}`,
  hinweise: [
    'Schultz und Shive fanden den Vorteil in den USA von 1993 bis 2006. Gelesen haben wir die Zusammenfassungen, nicht das ganze Paper. Ein Gegenpaper haben wir nicht geöffnet. Unsere Gegenprobe sind die Jahre danach und zwei Länder, die dort nicht vorkommen.',
    `Der Aufschlag der Lindt-Namenaktie lag seit 2011 zwischen ${p1(Math.min(...auf))} und ${p1(Math.max(...auf))}. Auch das Übliche wandert also. Deshalb vergleichen wir nur mit den letzten 250 Tagen.`,
    `In der Schweiz brachte die Regel ${p2(v.land_CH.netto)} im Jahr (t = ${s2(v.land_CH.t)}), ${num(wc.besser, 0)} von ${num(wc.zahl, 0)} Wechseln gingen auf. Drei Firmen sind wenig, und hingeschaut haben wir erst nach dem ersten Lauf. Als Beleg zählt nur die ganze Gruppe.`,
    `Andere Einstellungen: Schwelle 1 % ${p2(v.schwelle_1.netto)}, 3 % ${p2(v.schwelle_3.netto)}, 5 % ${p2(v.schwelle_5.netto)}. Fenster 125 Tage ${p2(v.fenster_125.netto)}, 500 Tage ${p2(v.fenster_500.netto)}. Zwei Tage später gehandelt ${p2(v.zwei_tage.netto)}. Ohne die beste Firma ${p2(v.ohne_beste.netto)}. Alle liegen über null.`,
    `Der Vorteil ist weg, sobald ein Handel im Schnitt mehr als ${p2(h.grenze)} kostet, bei Lindt mehr als ${p2(firma('LISN.SW/LISP.SW').grenze!)}. Wir rechnen mit 0,1 %. Bei teuren, selten gehandelten Aktien kann es mehr sein.`,
    `Je Firma wird im Schnitt ${num(hw.je_firma_und_jahr, 1)} Mal im Jahr gewechselt. ${hw.firmen_im_plus} von ${hw.firmen} Firmen liegen im Plus. Lindt allein: ${p2(firma('LISN.SW/LISP.SW').netto)} im Jahr.`,
    'Ein zweiter Agent hat unabhängig nachgerechnet, mit eigenem Code. Er kommt auf dasselbe Urteil und fast dieselben Zahlen. Drei kleine Fehler hat er gefunden, sie sind behoben und ändern das Urteil nicht (siehe Nachtrag). Sein Einwand: Der Abstand zwischen Kauf- und Verkaufskurs ist bei manchen Paaren größer als unsere Kosten.',
    'Die Liste der Paare stammt aus dem Gedächtnis, festgelegt vor jeder Rechnung. Es fehlen Firmen, die eine ihrer Aktien abgeschafft haben, und Roche, weil die Kursquelle nur eine der beiden führt. Gezeigt sind nur Verhältnisse und Renditen, keine Kurse. Das ist keine Anlage- oder Steuerberatung.',
  ], Bild,
}
