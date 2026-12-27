// Accesso al portale e installazioni di prova riservate (REQ-NF-10).
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { NonAutenticato, get, post, quandoNonAutenticato } from '../src/api'
import App from '../src/App.vue'
import { router } from '../src/router'
import { azzeraSessione, caricaSessione, sessione } from '../src/sessione'
import AccediView from '../src/views/AccediView.vue'
import { routes } from './aiuti'

const ANONIMO = { autenticato: false, utente: null, amministratore: false, accesso_riservato: true }
const TESTER = { autenticato: true, utente: 'tester', amministratore: false, accesso_riservato: true }

function risposta(status: number, corpo: unknown) {
  return Promise.resolve(new Response(JSON.stringify(corpo), { status, headers: { 'Content-Type': 'application/json' } }))
}

let fetchMock: ReturnType<typeof vi.fn>
beforeEach(() => {
  azzeraSessione()
  fetchMock = vi.fn()
  vi.stubGlobal('fetch', fetchMock)
})
afterEach(() => {
  vi.unstubAllGlobals()
  document.cookie = 'csrftoken=; max-age=0'
})

describe('Sessione e API', () => {
  it('REQ-NF-10 una risposta 401 avvisa il router e lancia NonAutenticato', async () => {
    const avviso = vi.fn()
    quandoNonAutenticato(avviso)
    fetchMock.mockReturnValueOnce(risposta(401, { accesso_riservato: true }))
    await expect(get('fonti/')).rejects.toBeInstanceOf(NonAutenticato)
    expect(avviso).toHaveBeenCalledOnce()
    fetchMock.mockReturnValueOnce(risposta(401, {}))
    await expect(post('reti/', {})).rejects.toBeInstanceOf(NonAutenticato)
    expect(avviso).toHaveBeenCalledTimes(2)
  })

  it('REQ-NF-10 lo stato della sessione si legge una volta sola', async () => {
    fetchMock.mockReturnValue(risposta(200, TESTER))
    await caricaSessione()
    await caricaSessione()
    expect(fetchMock).toHaveBeenCalledOnce()
    expect(sessione.value.utente).toBe('tester')
  })
})

describe('Pagina di accesso', () => {
  /** Browser che ha già il cookie: la lettura della sessione risponde da sé, a `fetchMock` arrivano gli accessi. */
  async function montaAccedi(path: string) {
    document.cookie = 'csrftoken=prova'
    vi.stubGlobal('fetch', (url: string, init?: RequestInit) =>
      url === '/api/sessione/' ? risposta(200, sessione.value) : fetchMock(url, init))
    const r = createRouter({ history: createMemoryHistory(), routes: [...routes, { path: '/accedi', name: 'accedi', component: AccediView }] })
    await r.push(path)
    await r.isReady()
    const wrapper = mount(AccediView, { global: { plugins: [r] } })
    return { wrapper, r }
  }

  it('REQ-NF-10 entra e torna alla pagina richiesta', async () => {
    sessione.value = { ...ANONIMO }
    fetchMock.mockReturnValueOnce(risposta(200, TESTER))
    const { wrapper, r } = await montaAccedi('/accedi?dopo=/esplora%3Fportale%3DTextor')
    expect(wrapper.text()).toContain('accesso al portale è riservato')
    await wrapper.find('input[name=utente]').setValue(' tester ')
    await wrapper.find('input[name=password]').setValue('segreta')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/sessione/accedi/')
    expect(JSON.parse(init.body)).toEqual({ utente: 'tester', password: 'segreta' })
    expect(init.headers['X-CSRFToken']).toBeDefined()
    expect(r.currentRoute.value.fullPath).toBe('/esplora?portale=Textor')
    expect(sessione.value.autenticato).toBe(true)
  })

  it('REQ-NF-10 credenziali sbagliate, troppi tentativi, nessun reindirizzamento esterno', async () => {
    fetchMock.mockReturnValueOnce(risposta(400, { errore: 'nome utente o password non corretti' }))
      .mockReturnValueOnce(risposta(429, { detail: 'Request was throttled. Expected available in 60 seconds.' }))
      .mockReturnValueOnce(risposta(200, TESTER))
    const { wrapper, r } = await montaAccedi('/accedi?dopo=//sito-esterno.example')
    await wrapper.find('input[name=utente]').setValue('tester')
    await wrapper.find('input[name=password]').setValue('x')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.find('[role=alert]').text()).toContain('non corretti')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(wrapper.find('[role=alert]').text()).toContain('Troppi tentativi')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(r.currentRoute.value.fullPath).toBe('/fonti')
  })
})

