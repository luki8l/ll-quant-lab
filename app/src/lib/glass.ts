/** Laborgläser auf Canvas. Jedes Glas lebt in einem Feld von 100 x 150 Einheiten. */
export type Shape = 'kolben' | 'rund' | 'becher' | 'rohr' | 'zylinder'
const BODY: Record<Shape, string> = {
  kolben: 'M38 8V54L9 130Q4 144 19 144H81Q96 144 91 130L62 54V8',
  rund: 'M39 8V52A47 47 0 1 0 61 52V8',
  becher: 'M14 8V130Q14 144 28 144H72Q86 144 86 130V8',
  rohr: 'M31 8V125A19 19 0 0 0 69 125V8',
  zylinder: 'M28 8V138Q28 144 34 144H66Q72 144 72 138V8',
}
const LIP: Record<Shape, [number, number]> = { kolben: [32, 68], rund: [33, 67], becher: [9, 91], rohr: [26, 74], zylinder: [23, 77] }
const cache = new Map<Shape, Path2D>()
const body = (s: Shape) => cache.get(s) ?? (cache.set(s, new Path2D(BODY[s])), cache.get(s)!)
export const TOP = 20, BOTTOM = 144
export const yOf = (level: number) => BOTTOM - level * (BOTTOM - TOP)

export interface Pour { color: string; share: number }
export interface Look { x: number; y: number; scale: number; ink: string; soft: string; phase: number; amp: number; bubbles: number; mark?: number | null; empty?: boolean; ticks?: boolean }

export function drawGlass(c: CanvasRenderingContext2D, shape: Shape, level: number, pours: Pour[], o: Look) {
  c.save()
  c.translate(o.x - 50 * o.scale, o.y)
  c.scale(o.scale, o.scale)
  const p = body(shape), wave = (x: number, f: number) => o.amp * (Math.sin(x * 0.085 + o.phase * f) + 0.5 * Math.sin(x * 0.19 - o.phase * 1.4 * f))
  if (!o.empty && level > 0.001) {
    c.save()
    c.clip(p)
    const y0 = yOf(level), total = pours.reduce((a, q) => a + q.share, 0) || 1
    const layer = (y: number, color: string, alpha: number, f: number) => {
      c.globalAlpha = alpha; c.fillStyle = color; c.beginPath(); c.moveTo(0, 152)
      for (let x = 0; x <= 100; x += 4) c.lineTo(x, y + wave(x, f))
      c.lineTo(100, 152); c.closePath(); c.fill()
    }
    layer(y0 - 2.2, pours[0].color, 0.35, -1)
    let y = y0
    for (const q of pours) { if (q.share <= 0) continue; layer(y, q.color, 1, 1); y += (q.share / total) * (BOTTOM - y0) }
    c.globalAlpha = 0.6; c.fillStyle = '#fff'
    for (let i = 0; i < o.bubbles; i++) {
      const r = ((i * 7919) % 97) / 97, t = (o.phase * (0.05 + r * 0.05) + r) % 1, by = BOTTOM - 4 - t * (BOTTOM - y0 - 6)
      if (by > y0 + 4) { c.beginPath(); c.arc(50 + (((i * 5023) % 89) / 89 - 0.5) * 46 + Math.sin(o.phase + i) * 1.5, by, 1.1 + r * 1.9, 0, 7); c.fill() }
    }
    c.restore()
  }
  if (o.ticks) {
    c.save(); c.clip(p); c.strokeStyle = o.ink; c.globalAlpha = 0.55; c.lineWidth = 1
    for (let i = 1; i < 10; i++) { const y = yOf(i / 10); c.beginPath(); c.moveTo(100, y); c.lineTo(i === 5 ? 58 : 64, y); c.stroke() }
    c.restore()
  }
  if (o.mark != null && !o.empty) {
    c.save(); c.clip(p); c.strokeStyle = o.ink; c.lineWidth = 1.6; c.setLineDash([4, 3]); c.beginPath(); c.moveTo(0, yOf(o.mark)); c.lineTo(100, yOf(o.mark)); c.stroke(); c.restore()
  }
  c.strokeStyle = o.empty ? o.soft : o.ink; c.lineWidth = 2.4; c.lineJoin = 'round'; c.lineCap = 'round'
  if (o.empty) c.setLineDash([3, 4.5])
  c.stroke(p)
  c.beginPath(); c.moveTo(LIP[shape][0], 8); c.lineTo(LIP[shape][1], 8); c.stroke()
  c.restore()
}

/** Feder: Füllstand läuft dem Ziel nach und schwappt dabei. */
export class Slosh {
  level: number; v = 0; amp = 0.9
  constructor(start: number) { this.level = start }
  step(target: number, calm: boolean) {
    if (calm) { this.level = target; this.v = 0; this.amp = 0; return }
    this.v = this.v * 0.8 + (target - this.level) * 0.07
    this.level += this.v
    this.amp = Math.min(6, Math.max(0.9, this.amp * 0.965 + Math.abs(this.v) * 16))
  }
}
