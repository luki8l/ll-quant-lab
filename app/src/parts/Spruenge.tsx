import { useEffect, useState } from 'react'
import { day, num, pct } from '../lib/fmt'
import { Balken, BLAU, GELB, Glaeser, ROSA, Zahlen } from './Bilder'

/** Papierdepot, Teil 3. Alles kommt aus spruenge.json, das der tägliche Lauf schreibt. */
interface Trade { sym: string; signal: string; bis: string; luecke: number; gebuehr: number; stand: 'wartet' | 'läuft' | 'fertig' | 'ausgefallen'; bremse?: boolean; tage?: number; kurs?: number; leihe?: number; netto?: number; weg?: number[] }
interface Rueck { pro_jahr: number; schwankung: number; t: number; trades: number; mittel: number; gewonnen: number; schlimmster: number }
interface Daten {
  beginn: string; eintraege: number; letzter: string | null; hinweis: string | null; tage: string[]; nav_kurs: number[]; nav_netto: number[]; leihe_summe: number; gebuehr_median: number | null
  beweis: { fuellung: number; stand: 'offen' | 'belegt' | 'widerlegt'; am?: string }; trades: Trade[]; fertig: { n: number; kurs: number | null; leihe: number | null; netto: number | null; gewonnen: number }; nicht: Record<string, number>
  basis: { vor_leihe: { seit_2022: Rueck; bis_2021: Rueck }; jahre: Record<string, { trades: number; mittel: number; depot: number }>; probe: { echt: { jahre_median: number; widerlegt: number }; nichts: { belegt: number } }; probe_halb: { belegt: number }; leihe_probe: { am: string; signale: number; median: number; ueber_grenze: number } }
}
const vz = (x: number, d = 1) => (x >= 0.5 * 10 ** (-d - 2) ? '+' : '') + pct(x, d)