describe('Primo accesso, aprendo /accedi in un browser senza cookie', () => {
  /** Come il server: la lettura della sessione imposta il cookie, l'accesso senza cookie è rifiutato (403). */
  function server({ letture = [] as (() => Promise<Response>)[] } = {}) {
    fetchMock.mockImplementation((url: string, init?: RequestInit) => {
      if (url === '/api/sessione/') {
        const prevista = letture.shift()
        if (prevista) return prevista()
        document.cookie = 'csrftoken=nuovo'
        return risposta(200, ANONIMO)
      }
      return (init?.headers as Record<string, string>)['X-CSRFToken'] === 'nuovo'
        ? risposta(200, TESTER) : risposta(403, { detail: 'CSRF Failed: CSRF cookie not set.' })
    })
  }
  const indirizzi = () => fetchMock.mock.calls.map(c => c[0])

  async function apri() {
    await router.push('/accedi')
    const w = mount(AccediView, { global: { plugins: [router] } })
    await flushPromises()
    return w
  }
  async function entra(w: Awaited<ReturnType<typeof apri>>) {
    await w.find('input[name=utente]').setValue('tester')
    await w.find('input[name=password]').setValue('segreta')
    await w.find('form').trigger('submit')
    await flushPromises()
  }

  it('REQ-NF-10 la pagina legge la sessione: avviso di portale riservato e accesso accettato', async () => {
    server()
    const w = await apri()
    expect(indirizzi()).toEqual(['/api/sessione/'])
    expect(w.text()).toContain('credenziali ricevute')
    await entra(w)
    expect(w.find('[role=alert]').exists()).toBe(false)
    expect(sessione.value.autenticato).toBe(true)
    expect(indirizzi()).toEqual(['/api/sessione/', '/api/sessione/accedi/'])
  })

  it('REQ-NF-10 se la prima lettura non riesce, o il cookie sparisce, la sessione si rilegge prima di entrare', async () => {
    server({ letture: [() => Promise.reject(new TypeError('rete assente'))] })
    const w = await apri()
    await entra(w)
    expect(sessione.value.autenticato).toBe(true)

    azzeraSessione()
    fetchMock.mockClear()
    const altra = await apri()
    document.cookie = 'csrftoken=; max-age=0'
    await entra(altra)
    expect(sessione.value.autenticato).toBe(true)
    expect(indirizzi()).toEqual(['/api/sessione/', '/api/sessione/', '/api/sessione/accedi/'])
  })

  it('REQ-NF-10 una lettura lenta non cancella l\'accesso appena fatto', async () => {
    let arriva!: () => void
    server({ letture: [() => new Promise(ok => {
      arriva = () => { document.cookie = 'csrftoken=nuovo'; ok(new Response(JSON.stringify(ANONIMO), { status: 200 })) }
    })] })
    const w = await apri()
    await entra(w)
    expect(indirizzi()).toEqual(['/api/sessione/'])               // l'accesso aspetta la lettura
    arriva()
    await flushPromises()
    expect(sessione.value.autenticato).toBe(true)
  })
})

