import d from '../../data/studien/ausbruch.json'
import { num, pct } from '../../lib/fmt'
import { EineMinute } from '../../parts/Ausbruch'
import { BLAU, GELB, Glaeser, GRAU, Kurve, ROSA, Stufen, Wolke } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, o = k.original, z = k.zufall, u = k.umbau, un = k.unklare_trades, b = d.bild
const s2 = (x: number) => num(x, 2), geld = (x: number) => `${num(x, 0)} $`, mal = (x: number) => `${x > 0 ? '+' : ''}${num(x * 100, 0)} %`, tsd = (x: number) => (x < 1000 ? geld(x) : `${num(x / 1000, 0)} Tsd.`), hundert = (l: number[]) => l.map((x) => (100 * x) / l[0])
const mitte = (l: number[]) => [...l].sort((x, y) => x - y)[Math.floor(l.length / 2)], schnitt = (l: number[]) => l.reduce((a, x) => a + x, 0) / l.length
const fee = { gnaedig: o.gnaedig.paperkosten.paper, sauber: o.sauber.paperkosten.paper, streng: o.streng.paperkosten.paper }, wurf = z.gnaedig.map((x) => x.paper), wurfMitte = mitte(wurf.map((x) => x.aus_25000)), hoch = fee.gnaedig.aus_25000
const ueber = (art: 'sauber' | 'streng' | 'gnaedig', zeit: 'paper' | 'danach') => o[art].ohne[zeit].R - schnitt(k.zufall_frei[art][zeit]), rest = (zeit: 'paper' | 'danach') => (['sauber', 'streng', 'gnaedig'] as const).map((a) => ueber(a, zeit)).sort((x, y) => x - y)
const prozente = wurf.map((x) => x.gesamt).sort((x, y) => x - y), stufenHoch = k.stufen[0].sauber.paper.aus_25000
const varianten = Object.entries(k.varianten), folge = wurf.map((x, i) => ({ i, g: x.gesamt })).sort((x, y) => x.g - y.g), zieh = [folge[0], folge[2], folge[4]].map((x) => hundert(b.zufall_gnaedig[x.i]))

