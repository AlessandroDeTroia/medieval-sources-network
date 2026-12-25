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

  it('REQ-ANA-11 parametri canonici dell\'esplorazione, andata e ritorno dall\'indirizzo', async () => {
    const api = await import('../src/api')
    expect(api.exploreParams(api.EMPTY_QUERY)).toEqual({})
    const q = { ...api.EMPTY_QUERY, fonti: [3, 1], tipi: ['place', 'person'], unita: 'document', inferenze: true,
      dal: 1250, al: null, persone: [11], raggio: 2, portale: 'Textor', tipo_fonte: 'narrativa', raccolta: 'sud' }
    const p = api.exploreParams(q)
    expect(Object.keys(p)).toEqual(['dal', 'fonti', 'inferenze', 'persona', 'portale', 'raccolta', 'raggio', 'tipi', 'tipo_fonte', 'unita'])
    expect(p).toMatchObject({ fonti: '1,3', tipi: 'person,place', inferenze: '1', raggio: '2' })
    expect(api.parseExplore(p)).toEqual({ ...q, fonti: [1, 3], tipi: ['person', 'place'] })
    expect(api.exploreParams({ ...q, persone: [] })).not.toHaveProperty('raggio')
    // REQ-ANA-26: le date ereditate contano solo con un periodo
    expect(api.exploreParams({ ...q, ereditate: true }).date).toBe('ereditate')
    expect(api.exploreParams({ ...q, dal: null, ereditate: true })).not.toHaveProperty('date')
    expect(api.parseExplore({ date: 'ereditate', dal: '1268' }).ereditate).toBe(true)
    // REQ-VAL-32: le edizioni contate da sé solo se chiesto; senza, l'indirizzo resta quello di prima
    expect(api.exploreParams({ ...q, edizioniSeparate: true }).concordanze).toBe('separate')
    expect(api.exploreParams(q)).not.toHaveProperty('concordanze')
    expect(api.parseExplore({ concordanze: 'separate' }).edizioniSeparate).toBe(true)
    expect(api.parseExplore({})).not.toHaveProperty('edizioniSeparate')
    // più persone: in ordine e senza ripetizioni, così la stessa scelta dà lo stesso indirizzo
    expect(api.exploreParams({ ...q, persone: [12, 11, 12] }).persona).toBe('11,12')
    expect(api.parseExplore({ persona: '12,11,x,11' }).persone).toEqual([12, 11])
    expect(api.parseExplore({ fonti: ['2,x'], dal: 'abc', inferenze: 'true' })).toMatchObject({ fonti: [2], dal: null, inferenze: true, tipi: ['person'] })
    expect(api.exploreKey({ b: '2', a: '1' })).toBe('a=1&b=2')
  })

  it('REQ-MOD-05 il tipo a cui è ristretto un livello sta nell\'indirizzo, solo se il livello è acceso', async () => {
    const api = await import('../src/api')
    const q = { ...api.EMPTY_QUERY, livelli: ['parentela', 'luoghi'], relazioni: { parentela: 'consanguineo-di', luoghi: 'autorita-su', feudale: 'dipende-da' } }
    const p = api.exploreParams(q)
    expect(p).toEqual({ livelli: 'luoghi,parentela', relazioni: 'luoghi:autorita-su,parentela:consanguineo-di' })
    expect(api.parseExplore(p).relazioni).toEqual({ parentela: 'consanguineo-di', luoghi: 'autorita-su' })
    expect(api.exploreParams(api.parseExplore(p))).toEqual(p)
    expect(api.parseExplore({ relazioni: 'parentela' }).relazioni).toEqual({})
  })
  it('REQ-ANA-15 livelli, co-presenza e pesi nell\'indirizzo: stessa scelta, stesso indirizzo', async () => {
    const api = await import('../src/api')
    const q = { ...api.EMPTY_QUERY, livelli: ['parentela', 'feudale', 'parentela', 'copresenza'], copresenza: false,
      pesi: { parentela: 2, feudale: 1, economico: 3, copresenza: 0.5 } }
    expect(api.exploreParams(q)).toEqual({ livelli: 'feudale,parentela', copresenza: '0', pesi: 'parentela:2' })   // solo pesi utili
    expect(api.exploreParams({ ...q, copresenza: true })).toEqual({ livelli: 'feudale,parentela', pesi: 'copresenza:0.5,parentela:2' })
    expect(api.exploreParams({ ...q, pesi: { parentela: 40 } }).pesi).toBe(`parentela:${api.PESO_MASSIMO}`)
    expect(api.exploreParams({ ...q, livelli: [] })).toEqual({})                         // senza livelli: solo co-presenza
    expect(api.parseExplore({ livelli: 'feudale,parentela', copresenza: '0', pesi: 'parentela:2,feudale:x,economico:0' }))
      .toMatchObject({ livelli: ['feudale', 'parentela'], copresenza: false, pesi: { parentela: 2 } })
    expect(api.parseExplore({})).toMatchObject({ livelli: [], copresenza: true, pesi: {} })
    const andata = api.exploreParams({ ...q, copresenza: true })
    expect(api.exploreParams(api.parseExplore(andata))).toEqual(andata)
  })

  it('FNV-1a a 32 bit, uguale a quello dell\'esportazione in Python', async () => {
    const api = await import('../src/api')
    expect(api.fnv1a('')).toBe('811c9dc5')
    expect(api.fnv1a('a')).toBe('e40c292c')
    expect(api.fnv1a('portale=Textor')).toMatch(/^[0-9a-f]{8}$/)
    expect(api.fnv1a('città')).not.toBe(api.fnv1a('citta'))
  })

  it('valori di riferimento delle decisioni', async () => {
    const api = await import('../src/api')
    expect(api.DECISIONS).toEqual(['accettare', 'tenere entrambi', 'adattare', 'rifiutare', 'rinviare'])
  })
})

