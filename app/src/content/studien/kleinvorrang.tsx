import d from '../../data/studien/kleinvorrang.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GRAU, ROSA, Wolke, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, alt = k.sicher.alt, neu = k.sicher.neu, alle = k.sicher.alle, faelle = d.bild.beispiele
const s2 = (x: number) => num(x, 2)
const p1 = (x: number) => pct(x, 1)
const usd = (x: number) => `${num(x, 0)} Dollar`
const abgesagt = faelle.filter((x) => x.art === 'abbruch'), plus = faelle.filter((x) => x.netto >= 0).length
const top = faelle.reduce((a, b) => (b.netto > a.netto ? b : a)), steuer = k.steuer.rendite_nach
const jahrzahl = (t: string) => Number(t.slice(0, 4)) + (Number(t.slice(5, 7)) - 0.5) / 12
const name = (x: string) => x.replace(/ (CO|CORP|INC|Inc\.|Corp\.?|Ltd\.)$/, '').toLowerCase().replace(/(^|[ -])\w/g, (c) => c.toUpperCase()).replace(/\bLtc\b/, 'LTC').replace(/\bJmp\b/, 'JMP').replace(/\bAti\b/, 'ATI').replace(/\bLlc\b/, 'LLC').replace(/,$/, '')
type K = { n: number; mittel: number; median: number; t: number }
const ZEILEN: [string, K][] = [['2001 bis 2015', alt], ['2016 bis heute', neu], ['Alle zusammen', alle], ['Ohne den besten Fall', k.ohne_besten.alle]]

function Bild() {
  return (
    <div className="bild">
      <h3>{num(faelle.length, 0)} Geschäfte, {num(abgesagt.length, 0)} Absagen</h3>
      <Zahlen liste={[['Ohne Verlust', `${num(plus, 0)} von ${num(faelle.length, 0)}`], ['Abgesagt, im Mittel', p1(k.abbruch_mittel)], ['Gewinn pro Jahr, 99 Aktien', usd(k.dollar_je_jahr)]]} />
      <Wolke label={`Rendite nach Kosten je Angebot seit 2001. ${num(plus, 0)} ohne Verlust, ${num(faelle.length - plus, 0)} mit Verlust`} x={[2001, 2027, 'Jahr', (v) => num(v, 0).replace(/\D/g, '')]} y={[-0.6, 0.6, 'Rendite nach Kosten', (v) => pct(v, 0)]}
        punkte={faelle.map((x) => ({ x: jahrzahl(x.tag), y: x.netto, name: `${name(x.firma)}.`, farbe: x.art === 'abbruch' ? ROSA : BLAU }))} />
      <p className="note">Blau: gekauft und voll bezahlt. Rosa: Die Firma hat das Angebot abgesagt. Ein Punkt liegt über dem Bild: {name(top.firma)} mit {pct(top.netto, 0)}, das sind bei 99 Aktien {usd(top.dollar)}.</p>
      <h3>Warum klein sein hilft</h3>
      <Balken zeig={p1} reihen={[{ name: 'Unter 100 Aktien, alles angenommen', wert: k.grosse.klein_median, farbe: BLAU }, { name: 'Großer Aktionär, anteilig gekürzt', wert: k.grosse.gross_median, farbe: GRAU }]} />
      <p className="note">Mittlerer Fall (Median) von {num(k.grosse.n, 0)} Angeboten, bei denen die Kürzung im Text steht. Den Großen nahm die Firma im Median nur {num(k.kuerzung.median!, 0)} % ihrer Aktien ab, den Rest konnten sie danach nur zum Börsenkurs verkaufen. Nach Kosten, über SPY.</p>
      <h3>Reicht das als Beleg?</h3>
      <div className="memotabelle" role="table" aria-label="Rendite je Angebot über SPY nach Kosten">
        <div role="row" className="kopf"><span role="columnheader">Über SPY, nach Kosten</span><span role="columnheader">Mittel</span><span role="columnheader">Median</span><span role="columnheader">t</span></div>
        {ZEILEN.map(([n, x]) => <div role="row" key={n}><span role="cell">{n} ({num(x.n, 0)})</span><span role="cell">{p1(x.mittel)}</span><span role="cell">{p1(x.median)}</span><span role="cell">{s2(x.t)}</span></div>)}
      </div>
      <p className="note">In Klammern die Zahl der Angebote. Beide Zeiträume zusammen liegen über 2. Vorher festgelegt hatten wir aber, dass jeder für sich zählt.</p>
      <h3>Was einem Ausländer bleibt</h3>
      <Balken zeig={p1} reihen={[{ name: 'Ohne Einbehalt', wert: k.steuer.rendite_ohne, farbe: BLAU }, { name: '15 % vom Erlös einbehalten', wert: steuer['15'], farbe: GRAU }, { name: '30 % vom Erlös einbehalten', wert: steuer['30'], farbe: GRAU }]} />
      <p className="note">Mittlere Rendite der bezahlten Angebote. In {pct(k.steuer.in_regel_30, 0)} der Dokumente steht ein Einbehalt von 30 % für Ausländer, und zwar vom ganzen Erlös, nicht vom Gewinn. Ob man etwas zurückbekommt, hängt vom Einzelfall ab.</p>
    </div>
  )
}