export function Spruenge() {
  const [d, setD] = useState<Daten | null>(null)
  useEffect(() => { fetch('spruenge.json').then((r) => (r.ok ? r.json() : Promise.reject())).then(setD, () => {}) }, [])
  if (!d) return null
  const s = d.basis.vor_leihe.seit_2022, a = d.basis.vor_leihe.bis_2021, laeuft = d.trades.filter((t) => t.stand === 'wartet' || t.stand === 'läuft'), aus = d.trades.filter((t) => t.stand === 'ausgefallen').length, fertig = d.trades.filter((t) => t.stand === 'fertig').slice(0, 8), nein = Object.entries(d.nicht).filter(([, n]) => n > 0), p = d.basis.leihe_probe
  return (
    <section className="pad dark papier" id="spruenge">
      <div className="two">
        <div>
          <h2>Teil 3: Fallen kleine Aktien nach einem Sprung zurück?</h2>
          <p>Das ist nur eine Vermutung. Wir haben sie im Nachhinein in alten Daten gesehen, und so etwas ist oft Zufall. Kleine US-Aktien, die mit viel Umsatz über Nacht um mindestens {pct(0.05, 0)} hochspringen, verkaufen wir am nächsten Morgen leer und kaufen sie nach 20 Handelstagen zurück. Dafür muss man sie leihen, und das kostet. Hier zählen die echten Gebühren von jedem Abend.</p>
          <Zahlen liste={d.eintraege ? [['Trades bisher', num(d.trades.length - aus, 0)], ['Nach allen Kosten', d.tage.length ? vz(d.nav_netto.at(-1)! / 100 - 1, 2) : 'Startet gerade'], ['Davon Leihgebühr', vz(-d.leihe_summe, 2)]] : [['Erster Signaltag', day(d.beginn)], ['Rückblick je Trade', vz(s.mittel)], ['Übliche Leihgebühr', `${num(p.median, 1)} % im Jahr`]]} />
          {!d.eintraege && <p className="note">Der Rückblick reicht von 2022 bis Oktober 2026 und kennt noch keine Leihgebühr. Die Gebühr ist der mittlere von {p.signale} Fällen seit Ende Oktober, Stand {day(p.am)}. Bei {p.ueber_grenze} davon lag sie über 40 % im Jahr, solche lassen wir aus.</p>}
          {d.hinweis && <p className="note">{d.hinweis}.</p>}
        </div>
        <div>
          <h3>Das Beweisglas</h3>
          <Glaeser form="zylinder" strich={0.5} liste={[{ name: 'Kleine Aktien nach dem Sprung', stand: d.beweis.fuellung, wert: d.beweis.stand === 'offen' ? pct(d.beweis.fuellung, 0) : d.beweis.stand, farbe: ROSA }]} />
          <p className="note">Voll heißt: so gut wie im Rückblick seit 2022, und das noch nach Leihgebühr. Leer heißt: nicht so gut. Bis zur Entscheidung dauert es im mittleren Fall rund {num(d.basis.probe.echt.jahre_median, 0)} Jahre. Auch dann irrt sich das Glas in etwa {num(d.basis.probe.nichts.belegt * 100, 0)} von 100 Fällen. Ist der Vorteil echt, aber nur halb so groß, entscheidet es wie ein Münzwurf.{d.beweis.am && ` Entschieden am ${day(d.beweis.am)}, dabei bleibt es.`}</p>
        </div>
      </div>
      <div className="two gap">
        <div>
          <h3>{laeuft.length ? 'Gerade leer verkauft' : 'Noch nichts leer verkauft'}</h3>
          {laeuft.length ? <>
            <ul className="hold gap">{laeuft.map((t) => { const w = t.weg?.at(-1) ?? 1, rest = Math.max(0, Math.min(1, 2 - w)); return <li key={t.signal + t.sym}><span>{t.sym}<b>{t.stand === 'wartet' ? 'ab morgen früh' : vz(t.netto!)}</b></span><i style={{ width: `${rest * 100}%`, background: rest < 0.4 ? ROSA : BLAU }} /><small>{t.stand === 'wartet' ? `Sprung ${vz(t.luecke, 0)}` : `Tag ${t.tage} von 20`}, Leihgebühr {num(t.gebuehr, 1)} % im Jahr</small></li> })}</ul>
            <p className="note">Der Balken zeigt, wie viel Platz bis zur Notbremse bleibt. Hat sich der Kurs verdoppelt, ist er leer, und wir kaufen am nächsten Morgen zurück.</p>
          </> : <p>{d.eintraege ? 'Zurzeit gibt es kein Signal, das sich leihen lässt.' : `Ab dem ${day(d.beginn)} entsteht jeden Abend ein Eintrag, der danach nie mehr geändert wird.`}</p>}
          {fertig.length > 0 && <><h3 className="gap">Zuletzt zurückgekauft</h3><ol className="journal">{fertig.map((t) => <li key={t.signal + t.sym}><span><b>{t.sym}</b><small>{t.bremse ? 'Notbremse am' : 'bis'} {day(t.bis)}, Leihe {vz(-t.leihe!)}</small></span><em>{vz(t.netto!)}</em></li>)}</ol></>}
          {d.fertig.n > 0 && <p className="note">{d.fertig.n} fertige Trades, {d.fertig.gewonnen} davon im Plus. Im Schnitt {vz(d.fertig.kurs!)} vor und {vz(d.fertig.netto!)} nach Leihgebühr.</p>}
          {nein.length > 0 && <p className="note">Abgelehnte Signale: {nein.map(([g, n]) => `${n} ${g}`).join(', ')}.</p>}
          {aus > 0 && <p className="note">Ausgefallen, weil die Aktie am nächsten Morgen nicht gehandelt wurde: {aus}.</p>}
          <h3 className="gap">Die Regeln, vorher festgelegt</h3>
          <ul className="regeln">
            <li>Unter 1 Mrd. Dollar Börsenwert, Kurs über 5 Dollar, Umsatz mindestens dreimal so hoch wie sonst.</li>
            <li>Nur, was man leihen kann, und höchstens 40 % Gebühr im Jahr.</li>
            <li>Je Trade ein Vierzigstel des Kapitals, höchstens 20 zugleich. Dagegen kaufen wir für denselben Betrag einen ETF auf kleine US-Aktien.</li>
            <li>Bis das Glas voll oder leer ist, ändern wir nichts.</li>
          </ul>
        </div>
        <div>
          <h3>Warum wir vorsichtig sind</h3>
          <Balken zeig={(x) => vz(x, 0)} reihen={Object.entries(d.basis.jahre).map(([j, x]) => ({ name: j, wert: x.depot, farbe: x.depot < 0 ? ROSA : GELB }))} />
          <p className="note">Rückblick je Jahr auf das ganze Kapital, vor Leihgebühr, 2026 bis Oktober. Vor 2022 blieb im Schnitt nichts übrig ({vz(a.mittel)} je Trade), und 2020 hätte {pct(-d.basis.jahre['2020'].depot, 0)} des Kapitals gekostet. Damals stiegen viele dieser Aktien einfach weiter. Auch von 2022 bis 2024 kam zusammen praktisch nichts heraus ({vz(['2022', '2023', '2024'].reduce((n, j) => n + d.basis.jahre[j].depot, 0), 1)}). Der Gewinn stammt fast ganz aus 2025 und 2026.</p>
          <p className="note">Beim Leerverkauf kann man mehr verlieren als den Einsatz. Der schlimmste Trade seit 2022 verlor trotz Notbremse das {num(-s.schlimmster, 1)}-Fache. In Wirklichkeit kann der Verleiher die Aktie auch jederzeit zurückfordern, das fehlt hier. Firmen, die es nicht mehr gibt, fehlen im Rückblick fast ganz. Sein Umsatz ist geschätzt, weil die alte Sammlung nur einen Teil aller Käufe und Verkäufe sieht.</p>
          <p className="memolink"><a href="#ausbruch">Woher die Vermutung kommt</a></p>
        </div>
      </div>
    </section>
  )
}
