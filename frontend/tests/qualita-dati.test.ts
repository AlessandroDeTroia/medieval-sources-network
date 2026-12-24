// Pagina «Qualità dei dati»: schede di corpus e reti, confronto tra raccolte, file da scaricare (REQ-QUA-08, REQ-QUA-09).
// Dati scritti per il test, non presi da fonti.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { IndicatoreAggregato, InsiemeQualita, SchedaQualita } from '../src/api'

const api = vi.hoisted(() => ({ get: vi.fn() }))
vi.mock('../src/api', async originale => ({ ...(await originale<typeof import('../src/api')>()), get: api.get }))
import { sessione } from '../src/sessione'
import { anni, indicatori, markdown, quota, sezioni, titolo } from '../src/schede-qualita'
import QualitaView from '../src/views/QualitaView.vue'
import { monta, simulaApi } from './aiuti'

const schede = (n: number, altro = {}) => ({ schede: n, identificate: 1, in_piu_edizioni: 1, citate_una_volta: 1, ...altro })
const persone: IndicatoreAggregato = { code: 'persone_identificate', label: 'Persone identificate', unita: 'ratio', informativo: false, popolazione: 'persone',
  media: 0.375, livello: 'attenzione', peggiore: { id: 2, titolo: 'Registro', valore: 0, livello: 'critico' }, misurate: 2, non_misurate: 0, livelli: { attenzione: 1, critico: 1 } }
const mai: IndicatoreAggregato = { ...persone, code: 'precisione_moduli', label: 'Precisione dei moduli', media: null, livello: 'non misurato', peggiore: null, misurate: 0, non_misurate: 2 }
const edizione = { id: 1, fonte: 1, titolo: 'Cronaca', portale: 'Prova', indirizzo: 'https://example.org/c', curatori: 'A. Prova', tipo: 'narrativa',
  licenza: 'https://creativecommons.org/licenses/by/4.0/', licenza_aperta: true, doi: '10.0000/prova', versione: '1.0', data_edizione: '2020', importata: '2026-01-01',
  sha256: 'c'.repeat(64), dal: 1229, al: 1231, documenti: 2, menzioni: 6, persone: 3, luoghi: 1, identificate: 1 }
const corpus: SchedaQualita = {
  genere: 'corpus', creata: '2026-12-24', indirizzo: '/qualita?raccolta=mezzogiorno', impronta: 'f'.repeat(64),
  ambito: { tipo: 'raccolta', id: 7, slug: 'mezzogiorno', nome: 'Mezzogiorno', descrizione: 'Fonti del Regno' },
  insieme: { documenti: 3, datati: 2, segmenti: 3, dal: 1229, al: 1231, menzioni: 8, provenienza: { 'prov-editorial': 6, 'prov-inference': 2 }, inferite: 2, certezza: { high: 8, medium: 0, low: 0 }, riviste: 0,
    quota_edizione_maggiore: 0.75, persone: schede(3, { provvisorie: 3 }), luoghi: schede(1, { con_coordinate: 1 }), gruppi: schede(0), archivi: { wikidata: 1 } },
  indicatori: [persone, mai],
  edizioni: [edizione, { ...edizione, id: 2, fonte: 2, titolo: 'Registro | parte I \\ II', licenza: '', licenza_aperta: false, doi: '', dal: null, al: null }],
  fair: [{ codice: 'doi', principio: 'F1', totale: 2, soddisfatto: 1, non_verificabile: 0, mancano: [{ id: 2, titolo: 'Registro' }] },
    { codice: 'schema', principio: 'R1.3', totale: 2, soddisfatto: 1, non_verificabile: 1, mancano: [] }],
  revisione: { esiti: { accettato: 2 }, trattenute: 1, anomalie: { da_rivedere: { alta: 1, media: 2 }, riviste: 1, totale: 4 } },
  tipi_documento: [{ tipo: 'charta', n: 1 }], altri_tipi: 0,
  insiemi: [{ tipo: 'portale', id: null, slug: '', nome: '', edizioni: 2 }, { tipo: 'raccolta', id: 7, slug: 'mezzogiorno', nome: 'Mezzogiorno', edizioni: 2 },
    { tipo: 'gruppo', id: 3, slug: 'registri', nome: 'Registri', edizioni: 1 }],
}
const { revisione: _r, tipi_documento: _t, insiemi: _i, ...comune } = corpus
const rete: SchedaQualita = {
  ...comune, revisione: corpus.revisione, genere: 'rete', indirizzo: '/qualita?tipo=rete&dal=1200', ambito: { tipo: 'rete', id: null, slug: '', nome: '', descrizione: '' },
  rete: null, calcolata: null, persone: [],
  costruzione: { metodo: 'co-occorrenza', unita: 'sentence', tipi: ['person'], inferenze: true, vista_personale: false, sha256: 'a'.repeat(64), filtri: { dal: 1200, al: 1240 } },
  struttura: { nodi: 300, archi: 900, grado: { media: 6, min: 0, max: 40 }, senza_legami: 3, densita: 0.02, componenti: 4, componente_maggiore: 290, coesione: 0.41,
    diametro: null, assortativita: -0.12, non_calcolate: ['diametro'] },
  nodi: { per_tipo: { person: 300 }, identificati: 30, menzioni: 1000, inferite: 100 },
  ridotta: { nodi_totali: 2000, archi_totali: 5000, nodi: 300, archi: 900 }, esclusi: { documenti_non_datati: 5, documenti_fuori_periodo: 0 },
}
const insieme = (i: number, da_rivedere: Record<string, number>): InsiemeQualita => ({ ...corpus.insiemi![i], indicatori: [persone], insieme: corpus.insieme, esiti: { accettato: 2 }, trattenute: 0,
  anomalie: { da_rivedere, riviste: 0, totale: 1 } })
