import b from '../data/bilanz.json'
import { EINTRAEGE, urteilVon } from '../content/blog'
import { FUNDS } from '../content/funds'
import { aktien } from '../lib/bewertung'
import { pct } from '../lib/fmt'
import { TEXTE } from '../content/krisen'
import { Glaeser, GELB, GRUEN, ROSA, Zahlen } from '../parts/Bilder'

/** Projekt-Seite: was hier gebaut wurde und wie gearbeitet wird. Zahlen kommen aus denselben Dateien wie die App. */
const zahl = (v: string) => EINTRAEGE.filter((e) => urteilVon(e.id) === v).length
const N = EINTRAEGE.length, HAELT = zahl('haelt'), TEILS = zahl('teils'), KIPPT = zahl('kippt')

const SCHRITTE: [string, string][] = [
  ['Regel zuerst', 'Bevor eine einzige Rendite gerechnet wird, stehen Frage, Test und Urteilsregel in einer Datei, die versioniert und hochgeladen wird. Wer die Ergebnisse schon kannte, schreibt das dazu.'],
  ['Neue Daten', 'Ein Paper wird auf Jahre geprüft, die es nicht kannte, meist die Zeit nach der Veröffentlichung. Gerechnet wird auf Servern von GitHub mit öffentlich zugänglichen Daten, nicht auf dem eigenen Rechner.'],
  ['Zweite Rechnung', 'Ein zweiter KI-Agent baut die Studien mit eigenem Code nach. Er sieht nur die Regeln, nicht unser Ergebnis. Erst wenn beide übereinstimmen, geht die Studie online.'],
  ['Urteil nach Regel', 'Hält, Teils oder Kippt, so wie es vorher festgelegt war, auch wenn das Ergebnis enttäuscht. Was danach geändert wird, steht offen als Nachtrag daneben.'],
  ['Nichts löschen', 'Die Fonds schreiben regelmäßig in ein Journal, die Aktien-Thesen und Zielzonen sind eingefroren. Diese Dateien werden nie geändert. So lässt sich später ehrlich nachzählen.'],
]

const STUECKE: [string, string, string][] = [
  ['#papers', 'Hält die Idee?', `${N} nachgebaute Fragen zum Selbst-Tippen, mit der Bilanz über alle Versprechen.`],
  ['#papierdepot', 'Papierdepot', 'Die zwei kleinen Vorteile, die unsere Tests überlebt haben, laufen vorwärts mit. Jede Entscheidung wird vor dem Ergebnis eingefroren.'],
  ['#fonds', 'Vier Modellfonds', `${FUNDS.map((f) => f.name).join(', ')}. Eingefroren bis Ende 2027, mit Vorwärts-Test im Journal.`],
  ['#krisen', 'Krisen-Simulator', `${Object.keys(TEXTE).length} Krisen seit 1929 durchspielen, mit einem Knopf zum Aussteigen.`],
  ['#entnahme', 'Entnahme-Rechner', 'Wie viel eine Familie jedes Jahr entnehmen kann, geprüft an jedem Startmonat seit 1926.'],
  ['#aktien', 'Aktien-Duelle', `${aktien.duelle.length * 2} Aktien in ${aktien.duelle.length} Branchen: Wie viel Wachstum steckt im Preis?`],
  ['#fallstudie', 'Fallstudie Familie Berger', 'Eine erfundene Familie, echte Daten seit 1926: Ziele, sechs Mixe, eine Anlagerichtlinie und ein ehrlicher Zielkonflikt.'],
  ['#loesung', 'Die Lösung für Familie Berger', 'Ein Notausgang für den Crash, jeder mögliche Mix durchgerechnet und am Ende eine Richtlinie nur mit kaufbaren Anlagen.'],
  ['#memo-cost', 'Memo: Costco', 'Geschäft, Konkurrenz, Bewertung, Risiken und sechs Kipp-Punkte, die sich nicht mehr ändern lassen.'],
]

