// Etichette leggibili per tipi, identificatori e attributi delle schede.
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { SCHEMA_ID, TIPO_ENTITA, attributi, valoreId } from '../src/etichette'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

vi.mock('../src/api', async (orig) => ({ ...(await orig<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn() }))
const api = await import('../src/api')

describe('Etichette', () => {
  it('REQ-UI-03 tipi di entità, schemi e valori degli identificatori', () => {
    expect(TIPO_ENTITA.place).toBe('luogo')
    expect(SCHEMA_ID.source).toBe('nella fonte')
    expect(valoreId('wikidata', 'https://www.wikidata.org/wiki/Q1775978')).toBe('Q1775978')
    expect(valoreId('geonames', 'https://sws.geonames.org/3174379/')).toBe('3174379')
    expect(valoreId('source', 'pseudo-iamsilla#luogo-130')).toBe('luogo-130')
    expect(valoreId('viaf', '12345')).toBe('12345')
  })

  it('REQ-UI-03 attributi in parole', () => {
    expect(attributi({ escluso_dalle_reti: true, ruoli: ['giustiziere', 'secreto'], altro_campo: false, dati: { a: 1 }, n: 3 })).toEqual([
      ['esclusa dalle reti', 'sì'], ['ruoli', 'giustiziere, secreto'], ['altro campo', 'no'], ['dati', '{"a":1}'], ['n', '3'],
    ])
    expect(attributi(null)).toEqual([])
  })

  it('REQ-UI-03 la scheda mostra tipo, identificatori e attributi leggibili', async () => {
    simulaApi(api as never, { 'entita/11/': { ...d.manfredi, attrs: { categoria: 'sovrano', forme: ['Manfredus'], chiave: 'x' } }, 'entita/11/profilo/': d.profilo, 'entita/11/menzioni/': d.page([]) })
    const SchedaView = (await import('../src/views/SchedaView.vue')).default
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11?vista=archivi')
    await flushPromises()
    expect(wrapper.find('.sotto').text()).toContain('persona')
    expect(wrapper.find('.sotto').text()).toContain('scheda 11')
    expect(wrapper.find('.identificatori').text()).toContain('Wikidata')
    expect(wrapper.find('.identificatori a').text()).toBe('Q1')
    expect(wrapper.find('details').text()).toContain('persona-1')
    await wrapper.vm.$router.replace({ query: {} }); await flushPromises()
    expect(wrapper.find('dl.attributi').text()).toContain('categoria')
    expect(wrapper.find('dl.attributi').text()).not.toContain('chiave')               // campi interni nascosti
  })
})
