// Componenti: grafo (Sigma.js), mappa (Leaflet), guscio dell'applicazione e router.
import { flushPromises, mount } from '@vue/test-utils'
import Sigma from 'sigma'
import L from 'leaflet'
import { describe, expect, it, vi } from 'vitest'
import GraphCanvas from '../src/components/GraphCanvas.vue'
import PlacesMap from '../src/components/PlacesMap.vue'
import * as d from './dati'

type Grafo = { order: number; size: number; getNodeAttributes: (n: string) => Record<string, unknown>; getEdgeAttributes: (a: string, b: string) => Record<string, unknown> }
type SigmaFinta = { graph: Grafo; handlers: Record<string, (e: { node: string }) => void>; killed: boolean }
const istanze = () => (Sigma as unknown as { istanze: SigmaFinta[] }).istanze

describe('Grafo della rete', () => {
  it('REQ-ANA-02 disegna nodi e archi con dimensione per misura e colore per comunità', () => {
    const w = mount(GraphCanvas, { props: { run: d.rete, sizeBy: 'forza', colorBy: 'comunita' } })
    const g = istanze().at(-1)!.graph
    expect(g.order).toBe(3)
    expect(g.size).toBe(2)
    const manfredi = g.getNodeAttributes('11'), lucera = g.getNodeAttributes('21')
    expect(manfredi.label).toBe('Manfredi di Svevia')
    expect(manfredi.size as number).toBeGreaterThan(lucera.size as number)
    expect(manfredi.color).not.toBe(lucera.color)                // comunità diverse
    expect(g.getEdgeAttributes('11', '12').weight).toBe(3)
    w.unmount()
    expect(istanze().at(-1)!.killed).toBe(true)
  })

  it('REQ-ANA-02 REQ-RET-05 colore per tipo e per menzioni inferite; selezione di un nodo', async () => {
    const w = mount(GraphCanvas, { props: { run: d.rete, sizeBy: 'betweenness', colorBy: 'tipo' } })
    let g = istanze().at(-1)!.graph
    expect(g.getNodeAttributes('11').color).toBe('#7a2e1d')
    expect(g.getNodeAttributes('21').color).toBe('#1d5b7a')
    await w.setProps({ colorBy: 'inferenze' })
    g = istanze().at(-1)!.graph
    expect(g.getNodeAttributes('11').color).toBe('#c9643f')
    expect(g.getNodeAttributes('12').color).toBe('#c9c1b4')
    istanze().at(-1)!.handlers.clickNode({ node: '12' })
    expect(w.emitted('select')).toEqual([['12']])
  })

  it('rete con un solo nodo e misure mancanti', () => {
    const run = { ...d.rete, nodes: [[1, 'Solo', 1, 'group', 0]] as typeof d.rete.nodes, edges: [], measures: {} }
    mount(GraphCanvas, { props: { run, sizeBy: 'forza', colorBy: 'tipo' } })
    expect(istanze().at(-1)!.graph.getNodeAttributes('1').color).toBe('#2f6b3a')
  })
})

describe('Mappa dei luoghi', () => {
  const luoghi = [{ id: 1, label: 'Lucera', lat: 41.5, lon: 15.3, weight: 4 }, { id: 2, label: 'Foggia', lat: 41.46, lon: 15.55 }]

  it('REQ-ANA-04 un marcatore per luogo e inquadratura su tutti', async () => {
    const mappa = (L as unknown as { mappa: Record<string, ReturnType<typeof vi.fn>> }).mappa
    const w = mount(PlacesMap, { props: { places: luoghi } })
    expect(L.circleMarker).toHaveBeenCalledTimes(2)
    expect(mappa.fitBounds).toHaveBeenCalledWith('limiti')
    await w.setProps({ places: [] })
    expect(L.layerGroup).toHaveBeenCalledTimes(2)
    w.unmount()
    expect(mappa.remove).toHaveBeenCalled()
  })
})

describe('Guscio dell\'applicazione', () => {
  it('REQ-NF-01 attribuzione in testata e piè di pagina, menu delle sette viste', async () => {
    const { router } = await import('../src/router')
    const App = (await import('../src/App.vue')).default
    await router.push('/amministrazione')
    await router.isReady()
    const w = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    await flushPromises()
    expect(w.find('.attribution').text()).toContain('Alessandro De Troia')
    expect(w.find('.attribution').text()).toContain('0009-0004-0661-6516')
    expect(w.find('footer').text()).toContain('AGPL-3.0-or-later')
    expect(w.findAll('nav a')).toHaveLength(6)
    expect(w.find('.demo').exists()).toBe(false)
    expect(document.title).toBe('Amministrazione – Medieval Sources Network – Alessandro De Troia')
  })
})

describe('Router', () => {
  it('REQ-UI-01 REQ-UI-07 ogni vista ha un percorso e un titolo', async () => {
    const { router } = await import('../src/router')
    const rotte = router.getRoutes()
    expect(rotte.map(r => r.name).sort()).toEqual(
      ['amministrazione', 'analisi', 'costruttore', 'fonti', 'lettore', 'revisione', 'scheda', 'schede'])
    for (const r of rotte) {
      expect(r.meta.title).toBeTruthy()
      const c = r.components!.default as unknown
      // le viste già visitate sono risolte; le altre si caricano su richiesta
      const vista = typeof c === 'function' ? (await (c as () => Promise<{ default: unknown }>)()).default : c
      expect(vista).toBeTruthy()
    }
  })
})
