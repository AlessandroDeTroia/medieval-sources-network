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
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/menzioni/': d.page([]), 'entita/21/': { ...d.lucera, attrs: {} }, 'entita/21/menzioni/': d.page([]) })
    const SchedaView = (await import('../src/views/SchedaView.vue')).default
    const { wrapper } = await monta(SchedaView, { id: '11' })
    await flushPromises()
    expect(wrapper.text()).toContain('persona · scheda 11')
    expect(wrapper.text()).toContain('nella fonte: persona-1')
    expect(wrapper.find('a[href="https://www.wikidata.org/wiki/Q1"]').text()).toBe('Q1')
    expect(wrapper.find('dl.attributi').text()).toContain('categoria')
    const luogo = await monta(SchedaView, { id: '21' })
    expect(luogo.wrapper.text()).toContain('Nessun attributo oltre al nome.')
    expect(luogo.wrapper.text()).toContain('Coordinate: 41.5, 15.3')
  })
})
