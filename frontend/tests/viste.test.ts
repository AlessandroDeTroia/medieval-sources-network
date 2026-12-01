// Test delle sette viste con API simulata. I nomi dei test riportano i requisiti verificati.
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import AnalisiView from '../src/views/AnalisiView.vue'
import CostruttoreView from '../src/views/CostruttoreView.vue'
import FontiView from '../src/views/FontiView.vue'
import LettoreView from '../src/views/LettoreView.vue'
import RevisioneView from '../src/views/RevisioneView.vue'
import SchedaView from '../src/views/SchedaView.vue'
import SchedeView from '../src/views/SchedeView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

beforeEach(() => { get.mockReset(); post.mockReset() })

describe('Fonti e corpus', () => {
  it('REQ-UI-01 elenca fonti, versioni ed esito; REQ-QUA-03 mostra gli indicatori', async () => {
    simulaApi(api as never, { 'corpora/': d.page(d.corpora), 'fonti/': d.page(d.fonti), 'versioni/': d.page(d.versioni) })
    const { wrapper } = await monta(FontiView)
    expect(wrapper.text()).toContain('Mezzogiorno')
    expect(wrapper.text()).toContain('Pseudo-Iamsilla, Historia')
    expect(wrapper.text()).toContain('non importata')
    expect(wrapper.find('.tag.riserva').text()).toBe('accettato con riserva')
    await wrapper.find('button').trigger('click')
    const righe = wrapper.findAll('section tbody tr')
    expect(righe).toHaveLength(3)
    expect(righe[0].text()).toContain('0.504')
    expect(righe[1].text()).toContain('0')
    expect(righe[2].text()).toContain('–')
    expect(wrapper.text()).toContain('solo per la pubblicazione')
    expect(wrapper.text()).toContain('Pubblicabile: no')
  })

  it('mostra l\'errore se l\'API non risponde', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(FontiView)
    expect(wrapper.find('.error').text()).toContain('404')
  })
})

