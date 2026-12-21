import m from '../../data/memo/cost.json'
import { aktien, type Aktie } from '../../lib/bewertung'
import { day, num, pct, usd } from '../../lib/fmt'
import { Balken, GELB, GRAU, Zahlen } from '../../parts/Bilder'
import { URTEIL } from '../aktien'

/** Langes Memo zu Costco. Regeln in REGELN.md, Abschnitt Aktien-Memo. Zahlen nur aus memo/cost.json und aktien.json. */
const a = aktien.duelle.flatMap((d) => [d.gross, d.klein]).find((x) => x.ticker === 'COST') as Aktie & { empfindlich: Record<string, number> }
const j = m.jahr, q = m.q1, b = m.bericht, g = m.gebuehr, Q = m.quellen
const plus = (x: number[]) => x[0] / x[1] - 1, vz = (x: number, d = 1) => `${x >= 0 ? '+' : '−'}${pct(Math.abs(x), d)}`
const mrd = (mio: number) => `${num(mio / 1000, 1)}\u00a0Mrd.\u00a0Dollar`
const rohmarge = (j.nettoumsatz[0] - j.warenkosten[0]) / j.nettoumsatz[0], opmarge = j.operativ[0] / j.umsatz[0], opmarge_vor = j.operativ[1] / j.umsatz[1]
const beitragsanteil = j.beitraege[0] / j.operativ[0]
const gewinn12 = j.gewinn[0] - q.gewinn[1] + q.gewinn[0], kgv = a.boersenwert / 1e6 / gewinn12
const einmal = q.einmal_eps.zoelle + q.einmal_eps.steuer_aktienloehne + q.einmal_eps.steuer_sonderdividende
const fcfMarge = a.fcf / a.umsatz, fcfRendite = a.fcf / a.boersenwert
const Z = Object.entries(a.empfindlich).sort(([x], [y]) => Number(x) - Number(y))
const billig = Z.find(([, w]) => w <= a.wachstum3 + 0.01)

/** Die Kipp-Punkte, festgeschrieben mit dem Memo am 21.12.2026 (REGELN.md). */
export const KIPP: { was: string; grenze: string; heute: string }[] = [
  { was: 'Verlängerungsrate USA und Kanada', grenze: 'unter 91,5 %', heute: pct(b.verlaengerung_usa_kanada, 1) },
  { was: 'Wachstum der zahlenden Mitglieder gegen Vorjahr', grenze: 'unter 2 %', heute: pct(plus(b.zahlende_mitglieder), 1) },
  { was: 'Vergleichbarer Umsatz ohne Benzin und Wechselkurse, ein Quartal', grenze: 'unter 4 %', heute: pct(q.vergleich_bereinigt, 1) },
  { was: 'Operative Marge über zwölf Monate', grenze: 'unter 3,5 %', heute: pct(opmarge, 2) },
  { was: 'Umsatz der letzten zwölf Monate, am 18.12.2027', grenze: a.these ? `unter ${usd(a.these.ziel12[0])}, dem vorsichtigen Pfad` : 'unter dem vorsichtigen Pfad', heute: usd(a.umsatz) },
  { was: 'Börsenwert, Teil zwei der These', grenze: `unter ${usd(a.szenarien.gut)}`, heute: usd(a.boersenwert) },
]

