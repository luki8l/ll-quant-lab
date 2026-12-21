import d from '../../data/studien/faktormomentum.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const k = d.kennzahlen, z1 = k.nachbau, z2 = k.vor_1963, z3 = k.ab_2001, z4 = k.ab_2025
const s2 = (x: number) => num(x, 2)
type S = { sharpe: number; alpha: { t: number } }
const ZEILEN: [string, S, S][] = [['Ein Monat', z1.ein_monat, z2.ein_monat], ['Zwölf Monate', z1.zwoelf_monate, z2.zwoelf_monate], ['Fester Hang', z1.fester_hang as unknown as S, z2.fester_hang as unknown as S]]
const jf1 = k.je_faktor_nachbau, jf2 = k.je_faktor_vor_1963

function Bild() {
  return (
    <div className="bild">
      <h3>Nachgebaut ja, in alten Daten nein</h3>
      <Zahlen liste={[['Alpha 1963 bis 2024', pct(z1.ein_monat.alpha.alpha_jahr, 1)], ['t-Wert', s2(z1.ein_monat.alpha.t)], ['Vor 1963, t', s2(z2.ein_monat.alpha.t)]]} />
      <p className="note">Ein-Monat-Wette, jedes Jahr hochgerechnet, ohne Kosten. Alpha gegen die fünf Faktoren von Ken French, Momentum und den festen Hang. Vor 1963 gegen Markt, SMB, HML, Momentum und festen Hang.</p>
      <h3>Drei Arten, Faktoren zu wählen</h3>
      <div className="memotabelle" role="table" aria-label="Drei Strategien in beiden Zeiträumen">
        <div role="row" className="kopf"><span role="columnheader">Strategie</span><span role="columnheader">Sharpe 1963–2024</span><span role="columnheader">Alpha-t 1963–2024</span><span role="columnheader">Alpha-t vorher</span></div>
        {ZEILEN.map(([name, a, b]) => <div role="row" key={name}><span role="cell">{name}</span><span role="cell">{s2(a.sharpe)}</span><span role="cell">{s2(a.alpha.t)}</span><span role="cell">{s2(b.alpha.t)}</span></div>)}
      </div>
      <p className="note">Ein Monat: lang, wenn der Faktor im letzten Monat im Plus war, sonst kurz. Zwölf Monate: dasselbe mit dem letzten Jahr. Fester Hang: lang, wenn sein Mittel bis zum Vormonat positiv war. Beim festen Hang selbst ohne Hang im Modell. {num(z1.faktoren_mittel, 0)} Faktoren im Schnitt ab 1963, {num(z2.faktoren_mittel, 0)} davor.</p>
      <h3>Wie viele Faktoren selbst Momentum haben</h3>
      <Balken zeig={(x) => pct(x, 0)} von={0} bis={1} reihen={[['Ein Monat, 1963 bis 2024', jf1.ein_monat.anteil_t2], ['Zwölf Monate, 1963 bis 2024', jf1.zwoelf_monate.anteil_t2], ['Ein Monat, vor 1963', jf2.ein_monat.anteil_t2], ['Zwölf Monate, vor 1963', jf2.zwoelf_monate.anteil_t2]].map(([name, x]) => ({ name: name as string, wert: x as number, farbe: GRAU }))} />
      <p className="note">Anteil der Faktoren, deren eigene Wette einen t-Wert von mindestens 2 hat. Paper: etwa 40 % mit einem Monat, 20 % mit zwölf.</p>
    </div>
  )
}

