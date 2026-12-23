// Ordine degli archivi esterni in Arricchimenti e nella scheda (REQ-ARR-35).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516).
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import GerarchiaArchivi from '../src/components/GerarchiaArchivi.vue'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const NS = { archivio: 'norman-sicily', nome: 'Norman Sicily Project', persone: 42 }
const WD = { archivio: 'wikidata', nome: 'Wikidata', persone: 1200 }
let stato: api.GerarchiaArchivi
beforeEach(() => {
  get.mockReset(); post.mockReset()
  stato = { archivi: [NS, WD], discordi: 3, predefinito: ['norman-sicily', 'wikidata'], aggiornata_da: null, aggiornata_il: null }
  get.mockImplementation(async () => structuredClone(stato))
})
const nomi = (w: Awaited<ReturnType<typeof monta>>['wrapper']) => w.findAll('li strong').map(x => x.text())

describe('Ordine degli archivi esterni', () => {
  it('REQ-ARR-35 si sposta con le frecce, vale quando si salva e si può annullare', async () => {
    const { wrapper } = await monta(GerarchiaArchivi)
    expect(nomi(wrapper)).toEqual(['Norman Sicily Project', 'Wikidata'])
    expect(wrapper.text()).toContain('date per 1200 persone')
    expect(wrapper.text()).toContain('3 persone con date che non concordano.')
    expect(wrapper.find('.azioni').exists()).toBe(false)
    const su = () => wrapper.find('button[aria-label="Più importante: Wikidata"]')
    await su().trigger('click')
    expect(nomi(wrapper)).toEqual(['Wikidata', 'Norman Sicily Project'])
    await wrapper.find('.azioni .secondary').trigger('click')
    expect(nomi(wrapper)).toEqual(['Norman Sicily Project', 'Wikidata'])
    expect(post).not.toHaveBeenCalled()
    await su().trigger('click')
    post.mockImplementation(async () => { stato = { ...stato, archivi: [WD, NS], aggiornata_da: 'admin', aggiornata_il: '2026-12-23T15:00:00Z' } })
    await wrapper.find('.azioni button').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('moduli/rule/gerarchia-archivi/', { ordine: ['wikidata', 'norman-sicily'] })
    expect(wrapper.find('[role="status"]').text()).toContain('Ordine salvato')
    expect(wrapper.text()).toContain('Ultima modifica: admin')
  })

  it('REQ-ARR-35 un archivio mai letto lo dice; un errore resta nel riquadro e l\'ordine scelto non si perde', async () => {
    stato = { ...stato, archivi: [{ ...NS, persone: 0 }, WD], discordi: 0 }
    const { wrapper } = await monta(GerarchiaArchivi)
    expect(wrapper.findAll('li')[0].text()).toContain('nessuna data letta: per ora non conta')
    expect(wrapper.text()).toContain('nessuna persona ha date che non concordano')
    post.mockRejectedValue(new Error('solo un amministratore'))
    await wrapper.find('button[aria-label="Meno importante: Norman Sicily Project"]').trigger('click')
    await wrapper.find('.azioni button').trigger('click')
    await flushPromises()
    expect(wrapper.find('.error').text()).toBe('solo un amministratore')
    expect(nomi(wrapper)).toEqual(['Wikidata', 'Norman Sicily Project'])
  })
})
