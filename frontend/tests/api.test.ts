// Modulo di accesso ai dati: API del server e versione dimostrativa statica.
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as d from './dati'

const risposta = (body: unknown, ok = true, status = 200) =>
  ({ ok, status, statusText: ok ? 'OK' : 'Errore', json: async () => body })

afterEach(() => { vi.unstubAllEnvs(); vi.resetModules(); vi.restoreAllMocks() })

describe('API del server', () => {
  it('REQ-NF-04 GET con parametri, senza i parametri vuoti', async () => {
    const fetch = vi.fn().mockResolvedValue(risposta(d.page([])))
    vi.stubGlobal('fetch', fetch)
    const api = await import('../src/api')
    expect(api.STATIC).toBe(false)
    await api.get('entita/', { q: 'Manfredi', kind: '', page: undefined })
    expect(fetch).toHaveBeenCalledWith('/api/entita/?q=Manfredi', expect.objectContaining({ credentials: 'same-origin' }))
    await api.get('corpora/')
    expect(fetch).toHaveBeenLastCalledWith('/api/corpora/', expect.anything())
  })

  it('GET con errore', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(risposta({}, false, 500)))
    const api = await import('../src/api')
    await expect(api.get('fonti/')).rejects.toThrow('500 Errore – /api/fonti/')
  })

  it('REQ-NF-04 POST con token CSRF e messaggi d\'errore del server', async () => {
    document.cookie = 'csrftoken=abc123'
    const fetch = vi.fn()
      .mockResolvedValueOnce(risposta({ id: 1 }))
      .mockResolvedValueOnce(risposta({ errore: 'la motivazione è obbligatoria' }, false, 400))
      .mockResolvedValueOnce(risposta({ detail: 'Credenziali assenti' }, false, 403))
      .mockResolvedValueOnce({ ok: false, status: 502, json: async () => { throw new Error('non JSON') } })
    vi.stubGlobal('fetch', fetch)
    const api = await import('../src/api')
    await expect(api.post('specifiche-rete/', { name: 'x' })).resolves.toEqual({ id: 1 })
    const [, init] = fetch.mock.calls[0]
    expect(init.method).toBe('POST')
    expect(init.headers['X-CSRFToken']).toBe('abc123')
    expect(JSON.parse(init.body)).toEqual({ name: 'x' })
    await expect(api.post('anomalie/1/decide/', {})).rejects.toThrow('la motivazione è obbligatoria')
    await expect(api.post('anomalie/1/decide/', {})).rejects.toThrow('Credenziali assenti')
    await expect(api.post('anomalie/1/decide/', {})).rejects.toThrow('502')
  })

  it('valori di riferimento delle decisioni', async () => {
    const api = await import('../src/api')
    expect(api.DECISIONS).toEqual(['accettare', 'tenere entrambi', 'adattare', 'rifiutare', 'rinviare'])
  })
})

describe('Versione dimostrativa statica', () => {
  const file: Record<string, unknown> = {
    'progetto.json': d.progetto, 'entita.json': [d.manfredi, d.rinaldo, d.lucera], 'testo-7.json': d.testo,
    'rete-2.json': d.rete, 'reti.json': d.reti, 'menzioni.json': { 11: [{ surface: 'Manfredus' }] },
    'anomalie.json': d.anomalie,
  }

  async function statica() {
    vi.stubEnv('VITE_STATIC', '1')
    const fetch = vi.fn(async (url: string) => {
      const nome = url.split('/').pop()!
      return nome in file ? risposta(file[nome]) : risposta({}, false, 404)
    })
    vi.stubGlobal('fetch', fetch)
    return { api: await import('../src/api'), fetch }
  }

  it('REQ-ESP-05 legge i file JSON al posto dell\'API', async () => {
    const { api, fetch } = await statica()
    expect(api.STATIC).toBe(true)
    expect(await api.get('progetto/')).toEqual(d.progetto)
    expect(await api.get('versioni/7/testo/')).toEqual(d.testo)
    expect(await api.get('reti/2/')).toEqual(d.rete)
    expect((await api.get<{ count: number }>('reti/')).count).toBe(2)
    await api.get('progetto/')
    expect(fetch.mock.calls.filter(([u]) => String(u).endsWith('progetto.json'))).toHaveLength(1)   // memorizzato
  })

  it('REQ-ESP-05 REQ-VAL-D6 filtri, dettaglio e menzioni applicati nel browser', async () => {
    const { api } = await statica()
    const luoghi = await api.get<{ results: { label: string }[] }>('entita/', { kind: 'place' })
    expect(luoghi.results.map(e => e.label)).toEqual(['Lucera'])
    const ricerca = await api.get<{ results: { label: string }[] }>('entita/', { q: 'RINALDO', kind: '' })
    expect(ricerca.results.map(e => e.label)).toEqual(['Rinaldo di Ostia'])
    expect(await api.get('entita/21/')).toEqual(d.lucera)
    expect((await api.get<{ count: number }>('entita/11/menzioni/')).count).toBe(1)
    expect((await api.get<{ count: number }>('entita/99/menzioni/')).count).toBe(0)
    expect((await api.get<{ count: number }>('anomalie/', { severity: 'alta' })).count).toBe(0)
    await expect(api.get('entita/404/')).rejects.toThrow('404 – entita/404')
    await expect(api.get('fonti/')).rejects.toThrow('demo/fonti.json')
  })

  it('REQ-ESP-05 nessuna modifica possibile', async () => {
    const { api } = await statica()
    await expect(api.post('anomalie/1/decide/', {})).rejects.toThrow('versione dimostrativa')
  })

  it('REQ-ESP-05 banda della versione dimostrativa e viste senza comandi di scrittura', async () => {
    const { api } = await statica()
    const { router } = await import('../src/router')
    const App = (await import('../src/App.vue')).default
    const Costruttore = (await import('../src/views/CostruttoreView.vue')).default
    const Amministrazione = (await import('../src/views/AmministrazioneView.vue')).default
    expect(api.STATIC).toBe(true)
    await router.push('/')
    await router.isReady()
    const { mount } = await import('@vue/test-utils')
    const app = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    expect(app.find('.demo').text()).toContain('sola lettura')
    file['fonti.json'] = d.fonti; file['versioni.json'] = d.versioni; file['specifiche-rete.json'] = []
    const c = mount(Costruttore, { global: { plugins: [router] } })
    const { flushPromises } = await import('@vue/test-utils')
    await flushPromises()
    expect(c.find('button').attributes('disabled')).toBeDefined()
    expect(c.text()).toContain('Disattivato nella versione dimostrativa')
    const a = mount(Amministrazione, { global: { plugins: [router] } })
    await flushPromises()
    expect(a.find('a[href="/admin/"]').exists()).toBe(false)
    expect(a.text()).toContain('non è disponibile nella versione dimostrativa')
  })
})
