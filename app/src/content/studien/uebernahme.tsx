import d from '../../data/studien/uebernahme.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import { Saeulen } from '../../parts/Weihnacht'
import type { Artikel } from '../blog'

const a = d.alle, n = d.seit_2016, k = d.deals, v = d.varianten, gut = v['Mit geschätzten Auszahlungen'], m = d.fonds.MERFX!, vz = (x: number, s = 1) => `${x >= 0.5 * 10 ** (-s - 2) ? '+' : ''}${pct(x, s)}`, t2 = (x: number) => num(x, 2)
const stufen = Object.entries(d.haeufig).map(([x, z]) => ({ ab: Number(x), z })), KUERZEL: Record<string, string> = { TTWO: 'Take-Two', PENN: 'Penn National', SLM: 'Sallie Mae', MYE: 'Myers Industries', ROG: 'Rogers', AKRX: 'Akorn', SPA: 'Sparton', PHH: 'PHH' }

function Bild() {
  return (
    <div className="bild">
      <h3>Viele kleine Gewinne, wenige große Verluste</h3>
      <Zahlen liste={[['Deals im Plus', pct(k.gewonnen, 0)], ['Schnitt, wenn er klappt', vz(k.mittel_bezahlt)], ['Schnitt, wenn er platzt', vz(k.mittel_geplatzt)]]} />
      <Saeulen label="Wie viele Übernahmen mit welcher Rendite endeten" start={stufen.findIndex((s) => s.ab === 0)} jede={10} werte={stufen.map((s) => ({ name: `${num(s.ab * 100, 0)}\u00a0%`, wert: s.z / k.n, farbe: s.ab < 0 ? ROSA : BLAU }))} text={(i) => `${stufen[i].z} von ${k.n} Deals brachten ${i ? `${num(stufen[i].ab * 100, 0)} bis ${num(stufen[i].ab * 100 + 2, 0)}` : 'höchstens −58'}\u00a0% nach Kosten.`} />
      <p className="note">Ein Deal dauert im mittleren Fall {num(k.tage, 0)} Handelstage. Einer von {num(1 / k.geplatzt, 0)} wird nicht zum vereinbarten Preis abgeschlossen. In Monaten, in denen die Börse um mehr als 4 % fiel, lag auch dieses Depot im Schnitt {pct(-a.in_krisen)} im Minus.</p>
      <h3>Aus 100 Dollar</h3>
      <Kurve k={{ start: d.kurve.monate[0], reihen: { depot: d.kurve.depot.map((x) => x * 100), zins: d.kurve.zins.map((x) => x * 100) } }} linien={[['depot', 'Übernahmen', BLAU], ['zins', 'Nur Zinsen', GRAU]]} label="Übernahmen kaufen und auf den Abschluss warten, nach Kosten, gegen den sicheren Zins" />
      <p className="note">Im Schnitt steckten nur {pct(d.quote, 0)} des Geldes in Deals. Der Rest lag im Geldmarkt, weil es nicht mehr gute Deals gab.</p>
      <h3>Hilft es, daran zu drehen?</h3>
      <Balken zeig={(x) => vz(x)} reihen={[['Regel', 'Unsere Regel'], ['Abstand ab 0 %', 'Alle Deals mit Abstand'], ['Abstand ab 3 %', 'Nur ab 3 % Abstand'], ['Verkauf nach 10 % Tagesverlust', 'Nach dem Platzen verkaufen'], ['Kosten 0 %', 'Ganz ohne Kosten'], ['Mit geschätzten Auszahlungen', 'Mit geschätzten Dividenden']].map(([s, name], i) => ({ name, wert: (v as unknown as Record<string, { alle: { alpha: number } }>)[s].alle.alpha, farbe: i ? GRAU : BLAU }))} />
      <p className="note">Was pro Jahr übrig bleibt, wenn man den Aktienmarkt abzieht (Alpha). Nur mit geschätzten Dividenden und vollen Auszahlungen wird es mehr, dort ist t = {t2(gut.alle.t)}.</p>
      <h3>Wo es weh tat</h3>
      <Balken zeig={(x) => vz(x, 0)} reihen={d.schlimmste.filter((x) => x.sym in KUERZEL).slice(0, 6).map((x) => ({ name: `${KUERZEL[x.sym]}, ${x.kauf.slice(0, 4)}`, wert: x.netto, farbe: ROSA }))} />
    </div>
  )
}