function Bild() {
  return (
    <div className="bild">
      <h3>Eine Regel, vier Ergebnisse</h3>
      <Glaeser strich={25000 / hoch} liste={[{ name: 'Gnädig gerechnet', stand: 1, wert: tsd(hoch), farbe: GELB }, { name: 'Gnädig, auf reinem Zufall', stand: wurfMitte / hoch, wert: tsd(wurfMitte), farbe: GRAU }, { name: 'Eindeutig gerechnet', stand: fee.sauber.aus_25000 / hoch, wert: tsd(fee.sauber.aus_25000), farbe: BLAU }, { name: 'Streng gerechnet', stand: fee.streng.aus_25000 / hoch, wert: tsd(fee.streng.aus_25000), farbe: ROSA }]} />
      <p className="note">Was aus 25.000 Dollar wurde (gestrichelt ist der Start), 2016 bis 2023, mit der Gebühr des Papers und ohne Spanne. Dieselben Aktien, dieselben Tage. Anders ist nur, wie man eine einzige Minute behandelt. Beim Zufall ist es die mittlere von fünf Ziehungen.</p>
      <h3>Die eine Minute</h3>
      <EineMinute />
      <p className="note">Beide Wege ergeben dieselbe Kerze. Gnädig heißt: Man nimmt immer den ersten Weg an. Streng heißt: immer den zweiten. Eindeutig heißt: Man kauft erst zu Beginn der nächsten Minute, dann ist nichts mehr unklar.</p>
      <h3>Gewinn aus dem Nichts</h3>
      <Kurve label="Gnädig gerechnet auf echten Kursen und auf Zufallskursen, dazu die eindeutige Rechnung" k={{ start: b.start, reihen: { echt: hundert(b.paper_gnaedig), z0: zieh[0], z1: zieh[1], z2: zieh[2], klar: hundert(b.paper_sauber) } }} linien={[['echt', 'Echte Kurse, gnädig', GELB], ['z2', 'Zufall, beste Ziehung', GRAU], ['z1', 'mittlere', GRAU], ['z0', 'schlechteste', GRAU], ['klar', 'Echte Kurse, eindeutig', BLAU]]} />
      <p className="note">Die Zufallskurse schwanken in jeder Minute so stark wie die echten, haben aber kein Muster. Dort kann niemand gewinnen. Gnädig gerechnet steigen sie trotzdem.</p>
      <h3>Was echte Kosten tun</h3>
      <Stufen name="Kosten je Kauf und je Verkauf" farbe={BLAU} start={4} stufen={k.stufen} zeig={(s) => `${num(s.bp / 100, s.bp === 7.5 ? 3 : 2)} %`} kind={(s) => <Glaeser strich={25000 / stufenHoch} liste={[{ name: 'Jahre des Papers', stand: s.sauber.paper.aus_25000 / stufenHoch, wert: geld(s.sauber.paper.aus_25000), farbe: BLAU }, { name: 'Seit 2024', stand: s.sauber.danach.aus_25000 / stufenHoch, wert: geld(s.sauber.danach.aus_25000), farbe: BLAU }]} />} />
      <p className="note">Eindeutig gerechnet. Der Stopp liegt im Mittel nur {num(k.risiko_bp / 100, 2)} % vom Einstieg entfernt. Da zählt jeder Hundertstelprozentpunkt. Wir rechnen mit 0,05 % je Weg.</p>
      <h3>Lässt es sich ohne Stopp retten?</h3>
      <Wolke label="t-Werte von 40 Varianten in der Suchzeit und in der Prüfzeit" punkte={varianten.map(([n, v]) => ({ x: v.suche.t, y: v.pruefung.t, farbe: n === u.sieger ? ROSA : BLAU, name: n === u.sieger ? 'Gewählt' : undefined }))} x={[-7, 3, 't-Wert 2016 bis 2021', (v) => num(v, 0)]} y={[-7, 3, 't-Wert ab 2022', (v) => num(v, 0)]} />
      <p className="note">Jeder Punkt ist eine von 40 Arten, dieselben Aktien ohne engen Stopp zu handeln, nach Kosten. Für einen Beleg müsste ein Punkt ganz oben rechts liegen, bei 2 und mehr.</p>
    </div>
  )
}

