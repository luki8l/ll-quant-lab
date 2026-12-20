import { useState } from 'react'
import d from '../../data/studien/inflation.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GELB, Glaeser, GRAU, GRUEN, ROSA, Stufen, Wahl, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

type Zeit = 'real' | 'alt' | 'danach'
type A = keyof typeof d.bild.anlagen
const b = d.bild, k = d.kennzahlen, a = b.anlagen, v = b.versicherung, vz = (x: number, s = 0) => `${x > 0 ? '+' : ''}${pct(x, s)}`
const ZEIT: Record<Zeit, [string, string]> = { real: ['2021 bis 2022', `${k.monate} Monate von März 2021 bis Juni 2022, die Preise stiegen um ${pct(k.preise)}`], alt: ['2007 bis 2008', `${k.alt.monate} Monate von September 2007 bis Juli 2008, diese Phase kannte das Paper schon`], danach: ['Das Jahr danach', 'Zwölf Monate nach dem Höhepunkt, also Juli 2022 bis Juni 2023'] }
const RETTER: [A, string][] = [['rohstoffe', 'Roh\u00adstoffe'], ['trend', 'Trend\u00adfolge'], ['energie', 'Energie\u00adaktien'], ['gold', 'Gold'], ['tips', 'TIPS']], OPFER: [A, string][] = [['aktien', 'Aktien'], ['depot', '60/40'], ['staat', 'Staats\u00adanleihen'], ['hochzins', 'Hoch\u00adzins'], ['firmen', 'Firmen\u00adanleihen']]
const VOLL = 1.6
const FONDS: [keyof typeof b.fonds, string][] = [['preserve', 'Preserve'], ['core', 'Core'], ['equity', 'Equity Alpha'], ['digital', 'Digital Assets']], FARBE = { preserve: BLAU, core: GRUEN, equity: GELB, digital: ROSA }
const trend = k.trendfonds.map((t) => b.einzelne[t as keyof typeof b.einzelne]), so_gut = Math.round(k.fenster_so_gut * k.fenster), zwanzig = v.find((x) => x.anteil === 0.2)!

function Bild() {
  const [z, setZ] = useState<Zeit>('real'), glas = (l: [A, string][], gut: boolean) => l.map(([x, name]) => { const r = a[x][z]!; return { name, stand: Math.min(1, (1 + r) / VOLL), wert: num(100 * (1 + r), 0), farbe: r > 0 ? GRUEN : gut ? GELB : ROSA } })
  return (
    <div className="bild">
      <h3>Was 100 Dollar danach noch wert waren</h3>
      <Wahl name="Zeitraum" werte={(Object.keys(ZEIT) as Zeit[]).map((x) => [x, ZEIT[x][0]])} an={z} setzen={setZ} />
      <p className="note">{ZEIT[z][1]}. Alles in Kaufkraft vom Anfang. Die gestrichelte Linie sind die 100 Dollar.</p>
      <h4>Sollten gewinnen</h4>
      <Glaeser liste={glas(RETTER, true)} strich={1 / VOLL} />
      <h4>Sollten verlieren</h4>
      <Glaeser liste={glas(OPFER, false)} strich={1 / VOLL} />
      <p className="note">Grün: mehr Kaufkraft als vorher. Gelb: sollte gewinnen, hat aber verloren. TIPS sind US-Staatsanleihen mit Inflationsausgleich, Hochzins sind Anleihen wackliger Firmen.</p>
      <h3>War das nur Glück?</h3>
      <Balken zeig={(x) => num(x, 0)} reihen={Array.from({ length: 9 }, (_, i) => i).filter((i) => (b.verteilung as Record<string, number>)[i]).map((i) => ({ name: `${i} Treffer`, wert: (b.verteilung as Record<string, number>)[i], farbe: i >= k.treffer ? GELB : GRAU }))} />
      <p className="note">So viele von {k.fenster} anderen Zeiträumen mit {k.monate} Monaten seit Mai 2007 hatten so viele Treffer. In der Inflation waren es {k.treffer} von 10. {k.so_gut_ohne_alt === 0 && so_gut > 0 ? `Die ${so_gut} gleich guten Zeiträume enthalten alle die Inflation von 2007 und 2008. ` : ''}Ohne sie waren es {k.so_gut_ohne_alt} von {k.fenster_ohne_alt}.</p>
      <h3>Was kostet der Schutz?</h3>
      <Stufen name="Anteil Rohstoffe und Trendfolge" stufen={v} start={4} zeig={(x) => pct(x.anteil, 0)} farbe={GRUEN} kind={(x) => <Zahlen liste={[['Inflation 2021/22', vz(x.neu)], ['In ruhigen Zeiten pro Jahr', vz(x.ruhig, 1)], ['Alles zusammen pro Jahr', vz(x.gesamt, 1)], ['Größter Verlust', pct(x.verlust, 0)]]} />} />
      <p className="note">Ein 60/40-Depot, von dem dieser Anteil dauerhaft je zur Hälfte in Rohstoffen und Trendfolge steckt. Nach Abzug der Inflation, seit Mai 2007, ohne Handelskosten.</p>
      <h3>Und unsere Fonds?</h3>
      <Balken zeig={(x) => vz(x, 1)} reihen={[...FONDS.map(([f, name]) => ({ name, wert: b.fonds[f], farbe: FARBE[f] })), { name: '60/40', wert: a.depot.real, farbe: GRAU }]} />
      <p className="note">Dieselben {k.monate} Monate nach Abzug der Inflation, im Rücktest. Die Fonds gibt es erst seit Dezember 2026, sie kannten diese Zeit also schon.</p>
    </div>
  )
}

