import { useEffect, useMemo, useRef, useState } from 'react'
import t1 from '../data/fallstudie.json'
import t2 from '../data/loesung.json'
import t3 from '../data/preis.json'
import kb from '../data/kaufbar.json'
import { familie as rf, urteil as rUrteil } from '../data/studien/ratsche.json'
import { num, pct, usd } from '../lib/fmt'
import { Glaeser, GRAU, Wahl, Zahlen } from '../parts/Bilder'

/** Familien-Fallstudie, Teil 2 und 3. Regeln in REGELN.md, Zahlen aus lab/loesung.py und lab/preis.py. Die Familie ist erfunden. */
const f = t1.familie, GRENZE = f.grenze * 100, ANL = ['aktien', 'staat', 'gold', 'rohstoffe', 'cash'] as const
const WORT = { aktien: 'Aktien', staat: 'Staatsanleihen', gold: 'Gold', rohstoffe: 'Rohstoffe', cash: 'Cash' }
const mixText = (m: number[]) => m.map((x, i) => [x, ANL[i]] as const).filter(([x]) => x).map(([x, a]) => `${x}\u00a0% ${WORT[a]}`).join(', ')
const p1 = (x: number) => (x === 1 ? '100\u00a0%' : pct(x, 1))
const tief = (x: number) => num(Math.floor(x), 0)
const dollar = (x: number) => (Math.abs(x) < 1e6 ? `${num(x, 0)}\u00a0Dollar` : usd(x))
const H = t2.haupt, OHNE = t1.kandidaten, MIT = H.kandidaten, sieger = MIT.find((x) => x.name === H.sieger)!, nm = t2.vergleich.naechster_monat.kandidaten
type Punkt = { satz: number; ziel1: number; ziel2: number; beide: number; bestes_tief: number; mix: number[]; filter: boolean }
const nurZiel1 = (g: { ziel1: number }[]) => g.filter((x) => x.ziel1 > 0) as Punkt[]
const G = nurZiel1(t3.grenze), GA = G, GK = nurZiel1(kb.haupt.grenze), beiSatz = (L: Punkt[], s: number) => L.find((g) => Math.abs(g.satz - s) < 1e-9)
const g3 = beiSatz(G, f.satz)!, P1 = t3.preis1, P2 = t3.preis2, P3 = t3.preis3
const KH = kb.haupt, KS = kb.streng, KP1 = KH.preis1, KP2 = KH.preis2, KP3 = KH.preis3, SP1 = KS.preis1, SP2 = KS.preis2, SP3 = KS.preis3
const kPuffer = KP1 ? GK.filter((g) => g.satz < KP1.satz - 1e-9).sort((a, b) => b.satz - a.satz)[0] : undefined
const gleich = (a: number[], b: number[]) => a.every((x, i) => x === b[i])
const nachP1 = G.filter((g) => g.satz < P1.satz - 1e-9).sort((a, b) => b.satz - a.satz).slice(0, 2)
const mitFilter = G.filter((g) => g.filter), ohneFilter = G.filter((g) => !g.filter)
const filterSchwelle = mitFilter.length && ohneFilter.length && Math.max(...mitFilter.map((g) => g.satz)) < Math.min(...ohneFilter.map((g) => g.satz)) ? Math.max(...mitFilter.map((g) => g.satz)) : null
const proHunderttausend = (P1.krisentief - g3.bestes_tief) / (((f.satz - P1.satz) * f.vermoegen) / 1e5)

