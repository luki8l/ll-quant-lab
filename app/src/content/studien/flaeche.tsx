import { useState } from 'react'
import d from '../../data/studien/flaeche.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, GRUEN, ROSA, Wahl, Wolke } from '../../parts/Bilder'
import { Landschaft } from '../../parts/Landschaft'
import type { Artikel } from '../blog'

type Sym = keyof typeof d.kennzahlen.ergebnis
type B = 'straddle' | 'put25' | 'put10' | 'call25' | 'schiefe' | 'kondor' | 'lang' | 'kalender'
const k = d.kennzahlen, e = k.ergebnis, b = d.bild, sg = k.signal, SYM: [Sym, string][] = [['spy', 'SPY'], ['qqq', 'QQQ'], ['iwm', 'IWM']], s2 = (x: number) => num(x, 2)
const NAME: Record<B, string> = { straddle: 'Put und Call am Geld', put25: 'Put, etwas tiefer', put10: 'Put, viel tiefer', call25: 'Call, etwas höher', schiefe: 'Put gegen Call', kondor: 'Am Geld mit Netz', lang: 'Drei Monate am Geld', kalender: 'Ein Monat gegen drei' }
const VERKAUF: Partial<Record<B, string>> = { call25: 'Calls verkaufen, die erst etwas über dem heutigen Kurs zahlen' }
const SIG: Record<string, string> = { immer: 'immer', kurve: 'nur bei steigender Kurve', praemie: 'nur bei teuren Optionen', beides: 'beide Signale' }
const sieger = k.sieger.baustein as B, hilft = b.hilft as [Sym, B, boolean, boolean][], treffer = hilft.filter((x) => x[2]).length, strengTreffer = hilft.filter((x) => x[3]).length
const wert = (bs: string, sig: string, feld: string) => (b.alle.find((x) => x.baustein === bs && x.signal === sig) as unknown as Record<string, number>)[feld]
const gleich = (sym: Sym, zeit: 'suche' | 'pruefung') => sg[sym][zeit].iv30 - sg[sym][zeit].danach
const MARKEN: [string, string][] = [['2008-11-21', 'Finanzkrise'], ['2017-11-03', 'Ruhe 2017'], ['2020-03-20', 'Corona'], ['2025-04-04', 'Zölle 2025'], [b.flaeche.tage.at(-1)!, 'Ende 2025']]

