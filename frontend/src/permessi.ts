// Chi può fare che cosa (REQ-UI-23). Le regole sono quelle del server: lettura per tutti, segnalazioni e decisioni
// personali per chi ha un account, importazioni, decisioni sulle anomalie ed esiti agli amministratori; la versione
// dimostrativa è in sola lettura. Qui servono solo a dirlo prima del clic: il server resta l'unico a decidere.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import type { RouteLocationRaw } from 'vue-router'

export type Ruolo = 'demo' | 'ospite' | 'studioso' | 'amministratore'
export type Chi = 'tutti' | 'account' | 'amministratori'
export interface Permesso { testo: string; chi: Chi; dove?: { to: RouteLocationRaw; testo: string } }

export const NOMI_RUOLO: Record<Ruolo, string> = {
  demo: 'versione dimostrativa: sola lettura', ospite: 'senza accesso', studioso: 'con accesso', amministratore: 'amministratore',
}
const LIVELLO: Record<Ruolo, number> = { demo: 0, ospite: 0, studioso: 1, amministratore: 2 }
const SERVE: Record<Chi, number> = { tutti: 0, account: 1, amministratori: 2 }

export function ruoloDi(s: { autenticato: boolean; amministratore: boolean }, statico: boolean): Ruolo {
  if (statico) return 'demo'
  return s.amministratore ? 'amministratore' : s.autenticato ? 'studioso' : 'ospite'
}

/** Se il ruolo può fare l'azione e, se no, perché (con un invito ad accedere quando basta un account). */
export function chiPuo(chi: Chi, ruolo: Ruolo): { puoi: boolean; perche: string; accedi: boolean } {
  if (ruolo === 'demo') return chi === 'tutti'
    ? { puoi: true, perche: '', accedi: false }
    : { puoi: false, perche: `nel portale installato, ${chi === 'account' ? 'con un account' : 'solo agli amministratori'}`, accedi: false }
  if (LIVELLO[ruolo] >= SERVE[chi]) return { puoi: true, perche: '', accedi: false }
  return chi === 'account'
    ? { puoi: false, perche: 'serve un account', accedi: true }
    : { puoi: false, perche: 'solo un amministratore', accedi: ruolo === 'ospite' }
}

/** Il motivo breve per un pulsante bloccato, o undefined se l'azione si può fare. */
export function motivoBlocco(chi: Chi, ruolo: Ruolo): string | undefined {
  const r = chiPuo(chi, ruolo)
  if (r.puoi) return undefined
  if (ruolo === 'demo') return 'non nella versione dimostrativa'
  return r.perche
}

/** Chi può scaricare una rete da Esplora (REQ-ESP-01): per ora chi ha un account. Il server decide con
 *  `PuoEsportareReti` in backend/config/accesso.py: per aprire a tutti si cambiano insieme. */
export const ESPORTARE_RETI: Chi = 'account'

export const PERMESSI_FONTI: Permesso[] = [
  { testo: 'Vedere le edizioni importate, il loro esito e gli indicatori di qualità', chi: 'tutti' },
  { testo: 'Leggere il testo e aprire la revisione di ogni edizione', chi: 'tutti' },
  { testo: 'Segnalare che cosa fare delle anomalie di un\'edizione', chi: 'account', dove: { to: { name: 'revisione' }, testo: 'Revisione' } },
  { testo: 'Importare o aggiornare un\'edizione dai portali', chi: 'amministratori', dove: { to: '/amministrazione?scheda=edizioni', testo: 'Amministrazione → Edizioni' } },
  { testo: 'Fissare quale versione di una fonte usano reti ed Esplora', chi: 'amministratori', dove: { to: '/amministrazione?scheda=edizioni', testo: 'Amministrazione → Edizioni' } },
  { testo: 'Disattivare una fonte, che non conta più da nessuna parte e non si aggiorna, e riattivarla', chi: 'amministratori', dove: { to: '/amministrazione?scheda=edizioni', testo: 'Amministrazione → Edizioni' } },
  { testo: 'Raccogliere più fonti in un gruppo, cambiarlo o scioglierlo, e scegliere il nome di una fonte o riportarlo a quello del portale', chi: 'amministratori' },
]

export const PERMESSI_REVISIONE: Permesso[] = [
  { testo: 'Vedere le edizioni, le anomalie con le decisioni prese e le statistiche di ogni edizione', chi: 'tutti' },
  { testo: 'Segnalare che cosa fare di un\'anomalia, con una motivazione, e ritirare la propria segnalazione', chi: 'account' },
  { testo: 'Decidere un\'anomalia (va bene, escludi, unire), anche partendo da una segnalazione', chi: 'amministratori' },
  { testo: 'Scegliere molte anomalie (righe, intervalli, gruppi per regola, tutte quelle dei filtri) e segnalare per tutte', chi: 'account' },
  { testo: 'Decidere su molte anomalie insieme, dopo l\'anteprima di che cosa cambierà', chi: 'amministratori' },
  { testo: 'Ammettere o rifiutare una o più versioni nuove trattenute, e decidere l\'esito delle edizioni', chi: 'amministratori' },
  { testo: 'Ricontrollare un\'edizione ed eseguire i controlli', chi: 'amministratori' },
]

export const PERMESSI_SCHEDA: Permesso[] = [
  { testo: 'Leggere la scheda, le menzioni con il loro passo, le relazioni e i dati degli archivi esterni', chi: 'tutti' },
  { testo: 'Unire la scheda a un\'altra, separarla o escluderla dalle reti nella propria vista, e proporlo per tutti', chi: 'account' },
  { testo: 'Accettare una proposta e cambiare la base comune', chi: 'amministratori', dove: { to: '/amministrazione?scheda=proposte', testo: 'Amministrazione → Proposte' } },
  { testo: 'Annullare o rovesciare un\'unione della base comune, con il motivo', chi: 'amministratori' },
]
