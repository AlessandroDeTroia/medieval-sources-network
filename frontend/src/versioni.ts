// Versioni di una fonte: frasi brevi per dire che cosa cambia rispetto alla precedente, nel testo (REQ-VAL-16)
// e nella rete (REQ-AGG-07), e quale versione è in uso (REQ-AGG-08).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import type { ReteCambiata, RiassuntoConfronto, StatoVersioni } from './api'

const n = (x: number | undefined) => x ?? 0
const plur = (k: number, uno: string, molti: string) => `${k.toLocaleString('it-IT')} ${k === 1 ? uno : molti}`

/** I cambiamenti rispetto alla versione precedente, dal più grave; vuoto per la prima versione. */
export function cambiamenti(r: RiassuntoConfronto | null | undefined): string[] {
  if (!r) return []
  if (r.errore) return [`confronto non riuscito: ${r.errore}`]
  const out: string[] = []
  if (n(r.documenti_rimossi)) out.push(`${plur(n(r.documenti_rimossi), 'documento rimosso', 'documenti rimossi')}`)
  if (n(r.segmenti_rimossi)) out.push(`${plur(n(r.segmenti_rimossi), 'segmento rimosso', 'segmenti rimossi')}`)
  if (n(r.segmenti_cambiati)) out.push(`testo cambiato in ${plur(n(r.segmenti_cambiati), 'segmento', 'segmenti')}`)
  if (n(r.menzioni_rimosse)) out.push(`${plur(n(r.menzioni_rimosse), 'menzione rimossa', 'menzioni rimosse')}`)
  if (n(r.cambio_tipo)) out.push(`${plur(n(r.cambio_tipo), 'menzione cambia', 'menzioni cambiano')} tipo`)
  if (n(r.cambio_voce)) out.push(`${plur(n(r.cambio_voce), 'menzione passa', 'menzioni passano')} a un'altra voce`)
  if (n(r.identificativi_persi)) out.push(`${plur(n(r.identificativi_persi), 'voce perde', 'voci perdono')} identificativi esterni`)
  if (n(r.indicatori_peggiorati)) out.push(`${plur(n(r.indicatori_peggiorati), 'indicatore peggiora', 'indicatori peggiorano')}`)
  if (n(r.documenti_aggiunti)) out.push(`${plur(n(r.documenti_aggiunti), 'documento nuovo', 'documenti nuovi')}`)
  if (n(r.segmenti_aggiunti)) out.push(`${plur(n(r.segmenti_aggiunti), 'segmento nuovo', 'segmenti nuovi')}`)
  if (n(r.menzioni_aggiunte)) out.push(`${plur(n(r.menzioni_aggiunte), 'menzione nuova', 'menzioni nuove')}`)
  if (!out.length) out.push('nessun cambiamento nel testo né nelle menzioni')
  else if (r.stesso_testo) out.unshift('stesso testo')
  return out
}

/** La versione più recente quando quella in uso è stata fissata a una precedente. */
export function piuRecente(s: StatoVersioni) {
  return s.fissata ? s.versioni.find(v => v.id === s.ultima) ?? null : null
}

type Legami = Pick<ReteCambiata, 'legami_nuovi' | 'legami_persi' | 'legami_cambiati'>
/** «3 legami nuovi, 1 legame in meno»: i legami toccati, della rete intera o di una persona. */
export function cambiLegami(c: Legami): string[] {
  return [
    ...(c.legami_nuovi ? [plur(c.legami_nuovi, 'legame nuovo', 'legami nuovi')] : []),
    ...(c.legami_persi ? [plur(c.legami_persi, 'legame in meno', 'legami in meno')] : []),
    ...(c.legami_cambiati ? [plur(c.legami_cambiati, 'legame con un altro peso', 'legami con un altro peso')] : []),
  ]
}
/** Che cosa cambia nella rete della fonte; vuoto se è la stessa. */
export function cambiRete(c: ReteCambiata): string[] {
  return [
    ...(c.persone_nuove ? [plur(c.persone_nuove, 'persona nuova', 'persone nuove')] : []),
    ...(c.persone_perse ? [plur(c.persone_perse, 'persona in meno', 'persone in meno')] : []),
    ...cambiLegami(c),
  ]
}