const TEXTE = ['Angebote 2001 bis 2015: Mittel über SPY nach Kosten über null, t ≥ 2', 'Angebote seit 2016: Mittel über SPY nach Kosten über null, t ≥ 2']
export const artikel: Artikel = {
  idee: 'Manche Firmen kaufen eigene Aktien nicht an der Börse zurück, sondern machen allen Aktionären ein Angebot über dem Börsenkurs. Wollen zu viele verkaufen, wird anteilig gekürzt. Oft gibt es aber eine Ausnahme: Wer weniger als 100 Aktien hat und alle anbietet, kommt ganz dran. Diesen Vorteil hat nur der Kleine, ein Fonds kann ihn nicht nutzen. Wir kaufen nach der Ankündigung 99 Aktien, und nur, wenn der Kurs samt Kosten unter dem Preis liegt, den man mindestens bekommt.',
  titel: 'Lakonishok, Vermaelen (1990): Anomalous Price Behavior Around Repurchase Tender Offers', url: 'https://ideas.repec.org/a/bla/jfinan/v45y1990i2p455-77.html',
  gegen: { label: 'Kadapakkam, Zhang, Yildirim (2021): Die Gewinne sind weg', url: 'https://ideas.repec.org/a/kap/rqfnac/v56y2021i4d10.1007_s11156-020-00935-4.html' },
  antwort: `Nach unserer Regel nein, aber knapp. ${num(plus, 0)} von ${num(faelle.length, 0)} Geschäften gingen nach Kosten ohne Verlust aus. Verloren hat man nur, wenn die Firma ihr Angebot absagte, und dann im Mittel ${num(-k.abbruch_mittel * 100, 0)} %. Diese ${num(abgesagt.length, 0)} Absagen reichen, um den Beleg zu kippen: Über SPY bleibt für 2001 bis 2015 ein t von ${s2(alt.t)}, seit 2016 von ${s2(neu.t)}. Für ein Ja brauchten wir 2.`,
  haken: `Es lohnt den Aufwand kaum. Mit höchstens 99 Aktien kommen im Schnitt ${usd(k.dollar_je_jahr)} im Jahr zusammen, im mittleren Fall ${usd(alle.dollar_median)} je Angebot. Und für Anleger außerhalb der USA kann es sogar ein Verlust werden: Viele Firmen lassen 30 % des ganzen Erlöses als Steuer einbehalten. Bleibt das Geld weg, wird aus ${p1(k.steuer.rendite_ohne)} im Mittel ${p1(steuer['30'])}.`,
  folge: 'Der Vorteil ist echt gebaut, denn man sieht genau, wer ihn bezahlt: die Firma und die gekürzten Großen. Er ist aber zu klein für ein Depot und hängt an seltenen, teuren Absagen. Für uns ist das eine Lehre: Je sicherer ein Gewinn aussieht, desto mehr zählt der eine Fall, in dem er ausfällt. In die Fonds kommt er nicht, die sind bis Ende 2027 eingefroren.',
  mehr: { label: 'Zum Vorteil am Monatsende', url: '#monatsende' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `t = ${s2(x.wert)}`,
  hinweise: [
    `Von ${num(k.gefunden, 0)} Angeboten mit Vorrang bei der SEC zählen ${num(k.gruende['zählt'], 0)}. Die anderen fallen weg, weil Preis, Kürzel oder Börsenkurs fehlen, der Ausgang unklar ist oder der Vorrang für einen neuen Käufer nicht galt.`,
    `Bei ${num(k.gruende['Aktien schon vor dem Kauf nötig'], 0)} Angeboten musste man die Aktien schon vor der Ankündigung haben. Das hatten wir in der Regel vergessen und erst nach dem ersten Lauf bemerkt. Lässt man diese und andere unmögliche Geschäfte drin, kommt 2001 bis 2015 auf t = ${s2(k.nach_wortlaut.alt.t)}, und das Urteil wäre „teils“.`,
    `Ohne Sicherheitsabstand, also jedes Angebot gekauft: ${p1(k.alle_angebote.alt.mittel)} bis 2015 (t = ${s2(k.alle_angebote.alt.t)}), ${p1(k.alle_angebote.neu.mittel)} seit 2016 (t = ${s2(k.alle_angebote.neu.t)}).`,
    `Nach Quartalen gebündelt kommt 2001 bis 2015 auf t = ${s2(alt.t_quartale)}, seit 2016 auf ${s2(neu.t_quartale)}. Gezählt wird nach der Regel der einfache Wert.`,
    'NACHRECHNUNG',
    'Texte der SEC mit festen Suchmustern gelesen, Kurse aus einer freien Sammlung von Minutenkursen, die auch verschwundene Aktien enthält. Gezeigt sind nur Renditen. Das ist keine Steuerberatung.',
  ], Bild,
}