describe('Versione dimostrativa statica', () => {
  const file: Record<string, unknown> = {
    'progetto.json': d.progetto, 'entita.json': [d.manfredi, d.rinaldo, d.lucera], 'testo-7-1.json': d.testo, 'testo-7-2.json': { ...d.testo, pagina: 2 }, 'indice-7.json': d.indice,
    'rete-2.json': d.rete, 'reti.json': d.reti,
    'menzioni.json': { 11: [{ surface: 'Manfredus', fonte_id: 1 }, { surface: 'Manfredi', fonte_id: 2 }] },
    'b.json': { 11: d.profilo },                                                        // profili/b.json: 11 = 0xb
    'anomalie.json': [...d.anomalie, d.anomaliaPortale],
    'revisione-edizioni.json': {
      count: 3, pagina: 1, pagine: 1, riepilogo: { attive: 2, trattenute: 1, da_rivedere: 2, segnalate: 0, tutte: 3 }, gruppi: [],
      results: [
        { id: 1, fonte: 'Annali', portale: 'Textor', versione: 'v1', stato: 'precedente', anomalie: { da_rivedere: 9 } },
        { id: 2, fonte: 'Annali', portale: 'Textor', versione: 'v2', stato: 'in uso', anomalie: { da_rivedere: 1 }, gruppo: { id: 4 } },
        { id: 3, fonte: 'Saba', portale: 'Textor', versione: 'v3', stato: 'trattenuta', anomalie: { da_rivedere: 0 } },
      ] },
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
    expect((await api.get<{ pagina: number }>('versioni/7/testo/', { pagina: 2 })).pagina).toBe(2)
    expect((await api.get<{ pagina: number }>('versioni/7/testo/', { documento: 60 })).pagina).toBe(2)   // dall'indice
    expect(await api.get('versioni/7/indice/')).toEqual(d.indice)
    await expect(api.get('versioni/7/testo/', { documento: 999 })).rejects.toThrow('404')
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
    expect(ricerca.results).toEqual([])                                                 // REQ-UI-24: ricondotta, sta nella principale
    const ricondotte = await api.get<{ results: { label: string }[] }>('entita/', { q: 'RINALDO', stato: 'ricondotta' })
    expect(ricondotte.results.map(e => e.label)).toEqual(['Rinaldo di Ostia'])
    const faccette = await api.get<{ tipi: Record<string, number>; stati: Record<string, number> }>('entita/faccette/', {})
    expect(faccette.tipi).toEqual({ person: 1, place: 1 })
    expect(faccette.stati.ricondotta).toBe(1)
    expect(await api.get('entita/21/')).toEqual(d.lucera)
    expect((await api.get<{ count: number }>('entita/11/menzioni/')).count).toBe(2)
    expect((await api.get<{ count: number }>('entita/11/menzioni/', { fonte: 2 })).count).toBe(1)
    expect((await api.get<{ count: number }>('entita/11/menzioni/', { forma: 'Manfredus' })).count).toBe(1)
    expect((await api.get<{ count: number }>('entita/99/menzioni/')).count).toBe(0)
    expect(await api.get('entita/11/profilo/')).toEqual(d.profilo)
    await expect(api.get('entita/27/profilo/')).rejects.toThrow('404 – entita/27/profilo')
    expect(await api.get('entita/11/presenze/')).toEqual({ archivio: 'regesta-imperii', presenze: [], tappe: [] })   // REQ-ARR-23: non ridistribuite
    expect((await api.get<{ count: number }>('anomalie/', { severity: 'alta' })).count).toBe(0)
    await expect(api.get('entita/404/')).rejects.toThrow('404 – entita/404')
    await expect(api.get('fonti/')).rejects.toThrow('demo/fonti.json')
  })

  it('REQ-ESP-05 REQ-UI-34 revisione: filtri, ordine e pagine come sul server', async () => {
    const { api } = await statica()
    type E = { results: { id: number }[]; count: number; pagina: number }
    expect((await api.get<E>('versioni/revisione/', { stato: 'attive', pagina: 1 })).results.map(e => e.id)).toEqual([2, 3])   // più anomalie da rivedere prima
    expect((await api.get<E>('versioni/revisione/', { stato: 'tutte' })).results.map(e => e.id)).toEqual([2, 3, 1])
    expect((await api.get<E>('versioni/revisione/', { stato: 'trattenute' })).results.map(e => e.id)).toEqual([3])
    expect((await api.get<E>('versioni/revisione/', { stato: 'da_rivedere' })).results.map(e => e.id)).toEqual([2])
    expect((await api.get<E>('versioni/revisione/', { stato: 'tutte', q: 'saba' })).results.map(e => e.id)).toEqual([3])
    expect((await api.get<E>('versioni/revisione/', { gruppo: 4 })).results.map(e => e.id)).toEqual([2])
    expect((await api.get<E>('versioni/revisione/', { pagina: 9 })).pagina).toBe(1)
    expect((await api.get<{ id: number }>('versioni/2/revisione/')).id).toBe(2)
    await expect(api.get('versioni/99/revisione/')).rejects.toThrow('404')
    expect((await api.get<E>('anomalie/', { in_uso: 'true', decision_status: 'automatica, non rivista', attiva: 'true' })).count).toBe(1)
    expect((await api.get<E>('anomalie/', { q: 'stessa persona' })).results.map(a => a.id)).toEqual([2])
    expect((await api.get<E>('anomalie/', { version: 7, segnalate: 'true' })).count).toBe(0)
    // REQ-UI-35: gruppi per regola anche nella versione dimostrativa
    const g = await api.get<{ count: number; results: { rule: string; n: number; edizioni: number }[] }>('anomalie/gruppi/', {})
    expect(g.count).toBe(2)
    expect(g.results.map(x => [x.rule, x.n])).toEqual([['duplicato_candidato', 1], [d.anomalie[0].rule, 1]].sort((a, b) => String(a[0]).localeCompare(String(b[0]))))
    expect((await api.get<E>('anomalie/', { regole: 'duplicato_candidato' })).count).toBe(1)
  })

  it('REQ-ESP-05 REQ-ANA-11 esplorazione: combinazioni precalcolate cercate per chiave', async () => {
    const { api, fetch } = await statica()
    file['esplora-ambito.json'] = d.ambito
    file['esplora-indice.json'] = [{ k: 'portale=Textor', l: 'Textor' }]
    const h = api.fnv1a('portale=Textor')
    file[`${h[0]}.json`] = { [h]: d.esplorazione() }
    expect(await api.get('esplora/ambito/')).toEqual(d.ambito)
    expect((await api.get<{ k: string }[]>('esplora/indice/'))[0].k).toBe('portale=Textor')
    expect((await api.get<{ sha256: string }>('esplora/', { portale: 'Textor' })).sha256).toBe('e'.repeat(64))
    expect(fetch).toHaveBeenCalledWith(expect.stringContaining(`demo/esplora/${h[0]}.json`))
    await expect(api.get('esplora/', { portale: 'Mezzogiorno medievale' })).rejects.toBeInstanceOf(api.NotPrecomputed)
  })

  it('REQ-ESP-05 nessuna modifica possibile', async () => {
    const { api } = await statica()
    await expect(api.post('anomalie/1/decide/', {})).rejects.toThrow('versione dimostrativa')
  })

  it('REQ-ESP-05 banda della versione dimostrativa e viste senza comandi di scrittura', async () => {
    const { api } = await statica()
    const { router } = await import('../src/router')
    const App = (await import('../src/App.vue')).default
    const Esplora = (await import('../src/views/EsploraView.vue')).default
    const Amministrazione = (await import('../src/views/AmministrazioneView.vue')).default
    expect(api.STATIC).toBe(true)
    await router.push('/')
    await router.isReady()
    const { mount } = await import('@vue/test-utils')
    const app = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    expect(app.find('.demo').text()).toContain('sola lettura')
    file['versioni.json'] = d.versioni; file['esplora-ambito.json'] = d.ambito
    file['esplora-indice.json'] = [{ k: '', l: 'Tutto il portale' }]; file[`${api.fnv1a('')[0]}.json`] = { [api.fnv1a('')]: d.esplorazione() }
    await router.push('/esplora?modo=avanzata')
    const c = mount(Esplora, { global: { plugins: [router], stubs: { GraphCanvas: true, PlacesMap: true } } })
    const { flushPromises } = await import('@vue/test-utils')
    await flushPromises()
    expect(c.text()).toContain('3 persone con legami, 2 legami')
    expect(c.findAll('button').some(b => b.text() === 'Salva')).toBe(false)
    const a = mount(Amministrazione, { global: { plugins: [router] } })
    await flushPromises()
    expect(a.find('a[href="/admin/"]').exists()).toBe(false)
    expect(a.text()).toContain('non è disponibile nella versione dimostrativa')
  })
})
