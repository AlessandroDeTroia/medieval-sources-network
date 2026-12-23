// Dati di prova per i test dell'interfaccia (sintetici, sul modello della Pseudo-Iamsilla).
import type { Anomaly, Corpus, DocIndexEntry, Entity, Exploration, NetworkRun, Page, Panoramica, ProfiloScheda, Project, ScopeOptions, Source, SourceVersion, StatisticheEdizione, TextDocument, TextPage } from '../src/api'

export const page = <T>(results: T[], next: string | null = null): Page<T> =>
  ({ count: results.length, next, previous: null, results })

export const corpora: Corpus[] = [{ id: 1, slug: 'mezzogiorno', name: 'Mezzogiorno', area: '', description: '' }]
export const fonti: Source[] = [
  { id: 1, slug: 'iamsilla', title: 'Pseudo-Iamsilla, Historia', portal: 'Textor', portal_url: '', connector: 'textor',
    kind: 'narrativa', editor: '', licence: '', corpora: [1] },
  { id: 2, slug: 'vuota', title: 'Fonte non importata', portal: 'MM', portal_url: '', connector: 'mm',
    kind: 'documentaria', editor: '', licence: '', corpora: [1] },
]
const r0 = { totale: 0, riviste: 0, da_rivedere: 0, alta: 0, media: 0, bassa: 0, segnalate: 0 }
const c0 = { documenti: 0, menzioni: 0, persone: 0, luoghi: 0 }
const base = { slug: '', indirizzo: '', curatori: '', licenza: '', corpus: ['Mezzogiorno'], copertura: [null, null] as [string | null, string | null],
  redazione: [null, null] as [string | null, string | null], attiva: true, disattivata_motivo: '', versioni: 1, nome_scelto: false, ordine: null, gruppo: null }
/** Elenco di «Fonti e corpus» (REQ-UI-27): una fonte libera, una non importata e due volumi in un gruppo. */
export const panoramica: Panoramica = {
  gruppi: [{ id: 5, slug: 'registri', nome: 'Registri della cancelleria angioina', descrizione: 'Un volume per fonte' }],
  fonti: [
    { ...base, id: 1, nome: 'Pseudo-Iamsilla, Historia', titolo_portale: 'Pseudo-Iamsilla, Historia', portale: 'Textor', tipo: 'narrativa',
      curatori: 'F. Delle Donne', licenza: 'CC BY-NC-SA', indirizzo: 'https://example.org/iamsilla', copertura: ['1210-01-01', '1258-12-31'], versioni: 2,
      in_uso: { id: 7, etichetta: '1.0.94', importata: '', esito: 'accettato con riserva', fissata: true },
      contenuto: { documenti: 12, menzioni: 1520, persone: 140, luoghi: 60 },
      revisione: { totale: 10, riviste: 4, da_rivedere: 6, alta: 1, media: 2, bassa: 3, segnalate: 1 } },
    { ...base, id: 2, nome: 'Fonte non importata', titolo_portale: 'Fonte non importata', portale: 'MM', tipo: 'documentaria', versioni: 0,
      in_uso: null, contenuto: c0, revisione: r0 },
    { ...base, id: 3, nome: 'Reg. Ang. IV', titolo_portale: 'Registri angioini IV (1266-1270)', nome_scelto: true, portale: 'Mezzogiorno medievale',
      tipo: 'documentaria', gruppo: 5, ordine: 2, in_uso: { id: 8, etichetta: 'ra04', importata: '', esito: 'accettato', fissata: false },
      contenuto: { documenti: 300, menzioni: 900, persone: 80, luoghi: 40 }, revisione: { ...r0, totale: 3, riviste: 3 } },
    { ...base, id: 4, nome: 'Registri angioini II', titolo_portale: 'Registri angioini II', portale: 'Mezzogiorno medievale', tipo: 'documentaria',
      gruppo: 5, ordine: 1, attiva: false, disattivata_motivo: 'da rivedere', in_uso: { id: 9, etichetta: 'ra02', importata: '', esito: 'in quarantena', fissata: false },
      contenuto: { documenti: 10, menzioni: 20, persone: 5, luoghi: 2 }, revisione: r0 },
  ],
}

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
export const profilo: ProfiloScheda = {
  scheda: 11, ricondotte: [{ id: 12, label: 'Rinaldo di Ostia' }],
  menzioni: { totale: 40, dal_testo: 35, inferite: 5, per_provenienza: { 'prov-editorial': 35, 'prov-inference': 5 } },
  forme: [{ forma: 'Manfredus', n: 30 }, { forma: 'Manfredi di Svevia', n: 6 }, { forma: 'Maynfredus', n: 4 }],
  fonti: [{ id: 1, titolo: 'Pseudo-Iamsilla, Historia', versione: 7, n: 30 }, { id: 2, titolo: 'Saba Malaspina, Chronica', versione: 8, n: 10 }],
  anni: { serie: [{ anno: 1258, menzioni: 3 }, { anno: 1260, menzioni: 1.5 }], da: 1258, a: 1260, senza_data: 35.5 },
  persone: [{ id: 12, label: 'Galvano Lancia', n: 9 }], luoghi: [{ id: 21, label: 'Lucera', n: 4 }], gruppi: [],
  relazioni: [{ id: 1, tipo: 'fratello o sorella di', lettura: 'fratello o sorella di', categoria: 'parentela', altro: { id: 12, label: 'Galvano Lancia' },
    fonte: 'Pseudo-Iamsilla, Historia', versione: 7, documento: 1, provenienza: 'prov-inference', stato: 'non verificato' }],
  relazioni_totale: 1,
}
export const lucera: Entity = { ...manfredi, id: 21, kind: 'place', label: 'Lucera', latitude: 41.5, longitude: 15.3,
  external_ids: [] }