const confronto = { insiemi: [insieme(0, { alta: 1, media: 1 }), insieme(1, { alta: 1 }), insieme(2, {})] }
const voci = (s: SchedaQualita, id: string) => Object.fromEntries(sezioni(s).find(z => z.id === id)!.blocchi.flatMap(b => b.tipo === 'voci' ? b.righe : []))

beforeEach(() => { api.get.mockReset(); sessione.value = { autenticato: true, utente: 'x', amministratore: false, accesso_riservato: true } })

describe('Sezioni della scheda', () => {
  it('REQ-QUA-09 un corpus: contenuto, marcatura, qualità, FAIR, limiti, edizioni', () => {
    expect(sezioni(corpus).map(z => z.id)).toEqual(['scopo', 'contenuto', 'insieme', 'marcatura', 'qualita', 'fair', 'limiti', 'edizioni', 'citazione'])
    expect(voci(corpus, 'contenuto')).toMatchObject({ 'Documenti datati': '2 su 3 (67%)', 'Periodo dei documenti': '1229–1231', Persone: '3' })
    expect(voci(corpus, 'marcatura')).toMatchObject({ 'Da dove vengono le menzioni': 'intervento del curatore 75%, inferenza 25%', 'Certezza delle menzioni': 'alta 100%', 'Archivi di autorità': 'Wikidata 1' })
    expect(voci(corpus, 'qualita')['Anomalie da rivedere']).toBe('3 (gravi 1, medie 2)')
  })
  it('REQ-QUA-09 una rete: come è fatta, struttura, nodi, poi le edizioni da cui viene', () => {
    expect(sezioni(rete).map(z => z.id)).toEqual(['rete', 'struttura', 'nodi', 'qualita', 'fair', 'limiti', 'edizioni', 'citazione'])
    expect(voci(rete, 'rete')).toMatchObject({ 'Un legame vuol dire': 'citati insieme nella stessa frase', Periodo: '1200–1240', 'Menzioni dedotte da un modulo': 'comprese' })
    expect(voci(rete, 'struttura')).toMatchObject({ 'Legami per nodo': '6 in media, da 0 a 40', 'Distanza massima nella parte maggiore (diametro)': 'non calcolata: rete troppo grande' })
    const testo = markdown(rete)
    expect(testo).toContain('i 300 nodi più legati su 2.000')              // la riduzione si dichiara prima delle misure
    expect(testo).toContain('quelli che racconta l\'autore')               // una fonte narrativa
    expect(titolo(rete)).toBe('Rete di Esplora')
  })
  it('REQ-QUA-08 la media sta accanto all\'edizione più debole, e ciò che non è misurato si nomina', () => {
    const [tabella, , nota] = indicatori([persone, mai], 2)
    expect(tabella).toMatchObject({ righe: [[{ testo: 'Persone identificate' }, { testo: '38%' }, { testo: 'attenzione', livello: 'attenzione' }, { testo: 'Registro: 0%', versione: 2 }, { testo: '2 su 2' }]] })
    expect(nota).toEqual({ tipo: 'testo', testo: 'Non ancora misurati: Precisione dei moduli.' })
    // tutte le edizioni con lo stesso valore: nessuna è la più debole
    expect(indicatori([{ ...persone, media: 0 }], 2)[0]).toMatchObject({ righe: [[{}, {}, {}, { testo: 'tutte uguali' }, {}]] })
    // con un'edizione sola non c'è né media né confronto; senza livelli (visitatori) la colonna sparisce
    const { livello: _l, ...senza } = persone
    expect(indicatori([senza], 1)).toEqual([{ tipo: 'tabella', nome: 'Indicatori di qualità', colonne: ['Indicatore', 'Valore'], righe: [[{ testo: 'Persone identificate' }, { testo: '38%' }]] }])
  })
  it('REQ-QUA-09 il file ha le stesse sezioni, tabelle valide e i crediti', () => {
    const testo = markdown(corpus, 'https://network.cesura.info')
    expect(testo.startsWith('# Scheda di qualità: Mezzogiorno\n')).toBe(true)
    expect([...testo.matchAll(/^## (.+)$/gm)].map(m => m[1])).toEqual(sezioni(corpus).map(z => z.titolo))
    expect(testo).toContain('https://network.cesura.info/qualita?raccolta=mezzogiorno')
    expect(testo).toContain('Registro \\| parte I \\\\ II |')
    expect(testo).toContain('[10.0000/prova](https://doi.org/10.0000/prova)')
    expect(testo).toContain('ORCID 0009-0004-0661-6516')
  })
  it('REQ-QUA-09 anni e quote senza inventare zeri', () => {
    expect([anni(null, null), anni(1200, 1200), anni(1200, null), quota(0, 0)]).toEqual(['–', '1200', '1200–…', '–'])
  })
})

describe('Pagina', () => {
  it('REQ-QUA-08 REQ-QUA-09 sceglie il corpus dall\'indirizzo, confronta le raccolte e cambia scheda', async () => {
    simulaApi(api, { 'qualita/scheda/': corpus, 'qualita/': confronto })
    const { wrapper: w, router } = await monta(QualitaView, {}, '/qualita?raccolta=mezzogiorno')
    expect(api.get).toHaveBeenCalledWith('qualita/scheda/', { raccolta: 'mezzogiorno' })
    expect(w.find('h2').text()).toBe('Mezzogiorno')
    expect(w.findAll('.confronto tbody tr')).toHaveLength(3)
    expect(w.find('.confronto tbody tr').text()).toContain('2 (gravi 1, medie 1)')
    expect(w.find('a[download]').attributes('href')).toBe('/api/qualita/scheda/?raccolta=mezzogiorno&formato=jsonld')
    await w.find('.scelta select').setValue('2')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ gruppo: '3' })
    expect(api.get).toHaveBeenLastCalledWith('qualita/scheda/', { gruppo: '3' })
  })
  it('REQ-QUA-09 la rete di Esplora con gli stessi parametri, e una rete salvata', async () => {
    simulaApi(api, { 'esplora/scheda/': rete, 'reti/12/scheda/': { ...rete, rete: 12, calcolata: '2026-12-01', ambito: { ...rete.ambito, id: 12, nome: 'Corte' } } })
    const { wrapper: w, router } = await monta(QualitaView, {}, '/qualita?tipo=rete&dal=1200&raccolta=mezzogiorno')
    expect(api.get).toHaveBeenCalledWith('esplora/scheda/', { dal: '1200', raccolta: 'mezzogiorno' })
    expect(w.find('.scelta a').attributes('href')).toBe('/esplora?dal=1200&raccolta=mezzogiorno')
    await router.push('/qualita?rete=12'); await flushPromises()
    expect(api.get).toHaveBeenLastCalledWith('reti/12/scheda/', {})
    expect(w.find('h2').text()).toBe('Corte')
    expect(w.text()).toContain('La rete salvata non cambia più')
  })
  it('REQ-QUA-09 REQ-NF-23 a chi visita nessuna revisione, e si aprono solo i testi con licenza aperta', async () => {
    sessione.value = { autenticato: false, utente: null, amministratore: false, accesso_riservato: true, sezioni_pubbliche: ['fonti'] }
    const { revisione: _x, ...pubblica } = corpus
    simulaApi(api, { 'qualita/scheda/': pubblica })
    const { wrapper: w } = await monta(QualitaView, {}, '/qualita')
    expect(api.get).toHaveBeenCalledTimes(1)                                 // gli indicatori riservati non si chiedono
    expect(w.text()).not.toContain('Anomalie da rivedere')
    expect(w.findAll('a').map(a => a.attributes('href')).filter(h => h?.startsWith('/lettore'))).toEqual(['/lettore/1'])
  })
  it('REQ-QUA-09 un ambito che non c\'è si dice, con la via per tornare al portale', async () => {
    simulaApi(api, {})
    const { wrapper: w } = await monta(QualitaView, {}, '/qualita?raccolta=altra')
    expect(w.find('[role=alert]').text()).toContain('404')
    expect(w.find('[role=alert] a').attributes('href')).toBe('/qualita')
  })
})