describe('Portale riservato', () => {
  it('REQ-NF-10 senza accesso ogni pagina porta alla pagina di accesso; dopo, menu e uscita', async () => {
    fetchMock.mockReturnValueOnce(risposta(200, ANONIMO))
    await router.push('/esplora')
    expect(router.currentRoute.value.name).toBe('accedi')
    expect(router.currentRoute.value.query.dopo).toBe('/esplora')

    const app = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    expect(app.find('nav.principale').exists()).toBe(false)                 // niente menu prima dell'accesso
    sessione.value = { ...TESTER }
    await flushPromises()
    expect(app.find('nav.principale').exists()).toBe(true)
    expect(app.find('.avatar').attributes('aria-label')).toBe('Menu di tester')
    expect(app.find('.avatar').text()).toBe('T')
    expect(app.find('.campanella').exists()).toBe(true)          // le notifiche, solo con l'accesso
    await app.find('.avatar').trigger('click')
    expect(app.find('.chi').text()).toContain('studioso')

    fetchMock.mockReturnValueOnce(risposta(200, ANONIMO))
    await app.findAll('.tendina button').find(b => b.text() === 'Esci')!.trigger('click')
    await flushPromises()
    expect(sessione.value.autenticato).toBe(false)
    expect(router.currentRoute.value.name).toBe('accedi')
  })

  it('REQ-NF-14 Esplora pubblica: il visitatore vede solo Esplora e «Il progetto»; il resto porta alla pagina di accesso', async () => {
    const VISITATORE = { ...ANONIMO, sezioni_pubbliche: ['esplora'] }
    fetchMock.mockReturnValue(risposta(200, VISITATORE))
    await router.push('/')
    expect(router.currentRoute.value.name).toBe('progetto')                      // la pagina iniziale presenta il progetto (REQ-UI-49)
    await router.push('/progetto')
    expect(router.currentRoute.value.fullPath).toBe('/')
    for (const path of ['/fonti', '/schede', '/schede/11', '/lettore/7?documento=4', '/revisione', '/amministrazione?scheda=proposte']) {
      await router.push(path)
      expect(router.currentRoute.value.name, path).toBe('accedi')
      expect(router.currentRoute.value.query.dopo).toBe(path)
    }
    await router.push('/esplora?rete=3&dal=1250')                                 // una rete salvata non è pubblica
    expect(router.currentRoute.value.name).toBe('esplora')
    expect(router.currentRoute.value.query).toEqual({ dal: '1250' })
    await router.push('/analisi/4')
    expect(router.currentRoute.value.fullPath).toBe('/esplora')

    const app = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    await flushPromises()
    expect(app.findAll('nav.principale a').map(v => v.attributes('aria-label'))).toEqual(['Il progetto', 'Esplora le reti', 'Suggerimenti'])
    expect(app.find('.accedi').text()).toBe('Accedi')
    expect(app.find('.campanella').exists()).toBe(false)
    // un 401 mentre si è in Esplora non porta via il visitatore
    fetchMock.mockReturnValueOnce(risposta(401, { accesso_riservato: true }))
    await expect(get('reti/')).rejects.toBeInstanceOf(NonAutenticato)
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('esplora')
    // con l'accesso tornano tutte le sezioni
    sessione.value = { ...TESTER, sezioni_pubbliche: ['esplora'] }
    await flushPromises()
    expect(app.findAll('nav.principale a')).toHaveLength(7)
  })

  it('REQ-NF-14 pagina di accesso: con Esplora pubblica la propone', async () => {
    fetchMock.mockReturnValue(risposta(200, { ...ANONIMO, sezioni_pubbliche: ['esplora'] }))
    await caricaSessione()
    const r = createRouter({ history: createMemoryHistory(), routes: [...routes, { path: '/accedi', name: 'accedi', component: AccediView }] })
    await r.push('/accedi')
    const w = mount(AccediView, { global: { plugins: [r] } })
    expect(w.find('.pubblica a').attributes('href')).toBe('/esplora')
    azzeraSessione()
    fetchMock.mockReturnValue(risposta(200, ANONIMO))
    await caricaSessione()
    const senza = mount(AccediView, { global: { plugins: [r] } })
    expect(senza.find('.pubblica').exists()).toBe(false)
  })

  it('REQ-NF-10 portale aperto: si naviga senza accesso e c\'è il collegamento «Accedi»', async () => {
    fetchMock.mockReturnValueOnce(risposta(200, { ...ANONIMO, accesso_riservato: false }))
    await router.push('/schede')
    expect(router.currentRoute.value.name).toBe('schede')
    const app = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    expect(app.find('.accedi').text()).toBe('Accedi')
    expect(app.find('.campanella').exists()).toBe(false)
    // menu con icone: il nome della sezione resta come etichetta e come nome accessibile
    const voci = app.findAll('nav.principale a')
    expect(voci.map(v => v.attributes('aria-label'))).toEqual(
      ['Il progetto', 'Fonti e corpus', 'Schede di persone e gruppi', 'Esplora le reti', 'Coda di revisione', 'Bibliografia per temi', 'Amministrazione'])
    expect(voci[2].classes()).toContain('attiva')
  })
})
