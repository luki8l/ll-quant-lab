import d from '../../data/studien/quartal.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Wolke, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, sk = k.spy_mit_kosten, fv = k.french_vor_spy, gw = k.guo_wachter
const s2 = (x: number) => num(x, 2)
type R = { sharpe: number; t: number; alpha_jahr: number; im_markt?: number; max_verlust: number }
const MISCH: [string, R, R][] = [
  ['SPY halten', sk.markt as unknown as R, fv.markt as unknown as R],
  ['Mischung 1, unsere Regel', sk.mischung1, fv.mischung1],
  ['Mischung 2', sk.mischung2, fv.mischung2],
  ['Mischung 3', sk.mischung3, fv.mischung3],
  ['Mischung 4', sk.mischung4, fv.mischung4],
]
const EINZELN = Object.keys(sk).filter((n) => /^[A-F]\d$/.test(n)) as (keyof typeof sk)[]
const tS = (n: keyof typeof sk) => (sk[n] as R).t, tF = (n: keyof typeof sk) => (fv[n as keyof typeof fv] as R).t
const besteDrei = [...EINZELN].sort((a, b) => tS(b) - tS(a)).slice(0, 3)
const nov = k.nach_paper['2026-11']

function Bild() {
  return (
    <div className="bild">
      <h3>Gleich gut wie SPY, mit halb so viel Zeit im Markt</h3>
      <Zahlen liste={[['Mischung 1 seit 1993, Sharpe', s2(sk.mischung1.sharpe)], ['SPY halten, Sharpe', s2(sk.markt.sharpe)], ['Alpha der Mischung, t', s2(sk.mischung1.t)]]} />
      <p className="note">Paper: 0,62 gegen 0,61. Februar 1993 bis {sk.bis.replace('-', '/')}, mit 2 Basispunkten pro Wechsel und Zins auf Cash. Mischung 1 ist an {pct(sk.mischung1.im_markt, 0)} der Monate im Markt.</p>
      <h3>Die vier Mischungen</h3>
      <div className="memotabelle" role="table" aria-label="Die vier Mischungen in beiden Zeiträumen">
        <div role="row" className="kopf"><span role="columnheader">Über Zins</span><span role="columnheader">Sharpe seit 1993</span><span role="columnheader">Alpha-t seit 1993</span><span role="columnheader">Alpha-t vorher</span></div>
        {MISCH.map(([name, a, b], i) => <div role="row" key={name}><span role="cell">{name}</span><span role="cell">{s2(a.sharpe)}</span><span role="cell">{i ? s2(a.t) : '–'}</span><span role="cell">{i ? s2(b.t) : '–'}</span></div>)}
      </div>
      <p className="note">Mischung 2: erster Monat immer, zweiter nach einem positiven ersten, dritter nie. 3 und 4: wie 1 und 2, dazu Dezember nach einem positiven November. Vorher: der ganze US-Markt von Ken French, {fv.von.slice(0, 4)} bis {fv.bis.slice(0, 4)}, ohne Kosten.</p>
      <h3>Das Muster von Guo und Wachter</h3>
      <Balken zeig={s2} reihen={[
        ['Vor 1993: erster Monat → zweiter', gw.french_vor_spy.fortsetzung], ['Vor 1993: zweiter → nächster erster', gw.french_vor_spy.umkehr],
        ['Seit 1993: erster → zweiter', gw.spy.fortsetzung], ['Seit 1993: zweiter → nächster erster', gw.spy.umkehr],
      ].map(([name, x]) => ({ name: name as string, wert: (x as { steigung: number }).steigung, farbe: GRAU, notiz: `t = ${s2((x as { t: number }).t)}` }))} />
      <p className="note">Steigung der Regression der Monatsrendite über Zins auf die des Monats davor. Plus heißt: Es geht so weiter, Minus: Es dreht.</p>
      <h3>Alle 24 Einzelregeln: vorher und nachher</h3>
      <Wolke label={`24 Einzelregeln: t-Wert des Alphas vor 1993 und seit 1993. ${EINZELN.map((n) => `${n} ${s2(tF(n))} und ${s2(tS(n))}`).join(', ')}`} punkte={EINZELN.map((n) => ({ x: tF(n), y: tS(n), farbe: GRAU, name: `Regel ${n}.` }))} x={[-3, 3, 't vor 1993', (v) => num(v, 1)]} y={[-3, 3, 't seit 1993', (v) => num(v, 1)]} diagonale />
      <p className="note">Jeder Punkt ist eine Regel. Läge ein echtes Muster dahinter, lägen die Punkte nahe der gestrichelten Linie. Seit 1993 mit Kosten, vorher ohne. Keine Regel erreicht seit 1993 t = 2.</p>
    </div>
  )
}

