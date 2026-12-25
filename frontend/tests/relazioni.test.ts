// Relazioni a più livelli: riquadro dei livelli, revisione e aggiunta dal Lettore (REQ-ANA-16, REQ-RET-02, REQ-ARR-17).
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import LivelliRelazioni from '../src/components/LivelliRelazioni.vue'
import NuovaRelazione from '../src/components/NuovaRelazione.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import { inGerarchia } from '../src/tipi-relazione'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

const VOC: api.Vocabolario = {
  livelli: [{ codice: 'parentela', etichetta: 'parentela e matrimonio' }, { codice: 'politico', etichetta: 'politico-istituzionale' },
    { codice: 'copresenza', etichetta: 'co-presenza nel testo' }],
  tipi: [{ codice: 'figlio-di', etichetta: 'figlio o figlia di', inverso: 'genitore di', livelli: ['parentela'], oggetto: 'persona', simmetrico: false, padre: null, generale: false, assegnabile: true },
    { codice: 'fratello-di', etichetta: 'fratello o sorella di', inverso: 'fratello o sorella di', livelli: ['parentela'], oggetto: 'persona', simmetrico: true, padre: null, generale: false, assegnabile: true },
    { codice: 'ufficio-in', etichetta: 'ha un ufficio in', inverso: 'è sede dell\'ufficio di', livelli: ['politico', 'luoghi'], oggetto: 'luogo', simmetrico: false, padre: null, generale: false, assegnabile: true }],
  regole: { 'fratelli-per-genitore-comune': 'A figlio di P e B figlio di P: A e B fratelli' },
}
const livello = (codice: string, etichetta: string, legami: number, origini: Record<string, number>): api.MisureLivello => ({
  codice, etichetta, nodi: legami + 1, legami, densita: 0.1, componenti: 1, componente_maggiore: legami + 1, primi: [], origini, tipi: {} })
const MULTI: api.Multilivello = {
  modulo: 'rfm.multilivello 0.1',
  livelli: [livello('parentela', 'parentela e matrimonio', 3, { modulo: 1, wikidata: 2 }), livello('politico', 'politico-istituzionale', 4, { fonte: 4 }),
    livello('militare', 'militare', 0, {}), livello('copresenza', 'co-presenza nel testo', 120, { copresenza: 120 })],
  aggregata: { nodi: 50, legami: 125, densita: 0.1, componenti: 2, componente_maggiore: 40, primi: [] },
  sovrapposizione: { coppie: [{ a: 'copresenza', b: 'parentela', comuni: 2, jaccard: 0.02 }, { a: 'parentela', b: 'politico', comuni: 0, jaccard: 0 }],
    media: 0.36, coppie_collegate: 125, coppie_in_piu_livelli: 2 },
  partecipazione: [{ id: 7, nome: 'Gervasio de Matino', o: 5, P: 0.82, livelli: 3, gradi: { parentela: 1, politico: 2, copresenza: 2 } }],
  distribuzione: { 1: 48, 3: 2 },
  contrasti: [{ id: 9, nome: 'Tommaso', centrale_in: 'politico', grado: 3, senza_legami_in: 'parentela', legami_dell_altro_livello: 3, nodi_dell_altro_livello: 4 }],
  deduzioni: [{ a: 1, b: 2, nome_a: 'Manfredi', nome_b: 'Corrado', tipo: 'fratello-di', regola: 'fratelli-per-genitore-comune', certezza: 'medium', prove: ['w1', 'w2'] }],
  deduzioni_totale: 1, regole: VOC.regole, avvertenze: ['Nessun legame nel livello «militare»…'], inferenze_incluse: 1, fuori: {},
  copresenza: { unita: 'sentence', nodi: 40, legami: 120 },
  comunita: {
    livelli: [
      { codice: 'parentela', calcolate: true, legami: 3, comunita: 2, modularita: 0.5, in_gruppi_piccoli: 0,
        gruppi: [{ gruppo: 0, dimensione: 4, membri: [{ id: 7, nome: 'Gervasio de Matino', grado: 3 }] },
          { gruppo: 1, dimensione: 3, membri: [{ id: 1, nome: 'Manfredi', grado: 2 }] }] },
      { codice: 'politico', calcolate: true, legami: 4, comunita: 1, modularita: 0, in_gruppi_piccoli: 2, gruppi: [] },
      { codice: 'copresenza', calcolate: false, legami: 70000, motivo: 'più di 30000 legami: le comunità di questo livello si vedono nel grafo di Esplora' },
    ],
    confronti: [
      { a: 'parentela', b: 'politico', comuni: 4, nmi: 0.5, ari: 0.2, pochi: true, divisi: [] },
      { a: 'copresenza', b: 'parentela', comuni: 30, nmi: 0.12, ari: -0.05, pochi: false,
        divisi: [{ livello: 'parentela', altro: 'copresenza', gruppo: 0, capo: { id: 7, nome: 'Gervasio de Matino', grado: 3 },
          dimensione: 4, comuni: 4, gruppi_nell_altro: 3, nel_maggiore: 2 }] },
    ],
  },
}
const REL: api.Relazione = {
  id: 5, segment: 3, soggetto: { id: 1, label: 'Galvano Lancia', kind: 'person' }, oggetto: { id: 2, label: 'Manfredi di Svevia', kind: 'person' },
  tipo: 'fratello-di', tipo_etichetta: 'fratello o sorella di', livelli: ['parentela'], fonte: 'Cronaca di prova', documento: 'liber 1',
  origine: 'modulo', provenance: 'prov-inference', resp: 'rfm.relazioni.formule v0.2', cert: 'high', status: 'non verificato',
  nota: '', decisa_da: null, decisa_il: null, contesto: 'Galvanus frater Manfredi venit.',
}
const ADMIN = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }

