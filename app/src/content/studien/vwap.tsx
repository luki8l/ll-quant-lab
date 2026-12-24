import d from '../../data/studien/vwap.json'
import { day, num, pct } from '../../lib/fmt'
import { BLAU, Kurve, ROSA } from '../../parts/Bilder'
import { Kostenregler, Tagesbild } from '../../parts/Indikatoren'
import type { Artikel } from '../blog'

const k = d.kennzahlen, n = k.nachbau, f = k.frisch, e = d.bild.beispiel, korb = k.korb
const p1 = (x: number) => pct(x, 1), s2 = (x: number) => num(x, 2), geld = (x: number) => `${num(x, x < 100 ? 2 : 0)} Dollar`, hundert = (l: number[]) => l.map((x) => (100 * x) / l[0])
const NAME: Record<string, string> = { SPY: 'SPY (S&P 500)', DIA: 'DIA (Dow)', IWM: 'IWM (kleine US-Firmen)', GLD: 'GLD (Gold)', TLT: 'TLT (lange Anleihen)', EEM: 'EEM (Schwellenländer)' }
const andere = Object.entries(k.andere).sort((a, b) => b[1].aus_25000 - a[1].aus_25000), schlimm = andere.at(-1)!
const log = (von: number, bis: number) => Object.entries(k.jahre_paperkosten).filter(([j]) => +j >= von && +j <= bis).reduce((a, [, x]) => a + Math.log(1 + x), 0)

function Bild() {
  return (
    <div className="bild">
      <h3>Was aus 25.000 Dollar wurde</h3>
      <Kostenregler stufen={k.stufen} start={6} />
      <p className="note">Die gestrichelte Linie sind die 25.000 Dollar vom Anfang. Das Paper rechnet mit 0,05 Cent. Ein Cent Abstand zwischen Kauf- und Verkaufskurs plus Gebühr ergibt 0,55 Cent, das ist unsere Annahme. Rechts stehen 2016, 2017 und Oktober 2023 bis Oktober 2026.</p>
      <h3>So sieht ein Tag aus</h3>
      <Tagesbild kurs={e.kurs} linie={e.linie} />
      <p className="note">QQQ am {day(e.tag)}, in Prozent gegen die Eröffnung. Jeder Farbwechsel ist ein Handel. An diesem Tag waren es wenige, im Schnitt wechselt die Regel {num((k.alles.wege_am_tag - 2) / 2, 0)} Mal am Tag die Seite.</p>
      <h3>Der ganze Weg</h3>
      <Kurve label="Verlauf der VWAP-Regel mit den Kosten des Papers und mit unseren Kosten" k={{ start: d.bild.start, reihen: { paper: hundert(d.bild.paperkosten), echt: hundert(d.bild.vwap) } }} linien={[['paper', 'Kosten wie im Paper', BLAU], ['echt', 'Mit Spanne', ROSA]]} />
      <p className="note">Mit den Kosten des Papers stammen rund {pct(log(2020, 2022) / log(2016, 2026), 0)} des ganzen Gewinns aus 2020 bis 2022. In den Jahren 2016 und 2017 und seit 2025 brachte die Regel selbst damit nichts.</p>
      <h3>Dieselbe Regel woanders</h3>
      <div className="memotabelle kipp" role="table" aria-label="VWAP-Regel auf anderen ETFs seit 2016">
        <div role="row" className="kopf"><span role="columnheader">Seit 2016</span><span role="columnheader">Vor Kosten im Jahr</span><span role="columnheader">Aus 25.000 $</span></div>
        {andere.map(([s, x]) => <div role="row" key={s}><span role="cell">{NAME[s]}</span><span role="cell">{p1(x.brutto)}</span><span role="cell">{num(x.aus_25000, x.aus_25000 < 100 ? 2 : 0)} $</span></div>)}
      </div>
      <p className="note">Bei billigen Aktien wiegt ein Cent schwerer. Deshalb frisst der Handel beim EEM alles auf, obwohl die Regel dort vor Kosten am besten lief.</p>
    </div>
  )
}

