import d from '../../data/studien/minifonds.json'
import g from '../../data/studien/minifonds_gegen.json'
import { num, pct } from '../../lib/fmt'
import { Balken, BLAU, GRAU, Kurve, ROSA, Zahlen } from '../../parts/Bilder'
import type { Artikel } from '../blog'

const o = d.original, v = d.vergleich, s = d.spy, h = d.fallen.heute, sg = d.sieger, vz = (x: number, n = 1) => `${x >= 0.5 * 10 ** (-n - 2) ? '+' : ''}${pct(x, n)}`, k = d.kalender.map((x) => x.pro_jahr)

function Bild() {
  return (
    <div className="bild">
      <h3>Dasselbe Rezept, zwei Listen</h3>
      <Kurve k={{ start: d.von, reihen: { heute: h.kurve.map((x) => x * 100), ehrlich: d.kurve.original.map((x) => x * 100), spy: d.kurve.spy.map((x) => x * 100) } }} linien={[['heute', 'Mit der S&P-Liste von heute', ROSA], ['ehrlich', 'Mit der Liste von damals', BLAU], ['spy', 'S&P 500', GRAU]]} label="Das Rezept mit der heutigen und mit der damaligen Mitgliederliste" />
      <p className="note">Wer mit der heutigen Liste zurückrechnet, kauft Tesla und Super Micro, Monate oder Jahre bevor sie in den Index kamen. {pct(h.fremd_anteil, 0)} der Plätze im Depot gingen an Aktien, die damals gar nicht im S&P 500 waren. Sie brachten {pct(h.beitrag_fremd, 0)} des Gewinns.</p>
      <h3>Pro Jahr seit Juli 2011</h3>
      <Balken zeig={(x) => vz(x)} reihen={[{ name: 'Rezept aus dem Post', wert: o.alles.pro_jahr, farbe: BLAU }, { name: 'Alle Aktien gleich viel', wert: v.alles.pro_jahr, farbe: GRAU }, { name: 'S&P 500', wert: s.alles.pro_jahr, farbe: GRAU }, { name: 'Bester von 880 Fonds bis 2020', wert: sg.alles.pro_jahr, farbe: BLAU }]} />
      <Zahlen liste={[['Schlägt so viele Zufallsfonds', pct(d.affen.alles.geschlagen, 0)], ['Größter Rückgang', pct(-o.alles.rueckgang, 0)], ['Schwankung, S&P 500', `${pct(o.alles.schwankung, 0)}, ${pct(s.alles.schwankung, 0)}`]]} />
      <a className="btn" href="#bauen">Selbst bauen und Monat für Monat ansehen</a>
    </div>
  )
}

