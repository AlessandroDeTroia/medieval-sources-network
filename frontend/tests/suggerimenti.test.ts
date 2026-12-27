// Suggerimenti (REQ-UI-67): modulo pubblico con la prova antispam, e lettura in Amministrazione.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { createHash } from 'node:crypto'
import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), modifica: vi.fn(), elimina: vi.fn(),
}))
import * as api from '../src/api'
import { esadecimale, risolvi, sha256Breve } from '../src/antispam'
import SuggerimentiRicevuti from '../src/components/SuggerimentiRicevuti.vue'
import { azzeraSessione, sessione } from '../src/sessione'
import SuggerimentiView from '../src/views/SuggerimentiView.vue'
import { monta } from './aiuti'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const post = api.post as unknown as ReturnType<typeof vi.fn>
const modifica = api.modifica as unknown as ReturnType<typeof vi.fn>
const elimina = api.elimina as unknown as ReturnType<typeof vi.fn>
const sha = (s: string) => createHash('sha256').update(s).digest('hex')
const PROVA = { sale: 'ab12', impronta: sha('ab12:1234'), massimo: 2000, gettone: 'firmato' }
const OSPITE = { autenticato: false, utente: null, amministratore: false, accesso_riservato: true, sezioni_pubbliche: ['esplora'] }
type W = Awaited<ReturnType<typeof monta>>['wrapper']
const bottone = (w: W, t: string) => w.findAll('button').find(b => b.text() === t)!

beforeEach(() => { for (const f of [get, post, modifica, elimina]) f.mockReset(); azzeraSessione() })

describe('Prova antispam', () => {
  it('REQ-UI-67 calcola SHA-256 come la libreria di Node, a ogni lunghezza ammessa', () => {
    for (let n = 0; n <= 55; n++) {
      const s = Array.from({ length: n }, (_, i) => String.fromCharCode(33 + (i * 7 + n) % 90)).join('')
      expect(esadecimale(sha256Breve(s)), s).toBe(sha(s))
    }
    expect(() => sha256Breve('x'.repeat(56))).toThrow()
  })

  it('REQ-UI-67 trova il numero, o dice che non c\'è', async () => {
    expect(await risolvi(PROVA)).toBe(1234)
    expect(await risolvi({ ...PROVA, massimo: 1000 })).toBeNull()
  })
})

describe('Pagina «Suggerimenti»', () => {
  async function compilata() {
    get.mockImplementation(async (p: string) => p === 'suggerimenti/prova/' ? PROVA : OSPITE)
    const { wrapper } = await monta(SuggerimentiView, {}, '/suggerimenti')
    const campi = { nome: 'Ada', cognome: 'Prova', email: 'ada@example.org', testo: 'Manca una fonte.' }
    for (const [k, v] of Object.entries(campi)) await wrapper.find(`[name="${k}"]`).setValue(v)
    return { wrapper, campi }
  }
  const invia = async (w: W) => { await w.find('form').trigger('submit'); await vi.waitFor(() => expect(w.find('[type="submit"][aria-busy="true"]').exists()).toBe(false)) }

  it('REQ-UI-67 chiede nome, cognome, indirizzo e testo; l\'istituto è facoltativo; la trappola non si raggiunge', async () => {
    const { wrapper } = await compilata()
    expect(wrapper.findAll('[required]').map(x => x.attributes('name'))).toEqual(['nome', 'cognome', 'email', 'testo'])
    expect(wrapper.find('[name="istituto"]').exists()).toBe(true)
    expect(wrapper.find('.trappola').attributes('aria-hidden')).toBe('true')
    expect(wrapper.find('.trappola input').attributes('tabindex')).toBe('-1')
    expect(wrapper.find('.note a').attributes('href')).toBe('/privacy')
  })

  it('REQ-UI-67 invia con la prova risolta e ringrazia', async () => {
    const { wrapper, campi } = await compilata()
    post.mockResolvedValueOnce({ inviato: true })
    await invia(wrapper)
    expect(post).toHaveBeenCalledWith('suggerimenti/invia/', { ...campi, istituto: '', lasciare_vuoto: '', gettone: 'firmato', numero: 1234 })
    expect(wrapper.find('[role="status"]').text()).toContain('Grazie')
    expect(wrapper.find('[role="status"]').text()).toContain('ada@example.org')
    await bottone(wrapper, 'Scrivi un altro suggerimento').trigger('click')
    expect((wrapper.find('[name="testo"]').element as HTMLTextAreaElement).value).toBe('')
  })

  it.each([[429, {}, 'Troppi invii'], [400, { codice: 'prova' }, 'antispam'], [400, { codice: 'dati' }, 'non sono validi'], [500, {}, 'Invio non riuscito']])(
    'REQ-UI-67 un rifiuto %s %o si spiega e il testo resta', async (stato, dati, frase) => {
      const { wrapper } = await compilata()
      post.mockRejectedValueOnce(new api.ErroreApi(stato, 'x', dati))
      await invia(wrapper)
      expect(wrapper.find('[role="alert"]').text()).toContain(frase)
      expect((wrapper.find('[name="testo"]').element as HTMLTextAreaElement).value).toBe('Manca una fonte.')
    })

  it('REQ-UI-67 è nel menu dei visitatori; dove il menu non ce l\'ha, nel piè di pagina', async () => {
    get.mockResolvedValue(OSPITE)
    const { router } = await import('../src/router')
    const App = (await import('../src/App.vue')).default
    await router.push('/suggerimenti')
    expect(router.currentRoute.value.name).toBe('suggerimenti')
    const w = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    await flushPromises()
    const menu = () => w.findAll('nav.principale a').map(a => a.attributes('href'))
    expect(menu()).toEqual(['/', '/esplora', '/suggerimenti'])
    expect(w.find('footer a[href="/suggerimenti"]').exists()).toBe(false)
    sessione.value = { ...OSPITE, sezioni_pubbliche: [] }              // portale del tutto chiuso: resta solo il piè di pagina
    await flushPromises()
    expect(menu()).toEqual([])
    expect(w.find('footer a[href="/suggerimenti"]').exists()).toBe(true)
    w.unmount()
  })
})

