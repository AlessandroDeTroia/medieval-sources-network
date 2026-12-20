// La chiave per le proposte verso Textor (REQ-CON-12): inserita come una password, mai riletta, verificata su Textor.
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import TextorChiave from '../src/components/TextorChiave.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import AmministrazioneView from '../src/views/AmministrazioneView.vue'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const elimina = api.elimina as unknown as ReturnType<typeof vi.fn>
const CHIAVE = 'txp_4b7e1c9d2a6f8e03b5c1d7a9e2f4f3a9'
const VUOTA = { servizio: 'textor', cifratura: 'derivata', configurata: false }
const SALVATA = { servizio: 'textor', cifratura: 'derivata', configurata: true, leggibile: true, indizio: 'txp_…f3a9',
  salvata_da: 'admin', salvata_il: '2026-12-19T10:00:00Z', verificata_il: null, esito_verifica: '', messaggio_verifica: '' }
const bottone = (w: Awaited<ReturnType<typeof monta>>['wrapper'], t: string) => w.findAll('button').find(b => b.text() === t)!

beforeEach(() => {
  get.mockReset(); post.mockReset(); elimina.mockReset(); azzeraSessione()
  sessione.value = { autenticato: true, utente: 'admin', amministratore: true, accesso_riservato: false }
})