export const artikel: Artikel = {
  idee: 'Ein Instagram-Post erklärt in acht Schritten den eigenen Mini-Hedgefonds: Drei Strategien kaufen jeden Monat je zwei Aktien, eine nach Kursgewinn, eine nach Preis, eine nach Ertrag. Gerechnet wird dort mit sechs erfundenen Aktien. Wir spielen das Rezept mit allen Mitgliedern des S&P 500 seit 2011 durch, auch mit denen, die es nicht mehr gibt, und bauen dazu jeden Fonds, den man daraus noch hätte machen können: 880 Stück.',
  titel: 'quantscience_ (Instagram, 30.12.2026): How to Create Your Own Mini Hedge Fund. Dahinter Novy-Marx: Quality Investing', url: 'https://mysimon.rochester.edu/novy-marx/research/QDoVI.pdf',
  gegen: { label: 'Leippold, Rueegg (2018): The mixed vs the integrated approach to style investing: Much ado about nothing?', url: 'https://econpapers.repec.org/RePEc:bla:eufman:v:24:y:2018:i:5:p:829-855' },
  antwort: `Ein bisschen. Nach Gebühren brachte das Rezept ${pct(o.alles.pro_jahr)} im Jahr, alle Aktien zu gleichen Teilen ${pct(v.alles.pro_jahr)}. Der Vorsprung ist aber nicht von Glück zu trennen (t = ${num(o.alles.t)}), und der S&P 500 schaffte ${pct(s.alles.pro_jahr)} mit weniger Schwankung. Der beste der 880 Fonds bis 2020 hielt danach mit ${pct(sg.zu.pro_jahr)} im Jahr und Platz ${sg.rang_zu}. Eines von zwei Kriterien ist damit erfüllt.`,
  haken: `Mit der heutigen Mitgliederliste sieht dasselbe Rezept nach ${pct(h.original.pro_jahr, 0)} im Jahr aus. Der Fehler passiert leicht, weil die heutige Liste überall gratis steht, die alten aber nicht. Dazu kommt der Zufall: Je nachdem, an welchem Handelstag im Monat man umbaut, sind es ${pct(Math.min(...k))} bis ${pct(Math.max(...k))}. Mit sechs Aktien hängt viel an einzelnen Namen, zum Beispiel Nvidia und Robert Half.`,
  folge: 'In die Fonds kommt nichts. Das Original, der beste Fonds bis 2020 und der Trick mit den fünf Aktien aus einem Forum laufen ab Januar 2027 live mit Spielgeld weiter. Erst dort zeigt sich, ob etwas dran ist.',
  mehr: { label: 'Zum Baukasten', url: '#bauen' },
  kriterien: [{ text: 'Das Rezept schlägt den Vergleich aus dem Post, t ≥ 2', wert: o.alles.t, grenze: 2, erfuellt: d.kriterien[0].erfuellt }, { text: 'Der Sieger bis 2020 liegt auch danach vorn', wert: sg.zu.vorsprung, grenze: 0, erfuellt: d.kriterien[1].erfuellt }], zeigt: (x) => (x.grenze === 2 ? `t = ${num(x.wert)}` : `${vz(x.wert)} im Jahr, Platz ${sg.rang_zu}`),
  hinweise: [
    `Kurse gab es im Schnitt für ${num(d.daten.mit_kurs, 0)} von ${num(d.daten.mitglieder, 0)} Mitgliedern. ${d.daten.aus_minuten} verschwundene Aktien kommen aus einer freien Sammlung von Minutenkursen, ihre Dividenden sind geschätzt. Die Herkunft dieser Sammlung ist nicht ganz klar, laut Beschreibung stammt sie von Finnhub.`,
    `Einen Rang bei Quality hatten nur rund ${num(d.daten.raenge.quality, 0)} Aktien. Banken, Versicherer und viele Versorger melden keinen Rohgewinn.`,
    `Ein zweiter Agent hat alles mit eigenem Code nachgerechnet und kam auf dasselbe Urteil. Mit derselben Aktienzahl wie wir landete er bei ${pct(g.original_gleiche_aktienzahl)} im Jahr, mit der Aktienzahl vom Deckblatt der Berichte bei ${pct(g.original_deckblatt)}. Er fand mehrere Datenfehler, vor allem falsch verbuchte Abspaltungen. Sie sind behoben.`,
    `Welcher Fonds bis 2020 vorn lag, hängt an Kleinigkeiten. Ein einziger berichtigter Tag bei Expedia machte einen anderen zum Sieger. In der Gegenrechnung gewinnt derselbe Fonds ohne Branchen-Deckel und kommt danach auf Platz ${g.sieger_rang}.`,
    `Dass der Sieger bis 2020 auch danach vorn lag, kann Glück sein. Unter 880 Fonds ganz ohne Können hätte der beste in ${num(d.alle.reality_check.offen * 100, 0)} von 100 Fällen genauso geglänzt. Der Platz bis 2020 sagt über alle Fonds hinweg nichts über den Platz danach (Zusammenhang ${num(d.alle.spearman)}).`,
    `Der Trick aus dem Forum (fünf Aktien weit über ihrem 200-Tage-Schnitt) kam mit allen Firmen auf ${pct(d.forum.alle.pro_jahr)} im Jahr statt der behaupteten ${pct(d.forum.behauptet)}, ohne 2026 auf ${pct(d.forum.alle.ohne_2026)}. Verteilt man das Geld jeden Monat neu auf die fünf, sind es ${pct(d.forum.alle.gleich_verteilt)}. In der Gegenrechnung kam er auf ${pct(g.forum_alle)}, weil dort die Schnitte ohne Dividenden gerechnet sind. Auf zwei Punkte genau kennt man diese Zahl also nicht.`,
    'Reddit konnten wir nicht lesen, die Seite ist für uns gesperrt. Die Tricks kommen aus einem Faden bei Portfolio123 und aus dem Blog The Part Time Trader, beide gelesen. Von Novy-Marx haben wir Auszüge gelesen, von Leippold und Rueegg die Zusammenfassung.',
    'Mitgliederliste: fja05680/sp500 (MIT-Lizenz). Bilanzen: SEC, nutzbar ab dem Tag nach der Einreichung.',
  ], Bild,
}
