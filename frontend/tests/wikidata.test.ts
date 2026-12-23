// Dati da Wikidata nella scheda della persona (REQ-ARR-20, REQ-ARR-21, REQ-UI-11).
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import DatiWikidata from '../src/components/DatiWikidata.vue'
import { azzeraSessione } from '../src/sessione'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

const MANFREDI = { id: 1, label: 'Manfredi di Svevia', kind: 'person' }
function dato(over: Partial<api.DatoEsterno>): api.DatoEsterno {
  return { id: 1, entita: 1, entita_scheda: MANFREDI, archivio: 'wikidata', elemento: 'Q160349', revisione: 1,
    letto_il: '2026-12-07T01:00:00Z', proprieta: 'P569', tipo: 'nascita', rapporto: 'nascita', oggetto_qid: '',
    oggetto: null, oggetto_scheda: null, etichetta: '', anno_da: 1232, anno_a: 1232,
    tempo: { tempo: { da: 1232, a: 1232, precisione: 'anno', data: null, calendario: 'giuliano', testo: '+1232' } },
    rango: 'normal', riferimenti: 2, stato: 'informativo', motivazione: '', decisa_da: null, decisa_il: null, ...over }
}
const DATI = [
  dato({}),
  dato({ id: 2, proprieta: 'P570', tipo: 'morte', anno_da: 1266, anno_a: 1266, riferimenti: 0,
    tempo: { tempo: { da: 1266, a: 1266, precisione: 'giorno', data: '1266-02-26', calendario: 'giuliano', testo: '+1266-02-26' } } }),
  dato({ id: 3, proprieta: 'P22', tipo: 'parentela', rapporto: 'padre', oggetto_qid: 'Q130221', oggetto: 5,
    oggetto_scheda: { id: 5, label: 'Federico II imperatore', kind: 'person' }, etichetta: 'Federico II', tempo: {},
    anno_da: null, anno_a: null, stato: 'proposta' }),
  dato({ id: 4, proprieta: 'P39', tipo: 'carica', rapporto: 'carica', oggetto_qid: 'Q1', etichetta: 're di Sicilia',
    tempo: { inizio: { da: 1258, a: 1258, precisione: 'anno', data: null, calendario: 'giuliano', testo: '' } },
    anno_da: 1258, anno_a: null }),
]

let amministratore = false
beforeEach(() => {
  get.mockReset(); post.mockReset(); azzeraSessione(); amministratore = false
  get.mockImplementation(async (path: string) => {
    if (path === 'sessione/') return { autenticato: amministratore, utente: amministratore ? 'admin' : null, amministratore, accesso_riservato: false }
    if (path === 'entita/1/esterni/') return DATI
    if (path === 'entita/2/esterni/') return []
    throw new Error(`404 – ${path}`)
  })
})