export function Loesung() {
  return (
    <article className="fallstudie loesung">
      <section className="pad">
        <p className="kicker">Fallstudie · Teil 2 bis 5 · Familie erfunden, Zahlen echt</p>
        <h1>Die Lösung für Familie Berger</h1>
        <p className="lead">In <a href="#fallstudie">Teil 1</a> hat kein Mix alle drei Ziele geschafft. Hier gehen wir das Problem zweimal an: erst mit einem Notausgang für den Crash, dann mit jedem Mix, den es gibt. Am Ende steht keine Wunderformel, sondern der genaue Preis, den die Familie zahlen muss.</p>
        <Zahlen liste={[['Varianten gerechnet', num(t3.varianten, 0)], [`Mit Ziel 1 und 2 bei ${pct(f.satz, 1)}`, num(t3.beide_bei_3, 0)], ['Höchste Entnahme mit kaufbaren Anlagen', KP1 ? pct(KP1.satz, 1) : 'keine']]} />
        <p className="note">Die Ziele aus Teil 1 bleiben: Das Geld reicht {f.jahre} Jahre in jedem Startmonat seit 1926 (Ziel 1), der Depotauszug fällt in keiner Krise unter {num(GRENZE, 0)} von 100 (Ziel 2), und möglichst oft bleibt die Kaufkraft für die Kinder erhalten (Ziel 3). Alle Regeln standen fest, bevor gerechnet wurde.</p>
      </section>

      <section className="pad dark">
        <p className="kicker">Idee 1</p>
        <h2>Ein Notausgang für den Crash</h2>
        <p className="lead">Alles scheitert an 1929. Also setzen wir beim Absturz selbst an. Fällt der Aktienmarkt unter seinen Schnitt der letzten {H.monate} Monate, geht der Aktienteil in Cash. Steigt er wieder darüber, geht er zurück. Diese Regel nach Faber (2007) steckt schon in unseren Fonds Preserve und Core.</p>
        <Absturz />
        <div className="memotabelle kandidaten" role="table" aria-label="Sechs Mixe ohne und mit Notausgang">
          <div role="row" className="kopf"><span role="columnheader">Mix</span><span role="columnheader">1929</span><span role="columnheader">Reicht</span><span role="columnheader">Ziele</span></div>
          {MIT.map((x, i) => <div role="row" key={x.name} className={x.name === sieger.name ? 'sieger' : undefined}><span role="cell"><b>{x.name}</b></span><span role="cell">{tief(OHNE[i].krisen['1929'].tief)} → <b>{tief(x.krisen['1929'].tief)}</b></span><span role="cell">{p1(OHNE[i].reicht)} → <b>{p1(x.reicht)}</b></span><span role="cell">{x.ziel1 ? '1' : ''}{x.ziel1 && x.ziel2 ? ' und ' : ''}{x.ziel2 ? '2' : ''}{!x.ziel1 && !x.ziel2 ? 'keins' : ''}</span></div>)}
        </div>
        <p className="note">1929: tiefster Depotauszug in den ersten fünf Jahren, 100 am Start, abgerundet. Reicht: Anteil der Startmonate, in denen das Geld {f.jahre} Jahre gereicht hat. Links ohne, rechts mit Notausgang.</p>
        <div className="kasten">
          <h3>Was die Regel sagt</h3>
          <p>{t2.geloest ? `Gelöst: ${sieger.name} schafft mit Notausgang die ersten beiden Ziele.` : `Nicht gelöst. Der Notausgang fängt 1929 viel ab, bei ${sieger.name} hält sogar die Schmerzgrenze. Dafür reicht das Geld bei keinem Mix mehr in jedem Startmonat. Nach der Regel gewinnt ${sieger.name}: Das Geld reicht dort nur in ${p1(sieger.reicht)} der Starts.`}</p>
          <p>Warum? Der Notausgang springt erst an, wenn der Kurs schon gefallen ist, und er kommt erst zurück, wenn der Kurs schon gestiegen ist. Der Aktienteil liegt in {pct(H.cash_anteil, 0)} aller Monate in Cash und wechselt {num(H.wechsel_pro_jahr, 1)} Mal im Jahr. Vor 1934 brachte Cash in den Daten keine Zinsen. Die Rendite, die dabei verloren geht, fehlt der Familie für ihre Entnahme.</p>
        </div>
        <p className="note">Ehrlich gerechnet: Die Aktienkurse in den Daten sind Monatsmittel. Deshalb wirkt ein Signal erst im übernächsten Monat. Ließe man es schon im nächsten Monat wirken, sähe es viel besser aus: Dann reicht das Geld mit {nm.filter((x) => x.ziel1).map((x) => x.name).join(' und ') || 'keinem Mix'} immer. Das wäre aber ein Vorteil, den es im echten Handel nicht gab.</p>
      </section>

      <section className="pad">
        <p className="kicker">Idee 2</p>
        <h2>Jeden Mix durchrechnen</h2>
        <p className="lead">Aktien, Staatsanleihen, Gold, Rohstoffe und Cash in Schritten von zehn Prozent: Das sind {num(t3.varianten / 2, 0)} Mixe, jeweils ohne und mit Notausgang. Jeder Punkt ist eine Variante.</p>
        <Landkarte />
        <p>{num(t3.ziel1_bei_3, 0)} Varianten reichen immer, sie liegen ganz oben. {num(t3.ziel2_bei_3, 0)} halten die Schmerzgrenze, sie liegen rechts der Linie. Beides zugleich: {t3.beide_bei_3 ? num(t3.beide_bei_3, 0) : 'keine einzige'}. {t3.geloest_bei_3 ? '' : `Die Ecke rechts oben bleibt leer. Mit ${pct(f.satz, 1)} Entnahme geht es in dieser Geschichte nicht, egal wie man mischt.`}</p>
        <p>Das ist kein schlechtes Ergebnis, sondern ein klares. Jetzt kann man die Frage stellen, die ein Family Office wirklich stellt: Was kostet es, in die Ecke zu kommen?</p>
      </section>

      <section className="pad dark">
        <p className="kicker">Der Regler der Familie</p>
        <h2>Einkommen gegen Ruhe</h2>
        <p className="lead">Für jeden Entnahmesatz suchen wir unter allen Varianten, bei denen das Geld immer reicht, die mit dem besten schlimmsten Stand. Schieb den Regler und sieh, wie das eine Glas sich leert, während das andere voller wird.</p>
        <Grenze />
        <p>Bei {pct(f.satz, 1)} fällt das Depot im besten Fall auf {tief(g3.bestes_tief)}. Erst bei {pct(P1.satz, 1)} hält die Schmerzgrenze. Im Schnitt bringen 100.000 Dollar weniger Entnahme im Jahr gut {num(Math.floor(proHunderttausend), 0)} Punkte mehr Halt im schlimmsten Crash.</p>
        {filterSchwelle != null && <p>Und der Notausgang? Bis {pct(filterSchwelle, 1)} Entnahme steckt er im besten Mix immer drin, darüber nie. Er lohnt sich nur, wenn die Familie wenig braucht. Wer viel entnimmt, braucht jede Rendite und kann sich die Fehlalarme nicht leisten.</p>}
        <p className="note">Das ist eine Suche über die Geschichte seit 1926, kein Test auf neuen Daten. Was sie findet, hätte funktioniert. Ob es wieder funktioniert, weiß niemand.</p>
      </section>

      <section className="pad">
        <h2>Drei Preise, eine Wahl</h2>
        <p className="lead">Diese drei Wege standen vorher fest. Wir haben für jeden ausgerechnet, was er kostet.</p>
        <ul className="stuecke optionen preise">
          {P1 && <li><div><small>Preis 1</small><strong>Weniger entnehmen: {pct(P1.satz, 1)}</strong><span>{dollar(P1.satz * f.vermoegen)} statt {dollar(f.bedarf)} im ersten Jahr. Mix: {mixText(P1.mix)}, {P1.filter ? 'mit' : 'ohne'} Notausgang. Das Geld reicht immer, 1929 fällt der Auszug auf {num(P1.krisentief, 1)}, knapp über der Grenze. In {pct(P1.erhalten, 0)} der Starts bleibt die Kaufkraft erhalten.</span><span className="haken">{P1.anzahl === 1 ? 'Aber: Nur eine einzige von' : `Aber: Nur ${num(P1.anzahl, 0)} von`} {num(t3.varianten, 0)} Varianten schafft das. Das ist zu knapp, um sich darauf zu verlassen.{nachP1.length ? ` Mit ${nachP1.map((g) => `${pct(g.satz, 1)} sind es ${num(g.beide, 0)}`).join(', mit ')}.` : ''}</span></div></li>}
          {P2 && <li><div><small>Preis 2</small><strong>Mehr aushalten: {tief(P2.krisentief)} statt {num(GRENZE, 0)}</strong><span>Die {pct(f.satz, 1)} bleiben. Mix: {mixText(P2.mix)}, {P2.filter ? 'mit' : 'ohne'} Notausgang. Das Geld reicht immer, in {pct(P2.erhalten, 0)} der Starts bleibt die Kaufkraft erhalten.</span><span className="haken">Dafür muss die Familie einen Depotauszug von {tief(P2.krisentief)} von 100 ertragen, ohne zu verkaufen. Wie 1929.</span></div></li>}
          <li><div><small>Preis 3</small><strong>Billiger anlegen: {pct(P3.kosten, 1)} statt {pct(f.kosten, 1)}</strong><span>{P3.geloest ? `Das reicht: Mit ${mixText(P3.mix)} schafft die Familie beide Ziele.` : `Hilft, reicht aber nicht. Mit weniger Kosten fällt der beste Mix 1929 auf ${tief(P3.krisentief)} statt ${tief(g3.bestes_tief)}.`}</span><span className="haken">Trotzdem gehört es in jede Variante: Weniger Kosten nehmen der Familie weder Einkommen noch Ruhe.</span></div></li>
        </ul>
        <Glaeser liste={[...(P1 ? [{ name: 'Preis 1', stand: P1.erhalten, wert: pct(P1.erhalten, 0), farbe: GRAU }] : []), ...(P2 ? [{ name: 'Preis 2', stand: P2.erhalten, wert: pct(P2.erhalten, 0), farbe: GRAU }] : []), { name: 'Preis 3', stand: P3.erhalten, wert: pct(P3.erhalten, 0), farbe: GRAU }]} />
        <p className="note">Gläser: wie oft nach {f.jahre} Jahren für die Kinder noch die Kaufkraft vom Start da ist (Ziel 3).</p>
      </section>

      <section className="pad dark">
        <p className="kicker">Teil 4</p>
        <h2>Nur mit Anlagen, die man kaufen konnte</h2>
        <p className="lead">Die Gegenrechnung hat einen Haken gefunden: In allen drei Mixen oben stecken Rohstoffe. In unseren Daten sind das reine Preise, so konnte man sie nicht kaufen. Also das Ganze noch einmal ohne, und zur Sicherheit auch noch ohne Gold.</p>
        <div className="memotabelle kaufbar" role="table" aria-label="Die drei Preise mit allen Anlagen, ohne Rohstoffe und ohne Rohstoffe und Gold">
          <div role="row" className="kopf"><span role="columnheader">Preis</span><span role="columnheader">Alle</span><span role="columnheader">Ohne Rohst.</span><span role="columnheader">Ohne Gold</span></div>
          <div role="row"><span role="cell"><b>1</b> Höchste Entnahme</span>{[P1, KP1, SP1].map((x, i) => <span role="cell" key={i}>{x ? <><b>{pct(x.satz, 1)}</b><small>{num(x.anzahl, 0)} {x.anzahl === 1 ? 'Variante' : 'Varianten'}</small></> : 'keine'}</span>)}</div>
          <div role="row"><span role="cell"><b>2</b> Aushalten bei {pct(f.satz, 1)}</span>{[P2, KP2, SP2].map((x, i) => <span role="cell" key={i}><b>{tief(x.krisentief)}</b></span>)}</div>
          <div role="row"><span role="cell"><b>3</b> Mit {pct(P3.kosten, 1)} Kosten</span>{[P3, KP3, SP3].map((x, i) => <span role="cell" key={i}>{x.geloest ? 'gelöst' : <><b>{tief(x.krisentief)}</b><small>nicht gelöst</small></>}</span>)}</div>
        </div>
        <p className="note">Preis 1: höchster Satz, bei dem das Geld immer reicht und die Schmerzgrenze hält, darunter die Zahl der Varianten, die das schaffen. Preis 2 und 3: bester schlimmster Stand, wenn das Geld immer reichen soll. „Ohne Gold“ heißt ohne Rohstoffe und ohne Gold. {num(KH.varianten, 0)} und {num(KS.varianten, 0)} Varianten.</p>
        {KP1 && <p>{KP1.satz < P1.satz - 1e-9 ? `Ohne Rohstoffe kostet Variante A einen Hauch mehr: ${pct(KP1.satz, 1)} statt ${pct(P1.satz, 1)}.` : `Ohne Rohstoffe bleibt Preis 1 bei ${pct(KP1.satz, 1)}.`} Dafür steht sie viel fester: {num(KP1.anzahl, 0)} Varianten schaffen beide Ziele statt {P1.anzahl === 1 ? 'einer einzigen' : num(P1.anzahl, 0)}, und der schlimmste Stand liegt mit {num(KP1.krisentief, 1)} weiter über der Grenze als die {num(P1.krisentief, 1)} oben.{SP1 && Math.abs(SP1.satz - KP1.satz) < 1e-9 ? ` Selbst ohne Gold bleibt es bei ${pct(SP1.satz, 1)}, mit dem einfachsten Mix von allen: ${mixText(SP1.mix)}, Aktienteil ${SP1.filter ? 'mit' : 'ohne'} Notausgang.` : ''}</p>}
        <p>{KP2.krisentief < P2.krisentief ? `Wer bei ${pct(f.satz, 1)} bleiben will, muss ohne Rohstoffe sogar mehr aushalten: ${tief(KP2.krisentief)} statt ${tief(P2.krisentief)}.` : `Wer bei ${pct(f.satz, 1)} bleiben will, muss ohne Rohstoffe ${tief(KP2.krisentief)} aushalten.`} Billiger anlegen löst es auch hier nicht.</p>
        <p>Gold ist ein Grenzfall. Bis 1934 hatte es einen festen amtlichen Preis und brachte in der Krise so viel wie Cash ohne Zinsen, nämlich nichts{Math.abs(KP2.krisentief - SP2.krisentief) < 1e-6 ? '. Deshalb ist Preis 2 mit und ohne Gold genau gleich' : ''}. Dann hob die Regierung den Preis von 20,67 auf 35 Dollar. Diesen Sprung konnten US-Bürger nicht mitnehmen, denn sie durften ab 1933 kein Anlagegold halten.</p>
      </section>

      <section className="pad">
        <p className="kicker">Teil 5</p>
        <h2>Und eine Ausgabe, die nie gekürzt wird?</h2>
        <p className="lead">Dybvig (1999) schlägt vor, die Ausgabe nie zu kürzen. Ein Teil des Depots liegt sicher und bezahlt sie, nur der Rest liegt in Aktien. Wir haben das als eigene Studie nachgebaut{rUrteil === 'kippt' ? ', und sie kippt' : ''}.</p>
        <p>{rf.cash.hoechster == null ? `Für die Bergers schafft die Regel bei keinem Satz zwischen 1,0 und 3,5 % die ersten beiden Ziele.` : `Für die Bergers schafft die Regel beide Ziele bis ${pct(rf.cash.hoechster, 1)}.`} Bei {pct(rf.cash.bei_3.satz, 1)} hält zwar die Schmerzgrenze, weil fast alles in Cash liegt. Aber Cash brachte über die Inflation hinaus fast nichts, und das Geld reicht dann {rf.cash.bei_3.reicht === 0 ? 'in keinem einzigen Start' : `nur in ${p1(rf.cash.bei_3.reicht)} der Starts`}. {rf.antwort ? '' : `Die ${pct(rf.teil4, 1)} aus Teil 4 bleiben der bessere Weg.`}</p>
        <p className="memolink"><a href="#ratsche">Zur Studie über die Ratsche</a></p>
      </section>

      <section className="pad dark">
        <h2>Die fertige Anlagerichtlinie</h2>
        <p className="lead">So legen wir sie der Familie vor, nur mit Anlagen, die man kaufen kann. Sie unterschreibt eine von zwei Varianten. Die dritte, gefühlte Variante, {pct(f.satz, 1)} Entnahme und ein ruhiges Depot, gibt es nicht.</p>
        <dl className="richtlinie">
          <div><dt>Zweck</dt><dd>Lebensunterhalt der Familie heute und ein Vermögen für die nächste Generation.</dd></div>
          {KP1 && <div><dt>Variante A: Ruhe zuerst</dt><dd>Entnahme höchstens {pct(KP1.satz, 1)}, also {dollar(KP1.satz * f.vermoegen)} im ersten Jahr, danach mit den Preisen. {mixText(KP1.mix)}, Aktienteil {KP1.filter ? 'mit' : 'ohne'} Notausgang.{SP1 && !gleich(SP1.mix, KP1.mix) ? ` Wer kein Gold will: ${mixText(SP1.mix)}, ${SP1.filter ? 'mit' : 'ohne'} Notausgang, ${Math.abs(SP1.satz - KP1.satz) < 1e-9 ? 'beim selben Satz' : `höchstens ${pct(SP1.satz, 1)}`}.` : ''}{kPuffer ? ` Mit Puffer: Bei ${pct(kPuffer.satz, 1)} schaffen ${num(kPuffer.beide, 0)} Varianten beide Ziele.` : ''}</dd></div>}
          <div><dt>Variante B: Einkommen zuerst</dt><dd>Entnahme {pct(f.satz, 1)}, also {dollar(f.bedarf)} im ersten Jahr, danach mit den Preisen. {mixText(KP2.mix)}, {KP2.filter ? 'mit' : 'ohne'} Notausgang.{!gleich(SP2.mix, KP2.mix) ? ` Wer kein Gold will: ${mixText(SP2.mix)}${Math.abs(SP2.krisentief - KP2.krisentief) < 1e-6 ? ', derselbe schlimmste Stand' : ''}.` : ''} Die Familie erklärt schriftlich, dass sie einen Depotauszug von {tief(KP2.krisentief)} von 100 aushält, ohne den Mix zu ändern.</dd></div>
          <div><dt>Kosten</dt><dd>Höchstens {pct(f.kosten, 1)} pro Jahr, alles zusammen. Ziel: weniger.</dd></div>
          <div><dt>Notausgang</dt><dd>Nur in Variante A. Signal am Monatsende, Umschichtung einen Monat später. Er wird nie ausgesetzt, auch wenn er Fehlalarme gibt.</dd></div>
          <div><dt>Überprüfung</dt><dd>Einmal im Jahr und nach jedem Verlust von mehr als 20 %. Ein Wechsel von B nach A ist jederzeit möglich, zurück nur nach einem Jahr Bedenkzeit.</dd></div>
        </dl>
        <p className="note">Notausgang und Überprüfung sind unser Vorschlag für das Gespräch, sie wurden nicht gerechnet.</p>
      </section>

      <section className="pad">
        <h2>Was du dabei wissen musst</h2>
        <ul className="punkte">
          <li>Wer {num(t3.varianten, 0)} Varianten prüft, findet immer eine, die zufällig gut aussieht. Deshalb zählen wir offen, wie viele Varianten ein Ziel schaffen, und nicht nur die beste.</li>
          <li>Rohstoffe sind in den Daten eine reine Preisreihe, bis 1960 US-Großhandelspreise. Ein echter Fonds hätte zusätzlich Rollkosten und Zinsen. Deshalb nimmt die Richtlinie nur die Mixe aus Teil 4.</li>
          <li>1929 ist ein einziger Pfad. Ein neuer Crash kann schneller kommen, als jeder Notausgang reagiert.</li>
          <li>Die Startmonate überlappen sich. Es gibt also viel weniger wirklich verschiedene Fälle, als die Zahl der Startmonate vermuten lässt.</li>
          <li>Vor 1934 bringt Cash in den Daten keine Zinsen. Damals gab es kleine Zinsen, der Notausgang sieht 1929 also eher etwas zu schlecht aus.</li>
          <li>Ein zweiter Agent hat Teil 2 bis 5 unabhängig nachgerechnet, nur nach den Regeln.</li>
          <li>Die Familie ist erfunden. Nichts davon ist eine Anlageberatung.</li>
        </ul>
        <p className="note">Weiter: <a href="#fallstudie">Teil 1 der Fallstudie</a>, <a href="#entnahme">Entnahme-Rechner</a> für eigene Mixe, <a href="#krisen">Krisen-Simulator</a> für 1929 Monat für Monat.</p>
      </section>
    </article>
  )
}