const TEXTE = ['Ein Monat, 1963 bis 2024: Alpha über null, t ≥ 2', 'Dasselbe von 1927 bis 1963']
export const artikel: Artikel = {
  idee: 'Ein Faktor ist hier eine Wette lang gegen kurz, etwa billige gegen teure Aktien. Faktor-Momentum setzt jeden Monat auf die Faktoren, die zuletzt gut liefen, und gegen die, die schlecht liefen. Üblich ist ein Rückblick von einem Jahr. Rönkkö und Holmi sagen: Ein einziger Monat reicht und wirkt besser. Und das auch, wenn man herausrechnet, dass man ohnehin meist auf Faktoren setzt, die im Schnitt Geld bringen. Das nennen sie den festen Hang.',
  titel: 'Rönkkö, Holmi (2026): Revisiting Factor Momentum', url: 'https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5333744',
  gegen: { label: 'Fan, Li, Liao, Liu (2022): A Reexamination of Factor Momentum', url: 'https://hull-repository.worktribe.com/OutputFile/4011273' },
  antwort: `Teils, nach unserer Regel. Auf ${num(k.faktoren, 0)} wertgewichteten US-Faktoren von 1963 bis 2024 bringt die Ein-Monat-Wette ein Alpha von ${pct(z1.ein_monat.alpha.alpha_jahr, 1)} im Jahr (t = ${s2(z1.ein_monat.alpha.t)}). Die Zwölf-Monate-Wette hat dort kein Alpha mehr (t = ${s2(z1.zwoelf_monate.alpha.t)}), sie steckt schon im Momentum der Aktien und im festen Hang. Vor 1963 aber, auf im Schnitt ${num(z2.faktoren_mittel, 0)} Faktoren, ist von der Ein-Monat-Wette nichts zu sehen (t = ${s2(z2.ein_monat.alpha.t)}).`,
  haken: `Gegen den festen Hang allein gewinnt die Ein-Monat-Wette nicht sicher: im Mittel ${pct(z1.ein_monat_minus_hang.mittel_jahr, 1)} im Jahr mehr, t = ${s2(z1.ein_monat_minus_hang.t)}. Das ist der Einwand von Fan und Kollegen. Das Alpha entsteht erst in der Regression, weil der Hang dort nur mit ${s2(z1.ein_monat.alpha.ladungen.fester_hang)} eingeht. Dazu wechselt ein Faktor in ${pct(z1.seitenwechsel, 0)} der Monate die Seite. Jeder Wechsel kostet in echt, und das Paper rechnet wie wir ohne Kosten.`,
  folge: 'Für unsere Fonds und die Aktienbewertung ändert sich nichts, wir handeln keine Faktoren lang und kurz. Was bleibt: Wer Faktoren nach ihrem Lauf gewichtet, schaut besser auf den letzten Monat als aufs letzte Jahr. Ob das nach Kosten noch etwas bringt, haben wir nicht geprüft.',
  mehr: { label: 'Zum Verfall der Börsentricks', url: '#verfall' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => `t = ${s2(x.wert ?? 0)}`,
  hinweise: [
    `Mit einem Monat haben bei uns ${pct(jf1.ein_monat.anteil_t2, 0)} der Faktoren selbst einen t-Wert von 2, mit zwölf Monaten ${pct(jf1.zwoelf_monate.anteil_t2, 0)}. Im Paper verdoppelt sich der Anteil, bei uns steigt er nur wenig. Unsere Faktoren sind andere: die Signale von Open Source Asset Pricing, nicht die 138 aus dem Paper.`,
    `Ab 2001, der Zeit des elektronischen Handels: Alpha ${pct(z3.ein_monat.alpha.alpha_jahr, 1)} im Jahr, t = ${s2(z3.ein_monat.alpha.t)}. 2025, nach dem Paper: ${num(z4.ein_monat.monate, 0)} Monate, im Mittel ${pct(z4.ein_monat.mittel_jahr, 1)} aufs Jahr. Zu kurz für ein Urteil.`,
    `Weggelassen: ${num(k.weggelassen.momentum.length, 0)} Signale, die selbst Momentum sind, darunter auch High52 und TrendFactor, weil die Datenbank sie so einordnet.`,
    'Ein zweiter Agent hat unabhängig nachgerechnet und kommt auf dasselbe Urteil. Er fand, dass wir SMB aus der falschen Datei von French genommen hatten. Behoben, am Urteil änderte das nichts (siehe Nachtrag).',
    'Daten: Open Source Asset Pricing (Chen, Zimmermann), CC BY 4.0. Faktoren von Ken French nur als Kennzahlen.',
  ], Bild,
}
