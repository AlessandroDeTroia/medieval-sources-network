// Etichette italiane per i valori codificati che l'API restituisce.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
export const TIPO_ENTITA: Record<string, string> = { person: 'persona', place: 'luogo', group: 'gruppo' }
export const TIPI_ENTITA: Record<string, string> = { person: 'persone', place: 'luoghi', group: 'gruppi' }
export const SCHEMA_ID: Record<string, string> = {
  source: 'nella fonte', wikidata: 'Wikidata', geonames: 'GeoNames', viaf: 'VIAF', gnd: 'GND', pleiades: 'Pleiades',
}
/** Da dove viene una menzione e quanto è certa, nelle categorie del portale (REQ-CON-03). */
export const PROVENIENZA: Record<string, string> = {
  'prov-edition': 'testo della fonte', 'prov-editorial': 'intervento del curatore', 'prov-tradition': 'tradizione',
  'prov-normalization': 'normalizzazione', 'prov-inference': 'inferenza', 'prov-interpretation': 'interpretazione dello studioso',
  'prov-external': 'fonte esterna',
}
export const CERTEZZA: Record<string, string> = { high: 'alta', medium: 'media', low: 'bassa' }
const ATTRIBUTO: Record<string, string> = {
  escluso_dalle_reti: 'esclusa dalle reti', motivo_esclusione: 'motivo dell\'esclusione', ruolo: 'ruolo',
  ruoli: 'ruoli', titolo: 'titolo', note: 'note',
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
    v === true ? 'sì' : v === false ? 'no' : Array.isArray(v) ? v.join(', ') : typeof v === 'object' && v !== null ? JSON.stringify(v) : String(v),
  ])
}

/** Archivi esterni da cui vengono date, cariche e parentele delle schede (REQ-ARR-20, REQ-ARR-34). */
export const NOMI_ARCHIVIO: Record<string, string> = { wikidata: 'Wikidata', 'norman-sicily': 'Norman Sicily Project', geonames: 'GeoNames' }
/** La pagina dell'elemento nel suo archivio. */
export const urlArchivio = (archivio: string, elemento: string): string =>
  archivio === 'geonames' ? `https://www.geonames.org/${elemento}`
    : archivio === 'norman-sicily' ? `https://www.normansicily.org/people/${elemento}` : `https://www.wikidata.org/wiki/${elemento}`