const TEXTE = ['Mischung 1 auf dem Markt von French, 1926 bis 1993: Alpha über null, t ≥ 2', 'Mischung 1 auf SPY ab 1993, mit 2 Basispunkten: Alpha über null, t ≥ 2']
export const artikel: Artikel = {
  idee: 'Firmen melden ihre Zahlen im Takt der Quartale. Im ersten Monat eines Quartals, also Januar, April, Juli und Oktober, kommt das meiste Neue. Im zweiten melden die Späten, und das ist oft nur eine Wiederholung. Im dritten ist es ruhig. Guo und Wachter zeigen: Der erste Monat sagt den zweiten voraus, und der zweite den ersten des nächsten Quartals, mit umgekehrtem Vorzeichen. Vojtko und Dujava machten daraus Regeln für SPY: im ersten Monat halten, wenn der erste Monat des Vorquartals im Plus war, im zweiten, wenn der erste Monat dieses Quartals im Plus war, den dritten meiden.',
  titel: 'Quantpedia (2026): Earnings-Calendar Seasonality in SPY', url: 'https://quantpedia.com/earnings-calendar-seasonality-in-spy-which-month-of-the-quarter-to-own/',
  gegen: { label: 'Sullivan, Timmermann, White (1998): The Dangers of Data-Driven Inference', url: 'https://www.fmg.ac.uk/sites/default/files/2020-11/dp304.pdf' },
  antwort: `Kippt, nach unserer Regel. Auf SPY seit 1993 kommt Mischung 1 mit Kosten auf ein Sharpe-Verhältnis von ${s2(sk.mischung1.sharpe)}, SPY auf ${s2(sk.markt.sharpe)}, fast wie im Paper (0,62 gegen 0,61). Ihr Alpha ist ${pct(sk.mischung1.alpha_jahr, 1)} im Jahr, aber nicht sicher von null zu unterscheiden (t = ${s2(sk.mischung1.t)}). Vor 1993, auf dem ganzen US-Markt, war es noch schwächer: Alpha ${pct(fv.mischung1.alpha_jahr, 1)}, t = ${s2(fv.mischung1.t)}.`,
  haken: `Das Muster gibt es, die Regeln fangen es kaum ein. Vor 1993 sagt der erste Monat den zweiten voraus (t = ${s2(gw.french_vor_spy.fortsetzung.t)}), und der zweite den nächsten ersten umgekehrt (t = ${s2(gw.french_vor_spy.umkehr.t)}). Die Regel A1, das Herz von Mischung 1, schaut aber auf den ersten Monat des Vorquartals, und das ist nicht das Muster von Guo und Wachter. Vor 1993 hatte sie kein Alpha (t = ${s2(tF('A1'))}). Und die drei besten Einzelregeln seit 1993, ${besteDrei.join(', ')}, kamen vorher auf t = ${besteDrei.map((n) => s2(tF(n))).join(', ')}. Genau so sieht es aus, wenn man aus 24 Regeln die Sieger einer Zeit auswählt.`,
  folge: `Für unsere Fonds ändert sich nichts. Die Mischungen sind einen großen Teil der Zeit in Cash. Das senkt den größten Verlust (Mischung 1 seit 1993: ${pct(sk.mischung1.max_verlust, 0)} statt ${pct(sk.markt.max_verlust, 0)}), aber kaum das Verhältnis von Rendite zu Risiko. Weniger Risiko bekommt man auch einfacher, mit weniger Aktien.`,
  mehr: { label: 'Zum Sektor-Zyklus im Monat', url: '#sektorzyklus' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `t = ${s2(x.wert)}`,
  hinweise: [
    `Mischung 4 kam vor 1993 auf t = ${s2(fv.mischung4.t)}, seit 1993 auf ${s2(sk.mischung4.t)}. Unsere Frage war vorher auf Mischung 1 festgelegt, weil das Paper genau deren Einzelregeln empfiehlt. Unter vier Mischungen und zwei Zeiträumen findet man leicht einmal t über 2.`,
    `Vor 1971 gab es noch keine Meldedaten wie heute. Mischung 1 kam vor 1971 auf t = ${s2(k.french_vor_1971.mischung1.t)}, von 1971 bis 1993 auf ${s2(k.french_1971_1993.mischung1.t)}.`,
    `November 2026, der erste Monat nach dem Paper: SPY ${pct(nov.spy, 1)}, Mischung 1 war in Cash. Im Dezember, einem dritten Monat, ist sie es wieder. Ein Monat sagt nichts.`,
    'Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil und dieselben Zahlen.',
    'Monatsrenditen von SPY aus bereinigten Schlusskursen von Yahoo. Markt und Zins von Ken French, nur als Kennzahlen.',
  ], Bild,
}
