import d from '../../data/studien/indikatoren.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, Zahlen } from '../../parts/Bilder'
import { Roentgen } from '../../parts/Indikatoren'
import { Saeulen } from '../../parts/Weihnacht'
import type { Artikel } from '../blog'

const k = d.kennzahlen, w = k.widerspruch, g = k.gemeinsam, namen = d.namen as Record<string, string>
const tab = Object.entries(k.tabelle as Record<string, { suche: { koennen: number; t: number }; pruefung: { koennen: number; t: number; brutto: number; handel_pro_jahr: number; andersherum: number }; gleiches_risiko: { beta: number; jahr: number; t: number } }>).map(([i, z]) => ({ i, name: namen[i], trend: d.trend.includes(i), ...z.pruefung, suche: z.suche, risiko: z.gleiches_risiko })).sort((a, b) => b.koennen - a.koennen)
const p1 = (x: number) => pct(x, 1), p2 = (x: number) => pct(x, 2), s2 = (x: number) => num(x, 2), plus = (x: number) => `${x > 0 ? '+' : ''}${p2(x)}`
const zwei = k.anteil[0] + k.anteil[1], trend = tab.filter((x) => x.trend), pendel = tab.filter((x) => !x.trend), rsi = d.bild.fuenftel.rsi.monat_ehrlich
const mittel = (l: typeof tab, f: (x: (typeof tab)[number]) => number) => l.reduce((a, x) => a + f(x), 0) / l.length

function Bild() {
  return (
    <div className="bild">
      <h3>Das Röntgenbild</h3>
      <Roentgen namen={namen} trend={d.trend} korrelation={d.bild.korrelation} ladung={d.bild.ladung} />
      <p className="note">Je kräftiger ein Feld, desto gleicher laufen zwei Indikatoren. Oben stehen die langfristigen, unten die kurzfristigen. Der Farbstreifen zeigt, was das Lehrbuch bei hohen Werten rät. Blau und Gelb liegen bunt gemischt nebeneinander.</p>
      <h3>Der Streit im Chart</h3>
      <Zahlen liste={[['RSI sagt „überkauft“, MACD sagt „kaufen“', pct(w.macd_kauft_wenn_rsi_ueberkauft, 0)], ['Zwei Zahlen erklären von allen 24', pct(zwei, 0)], ['Bestanden', `${k.bestanden.length} von 24`]]} />
      <h3>Verdient einer davon Geld?</h3>
      <Saeulen label="Können je Indikator seit 2013, nach Kosten, pro Jahr" start={0} jede={0} werte={tab.map((x) => ({ name: x.name, wert: x.koennen, farbe: x.trend ? BLAU : GELB }))} text={(i) => { const x = tab[i]; return `${x.name}: ${plus(x.koennen)} im Jahr (t = ${s2(x.t)}), ${num(x.handel_pro_jahr, 0)} Mal gehandelt. Andersherum: ${plus(x.andersherum)}.` }} />
      <p className="note">Mehr oder weniger pro Jahr als dieselbe Aktienquote ohne Timing, seit 2013, nach Kosten. Blau sind Trendfolger, gelb Pendel. Für einen Beleg müsste t deutlich über 2 liegen, und bei 24 Versuchen noch höher.</p>
      <h3>Was nach dem RSI passiert</h3>
      <Balken zeig={p1} reihen={['Ganz unten', 'Unten', 'Mitte', 'Oben', 'Ganz oben'].map((name, i) => ({ name, wert: rsi[i], farbe: GELB }))} />
      <p className="note">Rendite der nächsten 20 Handelstage, aufs Jahr gerechnet, je nachdem, wo der RSI 14 gegenüber den letzten 250 Tagen steht. Nach schwachen Tagen lief es im Schnitt besser. Wer dann kauft, trägt aber auch mehr Marktrisiko, ein belegter Vorteil ist das nicht.</p>
    </div>
  )
}

