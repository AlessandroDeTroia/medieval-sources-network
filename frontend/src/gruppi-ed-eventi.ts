// Vocabolario di appartenenze ed eventi (REQ-MOD-04), chiesto una volta sola, e le parole per dirne il periodo.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { get, type PeriodoAttestato, type VocabolarioGruppi } from './api'
import { leggiData } from './date-corrette'
import { tr } from './lingua'
import { intervallo } from './tre-date'

export const VUOTO: VocabolarioGruppi = { ruoli: [], indizi: [], sostegni: [], eventi: [], ruoli_evento: [] }
let chiesto: Promise<VocabolarioGruppi> | null = null
export function vocabolarioGruppi(): Promise<VocabolarioGruppi> {
  chiesto ??= get<VocabolarioGruppi>('appartenenze/vocabolario/').catch(e => { chiesto = null; throw e })
  return chiesto
}
export function dimenticaVocabolario() { chiesto = null }

/** Il periodo scritto da uno studioso, o quello dei passi: il secondo dice quando è attestata, non quanto durò. */
export function periodo(p: PeriodoAttestato): string {
  const anni = intervallo(p.da, p.a)
  if (!anni) return tr('periodo non noto')
  return p.origine === 'studioso' ? anni : tr('attestata nei passi: {0}', { 0: anni })
}
/** Gli estremi di un periodo, ciascuno facoltativo; null se una data non si legge. */
export function estremi(da: string, a: string): { da: string; a: string } | null {
  const x = da.trim() ? leggiData(da) : { dal: '' }, y = a.trim() ? leggiData(a) : { al: '' }
  return x && y ? { da: x.dal, a: y.al } : null
}
export const DATA_NON_VALIDA = 'Data non valida: si scrive 1258, 8/1258 o 10/8/1258.'
