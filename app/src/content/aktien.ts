import { num, pct, usd } from '../lib/fmt'
import type { Urteil } from '../lib/bewertung'
import notizen from '../data/aktien-notizen.json'

export const URTEIL: Record<Urteil, [string, string]> = {
  guenstig: ['Günstig', 'Der Preis liegt unter unserem vorsichtigen Fall.'],
  fair: ['Fair', 'Der Preis liegt zwischen unserem vorsichtigen und dem mittleren Fall.'],
  ambitioniert: ['Ambitioniert', 'Der Preis liegt zwischen dem mittleren und dem guten Fall.'],
  hoffnung: ['Viel Hoffnung', 'Der Preis liegt über unserem guten Fall.'],
}

/** Kurze Namen für enge Flächen. */
export const KURZ: Record<string, string> = {
  LLY: 'Eli Lilly', ATRC: 'AtriCure', IBM: 'IBM', RGTI: 'Rigetti', PLTR: 'Palantir', SOUN: 'SoundHound AI', LMT: 'Lockheed Martin', VVX: 'V2X', AAPL: 'Apple', ATEN: 'A10 Networks',
  NVDA: 'Nvidia', POWI: 'Power Integrations', CRWD: 'CrowdStrike', RPD: 'Rapid7', GEV: 'GE Vernova', PLPC: 'Preformed Line', ROK: 'Rockwell Automation', KAI: 'Kadant', COST: 'Costco', COCO: 'Vita Coco',
}

type Stand = (typeof notizen.firmen)['LLY']
export interface Memo { was: string; text: (a: Stand) => string; quelle?: [string, string] }
const marge = (a: Stand) => pct(a.fcf / a.umsatz, 0), g = (a: Stand) => pct(a.eingepreist)

