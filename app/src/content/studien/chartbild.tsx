import { useState } from 'react'
import d from '../../data/studien/chartbild.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, GRAU, ROSA, Wahl } from '../../parts/Bilder'
import { Bildchen, Duell, Malen } from '../../parts/Chartbild'
import type { Artikel } from '../blog'

type S = 'ki' | 'gerade' | 'woche' | 'monat' | 'momentum'
const b = d.bild, k = d.kennzahlen, g = b.signale
const NAME: Record<S, string> = { ki: 'Die KI', gerade: 'Gerade Formel ohne Bild', woche: 'Wochen-Umkehr', monat: 'Monats-Umkehr', momentum: 'Momentum' }, ALLE = Object.keys(NAME) as S[], REGELN: S[] = ['woche', 'monat', 'momentum']
const beste = REGELN.reduce((a, x) => (g[x].sharpe > g[a].sharpe ? x : a)), vz = (x: number, s = 1) => `${x > 0 ? '+' : ''}${pct(x, s)}`
const ANSICHT = { sharpe: 'Vor Kosten', netto: 'Nach Kosten' } as const

function Bild() {
  const [a, setA] = useState<keyof typeof ANSICHT>('sharpe')
  return (
    <div className="bild">
      <h3>Du gegen die KI</h3>
      <Duell karten={b.spiel} />
      <p className="note">Ausgeloste echte Testbilder, ohne Namen und Datum. So sieht das Netz einen Chart.</p>
      <h3>Wer sortiert die Aktien besser?</h3>
      <Wahl name="Ansicht" werte={Object.entries(ANSICHT) as [keyof typeof ANSICHT, string][]} an={a} setzen={setA} />
      <Balken zeig={(x) => (a === 'sharpe' ? num(x) : vz(x))} reihen={ALLE.map((s) => ({ name: NAME[s], wert: g[s][a], farbe: s === 'ki' ? GELB : s === 'gerade' ? BLAU : GRAU }))} />
      <p className="note">{a === 'sharpe' ? 'Sharpe Ratio: Rendite je Schwankung. Über 1 ist sehr gut, um null ist Zufall. Gekauft zum selben Schlusskurs, mit dem das Bild endet.' : 'Rendite pro Jahr, einen Tag später gekauft, 0,1 % Kosten je Kauf und Verkauf.'}</p>
      <h3>Lieblinge und Verlierer der KI</h3>
      <div className="paar"><div><Bildchen punkte={b.lieblinge.flat()} label="Durchschnitt der Lieblingsbilder" /><b>„Steigt!“</b>die oberen zehn Prozent</div><div><Bildchen punkte={b.verlierer.flat()} label="Durchschnitt der ungeliebten Bilder" /><b>„Fällt!“</b>die unteren zehn Prozent</div></div>
      <p className="note">Tausende Bilder übereinandergelegt. Je heller, desto öfter war dort ein Punkt.</p>
      <h3>Mal der KI einen Chart</h3>
      <Malen g={d.netz} grenzen={d.netz.grenzen_p as [number, number]} />
      <p className="note">Zieh die fünf Punkte. Eins der fünf Netze rechnet direkt in deinem Browser, nichts wird verschickt.</p>
      <h3>Die KI Jahr für Jahr</h3>
      <Balken zeig={(x) => vz(x, 0)} reihen={Object.entries(b.jahre).map(([j, v]) => ({ name: j, wert: v.ki, farbe: v.ki < 0 ? ROSA : GELB }))} />
      <p className="note">Vorsprung der oberen vor den unteren zehn Prozent, vor Kosten, aufs Jahr gerechnet.</p>
    </div>
  )
}

