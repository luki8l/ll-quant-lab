// Vergleicht den Rechenkern im Browser mit den Prüfwerten aus lab/entnahme.py.
import p from '../src/data/entnahme.json'
import { auswerten, type Regel } from '../src/lib/entnahme'

let fehler = 0
for (const [name, f] of Object.entries(p.pruef)) {
  const e = f.eingabe, a = auswerten({ mix: e.mix, satz: e.satz, jahre: e.jahre, kosten: e.kosten, regel: e.regel as Regel })
  for (const k of ['starts', 'reicht', 'erhalten', 'sicher', 'sicher90', 'schlimmster', 'schlimmster_weg', 'mitte_ende', 'tief'] as const) {
    const soll = f[k] as number | null, ist = a[k] as number | null
    const gleich = soll === null || ist === null ? soll === ist : Math.abs(soll - ist) < 1e-3
    if (!gleich) { fehler++; console.log(`ABWEICHUNG ${name}.${k}: Python ${soll}, Browser ${ist}`) }
  }
}
console.log(fehler ? `${fehler} Abweichungen` : 'Browser und Python stimmen überein')
process.exit(fehler ? 1 : 0)