const TEXTE = ['QQQ in den Jahren, die das Paper nicht zeigt: nach Kosten über null, t ≥ 2', 'Sechs andere ETFs seit 2016: nach Kosten über null, t ≥ 2']
export const artikel: Artikel = {
  idee: 'Der VWAP ist der Durchschnittspreis des Tages, gewichtet nach Umsatz. Fast jeder Daytrader hat ihn im Chart. Ein Paper nennt ihn den „heiligen Gral“: über der Linie kaufen, darunter leer verkaufen, jede Minute neu. Aus 25.000 Dollar wurden so 192.656, mit dreifachem Hebel über 2 Millionen.',
  titel: 'Zarattini, Aziz (2023): VWAP, The Holy Grail for Day Trading Systems', url: 'https://concretumgroup.com/volume-weighted-average-price-vwap-the-holy-grail-for-day-trading-systems/',
  gegen: { label: 'Offener Nachbau bei QuantConnect', url: 'https://www.quantconnect.com/terminal/cache/embedded_backtest_b115d0894231d55994b1068202f6c0ae.html' },
  antwort: `Nein. Das Paper lässt sich fast auf den Dollar nachbauen: Bei uns wurden aus 25.000 Dollar ${num(n.aus_25000, 0)}. In den Jahren, die es nicht zeigt, blieben nach Kosten aber nur ${num(f.aus_25000, 0)} (t = ${s2(f.t)}). Auf dem ${schlimm[0]} wurden aus 25.000 Dollar ganze ${geld(schlimm[1].aus_25000)}.`,
  haken: `Ganz erfunden ist die Idee nicht. In den Jahren des Papers lief die Regel vor Kosten auch auf den sechs anderen ETFs stark, zusammen ${p1(korb.paperzeit.brutto)} im Jahr (t = ${s2(korb.paperzeit.t_brutto)}). In den Jahren davor und danach blieb davon nichts: ${p1(korb.frisch.brutto)} (t = ${s2(korb.frisch.t_brutto)}). Das Paper zeigt also eine ungewöhnlich gute Zeit. Dazu wechselt die Regel rund ${num((k.alles.wege_am_tag - 2) / 2, 0)} Mal am Tag die Seite, und jeder Wechsel kostet.`,
  folge: `Kommt nirgends rein. Die Linie selbst ist auch kein Zauber: Mit dem einfachen Durchschnitt ohne Umsatz steht man in ${pct(k.gleiche_seite, 0)} der Minuten auf derselben Seite. Wer den VWAP mag, kann ihn weiter anschauen. Als Kaufsignal trägt er nicht.`,
  mehr: { label: 'Warum veröffentlichte Tricks schwächer werden', url: '#verfall' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `t = ${s2(x.wert)}`,
  hinweise: [
    `Der Nachbau: Sharpe-Verhältnis ${s2(n.sharpe)} (Paper: 2,1), größter Rückgang ${p1(-n.rueckgang)} (Paper: 9,4 %). Dass sich ein Paper so genau nachbauen lässt, ist ein Lob wert.`,
    `Mit unseren Kosten bleiben in der Zeit des Papers ${num(k.paperzeit.aus_25000, 0)} Dollar. Wer den QQQ einfach hielt, hatte in dieser Zeit ${pct(k.halten.paperzeit, 0)} Plus und seit Oktober 2023 noch einmal ${pct(k.halten.danach, 0)}. Die Regel machte seither aus 25.000 Dollar ${num(k.danach.aus_25000, 0)}.`,
    `Handelt man erst eine Minute später, wird es noch schlechter: aus 25.000 Dollar werden über die ganze Zeit ${num(k.varianten.eine_minute_spaeter.alles.aus_25000, 0)} statt ${num(k.alles.aus_25000, 0)}.`,
    'Wer mit wartenden Aufträgen handelt, spart vielleicht die Spanne, wird dann aber nicht immer bedient. Das haben wir nicht geprüft.',
    'Minutenkurse aus der freien Sammlung syncster-data, ohne halbe Handelstage. Steuern und Leihgebühren für Short sind nicht enthalten.',
    'Panne: Die Regeln waren vor dem Rechnen geschrieben, kamen durch einen leeren Commit aber erst ins Repo, als der erste Lauf schon fertig war. Die Ergebnisse hatte bis dahin niemand geöffnet. Beweisen lässt sich das aus dem Repo nicht, deshalb steht es hier.',
    'Ein zweiter Agent hat nur nach den Regeln nachgerechnet: Nachbau und Urteil stimmen überein. Er fand einen Tag, der falsch zu den frischen Jahren zählte. Den haben wir herausgenommen und neu gerechnet. Der Blick auf die sechs ETFs nach Zeiträumen kam erst nach dem ersten Lauf dazu.',
  ], Bild,
}
