const nf = (d: number) => new Intl.NumberFormat('de-DE', { minimumFractionDigits: d, maximumFractionDigits: d })
const minus = (s: string) => s.replace('-', '−')
export const num = (x: number, d = 2) => minus(nf(d).format(Math.abs(x) < 0.5 * 10 ** -d ? 0 : x))
export const pct = (x: number, d = 1) => num(x * 100, d) + '\u00a0%'
const MON = ['Jan', 'Feb', 'März', 'Apr', 'Mai', 'Juni', 'Juli', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez']
export const monthYear = (iso: string) => `${MON[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`
export const day = (iso: string) => `${Number(iso.slice(8, 10))}. ${MON[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`
/** Dollarbeträge in drei bis vier Stellen. */
export const usd = (x: number) => {
  const a = Math.abs(x), [t, n] = a >= 1e12 ? [1e12, 'Bio.'] : a >= 1e9 ? [1e9, 'Mrd.'] : [1e6, 'Mio.'], v = x / (t as number)
  return `${num(v, Math.abs(v) < 10 ? 1 : 0)}\u00a0${n}\u00a0Dollar`
}