describe('Da Wikidata nella scheda', () => {
  it('REQ-ARR-20 REQ-UI-11 date con precisione e calendario, riferimenti, elemento e lettura dichiarati', async () => {
    const { wrapper } = await monta(DatiWikidata, { entita: 1 })
    const t = wrapper.text()
    expect(t).toContain('Da Wikidata')
    expect(t).toContain('distinti dalle fonti')
    expect(t).toContain('1232 (anno, calendario giuliano)')
    expect(t).toContain('26 febbraio 1266 (giorno, calendario giuliano)')
    expect(t).toContain('senza riferimenti')
    expect(t).toContain('2 riferimenti')
    expect(t).toContain('re di Sicilia · 1258 (anno, calendario giuliano) → ?')
    expect(wrapper.find('a[href="https://www.wikidata.org/wiki/Q160349"]').exists()).toBe(true)
  })

  it('REQ-ARR-21 la proposta si vede da tutti ma la decide solo un amministratore', async () => {
    const { wrapper } = await monta(DatiWikidata, { entita: 1 })
    expect(wrapper.text()).toContain('Proposte per la base comune: 1 parentela (decide un amministratore)')
    expect(wrapper.find('a[href="/schede/5"]').text()).toBe('Federico II imperatore')
    expect(wrapper.findAll('button')).toHaveLength(0)
  })

  it('REQ-ARR-21 l\'amministratore accetta con una motivazione', async () => {
    amministratore = true
    post.mockResolvedValue({})
    const { wrapper } = await monta(DatiWikidata, { entita: 1 })
    expect(wrapper.text()).toContain('decidi qui sotto')
    await wrapper.find('.decidi input').setValue('confermato da Iamsilla')
    await wrapper.findAll('button').find(b => b.text() === 'Accetta')!.trigger('click')
    expect(post).toHaveBeenCalledWith('dati-esterni/3/decidi/', { esito: 'accettato', motivazione: 'confermato da Iamsilla' })
  })

  it('REQ-ARR-21 cariche, eventi e identificativi proposti: quanti, il collegamento al codice e gli avvisi per chi decide', async () => {
    amministratore = true
    const sessioneEDati = get.getMockImplementation()!
    get.mockImplementation(async (path: string) => path !== 'entita/1/esterni/' ? sessioneEDati(path) : [
      dato({ id: 5, proprieta: 'P39', tipo: 'carica', rapporto: 'carica', etichetta: 're di Sicilia', tempo: {}, stato: 'proposta' }),
      dato({ id: 6, proprieta: 'P39', tipo: 'carica', rapporto: 'carica', etichetta: 'principe di Taranto', tempo: {}, stato: 'proposta' }),
      dato({ id: 7, proprieta: 'P227', tipo: 'identificativo', rapporto: 'gnd', etichetta: '118577085', tempo: {}, stato: 'proposta',
        avvisi: ['La scheda ha già un altro GND: 999. Accettandolo i due sono in contrasto.'] }),
    ])
    const { wrapper } = await monta(DatiWikidata, { entita: 1 })
    expect(wrapper.text()).toContain('Proposte per la base comune: 2 cariche, 1 identificativo (decidi qui sotto)')
    expect(wrapper.find('a[href="https://d-nb.info/gnd/118577085"]').text()).toBe('118577085')
    expect(wrapper.text()).toContain('ha già un altro GND: 999')
  })

  it('REQ-ARR-21 l\'errore del server si mostra', async () => {
    amministratore = true
    post.mockRejectedValue(new Error('serve una motivazione'))
    const { wrapper } = await monta(DatiWikidata, { entita: 1 })
    await wrapper.findAll('button').find(b => b.text() === 'Rifiuta')!.trigger('click')
    await new Promise(r => setTimeout(r, 0))
    expect(wrapper.text()).toContain('serve una motivazione')
  })

  it('REQ-ARR-34 i dati del Norman Sicily Project stanno in un riquadro proprio, con licenza e date come scritte', async () => {
    get.mockImplementation(async (path: string) => path === 'sessione/'
      ? { autenticato: false, utente: null, amministratore: false, accesso_riservato: false }
      : [...DATI, dato({ id: 9, archivio: 'norman-sicily', elemento: '3215194', proprieta: 'birthDate', riferimenti: 0, anno_da: 1067, anno_a: 1077,
        tempo: { tempo: { da: 1067, a: 1077, precisione: 'circa', data: null, calendario: '', testo: 'ca. 1072' } }, prevale: true })])
    const { wrapper } = await monta(DatiWikidata, { entita: 1 })
    const [wikidata, normanni] = wrapper.findAll('section')
    expect(wikidata.text()).toContain('Da Wikidata')
    expect(wikidata.text()).not.toContain('ca. 1072')
    expect(normanni.text()).toContain('Dal Norman Sicily Project')
    expect(normanni.text()).toContain('ca. 1072')
    expect(normanni.text()).toContain('vale questa')                          // REQ-ARR-35
    expect(wikidata.text()).not.toContain('vale questa')
    expect(normanni.text()).not.toContain('senza riferimenti')
    expect(normanni.find('a[href="https://www.normansicily.org/people/3215194"]').exists()).toBe(true)
    expect(normanni.find('a[href="https://creativecommons.org/licenses/by/4.0/"]').exists()).toBe(true)
  })

  it('REQ-ARR-20 senza dati la sezione non compare', async () => {
    const { wrapper } = await monta(DatiWikidata, { entita: 2 })
    expect(wrapper.text()).toBe('')
  })
})

describe('Cariche ed eventi accettati nella panoramica', () => {
  it('REQ-ARR-21 si vedono con gli anni e l\'archivio da cui vengono; senza, il riquadro non c\'è', async () => {
    const SchedaView = (await import('../src/views/SchedaView.vue')).default
    const accettati = [{ id: 4, tipo: 'carica' as const, etichetta: 're di Sicilia', archivio: 'wikidata', elemento: 'Q160349',
      tempo: { inizio: { da: 1258, a: 1258, precisione: 'anno', data: null, calendario: 'giuliano', testo: '' } } }]
    for (const profilo of [{ ...d.profilo, accettati }, d.profilo]) {
      simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/profilo/': profilo })
      const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11')
      const riquadro = wrapper.findAll('section.card').find(x => x.find('h2').exists() && x.find('h2').text() === 'Cariche ed eventi')
      expect(!!riquadro).toBe('accettati' in profilo)
      if (riquadro) {
        expect(riquadro.text()).toContain('re di Sicilia · 1258 (anno, calendario giuliano) → ?')
        expect(riquadro.find('a').attributes('href')).toBe('https://www.wikidata.org/wiki/Q160349')
      }
    }
  })
})
