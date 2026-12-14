// Notifiche (REQ-UI-18): numero delle non lette per la campanella, aggiornato ogni minuto e solo con la pagina
// in primo piano; elenco caricato quando si apre il pannello. Nessun avviso che si apre da solo
// (Mark et al. 2008, doi:10.1145/1357054.1357072; Iqbal e Horvitz 2010, doi:10.1145/1718918.1718926).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import { ref } from 'vue'
import { STATIC, get, post, type ElencoNotifiche, type Notifica, type PreferenzeNotifiche } from './api'

export const INTERVALLO_MS = 60_000
export const nonLette = ref(0)
export const elenco = ref<Notifica[]>([])

let timer: ReturnType<typeof setInterval> | null = null

export async function aggiornaConteggio() {
  if (STATIC) return
  try { nonLette.value = (await get<{ non_lette: number }>('notifiche/conteggio/')).non_lette } catch { /* rete: si riprova */ }
}

export function avviaControllo() {
  if (STATIC || timer) return
  void aggiornaConteggio()
  timer = setInterval(() => { if (document.visibilityState !== 'hidden') void aggiornaConteggio() }, INTERVALLO_MS)
}

export function fermaControllo() {
  if (timer) clearInterval(timer)
  timer = null
  nonLette.value = 0
  elenco.value = []
}

export async function caricaElenco() {
  const r = await get<ElencoNotifiche>('notifiche/')
  elenco.value = r.notifiche ?? []
  nonLette.value = r.non_lette ?? 0
}

export async function segnaLette(ids?: number[]) {
  const r = await post<{ non_lette: number }>('notifiche/segna-lette/', ids ? { ids } : {})
  nonLette.value = r.non_lette
  for (const n of elenco.value) if (!ids || ids.includes(n.id)) n.letta = true
}

export const caricaPreferenze = () => get<PreferenzeNotifiche>('notifiche/preferenze/')
export const salvaPreferenze = (spenti: string[]) => post<PreferenzeNotifiche>('notifiche/preferenze/', { spenti })

const FORMATO = new Intl.RelativeTimeFormat('it', { numeric: 'auto' })
/** «3 minuti fa», «ieri», «il 12 dic» */
export function quando(iso: string, adesso = Date.now()): string {
  const s = Math.round((new Date(iso).getTime() - adesso) / 1000)
  if (s > -60) return 'adesso'
  if (s > -3600) return FORMATO.format(Math.round(s / 60), 'minute')
  if (s > -86400) return FORMATO.format(Math.round(s / 3600), 'hour')
  if (s > -7 * 86400) return FORMATO.format(Math.round(s / 86400), 'day')
  return `il ${new Date(iso).toLocaleDateString('it-IT', { day: 'numeric', month: 'short' })}`
}