function Bild() {
  const [sym, setSym] = useState<Sym>('spy'), feld = (p: string) => `${sym}_${p}_nach`
  const punkte = [...b.alle].sort((x) => (x.baustein === k.sieger.baustein && x.signal === k.sieger.signal ? 1 : -1)).map((x) => ({ x: (x as unknown as Record<string, number>).spy_suche_nach, y: (x as unknown as Record<string, number>)[feld('pruefung')], name: `${NAME[x.baustein as B]}, ${SIG[x.signal]}.`, farbe: x.baustein === k.sieger.baustein && x.signal === k.sieger.signal ? ROSA : x.signal === 'kurve' ? GRUEN : GRAU }))
  return (
    <div className="bild">
      <h3>Die Landschaft der Angst</h3>
      <p className="note">{'Jede Ecke ist eine Option auf den US-Markt. Die eine Kante zeigt, ab welchem Kurs sie zahlt, die andere, wie lange sie läuft. Je höher und pinker, desto teurer. Ganz hinten liegt die Versicherung gegen einen schnellen Absturz um 20\u00a0%.'}</p>
      <Landschaft f={b.flaeche} marken={MARKEN} />
      <h3>Bezahlt und geliefert</h3>
      <Wahl name="ETF" werte={SYM} an={sym} setzen={setSym} />
      <Balken bis={0.3} zeig={(x) => pct(x)} reihen={(['suche', 'pruefung'] as const).flatMap((z) => [{ name: `Erwartet, ${z === 'suche' ? 'bis 2016' : 'ab 2017'}`, wert: sg[sym][z].iv30, farbe: ROSA }, { name: 'Wirklich gekommen', wert: sg[sym][z].danach, farbe: GRAU }])} />
      <p className="note">Schwankung pro Jahr, Schnitt aller Wochen. Der Abstand ist der Lohn der Verkäufer. Bei {sym.toUpperCase()} waren es bis 2016 {num(100 * gleich(sym, 'suche'), 1)} Punkte, danach {num(100 * gleich(sym, 'pruefung'), 1)}.</p>
      <h3>32 Rezepte, vorher und nachher</h3>
      <Wolke label={`32 Varianten: Sharpe Ratio bis 2016 auf SPY und ab 2017 auf ${sym.toUpperCase()}`} punkte={punkte} x={[-1, 2, 'bis 2016, SPY', (v) => num(v, 2)]} y={[-1, 2, `ab 2017, ${sym.toUpperCase()}`, (v) => num(v, 2)]} diagonale />
      <p className="note">Sharpe Ratio nach Kosten, also Gewinn je Einheit Schwankung. Pink ist unser Sieger, grün sind die anderen Rezepte, die nur bei steigender Kurve verkaufen. Unter der gestrichelten Linie lief es später schlechter als früher.</p>
      <h3>Hilft das Signal?</h3>
      <div className="paare"><p className="key"><span><i style={{ background: 'var(--past)' }} />immer</span><span><i style={{ background: 'var(--green)' }} />nur bei steigender Kurve</span></p>
        {(Object.keys(NAME) as B[]).map((x) => <Paar key={x} name={NAME[x]} a={wert(x, 'immer', feld('pruefung'))} b={wert(x, 'kurve', feld('pruefung'))} />)}</div>
      <p className="note">Sharpe Ratio nach Kosten ab 2017, {sym.toUpperCase()}. Über alle drei ETFs war das Signal in {treffer} von {hilft.length} Fällen besser, streng gerechnet in {strengTreffer}. Das haben wir erst nach der Prüfung gezählt, es ist ein Hinweis und kein Beweis.</p>
    </div>
  )
}

/** Zwei Punkte auf einer Linie von -1 bis 2. */
function Paar({ name, a, b: z }: { name: string; a: number; b: number }) {
  const X = (v: number) => `${((Math.max(-1, Math.min(2, v)) + 1) / 3) * 100}%`
  return <div className="signalpaar"><span>{name}<b>{s2(a)} → {s2(z)}</b></span><div><em style={{ left: X(0) }} /><i style={{ left: X(Math.min(a, z)), width: `${(Math.abs(z - a) / 3) * 100}%`, background: z > a ? 'var(--green)' : 'var(--pink)' }} /><u style={{ left: X(a), background: 'var(--past)' }} /><u style={{ left: X(z), background: z > a ? 'var(--green)' : 'var(--pink)' }} /></div></div>
}