describe('Lettore del testo', () => {
  it('REQ-UI-02 REQ-ANA-08 evidenzia le menzioni e ne mostra la provenienza', async () => {
    simulaApi(api as never, { 'versioni/7/testo/': d.testo })
    const { wrapper } = await monta(LettoreView, { version: '7' })
    expect(wrapper.text()).toContain('Documenti mostrati: 1 di 2')
    const persone = wrapper.findAll('article span.m-person')
    expect(persone.map(s => s.text())).toEqual(['Manfredus', 'princeps'])     // la menzione annidata è assorbita
    expect(persone[1].classes()).toContain('m-inferred')
    expect(wrapper.find('article span.m-place').text()).toBe('Luceriam')
    expect(wrapper.find('aside').text()).toContain('Nessuna menzione selezionata')
    await persone[1].trigger('click')
    expect(wrapper.find('aside').text()).toContain('prov-inference')
    expect(wrapper.find('aside').text()).toContain('medium')
  })

  it('ricarica quando cambia la versione', async () => {
    simulaApi(api as never, { 'versioni/7/testo/': d.testo, 'versioni/8/testo/': { documents: [], totale_documenti: 0 } })
    const { wrapper } = await monta(LettoreView, { version: '7' })
    await wrapper.setProps({ version: '8' })
    await flushPromises()
    expect(wrapper.text()).toContain('Documenti mostrati: 0 di 0')
  })

  it('segnala l\'errore', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(LettoreView, { version: '1' })
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})

describe('Schede', () => {
  it('REQ-UI-03 cerca le entità e ne mostra lo stato', async () => {
    simulaApi(api as never, { 'entita/': (p: { q?: string }) => d.page(p.q ? [d.manfredi] : [d.manfredi, d.rinaldo]) })
    const { wrapper } = await monta(SchedeView)
    expect(wrapper.text()).toContain('2 risultati')
    expect(wrapper.text()).toContain('ricondotta')
    expect(wrapper.text()).toContain('esclusa dalle reti')
    expect(wrapper.text()).toContain('non rivista')
    await wrapper.find('input').setValue('Manfr')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('entita/', { q: 'Manfr', kind: 'person' })
    expect(wrapper.text()).toContain('1 risultati')
  })

  it('REQ-UI-03 pagina successiva', async () => {
    simulaApi(api as never, { 'entita/': d.page([d.manfredi], '/api/entita/?page=2') })
    globalThis.fetch = vi.fn().mockResolvedValue({ json: async () => d.page([d.rinaldo]) }) as never
    const { wrapper } = await monta(SchedeView)
    const [, successivi] = wrapper.findAll('button.secondary')
    await successivi.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Rinaldo di Ostia')
  })

  it('REQ-UI-03 REQ-ANA-06 la scheda mostra identificatori e menzioni', async () => {
    const occ = { surface: 'Manfredus', provenance: 'prov-editorial', cert: 'high', fonte: 'Historia', versione: 7, documento: 1, testo: 'Manfredus venit' }
    simulaApi(api as never, { 'entita/12/': d.rinaldo, 'entita/12/menzioni/': d.page([occ]) })
    const { wrapper } = await monta(SchedaView, { id: '12' })
    expect(wrapper.find('h1').text()).toBe('Rinaldo di Ostia')
    expect(wrapper.text()).toContain('ricondotta a')
    expect(wrapper.text()).toContain('ignorato dopo la validazione')
    expect(wrapper.text()).toContain('Menzioni nelle fonti (1)')
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/menzioni/': d.page([]) })
    await wrapper.setProps({ id: '11' })
    await flushPromises()
    expect(wrapper.find('a[href^="https://www.wikidata"]').exists()).toBe(true)
  })

  it('scheda inesistente', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(SchedaView, { id: '1' })
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})

describe('Costruttore di reti', () => {
  const risposte = { 'fonti/': d.page(d.fonti), 'versioni/': d.page(d.versioni), 'specifiche-rete/': d.page([]) }

  it('REQ-UI-04 REQ-ANA-09 crea la specifica, calcola la rete e apre l\'analisi', async () => {
    simulaApi(api as never, risposte)
    post.mockResolvedValueOnce({ id: 5 }).mockResolvedValueOnce({ task: 't', run: 9 })
    const { wrapper, router } = await monta(CostruttoreView, {}, '/costruttore')
    const calcola = wrapper.find('button')
    expect(calcola.attributes('disabled')).toBeDefined()
    await wrapper.find('input[type=checkbox]').setValue(true)
    await wrapper.find('input[required]').setValue('Persone')
    await calcola.trigger('click')
    await flushPromises()
    expect(post).toHaveBeenNthCalledWith(1, 'specifiche-rete/', expect.objectContaining({ name: 'Persone', kinds: ['person'] }))
    expect(post).toHaveBeenNthCalledWith(2, 'specifiche-rete/5/calcola/', { versions: [7] })
    expect(router.currentRoute.value.fullPath).toBe('/analisi/9')
  })

  it('REQ-UI-04 calcolo accodato e specifica esistente', async () => {
    simulaApi(api as never, { ...risposte, 'specifiche-rete/': d.page([{ id: 3, name: 'Esistente' }]) })
    post.mockResolvedValueOnce({ task: 'abc' })
    const { wrapper } = await monta(CostruttoreView, {}, '/costruttore')
    await wrapper.find('select').setValue(3)
    await wrapper.find('input[type=checkbox]').setValue(true)
    await wrapper.find('button').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('specifiche-rete/3/calcola/', { versions: [7] })
    expect(wrapper.text()).toContain('lavoro abc')
  })

  it('REQ-UI-04 REQ-RET-01 co-occorrenza per documento, per le fonti documentarie', async () => {
    simulaApi(api as never, risposte)
    post.mockResolvedValueOnce({ id: 6 }).mockResolvedValueOnce({ task: 't', run: 10 })
    const { wrapper } = await monta(CostruttoreView, {}, '/costruttore')
    const unita = wrapper.findAll('select').find(s => s.html().includes('value="document"'))!
    expect(unita.findAll('option').map(o => o.text())).toEqual(['frase', 'paragrafo', 'documento'])
    await unita.setValue('document')
    await wrapper.find('input[type=checkbox]').setValue(true)
    await wrapper.find('input[required]').setValue('Luoghi per documento')
    await wrapper.find('button').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenNthCalledWith(1, 'specifiche-rete/', expect.objectContaining({ unit: 'document' }))
  })

  it('mostra l\'errore del calcolo', async () => {
    simulaApi(api as never, risposte)
    post.mockRejectedValue(new Error('indicare versioni esistenti'))
    const { wrapper } = await monta(CostruttoreView, {}, '/costruttore')
    await wrapper.find('input[type=checkbox]').setValue(true)
    await wrapper.find('input[required]').setValue('X')
    await wrapper.find('button').trigger('click')
    await flushPromises()
    expect(wrapper.find('.error').text()).toBe('indicare versioni esistenti')
  })

  it('errore di caricamento', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(CostruttoreView, {}, '/costruttore')
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})

describe('Analisi', () => {
  const risposte = { 'reti/': d.page(d.reti), 'reti/2/': d.rete, 'reti/3/': { ...d.rete, id: 3 }, 'entita/': d.page([d.lucera, d.manfredi]) }

  it('REQ-UI-05 REQ-ANA-01 apre la prima rete dal menu e ne mostra parametri e misure', async () => {
    simulaApi(api as never, risposte)
    const { wrapper } = await monta(AnalisiView, { id: '' }, '/analisi')
    expect(get).toHaveBeenCalledWith('reti/2/')
    expect(wrapper.text()).toContain('co-occorrenza nello stesso paragrafo · persona e luogo · solo menzioni marcate nella fonte')
    const opzioni = wrapper.findAll('option').map(o => o.text())
    expect(opzioni[0]).toContain('Persone, per paragrafo (3 nodi, 2 archi)')
    const righe = wrapper.findAll('tbody tr').filter(r => r.find('td').text() !== 'nodi')
    expect(wrapper.text()).toContain('luogo')
    expect(righe.length).toBeGreaterThan(0)
  })

  it('REQ-ANA-01 ordina per misura e seleziona un nodo', async () => {
    simulaApi(api as never, risposte)
    const { wrapper } = await monta(AnalisiView, { id: '2' }, '/analisi/2')
    const tabellaMisure = () => wrapper.findAll('table').find(t => t.find('thead').exists())!
    await tabellaMisure().findAll('th').find(t => t.text().startsWith('forza'))!.trigger('click')
    expect(tabellaMisure().find('tbody tr td').text()).toBe('Manfredi di Svevia')
    await tabellaMisure().findAll('th').find(t => t.text().startsWith('eigenvector'))!.trigger('click')
    await tabellaMisure().findAll('tbody tr')[1].trigger('click')
    expect(wrapper.find('aside').text()).toContain('Galvano Lancia')
    expect(wrapper.find('aside').text()).toContain('Apri la scheda')
  })

  it('REQ-UI-05 cambia rete dal menu e riceve la selezione dal grafo', async () => {
    simulaApi(api as never, risposte)
    const { wrapper, router } = await monta(AnalisiView, { id: '2' }, '/analisi/2')
    await wrapper.find('select').setValue('3')
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/analisi/3')
    await wrapper.setProps({ id: '3' })
    await flushPromises()
    expect(get).toHaveBeenCalledWith('reti/3/')
    wrapper.findComponent({ name: 'GraphCanvas' }).vm.$emit('select', '21')
    await flushPromises()
    expect(wrapper.find('aside').text()).toContain('Lucera')
  })

  it('REQ-ESP-01 collegamenti per esportare la rete', async () => {
    simulaApi(api as never, risposte)
    const { wrapper } = await monta(AnalisiView, { id: '2' }, '/analisi/2')
    const link = wrapper.findAll('.export a').map(a => a.attributes('href'))
    expect(link).toEqual(['graphml', 'gexf', 'csv-nodi', 'csv-archi'].map(f => `/api/reti/2/esporta/?formato=${f}`))
  })

  it('REQ-ANA-04 mappa dei luoghi georeferenziati', async () => {
    simulaApi(api as never, risposte)
    const { wrapper } = await monta(AnalisiView, { id: '2' }, '/analisi/2')
    const mappa = wrapper.findComponent({ name: 'PlacesMap' })
    expect(mappa.props('places')).toEqual([{ id: 21, label: 'Lucera', lat: 41.5, lon: 15.3 }])
  })

  it('nessuna rete calcolata e nessun luogo', async () => {
    simulaApi(api as never, { 'reti/': d.page([]), 'entita/': d.page([]) })
    const { wrapper } = await monta(AnalisiView, {}, '/analisi')
    expect(wrapper.text()).toContain('Nessuna rete calcolata')
    expect(wrapper.text()).toContain('Nessun luogo con coordinate')
  })

  it('errore', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(AnalisiView, {}, '/analisi')
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})

describe('Coda di revisione', () => {
  it('REQ-UI-06 REQ-VAL-D4 decide con motivazione obbligatoria', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
    post.mockResolvedValue({ ...d.anomalie[0], decision: 'rifiutare', decision_status: 'rivista' })
    const { wrapper } = await monta(RevisioneView)
    expect(get).toHaveBeenCalledWith('anomalie/', expect.objectContaining({ decision_status: 'automatica, non rivista', attiva: 'true' }))
    expect(wrapper.text()).toContain('1 anomalie')
    await wrapper.findAll('button').find(b => b.text() === 'Decidi')!.trigger('click')
    expect(wrapper.find('input[required]').exists()).toBe(true)
    await wrapper.findAll('select').at(-1)!.setValue('rifiutare')
    await wrapper.find('input[required]').setValue('Marcatura errata')
    await wrapper.findAll('form').at(-1)!.trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('anomalie/1/decide/', { decision: 'rifiutare', reason: 'Marcatura errata' })
    expect(wrapper.text()).toContain('rivista')
    expect(wrapper.find('input[required]').exists()).toBe(false)
  })

  it('REQ-VAL-D6 filtra la coda e annulla una decisione', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie, '/api/anomalie/?page=2'), 'controlli/': d.page(d.controlli) })
    globalThis.fetch = vi.fn().mockResolvedValue({ json: async () => d.page([]) }) as never
    const { wrapper } = await monta(RevisioneView)
    await wrapper.findAll('select')[0].setValue('alta')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('anomalie/', expect.objectContaining({ severity: 'alta' }))
    await wrapper.findAll('button').find(b => b.text() === 'Decidi')!.trigger('click')
    await wrapper.findAll('button').find(b => b.text() === 'Annulla')!.trigger('click')
    expect(wrapper.find('input[required]').exists()).toBe(false)
    await wrapper.findAll('button').find(b => b.text() === 'Successive')!.trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('0 anomalie')
  })

  it('mostra l\'errore della decisione', async () => {
    simulaApi(api as never, { 'anomalie/': d.page(d.anomalie), 'controlli/': d.page(d.controlli) })
    post.mockRejectedValue(new Error('la motivazione è obbligatoria'))
    const { wrapper } = await monta(RevisioneView)
    await wrapper.findAll('button').find(b => b.text() === 'Decidi')!.trigger('click')
    await wrapper.find('input[required]').setValue(' ')
    await wrapper.findAll('form').at(-1)!.trigger('submit')
    await flushPromises()
    expect(wrapper.find('.error').text()).toContain('obbligatoria')
  })

  it('errore di caricamento', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(RevisioneView)
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})

describe('Amministrazione', () => {
  it('REQ-UI-07 REQ-NF-01 REQ-NF-02 mostra attribuzione e moduli con riferimenti', async () => {
    simulaApi(api as never, { 'progetto/': d.progetto })
    const { wrapper } = await monta(AmministrazioneView)
    expect(wrapper.text()).toContain('Alessandro De Troia')
    expect(wrapper.text()).toContain('0009-0004-0661-6516')
    expect(wrapper.text()).toContain('Bradley e Short 2005')
    expect(wrapper.find('a[href="/admin/"]').exists()).toBe(true)
  })

  it('errore', async () => {
    simulaApi(api as never, {})
    const { wrapper } = await monta(AmministrazioneView)
    expect(wrapper.find('.error').exists()).toBe(true)
  })
})
