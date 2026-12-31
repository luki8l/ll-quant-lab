import type { ReactNode } from 'react'
import urteile from '../data/urteile.json'
import { PAPERS, type Verdict, verdictOf } from './papers'

/** Das Inhaltsverzeichnis des Blogs. Neueste zuerst. Texte der zweiten Runde liegen je Frage in content/studien/<id>.tsx und werden erst beim Öffnen geladen. */
export type Art = 'Depot' | 'Aktien' | 'Krypto' | 'Handwerk'
export interface Eintrag { id: string; frage: string; wer: string; art: Art; datum: string }
export interface Kriterium { text: string; wert: number; grenze: number | null; erfuellt: boolean }
export interface Artikel {
  idee: string; titel: string; url: string; gegen?: { label: string; url?: string }; antwort: string; haken: string; folge: string; mehr?: { label: string; url: string }
  kriterien?: Kriterium[]; zeigt?: (k: Kriterium) => string; hinweise?: string[]; Bild: () => ReactNode
}

const ALT: Record<string, [string, Art]> = { endversion: ['Renaissance, Jim Simons', 'Handwerk'], umbau: ['Bridgewater (2012)', 'Depot'], faber: ['Faber (2007)', 'Depot'], tsmom: ['Moskowitz, Ooi, Pedersen (2012)', 'Depot'], volmanaged: ['Moreira, Muir (2017)', 'Depot'], hrp: ['López de Prado (2016)', 'Handwerk'] }
/** Datum, an dem eine Frage gerechnet wurde, wenn nicht der 20.12.2026. */
const AM: Record<string, string> = { minifonds: '2026-12-30', rauswurf: '2026-12-24', geplatzt: '2026-12-24', uebernahme: '2026-12-24', ausbruch: '2026-12-24', leitplanken: '2026-12-21', risikoplanken: '2026-12-21', ratsche: '2026-12-21', komplex: '2026-12-21', ibs: '2026-12-21', sektorzyklus: '2026-12-21', korrelation: '2026-12-21', quartal: '2026-12-21', faktormomentum: '2026-12-21', ibsschluss: '2026-12-22', monatsende: '2026-12-22', kleinvorrang: '2026-12-22', zwillinge: '2026-12-24', steuerfonds: '2026-12-24', wmtrade: '2026-12-24', indikatoren: '2026-12-24', vwap: '2026-12-24' }
const NEU: Eintrag[] = ([
  ['minifonds', 'Taugt das Hedgefonds-Rezept aus Instagram?', 'quantscience_ (2026), Novy-Marx', 'Aktien'],
  ['rauswurf', 'Lohnt es sich, zu kaufen, was aus dem S&P 500 fliegt?', 'Arnott und andere (2023) gegen Greenwood, Sammon (2025)', 'Aktien'],
  ['geplatzt', 'Wird man bezahlt, wenn man nach einer geplatzten Übernahme kauft?', 'Mitchell, Pedersen, Pulvino (2007)', 'Aktien'],
  ['uebernahme', 'Wird man dafür bezahlt, die letzten Prozent einer Übernahme abzuwarten?', 'Mitchell, Pulvino (2001)', 'Aktien'],
  ['ausbruch', 'Machen Ausbrüche am Morgen wirklich 1.637 Prozent?', 'Zarattini, Barbon, Aziz (2024)', 'Handwerk'],
  ['vwap', 'Macht eine einzige Linie im Chart reich?', 'Zarattini, Aziz (2023)', 'Handwerk'],
  ['indikatoren', 'RSI, MACD, Bollinger: Sind das 24 Meinungen, und verdient eine davon Geld?', 'Bajgrowicz, Scaillet (2012); Neely und andere (2014)', 'Handwerk'],
  ['steuerfonds', 'Kaufen, was Amerikaner vor Silvester aus Steuergründen wegwerfen?', 'Starks, Yong, Zheng (2006); Carrion, Zhang (2024)', 'Depot'],
  ['wmtrade', 'Fällt die Börse, wenn die Nationalmannschaft rausfliegt?', 'Edmans, García, Norli (2007)', 'Aktien'],
  ['zwillinge', 'Zwei Aktien, eine Firma: Lohnt es sich, immer die billigere zu halten?', 'Schultz, Shive (2010)', 'Aktien'],
  ['kleinvorrang', 'Verdient man an Rückkaufangeboten, wenn man weniger als 100 Aktien hat?', 'Lakonishok, Vermaelen (1990)', 'Aktien'],
  ['monatsende', 'Wird man bezahlt, wenn man Staatsanleihen vor den Index-Käufern hält?', 'Hartley, Schwarz (2019)', 'Depot'],
  ['ibsschluss', 'Bleibt vom IBS etwas übrig, wenn man sich vor dem Schluss entscheidet?', 'Fortsetzung von Nr. 36', 'Depot'],
  ['faktormomentum', 'Reicht bei Faktoren ein einziger Monat Momentum?', 'Rönkkö, Holmi (2026)', 'Handwerk'],
  ['quartal', 'Welchen Monat im Quartal sollte man Aktien halten?', 'Vojtko, Dujava (2026); Guo, Wachter (2026)', 'Depot'],
  ['korrelation', 'Warnt es, wenn alle Sektoren plötzlich gleich laufen?', 'Mesicek (2026)', 'Depot'],
  ['sektorzyklus', 'Wandert das Momentum der Sektoren durch den Monat?', 'Vojtko, Dujava (2026)', 'Depot'],
  ['ibs', 'Kaufen, wenn der Tag ganz unten schließt?', 'Pagonidis (2013), Quantpedia (2026)', 'Depot'],
  ['komplex', 'Sagen Modelle mit mehr Parametern als Daten den Markt voraus, oder ist das nur Momentum?', 'Kelly, Malamud, Zhou (2024) gegen Nagel (2025)', 'Handwerk'],
  ['ratsche', 'Schützt Dybvigs Ratsche die Ausgaben, ohne zu viel zu kosten?', 'Dybvig (1999)', 'Depot'],
  ['risikoplanken', 'Kürzen Leitplanken nach dem Risiko des Plans weniger tief?', 'Fitzpatrick, Tharp (Kitces)', 'Depot'],
  ['leitplanken', 'Darf man mehr entnehmen, wenn man in schlechten Jahren kürzt?', 'Guyton, Klinger (2006)', 'Depot'],
  ['insider', 'Wird man bezahlt, wenn man den Käufen der Chefs folgt, die nur selten kaufen?', 'Cohen, Malloy, Pomorski (2012)', 'Aktien'],
  ['leerfluss', 'Sagt der tägliche Anteil der Leerverkäufe noch etwas voraus?', 'Wang, Yan, Zheng (2020)', 'Aktien'],
  ['eindeckung', 'Fallen Aktien, aus denen Leerverkäufer schwer wieder herauskommen?', 'Hong und andere (2016)', 'Aktien'],
  ['waehrung', 'Zahlt die Zinsdifferenz bei Währungen noch?', 'Daniel, Hodrick, Lu (2017)', 'Depot'],
  ['auktionen', 'Wird man bezahlt, wenn man dem Staat seine neuen Anleihen abnimmt?', 'Lou, Yan, Zhang (2013)', 'Depot'],
  ['endspurt', 'Drehen die Verlierer des Tages in der letzten halben Stunde?', 'Baltussen, Da, Soebhag (2024)', 'Aktien'],
  ['zwang', 'Wird man bezahlt, wenn man Coins kauft, die andere verkaufen müssen?', 'Bianchi, Babiak, Dickerson (2022)', 'Krypto'],
  ['carry', 'Zahlt dich noch jemand dafür, gehebelte Krypto-Käufer zu bedienen?', 'He, Manela, Ross, von Wachter (2022)', 'Krypto'],
  ['rueckprall', 'Wird man bezahlt, wenn man nach dem Druck der Optionshändler kauft?', 'Baltussen und andere (2021)', 'Handwerk'],
  ['schlussdruck', 'Kann man mitschwimmen, wenn Optionshändler zum Schluss hinterherlaufen müssen?', 'Baltussen, Da, Lammers, Martens (2021)', 'Handwerk'],
  ['vixkurve', 'Weiß die VIX-Kurve, wann man auf ruhige Märkte wetten darf?', 'Simon, Campasano (2013)', 'Handwerk'],
  ['flaeche', 'Verdient man noch daran, Schwankung zu verkaufen?', 'Johnson (2017)', 'Handwerk'],
  ['inflation', 'Hielten die Inflations-Tipps von 2021, als die Inflation wirklich kam?', 'Neville, Harvey und andere (2021)', 'Depot'],
  ['chartbild', 'Liest eine KI Charts besser als jede einfache Regel?', 'Jiang, Kelly, Xiu (2023)', 'Aktien'],
  ['technik', 'Dreht der Kurs an Elliott-Wellen und alten Marken öfter als an zufälligen?', 'Osler (2000)', 'Aktien'],
  ['pe', 'Kann man Private Equity mit billigen Aktien und Kredit nachbauen?', 'Stafford (2022)', 'Depot'],
  ['verfall', 'Verliert ein Börsentrick mehr als die Hälfte, sobald ihn alle kennen?', 'McLean, Pontiff (2016)', 'Handwerk'],
  ['nacht', 'Verdient man mit Aktien nur, wenn die Börse zu ist?', 'Haghani, Ragulin, Dewey (2022)', 'Depot'],
  ['zone', 'Stimmt eine 80-Prozent-Zone für den Kurs in einem Monat?', 'Bollerslev und andere (2018)', 'Aktien'],
  ['hebel', 'Bringt ein 2x-ETF über fünf Jahre meistens weniger als der einfache?', 'Avellaneda, Zhang (2009)', 'Aktien'],
  ['dip', 'Schlägt Halten das Warten auf einen Rücksetzer?', 'AQR (2025)', 'Depot'],
  ['bitcoin', 'Macht eine Prise Bitcoin ein normales Depot besser?', 'Brière, Oosterlinck, Szafarz (2015)', 'Krypto'],
  ['kredit', 'Schlägt ein gemischtes Depot auf Kredit 100 % Aktien?', 'Asness (1996)', 'Depot'],
  ['ausdauer', 'Wächst kaum eine Firma lange schneller als die anderen?', 'Chan, Karceski, Lakonishok (2003)', 'Aktien'],
  ['margen', 'Frisst der Wettbewerb hohe Gewinnmargen in fünf Jahren auf?', 'Fama, French (2000)', 'Aktien'],
  ['langfrist', 'Treffen 20.000 simulierte Zukünfte Umsatz und Marge in zehn Jahren?', 'Mauboussin und andere (2016)', 'Aktien'],
  ['versicherung', 'Fährt man mit weniger Aktien besser als mit einer Börsenversicherung?', 'Israelov (2019)', 'Depot'],
  ['vorlauf', 'Kann man den großen Fonds beim Umschichten vorauslaufen?', 'Harvey, Mazzoleni, Melone (2025)', 'Depot'],
  ['lotterie', 'Enttäuschen Aktien nach einem riesigen Tagessprung?', 'Bali, Cakici, Whitelaw (2011)', 'Aktien'],
  ['verwaesserung', 'Laufen Firmen mit Rückkäufen besser als Firmen, die ständig Aktien ausgeben?', 'Pontiff, Woodgate (2008)', 'Aktien'],
  ['glueck', 'Kann eine Formel warnen, dass ein Rücktest nur Glück war?', 'Bailey und andere (2017)', 'Handwerk'],
] as const).map(([id, frage, wer, art]) => ({ id, frage, wer, art, datum: AM[id] ?? '2026-12-20' }))

export const EINTRAEGE: Eintrag[] = [...NEU.filter((e) => e.id in urteile), ...PAPERS.map((p) => ({ id: p.id, frage: p.frage, wer: ALT[p.id][0], art: ALT[p.id][1], datum: '2026-12-19' }))]
export const urteilVon = (id: string): Verdict => (urteile as Record<string, Verdict>)[id] ?? verdictOf(id as never)

const MODULE = import.meta.glob<{ artikel: Artikel }>('./studien/*.tsx')
export const laden = (id: string) => MODULE[`./studien/${id}.tsx`]?.().then((m) => m.artikel)
