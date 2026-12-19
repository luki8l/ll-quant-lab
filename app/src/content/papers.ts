import { papers, variants } from '../lib/data'
import { num, pct } from '../lib/fmt'

export type Verdict = 'haelt' | 'teils' | 'kippt'
export type PaperId = 'faber' | 'tsmom' | 'volmanaged' | 'hrp' | 'umbau'
export interface PaperText { id: PaperId; frage: string; idee: string; autoren: string; titel: string; url: string; gegen?: { label: string; url: string }; antwort: string; haken: string; folge: string; mehr?: { label: string; url: string }; regel?: string; halten?: string }
const f = papers.faber, t = papers.tsmom, v = papers.volmanaged, h = papers.hrp
const r1 = variants.runde1, r2 = variants.runde2, won = Object.values(r1).filter((x) => x.ersetzt).length
const sure = (['preserve', 'core', 'equity'] as const).map((k) => pct(r2[k].vorsprung.vorne, 0))

export const verdictOf = (id: PaperId): Verdict => (id === 'umbau' ? (won === 4 ? 'haelt' : won ? 'teils' : 'kippt') : (papers[id].urteil as Verdict))

export const PAPERS: PaperText[] = [
  { id: 'umbau', frage: 'Schlagen komplexe Fonds nach Art der großen Häuser unsere einfachen?', idee: 'Zwölf neue Bauweisen: Risiko auf vier Wirtschaftslagen verteilt, Trend auf steigende und fallende Kurse, die stärksten Branchen und Länder, neun Krypto-Signale im Team. Ausgewählt auf alten Daten, geprüft auf neuen.', autoren: 'Bridgewater (2012)', titel: 'The All Weather Story, dazu Ideen von LGT und AQR', url: 'https://www.bridgewater.com/resources/all-weather-story.pdf',
    antwort: `Nein, bei keinem der vier Fonds. Bei Core kam die ausgewählte neue Bauweise in den Prüfjahren auf eine Sharpe Ratio von ${num(r1.core.varianten.K4.neu.sharpe)}, unsere einfache Version 1.0 auf ${num(r1.core.v1!.neu.sharpe)}.`,
    haken: 'Wer nach jedem Verlust das Risiko senkt, verpasst die Erholung. Das kurzfristige Trend-Signal verlor gut die Hälfte seiner Sharpe Ratio an Handelskosten. Und ein simples Depot aus US-Aktien und Staatsanleihen war seit 2007 schwer zu schlagen.',
    folge: `Eine zweite Runde mit weniger Regeln: Version 2.1 hält den Markt und legt den Trend obendrauf. Pro Risiko liegt sie im Rückblick bei Preserve und Core vorne, bei Equity Alpha gleichauf. Sicher ist das nicht: Vorne liegt sie in ${sure[0]}, ${sure[1]} und ${sure[2]} der neu gewürfelten Verläufe. Weil sie ihre Verlustgrenzen reißt, läuft sie nur im Vorwärts-Test mit.`, mehr: { label: 'Zu den Fonds', url: '#fonds' } },
  { id: 'faber', frage: 'Schützt ein simpler Zehn-Monats-Trend besser als Kaufen und Halten?', idee: 'Fünf Anlageklassen zu gleichen Teilen. Jede wird nur gehalten, solange sie über dem Schnitt ihrer letzten zehn Monatskurse liegt.', autoren: 'Mebane Faber (2007)', titel: 'A Quantitative Approach to Tactical Asset Allocation', url: 'https://ssrn.com/abstract=962461',
    antwort: `Ja. Der größte Verlust war ${pct(-f.regel.maxdd, 0)} statt ${pct(-f.halten.maxdd, 0)}. Das Verhältnis aus Rendite und Risiko ist ein wenig besser.`, haken: `Der Schutz kostet Rendite: ${pct(f.regel.rendite)} statt ${pct(f.halten.rendite)} pro Jahr. Wer Kursstürze aussitzt, hatte am Ende mehr.`, folge: 'Steckt im Fonds Core.', regel: 'Mit Trendfilter', halten: 'Kaufen und halten' },
  { id: 'tsmom', frage: 'Hilft es, nur zu halten, was im letzten Jahr gestiegen ist?', idee: 'Zehn ETFs zu gleichen Teilen. Jeder wird nur gehalten, wenn er über zwölf Monate mehr brachte als Cash.', autoren: 'Tobias Moskowitz, Yao Hua Ooi, Lasse Pedersen (2012)', titel: 'Time Series Momentum', url: 'https://doi.org/10.1016/j.jfineco.2011.11.003',
    antwort: `Ja, aber hauchdünn. Der größte Verlust sinkt von ${pct(-t.halten.maxdd, 0)} auf ${pct(-t.regel.maxdd, 0)}. Die Sharpe Ratio liegt nur bei ${num(t.regel.sharpe, 3)} gegen ${num(t.halten.sharpe, 3)}.`, haken: 'So ein kleiner Abstand ist nicht von Zufall zu unterscheiden. Das Original handelt außerdem Futures mit Hebel und auch auf fallende Kurse.', folge: 'Steckt im Fonds Preserve, weil dort der Schutz zählt.', regel: 'Nur Gewinner', halten: 'Kaufen und halten' },
  { id: 'volmanaged', frage: 'Bringt es mehr pro Risiko, bei hoher Schwankung weniger Aktien zu halten?', idee: 'Je stärker der S&P 500 im Vormonat geschwankt hat, desto kleiner wird die Aktienquote. Gehebelt wird nie.', autoren: 'Alan Moreira, Tyler Muir (2017)', titel: 'Volatility-Managed Portfolios', url: 'https://doi.org/10.1111/jofi.12513', gegen: { label: 'Cederburg, O’Doherty, Wang, Yan (2020)', url: 'https://doi.org/10.1016/j.jfineco.2020.04.015' },
    antwort: `Teils. Der größte Verlust schrumpft von ${pct(-v.halten.maxdd, 0)} auf ${pct(-v.regel.maxdd, 0)}. Pro Risiko brachte es trotzdem weniger: Sharpe Ratio ${num(v.regel.sharpe)} statt ${num(v.halten.sharpe)}.`, haken: `Die Regel ließ viel liegen: ${pct(v.regel.rendite)} statt ${pct(v.halten.rendite)} pro Jahr. Das passt zum Gegenpaper, das bei umsetzbaren Varianten meist keinen Vorteil findet.`, folge: 'Nur die Bremse daraus steckt im Fonds Digital Assets.', regel: 'Mit Bremse', halten: 'S&P 500 halten' },
  { id: 'hrp', frage: 'Schwankt ein Portfolio aus Machine-Learning-Clustern weniger als eine einfache Formel?', idee: 'Hierarchical Risk Parity sortiert ähnliche Anlagen in Gruppen und verteilt das Risiko erst zwischen den Gruppen, dann darin.', autoren: 'Marcos López de Prado (2016)', titel: 'Building Diversified Portfolios that Outperform Out-of-Sample', url: 'https://papers.ssrn.com/abstract=2708678', gegen: { label: 'Empirical Economics (2026)', url: 'https://link.springer.com/article/10.1007/s00181-026-02900-x' },
    antwort: `Nein. In der Simulation aus dem Paper gewinnt HRP klar, das haben wir nachgebaut. Mit zehn echten ETFs ist die Varianz ${pct(h.echt.gegen_ivp, 0)} höher als bei der einfachen Formel.`, haken: 'Die einfache Formel heißt inverse Varianz: Was weniger schwankt, bekommt mehr Gewicht. Mehr Technik half hier nicht.', folge: 'Kommt in keinen Fonds.' },
]
export const VERDICT: Record<Verdict, string> = { haelt: 'Hält', teils: 'Teils', kippt: 'Kippt' }
export const QUEUE = [
  ['Vola-Steuerung über mehrere Faktoren', 'DeMiguel, Martín-Utrera, Uppal (2024)', 'https://doi.org/10.1111/jofi.13395'],
  ['Kosten schon im Optimierer', 'Ledoit, Wolf (2025)', 'https://doi.org/10.1016/j.qref.2025.101962'],
  ['153 Aktienfaktoren auf dem Prüfstand', 'Jensen, Kelly, Pedersen (2023)', 'https://jkpfactors.com/'],
  ['Machine Learning nach Handelskosten', 'Jensen, Kelly, Malamud, Pedersen (im Druck)', 'https://papers.ssrn.com/abstract=4187217'],
  ['Reinforcement Learning für Portfolios', 'Masoudy, Pourkhanali, Khezr (2026)', 'https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7383934'],
  ['Mehr Parameter als Daten', 'Kelly, Malamud, Zhou (2024) gegen Nagel (2025)', 'https://www.nber.org/papers/w34104'],
  ['Signale aus Sprachmodellen', 'Gao, Jiang, Yan (2025)', 'https://arxiv.org/abs/2512.23847'],
]
