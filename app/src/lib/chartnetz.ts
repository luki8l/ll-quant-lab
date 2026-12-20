/** Das Bildnetz aus Studie 18 im Browser: Bild malen wie in lab/chartbild.py, dann zwei Filterschichten und eine Summe. */
export const HOEHE = 32, BREITE = 15
interface Gepackt { skala: number; form: number[]; daten: string }
export interface Gewichte { mitte: number; streuung: number; filter: { gewicht: Gepackt; versatz: number[] }[]; ende: { gewicht: Gepackt; versatz: number } }
export interface Tag { o: number; h: number; l: number; c: number; m: number; v: number }

/** Python rundet halbe Werte zur geraden Zahl. Hier genauso, sonst weichen einzelne Punkte ab. */
const rund = (x: number) => { const a = Math.floor(x), r = x - a; return r < 0.5 ? a : r > 0.5 ? a + 1 : a % 2 ? a + 1 : a }

export function malen(t: Tag[]): Uint8Array {
  const b = new Uint8Array(HOEHE * BREITE), lo = Math.min(...t.map((x) => x.l)), hi = Math.max(...t.map((x) => x.h)), viel = Math.max(...t.map((x) => x.v), 1e-12)
  const s = (x: number) => ((x - lo) / (hi - lo)) * 24, punkt = (z: number, k: number) => { if (z >= 0 && z <= 24) b[(24 - z) * BREITE + k] = 1 }
  t.forEach((x, i) => {
    for (let z = rund(s(x.l)); z <= rund(s(x.h)); z++) punkt(z, 3 * i + 1)
    punkt(rund(s(x.o)), 3 * i); punkt(rund(s(x.c)), 3 * i + 2); punkt(rund(s(x.m)), 3 * i + 1)
    if (i < t.length - 1) { const d = s(t[i + 1].m) - s(x.m); punkt(rund(s(x.m) + d / 3), 3 * i + 2); punkt(rund(s(x.m) + (2 * d) / 3), 3 * i + 3) }
    for (let z = 0; z < rund((x.v / viel) * 6); z++) b[(31 - z) * BREITE + 3 * i + 1] = 1
  })
  return b
}

export const ausBits = (zeilen: number[]) => Uint8Array.from(zeilen.flatMap((z) => Array.from({ length: BREITE }, (_, k) => (z >> (BREITE - 1 - k)) & 1)))

const auspacken = (g: Gepackt) => { const s = atob(g.daten), a = new Float32Array(s.length); for (let i = 0; i < s.length; i++) a[i] = ((s.charCodeAt(i) << 24) >> 24) * g.skala; return a }

/** Liefert eine Funktion Bild -> Chance, dass der Kurs steigt. */
export function netz(g: Gewichte) {
  const f = g.filter.map((x) => ({ w: auspacken(x.gewicht), b: x.versatz, aus: x.gewicht.form[0], ein: x.gewicht.form[1] })), ende = auspacken(g.ende.gewicht)
  return (bild: ArrayLike<number>) => {
    let x = Float32Array.from(bild, (p) => (p - g.mitte) / g.streuung), H = HOEHE
    for (const { w, b, aus, ein } of f) {
      const y = new Float32Array(aus * H * BREITE)
      for (let a = 0; a < aus; a++) {
        const ziel = a * H * BREITE
        for (let e = 0; e < ein; e++) for (let i = 0; i < 5; i++) for (let k = 0; k < 3; k++) {
          const q = w[((a * ein + e) * 5 + i) * 3 + k]
          if (!q) continue
          for (let r = Math.max(0, 2 - i); r < Math.min(H, H + 2 - i); r++) {
            const von = (e * H + r + i - 2) * BREITE + k - 1, nach = ziel + r * BREITE
            for (let c = k ? 0 : 1; c < (k === 2 ? BREITE - 1 : BREITE); c++) y[nach + c] += q * x[von + c]
          }
        }
      }
      const z = new Float32Array((aus * H * BREITE) / 2)
      for (let a = 0; a < aus; a++) for (let r = 0; r < H / 2; r++) for (let c = 0; c < BREITE; c++) {
        const o = (a * H + 2 * r) * BREITE + c, u = Math.max(y[o], y[o + BREITE]) + b[a]
        z[(a * (H / 2) + r) * BREITE + c] = u > 0 ? u : 0.01 * u
      }
      x = z; H /= 2
    }
    let s = g.ende.versatz
    for (let i = 0; i < x.length; i++) s += x[i] * ende[i]
    return 1 / (1 + Math.exp(-s))
  }
}
