// La prova che precede l'invio di un suggerimento (REQ-UI-67): trovare il numero di cui il server ha dato l'impronta
// SHA-256. Il perché è in backend/apps/feedback/antispam.py. L'impronta si calcola qui e non con crypto.subtle, che
// risponde una alla volta in modo asincrono (molto più lento su tanti testi brevi) e manca dove non c'è HTTPS.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
export interface Prova { sale: string; impronta: string; massimo: number; gettone: string }

/** Le costanti di SHA-256 (FIPS 180-4): parti frazionarie delle radici quadrate e cubiche dei primi 64 numeri primi. */
const PRIMI: number[] = []
for (let n = 2; PRIMI.length < 64; n++) if (PRIMI.every(p => n % p)) PRIMI.push(n)
const frazione = (x: number) => ((x - Math.floor(x)) * 2 ** 32) | 0
const H = Int32Array.from(PRIMI.slice(0, 8), p => frazione(Math.sqrt(p)))
const K = Int32Array.from(PRIMI, p => frazione(Math.cbrt(p)))
const W = new Int32Array(64)

/** SHA-256 di un testo ASCII di 55 caratteri al più, cioè di un blocco solo: otto interi di 32 bit. */
export function sha256Breve(testo: string): Int32Array {
  if (testo.length > 55) throw new Error('testo troppo lungo')
  W.fill(0)
  for (let i = 0; i < testo.length; i++) W[i >> 2] |= testo.charCodeAt(i) << (24 - (i % 4) * 8)
  W[testo.length >> 2] |= 0x80 << (24 - (testo.length % 4) * 8)
  W[15] = testo.length * 8
  for (let i = 16; i < 64; i++) {
    const a = W[i - 15], b = W[i - 2]
    const s0 = ((a >>> 7) | (a << 25)) ^ ((a >>> 18) | (a << 14)) ^ (a >>> 3)
    const s1 = ((b >>> 17) | (b << 15)) ^ ((b >>> 19) | (b << 13)) ^ (b >>> 10)
    W[i] = (W[i - 16] + s0 + W[i - 7] + s1) | 0
  }
  let [a, b, c, d, e, f, g, h] = H
  for (let i = 0; i < 64; i++) {
    const s1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7))
    const t1 = (h + s1 + ((e & f) ^ (~e & g)) + K[i] + W[i]) | 0
    const s0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10))
    const t2 = (s0 + ((a & b) ^ (a & c) ^ (b & c))) | 0
    h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0
  }
  return Int32Array.of(H[0] + a, H[1] + b, H[2] + c, H[3] + d, H[4] + e, H[5] + f, H[6] + g, H[7] + h)
}
export const esadecimale = (h: Int32Array) => Array.from(h, x => (x >>> 0).toString(16).padStart(8, '0')).join('')

/** Cerca il numero a pezzi brevi, così la pagina resta viva; null se non c'è. */
export async function risolvi(p: Prova): Promise<number | null> {
  const primo = parseInt(p.impronta.slice(0, 8), 16) | 0
  let pausa = performance.now() + 25
  for (let n = 0; n < p.massimo; n++) {
    const h = sha256Breve(`${p.sale}:${n}`)
    if (h[0] === primo && esadecimale(h) === p.impronta) return n
    if (n % 500 === 499 && performance.now() > pausa) {
      await new Promise(r => setTimeout(r))
      pausa = performance.now() + 25
    }
  }
  return null
}