beforeEach(() => {
  get.mockReset(); post.mockReset(); azzeraSessione(); sessione.value = { ...ADMIN }
  get.mockImplementation(async (path: string) => {
    if (path === 'livelli/') return VOC
    if (path === 'multilivello/') return MULTI
    if (path === 'relazioni/') return { count: 1, next: null, previous: null, results: [REL] }
    if (path === 'sessione/') return ADMIN
    throw new Error(`404 – ${path}`)
  })
})

describe('Livelli delle relazioni in Esplora', () => {
  it('REQ-ANA-16 livelli, sovrapposizione, partecipazione e contrasti nello stesso ambito di Esplora', async () => {
    const { wrapper } = await monta(LivelliRelazioni, { parametri: { fonti: '3', persona: '7', limite: '500' } })
    expect(get).toHaveBeenLastCalledWith('multilivello/', { fonti: '3', copresenza: '1', esterni: 'accettati' })   // senza ego e limite
    const righe = wrapper.findAll('table.per-livello tbody tr').map(r => r.text())
    expect(righe[0]).toContain('parentela e matrimonio')
    expect(righe[0]).toContain('1 dalle formule (inferenza), 2 Wikidata (accettata)')
    expect(wrapper.text()).toContain('Senza legami: militare.')
    expect(wrapper.text()).toContain('co-presenza nel testo e parentela e matrimonio: 2 coppie in comune')
    expect(wrapper.text()).toContain('partecipazione 0.82 · 3 livelli')
    expect(wrapper.text()).toContain('3 legami in «politico-istituzionale», nessuno in «parentela e matrimonio» (che ha 3 legami tra 4 schede)')
    expect(wrapper.text()).toContain('Comprese 1 relazioni non ancora riviste')
    await wrapper.find('ol.primi button').trigger('click')
    expect(wrapper.emitted('scegli')).toEqual([[7]])
  })

  it('REQ-ANA-16 comunità per livello confrontate, in parole e con i numeri', async () => {
    const { wrapper } = await monta(LivelliRelazioni, { parametri: {} })
    const righe = wrapper.findAll('ul.gruppi-livelli li').map(r => r.text())
    expect(righe[0]).toBe('parentela e matrimonio: 2 gruppi, modularità 0.50. I più grandi: Gervasio de Matino (4), Manfredi (3).')
    expect(righe[1]).toBe('politico-istituzionale: 1 gruppo, modularità 0.00. Nessun gruppo di almeno 3 schede.')
    expect(righe[2]).toContain('le comunità di questo livello si vedono nel grafo di Esplora.')
    const testo = wrapper.text()
    expect(testo).toContain('«parentela e matrimonio» e «politico-istituzionale»: solo 4 schede in entrambi, troppo poche per confrontare i gruppi.')
    expect(testo).toContain('«co-presenza nel testo» e «parentela e matrimonio»: sulle 30 schede presenti in entrambi i gruppi dicono cose diverse')
    expect(testo).toContain('(informazione mutua normalizzata 0.12; Rand corretto -0.05)')
    expect(testo).toContain('Il gruppo di Gervasio de Matino in «parentela e matrimonio» (4 schede, 4 anche in «co-presenza nel testo») si divide in 3 gruppi')
    expect(testo).toContain('Blondel et al. 2008')
    await wrapper.find('ul.gruppi-livelli button').trigger('click')
    expect(wrapper.emitted('scegli')).toEqual([[7]])
  })

  it('REQ-RET-02 co-presenza come livello a sé, deduzioni e Wikidata si scelgono', async () => {
    const { wrapper } = await monta(LivelliRelazioni, { parametri: {} })
    const caselle = wrapper.findAll('input[type=checkbox]')
    await caselle[0].setValue(false)
    await caselle[1].setValue(true)
    await wrapper.find('select').setValue('no')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('multilivello/', { copresenza: '0', esterni: 'no', deduzioni: '1' })
    expect(wrapper.text()).toContain('Dedotte (1)')
    expect(wrapper.text()).toContain('Manfredi – Corrado: fratelli')
  })
})