const TEXTE = ['Zwei Zahlen erklären mindestens zwei Drittel aller 24 Indikatoren', 'Mindestens einer verdient nach Lehrbuch und Kosten Geld, auch nach Korrektur für 24 Versuche', 'Alle gemeinsam, Richtung vorher gelernt, t ≥ 2']
export const artikel: Artikel = {
  idee: 'RSI, MACD, Bollinger, Golden Cross: Jede Trading-App hat Dutzende davon. Wir haben 24 der bekanntesten auf 42 ETFs losgelassen, seit 2013 und mit ihren üblichen Einstellungen. Erst die Frage, ob sie überhaupt verschiedene Dinge messen. Dann, ob einer davon Geld verdient.',
  titel: 'Bajgrowicz, Scaillet (2012): Technical Trading Revisited', url: 'https://archive-ouverte.unige.ch/unige:79889',
  gegen: { label: 'Neely, Rapach, Tu, Zhou (2014): Technische Indikatoren sagen doch etwas voraus', url: 'https://files.stlouisfed.org/files/htdocs/wp/2010/2010-008.pdf' },
  antwort: `Nein. Keiner der 24 schlägt dieselbe Aktienquote ohne Timing verlässlich, weder nach Lehrbuch noch andersherum. Und es sind auch keine 24 Meinungen: Zwei Zahlen erklären ${pct(zwei, 0)} von allem. Alle gemeinsam brachten ${plus(g.pruefung.koennen)} im Jahr (t = ${s2(g.pruefung.t)}), das kann Glück sein.`,
  haken: `Auf den ersten Blick gewinnen die Pendel: ${pendel.filter((x) => x.koennen > 0).length} von ${pendel.length} liegen im Plus, von den Trendfolgern ${trend.filter((x) => x.koennen > 0).length} von ${trend.length}. Das täuscht. Pendel kaufen, wenn es wackelt, und schwanken deshalb stärker mit dem Markt mit. Vergleicht man bei gleichem Risiko, liegen Pendel im Schnitt bei ${p1(mittel(pendel, (x) => x.risiko.jahr))} im Jahr und Trendfolger bei ${p1(mittel(trend, (x) => x.risiko.jahr))}. Und wir messen nur Timing auf ETFs. Dass ein Trendfilter große Verluste kleiner macht, haben wir an anderer Stelle gesehen.`,
  folge: `Fünf Indikatoren, die alle „kaufen“ sagen, sind keine fünf Gründe. Meist ist es fünfmal derselbe. Und wenn der RSI „überkauft“ meldet, sagen Trendfolger in ${pct(w.trend_kauft_wenn_rsi_ueberkauft, 0)} der Fälle „kaufen“. Man findet also immer einen, der einem recht gibt. In die Fonds kommt nichts davon.`,
  mehr: { label: 'Was bei Kursen ganz unten am Tag passiert', url: '#ibs' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.text === TEXTE[0] ? pct(x.wert, 0) : x.text === TEXTE[1] ? `${num(x.wert, 0)} von 24` : `t = ${s2(x.wert)}`),
  hinweise: [
    `Das Durcheinander steckt in den Formeln: Auf ausgewürfelten Kursen ohne jedes Muster erklären zwei Zahlen sogar ${pct(k.anteil_gewuerfelt, 0)} der 24 Indikatoren.`,
    `Auch ohne Kosten besteht keiner. Der beste ist ${tab[0].name} mit ${plus(tab[0].koennen)} im Jahr (t = ${s2(tab[0].t)}), der schlechteste ${tab.at(-1)!.name} mit ${plus(tab.at(-1)!.koennen)} (t = ${s2(tab.at(-1)!.t)}).`,
    'Ein Paper vom Dezember 2026 (arXiv 2612.02302) prüfte 18 beliebte Chart-Behauptungen auf 12 Werten ab 2019 und fand ebenfalls nichts. Neely und andere sagen die Rendite des ganzen Marktes für den nächsten Monat voraus, nicht einzelne ETFs von Tag zu Tag. Das widerspricht sich also nicht direkt.',
    'Signal zum Schluss, Handel zur Eröffnung am nächsten Tag, 0,05 % Kosten je Weg, Geld ohne Position liegt im Geldmarkt.',
    `Das Nein für alle gemeinsam hängt an 2020. Ohne dieses Jahr wären es ${plus(g.ohne_2020.koennen)} im Jahr (t = ${s2(g.ohne_2020.t)}). Jahre streichen gilt aber nicht. Bei gleichem Risiko wie der Markt bleiben über die ganze Zeit ${plus(g.gleiches_risiko.jahr)}.`,
    'Panne: Die Regeln waren vor dem Rechnen geschrieben, kamen durch einen leeren Commit aber erst ins Repo, als der erste Lauf schon fertig war. Die Ergebnisse hatte bis dahin niemand geöffnet. Beweisen lässt sich das aus dem Repo nicht, deshalb steht es hier.',
    'Ein zweiter Agent hat nur nach den Regeln nachgerechnet und kommt auf dasselbe Urteil. Er fand einen Fehler: Unser Stoch-RSI war geglättet, obwohl das nicht in der Regel stand. Danach haben wir neu gerechnet, das Urteil blieb. Der Vergleich bei gleichem Risiko kam erst nach dem ersten Lauf dazu.',
  ], Bild,
}
