import type { Verdict } from '../content/papers'

const STAND: Record<Verdict, [number, string]> = { haelt: [0.92, 'var(--green)'], teils: [0.5, 'var(--amber)'], kippt: [0.13, 'var(--pink)'] }

/** Ein Reagenzglas je Frage: leer und gestrichelt, solange sie offen ist, danach so voll, wie die Idee gehalten hat. */
export function Rohr({ urteil }: { urteil?: Verdict }) {
  const [h, c] = urteil ? STAND[urteil] : [0, ''], y = 46 - h * 36
  return (
    <svg className="rohr" viewBox="0 0 24 50" aria-hidden="true">
      {urteil && <path d={`M6.2 ${y}Q9 ${y - 1.8} 12 ${y}T17.8 ${y}V40A5.8 5.8 0 0 1 6.2 40Z`} fill={c} />}
      <path d="M6 4V40A6 6 0 0 0 18 40V4M3.5 4H20.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeDasharray={urteil ? undefined : '3 3.4'} opacity={urteil ? 1 : 0.5} />
    </svg>
  )
}
