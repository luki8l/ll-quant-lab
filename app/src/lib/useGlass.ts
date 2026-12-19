import { useEffect, useRef } from 'react'

/** Zeichnet jedes Bild neu, solange die Fläche sichtbar ist. Bei reduzierter Bewegung nur, wenn sich etwas ändert. */
export function useGlass(draw: (c: CanvasRenderingContext2D, w: number, h: number, phase: number, calm: boolean, css: (v: string) => string) => void) {
  const ref = useRef<HTMLCanvasElement>(null), fn = useRef(draw), paint = useRef<() => void>(() => {})
  fn.current = draw
  useEffect(() => {
    const el = ref.current!, c = el.getContext('2d')!, mq = matchMedia('(prefers-reduced-motion: reduce)')
    let raf = 0, on = true, w = 0, h = 0
    const css = (v: string) => getComputedStyle(el).getPropertyValue(v).trim()
    const frame = (t: number) => {
      const d = Math.min(2, devicePixelRatio || 1)
      if (el.width !== Math.round(w * d) || el.height !== Math.round(h * d)) { el.width = Math.round(w * d); el.height = Math.round(h * d) }
      c.setTransform(d, 0, 0, d, 0, 0); c.clearRect(0, 0, w, h)
      if (w) fn.current(c, w, h, t / 420, mq.matches, css)
    }
    const loop = (t: number) => { frame(t); raf = on && !mq.matches ? requestAnimationFrame(loop) : 0 }
    paint.current = () => { if (!raf) frame(0) }
    const ro = new ResizeObserver(() => { w = el.clientWidth; h = el.clientHeight; paint.current() })
    const io = new IntersectionObserver(([e]) => { on = e.isIntersecting; if (on && !raf) raf = requestAnimationFrame(loop) })
    ro.observe(el); io.observe(el)
    return () => { ro.disconnect(); io.disconnect(); cancelAnimationFrame(raf) }
  }, [])
  useEffect(() => paint.current())
  return ref
}
