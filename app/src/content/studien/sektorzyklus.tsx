import d from '../../data/studien/sektorzyklus.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, e = k.etf_alles, p = k.etf_bis_paper, f = k.french_vor_etf, n = k.etf_nach_paper
const s2 = (x: number) => num(x, 2)
const jahre = (a: string, b: string) => (new Date(b).getTime() - new Date(a).getTime()) / 3.15576e10

type W = { sharpe: number; t: number }
const BEINE: [string, W, W][] = [
  ['Bein 1: erster Tag', e.lv_bein1.k0, f.lv_bein1.k0],
  ['Bein 2: Tag 2 und 3, gedreht', e.lv_bein2.k0, f.lv_bein2.k0],
  ['Bein 3: 10 bis 5 Tage vor Ende', e.lv_bein3.k0, f.lv_bein3.k0],
  ['Alle drei zusammen', e.lv_zusammen.k0, f.lv_zusammen.k0],
]

function Bild() {
  return (
    <div className="bild">
      <h3>Nachgebaut, dann zu teuer und zu jung</h3>
      <Zahlen liste={[['ETFs bis Juni 2026, Sharpe', s2(p.lv_zusammen.k0.sharpe)], ['ETFs mit 2 Basispunkten, t', s2(e.lv_zusammen.k2.t)], ['Branchen 1927 bis 1998, t', s2(f.lv_zusammen.k0.t)]]} />
      <p className="note">Paper: Sharpe 0,55 bis Juni 2026. Lang die drei besten, kurz die drei schwächsten Sektoren nach der Rendite der letzten 252 Tage, acht Tage im Monat investiert, sonst Cash ohne Zins. t: t-Wert der mittleren Tagesrendite, unsere Grenze ist 2.</p>
      <h3>Die drei Beine</h3>
      <div className="memotabelle kipp" role="table" aria-label="t-Werte der drei Beine">
        <div role="row" className="kopf"><span role="columnheader">t-Wert, ohne Kosten</span><span role="columnheader">ETFs</span><span role="columnheader">Bis 1998</span></div>
        {BEINE.map(([name, a, b]) => <div role="row" key={name}><span role="cell">{name}</span><span role="cell">{s2(a.t)}</span><span role="cell">{s2(b.t)}</span></div>)}
      </div>
      <p className="note">t-Wert der mittleren Tagesrendite, ab 2 zählt es für uns. ETFs: {d.kennzahlen.etf_alles.von.slice(0, 4)} bis {d.bis.slice(0, 4)}. Bis 1998: die zwölf Branchen von Ken French, {f.von?.slice(0, 4)} bis {f.bis?.slice(0, 4)}, nur als Kennzahlen.</p>
      <h3>Was bei welchen Kosten bleibt</h3>
      <Balken zeig={s2} reihen={[['Ohne Kosten', e.lv_zusammen.k0], ['1 Basispunkt pro Weg', e.lv_zusammen.k1], ['2 Basispunkte, unsere Regel', e.lv_zusammen.k2], ['5 Basispunkte', e.lv_zusammen.k5]].map(([name, x]) => ({ name: name as string, wert: (x as W).sharpe, farbe: GRAU }))} />
      <p className="note">Sharpe-Verhältnis der Mischung auf den ETFs. Sie setzt {num(e.lv_zusammen.umschlag_jahr, 0)}-mal im Jahr den ganzen Einsatz um, lange und kurze Seite zusammen.</p>
      <h3>Jahrzehnt für Jahrzehnt, Branchen von French</h3>
      <Balken zeig={(x) => pct(x, 1)} reihen={Object.entries(d.bild.jahrzehnte_french).map(([j, x]) => ({ name: j, wert: x.mittel_jahr, farbe: GRAU, notiz: `t = ${s2(x.t)}` }))} />
      <p className="note">Mittlere Tagesrendite der Mischung mal 252, ohne Kosten. Ab 1998 sind das dieselben Branchen in der ETF-Zeit.</p>
    </div>
  )
}

