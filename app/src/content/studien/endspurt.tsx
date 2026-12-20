import d from '../../data/studien/endspurt.json'
import { num, pct } from '../../lib/fmt'
import { Balken, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import { Weg } from '../../parts/Gamma'
import type { Artikel } from '../blog'

const k = d.kennzahlen, b = d.bild, p = k.pruefung, s = k.seiten_bp, vz = (x: number, n = 1) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${pct(Math.abs(x), n)}`, bp = (x: number) => `${x > 0 ? '+' : x < 0 ? '−' : ''}${num(Math.abs(x), 1)}\u00a0bp`
const stand = (x: number[]) => x.reduce((a, r) => [...a, a.at(-1)! * (1 + r)], [100]).slice(1)
const uhr = (m: number) => `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`
const kosten = k.brutto.pro_jahr - p.pro_jahr, ab = Object.values(k.abdeckung)

function Bild() {
  return (
    <div className="bild">
      <h3>Die letzte Stunde von Verlierern und Gewinnern</h3>
      <Weg minuten={b.minuten.map(uhr)} label="Mittlerer Weg der schlechtesten und der besten zehn Prozent der Aktien ab 14:59 Uhr, seit 2020" linien={[['Verlierer bis 15 Uhr', ROSA, b.verlierer], ['Gewinner bis 15 Uhr', GRAU, b.gewinner]]} />
      <p className="note">In Basispunkten (ein Basispunkt ist 0,01 Prozent), 14:59 Uhr ist null, ohne den Markt herauszurechnen. Bei uns fallen vor allem die Gewinner zurück, die Verlierer kommen kaum hoch.</p>
      <h3>Was übrig bleibt</h3>
      <Zahlen liste={[['Vor Kosten', vz(k.brutto.pro_jahr)], ['Kosten', vz(-kosten)], ['Nach Kosten', vz(p.pro_jahr)]]} />
      <p className="note">Pro Jahr seit 2020. Wer jeden Tag sein ganzes Kapital einmal hin und her schiebt, zahlt 3 Basispunkte am Tag. Das sind über 7 Prozent im Jahr.</p>
      <h3>Vor und nach Kosten</h3>
      <Kurve k={{ start: b.datum[0].slice(0, 7), reihen: { brutto: stand(b.brutto), netto: stand(b.netto) } }} linien={[['brutto', 'Vor Kosten', ROSA], ['netto', 'Nach Kosten', GRAU]]} label="Verlierer kaufen, Gewinner leer verkaufen, letzte Stunde, seit 2020" />
      <h3>Jahr für Jahr nach Kosten</h3>
      <Balken zeig={(x) => vz(x)} reihen={Object.entries(k.jahre).map(([j, x]) => ({ name: j === '2026' ? '2026 (bis 23. Okt.)' : j, wert: x, farbe: x > 0 ? ROSA : GRAU }))} />
    </div>
  )
}

const TEXTE = ['Der Vorteil ist nach Kosten sicher größer als null', 'Er bringt fast jedes Jahr ein Plus', 'Er hängt nicht an wenigen Tagen']
export const artikel: Artikel = {
  idee: 'Bei einzelnen Aktien passiert am Ende des Tages etwas Merkwürdiges: Wer bis 15 Uhr stark verloren hat, steigt in der letzten halben Stunde oft wieder, wer stark gewonnen hat, fällt. Baltussen, Da und Soebhag fanden das von 1993 bis 2024, vor Kosten 3,55 bis 6,15 Basispunkte am Tag. Ihr Grund: Privatanleger kaufen gegen Schluss gern die Verlierer nach, und es kommen weniger neue Leerverkäufe. Wir haben zwölf Varianten in den Jahren 2016 bis 2019 verglichen und die beste ab 2020 geprüft, mit rund 450 Aktien aus dem S&P 500 an jedem Tag.',
  titel: 'Baltussen, Da, Soebhag (2024): End-of-Day Reversal', url: 'https://academicweb.nd.edu/~zda/EOD.pdf',
  gegen: { label: 'Baltussen, Da, Lammers, Martens (2021): das Gegenstück beim ganzen Markt', url: 'https://academicweb.nd.edu/~zda/intramom.pdf' },
  antwort: `Nein, nicht nach Kosten. Der Effekt ist da: Vor Kosten brachte die Regel ${vz(k.brutto.pro_jahr)} pro Jahr. Nach realistischen Kosten von 3 Basispunkten je Seite waren es ${vz(p.pro_jahr)}. Schon in der Suche lagen alle zwölf Varianten nach Kosten im Minus.`,
  haken: `Das Paper rechnet nur vor Kosten und schreibt selbst, dass viele Anleger es danach wohl nicht nutzen können. Bei uns kommt der Effekt außerdem eher von den Gewinnern, die zurückfallen (${bp(s.gewinner - s.spy)} gegen den Markt), als von den Verlierern (${bp(s.verlierer - s.spy)}). Im Paper ist es umgekehrt.`,
  folge: 'Für Händler, die fast nichts für einen Handel zahlen, kann das ein Baustein sein. Für uns nicht. In die Fonds kommt nichts.', mehr: { label: 'Zum Daytrade mit Gamma', url: '#schlussdruck' },
  kriterien: d.kriterien.map((x, i) => ({ ...x, text: TEXTE[i] })), zeigt: (x) => (x.grenze === 3 ? `t-Wert ${num(x.wert)}, nötig 3` : x.grenze === 5 ? `${x.wert} von 7 Jahren im Plus, nötig 5` : `${vz(x.wert)} pro Jahr, nötig über 0`),
  hinweise: [`Minutenkurse von Hugging Face (syncster-data), Mitglieder des S&P 500 aus der offenen Liste von fja05680. Von gut 500 Mitgliedern hatten 2016 im Schnitt ${num(ab[0][1], 0)} Kurse, 2026 ${num(ab.at(-1)![1], 0)}. Es fehlen vor allem übernommene und pleitegegangene Firmen.`, 'Splits sind in den Kursen nicht herausgerechnet, solche Tage fallen weg. Dividenden fehlen, für einen Tageshandel spielt das kaum eine Rolle.', `Große und kleinere Firmen getrennt: ${vz(k.groesse.gross.pro_jahr)} und ${vz(k.groesse.klein.pro_jahr)} pro Jahr nach Kosten. Nur Verlierer kaufen und mit SPY absichern: ${vz(k.nur_verlierer_gegen_spy.pro_jahr)}.`, 'Ein zweiter Agent hat alles mit eigenem Code nachgerechnet: derselbe Sieger, dasselbe Urteil. Mit nur 1 Basispunkt Kosten je Seite käme bei ihm etwa null heraus.', 'Ein Gegenpaper zu diesem Effekt haben wir nicht gelesen. Das Paper zum ganzen Markt findet das Gegenteil: Dort läuft der Kurs am Schluss in die Richtung des Tages weiter.'], Bild,
}