/** Notizen vom 19. Dezember 2026. Zahlen aus aktien-notizen.json (eingefroren), Fakten aus der genannten Quelle. */
export const memo = (t: string) => MEMOS[t].text(notizen.firmen[t as keyof typeof notizen.firmen])
export const MEMOS: Record<string, Memo> = {
  LLY: { was: 'Pharmakonzern, bekannt für Mounjaro gegen Typ-2-Diabetes.', text: (a) => `Wächst für seine Größe enorm, zuletzt um ${pct(a.wachstum_quartal)}. Der Preis verlangt aber ${g(a)} im Jahr, und das zehn Jahre lang. Lilly steckt gerade ${usd(-a.fcf_teile.investiert)} im Jahr in neue Anlagen, deshalb ist die reife Marge hier nur angenommen.` },
  ATRC: { was: 'Medizintechnik für Eingriffe am Herzen, vor allem bei Vorhofflimmern.', text: (a) => `Verlässliches Wachstum, aber unterm Strich bleibt noch kaum Geld hängen. Aktienlöhne von ${usd(a.fcf_teile.aktienloehne)} fressen den größten Teil des Cashflows. Im Preis steckt, dass sich das klar ändert.` },
  IBM: { was: 'Software, Beratung und Großrechner. Quantencomputer sind nur ein kleiner Teil.', text: (a) => `Wer IBM wegen Quanten kauft, kauft vor allem eine Softwarefirma. Die ist solide und verdient gut. In drei Jahren wuchs sie aber nur um ${pct(a.wachstum3)} im Jahr, der Preis verlangt fast das Dreifache.` },
  RGTI: { was: 'Baut Quantencomputer und vermietet Rechenzeit über die Cloud.', text: (a) => `Der Umsatz liegt bei ${usd(a.umsatz)} und schrumpft. Der Börsenwert ist das ${num(a.boersenwert / a.umsatz, 0)}-Fache davon. Das ist eine Wette auf einen Durchbruch. Eine Rechnung mit Cashflows sagt hier nur, wie groß die Wette ist.` },
  PLTR: { was: 'Software, mit der Behörden und Firmen ihre Daten auswerten.', text: (a) => `Operativ beeindruckend: Der Umsatz hat sich im letzten Quartal fast verdoppelt, die Marge liegt bei ${marge(a)}. Der Preis ist trotzdem das ${num(a.boersenwert / a.umsatz, 0)}-Fache des Umsatzes. Selbst mit einer so hohen Marge kommt unser guter Fall nicht an den Preis heran.` },
  SOUN: { was: 'Sprach-KI für Autos, Fernseher und Kundenservice.', text: (a) => `Wächst schnell, aber teils zugekauft: Seit September 2026 gehört LivePerson dazu. Die Firma verliert noch Geld, ${usd(-a.fcf)} in zwölf Monaten. Bereinigt will sie in der zweiten Jahreshälfte 2027 schwarze Zahlen schreiben. Das faire Urteil hängt ganz an der angenommenen Marge.`, quelle: ['Quartalsbericht, November 2026', 'https://finviz.com/news/417613/soundhound-ai-reports-record-q3-revenue-and-guides-to-sustained-adjusted-ebitda-profitability-within-2h-2027'] },
  LMT: { was: 'Rüstungskonzern: Flugzeuge, Raketen, Hubschrauber und Raumfahrt.', text: (a) => `Der Preis verlangt ${g(a)} Wachstum, zuletzt waren es ${pct(a.wachstum_quartal)}. Das ist machbar, wenn das Tempo bleibt. Pensionslasten fehlen in unserer Rechnung, das macht Lockheed etwas zu schön.` },
  VVX: { was: 'Dienstleister für das Militär, 2022 aus einer Fusion entstanden.', text: (a) => `Hier steckt von allen zwanzig am wenigsten Wachstum im Preis. Der Auftragsbestand ist hoch: 12,8 Mrd. Dollar, davon aber erst 2,6 Mrd. fest finanziert. Wir rechnen mit ${pct(a.reif, 0)} reifer Marge, echt sind gerade ${marge(a)}. Die Fusion verzerrt Wachstum und Aktienzahl.`, quelle: ['Quartalsbericht bei der SEC, November 2026', 'https://www.sec.gov/Archives/edgar/data/0001601548/000160154826000050/v2xq32026pressreleasefin.htm'] },
  AAPL: { was: 'iPhone, Mac und Dienste rundherum.', text: (a) => `An der Qualität liegt es nicht, hier stimmt jeder Punkt. Nur verlangt der Preis ${g(a)} Wachstum im Jahr, geliefert hat Apple über drei Jahre ${pct(a.wachstum3)}. Bei dieser Größe wäre das fast ohne Vorbild.` },
  ATEN: { was: 'Netzwerktechnik und Schutz vor Überlastungsangriffen.', text: (a) => `Im letzten Quartal sprang der Umsatz um ${pct(a.wachstum_quartal)}, über drei Jahre waren es nur ${pct(a.wachstum3)} im Jahr. Der Preis nimmt an, dass der Sprung erst der Anfang ist.` },
  NVDA: { was: 'Chips und Systeme für KI-Rechenzentren.', text: (a) => `Der Preis verlangt weniger Wachstum als bei Apple oder Costco, obwohl sich der Umsatz zuletzt verdoppelt hat. Der Markt glaubt also nicht, dass das so weitergeht. Genau da liegt das Risiko: Rechenzentren bringen rund 93 % des Umsatzes, und eine Marge von ${marge(a)} lockt Konkurrenz an. Der Chefposten ist seit November nur kommissarisch besetzt.`, quelle: ['Zusammenfassung der Telefonkonferenz, November 2026', 'https://www.itiger.com/news/1137495589'] },
  POWI: { was: 'Chips für Netzteile, Haushaltsgeräte und Industrie.', text: (a) => `Der Umsatz ist drei Jahre lang geschrumpft, um ${pct(-a.wachstum3)} im Jahr. Jetzt dreht er leicht, zuletzt ${pct(a.wachstum_quartal)}. Der Preis hat die Erholung schon weit vorweggenommen.` },
  CRWD: { was: 'Schutzsoftware für Computer, Cloud und Zugänge.', text: (a) => `Wächst stark, zahlt aber ${usd(a.fcf_teile.aktienloehne)} im Jahr in Aktien an die eigenen Leute. Danach bleiben ${marge(a)} Marge. CrowdStrike will außerdem Zscaler für rund 43,9 Mrd. Dollar in eigenen Aktien kaufen. Der Deal ist noch nicht durch und fehlt in der Rechnung.`, quelle: ['Help Net Security, November 2026', 'https://helpnetsecurity.com/2026/11/23/crowdstrike-zscaler-43-9-billion-acquisition'] },
  RPD: { was: 'Sicherheitssoftware, die Schwachstellen und Angriffe findet.', text: (a) => `Sieht billig aus und schrumpft: Die wiederkehrenden Umsätze lagen zuletzt 2,2 % unter dem Vorjahr. Die Firma meldet rund 130 Mio. Dollar freien Cashflow als Jahresziel. Nach Aktienlöhnen bleiben in den letzten zwölf Monaten nur ${usd(a.fcf)}.`, quelle: ['Zusammenfassung der Quartalszahlen, November 2026', 'https://quartr.com/events/rapid7-inc-rpd-q3-2026_33q8rkPx'] },
  GEV: { was: 'Gasturbinen, Windräder und Technik für Stromnetze.', text: (a) => `Der spannendste Streitfall. Die Cashflow-Marge schoss auf ${marge(a)}, der Median der letzten Jahre sagt ${pct(a.reif, 0)}. Das Plus im letzten Quartal erklärt die Firma mit Umlaufvermögen, also damit, wann Geld fließt, und mit mehr Gewinn. Hält die Marge, ist die Aktie günstig. Fällt sie zurück, steckt sehr viel Hoffnung drin. Aktienlöhne fehlen in unserer Quelle.`, quelle: ['Quartalsbericht bei der SEC, Oktober 2026', 'https://www.sec.gov/Archives/edgar/data/0001996810/000199681026000162/gevpressrelease3q26.htm'] },
  PLPC: { was: 'Klemmen, Halterungen und Verbinder für Strom- und Glasfaserleitungen.', text: (a) => `Profitiert vom Netzausbau, zuletzt ${pct(a.wachstum_quartal)} mehr Umsatz. Über drei Jahre waren es nur ${pct(a.wachstum3)} im Jahr. Von jedem Dollar Umsatz bleiben dabei nur rund ${num((a.fcf / a.umsatz) * 100, 0)} Cent übrig.` },
  ROK: { was: 'Steuerungen und Software für automatisierte Fabriken.', text: (a) => `Eine starke Firma, die gerade nicht wächst: ${pct(a.wachstum3)} im Jahr über drei Jahre. Der Preis verlangt ${g(a)}. Da muss die große Welle an neuen Fabriken wirklich kommen.` },
  KAI: { was: 'Maschinen und Ersatzteile für Papier, Recycling und Holz.', text: (a) => `Ruhiges Geschäft mit ordentlicher Marge. Der Preis liegt nur hauchdünn über unserem guten Fall. Mit der heutigen Marge von ${marge(a)} wäre das Urteil eine Stufe besser.` },
  COST: { was: 'Großmärkte, für deren Einkauf Kunden Mitglied sein müssen.', text: (a) => `Ein großartiger Händler mit dünner Marge, ${num((a.fcf / a.umsatz) * 100, 1)} Cent je Dollar Umsatz. Wir rechnen mit ${pct(a.reif, 0)}, weil unsere Regel nicht tiefer geht. Auch damit müsste Costco fast doppelt so schnell wachsen wie in den letzten drei Jahren.` },
  COCO: { was: 'Getränke, vor allem Kokoswasser.', text: (a) => `Zuletzt ${pct(a.wachstum_quartal)} Wachstum, dazu keine Nettoschulden. Alles hängt an der Marge: Im Mittel der letzten Jahre waren es ${pct(a.reif, 0)}, heute sind es ${marge(a)}.` },
}