describe('Suggerimenti ricevuti', () => {
  const riga = (d = {}) => ({ id: 5, nome: 'Ada', cognome: 'Prova', email: 'ada@example.org', istituto: 'Ateneo', testo: 'Manca <b>una</b> fonte.',
    creato_il: '2026-12-26T10:00:00Z', letto_da: null, letto_il: null, ...d })
  const elenco = (results: unknown[], altro = {}) => ({ count: results.length, next: null, previous: null, results, da_leggere: 1, ...altro })

  it('REQ-UI-67 REQ-UI-44 si leggono, si risponde, si segnano, si cancellano dopo una conferma', async () => {
    get.mockResolvedValue(elenco([riga()]))
    const { wrapper } = await monta(SuggerimentiRicevuti, {}, '/amministrazione?scheda=suggerimenti&riga=suggerimento-5')
    expect(wrapper.find('#suggerimento-5').classes()).toEqual(expect.arrayContaining(['nuovo', 'riga-cercata']))
    expect(wrapper.find('.testo').text()).toBe('Manca <b>una</b> fonte.')
    expect(wrapper.find('.rispondi').attributes('href')).toMatch(/^mailto:ada%40example\.org\?subject=/)
    get.mockResolvedValue(elenco([riga({ letto_da: 'admin', letto_il: '2026-12-26T11:00:00Z' })], { da_leggere: 0 }))
    await bottone(wrapper, 'Letto').trigger('click')
    await flushPromises()
    expect(modifica).toHaveBeenCalledWith('suggerimenti/ricevuti/5/', { letto: true })
    expect(wrapper.text()).toContain('letto da admin')
    await bottone(wrapper, 'Cancella').trigger('click')
    expect(elimina).not.toHaveBeenCalled()
    get.mockResolvedValue(elenco([]))
    await bottone(wrapper, 'Conferma la cancellazione').trigger('click')
    await flushPromises()
    expect(elimina).toHaveBeenCalledWith('suggerimenti/ricevuti/5/')
    expect(wrapper.text()).toContain('Nessun suggerimento ricevuto.')
  })

  it('REQ-UI-67 filtra quelli da leggere, sfoglia le pagine e torna indietro se l\'ultima si svuota', async () => {
    get.mockImplementation(async (_: string, p: { page: number }) => elenco([riga({ id: p.page })], { next: p.page < 2 ? 'x' : null, previous: p.page > 1 ? 'x' : null }))
    const { wrapper } = await monta(SuggerimentiRicevuti)
    await bottone(wrapper, 'Meno recenti').trigger('click')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('suggerimenti/ricevuti/', { page: 2, da_leggere: undefined })
    await bottone(wrapper, 'Cancella').trigger('click')
    await bottone(wrapper, 'Conferma la cancellazione').trigger('click')
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('suggerimenti/ricevuti/', { page: 1, da_leggere: undefined })
    await wrapper.find('input[type="checkbox"]').setValue(true)
    await flushPromises()
    expect(get).toHaveBeenLastCalledWith('suggerimenti/ricevuti/', { page: 1, da_leggere: 1 })
    get.mockRejectedValueOnce(new Error('rete assente'))
    await wrapper.find('input[type="checkbox"]').setValue(false)
    await flushPromises()
    expect(wrapper.find('[role="alert"]').text()).toBe('rete assente')
  })
})