export const artikel: Artikel = {
  idee: 'Ein Käufer bietet 25 Dollar je Aktie, an der Börse kostet sie bis zum Abschluss 24,50. Viele Aktionäre verkaufen trotzdem sofort, weil sie ihren Gewinn sicher haben wollen. Wer ihnen die Aktie abnimmt, trägt das Risiko, dass der Deal platzt, und bekommt dafür die letzten Prozent. Das machen ganze Fonds. Wir haben tausende Übernahmeverträge bei der US-Börsenaufsicht gelesen und jeden klaren Bargeld-Deal nachgespielt, auch mit den Kursen längst verschwundener Firmen.',
  titel: 'Mitchell, Pulvino (2001): Characteristics of Risk and Return in Risk Arbitrage', url: 'https://www.kellogg.northwestern.edu/faculty/research/detail/2001/characteristics-of-risk-and-return-in-risk-arbitrage/',
  gegen: { label: 'Jetley, Ji (2010): The Shrinking Merger Arbitrage Spread', url: 'https://rpc.cfainstitute.org/research/financial-analysts-journal/2010/the-shrinking-merger-arbitrage-spread-reasons-and-implications' },
  antwort: `Kaum. ${pct(k.gewonnen, 0)} der ${k.n} Deals endeten im Plus, und trotzdem blieb fast nichts hängen: ${pct(a.ueber_zins)} im Jahr mehr als der Zins. Zieht man ab, was der Aktienmarkt erklärt, sind es ${pct(a.alpha)} (t = ${t2(a.t)}). Seit 2016 sieht es mit ${pct(n.alpha)} kaum besser aus (t = ${t2(n.t)}). Die Prämie deckt also vor allem das, was die geplatzten Deals kosten.`,
  haken: `Unser Nein ist knapper, als es aussieht. In den Kursen fehlen Dividenden und die letzten Cent bei der Auszahlung. Schätzt man beides dazu, wären es ${pct(gut.alle.alpha)} im Jahr (t = ${t2(gut.alle.t)}), seit 2016 ${pct(gut.seit_2016.alpha)}. Das wäre eine echte, aber kleine Prämie. Und sie fühlt sich sicherer an, als sie ist: Man gewinnt über neun von zehn Mal, und dann kostet ein einziger schwerer Fehlschlag die Gewinne von rund zwanzig Deals. Echte Übernahme-Fonds kamen auch nicht viel weiter: MERFX zum Beispiel brachte im selben Zeitraum ${pct(m.fonds)} im Jahr, unser Nachbau ${pct(m.wir)}.`,
  folge: 'In die Fonds kommt es nicht. Entscheiden könnte es nur ein Test nach vorn, mit den Beträgen, die wirklich ausgezahlt werden. Bis dahin ist es das Lehrbuchbeispiel für einen Vorteil mit gutem Grund, den zu viele kennen: 2001 fand das Paper noch rund 4 % im Jahr. Seitdem ist mehr Geld dahinter her, und der Abstand ist geschrumpft.', mehr: { label: 'Und wenn der Deal platzt?', url: '#geplatzt' },
  kriterien: [{ text: 'Seit 2002: mehr, als der Markt erklärt, t ≥ 2', wert: a.t, grenze: 2, erfuellt: d.fragen[0] }, { text: 'Auch seit 2016, t ≥ 2', wert: n.t, grenze: 2, erfuellt: d.fragen[1] }, { text: 'Mehr als der Verkauf von Put-Optionen, t ≥ 2', wert: a.mit_put.t, grenze: 2, erfuellt: d.fragen[2] }], zeigt: (x) => `t = ${t2(x.wert)}`,
  hinweise: [
    'Es war der erste von drei Versuchen zur Frage nach einem Vorteil, der ökonomisch Sinn ergibt. Die anderen sind Nr. 51 (geplatzte Deals) und Nr. 52 (Rauswürfe aus dem S&P 500).',
    `${num(d.gelesen.dokumente, 0)} Dokumente der SEC, davon ${num(d.gelesen['Text vollständig'], 0)} mit klarem Barpreis, Kürzel und Börsenkurs. Bei ${num(d.zugeordnet['Kurs passt'], 0)} passte der Kurs aus unserer Sammlung zum Kurs im Vertrag. Gekauft wurde nur, wenn mindestens 1 % zu holen war.`,
    'Gerechnet wird mit Börsenkursen und nie mit dem Preis aus dem Vertrag. Ein falsch gelesener Vertrag kann so keinen Gewinn erfinden. Dafür fehlen Dividenden. Für die Schätzung nehmen wir 1,5 % im Jahr an und beim Abschluss den vollen Preis aus dem Vertrag. Diese Variante kam erst nach dem ersten Lauf dazu und zählt nicht für das Urteil.',
    `Der schlimmste Fall ist keiner: Sigma Designs steht mit ${pct(d.schlimmste[0].netto, 0)} in den Daten, zahlte aber 6 Dollar je Aktie aus, als die Firma aufgelöst wurde. In reinen Kursen fehlt das. Ohne Sigma wären es ${pct(v['Ohne Sigma Designs'].alle.alpha)} im Jahr (t = ${t2(v['Ohne Sigma Designs'].alle.t)}), das Urteil bleibt.`,
    `Kleine Deals brachten im Schnitt ${pct(d.groesse.klein.mittel)}, große ${pct(d.groesse.gross.mittel)}. Auf das ganze Depot gerechnet ist der Unterschied nicht von Zufall zu trennen (t = ${t2(d.groesse.unterschied.t)}).`,
    'Ein zweiter Agent hat die Verträge mit eigenem Code gelesen und nachgerechnet: 0,8 % im Jahr (t = 1,63), dasselbe Urteil. Bei 426 gemeinsamen Deals stimmen die Renditen überein. Mit beiden Listen zusammen sind es 0,4 % (t = 0,67).',
    'Kurse: Minutenkurse aus der freien Sammlung mito0o852/OHLCV-1m, bis März 2026. Steuern zählen nicht.',
  ], Bild,
}
