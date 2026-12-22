// Chiavi dell'API pubblica (REQ-NF-15): rilascio a un responsabile, chiave mostrata una volta, revoca e cancellazione.
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import ChiaviApi from '../src/components/ChiaviApi.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const elimina = api.elimina as unknown as ReturnType<typeof vi.fn>
const CHIAVE = 'msn_abcdefghijklmnopqrstuvwxyz0123456789ABCDEFG'
const riga = (d = {}) => ({ id: 7, indizio: 'msn_…DEFG', responsabile: 'Ada Prova', indirizzo: 'ada@example.org', uso: 'Tesi',
  scade_il: null, stato: 'attiva', creata_da: 'admin', creata_il: '2026-12-22T10:00:00Z', revocata_da: null, revocata_il: null,
  ultimo_uso: null, oggi: 1200, limiti: { al_minuto: 60, al_giorno: 5000 }, ...d })
const elenco = (...chiavi: unknown[]) => ({ predefiniti: { al_minuto: 60, al_giorno: 5000 }, chiavi })
const bottone = (w: Awaited<ReturnType<typeof monta>>['wrapper'], t: string) => w.findAll('button').find(b => b.text() === t)!

beforeEach(() => {
  get.mockReset(); post.mockReset(); elimina.mockReset(); azzeraSessione()
  sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
})

describe('Chiavi API (REQ-NF-15)', () => {
  it('REQ-NF-15 servono nome e indirizzo; la chiave intera si vede solo appena rilasciata', async () => {
    get.mockResolvedValueOnce(elenco())
    const { wrapper } = await monta(ChiaviApi)
    expect(wrapper.text()).toContain('Nessuna chiave rilasciata')
    const invia = bottone(wrapper, 'Rilascia la chiave')
    await wrapper.find('[name="responsabile"]').setValue('Ada Prova')
    expect(invia.attributes('disabled')).toBeDefined()
    await wrapper.find('[name="indirizzo"]').setValue('ada@example.org')
    expect(invia.attributes('disabled')).toBeUndefined()
    await wrapper.find('[name="limite_giorno"]').setValue('800')
    post.mockResolvedValueOnce({ ...riga(), chiave: CHIAVE })
    get.mockResolvedValue(elenco(riga()))
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('chiavi-api/', { responsabile: 'Ada Prova', indirizzo: 'ada@example.org', limite_giorno: 800 })
    expect(wrapper.find('.valore code').text()).toBe(CHIAVE)
    const writeText = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error('no'))
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    await bottone(wrapper, 'Copia').trigger('click')
    await flushPromises()
    expect(writeText).toHaveBeenCalledWith(CHIAVE)
    expect(wrapper.text()).toContain('Chiave copiata.')
    await bottone(wrapper, 'Copia').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Copia non riuscita')
    vi.unstubAllGlobals()
    await bottone(wrapper, 'Ho copiato la chiave').trigger('click')
    expect(wrapper.html()).not.toContain(CHIAVE)
    expect(wrapper.find('.elenco').text()).toContain('msn_…DEFG')
    expect(wrapper.find('.elenco').text()).toMatch(/Oggi 1\.?200 richieste su 5\.?000/)
    expect(wrapper.find('.elenco').text()).toContain('mai usata')
  })

  it('REQ-NF-15 revoca e cancellazione chiedono conferma; gli errori si leggono', async () => {
    get.mockResolvedValueOnce(elenco(riga()))
    const { wrapper } = await monta(ChiaviApi)
    await bottone(wrapper, 'Revoca').trigger('click')
    expect(post).not.toHaveBeenCalled()
    await bottone(wrapper, 'Annulla').trigger('click')
    await bottone(wrapper, 'Revoca').trigger('click')
    post.mockRejectedValueOnce(new Error('rete assente'))
    await bottone(wrapper, 'Conferma la revoca').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').text()).toBe('rete assente')
    post.mockResolvedValueOnce({})
    get.mockResolvedValueOnce(elenco(riga({ stato: 'revocata', revocata_da: 'admin', revocata_il: '2026-12-23T10:00:00Z',
      scade_il: '2027-01-31', ultimo_uso: '2026-12-22T12:00:00Z' })))
    await bottone(wrapper, 'Conferma la revoca').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('chiavi-api/7/revoca/', {})
    expect(wrapper.find('.elenco').text()).toContain('revocata il')
    expect(wrapper.find('.elenco').text()).toContain('vale fino al')
    expect(wrapper.find('.elenco').text()).toContain('ultimo uso')
    await bottone(wrapper, 'Cancella').trigger('click')
    get.mockResolvedValueOnce(elenco())
    await bottone(wrapper, 'Conferma la cancellazione').trigger('click')
    await flushPromises()
    expect(elimina).toHaveBeenCalledWith('chiavi-api/7/')
    expect(wrapper.text()).toContain('Nessuna chiave rilasciata')
  })

  it('REQ-NF-15 la scheda «Chiavi API» la vedono solo gli amministratori', async () => {
    get.mockImplementation(async (p: string) => p === 'chiavi-api/' ? elenco(riga()) : p === 'proposte/da-decidere/'
      ? { schede: 0, citazioni: 0, date: 0, totale: 0 } : [])
    const { wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=api')
    await flushPromises()
    expect(wrapper.find('#linguetta-api').attributes('aria-selected')).toBe('true')
    expect(wrapper.find('.chiavi-api').exists()).toBe(true)
    sessione.value = { autenticato: true, utente: 'studioso', amministratore: false, accesso_riservato: false }
    get.mockClear()
    const studioso = (await monta(AmministrazioneView, {}, '/amministrazione?scheda=api')).wrapper
    await flushPromises()
    expect(studioso.find('#linguetta-api').exists()).toBe(false)
    expect(studioso.find('.chiavi-api').exists()).toBe(false)
    expect(get).not.toHaveBeenCalledWith('chiavi-api/')
  })
})
