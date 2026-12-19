// Proposte da decidere (REQ-UI-32): il numero sulla voce Amministrazione e sulla scheda Proposte, come il contatore
// delle notifiche. Si aggiorna ogni minuto con la pagina in primo piano e dopo ogni decisione; solo per gli
// amministratori, che le decidono. Nessun avviso che si apre da solo.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import { ref } from 'vue'
import { STATIC, get, type DaDecidere } from './api'

export const INTERVALLO_MS = 60_000
const ZERO: DaDecidere = { schede: 0, citazioni: 0, date: 0, totale: 0 }
export const daDecidere = ref<DaDecidere>({ ...ZERO })

let timer: ReturnType<typeof setInterval> | null = null

export async function aggiornaDaDecidere() {
  if (STATIC || !timer) return
  try { daDecidere.value = await get<DaDecidere>('proposte/da-decidere/') } catch { /* rete o permessi: si riprova */ }
}

export function avviaDaDecidere() {
  if (STATIC || timer) return
  timer = setInterval(() => { if (document.visibilityState !== 'hidden') void aggiornaDaDecidere() }, INTERVALLO_MS)
  void aggiornaDaDecidere()
}

export function fermaDaDecidere() {
  if (timer) clearInterval(timer)
  timer = null
  daDecidere.value = { ...ZERO }
}

/** «99+» oltre 99, come la campanella. */
export const cifra = (n: number) => (n > 99 ? '99+' : String(n))

/** Il nome accessibile del contatore, con il dettaglio per tipo. */
export function descrivi(d: DaDecidere): string {
  if (!d.totale) return 'nessuna proposta da decidere'
  const parti = [[d.schede, 'sulle schede'], [d.citazioni, 'sulle citazioni'], [d.date, 'di date nel testo']]
    .filter(([n]) => n).map(([n, t]) => `${n} ${t}`)
  return `${d.totale} ${d.totale === 1 ? 'proposta' : 'proposte'} da decidere: ${parti.join(', ')}`
}
