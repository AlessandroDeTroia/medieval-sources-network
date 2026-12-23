// Esplora sul telefono: filtri e scheda di chi si sceglie in un foglio, scelta dei nodi col dito (REQ-UI-58).
import { mount } from '@vue/test-utils'
import Sigma from 'sigma'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import GraphCanvas from '../src/components/GraphCanvas.vue'
import * as api from '../src/api'
import { azzeraSessione } from '../src/sessione'
import EsploraView from '../src/views/EsploraView.vue'
import { monta as montaVista, simulaApi } from './aiuti'
import * as d from './dati'

vi.mock('../src/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(),
}))

type Finta = {
  graph: { getNodeAttributes: (n: string) => { x: number; y: number; size: number } }; handlers: Record<string, (e: unknown) => void>
  bbox: unknown; settings: { nodeReducer: (n: string, a: Record<string, unknown>) => Record<string, unknown> }
}
const ultima = () => (Sigma as unknown as { istanze: Finta[] }).istanze.at(-1)!
const dito = (x: number, y: number) => ({ x, y, original: { touches: [] } })
const puntatore = (x: number, y: number) => ({ x, y, original: {} })
const monta = (extra: Record<string, unknown> = {}) =>
  mount(GraphCanvas, { props: { run: d.rete, sizeBy: 'forza', colorBy: 'comunita', ...extra }, attachTo: document.body })
/** Un punto dello schermo appena fuori dal bordo del nodo, dal lato opposto agli altri. */
function accanto(s: Finta, n: string, scarto: number) {
  const a = s.graph.getNodeAttributes(n), v = Math.hypot(a.x, a.y) || 1, r = a.size + scarto
  return [a.x * 100 + r * a.x / v, a.y * 100 + r * a.y / v] as const
}

afterEach(() => { document.body.innerHTML = '' })

describe('Grafo col dito', () => {
  it('REQ-UI-58 un tocco vicino a un nodo lo sceglie; con il puntatore, o lontano, conta come sfondo', () => {
    const w = monta(), s = ultima()
    s.handlers.clickStage({ event: dito(...accanto(s, '11', 10)) })
    expect(w.emitted('select')?.at(-1)).toEqual(['11'])
    expect(w.emitted('deselect')).toBeUndefined()
    s.handlers.clickStage({ event: puntatore(...accanto(s, '11', 10)) })
    expect(w.emitted('deselect')).toHaveLength(1)
    s.handlers.clickStage({ event: dito(5000, 5000) })
    expect(w.emitted('deselect')).toHaveLength(2)
    expect(w.emitted('select')).toHaveLength(1)
  })

  it('REQ-UI-58 il dito che parte da un nodo muove la rete; trascina il nodo solo se è già scelto', async () => {
    const w = monta(), s = ultima()
    s.handlers.downNode({ node: '11', event: dito(0, 0) })
    expect(s.bbox).toBeNull()
    await w.setProps({ selected: '11' })
    s.handlers.downNode({ node: '11', event: dito(0, 0) })
    expect(s.bbox).not.toBeNull()
  })

  it('REQ-UI-58 il dito non spegne il resto della rete come il passaggio del puntatore', () => {
    monta()
    const s = ultima(), altro = { color: '#123456', label: 'x' }
    s.handlers.enterNode({ node: '11', event: dito(0, 0) })
    for (const [id] of d.rete.nodes) expect(s.settings.nodeReducer(String(id), altro)).toEqual(altro)
  })
})

describe('Esplora sul telefono', () => {
  beforeEach(() => {
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: q.includes('max-width: 760px'), addEventListener: vi.fn(), removeEventListener: vi.fn() }))
    vi.stubGlobal('scrollTo', vi.fn())
  })
  afterEach(() => vi.unstubAllGlobals())
  const apri = () => {
    azzeraSessione()
    simulaApi(api as never, { 'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni), 'esplora/': d.esplorazione() })
    return montaVista(EsploraView, {}, '/esplora')
  }

  it('REQ-UI-58 i filtri si aprono in un foglio e si chiudono dal pulsante, dallo sfondo o con Esc', async () => {
    const { wrapper } = await apri()
    expect(wrapper.find('.banco').classes()).toContain('telefono')
    expect(wrapper.find('.scegli-fonti').exists()).toBe(false)
    const chiudi = [() => wrapper.find('.testa-foglio button').trigger('click'), () => wrapper.find('.velo-filtri').trigger('click'),
      async () => { window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); await wrapper.vm.$nextTick() }]
    for (const via of chiudi) {
      await wrapper.find('.filtri-telefono').trigger('click')
      expect(wrapper.find('.scegli-fonti').exists()).toBe(true)
      await via()
      expect(wrapper.find('.scegli-fonti').exists()).toBe(false)
    }
  })

  it('REQ-UI-58 chi si sceglie si legge in un foglio, che si riduce al nome e chiudendosi toglie la scelta', async () => {
    const { wrapper } = await apri()
    expect(wrapper.find('.riquadro-lettura').classes()).not.toContain('foglio')
    await wrapper.find('.primi .link').trigger('click')
    const riquadro = wrapper.find('.riquadro-lettura')
    expect(riquadro.classes()).toContain('foglio')
    const [riduci, chiudi] = wrapper.findAll('.comandi-foglio button')
    await riduci.trigger('click')
    expect(riquadro.classes()).toContain('ridotto')
    expect(riduci.attributes('aria-expanded')).toBe('false')
    await chiudi.trigger('click')
    expect(riquadro.classes()).not.toContain('foglio')
    expect(wrapper.find('.schede .scelto').text()).toBe('Lettura')
  })
})
