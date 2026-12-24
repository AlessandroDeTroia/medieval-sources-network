// Lo spazio delle sezioni di Esplora (REQ-UI-60): le misure scelte trascinando i bordi e i pannelli aperti o chiusi si
// ricordano nella memoria del browser (`msn-esplora`), solo dopo un gesto di chi guarda, e non vanno al server.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later
import { ref } from 'vue'

const CHIAVE = 'msn-esplora'
export interface Spazi {
  /** larghezza in pixel delle colonne ai lati */
  filtri?: number; lettura?: number
  /** parte della rete, da 0 a 1, accanto alla mappa; `reteSopra` quando la mappa le sta sotto (telefono in verticale) */
  rete?: number; reteSopra?: number
  /** altezza in pixel delle colonne della linea del tempo */
  tempo?: number
  filtriAperti?: boolean; letturaAperta?: boolean; tempoAperto?: boolean
}
/** Tra quali misure si può scegliere; oltre il minimo un pannello laterale o la linea del tempo si chiude. */
export const LIMITI = { filtri: [150, 480], lettura: [180, 560], rete: [0.2, 0.8], reteSopra: [0.25, 0.75], tempo: [34, 240] } as const
type Misura = keyof typeof LIMITI
export const entro = (quale: Misura, v: number) => Math.min(LIMITI[quale][1], Math.max(LIMITI[quale][0], v))

/** Ciò che si trova nel browser può essere vecchio o guasto: si tiene solo quello che ha senso. */
export function leggiSpazi(): Spazi {
  const out: Spazi = {}
  try {
    const v = JSON.parse(localStorage.getItem(CHIAVE) ?? '{}') as Record<string, unknown> | null
    for (const k of Object.keys(LIMITI) as Misura[]) if (typeof v?.[k] === 'number' && Number.isFinite(v[k])) out[k] = entro(k, v[k])
    for (const k of ['filtriAperti', 'letturaAperta', 'tempoAperto'] as const) if (typeof v?.[k] === 'boolean') out[k] = v[k]
  } catch { /* si parte dalle misure iniziali */ }
  return out
}
export function ricordaSpazi(s: Spazi) {
  try { localStorage.setItem(CHIAVE, JSON.stringify(s)) } catch { /* vale per questa visita */ }
}

export const TEMPO_INIZIALE = 50
/** Letta dalla sola linea del tempo: trascinandone il bordo non si ridisegna il resto della vista. */
export const altezzaTempo = ref(TEMPO_INIZIALE)