describe('Tipi di relazione in gerarchia (REQ-MOD-05)', () => {
  const tipo = (codice: string, padre: string | null, assegnabile = true): api.TipoRelazione =>
    ({ codice, etichetta: codice, inverso: codice, livelli: ['parentela'], oggetto: 'persona', simmetrico: false, padre, generale: !assegnabile, assegnabile })
  it('REQ-MOD-05 ogni tipo segue il suo padre; un padre che manca dall\'elenco non fa sparire il tipo', () => {
    const t = [tipo('figlio-di', 'consanguineo-di'), tipo('erede-di', null), tipo('consanguineo-di', 'parente-di'), tipo('parente-di', null), tipo('fedele-di', 'assente')]
    expect(inGerarchia(t).map(x => [x.codice, x.profondita])).toEqual([['erede-di', 0], ['parente-di', 0], ['consanguineo-di', 1], ['figlio-di', 2], ['fedele-di', 0]])
  })
  it('REQ-MOD-05 il riquadro «Livelli» conta i tipi di un livello, i generali sopra i più specifici', async () => {
    const riga = (codice: string, etichetta: string, profondita: number, coppie: number): api.TipoContato =>
      ({ codice, etichetta, padre: null, profondita, generale: profondita < 2, coppie })
    get.mockResolvedValue({ ...MULTI, livelli: MULTI.livelli.map(l => l.codice === 'parentela' ? { ...l, gerarchia: [
      riga('parente-di', 'parente di', 0, 3), riga('consanguineo-di', 'parente di sangue di', 1, 3), riga('figlio-di', 'figlio o figlia di', 2, 2), riga('nipote-di', 'nipote di', 2, 2)] } : l) })
    const { wrapper } = await monta(LivelliRelazioni, { parametri: {} })
    await flushPromises()
    expect(wrapper.findAll('tr.tipo').map(r => r.text())).toEqual(
      ['parente di 3', 'parente di sangue di 3', 'figlio o figlia di 2', 'nipote di 2'])
    expect(wrapper.text()).toContain('può essere minore della loro somma')
  })
})

describe('Aggiungere una relazione dal Lettore', () => {
  const m = (entity: number, label: string, kind = 'person'): api.Mention =>
    ({ start: 0, end: 1, surface: label.slice(0, 5), entity, kind, label, provenance: 'prov-edition', cert: 'high' })
  it('REQ-ARR-17 dall\'altra scheda del passo, con i tipi adatti all\'oggetto', async () => {
    const soggetto = m(1, 'Gervasio de Matino')
    const menzioni = [soggetto, m(2, 'Lucera', 'place'), m(3, 'Corrado Capece'), m(1, 'Gervasio de Matino')]
    post.mockResolvedValue({ ...REL, soggetto: { id: 1, label: 'Gervasio de Matino', kind: 'person' },
      oggetto: { id: 2, label: 'Lucera', kind: 'place' }, tipo: 'ufficio-in', tipo_etichetta: 'ha un ufficio in' })
    const { wrapper } = await monta(NuovaRelazione, { segmento: 44, soggetto, menzioni })
    const altre = wrapper.findAll('select[aria-label="Altra scheda del passo"] option').map(o => o.text())
    expect(altre).toEqual(['scheda citata nel passo', 'Lucera (Lucer)', 'Corrado Capece (Corra)'])   // senza sé stesso, senza doppi
    await wrapper.find('select[aria-label="Altra scheda del passo"]').setValue('2')
    const tipi = wrapper.findAll('select[aria-label="Tipo di relazione"] option').map(o => o.text())
    expect(tipi).toEqual(['tipo di relazione', 'ha un ufficio in'])
    await wrapper.find('select[aria-label="Tipo di relazione"]').setValue('ufficio-in')
    await wrapper.find('input[type=text]').setValue('castellanus castri Lucerie')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('relazioni/', { segmento: 44, soggetto: 1, oggetto: 2, tipo: 'ufficio-in', certezza: 'medium',
      nota: 'castellanus castri Lucerie' })
    expect(wrapper.text()).toContain('Aggiunta: Gervasio de Matino ha un ufficio in Lucera.')
    expect(wrapper.emitted('aggiunta')).toHaveLength(1)
  })

  it('REQ-ARR-17 senza altre schede nel passo non si può aggiungere', async () => {
    const soggetto = m(1, 'Gervasio de Matino')
    const { wrapper } = await monta(NuovaRelazione, { segmento: 44, soggetto, menzioni: [soggetto] })
    expect(wrapper.text()).toContain('Nel passo non ci sono altre schede citate.')
  })
})