export const testo: TextPage = {
  version: 7, pagina: 1, pagine: 1, totale_documenti: 2,
  documents: [{ id: 1, xml_id: 'book 1', title: 'Historia – book 1', segments: [{
    id: 1, index: 0, paragraph: 1, text: 'Manfredus princeps venit Luceriam.',
    mentions: [
      { start: 0, end: 9, surface: 'Manfredus', entity: 11, kind: 'person', label: 'Manfredi di Svevia', provenance: 'prov-editorial', cert: 'high' },
      { start: 0, end: 4, surface: 'Manf', entity: 99, kind: 'person', label: 'annidata', provenance: 'prov-editorial', cert: 'high' },
      { start: 10, end: 18, surface: 'princeps', entity: 11, kind: 'person', label: 'Manfredi di Svevia', provenance: 'prov-inference', cert: 'medium', resp: 'Procedura di conversione' },
      { start: 25, end: 33, surface: 'Luceriam', entity: 21, kind: 'place', label: 'Lucera', provenance: 'prov-editorial', cert: 'high' },
    ],
  }] }],
}
export const anomalie: Anomaly[] = [
  { id: 1, version: 7, ambito: 'versione', code: 'A0001', level: 'edizione', rule: 'voce_di_rinvio', severity: 'media',
    target: 'iamsilla#persona-114', message: '«Rinaldo» rinvia a «Alessandro IV»', evidence: {}, decision: 'adattare',
    decision_status: 'automatica, non rivista', decided_by: null, decided_at: null, reason: '',
    attiva: true, first_run: 1, last_run: 1, resolved_at: null,
    oggetto: { tipo: 'scheda', ids: [114] },
    scelte: [{ decisione: 'accettare', etichetta: 'va bene', effetto: 'la scheda resta e conta' },
      { decisione: 'rifiutare', etichetta: 'escludi', effetto: 'la scheda non conta più in reti, Esplora e analisi; resta visibile come «esclusa»' }] },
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

const sintesi = (osservato: number, media: number, dev: number, z: number | null, p: number) => ({ osservato, media, dev, z, p })
const confronto = (tau: number, primi: number) => ({ nodi_comuni: 3, nodi_persi: 0, nodi_nuovi: 0,
  forza: { tau, primi_10: primi }, betweenness: { tau, primi_10: primi } })
export const verifiche = [
  { id: 1, kind: 'robustezza' as const, params: { k: 10 }, created_at: '2026-12-01T16:00:00Z', result: {
    varianti: [{ variante: 'con le menzioni inferite', ...confronto(0.854, 0.8) }, { variante: 'unità paragrafo invece di frase', ...confronto(0.744, 0.8) }],
    senza_una_sezione: [{ sezione: 'book 1', ...confronto(0.99, 1) }, { sezione: 'book 8', ...confronto(0.887, 0.6) }],
    sezione_piu_influente: 'book 8', riferimenti: ['Kendall 1938'] } },
  { id: 2, kind: 'modello nullo' as const, params: { campioni: 100, seme: 42 }, created_at: '2026-12-01T16:00:00Z', result: {
    campioni: 100,
    globali: { modularita: sintesi(0.5046, 0.2988, 0.0208, 9.879, 0.0099), comunita: sintesi(33, 34.97, 4.1, -0.479, 0.703),
               archi: sintesi(243, 285.9, 7.57, -5.665, 0.0099), clustering_medio: sintesi(0.055, 0.067, 0.016, -0.776, 0.4356),
               nodi_componente_principale: sintesi(93, 95.68, 4.56, -0.588, 0.6139) },
    per_nodo: {
      '11': { grado: sintesi(22, 32.03, 3.5, -2.835, 0.0099), betweenness: sintesi(0.169, 0.2, 0.05, -0.6, 0.5) },
      '12': { grado: sintesi(5, 4, 1, 1, 0.3), betweenness: sintesi(0.26, 0.05, 0.02, 8.708, 0.0099) },
      '21': { grado: sintesi(1, 1, 0, null, 1), betweenness: sintesi(0, 0, 0, null, 1) },
      '99': { grado: sintesi(1, 4, 1, -3, 0.01), betweenness: sintesi(0.1, 0.01, 0.01, 9, 0.01) },
    } } },
]

export const anomaliaPortale: Anomaly = {
  ...anomalie[0], id: 2, version: null, ambito: 'portale', code: 'A0002', level: 'base dati', rule: 'duplicato_candidato',
  severity: 'bassa', target: 'entita-3, entita-9', message: 'Possibile stessa persona', decision: 'tenere entrambi',
  attiva: false, resolved_at: '2026-12-01T03:20:00Z',
  oggetto: { tipo: 'coppia', ids: [3, 9] },
  scelte: [{ decisione: 'accettare', etichetta: 'va bene', effetto: 'sono due schede diverse: restano separate' },
    { decisione: 'unire', etichetta: 'unire', effetto: 'sono la stessa: le due schede si uniscono subito (si annulla dalla scheda)' }],
}
export const controlli = [
  { id: 3, scope: 'portale' as const, version: null, trigger: 'pianificata', requested_by: null, policy_sha256: 'a'.repeat(64),
    started_at: '2026-12-01T03:17:00Z', finished_at: '2026-12-01T03:17:05Z', error: '',
    stats: { nuove: 2, ancora_presenti: 5, non_piu_rilevate: 1, totale: 7 } },
  { id: 2, scope: 'versione' as const, version: 7, trigger: 'richiesta', requested_by: 1, policy_sha256: 'a'.repeat(64),
    started_at: '2026-12-01T03:16:00Z', finished_at: null, error: 'FileNotFoundError: file assente', stats: {} },
  { id: 1, scope: 'versione' as const, version: 7, trigger: 'importazione', requested_by: null, policy_sha256: 'a'.repeat(64),
    started_at: '2026-11-30T10:00:00Z', finished_at: '2026-11-30T10:00:01Z', error: '', stats: {} },
]

// Esplorazione (REQ-ANA-09, 10, 11)
export const ambito: ScopeOptions = {
  tipi_fonte: [{ valore: 'documentaria', nome: 'Documentaria', edizioni: 1 }, { valore: 'narrativa', nome: 'Narrativa', edizioni: 1 }],
  portali: [
    { nome: 'Mezzogiorno medievale', edizioni: [{ id: 2, titolo: 'Codice diplomatico di prova', tipo: 'documentaria' }] },
    { nome: 'Textor', edizioni: [{ id: 1, titolo: 'Pseudo-Iamsilla, Historia', tipo: 'narrativa' }] },
  ],
  raccolte: [{ slug: 'mezzogiorno', nome: 'Mezzogiorno', edizioni: 2 }],
}
export function esplorazione(extra: Partial<Exploration> = {}): Exploration {
  return {
    params: { metodo: 'co-occorrenza', unita: 'sentence', tipi: ['person'], include_inferenze: false, versioni: {}, filtri: {} },
    stats: { nodi: 3, archi: 2, densita: 0.6667 }, sha256: 'e'.repeat(64),
    nodes: rete.nodes, edges: rete.edges, measures: rete.measures,
    disponibili: {
      anni: { min: 1250, max: 1270 }, documenti: { totale: 5, datati: 4, non_datati: 1 },
      linea_del_tempo: [{ anno: 1250, documenti: 2 }, { anno: 1266, documenti: 1.5 }, { anno: 1270, documenti: 0.5 }],
      tipi: { person: 60, place: 9 }, menzioni: { totali: 69, inferite: 5 },
      persone: [{ id: 12, label: 'Galvano Lancia', menzioni: 27 }, { id: 11, label: 'Manfredi di Svevia', menzioni: 40 }],
      persone_totali: 2,
      edizioni: [{ id: 1, titolo: 'Pseudo-Iamsilla, Historia', portale: 'Textor', tipo: 'narrativa', versione: 7, etichetta: '' }],
    },
    esclusi: { documenti_non_datati: 0, documenti_fuori_periodo: 0, periodo: false },
    persona: null, persona_nel_tempo: [],
    luoghi: [{ id: 21, label: 'Lucera', lat: 41.5, lon: 15.3, weight: 2 }],
    ...extra,
  }
}

export const indice: { documents: DocIndexEntry[] } = { documents: [
  { id: 1, xml_id: 'ra04-0-p9-469', title: 'Mandatum', date_not_before: '1270-04-15', date_not_after: '1270-04-15', pagina: 1 },
  { id: 2, xml_id: 'ra04-20-p3-1', title: 'Notitia', date_not_before: '1266-04-25', date_not_after: '1266-04-25', pagina: 1 },
  { id: 60, xml_id: 'ra04-0-p9-1103', title: 'Littere', date_not_before: '1270-08-31', date_not_after: null, pagina: 2 },
] }

/** Statistiche di un'edizione (REQ-VAL-G6), sul modello dei Registri angioini IV. */
export const statistiche: StatisticheEdizione = {
  versione: 3,
  documenti: { totale: 1261, datati: 400, quota_datati: 0.3172, segmenti: 5400, dal: 1266, al: 1270 },
  menzioni: { totale: 9000, per_documento: 7.14, per_tipo: { person: 6000, place: 2500, group: 500 }, dal_testo: 0.4,
              inferite: 0.6, per_provenienza: { 'prov-edition': 3600, 'prov-inference': 5400 },
              certezza: { high: 0.7, medium: 0.2, low: 0.1 }, riviste: 0 },
  persone: { schede: 2420, menzioni: 6000, identificate: 0.0004, citate_una_volta: 0.95, provvisorie: 1, ricondotte: 3,
             piu_citate: [{ id: 11, label: 'Carlo I d\'Angiò', menzioni: 300 }, { id: 12, label: 'Pietro de Bellomonte', menzioni: 40 }] },
  luoghi: { schede: 600, menzioni: 2500, identificate: 0.476, citate_una_volta: 0.5, provvisorie: 1, ricondotte: 0, con_coordinate: 0.44,
            piu_citate: [{ id: 21, label: 'Lucera', menzioni: 90 }] },
  gruppi: { schede: 0, menzioni: 0, identificate: null, citate_una_volta: null, provvisorie: null, ricondotte: 0, piu_citate: [] },
  archivi_di_autorita: { wikidata: 286, geonames: 12 },
  relazioni: { fattoidi: {}, tipi_piu_frequenti: [],
               rete_persone: { persone: 2420, legami: 3100, densita: 0.0011, componenti: 1423, quota_componente_principale: 0.12, persone_senza_legami: 1300 } },
  dal_connettore: { atti: 1261, note_scartate: 4 },
}