const TEXTE = ['US-Markt: Der Gewinn ist sicher größer als null', 'US-Markt: Es ist kein verstecktes Aktienrisiko', 'Nasdaq und Nebenwerte: Auch dort bleibt nach Kosten etwas übrig']
export const artikel: Artikel = {
  idee: 'Eine Option ist eine Versicherung auf Kurse. Wie teuer sie ist, sagt, wie viel Schwankung der Markt erwartet. Meist erwartet er zu viel, und wer verkauft, kassiert den Unterschied. Travis Johnson fand 2017 heraus, wann sich das lohnt: wenn lange Versicherungen teurer sind als kurze, die Kurve also steigt. Ian Dew-Becker und Stefano Giglio halten 2025 dagegen: Der Vorteil sei seit etwa 2010 verschwunden. Wir haben acht Arten zu verkaufen mit vier Signalen kombiniert, bis 2016 gesucht und ab 2017 geprüft, mit echten Geld- und Briefkursen.',
  titel: 'Johnson (2017): Risk Premia and the VIX Term Structure', url: 'https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/abs/risk-premia-and-the-vix-term-structure/56572D1F060448571BD8F597C732D9C3',
  gegen: { label: 'Dew-Becker, Giglio (2025): The Decline of the Variance Risk Premium', url: 'https://www.chicagofed.org/-/media/publications/working-papers/2025/wp2025-17.pdf' },
  antwort: `${d.urteil === 'haelt' ? 'Ja.' : d.urteil === 'teils' ? 'Ein bisschen.' : 'Nein.'} Bis 2016 gewann dieses Rezept: ${VERKAUF[sieger] ?? `${NAME[sieger]} verkaufen`}, ${SIG[k.sieger.signal]}. Auf eine Einheit Schwankung kamen ${s2(k.sieger.suche)} Einheiten Gewinn im Jahr. Ab 2017 waren es im US-Markt noch ${s2(e.spy.sharpe)}, im Nasdaq ${s2(e.qqq.sharpe)} und bei Nebenwerten ${s2(e.iwm.sharpe)}, alles nach Kosten. Das Plus ist also überall da, aber viel kleiner und nicht sicher: Die Spanne für den US-Markt reicht von ${s2(e.spy.intervall[0])} bis ${s2(e.spy.intervall[1])}.`,
  haken: `Auf 10\u00a0% Schwankung gerechnet brachte das Rezept ab 2017 im US-Markt ${pct(e.spy.rendite)} pro Jahr, lag aber zwischendurch ${num(-100 * e.spy.tiefster, 0)} Punkte unter seinem Hoch. In der schlechtesten Woche gingen ${pct(-e.spy.schlechteste_woche[1], 0)} verloren. Streng gerechnet bleibt noch weniger. Unsere Optionskurse stammen wohl von kurz nach Börsenschluss, und Käufer können Calls vor einer Dividende vorzeitig einlösen. Rechnet man beides mit, fallen die ${s2(e.spy.sharpe)} auf ${s2(e.spy.streng.sharpe)}. Wer so etwas mit zu viel Geld macht, verdient lange ein wenig und kann dann in einem Monat alles verlieren.`,
  folge: `Dew-Becker und Giglio behalten größtenteils recht: Im US-Markt ist der Lohn von ${num(100 * gleich('spy', 'suche'), 1)} auf ${num(100 * gleich('spy', 'pruefung'), 1)} Punkte geschrumpft. Spannend war das Signal von Johnson, es half fast überall. Deshalb bekam es danach einen eigenen Test an einem anderen Produkt. In einen Fonds kommt das hier nicht, dafür hätte der Test ganz bestehen müssen.`, mehr: { label: 'Zum Test des Kurven-Signals', url: '#vixkurve' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 2 ? `t-Wert ${num(x.wert)}, nötig 2` : `${x.wert < 0 || x.wert === e.spy.intervall[0] ? 'untere Grenze' : 'schlechterer Wert'} ${s2(x.wert)}`),
  hinweise: ['SPY, QQQ und IWM sind ETFs auf den S&P 500, den Nasdaq 100 und kleinere US-Firmen.', 'Verkauft wird jede Woche, gehalten bis zum Verfall nach etwa einem Monat. Das Kursrisiko wird jeden Tag mit dem ETF ausgeglichen. Verkauft wird zum Geldkurs, gekauft zum Briefkurs, das ist eher streng.',
    'Die Optionskurse stammen aus einem offenen Datensatz von Philipp Dubach (MIT-Lizenz). Das Original ist nicht mehr online, wir nutzen eine Kopie auf GitHub. Woher der Autor die Kurse hat, schreibt er nicht. Die Volatilitäten rechnen wir selbst.', `Streng gerechnet, also ohne Kurse nach Börsenschluss und mit vorzeitigem Einlösen: US-Markt ${s2(e.spy.streng.sharpe)}, Nasdaq ${s2(e.qqq.streng.sharpe)}, Nebenwerte ${s2(e.iwm.streng.sharpe)}. Auf diese Schwächen hat uns ein zweiter Agent gebracht, der alles ohne unseren Code nachgerechnet hat. Er kam auf denselben Sieger und dasselbe Urteil.`, 'Von Johnson kennen wir nur die Zusammenfassung.'], Bild,
}
