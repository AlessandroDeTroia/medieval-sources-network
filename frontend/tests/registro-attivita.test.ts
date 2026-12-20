// Registro delle attività, interruzione di qualsiasi lavoro e «Ferma tutto» (REQ-UI-31).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import * as att from '../src/attivita'
import RegistroAttivita from '../src/components/RegistroAttivita.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const adesso = new Date().toISOString()
const voce = (o: Partial<api.Attivita>): api.Attivita => ({ id: 1, tipo: 'importazione', titolo: 'Importazione di «Registri IV»',
  oggetto: 'edizione:4', collegamento: '/amministrazione?scheda=edizioni', stato: 'in corso', esito: '', avviata_da: 'admin',
  task_id: 't1', creata_il: adesso, iniziata_il: adesso, finita_il: null, senza_notizie: false, avanzamento: null,
  interrompibile: true, ...o })
const CONTI = { 'in coda': 8, 'in corso': 2, 'senza notizie': 5, finita: 40, interrotta: 1, errore: 3 }
function registro(o: Partial<api.RegistroAttivita> = {}): api.RegistroAttivita {
  return { conti: { ...CONTI }, tipi: { importazione: 12, arricchimento: 3 }, totale: 15, pagina: 1, per_pagina: 2,
    attivita: [voce({}), voce({ id: 2, tipo: 'arricchimento', titolo: 'Arricchimento: confronto', task_id: 't2', collegamento: '',
      avviata_da: null, avanzamento: { quota: .3, fase: 'giudizio', passi: [], trascorsi_s: 60, restano_s: 140, interruzione_chiesta: true } })], ...o }
}

beforeEach(() => { get.mockReset(); post.mockReset(); azzeraSessione(); att.fermaAttivita() })
afterEach(() => { att.fermaAttivita(); vi.useRealTimers() })