const TEXTE = ['Branchen von French 1927 bis 1998, ohne Kosten: t ≥ 2', 'Neun Sektor-ETFs bis heute, mit 2 Basispunkten: t ≥ 2']
export const artikel: Artikel = {
  idee: 'Sektor-Momentum heißt: Man kauft die drei Sektoren, die im letzten Jahr am besten liefen, und verkauft die drei schwächsten leer. Vojtko und Dujava fanden 2026, dass das nur an bestimmten Tagen im Monat funktioniert. Am ersten Handelstag des Monats läuft es, am zweiten und dritten dreht es, und zehn bis fünf Tage vor dem Monatsende läuft es wieder. Wer nur an diesen acht Tagen dabei ist, und an Tag zwei und drei umgekehrt, kam auf neun Sektor-ETFs seit 1998 auf 5,99 % im Jahr.',
  titel: 'Quantpedia (2026): Sectoral Intramonth Momentum Cycle', url: 'https://quantpedia.com/sectoral-intramonth-momentum-cycle/',
  gegen: { label: 'Sullivan, Timmermann, White (1998): The Dangers of Data-Driven Inference', url: 'https://www.fmg.ac.uk/sites/default/files/2020-11/dp304.pdf' },
  antwort: `Kippt, nach unserer Regel. Auf den neun ETFs finden wir den Zyklus wieder, sogar etwas stärker: bis Juni 2026 ${pct(p.lv_zusammen.k0.rendite, 1)} im Jahr bei einem Sharpe-Verhältnis von ${s2(p.lv_zusammen.k0.sharpe)}. Mit 2 Basispunkten pro Weg sinkt der t-Wert aber auf ${s2(e.lv_zusammen.k2.t)}, knapp unter unserer Grenze von 2. Und in den ${num(jahre(f.von!, f.bis!), 0)} Jahren davor, auf den zwölf Branchen von French, kommt die Mischung ohne Kosten nur auf t = ${s2(f.lv_zusammen.k0.t)}.`,
  haken: `Vor 1998 gab es den Zyklus so nicht. Am ersten Tag des Monats brachte Momentum nichts (t = ${s2(f.lv_bein1.k0.t)}), und an Tag zwei und drei drehte es nicht, es lief eher weiter (t = ${s2(f.lv_bein2_gleich.k0.t)} in der ursprünglichen Richtung). Nur das dritte Bein, zehn bis fünf Tage vor dem Monatsende, trägt über alle Jahre (t = ${s2(f.lv_bein3.k0.t)}). Dazu kommen die Kosten: Ab ${num(e.lv_zusammen.schwelle_bp, 1)} Basispunkten pro Weg bleibt auf den ETFs nichts mehr übrig, auf den alten Branchendaten schon ab ${num(f.lv_zusammen.schwelle_bp, 1)} Basispunkten.`,
  folge: `Für unsere Fonds ändert sich nichts. Zwei der drei Beine sind ein Muster der letzten 27 Jahre, genau davor warnen Sullivan, Timmermann und White: Wer viele Kalenderregeln durchsucht, findet immer welche, die gut aussehen. Ernst nehmen würden wir nur das dritte Bein. Allein bringt es auf den ETFs aber wenig (Sharpe ${s2(e.lv_bein3.k0.sharpe)}, t = ${s2(e.lv_bein3.k0.t)}).`,
  mehr: { label: 'Zur Formel, die vor Glück warnt', url: '#glueck' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `t = ${s2(x.wert)}`,
  hinweise: [
    `Juli bis Dezember 2026, nach dem Paper: Sharpe-Verhältnis ${s2(n.lv_zusammen.k0.sharpe)} ohne Kosten an ${num(n.lv_zusammen.k0.tage, 0)} Handelstagen. Zu kurz für ein Urteil.`,
    `Gegen SPY statt gegen die Verlierer, die zweite Form im Paper: auf den ETFs Sharpe ${s2(e.lm_zusammen.k0.sharpe)} ohne und ${s2(e.lm_zusammen.k2.sharpe)} mit Kosten. Auf den Branchen bis 1998 kommt diese Form ohne Kosten auf t = ${s2(f.lm_zusammen.k0.t)}, mit Kosten wird sie negativ.`,
    `In der ETF-Zeit laufen die Branchen von French fast wie die ETFs: Die Tagesrenditen der Mischung korrelieren mit ${num(k.korrelation_etf_french.zusammen, 2)}. Am Wechsel der Daten liegt das Ergebnis also nicht.`,
    'Unsere Zahlen bis Juni 2026 liegen über denen im Paper. Woran das liegt, wissen wir nicht. Ein zweiter Agent kommt unabhängig auf dieselben Zahlen.',
    `Investiert an ${pct(e.lv_zusammen.dabei, 0)} der Handelstage. Tageskurse von Yahoo, bereinigt um Dividenden.`,
  ], Bild,
}
