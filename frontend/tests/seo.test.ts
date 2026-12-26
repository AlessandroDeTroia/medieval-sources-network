// Testata della pagina mentre si naviga (REQ-NF-13): titolo, descrizione, canonico, Open Graph, robots.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '../src/App.vue'
import { DESCRIZIONE_PORTALE, accorcia, impostaTesta, titoloCompleto } from '../src/seo'
import SchedaView from '../src/views/SchedaView.vue'
import { flushPromises, mount } from '@vue/test-utils'
import { monta, routes, simulaApi } from './aiuti'
import * as d from './dati'

const get = vi.mocked(api.get) as unknown as ReturnType<typeof vi.fn>
const metaDi = (sel: string) => document.head.querySelector(sel)?.getAttribute('content') ?? null
const canonico = () => document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.href ?? null

beforeEach(() => { get.mockReset(); document.head.innerHTML = ''; document.title = '' })

describe('Testata della pagina', () => {
  it('REQ-NF-13 titolo, descrizione, canonico e Open Graph', () => {
    impostaTesta({ titolo: 'Schede di persone, luoghi e gruppi', descrizione: 'Le schede.', canonico: '/schede' })
    expect(document.title).toBe('Medieval Sources Network · Schede di persone, luoghi e gruppi')
    expect(metaDi('meta[name="description"]')).toBe('Le schede.')
    expect(metaDi('meta[property="og:title"]')).toBe(document.title)
    expect(metaDi('meta[property="og:description"]')).toBe('Le schede.')
    expect(canonico()).toBe(`${window.location.origin}/schede`)
    expect(metaDi('meta[property="og:url"]')).toBe(`${window.location.origin}/schede`)
    expect(metaDi('meta[name="robots"]')).toBeNull()
  })

  it('REQ-NF-13 con più domini il canonico resta quello pubblico scritto dal server', () => {
    document.head.innerHTML = '<meta name="msn-indirizzo-pubblico" content="https://network.cesura.info">'
    impostaTesta({ titolo: 'Accesso', canonico: null })                 // anche passando da una pagina senza canonico
    impostaTesta({ titolo: 'Esplora', canonico: '/esplora' })
    expect(canonico()).toBe('https://network.cesura.info/esplora')
    expect(metaDi('meta[property="og:url"]')).toBe('https://network.cesura.info/esplora')
    impostaTesta({ titolo: 'Il progetto', canonico: '/' })
    expect(canonico()).toBe('https://network.cesura.info/')
    // anche le versioni nelle altre lingue, che il server scrive con lo stesso dominio (REQ-NF-22)
    impostaTesta({ titolo: 'Esplora', canonico: '/esplora', tradotta: true })
    expect(document.head.querySelector<HTMLLinkElement>('link[hreflang="de"]')?.href).toBe('https://network.cesura.info/de/esplora')
  })

  it('REQ-NF-13 le pagine di servizio non si indicizzano e perdono il canonico', () => {
    impostaTesta({ titolo: 'Scheda', canonico: '/schede/1' })
    impostaTesta({ titolo: 'Amministrazione', canonico: null })
    expect(canonico()).toBeNull()
    expect(metaDi('meta[property="og:url"]')).toBeNull()
    expect(metaDi('meta[name="robots"]')).toBe('noindex, follow')
    expect(metaDi('meta[name="description"]')).toBe(accorcia(DESCRIZIONE_PORTALE))
    // una sola copia di ogni elemento anche dopo più pagine
    expect(document.head.querySelectorAll('meta[name="description"]')).toHaveLength(1)
  })

  it('REQ-NF-13 la pagina iniziale ha già il nome del portale; descrizioni accorciate a parola intera', () => {
    expect(titoloCompleto('Medieval Sources Network · Reti sociali')).toBe('Medieval Sources Network · Reti sociali')
    expect(accorcia('breve')).toBe('breve')
    const lunga = accorcia('parola '.repeat(60))
    expect(lunga.length).toBeLessThanOrEqual(160)
    expect(lunga.endsWith('parola…')).toBe(true)
  })

  it('REQ-NF-13 la scheda mette il nome nel titolo; una scheda ricondotta rimanda alla principale', async () => {
    simulaApi(api as unknown as { get: ReturnType<typeof vi.fn> }, {
      'entita/11/': { ...d.manfredi, id: 11, merged_into: 12 },
      'entita/12/': { ...d.manfredi, id: 12, label: 'Manfredi re di Sicilia', merged_into: null },
    })
    await monta(SchedaView, { id: '11' }, '/schede/11')
    expect(document.title).toBe(`Medieval Sources Network · ${d.manfredi.label} (persona)`)
    expect(metaDi('meta[name="description"]')).toContain('persona citata nelle fonti medievali')
    expect(canonico()).toBe(`${window.location.origin}/schede/12`)
  })

  it('REQ-NF-13 il piè di pagina arriva con la prima pagina, così non si sposta mentre si apre', async () => {
    const router = createRouter({ history: createMemoryHistory(), routes })
    const app = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    expect(app.find('footer').exists()).toBe(false)
    await router.push('/')
    await flushPromises()
    expect(app.find('footer a[href="/privacy"]').exists()).toBe(true)
    app.unmount()
  })

  it('REQ-NF-13 scheda inesistente: non si indicizza', async () => {
    simulaApi(api as unknown as { get: ReturnType<typeof vi.fn> }, {})
    await monta(SchedaView, { id: '99' }, '/schede/99')
    expect(document.title).toBe('Medieval Sources Network · Scheda non trovata')
    expect(metaDi('meta[name="robots"]')).toBe('noindex, follow')
  })
})
