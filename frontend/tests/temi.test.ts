// Temi tipografici: scelta, memoria nel browser, preferenza del sistema, colori del grafo dal tema.
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as d from './dati'

afterEach(() => {
  vi.resetModules(); vi.unstubAllGlobals(); vi.restoreAllMocks()
  localStorage.clear(); delete document.documentElement.dataset.tema
  document.documentElement.removeAttribute('style')
})

describe('Temi tipografici', () => {
  it('REQ-UI-09 quattro temi con caratteri liberi; Rubrica in partenza', async () => {
    const t = await import('../src/tema')
    expect(t.TEMI.map(x => x.id)).toEqual(['rubrica', 'leggibile', 'notturno', 'classico'])
    expect(t.temaIniziale()).toBe('rubrica')
  })

  it('REQ-UI-09 il tema scelto si applica alla pagina e resta nel browser', async () => {
    const t = await import('../src/tema')
    t.applicaTema('leggibile')
    expect(document.documentElement.dataset.tema).toBe('leggibile')
    expect(localStorage.getItem('msn-tema')).toBe('leggibile')
    expect(t.tema.value).toBe('leggibile')
    expect(t.temaIniziale()).toBe('leggibile')
    localStorage.setItem('msn-tema', 'gotico')                 // valore sconosciuto: si ignora
    expect(t.temaIniziale()).toBe('rubrica')
  })

  it('REQ-UI-09 senza scelta precedente segue la preferenza del sistema per i colori scuri', async () => {
    vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: true })))
    const t = await import('../src/tema')
    expect(t.temaIniziale()).toBe('notturno')
  })

  it('REQ-UI-09 funziona anche senza archivio del browser', async () => {
    const t = await import('../src/tema')
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('bloccato') })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('bloccato') })
    vi.stubGlobal('matchMedia', undefined)
    expect(t.temaIniziale()).toBe('rubrica')
    expect(() => t.applicaTema('notturno')).not.toThrow()
    expect(document.documentElement.dataset.tema).toBe('notturno')
  })

  it('REQ-UI-09 variabili del tema con ripiego', async () => {
    const t = await import('../src/tema')
    document.documentElement.style.setProperty('--place', ' #9db6ff ')
    expect(t.cssVar('--place', '#000')).toBe('#9db6ff')
    expect(t.cssVar('--inesistente', '#123456')).toBe('#123456')
  })

  it('REQ-UI-09 selettore del tema nella testata', async () => {
    const { router } = await import('../src/router')
    const App = (await import('../src/App.vue')).default
    await router.push('/amministrazione'); await router.isReady()
    const w = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    await flushPromises()
    expect(w.find('select[aria-label="Tema tipografico"]').exists()).toBe(false)   // nel menu dell'utente
    await w.find('.avatar').trigger('click')
    const sel = w.find('select[aria-label="Tema tipografico"]')
    expect(sel.findAll('option').map(o => o.text())).toEqual(['Rubrica', 'Leggibile', 'Notturno', 'Classico'])
    await sel.setValue('notturno')
    expect(document.documentElement.dataset.tema).toBe('notturno')
  })

  it('REQ-UI-09 REQ-ANA-02 il grafo prende colori ed etichette dal tema e si ridisegna quando cambia', async () => {
    const Sigma = (await import('sigma')).default as unknown as { istanze: { graph: { getNodeAttributes: (n: string) => Record<string, unknown> }; handlers: Record<string, () => void> }[] }
    const inchiostri: unknown[] = []
    const tela: Record<string, unknown> = { scale: vi.fn(), beginPath: vi.fn(), roundRect: vi.fn(), fill: vi.fn(), measureText: () => ({ width: 100 }), fillText: () => { inchiostri.push(tela.fillStyle) } }
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(tela as never)
    const t = await import('../src/tema')
    const GraphCanvas = (await import('../src/components/GraphCanvas.vue')).default
    const root = document.documentElement.style
    root.setProperty('--graph-palette', '#111111,#222222'); root.setProperty('--graph-label', '#eeeeee')
    root.setProperty('--pers', '#ff8f70')
    const w = mount(GraphCanvas, { props: { run: d.rete, sizeBy: 'forza', colorBy: 'comunita' } })
    let s = Sigma.istanze.at(-1)!
    expect(s.graph.getNodeAttributes('11').color).toBe('#111111')
    expect(s.graph.getNodeAttributes('21').color).toBe('#222222')
    s.handlers.afterRender()
    expect(inchiostri.at(-1)).toBe('#eeeeee')
    // cambiare tema o colore aggiorna gli attributi dello stesso grafo: niente nuovo disegno, niente nuova disposizione
    const prima = Sigma.istanze.length
    root.setProperty('--graph-label', '#dddddd')
    t.applicaTema('notturno'); await flushPromises()
    expect(Sigma.istanze.length).toBe(prima)
    s.handlers.afterRender()
    expect(inchiostri.at(-1)).toBe('#dddddd')
    await w.setProps({ colorBy: 'tipo' })
    expect(Sigma.istanze.length).toBe(prima)
    expect(s.graph.getNodeAttributes('11').color).toBe('#ff8f70')
  })

  it('REQ-ANA-32 i legami restano di un grigio chiaro, vicino a quello del tema', async () => {
    const Sigma = (await import('sigma')).default as unknown as { istanze: { graph: { forEachEdge: (f: (e: string, a: Record<string, unknown>) => void) => void } }[] }
    const GraphCanvas = (await import('../src/components/GraphCanvas.vue')).default
    const root = document.documentElement.style
    root.setProperty('--graph-edge', '#d0d0d0'); root.setProperty('--graph-label', '#000000')
    mount(GraphCanvas, { props: { run: d.rete, sizeBy: 'forza', colorBy: 'tipo' } })
    const colori: unknown[] = []
    Sigma.istanze.at(-1)!.graph.forEachEdge((_e, a) => colori.push(a.color))
    expect(new Set(colori)).toEqual(new Set(['#bbbbbb']))
    root.removeProperty('--graph-edge'); root.removeProperty('--graph-label')
  })

  it('REQ-ANA-02 archi con peso aoristico minore di uno restano visibili', async () => {
    const Sigma = (await import('sigma')).default as unknown as { istanze: { graph: { getEdgeAttributes: (a: string, b: string) => Record<string, number> } }[] }
    const GraphCanvas = (await import('../src/components/GraphCanvas.vue')).default
    mount(GraphCanvas, { props: { run: { ...d.rete, edges: [[11, 12, 0.25]] as typeof d.rete.edges }, sizeBy: 'forza', colorBy: 'tipo' } })
    expect(Sigma.istanze.at(-1)!.graph.getEdgeAttributes('11', '12').size).toBeGreaterThanOrEqual(0.5)
  })
})
