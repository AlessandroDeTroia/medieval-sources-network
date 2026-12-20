// Proposte da decidere (REQ-UI-32): il numero sulla voce Amministrazione e sulla scheda Proposte, come il contatore
// delle notifiche. Si aggiorna ogni minuto con la pagina in primo piano e dopo ogni decisione; solo per gli
// amministratori, che le decidono. Nessun avviso che si apre da solo.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import { ref } from 'vue'
import { STATIC, TIPI_DECISIONE, get, type DaDecidere, type EsitoVoce, type TipoVoce, type VoceCoda } from './api'

export const INTERVALLO_MS = 60_000
const ZERO: DaDecidere = { schede: 0, citazioni: 0, date: 0, wikidata: 0, relazioni: 0, totale: 0 }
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
  const parti = [[d.schede, 'sulle schede'], [d.citazioni, 'sulle citazioni'], [d.date, 'di date nel testo'],
    [d.wikidata ?? 0, 'da Wikidata'], [d.relazioni ?? 0, 'di relazioni da rivedere']]
    .filter(([n]) => n).map(([n, t]) => `${n} ${t}`)
  return `${d.totale} ${d.totale === 1 ? 'proposta' : 'proposte'} da decidere: ${parti.join(', ')}`
}

// ------------------------------------------------------------------ coda unica (REQ-UI-36)
/** I tipi della coda, nell'ordine in cui il server li mette: prima quelli che vengono da una persona. */
export const TIPI_VOCE: { tipo: TipoVoce; nome: string; uno: string }[] = [
  { tipo: 'scheda', nome: 'Schede', uno: 'scheda' },
  { tipo: 'citazione', nome: 'Citazioni', uno: 'citazione' },
  { tipo: 'data', nome: 'Date', uno: 'data nel testo' },
  { tipo: 'wikidata', nome: 'Wikidata', uno: 'dato da Wikidata' },
  { tipo: 'relazione', nome: 'Relazioni', uno: 'relazione' },
]
export const NOME_TIPO = Object.fromEntries(TIPI_VOCE.map(t => [t.tipo, t.uno])) as Record<TipoVoce, string>

const anno = (s: string) => s.slice(0, 4)
/** Una riga che dice di che cosa si tratta, uguale nell'elenco e nel titolo del dettaglio. */
export function titoloVoce(v: VoceCoda): string {
  switch (v.tipo) {
    case 'scheda': {
      const d = v.dettaglio
      return `${d.entita_scheda.label} ${TIPI_DECISIONE[d.tipo]}${d.bersaglio_scheda ? ` ${d.bersaglio_scheda.label}` : ''}`
    }
    case 'citazione': {
      const d = v.dettaglio
      return `«${d.testo}» → ${d.entita_scheda?.label ?? `${d.nuova_label} (scheda nuova)`}`
    }
    case 'data': {
      const d = v.dettaglio
      const [a, b] = [anno(d.not_before), anno(d.not_after)]
      return `«${d.testo}» → ${a === b ? a : `${a}–${b}`}`
    }
    case 'wikidata': {
      const d = v.dettaglio
      return `${d.entita_scheda.label}: ${d.rapporto || d.tipo} ${d.oggetto_scheda?.label ?? d.etichetta}`
    }
    case 'relazione': {
      const d = v.dettaglio
      return `${d.soggetto.label} ${d.tipo_etichetta} ${d.oggetto.label}`
    }
  }
}

/** Serve la motivazione? Date e dati da Wikidata sempre; gli altri per rifiutare e correggere. */
export const motivazioneNecessaria = (tipo: TipoVoce, esito: EsitoVoce) =>
  tipo === 'data' || tipo === 'wikidata' || esito !== 'accetta'

/** Che cosa cambia, detto prima di decidere (REQ-VAL-G9): per tipo e per esito. */
export const EFFETTI: Record<TipoVoce, Partial<Record<EsitoVoce, string>>> = {
  scheda: { accetta: 'la decisione entra nella base comune per tutti e la scheda ne conserva la storia',
    rifiuta: 'la base comune non cambia; chi ha proposto legge la motivazione' },
  citazione: { accetta: 'la marcatura del passo cambia e diventa interpretazione dello studioso',
    rifiuta: 'la marcatura resta com\'è; chi ha proposto legge la motivazione' },
  data: { accetta: 'la data diventa la data propria del passo, in Esplora e nei profili', rifiuta: 'il passo resta senza questa data' },
  wikidata: { accetta: 'il dato entra nella base, con la provenienza da Wikidata dichiarata', rifiuta: 'il dato resta fuori dalla base' },
  relazione: { accetta: 'la relazione è convalidata ed entra nelle reti a più livelli',
    rifiuta: 'la relazione esce dalle reti, dalle schede e da Esplora', correggi: 'la relazione prende il tipo scelto ed entra nelle reti' },
}