const TEXTE = ['Original, eindeutig gerechnet, seit 2024: nach Kosten über null, t ≥ 2', 'Beste von 40 Varianten ohne engen Stopp, seit 2022: nach Kosten über null, t ≥ 2']
export const artikel: Artikel = {
  idee: 'Jeden Morgen die 20 US-Aktien mit dem ungewöhnlichsten Umsatz. Nach fünf Minuten kaufen, was nach oben ausbricht, und leer verkaufen, was nach unten ausbricht. Enger Stopp, abends alles raus. Ein Paper kommt damit von 2016 bis 2023 auf 1.637 % Gewinn.',
  titel: 'Zarattini, Barbon, Aziz (2024): A Profitable Day Trading Strategy For The U.S. Equity Market', url: 'https://www.alexandria.unisg.ch/handle/20.500.14171/122125',
  gegen: { label: 'Nachbau mit Einzelkursen: seit 2024 schon vor Kosten null', url: 'https://github.com/OMV0601/ORB/blob/main/RESULTS.md' },
  antwort: `Nein. Wir kommen zwar auf ${mal(fee.gnaedig.gesamt)}, aber nur, wenn wir im Zweifel immer zu unseren Gunsten rechnen. Mit derselben Rechnung machen auch reine Zufallskurse ${mal(prozente[0])} bis ${mal(prozente.at(-1)!)}. Eindeutig gerechnet bleiben ${mal(fee.sauber.gesamt)} in acht Jahren, und mit einer kleinen Spanne von 0,05 % je Kauf und Verkauf geht fast alles verloren.`,
  haken: `Der Unterschied steckt in ${pct(un.anteil, 0)} der Trades. Dort liegen Einstieg und Stopp in derselben Minute, und Minutenkurse zeigen nicht, was zuerst kam. Zufall erklärt aber nicht alles: In den Jahren des Papers lagen die echten Kurse vor Kosten in allen drei Rechnungen etwas darüber, um ${pct(rest('paper')[0], 0)} bis ${pct(rest('paper')[2], 0)} des riskierten Betrags je Trade. Nur kostet schon die Gebühr ${pct(o.sauber.ohne.paper.R - o.sauber.paperkosten.paper.R, 0)}. Seit 2024 ist kein klarer Vorsprung mehr da.`,
  folge: `In die Fonds kommt nichts davon. Mitnehmen können wir etwas anderes: Jede Regel mit engem Stopp muss bei uns ab jetzt zuerst auf Zufallskursen null ergeben. Schafft sie das nicht, misst der Test nur sich selbst.`,
  mehr: { label: 'Der „heilige Gral“ derselben Autoren', url: '#vwap' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `t = ${s2(x.wert)}`,
  hinweise: [
    `Wie das Paper die unklare Minute behandelt und mit welchen Kerzen es rechnet, steht dort nicht. Wir sagen also nicht, dass es so gerechnet hat. Dass wir gnädig in die Nähe kommen, beweist auch nichts: Legt man den Kaufauftrag nur einen Cent höher, werden aus ${mal(fee.gnaedig.gesamt)} schon ${mal(k.ein_cent.gnaedig.paper.gesamt)}.`,
    `In den ${num(un.zahl, 0)} unklaren Trades gewinnt die gnädige Rechnung im Schnitt das ${num(un.R_gnaedig, 1)}-Fache des riskierten Betrags, die strenge verliert ihn jedes Mal ganz. In allen anderen Trades liegt der Schnitt bei ${s2(un.R_uebrige)}.`,
    `Ohne engen Stopp: Die beste der 40 Varianten (gegen die Lücke über Nacht, 20 Tage halten) brachte schon bei der Auswahl fast nichts (t = ${s2(u.suche.t)}) und danach auch nicht (t = ${s2(u.pruefung.t)}). Keine einzige kam seit 2022 auf t = 2.`,
    'Nebenbei fiel in der Nachrechnung auf: Kleine Aktien, die über Nacht hochspringen, fallen danach oft zurück. Das läuft ab Januar 2027 als Teil 3 im Papierdepot mit, weil sich so ein Fund nur mit neuen Daten prüfen lässt.',
    'Ein anderer Nachbau mit Einzelkursen fand bis 2023 einen kleinen echten Vorteil vor Kosten und seit 2024 keinen mehr. Das passt zu unserem Bild.',
    'Minutenkurse aus der freien Sammlung syncster-data. Firmen, die es nicht mehr gibt, fehlen fast ganz, 2016 deutlich mehr als heute. Leihgebühren für Leerverkäufe sind nicht enthalten.',
    'Der Vergleich mit Zufallskursen kam erst nach dem ersten Lauf dazu und zählt nicht für das Urteil. Der wahre Gewinn auf diesen Kursen ist im Mittel null, das haben wir mitgemessen. Eine erste Fassung mit gespiegelten Minuten haben wir verworfen, weil Ausbrüche darin zu oft weiterliefen.',
    'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet, auch die Zufallskurse. Urteil und Kernaussage stimmen überein, mit ruhigeren Zufallskursen kommt er auf 118 bis 363 %. Er fand Datenfehler bei Splits und bei einer Aktie mit gemischten Kursen. Die sind behoben, danach haben wir neu gerechnet.',
  ], Bild,
}
