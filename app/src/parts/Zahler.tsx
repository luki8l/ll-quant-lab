import urteile from '../data/urteile.json'
import type { Verdict } from '../content/papers'
import { GELB, Glaeser, GRUEN, ROSA } from './Bilder'

/** Alle Studien, bei denen es einen klaren Grund gibt, warum uns jemand bezahlen sollte. Die Urteile kommen aus urteile.json. */
const ZAHLER: [string, string][] = [
  ['uebernahme', 'Aktionäre, die nicht auf den Abschluss einer Übernahme warten wollen'], ['geplatzt', 'Übernahme-Fonds, deren Deal platzt'], ['rauswurf', 'Indexfonds, wenn eine Firma aus dem Index fliegt'], ['steuerfonds', 'Amerikaner, die im Dezember Verluste für die Steuer brauchen'],
  ['monatsende', 'Indexfonds, die am Monatsende Anleihen kaufen'], ['auktionen', 'Der Staat, der neue Anleihen loswerden muss'], ['vorlauf', 'Große Fonds, die zu festen Zeiten umschichten'], ['ibsschluss', 'Wer kurz vor Börsenschluss noch raus muss'], ['zwillinge', 'Anleger, die nur eine von zwei gleichen Aktien wollen'],
  ['kleinvorrang', 'Firmen, die beim Rückkauf Kleinstbesitzer vorziehen'], ['flaeche', 'Wer sich gegen große Schwankungen absichert'], ['carry', 'Krypto-Käufer mit Hebel'], ['zwang', 'Krypto-Händler, deren Position zwangsweise geschlossen wird'], ['waehrung', 'Wer Währungen mit hohen Zinsen meidet'],
  ['eindeckung', 'Leerverkäufer, die schwer wieder herauskommen'], ['schlussdruck', 'Optionshändler, die zum Schluss absichern müssen'], ['rueckprall', 'Optionshändler nach dem großen Druck'],
]
const v = ZAHLER.map(([id]) => (urteile as Record<string, Verdict>)[id]).filter(Boolean), zahl = (x: Verdict) => v.filter((y) => y === x).length
export const N_ZAHLER = v.length, KIPPT_ZAHLER = zahl('kippt'), HAELT_ZAHLER = zahl('haelt'), TEILS_ZAHLER = zahl('teils')

export function Zahler() {
  return (
    <>
      <Glaeser liste={([['Hält', 'haelt', GRUEN], ['Teils', 'teils', GELB], ['Kippt', 'kippt', ROSA]] as [string, Verdict, string][]).map(([name, u, farbe]) => ({ name, stand: zahl(u) / v.length, wert: `${zahl(u)} von ${v.length}`, farbe }))} />
      <ul className="regeln">{ZAHLER.map(([id, wer]) => <li key={id}><a href={`#${id}`}>{wer}</a></li>)}</ul>
    </>
  )
}
