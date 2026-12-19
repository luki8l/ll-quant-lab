import { useState } from 'react'
import d from '../../data/studien/hebel.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GRAU, ROSA, Stufen, Wahl, Wolke, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const b = d.bild, k = d.kennzahlen, j = b.seit1926, NAMEN = { SSO: 'S&P 500', QLD: 'Nasdaq', DDM: 'Dow Jones', MVV: 'Mittlere Firmen', UWM: 'Kleine Firmen' } as const
type P = keyof typeof NAMEN
const huerde = (s: number) => Math.exp(k.huerde.zins + k.huerde.gebuehr + s * s) - 1
function Bild() {
  const [p, setP] = useState<P>('SSO'), x = b.paare[p], max = Math.max(...b.fenster[p].map((f) => Math.max(...f)), 1)
  return (
    <div className="bild">
      <h3>Jeder Punkt ist ein Start, fünf Jahre gehalten</h3>
      <Wahl name="Index" werte={Object.entries(NAMEN) as [P, string][]} an={p} setzen={setP} />
      <Wolke label="Einfacher ETF gegen zweifachen ETF, Fünf-Jahres-Renditen" diagonale x={[0, Math.ceil(max / 2), 'einfacher ETF', (v) => pct(v, 0)]} y={[-1, Math.ceil(max), 'zweifacher ETF', (v) => pct(v, 0)]} punkte={b.fenster[p].map(([a, c]) => ({ x: a, y: c, farbe: c < a ? ROSA : BLAU }))} />
      <p className="note">Rosa: Der zweifache ETF brachte weniger. Bei diesem Index waren es {pct(x.schlechter, 0)} der {x.fenster} Starts seit 2009. Größter Verlust unterwegs: {pct(-x.gehebelt.maxdd, 0)} statt {pct(-x.einfach.maxdd, 0)}.</p>
      <h3>Und vor 2009? Nachgebaut seit 1926</h3>
      <Balken bis={1} reihen={Object.entries(j.jahrzehnte).map(([z, v]) => ({ name: `Start in den ${z}ern`, wert: v.schlechter, farbe: v.schlechter > 0.5 ? ROSA : GRAU }))} zeig={(v) => pct(v, 0)} />
      <p className="note">Anteil der Starts, bei denen der zweifache Hebel nach fünf Jahren schlechter war. Größter Verlust in hundert Jahren: {pct(-j.maxdd.zweifach, 0)}, ohne Hebel {pct(-j.maxdd.einfach, 0)}.</p>
      <h3>So stark muss es steigen</h3>
      <Stufen name="Schwankung pro Jahr" stufen={[0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.8]} start={1} zeig={(s) => pct(s, 0)} kind={(s) => <Zahlen liste={[['Ab so viel Rendite pro Jahr lohnt sich der 2x-ETF', pct(huerde(s), 0)]]} />} />
      <p className="note">Der S&amp;P 500 schwankt typisch um 15 % im Jahr, eine wilde Einzelaktie um 60 %.</p>
    </div>
  )
}
export const artikel: Artikel = {
  idee: 'Ein 2x-ETF verdoppelt die Bewegung jedes Tages. Die Autoren halten ihn zum Liegenlassen für womöglich ungeeignet. Der Grund ist Rechnen. Fällt ein Index um 10 % und steigt dann um 10 %, fehlt 1 %. Mit doppeltem Hebel fehlen 4 %. Das Paper liefert die Formel dazu.',
  titel: 'Avellaneda, Zhang (2009): Path-dependence of Leveraged ETF Returns', url: 'https://math.nyu.edu/~avellane/LeveragedETF20090515.pdf',
  gegen: { label: 'Murray, Sammon (2026): Measuring Longer-Horizon Leveraged ETF Performance', url: 'https://arxiv.org/pdf/2610.39097' },
  antwort: `Nein, jedenfalls nicht seit 2009. Im mittleren der fünf Index-Paare war der zweifache ETF nur in ${pct(k.median, 0)} der Fünf-Jahres-Zeiträume schlechter. Beim S&P 500 kein einziges Mal, bei kleinen Firmen aber in ${pct(b.paare.UWM.schlechter, 0)}. Die Formel selbst stimmt bis auf weniger als einen Prozentpunkt pro Jahr.`,
  haken: `Seit 2009 sind US-Aktien stark gestiegen. Bauen wir den Hebel bis 1926 nach, war er in ${pct(j.schlechter, 0)} der Zeiträume schlechter, bei Starts in den 2000ern in ${pct(j.jahrzehnte['2000'].schlechter, 0)}. „Kippt“ heißt also nicht „gefahrlos“. Pro Risiko war der einfache ETF bei allen fünf Paaren besser.`,
  folge: 'Die Formel kommt auf jede Aktienseite: So stark müsste die Aktie steigen, damit sich ein 2x-ETF lohnt. Bei wilden Aktien ist diese Hürde absurd hoch.', mehr: { label: 'Zu den Aktien', url: '#aktien' },
  kriterien: d.kriterien, zeigt: (x) => `${pct(x.wert, 0)}, Grenze ${pct(x.grenze!, 0)}`, hinweise: [...d.hinweise, `Unsere Annahme „Kredit kostet 0,5 % über dem Geldmarkt“ passt: Aus dem echten ETF ergeben sich ${num(b.finanzierung.aufschlag * 100)} %, mit großer Unsicherheit.`], Bild,
}
