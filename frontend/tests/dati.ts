// Dati di prova per i test dell'interfaccia (sintetici, sul modello della Pseudo-Iamsilla).
import type { Anomaly, Corpus, Entity, NetworkRun, Page, Project, Source, SourceVersion, TextDocument } from '../src/api'

export const page = <T>(results: T[], next: string | null = null): Page<T> =>
  ({ count: results.length, next, previous: null, results })

export const corpora: Corpus[] = [{ id: 1, slug: 'mezzogiorno', name: 'Mezzogiorno', area: '', description: '' }]
export const fonti: Source[] = [
  { id: 1, slug: 'iamsilla', title: 'Pseudo-Iamsilla, Historia', portal: 'Textor', portal_url: '', connector: 'textor',
    kind: 'narrativa', editor: '', licence: '', corpora: [1] },
  { id: 2, slug: 'vuota', title: 'Fonte non importata', portal: 'MM', portal_url: '', connector: 'mm',
    kind: 'documentaria', editor: '', licence: '', corpora: [1] },
]
export const versioni: SourceVersion[] = [{
  id: 7, source: 1, label: '1.0.94', doi: '', sha256: 'a'.repeat(64), retrieved_at: '', meta: {}, diagnosis: {},
  indicators: {}, outcome: 'accettato con riserva', outcome_reason: 'Da rivedere',
  evaluation: { esito: 'accettato con riserva', pubblicabile: false, indicatori: [
    { code: 'persone_identificate', label: 'Persone identificate', valore: 0.504, livello: 'attenzione', solo_pubblicazione: false },
    { code: 'ritardo_giorni', label: 'Ritardo', valore: 0, livello: 'ok', solo_pubblicazione: false },
    { code: 'decisioni_riviste', label: 'Decisioni riviste', valore: null, livello: 'non misurato', solo_pubblicazione: true },
  ] },
}]
export const manfredi: Entity = {
  id: 11, kind: 'person', label: 'Manfredi di Svevia', attrs: { categoria: 'sovrano' }, latitude: null, longitude: null,
  provisional: true, merged_into: null, external_ids: [
    { scheme: 'source', value: 'iamsilla#persona-1', cert: 'high', ignored: false },
    { scheme: 'wikidata', value: 'https://www.wikidata.org/wiki/Q1', cert: 'high', ignored: false },
  ],
}
export const rinaldo: Entity = { ...manfredi, id: 12, label: 'Rinaldo di Ostia', merged_into: 13, provisional: false,
  attrs: { escluso_dalle_reti: true }, external_ids: [{ scheme: 'wikidata', value: 'Q9', cert: 'high', ignored: true }] }
export const lucera: Entity = { ...manfredi, id: 21, kind: 'place', label: 'Lucera', latitude: 41.5, longitude: 15.3,
  external_ids: [] }
export const testo: { documents: TextDocument[]; totale_documenti: number } = {
  totale_documenti: 2,
  documents: [{ id: 1, xml_id: 'book 1', title: 'Historia – book 1', segments: [{
    id: 1, index: 0, paragraph: 1, text: 'Manfredus princeps venit Luceriam.',
    mentions: [
      { start: 0, end: 9, surface: 'Manfredus', entity: 11, kind: 'person', label: 'Manfredi di Svevia', provenance: 'prov-editorial', cert: 'high' },
      { start: 0, end: 4, surface: 'Manf', entity: 99, kind: 'person', label: 'annidata', provenance: 'prov-editorial', cert: 'high' },
      { start: 10, end: 18, surface: 'princeps', entity: 11, kind: 'person', label: 'Manfredi di Svevia', provenance: 'prov-inference', cert: 'medium' },
      { start: 25, end: 33, surface: 'Luceriam', entity: 21, kind: 'place', label: 'Lucera', provenance: 'prov-editorial', cert: 'high' },
    ],
  }] }],
}
export const anomalie: Anomaly[] = [
  { id: 1, version: 7, code: 'A0001', level: 1, rule: 'voce_di_rinvio', severity: 'media', target: 'iamsilla#persona-114',
    message: '«Rinaldo» rinvia a «Alessandro IV»', evidence: {}, decision: 'adattare',
    decision_status: 'automatica, non rivista', decided_by: null, decided_at: null, reason: '' },
]
const runBase = { versions: [7], created_at: '2026-12-01T12:00:00Z', sha256: 'f'.repeat(64) }
export const reti = [
  { id: 3, spec: 2, spec_name: 'Persone, con inferenze', params: { metodo: 'co-occorrenza', unita: 'sentence', tipi: ['person'], include_inferenze: true, versioni: {} }, stats: { nodi: 3, archi: 2 }, ...runBase },
  { id: 2, spec: 1, spec_name: 'Persone, per paragrafo', params: { metodo: 'co-occorrenza', unita: 'paragraph', tipi: ['person', 'place'], include_inferenze: false, versioni: {} }, stats: { nodi: 3, archi: 2 }, ...runBase },
]
export const rete: NetworkRun = {
  ...reti[1], nodes: [[11, 'Manfredi di Svevia', 40, 'person', 5], [12, 'Galvano Lancia', 27, 'person', 0], [21, 'Lucera', 9, 'place', 0]],
  edges: [[11, 12, 3], [11, 21, 1]],
  measures: {
    '11': { grado: 2, forza: 4, betweenness: 1, closeness: 1, eigenvector: 0.7, comunita: 0 },
    '12': { grado: 1, forza: 3, betweenness: 0, closeness: 0.6, eigenvector: 0.5, comunita: 0 },
    '21': { grado: 1, forza: 1, betweenness: 0, closeness: 0.6, eigenvector: 0.4, comunita: 1 },
  },
}
export const progetto: Project = {
  name: 'Medieval Sources Network', author: 'Alessandro De Troia', email: 'alessandrodetroia@gmail.com',
  orcid: 'https://orcid.org/0009-0004-0661-6516', license: 'AGPL-3.0-or-later',
  plugins: [{ tipo: 'connector', nome: 'textor', versione: '0.1.0', descrizione: 'Edizioni Textor', riferimenti: ['Bradley e Short 2005'] }],
}