export function MemoCost() {
  return (
    <article className="memo">
      <section className="pad">
        <p className="zurueck"><a href="#aktien">Zurück zu den Aktien</a></p>
        <p className="kicker">Investment-Memo · Stand {day(m.stand)}</p>
        <h1>Costco: großartiges Geschäft, sehr voller Preis</h1>
        <p className="lead">Costco verdient sein Geld nicht mit dem, was es verkauft, sondern mit den Mitgliedern, die zum Einkaufen kommen. Das Geschäft ist eines der stabilsten im Handel. Der Preis der Aktie verlangt aber mehr Wachstum, als fast jede Firma dieser Größe je geschafft hat.</p>
        <div className="kasten">
          <h2>Kurz gesagt</h2>
          <ul className="punkte">
            <li><b>Das Geschäft:</b> {num(b.zahlende_mitglieder[0], 1)} Mio. zahlende Mitglieder, {pct(b.verlaengerung_usa_kanada, 1)} verlängern in den USA und Kanada. Die Beiträge entsprechen {pct(beitragsanteil, 0)} des operativen Gewinns.</li>
            <li><b>Der Preis:</b> Bei einem Börsenwert von {usd(a.boersenwert)} muss der Umsatz zehn Jahre lang um {pct(a.eingepreist!, 1)} im Jahr wachsen. Das haben nur {pct(a.geschafft!, 1)} der Firmen dieser Größe geschafft. In den letzten drei Jahren waren es {pct(a.wachstum3, 1)}.</li>
            <li><b>Unser Urteil nach der Regel:</b> {URTEIL[a.urteil][0]}. Sogar unser guter Fall liegt mit {usd(a.szenarien.gut)} unter dem Börsenwert.</li>
            <li><b>Was es ändern würde:</b> Sechs messbare Kipp-Punkte, geprüft am 18.06.2027 und 18.12.2027. Sie stehen unten und lassen sich nicht mehr ändern.</li>
          </ul>
          <p className="note">Das ist eine Analyse, keine Empfehlung.</p>
        </div>
      </section>

      <section className="pad">
        <h2>Das Geschäft</h2>
        <p>Costco betreibt {num(q.haeuser, 0)} Großmärkte, {num(q.haeuser_usa, 0)} davon in den USA und Puerto Rico. Hinein darf nur, wer Mitglied ist. Die einfache Mitgliedschaft kostet in den USA {g.gold_star[0]} Dollar im Jahr, die Executive-Mitgliedschaft {g.executive[0]} Dollar. Executive-Mitglieder bekommen 2 % ihrer Einkäufe zurück, höchstens {num(g.praemie_max[0], 0)} Dollar im Jahr.</p>
        <p>Jeder Markt führt weniger als {num(b.artikel_hoechstens, 0)} verschiedene Artikel. Wenige Artikel heißen große Mengen je Artikel, also gute Einkaufspreise. Costco gibt sie weiter: Vom Nettoumsatz bleiben nach den Warenkosten nur {pct(rohmarge, 1)} übrig. Davon gehen Löhne, Mieten und Verwaltung ab.</p>
        <p>Den Gewinn bringen die Beiträge. Im Geschäftsjahr 2026 waren es {mrd(j.beitraege[0])}, bei einem operativen Gewinn von {mrd(j.operativ[0])}. Für die Beiträge muss Costco keine Ware einkaufen. Fast jeder Dollar davon landet im Gewinn.</p>
        <Balken zeig={(x) => usd(x * 1e6)} reihen={[{ name: 'Operativer Gewinn 2026', wert: j.operativ[0], farbe: GRAU }, { name: 'Mitgliedsbeiträge 2026', wert: j.beitraege[0], farbe: GELB }]} />
        <Zahlen liste={[['Zahlende Mitglieder', `${num(b.zahlende_mitglieder[0], 1)} Mio.`], ['Verlängern, USA und Kanada', pct(b.verlaengerung_usa_kanada, 1)], ['Verlängern, weltweit', pct(b.verlaengerung_welt, 1)]]} />
        <p>Die Bindung ist der Kern der These. Wer einmal zahlt, kommt wieder, und wer wiederkommt, kauft viel ein. Die {num(b.executive, 1)} Mio. Executive-Mitglieder sind rund die Hälfte der zahlenden, machen aber {pct(b.executive_umsatzanteil, 0)} des Umsatzes. Im September 2024 hat Costco die Beiträge erhöht, für rund {g.betroffen_mio} Mio. Mitgliedschaften. Trotzdem verlängern heute {pct(b.verlaengerung_usa_kanada, 1)} in den USA und Kanada.</p>
        <p>Auch die Mitarbeiter bleiben. Costco beschäftigt {num(b.mitarbeiter, 0)} Menschen und zahlt in den USA im Schnitt rund {b.stundenlohn_usa} Dollar pro Stunde. Wer ein Jahr dabei ist, bleibt zu {pct(b.bleiben_nach_einem_jahr, 0)}.</p>
      </section>

      <section className="pad dark">
        <h2>Die Konkurrenz</h2>
        <p>Costco nennt im Geschäftsbericht {b.konkurrenz.slice(0, 4).join(', ')} sowie die Großmärkte {b.konkurrenz[4]} und {b.konkurrenz[5]}. Alle verkaufen dieselben Marken. Den Unterschied machen Preis, Auswahl und Vertrauen.</p>
        <p>Der Vorsprung kommt aus der Größe: Wer mehr Mitglieder hat, kauft mehr ein, bekommt bessere Preise und zieht noch mehr Mitglieder an. Dazu kommt die Eigenmarke Kirkland Signature, die laut Costco meist mehr Marge bringt. Online wächst Costco schnell, {vz(j.digital, 1)} im Jahr 2026. Dort trifft es aber auf Amazon und Walmart.</p>
        <p>Was wir nicht belegen können, schreiben wir nicht. Zahlen zu Marktanteilen haben wir in keiner Quelle geöffnet, die wir hier nennen würden.</p>
      </section>

      <section className="pad">
        <h2>Die Zahlen</h2>
        <div className="memotabelle" role="table" aria-label="Geschäftsjahr 2026 gegen 2025">
          <div role="row" className="kopf"><span role="columnheader">In Mio. Dollar</span><span role="columnheader">2026</span><span role="columnheader">2025</span><span role="columnheader">Plus</span></div>
          {([['Nettoumsatz', j.nettoumsatz], ['Mitgliedsbeiträge', j.beitraege], ['Operativer Gewinn', j.operativ], ['Gewinn', j.gewinn], ['Cashflow aus dem Betrieb', j.betrieb], ['Investitionen', j.investiert]] as [string, number[]][]).map(([n, x]) => <div role="row" key={n}><span role="cell">{n}</span><span role="cell">{num(x[0], 0)}</span><span role="cell">{num(x[1], 0)}</span><span role="cell">{vz(plus(x))}</span></div>)}
        </div>
        <p className="note">Geschäftsjahr bis Ende August, 52 Wochen. Quelle: Costco, Jahreszahlen vom 24.09.2026.</p>
        <p>Der Umsatz wuchs {vz(plus(j.nettoumsatz))}, ohne Benzinpreise und Wechselkurse lag das vergleichbare Plus bei {pct(j.vergleich_bereinigt, 1)}. Die operative Marge stieg von {pct(opmarge_vor, 2)} auf {pct(opmarge, 2)}. Nach den Investitionen blieben {mrd(j.betrieb[0] - j.investiert[0])} freier Cashflow.</p>
        <p>Das erste Quartal 2027 sah noch besser aus: Gewinn {vz(plus(q.gewinn))}. Davon waren aber {num(einmal, 2)} Dollar je Aktie Sondereffekte, die Costco selbst ausweist, also {pct(einmal / q.eps[0], 0)} des Gewinns: zurückgezahlte Zölle und Steuervorteile. Die Beiträge wuchsen nur noch {vz(plus(q.beitraege))}, nach {vz(plus(j.beitraege))} im ganzen Jahr 2026. Die Erhöhung von 2024 ist jetzt voll in den Zahlen.</p>
        <p>Im November 2026 hat Costco eine Sonderdividende von {q.sonderdividende_je_aktie} Dollar je Aktie beschlossen, zusammen {mrd(q.sonderdividende)}. Das waren {pct(q.sonderdividende / j.cash[0], 0)} des Cash vom Ende August. Das Eigenkapital fiel dadurch von {mrd(j.eigenkapital[0])} auf {mrd(q.eigenkapital)}. Unsere Bewertung vom {day(aktien.stand)} zieht noch das Cash vom August ab, also vor der Zahlung. Der Kurs enthält die Dividende da schon nicht mehr. Costco sieht bei uns deshalb etwas billiger aus, als es ist, um rund {pct((q.sonderdividende * 1e6) / a.boersenwert, 0)} des Börsenwerts.</p>
      </section>

      <section className="pad dark">
        <h2>Die Bewertung</h2>
        <p>Unsere Regel aus den Aktien-Duellen fragt: Wie schnell muss der Umsatz zehn Jahre lang wachsen, damit der heutige Preis stimmt? Wir verlangen {pct(a.zins, 1)} Rendite im Jahr und rechnen mit einer reifen Cashflow-Marge von {pct(a.reif, 0)}. Das ist die Untergrenze unserer Regel. Heute schafft Costco {pct(fcfMarge, 1)}, also nur die Hälfte.</p>
        <Zahlen liste={[['Eingepreistes Wachstum', `${pct(a.eingepreist!, 1)} im Jahr`], ['So viele Firmen haben das geschafft', pct(a.geschafft!, 1)], ['Kurs-Gewinn-Verhältnis', `${num(kgv, 0)}-fach`]]} />
        <p className="note">Kurs-Gewinn-Verhältnis: Börsenwert vom {day(aktien.stand)} geteilt durch den Gewinn der letzten zwölf Monate, mit den Sondereffekten. Der freie Cashflow nach Aktienlöhnen entspricht {pct(fcfRendite, 1)} des Börsenwerts.</p>
        <h3 className="gap">Drei Fälle und der Preis</h3>
        <Balken zeig={usd} reihen={[{ name: 'Vorsichtig', wert: a.szenarien.vorsichtig, farbe: GRAU }, { name: 'Mitte', wert: a.szenarien.mitte, farbe: GRAU }, { name: 'Gut', wert: a.szenarien.gut, farbe: GRAU }, { name: 'Börsenwert', wert: a.boersenwert, farbe: GELB }]} />
        <p className="note">Wert der Firma in unseren drei Fällen. Mitte: Das Wachstum startet bei {pct(a.start, 1)} und sinkt bis zum zehnten Jahr auf 2,5 %. Gut: anderthalbmal so schnell und eine Marge von {pct(a.reif * 1.25, 2)}.</p>
        <p>Selbst im guten Fall ist Costco weniger wert, als die Börse zahlt. Mit der heutigen Marge von {pct(a.gegenprobe.marge, 1)} statt {pct(a.reif, 0)} wären sogar {pct(a.gegenprobe.eingepreist!, 1)} Wachstum im Jahr nötig.</p>
        <h3 className="gap">Was du glauben musst</h3>
        <Balken zeig={(x) => pct(x, 1)} reihen={[...Z.map(([z, w]) => ({ name: `Bei ${pct(Number(z), 1)} verlangter Rendite`, wert: w, farbe: Number(z) === a.zins ? GELB : GRAU })), { name: 'Zum Vergleich: Wachstum der letzten drei Jahre', wert: a.wachstum3, farbe: 'var(--ink)' }]} />
        <p className="note">Nötiges Umsatzwachstum im Jahr, je nachdem, wie viel Rendite ein Käufer verlangt. Reife Marge immer {pct(a.reif, 0)}.</p>
        <p>{billig ? `Wer mit ${pct(Number(billig[0]), 1)} Rendite im Jahr zufrieden ist, braucht ${pct(billig[1], 1)} Wachstum. Das ist etwa das Tempo der letzten drei Jahre.` : 'Bei keiner der gerechneten Renditen reicht das Wachstum der letzten drei Jahre.'} Wer Costco heute kauft, setzt also auf eines von zwei Dingen: Die Marge steigt deutlich, oder er gibt sich mit deutlich weniger Rendite zufrieden, als wir für eine große Aktie verlangen. Beides kann gut gehen. Eine Sicherheitsmarge gibt der Preis nicht.</p>
      </section>

      <section className="pad">
        <h2>Die Risiken</h2>
        <ul className="punkte">
          <li><b>Der Preis selbst.</b> Bei einem {num(kgv, 0)}-fachen Gewinn reicht schon ein normales Kurs-Gewinn-Verhältnis, um viele Jahre Wachstum aufzuzehren, auch wenn das Geschäft gut läuft.</li>
          <li><b>Langsamere Beiträge.</b> Die Beiträge sind der Gewinn. Sie wuchsen im ersten Quartal 2027 nur noch {vz(plus(q.beitraege))}. Bis zur nächsten Erhöhung hängt alles an neuen Mitgliedern und Upgrades.</li>
          <li><b>Sondereffekte.</b> Zölle, die zurückkommen, und Steuervorteile machen die letzten Quartale besser, als sie auf Dauer sind.</li>
          <li><b>Abhängigkeit von Nordamerika.</b> Laut Geschäftsbericht hängt Costco stark an den USA und Kanada, besonders an Kalifornien.</li>
          <li><b>Löhne und Zölle.</b> Costco hat im März 2026 die oberen Lohnstufen um {b.lohnstufe_plus_maerz_2026} Dollar pro Stunde angehoben. Höhere Zölle nennt der Bericht selbst als Risiko.</li>
          <li><b>Online und Konkurrenz.</b> Der Geschäftsbericht nennt das digitale Angebot und die Konkurrenz durch andere Händler und Großmärkte als eigene Risiken.</li>
        </ul>
      </section>

      <section className="pad dark">
        <h2>Was die These kippt</h2>
        <p className="lead">Die These hat zwei Teile: Das Geschäft bleibt stark, und der Preis verlangt zu viel. Die ersten fünf Punkte prüfen Teil eins, der letzte Teil zwei. Festgeschrieben am 21.12.2026, geprüft am 18.06.2027 und 18.12.2027.</p>
        <div className="memotabelle kipp" role="table" aria-label="Kipp-Punkte">
          <div role="row" className="kopf"><span role="columnheader">Was wir messen</span><span role="columnheader">Kippt bei</span><span role="columnheader">Heute</span></div>
          {KIPP.map((k) => <div role="row" key={k.was}><span role="cell">{k.was}</span><span role="cell">{k.grenze}</span><span role="cell">{k.heute}</span></div>)}
        </div>
        <p className="note">Fällt der Börsenwert unter unseren guten Fall, ohne dass Teil eins kippt, wird aus „Viel Hoffnung“ nach unserer Regel „Ambitioniert“. Dann wäre der Preis nicht mehr das Hauptproblem.</p>
      </section>

      <section className="pad">
        <h2>Quellen</h2>
        <ul className="quellen">{Object.values(Q).map((x) => <li key={x.url}><a href={x.url}>{x.titel}</a></li>)}</ul>
        <p className="note">Bewertung aus unseren Aktien-Duellen, Stand {day(aktien.stand)}, mit Kursen von Yahoo Finance und Bilanzen der SEC. Grundrate aus The Base Rate Book von Mauboussin, Callahan und Majd (2016). Regeln für dieses Memo in REGELN.md.</p>
      </section>
    </article>
  )
}
