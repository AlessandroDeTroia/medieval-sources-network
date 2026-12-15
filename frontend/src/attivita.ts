// Attività in corso (REQ-UI-29): che cosa sta girando (importazioni, catalogo, controlli, arricchimenti, reti), da
// quanto e com'è finito. Lo stato del sistema resta visibile (Nielsen, Molich 1990, doi:10.1145/97243.97281) e chi
// avvia un lavoro lungo vede che procede (Myers 1985, doi:10.1145/317456.317459), senza finestre che si aprono da sole.
// Si controlla ogni pochi secondi mentre qualcosa gira o un pulsante aspetta un lavoro, altrimenti ogni mezzo minuto,
// e solo con la pagina in primo piano.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import { ref } from 'vue'
import { STATIC, get, post, type Attivita, type EsitoFermaTutto } from './api'

export const VELOCE_MS = 3_000
export const LENTO_MS = 30_000
export const attivita = ref<Attivita[]>([])
export const inCorso = ref(0)

type Esito = (a: Attivita) => void
const seguite = new Map<string, Esito>()
let timer: ReturnType<typeof setTimeout> | null = null
let attivo = false

export const vive = (a: Attivita) => (a.stato === 'in coda' || a.stato === 'in corso') && !a.senza_notizie
/** L'attività viva su un oggetto (es. «edizione:12»), se c'è: per tenere il pulsante in attesa. */
export const vivaPer = (oggetto: string) => attivita.value.find(a => a.oggetto === oggetto && vive(a))

function avvisa(a: Attivita) {
  const fn = seguite.get(a.task_id)
  if (fn && !vive(a)) { seguite.delete(a.task_id); fn(a) }
}

export async function aggiornaAttivita() {
  if (STATIC) return
  try {
    const r = await get<{ in_corso: number; attivita: Attivita[] }>('attivita/')
    attivita.value = r.attivita ?? []
    inCorso.value = r.in_corso ?? 0
    const viste = new Set(attivita.value.map(a => a.task_id))
    for (const a of attivita.value) avvisa(a)
    for (const tid of [...seguite.keys()].filter(t => !viste.has(t))) {    // fuori dall'elenco: si chiede da sola
      const una = (await get<{ attivita: Attivita[] }>('attivita/', { task: tid })).attivita?.[0]
      if (una) avvisa(una)
    }
  } catch { /* rete o permessi: si riprova al giro dopo */ }
}

function programma() {
  if (!attivo) return
  if (timer) clearTimeout(timer)
  timer = setTimeout(async () => {
    if (document.visibilityState !== 'hidden') await aggiornaAttivita()
    programma()
  }, inCorso.value > 0 || seguite.size > 0 ? VELOCE_MS : LENTO_MS)
}

export function avviaAttivita() {
  if (STATIC || attivo) return
  attivo = true
  void aggiornaAttivita().then(programma)
}

export function fermaAttivita() {
  attivo = false
  if (timer) clearTimeout(timer)
  timer = null
  attivita.value = []; inCorso.value = 0; seguite.clear()
}

/** Segue un lavoro appena messo in coda: ``quandoFinisce`` riceve l'attività finita o in errore. */
export function segui(taskId: string, quandoFinisce: Esito) {
  seguite.set(taskId, quandoFinisce)
  void aggiornaAttivita().then(programma)
}

/** «da 3 min», «12 s»: quanto dura o è durata un'attività. */
export function durata(a: Pick<Attivita, 'creata_il' | 'iniziata_il' | 'finita_il'>, adesso = Date.now()): string {
  const inizio = new Date(a.iniziata_il ?? a.creata_il).getTime()
  const fine = a.finita_il ? new Date(a.finita_il).getTime() : adesso
  const s = Math.max(0, Math.round((fine - inizio) / 1000))
  if (s < 60) return `${s} s`
  if (s < 3600) return `${Math.round(s / 60)} min`
  return `${Math.floor(s / 3600)} h ${Math.round((s % 3600) / 60)} min`
}

/** «circa 3 min», «meno di un minuto»: il tempo che resta, arrotondato perché è una stima (REQ-ARR-29). */
export function restano(secondi: number | null | undefined): string {
  if (secondi == null) return 'stima del tempo in corso'
  if (secondi < 60) return 'meno di un minuto'
  if (secondi < 3600) return `circa ${Math.round(secondi / 60)} min`
  const h = Math.floor(secondi / 3600), m = Math.round((secondi % 3600) / 600) * 10
  return `circa ${h} h${m ? ` ${m} min` : ''}`
}

/** Ferma un'attività di qualsiasi tipo (solo gli amministratori, REQ-UI-31) e aggiorna l'elenco. ``subito``
 *  termina anche un arricchimento senza aspettare che si fermi da sé. */
export async function interrompiAttivita(a: Pick<Attivita, 'id'>, subito = false): Promise<Attivita> {
  const r = await post<Attivita>(`attivita/${a.id}/interrompi/`, subito ? { subito } : {})
  await aggiornaAttivita()
  return r
}

/** «Ferma tutto»: svuota la coda e ferma tutto ciò che è in coda o in corso (REQ-UI-31). */
export async function fermaTutto(): Promise<EsitoFermaTutto> {
  const r = await post<EsitoFermaTutto>('attivita/ferma-tutto/', {})
  await aggiornaAttivita()
  return r
}