describe('Registro delle attività', () => {
  it('REQ-UI-31 conteggi, filtri per stato e tipo, pagine', async () => {
    get.mockImplementation(async () => registro())
    const { wrapper } = await monta(RegistroAttivita)
    await flushPromises()
    const chip = wrapper.findAll('.stati .chip')
    expect(chip.map(b => b.text())).toEqual(['Attive 15', 'In corso 2', 'In coda 8', 'Senza notizie 5', 'Finite 40',
      'Interrotte 1', 'Errori 3', 'Tutte 59'])
    expect(chip[0].attributes('aria-pressed')).toBe('true')
    expect(get).toHaveBeenLastCalledWith('attivita/registro/', { stato: 'attive' })
    const righe = wrapper.findAll('.voci li')
    expect(righe[0].find('a').attributes('href')).toBe('/amministrazione?scheda=edizioni')
    expect(righe[1].text()).toContain('automatica')
    expect(righe[1].find('.subito').exists()).toBe(true)                            // interruzione chiesta, non ancora ferma
    await chip[3].trigger('click'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('attivita/registro/', { stato: 'senza notizie' })
    await wrapper.find('select').setValue('importazione'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('attivita/registro/', { stato: 'senza notizie', tipo: 'importazione' })
    expect(wrapper.find('.pagine').text()).toContain('pagina 1 di 8')
    await wrapper.findAll('.pagine button')[1].trigger('click'); await flushPromises()
    expect(get).toHaveBeenLastCalledWith('attivita/registro/', { stato: 'senza notizie', tipo: 'importazione', pagina: '2' })
    await wrapper.findAll('.pagine button')[0].trigger('click'); await flushPromises()
    get.mockResolvedValueOnce(registro({ attivita: [], totale: 0, conti: {} }))
    await chip[6].trigger('click'); await flushPromises()
    expect(wrapper.find('.vuoto').text()).toBe('Nessuna attività con stato «errori».')
    expect(wrapper.find('.reset').exists()).toBe(false)
    get.mockResolvedValueOnce(registro({ attivita: [] }))
    await chip[7].trigger('click'); await flushPromises()
    expect(wrapper.find('.vuoto').text()).toBe('Nessuna attività.')
    get.mockRejectedValueOnce(new Error('403'))
    await wrapper.find('.testa button').trigger('click'); await flushPromises()
    expect(wrapper.find('.error').text()).toBe('403')
    wrapper.unmount()
  })

  it('REQ-UI-31 si ferma una riga, anche subito, e si ferma tutto con conferma', async () => {
    get.mockImplementation(async (path: string) => (path === 'attivita/' ? { in_corso: 0, attivita: [] } : registro()))
    const { wrapper } = await monta(RegistroAttivita)
    await flushPromises()
    post.mockResolvedValue({})
    await wrapper.find('.voci li button.ferma').trigger('click')
    await wrapper.find('.voci li .conferma button.critico').trigger('click'); await flushPromises()
    expect(post).toHaveBeenCalledWith('attivita/1/interrompi/', {})
    await wrapper.findAll('.voci li')[1].find('.subito').trigger('click'); await flushPromises()
    expect(post).toHaveBeenCalledWith('attivita/2/interrompi/', { subito: true })
    post.mockRejectedValueOnce(new Error('già finita'))
    await wrapper.findAll('.voci li')[1].find('.subito').trigger('click'); await flushPromises()
    expect(wrapper.find('.error').text()).toBe('già finita')

    const reset = wrapper.find('.reset button.critico')
    expect(reset.text()).toBe('Ferma tutto (15)')
    await reset.trigger('click')
    expect(wrapper.find('.reset .conferma').text()).toContain('8 in coda non partiranno, 2 in corso si interrompono')
    await wrapper.find('.reset .conferma button.secondary').trigger('click')
    expect(wrapper.find('.reset .conferma').exists()).toBe(false)
    await wrapper.find('.reset button.critico').trigger('click')
    post.mockResolvedValueOnce({ annullate_in_coda: 8, interrotte_in_corso: 2, chiuse_senza_notizie: 5, arricchimenti_chiusi: 0,
      messaggi_tolti_dalla_coda: 6 })
    await wrapper.find('.reset .conferma button.critico').trigger('click'); await flushPromises()
    expect(post).toHaveBeenLastCalledWith('attivita/ferma-tutto/', {})
    expect(wrapper.find('.ok').text()).toBe('Fatto: 8 in coda annullate, 2 in corso interrotte, 5 senza notizie chiuse, 6 lavori tolti dalla coda.')
    post.mockResolvedValueOnce({ annullate_in_coda: 0, interrotte_in_corso: 0, chiuse_senza_notizie: 0, arricchimenti_chiusi: 0,
      messaggi_tolti_dalla_coda: null })
    await wrapper.find('.reset button.critico').trigger('click')
    await wrapper.find('.reset .conferma button.critico').trigger('click'); await flushPromises()
    expect(wrapper.find('.ok').text()).toBe('Fatto: 0 in coda annullate, 0 in corso interrotte, 0 senza notizie chiuse.')
    post.mockRejectedValueOnce(new Error('broker'))
    await wrapper.find('.reset button.critico').trigger('click')
    await wrapper.find('.reset .conferma button.critico').trigger('click'); await flushPromises()
    expect(wrapper.find('.error').text()).toBe('broker')
    wrapper.unmount()
  })

  it('REQ-UI-31 si aggiorna da solo e solo a pagina visibile', async () => {
    vi.useFakeTimers()
    get.mockImplementation(async () => registro())
    const { wrapper } = await monta(RegistroAttivita)
    const prima = get.mock.calls.length
    await vi.advanceTimersByTimeAsync(5000)
    expect(get.mock.calls.length).toBe(prima + 1)
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true })
    await vi.advanceTimersByTimeAsync(5000)
    expect(get.mock.calls.length).toBe(prima + 1)
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => false })
    wrapper.unmount()
    await vi.advanceTimersByTimeAsync(5000)
    expect(get.mock.calls.length).toBe(prima + 1)
  })

  it('REQ-UI-31 scheda «Attività» solo per gli amministratori', async () => {
    get.mockImplementation(async (path: string) => (path === 'attivita/registro/' ? registro() : path === 'progetto/' ? {} : []))
    const ospite = await monta(AmministrazioneView, {}, '/amministrazione?scheda=attivita')
    expect(ospite.wrapper.text()).not.toContain('Registro delle attività')
    ospite.wrapper.unmount()
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const { wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=attivita')
    await flushPromises()
    expect(wrapper.find('#titolo-registro').text()).toBe('Registro delle attività')
    wrapper.unmount()
  })

  it('REQ-UI-29 il numero delle attività in corso sulla scheda «Attività», come per le proposte', async () => {
    get.mockImplementation(async (path: string) => (path === 'attivita/registro/' ? registro() : path === 'progetto/' ? {} : []))
    sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
    const { wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=panoramica')
    const scheda = () => wrapper.findAll('[role="tab"]').find(t => t.text().startsWith('Attività'))!
    att.inCorso.value = 0
    await flushPromises()
    expect(scheda().find('.contatore-scheda').exists()).toBe(false)
    expect(scheda().attributes('title')).toBe('Attività')
    att.inCorso.value = 3
    await flushPromises()
    expect(scheda().find('.contatore-scheda [aria-hidden="true"]').text()).toBe('3')
    expect(scheda().find('.sr-only').text()).toBe(', 3 attività in coda o in corso')
    expect(scheda().attributes('title')).toBe('Attività: 3 attività in coda o in corso')
    att.inCorso.value = 1
    await flushPromises()
    expect(scheda().attributes('title')).toBe('Attività: una attività in coda o in corso')
    att.inCorso.value = 120
    await flushPromises()
    expect(scheda().find('.contatore-scheda [aria-hidden="true"]').text()).toBe('99+')
    wrapper.unmount()
    sessione.value = { autenticato: true, utente: 'studioso', amministratore: false, accesso_riservato: false }
    const altro = await monta(AmministrazioneView, {}, '/amministrazione')
    expect(altro.wrapper.findAll('.contatore-scheda')).toHaveLength(0)       // chi non amministra non vede numeri
    att.inCorso.value = 0
    altro.wrapper.unmount()
  })
})