describe('Chiave di Textor (REQ-CON-12)', () => {
  it('REQ-CON-12 si inserisce come una password; salvata, se ne vede solo l\'indizio e il campo si svuota', async () => {
    get.mockResolvedValue({ ...VUOTA })
    post.mockResolvedValue({ ...SALVATA, avvisi: [] })
    const { wrapper } = await monta(TextorChiave)
    expect(get).toHaveBeenCalledWith('textor/chiave/')
    expect(wrapper.find('dd').text()).toBe('nessuna')
    const campo = wrapper.find('input[name="chiave-textor"]')
    expect(campo.attributes('type')).toBe('password')
    expect(campo.attributes('autocomplete')).toBe('new-password')
    expect(wrapper.text()).toContain('ricavata dalla DJANGO_SECRET_KEY')
    expect(bottone(wrapper, 'Salva la chiave').attributes('disabled')).toBeDefined()
    await campo.setValue(CHIAVE)
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('textor/chiave/', { chiave: CHIAVE })
    expect(wrapper.find('code').text()).toBe('txp_…f3a9')
    expect(wrapper.text()).toContain('salvata da admin')
    expect(wrapper.text()).not.toContain(CHIAVE)
    expect(wrapper.find('input[name="chiave-textor"]').exists()).toBe(false)   // il modulo si chiude: c'è una chiave
    expect(wrapper.find('[role="status"]').text()).toContain('solo l\'indizio')
    expect(wrapper.text()).toContain('non ancora fatta')
  })

  it('REQ-CON-12 la verifica mostra l\'esito con la spiegazione di Textor; si sostituisce e si toglie', async () => {
    get.mockResolvedValue({ ...SALVATA })
    const { wrapper } = await monta(TextorChiave)
    post.mockResolvedValueOnce({ ...SALVATA, verificata_il: '2026-12-19T11:00:00Z', esito_verifica: 'non abilitata',
      messaggio_verifica: 'Textor riconosce la chiave ma non la accetta (403…). Textor: «Chiave scaduta.»' })
    await bottone(wrapper, 'Verifica su Textor').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('textor/chiave/verifica/', {})
    expect(wrapper.find('.esito').text()).toBe('non accettata (403)')
    expect(wrapper.find('.messaggio').text()).toContain('«Chiave scaduta.»')
    expect(wrapper.find('.messaggio').classes()).toContain('error')

    // sostituire: si apre il campo, gli avvisi del server si leggono
    await bottone(wrapper, 'Sostituisci').trigger('click')
    expect(wrapper.find('label').text()).toContain('Nuova chiave')
    post.mockResolvedValueOnce({ ...SALVATA, indizio: '…1234', avvisi: ['Le chiavi di Textor cominciano di solito con «txp_»'] })
    await wrapper.find('input[name="chiave-textor"]').setValue('altra-chiave-1234')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.find('.avvisi').text()).toContain('txp_')
    expect(wrapper.find('.esito').exists()).toBe(false)                     // la verifica va rifatta

    // un errore del server si legge e il campo si svuota comunque
    await bottone(wrapper, 'Sostituisci').trigger('click')
    post.mockRejectedValueOnce(new Error('La chiave contiene spazi o caratteri non ammessi'))
    await wrapper.find('input[name="chiave-textor"]').setValue('con spazi dentro 12')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').text()).toContain('spazi')
    expect((wrapper.find('input[name="chiave-textor"]').element as HTMLInputElement).value).toBe('')
    await bottone(wrapper, 'Annulla').trigger('click')

    // togliere chiede conferma
    await bottone(wrapper, 'Togli').trigger('click')
    expect(elimina).not.toHaveBeenCalled()
    get.mockResolvedValue({ ...VUOTA })
    await bottone(wrapper, 'Conferma: togli la chiave').trigger('click')
    await flushPromises()
    expect(elimina).toHaveBeenCalledWith('textor/chiave/')
    expect(wrapper.find('[role="status"]').text()).toBe('Chiave tolta.')
    expect(wrapper.find('input[name="chiave-textor"]').exists()).toBe(true)
  })

  it('REQ-CON-12 chiave illeggibile dopo un cambio della cifratura; cifratura dedicata; errore di caricamento', async () => {
    get.mockResolvedValue({ ...SALVATA, cifratura: 'dedicata', leggibile: false })
    const { wrapper } = await monta(TextorChiave)
    expect(wrapper.find('[role="alert"]').text()).toContain('Va inserita di nuovo')
    expect(wrapper.text()).toContain('chiave dedicata del server')
    get.mockRejectedValue(new Error('403 Forbidden – /api/textor/chiave/'))
    const rotto = (await monta(TextorChiave)).wrapper
    expect(rotto.find('[role="alert"]').text()).toContain('403')
  })

  it('REQ-CON-12 la chiave sta nel connettore «textor» dei Moduli, facoltativa e solo per gli amministratori', async () => {
    const MODULI = [
      { tipo: 'connector', nome: 'textor', versione: '0.2.0', descrizione: 'Edizioni TEI di Textor', documentazione: '', riferimenti: [], opzioni: [] },
      { tipo: 'connector', nome: 'mezzogiorno', versione: '0.1.0', descrizione: 'Altro portale', documentazione: '', riferimenti: [], opzioni: [] },
    ]
    get.mockImplementation(async (p: string) => p === 'textor/chiave/' ? { ...VUOTA } : p === 'moduli/' ? MODULI
      : p === 'proposte/da-decidere/' ? { schede: 0, citazioni: 0, date: 0, totale: 0 } : [])
    // la chiave sta nel connettore; la scheda «Verso Textor» è per scegliere e inviare le proposte (REQ-CON-11)
    const { wrapper } = await monta(AmministrazioneView, {}, '/amministrazione?scheda=moduli&modulo=connector/textor')
    await flushPromises()
    expect(wrapper.find('#linguetta-moduli').attributes('aria-selected')).toBe('true')
    expect(wrapper.find('#modulo-connector-textor .textor-chiave').exists()).toBe(true)
    expect(wrapper.find('.textor-chiave h4').text()).toContain('facoltativa')
    expect(wrapper.findAll('.riga')[0].find('[title="Chiave facoltativa per le proposte"]').exists()).toBe(true)
    // gli altri connettori non hanno la chiave
    await wrapper.findAll('.riga')[1].trigger('click')
    expect(wrapper.find('.textor-chiave').exists()).toBe(false)
    // chi non amministra vede il connettore, non la chiave, e la chiave non si chiede al server
    sessione.value = { autenticato: true, utente: 'studioso', amministratore: false, accesso_riservato: false }
    get.mockClear()
    const studioso = (await monta(AmministrazioneView, {}, '/amministrazione?scheda=moduli&modulo=connector/textor')).wrapper
    await flushPromises()
    expect(studioso.find('#modulo-connector-textor').exists()).toBe(true)
    expect(studioso.find('#linguetta-textor').exists()).toBe(false)
    expect(studioso.find('.textor-chiave').exists()).toBe(false)
    expect(studioso.find('[title="Chiave facoltativa per le proposte"]').exists()).toBe(false)
    expect(get).not.toHaveBeenCalledWith('textor/chiave/')
  })
})