const TEXTE = ['Rohstoffe und Trendfolge schlagen beide die Inflation', 'Aktien und Anleihen verlieren alle an Kaufkraft', 'Mindestens acht von zehn Tipps stimmen, und das klappt sonst fast nie']
export const artikel: Artikel = {
  idee: `Im Mai 2021 schauten fünf Forscher auf acht US-Inflationsphasen seit 1926 und machten daraus eine Liste: Rohstoffe und Trendfolge gewinnen, Aktien und Anleihen verlieren, Gold und TIPS schützen. Trendfolge heißt: kaufen, was steigt, und auf fallende Kurse wetten bei dem, was fällt, quer über alle Märkte. Genau da lief die nächste Phase an. Bis Juni 2022 stieg die Inflation auf ${pct(k.spitze)}. Wir prüfen die Liste mit Fonds, die damals jeder kaufen konnte.`,
  titel: 'Neville, Draaisma, Funnell, Harvey, Van Hemert (2021): The Best Strategies for Inflationary Times', url: 'https://people.duke.edu/~charvey/Research/Published_Papers/P154_The_best_strategies.pdf',
  gegen: { label: 'Ang, Brière, Signori (2012): Bei einzelnen Aktien hält der Inflationsschutz von gestern nicht', url: 'https://www.nber.org/papers/w17798' },
  antwort: `${d.urteil === 'haelt' ? 'Ja.' : d.urteil === 'teils' ? 'Zum Teil.' : 'Nein.'} Nach Abzug der Inflation brachten Rohstoffe ${pct(a.rohstoffe.real, 0)} und Trendfolge ${pct(a.trend.real, 0)}. Aktien verloren ${pct(-a.aktien.real, 0)}, das klassische Depot aus 60\u00a0% Aktien und 40\u00a0% Anleihen ${pct(-a.depot.real, 0)}, Staatsanleihen sogar ${pct(-a.staat.real, 0)}. ${k.treffer} von 10 Tipps stimmten. Von ${k.fenster} anderen gleich langen Zeiträumen seit 2007 passte die Liste nur in ${so_gut} so gut.`,
  haken: `Daneben lagen ausgerechnet zwei Klassiker: Gold verlor real ${pct(-a.gold.real, 0)}, TIPS ${pct(-a.tips.real, 0)}. TIPS gleichen zwar die Preise aus, aber ihr Kurs fällt, wenn die Zinsen steigen. Bei Trendfolge kommt es auf den Fonds an, die sechs im Test lagen zwischen ${pct(Math.min(...trend), 0)} und ${pct(Math.max(...trend), 0)}. Und der Schutz ist nichts zum Vergessen: Im Jahr nach dem Höhepunkt verloren Rohstoffe real ${pct(-a.rohstoffe.danach, 0)}. Vor allem war das nur eine einzige Inflationsphase, und acht Treffer waren genau unsere Mindestzahl. Ein Beweis ist das nicht.`,
  folge: `Schutz kostet Rendite. Wer immer ${pct(zwanzig.anteil, 0)} in Rohstoffen und Trendfolge hielt, verlor in dieser Phase ${pct(-zwanzig.neu, 0)} statt ${pct(-v[0].neu, 0)}. Dafür blieben in ruhigen Zeiten ${pct(zwanzig.ruhig)} statt ${pct(v[0].ruhig)} pro Jahr. Auch unsere Fonds Preserve (${pct(b.fonds.preserve, 0)}) und Core (${pct(b.fonds.core, 0)}) hätten Kaufkraft verloren. Ein kleiner fester Anteil wird deshalb ein Kandidat für den Vergleich ab 2028. Bis dahin bleiben die Fonds, wie sie sind.`,
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 8 ? `${num(x.wert, 0)} von 10, in ${pct(k.fenster_so_gut, 0)} der anderen Zeiträume` : `${x.erfuellt && x.wert > 0 ? 'der schwächere' : 'der beste'}: ${vz(x.wert)}`),
  hinweise: [...d.hinweise, `Die ${k.fenster} Vergleichszeiträume überlappen sich stark, wirklich unabhängig sind nur rund ${Math.round((k.fenster + k.monate - 1) / k.monate)}.`, `Zur Kontrolle haben wir das Original mit Daten von Ken French nachgerechnet: Aktien brachten in den acht alten Phasen real ${pct(b.original.aktien.phasen)} pro Jahr, sonst ${pct(b.original.aktien.sonst)}. Im Paper stehen −7 und +10\u00a0%.`,
    `Wer erst Ende Juni 2021 kaufte, als 5\u00a0% Inflation schon offiziell waren, hätte mit Rohstoffen bis zum Höhepunkt noch ${pct(a.rohstoffe.ab_bekannt, 0)} geschafft, mit Trendfolge ${pct(a.trend.ab_bekannt, 0)}.`,
    `Rohstoffe: Mittel aus ${k.rohstofffonds.join(', ')}. Trendfolge: Mittel aus ${k.trendfonds.join(', ')}. Wie viel hätte man vorher wissen können? Die grobe Richtung der Jahre 2021 und 2022 kannten wir, als wir die Regeln schrieben.`,
    `Bitcoin verlor in der Phase real ${pct(-a.bitcoin.real, 0)}. Das Paper hielt ihn als Schutz für ungetestet.`, 'Auch Erb und Harvey (2013) warnen vor Gold als Inflationsschutz über übliche Anlagezeiten. Von dieser Arbeit und vom Gegenpaper kennen wir nur die Zusammenfassung.'], Bild,
}
