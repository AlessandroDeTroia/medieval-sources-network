// Accesso e caricamento delle schede: elenco ritrovato, scheda subito, menzioni a richiesta, attese visibili (REQ-UI-38).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))
import * as api from '../src/api'
import { dimenticaSchede } from '../src/schede'
import SchedaView from '../src/views/SchedaView.vue'
import SchedeView from '../src/views/SchedeView.vue'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const faccette = { tipi: { person: 2, place: 1 }, stati: { rivista: 1 }, identificata: { si: 1, no: 2 }, menzioni: { con: 3, senza: 4 }, fonti: [] }
/** Le richieste restano in sospeso finché il test non risponde, per percorso (e pagina). */
function sospese() {
  const attese: Record<string, (v: unknown) => void> = {}
  get.mockImplementation((url: string, p: { page?: number; q?: string } = {}) => new Promise(ok => { attese[`${url}${p.page ? `#${p.page}` : ''}`] = ok }))
  return attese
}
const chieste = () => get.mock.calls.map(c => c[0] as string).filter(p => p.startsWith('entita/'))

beforeEach(() => { get.mockReset(); dimenticaSchede() })

describe('Elenco delle schede', () => {
  it('REQ-UI-38 le schede senza menzioni stanno dietro un filtro che le conta', async () => {
    simulaApi(api as never, { 'entita/': (p: { menzioni?: string }) => d.page(p.menzioni === 'senza' ? [{ ...d.lucera, mention_count: 0 }] : [d.manfredi]), 'entita/faccette/': faccette })
    const { wrapper, router } = await monta(SchedeView, {}, '/schede')
    expect(get).toHaveBeenCalledWith('entita/', { menzioni: 'con', page: undefined })
    const senza = wrapper.findAll('.filtri button').find(b => b.text().startsWith('senza menzioni'))!
    expect(senza.text()).toContain('4')
    await senza.trigger('click'); await flushPromises()
    expect(get).toHaveBeenCalledWith('entita/', { menzioni: 'senza', page: undefined })
    expect(router.currentRoute.value.query).toEqual({ menzioni: 'senza' })
    expect(wrapper.text()).toContain('Nessuna fonte in uso cita queste schede')
    await wrapper.find('.togli').trigger('click'); await flushPromises()
    expect(router.currentRoute.value.query).toEqual({})
  })

  it('REQ-UI-38 ogni attesa si vede: primo carico, ricerca, filtri, altre schede', async () => {
    const attese = sospese()
    const { wrapper } = await monta(SchedeView, {}, '/schede')
    expect(wrapper.find('.primo').text()).toBe('Carico le schede…')
    attese['entita/']({ ...d.page([d.manfredi]), count: 2, next: 'x' }); attese['entita/faccette/'](faccette)
    await flushPromises()
    expect(wrapper.find('.primo').exists()).toBe(false)
    const elenco = () => wrapper.find('.attende').attributes('aria-busy')
    expect(elenco()).toBe('false')
    await wrapper.find('.altre button').trigger('click')
    expect(wrapper.find('.altre button').attributes('aria-busy')).toBe('true')
    expect(elenco()).toBe('false')                                                       // l'elenco resta leggibile
    attese['entita/#2'](d.page([d.lucera])); await flushPromises()
    await wrapper.find('.cerca input').setValue('Manfr')
    expect(wrapper.find('.cerca input').attributes('aria-busy')).toBe('true')            // già mentre si scrive
    await new Promise(r => setTimeout(r, 300)); await flushPromises()
    expect(elenco()).toBe('true')
    attese['entita/'](d.page([d.manfredi])); await flushPromises()
    expect(wrapper.find('.cerca input').attributes('aria-busy')).toBe('false')
    expect(elenco()).toBe('false')
    expect(wrapper.find('.chip.fonte select').attributes('aria-busy')).toBe('true')      // i conteggi no, non ancora
  })

  it('REQ-UI-38 tornando si ritrova subito l\'elenco, con le pagine già aperte, e lo si rilegge', async () => {
    simulaApi(api as never, { 'entita/': (p: { page?: number }) => ({ ...d.page(p.page === 2 ? [d.lucera] : [d.manfredi]), count: 2, next: p.page === 2 ? null : 'x' }), 'entita/faccette/': faccette })
    const prima = await monta(SchedeView, {}, '/schede')
    await prima.wrapper.find('.altre button').trigger('click'); await flushPromises()
    prima.wrapper.unmount()
    let attese = sospese()
    let { wrapper } = await monta(SchedeView, {}, '/schede')
    expect(wrapper.findAll('li.carta')).toHaveLength(2)                                  // nessuna risposta è arrivata
    expect(wrapper.text()).toContain('aggiorno')
    attese['entita/']({ ...d.page([{ ...d.manfredi, label: 'Manfredi, corretto' }]), count: 2, next: 'x' }); await flushPromises()
    expect(wrapper.findAll('li.carta')).toHaveLength(2)                                  // stesso inizio: le altre restano
    expect(wrapper.text()).toContain('Manfredi, corretto')
    expect(wrapper.text()).not.toContain('aggiorno')
    wrapper.unmount()
    attese = sospese();
    ({ wrapper } = await monta(SchedeView, {}, '/schede'))
    attese['entita/'](d.page([d.lucera])); await flushPromises()                         // intanto è cambiato
    expect(wrapper.findAll('li.carta')).toHaveLength(1)
  })
})

describe('Aprire una scheda mentre l\'elenco si aggiorna', () => {
  it('REQ-UI-38 dopo un filtro le schede in vista restano apribili', async () => {
    simulaApi(api as never, { 'entita/': d.page([d.manfredi]), 'entita/faccette/': faccette })
    const { wrapper, router } = await monta(SchedeView, {}, '/schede')
    sospese()
    await wrapper.findAll('.tipi button')[1].trigger('click'); await flushPromises()
    expect(wrapper.find('.attende').attributes('aria-busy')).toBe('true')
    await wrapper.find('a.nome').trigger('click'); await flushPromises()
    expect(router.currentRoute.value.path).toBe('/schede/11')
    // il velo comune blocca il mouse (style.css), e jsdom non lo applica: qui l'elenco deve toglierlo
    const vista = readFileSync(join(process.cwd(), 'src/views/SchedeView.vue'), 'utf8')
    expect(vista).toMatch(/\.attende\[aria-busy='true'\] > \.carte \{ pointer-events: auto; \}/)
  })

  it('REQ-UI-38 una ricerca scritta e non ancora partita non annulla l\'apertura', async () => {
    simulaApi(api as never, { 'entita/': d.page([d.manfredi]), 'entita/faccette/': faccette })
    const { wrapper, router } = await monta(SchedeView, {}, '/schede')
    let apri = () => {}
    router.beforeEach(to => to.path === '/schede' || new Promise<void>(ok => { apri = ok }))   // la pagina ci mette un po'
    await wrapper.find('.cerca input').setValue('Manfr')
    await wrapper.find('a.nome').trigger('click')
    await new Promise(r => setTimeout(r, 300))
    apri(); await flushPromises()
    expect(router.currentRoute.value.path).toBe('/schede/11')
  })
})

describe('Scheda', () => {
  it('REQ-UI-38 dall\'elenco nome e segni ci sono subito; scheda e riassunto insieme, menzioni solo se si aprono', async () => {
    simulaApi(api as never, { 'entita/': d.page([d.manfredi]), 'entita/faccette/': faccette })
    const elenco = await monta(SchedeView, {}, '/schede?tipo=person')
    elenco.wrapper.unmount()
    get.mockReset()
    const attese = sospese()
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11')
    expect(wrapper.find('h1').text()).toBe('Manfredi di Svevia')
    expect(wrapper.text()).toContain('Conto menzioni, fonti e anni…')
    expect(wrapper.text()).not.toContain('non è disponibile')
    expect(wrapper.find('.indietro a').attributes('href')).toBe('/schede?tipo=person')   // con i filtri di prima
    expect(chieste().sort()).toEqual(['entita/11/', 'entita/11/profilo/'])
    attese['entita/11/profilo/'](d.profilo); attese['entita/11/'](d.manfredi); await flushPromises()
    expect(wrapper.find('.numeri').exists()).toBe(true)
    await wrapper.findAll('[role=tab]')[1].trigger('click'); await flushPromises()
    expect(chieste()).toContain('entita/11/menzioni/')
    expect(wrapper.text()).toContain('Carico le menzioni…')
    expect(wrapper.text()).not.toContain('Nessuna menzione con queste scelte')
    attese['entita/11/menzioni/'](d.menzioni); await flushPromises()
    const n = get.mock.calls.length
    await wrapper.findAll('[role=tab]')[0].trigger('click'); await flushPromises()
    await wrapper.findAll('[role=tab]')[1].trigger('click'); await flushPromises()
    expect(get.mock.calls).toHaveLength(n)                                               // già lette
  })

  it('REQ-UI-38 la risposta di una scheda lasciata non sovrascrive quella aperta; i filtri ripartono', async () => {
    const attese = sospese()
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11')
    expect(wrapper.text()).toContain('Carico la scheda…')
    await wrapper.setProps({ id: '21' }); await flushPromises()
    attese['entita/21/'](d.lucera); await flushPromises()
    attese['entita/11/'](d.manfredi); attese['entita/11/profilo/'](d.profilo); await flushPromises()
    expect(wrapper.find('h1').text()).toBe(d.lucera.label)
    expect(wrapper.find('.numeri').exists()).toBe(false)
  })

  it('REQ-UI-38 una scheda che nessuna fonte in uso cita lo dice', async () => {
    const vuoto = { ...d.profilo, menzioni: { totale: 0, dal_testo: 0, inferite: 0, per_provenienza: {} }, fonti: [], forme: [] }
    simulaApi(api as never, { 'entita/11/': d.manfredi, 'entita/11/profilo/': vuoto })
    const { wrapper } = await monta(SchedaView, { id: '11' }, '/schede/11')
    expect(wrapper.find('.senza').text()).toContain('Nessuna fonte in uso cita questa scheda')
  })
})
