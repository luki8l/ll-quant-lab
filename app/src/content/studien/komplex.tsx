import { useEffect, useRef, useState } from 'react'
import d from '../../data/studien/komplex.json'
import { num } from '../../lib/fmt'
import { GRAU, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, h = k.haupt.alles, b = d.bild
const MODELL = 'var(--ink)'
const jm = (x: string | number) => { const s = String(x); return `${['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'][Number(s.slice(4, 6)) - 1]} ${s.slice(0, 4)}` }
const t2 = (x: number) => num(x, 2)
type Zeile = { monate: number; sharpe: number; sharpe_markt: number; alpha_t: number; ir: number; alpha_t_mom: number; korrelation: number } | null
const TEILE: [string, Zeile][] = [['1930 bis 1974', k.haupt['1930_1974']], ['1975 bis 2020', k.haupt['1975_2020']], ['Ab 2021', k.haupt.ab_2021]]
const VARIANTEN: [string, Zeile][] = [['Hauptzeile, z = 10³', h], ['Ohne Schrumpfung, z = 10⁻³', k.ridgeless.alles], ['Rohrenditen wie bei Nagel', k.roh.alles], ['Zufallsreihen statt Prädiktoren', k.kontrolle.alles]]
const spaet = k.haupt.ab_2021

function Bild() {
  return (
    <div className="bild">
      <h3>Ein Alpha, das an Momentum hängt</h3>
      <Zahlen liste={[['Alpha gegen den Markt', `t = ${t2(h.alpha_t)}`], ['Mit Momentum dazu', `t = ${t2(h.alpha_t_mom)}`], ['Korrelation mit Momentum', num(h.korrelation, 2)]]} />
      <p className="note">{num(h.monate, 0)} Monate von {jm(d.von)} bis {jm(d.bis)}. {num(k.p, 0)} Merkmale, gelernt in je {k.t} Monaten, Vorhersage gemittelt über {k.ziehungen} Ziehungen. t-Werte mit Newey-West. Ab t = 2 gilt ein Ergebnis bei uns als belastbar.</p>
      <h3>Worauf das Modell schaut</h3>
      <Lags />
      <h3>Wann es verdient hat</h3>
      <div className="memotabelle" role="table" aria-label="Die Strategie in drei Zeitabschnitten">
        <div role="row" className="kopf"><span role="columnheader">Zeit</span><span role="columnheader">Sharpe</span><span role="columnheader">Alpha-t</span><span role="columnheader">mit Mom.</span></div>
        {TEILE.map(([n, x]) => x && <div role="row" key={n}><span role="cell">{n}<small> · {num(x.monate, 0)} Monate</small></span><span role="cell">{t2(x.sharpe)}</span><span role="cell">{t2(x.alpha_t)}</span><span role="cell">{t2(x.alpha_t_mom)}</span></div>)}
      </div>
      <p className="note">Sharpe: Rendite durch Schwankung pro Jahr. Der Markt selbst kam in denselben Abschnitten auf {TEILE.map(([n, x]) => x && `${t2(x.sharpe_markt)} (${n.toLowerCase()})`).filter(Boolean).join(', ')}. Alpha-t: t-Wert des Alphas gegen den Markt, rechts mit Nagels Momentum in der Regression.</p>
      <h3>Andere Einstellungen</h3>
      <div className="memotabelle" role="table" aria-label="Varianten der Rechnung">
        <div role="row" className="kopf"><span role="columnheader">Variante</span><span role="columnheader">Sharpe</span><span role="columnheader">Alpha-t</span><span role="columnheader">mit Mom.</span></div>
        {VARIANTEN.map(([n, x]) => x && <div role="row" key={n}><span role="cell">{n}</span><span role="cell">{t2(x.sharpe)}</span><span role="cell">{t2(x.alpha_t)}</span><span role="cell">{t2(x.alpha_t_mom)}</span></div>)}
      </div>
      <p className="note">Alle über den ganzen Zeitraum. Zufallsreihen: 15 erfundene Reihen, so träge wie die echten Prädiktoren, aber ohne jede Information und mit immer gleicher Schwankung.</p>
    </div>
  )
}

/** Mittleres Gewicht des Modells auf jede der letzten zwölf Renditen, daneben die Gewichte von Nagels Momentum. */
function Lags() {
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(640)
  useEffect(() => { const ro = new ResizeObserver(() => setW(ref.current?.clientWidth || 640)); ro.observe(ref.current!); return () => ro.disconnect() }, [])
  const m = b.gewichte.z1e3, n = b.nagel, H = 220, L = 36, R = W - 8, T = 14, B = H - 34
  const hoch = Math.ceil(Math.max(...m, ...n) * 20) / 20, X = (i: number) => L + ((i + 0.5) / 12) * (R - L), Y = (v: number) => B - (v / hoch) * (B - T), bw = Math.max(4, ((R - L) / 12) * 0.32)
  const ticks = [0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4].filter((v) => v <= hoch + 1e-9).filter((v, i, a) => a.length <= 4 || i % 2 === 0)
  return (
    <figure className="pfade">
      <svg ref={ref} height={H} role="img" aria-label={`Gewicht auf die jüngste Rendite: Modell ${num(m[0] * 100, 0)} %, Nagels Momentum ${num(n[0] * 100, 0)} %. Auf die zwölfte: ${num(m[11] * 100, 0)} % und ${num(n[11] * 100, 0)} %.`}>
        {ticks.map((v) => <g key={v}><line x1={L} x2={R} y1={Y(v)} y2={Y(v)} stroke="var(--line)" /><text x={L - 6} y={Y(v) + 4} textAnchor="end" fontSize="13" fill="var(--soft)">{num(v * 100, 0)}</text></g>)}
        {m.map((v, i) => <g key={i}>
          <rect x={X(i) - bw - 1} y={Y(Math.max(0, v))} width={bw} height={Math.abs(Y(v) - Y(0))} rx={2} fill={MODELL} />
          <rect x={X(i) + 1} y={Y(n[i])} width={bw} height={Y(0) - Y(n[i])} rx={2} fill={GRAU} />
          {(i === 0 || (i + 1) % 3 === 0) && <text x={X(i)} y={B + 18} textAnchor="middle" fontSize="13" fill="var(--soft)">{i + 1}</text>}
        </g>)}
      </svg>
      <figcaption className="note"><span className="punkt dunkel" style={{ opacity: 1 }} aria-hidden="true" /> Modell, gemittelt über alle Monate <span className="punkt grau" aria-hidden="true" /> Momentum nach Nagel. Waagrecht: wie viele Monate zurück, 1 ist der letzte. Senkrecht: Anteil am Gewicht in Prozent. Niemand hat dem Modell gesagt, dass jüngere Renditen zählen. Es ergibt sich von selbst aus der Methode.</figcaption>
    </figure>
  )
}

const TEXTE = ['Alpha gegenüber dem Markt mit t ≥ 2', 'Das Alpha bleibt mit Momentum in der Regression bei t ≥ 2']
export const artikel: Artikel = {
  idee: 'Die alte Lehrbuchregel sagt: wenige Parameter, sonst passt man das Modell an den Zufall an. Kelly, Malamud und Zhou drehen das um. Aus 15 bekannten Kennzahlen wie Dividendenrendite und Zinsen bauen sie 12.000 zufällige Merkmale und lernen daraus in nur 12 Monaten, wann man in Aktien sein soll. Viel mehr Parameter als Daten, und trotzdem soll es den Markt schlagen. Nagel hält dagegen: Mit so wenig Daten wird daraus von selbst eine Momentum-Strategie, also die Wette, dass es so weitergeht wie zuletzt.',
  titel: 'Kelly, Malamud, Zhou (2024): The Virtue of Complexity in Return Prediction', url: 'https://economics.yale.edu/sites/default/files/2024-01/The%20Journal%20of%20Finance%20-%202023%20-%20KELLY%20-%20The%20Virtue%20of%20Complexity%20in%20Return%20Prediction%20%281%29.pdf',
  gegen: { label: 'Nagel (2025): Seemingly Virtuous Complexity in Return Prediction', url: 'https://bfi.uchicago.edu/wp-content/uploads/2025/08/BFI_WP_2025-104.pdf' },
  antwort: `Teils. Gegen den Markt hat die Strategie von ${jm(d.von)} bis ${jm(d.bis)} ein Alpha mit t = ${t2(h.alpha_t)}, ganz knapp über unserer Grenze von 2. Nimmt man Nagels Momentum mit in die Regression, fällt der t-Wert auf ${t2(h.alpha_t_mom)}. Die beiden Strategien hängen mit ${num(h.korrelation, 2)} zusammen. Was das große Modell kann, kann zum größten Teil auch eine Formel mit einer Zeile.`,
  haken: `Verdient hat die Methode vor allem früh: Bis 1974 lag der t-Wert bei ${t2(k.haupt['1930_1974'].alpha_t)}, von 1975 bis 2020 bei ${t2(k.haupt['1975_2020'].alpha_t)}. ${spaet ? `Nach dem Paper, in den ${num(spaet.monate, 0)} Monaten ab 2021, hat sie verloren (Sharpe ${t2(spaet.sharpe)}, der Markt ${t2(spaet.sharpe_markt)}). Das ist zu kurz für ein Urteil, aber kein gutes Zeichen.` : ''} Unser Information Ratio ist mit ${t2(h.ir)} kleiner als die 0,31 im Paper. Wir rechnen mit eigenen Ziehungen, mit vorsichtigeren t-Werten und bis ${jm(d.bis)}.`,
  folge: 'Für unsere Fonds ändert sich nichts. Preserve und Core haben mit dem Zehn-Monats-Trend schon eine einfache Form von Momentum, und ein Modell mit 12.000 Parametern bringt darüber hinaus nichts Belegbares. Die Lehre ist eine Arbeitsregel: Bevor man ein komplexes Modell feiert, testet man es gegen die einfachste Strategie, die dasselbe tun könnte.',
  mehr: { label: 'Zum Trendfilter von Faber', url: '#faber' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `t = ${t2(x.wert)}`,
  hinweise: [
    `Der Kontrolllauf mit erfundenen Reihen verdient nichts (t = ${t2(k.kontrolle.alles.alpha_t)}), obwohl auch dort die jüngsten Renditen das meiste Gewicht bekommen. Unsere Zufallsreihen schwanken aber immer gleich stark. Nagels Erklärung braucht gerade die wechselnde Unruhe der echten Prädiktoren: Sind sie unruhig, wird die Wette kleiner. Bei ihm behalten künstliche Prädiktoren, die so träge sind und so wechselnd schwanken wie die echten, einen großen Teil des Alphas.`,
    `Ohne Schrumpfung, wie bei Nagel, kommt die Strategie auf t = ${t2(k.ridgeless.alles.alpha_t)}. Mit Rohrenditen statt standardisierter Zielrendite auf t = ${t2(k.roh.alles.alpha_t)}, mit Momentum dazu auf ${t2(k.roh.alles.alpha_t_mom)}. In jeder Variante fällt das Alpha unter 2, sobald Momentum in der Regression steht.`,
    `Die Datei von Goyal, die wir laden, endet im ${jm(k.datei_bis)}. Neuere Daten gibt es auf seiner Seite in einer anderen Datei, die haben wir nicht genommen.`,
    `KMZ mitteln ihre Kennzahlen über 1.000 Ziehungen, wir mitteln die Vorhersage über ${k.ziehungen}. Bei ${num(k.p, 0)} Merkmalen unterscheiden sich die Ziehungen kaum.`,
    'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet und kommt zum selben Urteil. Er teilt die Prädiktoren durch ihre Streuung seit dem ersten Monat in der Datei, teils ab 1871, wir wie KMZ erst ab 1926. Damit liegt sein Alpha etwas höher, fällt mit Momentum aber ebenfalls unter 2. Mit reinen Irrfahrten als Eingaben fand er wieder ein Alpha, das mit Momentum verschwindet. Die Trägheit der Eingaben reicht also schon.',
    'Nur Kennzahlen, keine Reihen: Die Renditen stammen aus CRSP über die Datei von Goyal.',
  ], Bild,
}
