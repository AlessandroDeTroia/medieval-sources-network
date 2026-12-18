// Date scritte nei passi e non marcate: si leggono nel contesto e si decidono con una motivazione (REQ-ARR-32).
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import DateNelTesto from '../src/components/DateNelTesto.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>

const DATA: api.DataNelTesto = {
  id: 7, segmento: 3, documento: { id: 1, xml_id: 'd1', titolo: 'Privilegio', fonte: 'prova', versione: 1, dal: null, al: null },
  fonte_titolo: 'Cronaca di prova', start: 10, end: 40, testo: 'anno Domini MCCLXVI, indictione nona',
  contesto: { prima: 'Datum … ', data: 'anno Domini MCCLXVI, indictione nona', dopo: ' apud Fogiam' },
  not_before: '1266-01-01', not_after: '1266-12-31', precisione: 'anno', certezza: 'high', metodo: 'rfm.date_nel_testo 0.1',
  evidenza: { indizione: { citata: 9, stile: 'bizantina', attesa: 9, concorda: true }, calendario: 'giuliano, anno come nel testo' },
  resp: 'non-marcati 0.1', stato: 'proposta', motivazione: '', decisa_da: null, decisa_il: null, creata_il: '2026-12-18T10:00:00Z',
}
const ADMIN = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
beforeEach(() => {
  get.mockReset(); post.mockReset(); azzeraSessione(); sessione.value = { ...ADMIN }
  get.mockImplementation(async (path: string) => {
    if (path === 'date-nel-testo/') return { count: 1, next: null, previous: null, results: [DATA] }
    throw new Error(`404 – ${path}`)
  })
  post.mockResolvedValue({ ...DATA, stato: 'accettata' })
})

describe('Date nel testo', () => {
  it('REQ-ARR-32 mostra il passo con la data evidenziata e l\'indizione che concorda', async () => {
    const { wrapper } = await monta(DateNelTesto)
    expect(get).toHaveBeenCalledWith('date-nel-testo/', { stato: 'proposta' })
    expect(wrapper.find('mark').text()).toBe('anno Domini MCCLXVI, indictione nona')
    expect(wrapper.text()).toContain('1266-01-01 – 1266-12-31')
    expect(wrapper.text()).toContain('certezza alta · indizione 9 concorda')
  })

  it('REQ-ARR-32 senza motivazione non decide; con la motivazione accetta', async () => {
    const { wrapper } = await monta(DateNelTesto)
    await wrapper.findAll('button').find(b => b.text() === 'Accetta')!.trigger('click')
    expect(post).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Serve una motivazione.')
    await wrapper.find('input[aria-label="Motivazione per la data 7"]').setValue('datatio del privilegio')
    await wrapper.findAll('button').find(b => b.text() === 'Accetta')!.trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('date-nel-testo/7/decidi/', { esito: 'accettata', motivazione: 'datatio del privilegio' })
  })

  it('REQ-ARR-32 chi non è amministratore vede le date ma non decide', async () => {
    sessione.value = { ...ADMIN, amministratore: false }
    const { wrapper } = await monta(DateNelTesto)
    expect(wrapper.find('mark').exists()).toBe(true)
    expect(wrapper.findAll('button').some(b => b.text() === 'Accetta')).toBe(false)
  })
})