const useBreite = (start: number) => {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(start)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || start)); ro.observe(ref.current!); return () => ro.disconnect() }, [start])
  return [ref, W] as const
}

/** Zusammenhängende Monate in Cash als [von, bis). */
const laeufe = (lage: number[]) => lage.reduce<[number, number][]>((aus, x, i) => { if (!x) { const l = aus[aus.length - 1]; if (l && l[1] === i) l[1] = i + 1; else aus.push([i, i + 1]) } return aus }, [])

/** Depotauszug des Siegers ab 1929, ohne und mit Notausgang. Grau hinterlegt: Monate, in denen der Aktienteil in Cash lag. */
function Absturz() {
  const [ref, W] = useBreite(640), b = t2.bild, n = b.pfad_1929_mit.length - 1, Hh = 260, L = 40, R = W - 122, T = 12, B = Hh - 34
  const X = (i: number) => L + (i / n) * (R - L), Y = (v: number) => B - (v / 100) * (B - T)
  const linie = (p: number[]) => p.map((v, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join('')
  const ende = [[b.pfad_1929_mit[n], 'Mit Notausgang', 'var(--ink)'], [b.pfad_1929_ohne[n], 'Ohne', 'var(--past)']] as [number, string, string][]
  const ys = ende.map(([v]) => Y(v)); if (Math.abs(ys[0] - ys[1]) < 16) { const m = (ys[0] + ys[1]) / 2, o = ys[0] <= ys[1] ? -8 : 8; ys[0] = m + o; ys[1] = m - o }
  return (
    <figure className="absturz">
      <svg ref={ref} height={Hh} role="img" aria-label={`${sieger.name} ab 1929: ohne Notausgang tiefster Stand ${tief(Math.min(...b.pfad_1929_ohne))}, mit Notausgang ${tief(Math.min(...b.pfad_1929_mit))}, nach fünf Jahren ${tief(b.pfad_1929_ohne[n])} gegen ${tief(b.pfad_1929_mit[n])}`}>
        {laeufe(b.lage_1929).map(([a, e]) => <rect key={a} x={X(a)} y={T} width={X(e) - X(a)} height={B - T} fill="var(--line)" opacity={0.55} />)}
        {[0, 25, 50, 75, 100].map((v) => <g key={v}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{v}</text></g>)}
        {[0, 1, 2, 3, 4, 5].map((j) => <text key={j} x={X(j * 12)} y={B + 18} textAnchor="middle" fontSize="13" fill="var(--soft)">{j}</text>)}
        <line x1={L} x2={R} y1={Y(GRENZE)} y2={Y(GRENZE)} stroke="var(--ink)" strokeDasharray="5 4" strokeWidth={1.5} />
        <path d={linie(b.pfad_1929_ohne)} fill="none" stroke="var(--past)" strokeWidth={2} />
        <path d={linie(b.pfad_1929_mit)} fill="none" stroke="var(--ink)" strokeWidth={2.5} />
        {ende.map(([, name, c], i) => <text key={name} x={R + 8} y={ys[i] + 4} fontSize="13" fill="var(--ink)"><tspan fill={c}>■ </tspan>{name}</text>)}
      </svg>
      <figcaption className="note">{sieger.name} ab dem Herbst 1929, Depotauszug nach Entnahmen und Kosten, 100 am Start. Waagrecht: Jahre. Gestrichelt: Schmerzgrenze. Grau hinterlegt: Monate, in denen der Aktienteil in Cash lag.</figcaption>
    </figure>
  )
}

/** Alle 2.002 Varianten bei 3 %: schlimmster Krisenstand gegen Anteil der Starts, in denen das Geld reicht. */
function Landkarte() {
  const [zeig, setZeig] = useState<'beide' | 'ohne' | 'mit'>('beide'), [an, setAn] = useState<number | null>(null), [ref, W] = useBreite(640)
  const w = t3.wolke, Hh = 320, L = 44, R = W - 14, T = 22, B = Hh - 40
  const X = (v: number) => L + (v / 100) * (R - L), Y = (v: number) => B - v * (B - T)
  const sichtbar = useMemo(() => w.reicht.map((_, i) => zeig === 'beide' || (zeig === 'mit') === !!w.filter[i]), [zeig, w])
  const anzahl = sichtbar.filter(Boolean).length
  const naechster = (e: React.PointerEvent<SVGSVGElement>) => { const r = e.currentTarget.getBoundingClientRect(), px = e.clientX - r.left, py = e.clientY - r.top; let best = -1, d = 600; w.reicht.forEach((y, i) => { if (!sichtbar[i]) return; const s = (X(w.krisentief[i]) - px) ** 2 + (Y(y) - py) ** 2; if (s < d) { d = s; best = i } }); setAn(best < 0 ? null : best) }
  const i = an, mix = i == null ? null : t3.varianten / 2 > i ? i : i - t3.varianten / 2
  return (
    <div className="landkarte">
      <Wahl name="Varianten zeigen" werte={[['beide', 'Alle'], ['ohne', 'Ohne Notausgang'], ['mit', 'Mit Notausgang']]} an={zeig} setzen={(z) => { setZeig(z); setAn(null) }} />
      <svg ref={ref} height={Hh} role="img" aria-label={`${num(anzahl, 0)} Varianten. ${num(t3.ziel1_bei_3, 0)} reichen immer, ${num(t3.ziel2_bei_3, 0)} halten die Schmerzgrenze, ${num(t3.beide_bei_3, 0)} schaffen beides.`} onPointerMove={naechster} onPointerDown={naechster} onPointerLeave={() => setAn(null)}>
        {[0, 25, 50, 75, 100].map((v) => <g key={v}><line x1={X(v)} x2={X(v)} y1={T} y2={B} stroke="var(--line)" /><text x={X(v)} y={B + 17} textAnchor="middle" fontSize="13" fill="var(--soft)">{v}</text></g>)}
        {[0, 0.5, 1].map((v) => <g key={v}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{pct(v, 0)}</text></g>)}
        <line x1={X(GRENZE)} x2={X(GRENZE)} y1={T} y2={B} stroke="var(--ink)" strokeDasharray="5 4" strokeWidth={1.5} />
        {w.reicht.map((y, k) => sichtbar[k] && <circle key={k} cx={X(w.krisentief[k])} cy={Y(y)} r={3} fill={w.filter[k] ? 'var(--ink)' : 'var(--past)'} opacity={w.filter[k] ? 0.5 : 0.75} />)}
        <line x1={X(GRENZE)} x2={R} y1={Y(1)} y2={Y(1)} stroke="var(--ink)" strokeWidth={5} strokeLinecap="round" opacity={0.9} />
        <text x={R} y={T - 8} textAnchor="end" fontSize="12" fill="var(--ink)" fontWeight={600}>Hier will die Familie hin</text>
        {i != null && <circle cx={X(w.krisentief[i])} cy={Y(w.reicht[i])} r={7} fill="none" stroke="var(--ink)" strokeWidth={2} />}
        <text x={(L + R) / 2} y={Hh - 4} textAnchor="middle" fontSize="13" fill="var(--soft)">Schlimmster Depotauszug in einer Krise, 100 am Start</text>
      </svg>
      <p className="when">{i != null && mix != null ? `${mixText(MIXE[mix])}, ${w.filter[i] ? 'mit' : 'ohne'} Notausgang. Reicht in ${p1(w.reicht[i])}, schlimmster Stand ${tief(w.krisentief[i])}.` : 'Senkrecht: Anteil der Startmonate, in denen das Geld reicht. Tippe auf einen Punkt.'}</p>
      <p className="note"><span className="punkt grau" aria-hidden="true" /> ohne Notausgang <span className="punkt dunkel" aria-hidden="true" /> mit Notausgang. Dicker Strich oben rechts: Das Geld reicht immer, und die Schmerzgrenze hält.</p>
    </div>
  )
}

/** Alle Mixe in derselben Reihenfolge wie lab/preis.mixe(). */
const MIXE = (() => { const aus: number[][] = []; const r = (rest: number, teil: number[]) => { if (teil.length === 4) { aus.push([...teil, rest].map((x) => x * 10)); return } for (let x = 0; x <= rest; x++) r(rest - x, [...teil, x]) }; r(10, []); return aus })()

/** Grenze des Möglichen: je Entnahmesatz der beste schlimmste Stand, dazu zwei Gläser. */
function Grenze() {
  const [welt, setWelt] = useState<'alle' | 'kaufbar'>('alle'), [satz, setSatz] = useState(g3.satz), [ref, W] = useBreite(640), Hh = 240, L = 40, R = W - 14, T = 14, B = Hh - 40
  const G = welt === 'alle' ? GA : GK, k = Math.max(0, G.findIndex((x) => Math.abs(x.satz - satz) < 1e-9)), g = G[k], setK = (j: number) => setSatz(G[j].satz)
  const a = G[0].satz, z = G[G.length - 1].satz, X = (s: number) => L + ((s - a) / (z - a)) * (R - L), Y = (v: number) => B - (v / 100) * (B - T)
  return (
    <div className="grenze">
      <Wahl name="Anlagen" werte={[['alle', 'Alle Anlagen'], ['kaufbar', 'Ohne Rohstoffe']]} an={welt} setzen={setWelt} />
      <svg ref={ref} height={Hh} role="img" aria-label={G.map((x) => `${pct(x.satz, 1)}: bester Stand ${tief(x.bestes_tief)}`).join(', ')}>
        {[0, 25, 50, 75, 100].map((v) => <g key={v}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{v}</text></g>)}
        {G.filter((_, j) => j % 5 === 0).map((x) => <text key={x.satz} x={X(x.satz)} y={B + 18} textAnchor="middle" fontSize="13" fill="var(--soft)">{pct(x.satz, 1)}</text>)}
        <line x1={L} x2={R} y1={Y(GRENZE)} y2={Y(GRENZE)} stroke="var(--ink)" strokeDasharray="5 4" strokeWidth={1.5} />
        <text x={R} y={Y(GRENZE) - 6} textAnchor="end" fontSize="12" fill="var(--soft)">Schmerzgrenze</text>
        <path d={G.map((x, j) => `${j ? 'L' : 'M'}${X(x.satz).toFixed(1)},${Y(x.bestes_tief).toFixed(1)}`).join('')} fill="none" stroke="var(--ink)" strokeWidth={2} />
        {G.map((x) => <circle key={x.satz} cx={X(x.satz)} cy={Y(x.bestes_tief)} r={x === g ? 7 : 3.5} fill={x.beide ? 'var(--ink)' : 'var(--bg)'} stroke="var(--ink)" strokeWidth={2} />)}
        <line x1={X(g.satz)} x2={X(g.satz)} y1={Y(g.bestes_tief) + 8} y2={B} stroke="var(--ink)" strokeWidth={1} opacity={0.4} />
      </svg>
      <p className="note">Waagrecht: Entnahme im ersten Jahr. Senkrecht: bester schlimmster Stand unter allen Varianten, bei denen das Geld immer reicht. Gefüllte Punkte: Mindestens eine Variante schafft beide Ziele.</p>
      <label className="regler"><span>Entnahme<b>{pct(g.satz, 1)} · {dollar(g.satz * f.vermoegen)}</b></span><input type="range" min={0} max={G.length - 1} step={1} value={k} aria-valuetext={`${pct(g.satz, 1)}, ${dollar(g.satz * f.vermoegen)}`} onChange={(e) => setK(Number(e.target.value))} /></label>
      <div className="zwei">
        <Glaeser liste={[{ name: 'Einkommen, gemessen am Wunsch', stand: g.satz / f.satz, wert: pct(g.satz / f.satz, 0), farbe: GRAU }]} />
        <Glaeser strich={f.grenze} liste={[{ name: 'Depot im schlimmsten Crash', stand: g.bestes_tief / 100, wert: tief(g.bestes_tief), farbe: GRAU }]} />
      </div>
      <p className="note">Rechtes Glas: Die gestrichelte Linie ist die Schmerzgrenze.</p>
      <p className="when ergebnis">Bester Mix: {mixText(g.mix)}, {g.filter ? 'mit' : 'ohne'} Notausgang. {g.beide ? `${num(g.beide, 0)} ${g.beide === 1 ? 'Variante schafft' : 'Varianten schaffen'} beide Ziele.` : 'Keine Variante schafft beide Ziele.'}</p>
    </div>
  )
}
