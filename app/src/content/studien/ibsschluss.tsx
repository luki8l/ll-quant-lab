import d from '../../data/studien/ibsschluss.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, e = k.ehrlich, p = k.perfekt, h = k.halten, v = k.vergleich, o = k.ohne_2020
const s2 = (x: number) => num(x, 2)
const datum = (x: string) => { const [j, m, t] = x.split('-'); return `${Number(t)}.${Number(m)}.${j}` }
const KOSTEN = [['k0', 'Ohne Kosten'], ['k1', '1 Basispunkt pro Weg'], ['k2', '2 Basispunkte'], ['k5', '5 Basispunkte, unsere Regel']] as const

function Bild() {
  return (
    <div className="bild">
      <h3>Drei Viertel des Gewinns bleiben</h3>
      <Zahlen liste={[['Vom Gewinn bleibt', pct(k.anteil_gewinn, 0)], ['Sharpe ohne Kosten', s2(e.k0.sharpe)], ['Kaufen und halten', s2(h.sharpe)]]} />
      <p className="note">Entscheidung um 15:50 Uhr New Yorker Zeit, Kauf zum Schlusskurs. {num(e.k0.tage, 0)} Handelstage vom {datum(d.von)} bis {datum(d.bis)}, 15 ETFs, alles nach der ersten Veröffentlichung des Effekts.</p>
      <h3>Alles hängt an den Kosten</h3>
      <div className="memotabelle" role="table" aria-label="Sharpe-Verhältnis nach Kosten">
        <div role="row" className="kopf"><span role="columnheader">Sharpe</span><span role="columnheader">Ehrlich</span><span role="columnheader">t</span><span role="columnheader">Perfekt</span></div>
        {KOSTEN.map(([q, name]) => <div role="row" key={q}><span role="cell">{name}</span><span role="cell">{s2(e[q].sharpe)}</span><span role="cell">{s2(e[q].t)}</span><span role="cell">{s2(p[q].sharpe)}</span></div>)}
      </div>
      <p className="note">Ehrlich: Signal um 15:50 Uhr. Perfekt: Signal aus dem fertigen Schlusskurs, wie in Nr. 36, das kann niemand handeln. Halten kommt auf {s2(h.sharpe)}. Ab {num(k.schwelle_bp ?? 0, 1)} Basispunkten pro Weg bleibt nichts mehr.</p>
      <h3>Später entscheiden ist besser</h3>
      <Balken zeig={s2} von={0} reihen={Object.entries(k.zeiten).map(([z, x]) => ({ name: `${z} Uhr`, wert: x.k0.sharpe, farbe: GRAU, notiz: `t = ${s2(x.k0.t)}` }))} />
      <p className="note">Sharpe-Verhältnis ohne Kosten, je nachdem, wann das Signal gelesen wird. Gekauft wird immer zum Schluss.</p>
      <h3>Wer hat das Signal gesehen?</h3>
      <Balken zeig={(x) => `${num(x, 0)} bp`} von={0} reihen={([['Beide', v.beide], ['Nur das perfekte', v.nur_perfekt], ['Nur das ehrliche', v.nur_ehrlich], ['Keines', v.keiner]] as const).map(([name, x]) => ({ name, wert: x.bp, farbe: GRAU, notiz: `${num(x.tage, 0)} Tage` }))} />
      <p className="note">Mittlere Rendite bis zum nächsten Schluss in Basispunkten, je ETF und Tag. {pct(v.treffer_ehrlich, 0)} der ehrlichen Signale stimmen auch nach dem Schluss noch.</p>
      <h3>Jahr für Jahr</h3>
      <Balken zeig={(x) => pct(x, 1)} reihen={Object.entries(d.bild.jahre).map(([j, x]) => ({ name: j, wert: x.ehrlich, farbe: GRAU, notiz: `mit 5 Basispunkten ${pct(x.ehrlich_kosten, 1)}` }))} />
      <p className="note">Rendite der ehrlichen Fassung ohne Kosten. Im Schnitt sind nur {pct(k.einsatz, 0)} des Geldes investiert.</p>
    </div>
  )
}