const TEXTE = ['Die KI findet überhaupt etwas, auch im ungünstigen Fall', `Besser als ${NAME[beste]}, die stärkste einfache Regel`, 'Nach Kosten bleibt etwas übrig']
export const artikel: Artikel = {
  idee: 'Drei Forscher malen Aktienkurse als kleine Schwarz-Weiß-Bilder und lassen ein Bildnetz raten, ob die Aktie danach steigt. Solche Netze erkennen sonst Katzen auf Fotos. Niemand sagt dem Netz, worauf es achten soll. Im Original schlug es jede bekannte Regel deutlich: Sharpe Ratio 1,5 gegen 0,8 bei großen Firmen und 7,2 gegen 2,8, wenn winzige Firmen gleich viel zählen. Die Sharpe Ratio ist die Rendite je Schwankung.',
  titel: 'Jiang, Kelly, Xiu (2023): (Re-)Imag(in)ing Price Trends', url: 'https://economics.yale.edu/sites/default/files/2023-11/The%20Journal%20of%20Finance%20-%202023%20-%20JIANG%20-%20Re%25E2%2580%2590%20Imag%20in%20ing%20Price%20Trends_0.pdf',
  gegen: { label: 'Divecha, „Pattern“: offener Nachbau mit großen US-Aktien bis 2026', url: 'https://github.com/ArjunDivecha/Pattern' },
  antwort: `${d.urteil === 'haelt' ? 'Ja.' : d.urteil === 'teils' ? 'Zum Teil.' : 'Nein.'} Die Lieblingsaktien der KI liefen seit Juni 2018 im Schnitt ${pct(g.ki.rendite)} pro Jahr besser als die, die sie am wenigsten mochte, vor Kosten. Das kann Zufall sein, die Spanne reicht von ${pct(k.intervall[0], 0)} bis ${pct(k.intervall[1], 0)}. Die simple ${NAME[beste]} (kaufe, was im letzten Monat gefallen ist) schaffte ${pct(g[beste].rendite)}. Beim Raten liegt die KI in ${pct(k.treffer_ki_50)} der Fälle richtig. Wer immer „steigt“ sagt, kommt auf ${pct(k.steigend.test)}.`,
  haken: `Das Netz musste sich alles selbst beibringen und landete bei einer alten Regel: Was diese Woche gefallen ist, kommt zurück. Das sieht man oben an den beiden Durchschnittsbildern. Es tauscht jede Woche fast alles aus, das kostet. Einen Tag später gekauft und mit 0,1 % je Kauf und Verkauf ${g.ki.netto < 0 ? `wird daraus ein Minus von ${pct(-g.ki.netto, 0)}` : `bleiben ${pct(g.ki.netto, 0)}`} pro Jahr. Fair bleiben: Das Original lernte auf allen US-Aktien der 1990er, auch den winzigen, und mit viel mehr Bildern. Wir haben ${num(k.aktien, 0)} größere Firmen und einen Test, der erst 2018 beginnt. An zu wenig Rechenzeit liegt es wohl nicht: Dieselben Angaben als einfache Formel ohne Bild fanden auch nur eine Sharpe Ratio von ${num(g.gerade.sharpe)}.`,
  folge: `In die Fonds und die Aktienbewertung kommt davon nichts. Auch die ${NAME[beste]} ist kein Geschenk, nach Kosten bleiben ${pct(g[beste].netto)} pro Jahr bei ${pct(g[beste].schwankung, 0)} Schwankung. Mitnehmen kann man trotzdem etwas: Ein gutes Ergebnis aus den 1990ern mit winzigen Aktien sagt wenig über große Aktien heute.`,
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 0.8 ? `in ${pct(x.wert, 0)} der Mischungen, Grenze 80\u00a0%` : `${vz(x.wert)} pro Jahr`),
  hinweise: [...d.hinweise, `Das Netz: zwei Filterschichten, ${num(k.gewichte, 0)} Gewichte, gebaut wie im Paper. Fünf Netze haben gelernt, ihr Mittel zählt. Gelernt haben sie auf ${num(k.lernbilder, 0)} Bildern, getestet wurde auf ${num(k.testbilder, 0)}.`,
    `Jedes Netz für sich kommt auf eine Sharpe Ratio zwischen ${num(Math.min(...k.einzelne_netze.map((x) => x.sharpe)))} und ${num(Math.max(...k.einzelne_netze.map((x) => x.sharpe)))}.`,
    `Nur die Großen aus dem S&P 500: KI ${num(b.gross.ki.sharpe)}, ${NAME[beste]} ${num(b.gross[beste].sharpe)}. Nur die Kleinen aus dem S&P 600: KI ${num(b.klein.ki.sharpe)}, ${NAME[beste]} ${num(b.klein[beste].sharpe)}.`,
    'Im Original war schon die einfache Formel ohne Bild fast so gut wie das Netz, wenn große Firmen mehr zählen (Sharpe Ratio 1,60 gegen 1,49).'], Bild,
}
