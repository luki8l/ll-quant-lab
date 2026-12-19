const nf = (d: number) => new Intl.NumberFormat('de-DE', { minimumFractionDigits: d, maximumFractionDigits: d })
const minus = (s: string) => s.replace('-', '−')
export const num = (x: number, d = 2) => minus(nf(d).format(Math.abs(x) < 0.5 * 10 ** -d ? 0 : x))
export const pct = (x: number, d = 1) => num(x * 100, d) + '\u00a0%'
const MON = ['Jan', 'Feb', 'März', 'Apr', 'Mai', 'Juni', 'Juli', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez']
export const monthYear = (iso: string) => `${MON[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`
export const day = (iso: string) => `${Number(iso.slice(8, 10))}. ${MON[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`