const TEXTE = ['Ehrlich um 15:50 Uhr, ohne Kosten: besser als Halten und t ≥ 2', 'Dasselbe mit 5 Basispunkten pro Weg']
export const artikel: Artikel = {
  idee: 'Gestern hielt eine Strategie: ETFs kaufen, wenn der Tag ganz unten schließt, und am nächsten Tag wieder verkaufen. Der Haken war, dass man den Schlusskurs erst kennt, wenn es zum Kaufen zu spät ist. Hier machen wir es ehrlich. Um 15:50 Uhr, zehn Minuten vor Schluss, schauen wir, wo der Kurs in der Spanne des Tages liegt. Liegt er in den untersten 10 %, geht eine Order zum Schlusskurs raus.',
  titel: 'Quantpedia (2026): The Internal Bar Strength Effect, Thirteen Years Later', url: 'https://quantpedia.com/buy-the-panic-skip-the-euphoria-the-internal-bar-strength-effect-thirteen-years-later-2013-2026/',
  gegen: { label: 'Kinlay (2019)', url: 'https://jonathankinlay.com/?p=2199' },
  antwort: `Teils, nach unserer Regel. Der Effekt ist echt und man kann ihn erwischen: Von dem Gewinn, den das perfekte Signal bringt, bleiben ${pct(k.anteil_gewinn, 0)} übrig. Ohne Kosten kommt die ehrliche Fassung auf ein Sharpe-Verhältnis von ${s2(e.k0.sharpe)} (t = ${s2(e.k0.t)}), Halten auf ${s2(h.sharpe)}. Mit 5 Basispunkten pro Weg sind es nur noch ${s2(e.k5.sharpe)} (t = ${s2(e.k5.t)}).`,
  haken: `Die Kosten entscheiden, und die kennen wir nur ungefähr. Mit 2 Basispunkten liegt die Strategie bei ${s2(e.k2.sharpe)} und damit etwa gleichauf mit dem Halten, mit 5 klar darunter. Wer das handeln will, muss also zuerst messen, was eine Order zum Schlusskurs in diesen ETFs wirklich kostet. Dazu kommt 2020: Ohne dieses Jahr sinkt das Sharpe-Verhältnis ohne Kosten auf ${s2(o.ehrlich.k0.sharpe)}, Halten liegt dann bei ${s2(o.halten.sharpe)}.`,
  folge: `Das ist der erste kurzfristige Handelseffekt im Lab, der eine ehrliche Ausführung überlebt, wenn auch nur bei niedrigen Kosten. In die Fonds kommt er nicht, die sind bis Ende 2027 eingefroren. Der nächste Schritt wäre ein Papierdepot, das jeden Tag um 15:50 Uhr entscheidet und die echten Schlusskurse mitschreibt.`,
  mehr: { label: 'Zur ersten Fassung mit dem perfekten Signal', url: '#ibs' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `${s2(x.wert)} gegen ${s2(x.grenze ?? 0)}`,
  hinweise: [
    `Wer um 15:51 Uhr direkt am Markt kauft statt zum Schlusskurs, kommt ohne Kosten auf ${s2(k.kauf_1551.k0.sharpe)}, mit 5 Basispunkten auf ${s2(k.kauf_1551.k5.sharpe)}.`,
    `Die Strategie setzt ihr Geld rund ${num(k.umschlag_jahr, 0)}-mal im Jahr um, Käufe und Verkäufe zusammen. Deshalb wirken schon kleine Kosten stark.`,
    'Zwei Fragen, fünf Uhrzeiten und vier Kostenstufen: Nur 15:50 Uhr und 5 Basispunkte waren vorher als Messlatte festgelegt. Die übrigen Zahlen sind Bericht, kein Urteil.',
    'Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil. Er fand kleine Fehler bei den Verkaufskosten und beim Kauf um 15:51 Uhr. Behoben, am Urteil änderte das nichts (siehe Nachtrag).',
    'Minutenkurse aus der freien Sammlung syncster-data auf Hugging Face, Tageskurse von Yahoo, bereinigt um Dividenden.',
  ], Bild,
}