export function Projekt() {
  return (
    <div className="projekt">
      <section className="pad">
        <h1>Wie dieses Labor arbeitet</h1>
        <p className="lead">LL Quant Lab ist ein Labor für Portfolio-Management. Wir bauen bekannte Finanzpapers nach, prüfen sie auf Daten, die sie nicht kannten, und zeigen jedes Ergebnis, auch die schlechten. Das Ziel ist nicht, einen Trick zu verkaufen, sondern sauber zu prüfen, was wirklich trägt.</p>
        <Zahlen liste={[['Nachgebaute Fragen', String(N)], ['Davon gehalten', String(HAELT)], ['Teils', String(TEILS)], ['Gekippt', String(KIPPT)]]} />
        <Glaeser liste={[{ name: 'Hält', stand: HAELT / N, wert: pct(HAELT / N, 0), farbe: GRUEN }, { name: 'Teils', stand: TEILS / N, wert: pct(TEILS / N, 0), farbe: GELB }, { name: 'Kippt', stand: KIPPT / N, wert: pct(KIPPT / N, 0), farbe: ROSA }]} />
        <p className="note">Anteil der Urteile über alle Fragen im Labor. Die meisten Ideen aus Papers halten auf neuen Daten nicht. Das ist kein Fehler, sondern das wichtigste Ergebnis.</p>
      </section>

      <section className="pad dark">
        <h2>So wird gearbeitet</h2>
        <ol className="schritte">{SCHRITTE.map(([t, x], i) => <li key={t}><b>{i + 1}</b><span><strong>{t}</strong>{x}</span></li>)}</ol>
      </section>

      <section className="pad">
        <h2>Was dabei herauskam</h2>
        <p className="lead">Für {b.zeilen.length} Strategien kennen wir die Zahl aus dem Paper. Vor Kosten blieb bei uns im Mittel {pct(b.median_rest, 0)} davon übrig. Bei {b.verfall_signale} Aktien-Signalen aus der ersten Frage waren es {pct(b.verfall_rest, 0)}. Nach Kosten waren nur {b.nach_kosten_plus} von {b.zeilen.length} im Plus.</p>
        <p>Ein veröffentlichter Vorteil ist also selten erfunden, aber meist zu zwei Dritteln weg, wenn man ihn nachbaut. Den Rest fressen oft Handelskosten und Leihgebühren. Für ein Vermögen, das Jahrzehnte halten soll, heißt das: wenig handeln, Kosten ernst nehmen und jedem Rücktest misstrauen.</p>
        <p className="memolink"><a href="#papers">Zur Bilanz auf der Papers-Seite</a></p>
      </section>

      <section className="pad">
        <h2>Die Stücke</h2>
        <ul className="stuecke">{STUECKE.map(([h, t, x]) => <li key={h}><a href={h}><strong>{t}</strong><span>{x}</span></a></li>)}</ul>
      </section>

      <section className="pad">
        <h2>Ehrlich gesagt</h2>
        <ul className="punkte">
          <li>Gebaut mit Claude, einer KI von Anthropic. Lukas gibt die Richtung vor und entscheidet, Claude schlägt Papers vor, schreibt den Code und rechnet.</li>
          <li>Die Fonds sind simuliert. Vor dem ersten Eintrag im Journal ist alles ein Rücktest, und Rücktests sehen fast immer zu gut aus.</li>
          <li>Viele Daten sind nur US-Daten. Steuern fehlen überall.</li>
          <li>Nichts hier ist eine Anlageberatung.</li>
        </ul>
        <h3 className="gap">Technik</h3>
        <p>Die App ist in React und TypeScript gebaut, die Rechnungen in Python. GitHub Actions lädt die Daten und rechnet regelmäßig neu. Jede Zahl in einem Text kommt aus einer Ergebnisdatei, nichts ist abgetippt. Daten unter anderem von Yahoo Finance, der SEC, der FINRA, Robert Shiller, Ken French und Open Source Asset Pricing.</p>
      </section>
    </div>
  )
}
