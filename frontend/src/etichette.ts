// Etichette italiane per i valori codificati che l'API restituisce.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { LOCALE, tr } from './lingua'
import type { DatoEsterno, ExternalId, TempoEsterno } from './api'
export const TIPO_ENTITA: Record<string, string> = { person: tr('persona'), place: tr('luogo'), group: tr('gruppo') }
export const TIPI_ENTITA: Record<string, string> = { person: tr('persone'), place: tr('luoghi'), group: tr('gruppi') }
export const SCHEMA_ID: Record<string, string> = {
  source: tr('nella fonte'), wikidata: 'Wikidata', geonames: 'GeoNames', viaf: 'VIAF', gnd: 'GND', pleiades: 'Pleiades',
  'norman-sicily': 'Norman Sicily Project',
}
/** Da dove viene una menzione e quanto è certa, nelle categorie del portale (REQ-CON-03). */
export const PROVENIENZA: Record<string, string> = {
  'prov-edition': tr('testo della fonte'), 'prov-editorial': tr('intervento del curatore'), 'prov-tradition': tr('tradizione'),
  'prov-normalization': tr('normalizzazione'), 'prov-inference': tr('inferenza'), 'prov-interpretation': tr('interpretazione dello studioso'),
  'prov-external': tr('fonte esterna'),
}
export const CERTEZZA: Record<string, string> = { high: tr('alta'), medium: tr('media'), low: tr('bassa') }
const ATTRIBUTO: Record<string, string> = {
  escluso_dalle_reti: tr('esclusa dalle reti'), motivo_esclusione: tr('motivo dell\'esclusione'), ruolo: tr('ruolo'),
  ruoli: tr('ruoli'), titolo: tr('titolo'), note: tr('note'), categoria: tr('categoria'),
}

/** Nome leggibile di un identificatore esterno: il QID per Wikidata, l'ultima parte dell'indirizzo per gli altri. */
export function valoreId(scheme: string, value: string): string {
  if (scheme === 'source') return value.split('#').pop() ?? value
  if (value.startsWith('http')) return value.replace(/\/$/, '').split('/').pop() ?? value
  return value
}

/** Attributi come coppie etichetta–valore leggibili. */
export function attributi(attrs: Record<string, unknown> | null | undefined): [string, string][] {
  return Object.entries(attrs ?? {}).map(([k, v]) => [
    ATTRIBUTO[k] ?? k.replace(/_/g, ' '),
    v === true ? tr('sì') : v === false ? 'no' : Array.isArray(v) ? v.join(', ') : typeof v === 'object' && v !== null ? JSON.stringify(v) : String(v),
  ])
}

/** Archivi esterni da cui vengono date, cariche e parentele delle schede (REQ-ARR-20, REQ-ARR-34). */
export const NOMI_ARCHIVIO: Record<string, string> = { wikidata: 'Wikidata', 'norman-sicily': 'Norman Sicily Project', geonames: 'GeoNames' }
/** Sigle degli archivi, per gli spazi stretti (REQ-UI-47); l'ordine è quello in cui si mostrano. */
export const SIGLA_ID: Record<string, string> = { wikidata: 'WD', 'norman-sicily': 'NS', geonames: 'GN', pleiades: 'PL', viaf: 'VIAF', gnd: 'GND' }
/** La pagina dell'elemento nel suo archivio. */
export const urlArchivio = (archivio: string, elemento: string): string =>
  archivio === 'geonames' ? `https://www.geonames.org/${elemento}`
    : archivio === 'norman-sicily' ? `https://www.normansicily.org/people/${elemento}` : `https://www.wikidata.org/wiki/${elemento}`

const PAGINA_ID: Record<string, (codice: string) => string> = {
  wikidata: c => urlArchivio('wikidata', c), geonames: c => urlArchivio('geonames', c), 'norman-sicily': c => urlArchivio('norman-sicily', c),
  viaf: c => `https://viaf.org/viaf/${c}`, gnd: c => `https://d-nb.info/gnd/${c}`, pleiades: c => `https://pleiades.stoa.org/places/${c}`,
}
/** La pagina di un codice VIAF, GND… nel suo archivio; vuota se l'archivio non è noto. */
export const urlIdentificativo = (archivio: string, codice: string): string => PAGINA_ID[archivio]?.(codice) ?? ''

/** Un intervallo letto da un archivio esterno, con precisione e calendario. */
function tempoEsterno(t: TempoEsterno): string {
  if (!t.calendario) return t.testo                 // Norman Sicily Project: la data come la scrive il progetto
  const anni = t.da === t.a ? String(t.da) : `${t.da}–${t.a}`
  const quando = t.data ? new Date(t.data).toLocaleDateString(LOCALE, { day: 'numeric', month: 'long', year: 'numeric' }) : anni
  return `${quando} (${tr(t.precisione)}${t.calendario === 'giuliano' ? tr(', calendario giuliano') : ''})`
}
/** Quando vale un dato esterno: un momento, oppure «inizio → fine» con «?» dove l'archivio tace. */
export function periodoEsterno(t: DatoEsterno['tempo']): string {
  if (t.tempo) return tempoEsterno(t.tempo)
  if (!t.inizio && !t.fine) return ''
  return `${t.inizio ? tempoEsterno(t.inizio) : '?'} → ${t.fine ? tempoEsterno(t.fine) : '?'}`
}
export interface Identificativo { archivio: string; nome: string; sigla: string; codice: string; url: string; cert: string; ignorato: boolean }
/** Gli identificativi di una scheda negli archivi esterni, senza le chiavi della fonte, pronti da mostrare. */
export function identificativi(ids: ExternalId[] | null | undefined): Identificativo[] {
  const ordine = Object.keys(SIGLA_ID)
  const posto = (a: string) => (ordine.includes(a) ? ordine.indexOf(a) : ordine.length)
  return (ids ?? []).filter(x => x.scheme !== 'source').map(x => {
    const archivio = x.scheme.toLowerCase(), codice = valoreId(archivio, x.value)
    return { archivio, codice, nome: SCHEMA_ID[archivio] ?? x.scheme, sigla: SIGLA_ID[archivio] ?? x.scheme.slice(0, 4).toUpperCase(),
      url: /^https?:\/\//.test(x.value) ? x.value : PAGINA_ID[archivio]?.(codice) ?? '', cert: x.cert, ignorato: x.ignored }
  }).sort((a, b) => posto(a.archivio) - posto(b.archivio))
}
