import { useState } from 'react'
import d from '../../data/studien/vixkurve.json'
import { day, num, pct } from '../../lib/fmt'
import { Balken, GELB, Glaeser, GRAU, Kurve, ROSA, Stufen, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, s = k.svxy, m = k.vixm, s2 = (x: number) => num(x, 2), vz = (x: number, n = 0) => `${x > 0 ? '+' : ''}${pct(x, n)}`
const start = b.crash.findIndex((c) => !c.an), tage = b.crash.slice(Math.max(0, start - 1), start + 4)
const stand = (a: 'wir' | 'immer', bis: number) => tage.slice(0, bis + 1).reduce((v, c) => v * (1 + c[a]), 100)
const schlimm = tage.reduce((a, c) => (c.fonds < a.fonds ? c : a))
const WOCHENTAG = ['Sonntag', 'Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag'], wt = (t: string) => WOCHENTAG[new Date(`${t}T12:00:00Z`).getUTCDay()]

function Crash() {
  const [i, setI] = useState(0), c = tage[i], mit = stand('wir', i), ohne = stand('immer', i)
  return (
    <>
      <div className="chips" role="group" aria-label="Tag">{tage.map((t, j) => <button key={t.tag} aria-pressed={j === i} onClick={() => setI(j)}>{Number(t.tag.slice(8))}. Feb</button>)}</div>
      <Glaeser liste={[{ name: 'mit Signal', stand: (mit / 100) * 0.8, wert: num(mit, 0), farbe: GELB }, { name: 'immer dabei', stand: (ohne / 100) * 0.8, wert: num(ohne, 0), farbe: GRAU }]} strich={0.8} />
      <p className="note lage"><b>{wt(c.tag)}, {day(c.tag)}.</b> Der Fonds {c.fonds < 0 ? 'fällt' : 'steigt'} um {pct(Math.abs(c.fonds), 0)}. {c.investiert ? (c.an ? 'Das Signal ist an, wir sind dabei.' : i === start - Math.max(0, start - 1) ? 'Am Abend kippt das Signal. Verkauft wird einen Tag später.' : 'Das Signal ist aus, zum Schluss wird verkauft.') : 'Wir sind draußen.'}</p>
    </>
  )
}

function Bild() {
  return (
    <div className="bild">
      <h3>Februar 2018 in Zeitlupe</h3>
      <p className="note">Aus 100 Dollar, halb im Fonds und halb in Cash. Tippe die Tage der Reihe nach an.</p>
      <Crash />
      <h3>Fünfzehn Jahre am Stück</h3>
      <Kurve k={b.kurve} linien={[['signal', 'Mit Signal', GELB], ['immer', 'Immer dabei', GRAU]]} label="Wette auf ruhige Märkte mit und ohne Kurven-Signal seit 2012" ab={['2018-02', 'Feb 2018']} />
      <h3>Wie schnell musst du sein?</h3>
      <Stufen name="Verkauft nach" stufen={b.verzug} start={1} zeig={(v) => (v.tage === 0 ? 'sofort' : v.tage === 1 ? '1 Handelstag' : `${v.tage} Handelstagen`)} farbe={GELB} kind={(v) => <Zahlen liste={[['Sharpe Ratio', s2(v.sharpe)], ['Größter Verlust', pct(v.verlust, 0)], ['Immer dabei', s2(s.immer.sharpe)]]} />} />
      <p className="note">Sofort heißt: Signal und Handel zum selben Schlusskurs. Das schafft man praktisch nicht. Schon ein Tag Wartezeit frisst den Vorsprung auf.</p>
      <h3>Steiler ist nicht besser</h3>
      <Balken zeig={(x) => vz(x)} reihen={b.fuenftel.map((f, i) => ({ name: ['Kurve fällt oder ist flach', 'leicht steigend', 'mittel', 'steil', 'sehr steil'][i], wert: f.rendite, farbe: f.rendite > 0 ? GELB : ROSA }))} />
      <p className="note">Alle Tage nach Steilheit in fünf gleich große Gruppen sortiert, dazu die Rendite des Fonds zwei Tage später, aufs Jahr gerechnet. Wäre das Signal gut, würden die Balken von oben nach unten wachsen.</p>
    </div>
  )
}

const TEXTE = ['Der Gewinn ist sicher größer als null', 'Das Signal schlägt stures Halten', 'Es ist kein verstecktes Aktienrisiko']
export const artikel: Artikel = {
  idee: 'Der VIX misst, wie viel Schwankung der Aktienmarkt im nächsten Monat erwartet. Es gibt Fonds, die darauf wetten, dass es ruhiger bleibt als gedacht. Meistens geht das gut, manchmal furchtbar schief. David Simon und Jim Campasano sagten 2013: Schau auf die Kurve. Ist Schwankung für drei Monate teurer als für einen, dann wette. Sonst lass es. Mit Daten bis 2011 klappte das prima. Wir testen es ab 2012, mit Fonds, die jeder kaufen konnte.',
  titel: 'Simon, Campasano (2013): The VIX Futures Basis', url: 'https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2013-Reading/papers/EFMA2013_0164_fullpaper.pdf',
  gegen: { label: 'Augustin, Cheng, Van den Bergen (2021): Volmageddon and the Failure of Short Volatility Products', url: 'https://rpc.cfainstitute.org/research/financial-analysts-journal/2021/volmageddon-failure-short-volatility-products' },
  antwort: `${d.urteil === 'haelt' ? 'Ja.' : d.urteil === 'teils' ? 'Zum Teil.' : 'Nein.'} Mit Signal kam die Wette auf eine Sharpe Ratio von ${s2(s.signal.sharpe)}, ohne auf ${s2(s.immer.sharpe)}. Das ist die Rendite je Einheit Schwankung. Pro Jahr waren es ${pct(s.signal.rendite, 0)} gegen ${pct(s.immer.rendite, 0)}. Das Signal bremst zwar den größten Verlust von ${pct(-s.immer.verlust, 0)} auf ${pct(-s.signal.verlust, 0)}, verpasst dafür aber die Erholungen: An Tagen ohne Signal stieg der Fonds im Schnitt um ${pct(b.tagesschnitt.aus, 2)}, an Tagen mit Signal nur um ${pct(b.tagesschnitt.an, 2)}. Bei VIX-Futures mit längerer Laufzeit kam dasselbe heraus: ${s2(m.signal.sharpe)} gegen ${s2(m.immer.sharpe)}.`,
  haken: `Am ${day(schlimm.tag)} war das Signal Gold wert: Der Fonds verlor an einem Tag ${pct(-schlimm.fonds, 0)}, und wir waren seit dem Vorabend draußen. Am ${day(s.signal.schlechtester_tag[0] as string)} half es nicht, da kam der Sturz zu plötzlich, minus ${pct(-(s.signal.schlechtester_tag[1] as number), 0)} an einem Tag. Und die Wette ist in Wahrheit eine Aktienwette mit Turbo: Steigt der Markt um 1\u00a0%, steigt sie im Schnitt um ${num(s.beta, 1)}\u00a0%. Zieht man das ab, bleiben ${pct(s.alpha, 0)} pro Jahr.`,
  folge: `Das ist ein großer Dämpfer für den schönen Hinweis aus dem Options-Test. Ganz erledigt ist er nicht, denn dort war das Kursrisiko herausgerechnet, hier nicht. Auch 2026, das noch keine unserer Rechnungen gesehen hatte, lief es mit Signal schlechter: ${pct(b.neu.signal.rendite, 0)} gegen ${pct(b.neu.immer.rendite, 0)} aufs Jahr gerechnet. Ein Zehntel davon im Aktiendepot hätte seit 2012 praktisch nichts geändert. In die Fonds kommt es nicht.`, mehr: { label: 'Zum Options-Test', url: '#flaeche' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 2 ? `t-Wert ${num(x.wert)}, nötig 2` : x.grenze === 0 ? `untere Grenze der Sharpe Ratio ${num(x.wert, 3)}` : `in ${pct(x.wert, 0)} der Mischungen, nötig ${pct(x.grenze!, 0)}`),
  hinweise: [`Der Fonds heißt SVXY. Bis zum 27. Februar 2018 wettete er mit vollem Einsatz gegen VIX-Futures, seitdem mit halbem. Damit beides vergleichbar ist, steckt vorher nur das halbe Geld drin.`, `Das Signal war an ${pct(k.im_markt, 0)} der Tage an und wechselte ${k.wechsel}-mal in ${num(k.tage / 252, 0)} Jahren. Jeder Wechsel kostet 0,1\u00a0%.`,
    `Die Gegenwette, also VIX-Futures kaufen, wenn die Kurve fällt, brachte ${pct(b.lang.signal.rendite, 0)} pro Jahr.`, `Verschiebt man das Muster aus An und Aus einfach zufällig in der Zeit, ist es in ${pct(b.schein, 0)} der Fälle mindestens so gut wie das echte Signal.`, 'Ein zweiter Agent hat alles ohne unseren Code nachgerechnet und kam auf dieselben Zahlen und dasselbe Urteil. Ganz am Rand lag es nicht immer: Mit weniger Kosten oder zwei Tagen Wartezeit käme knapp „Teils“ heraus. „Hält“ ist in keiner Variante in Reichweite.', 'VIX und VIX3M gehören der Börse Cboe, wir zeigen sie deshalb nicht als Kurve.', 'Europa wäre der unabhängigere Test gewesen. Die alten Kurven des VSTOXX gibt es aber nur mit Zugang.', 'Vom Gegenpaper kennen wir nur die Zusammenfassung des CFA Institute.'], Bild,
}
