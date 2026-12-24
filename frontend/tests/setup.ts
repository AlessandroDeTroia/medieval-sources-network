// Sostituti di Sigma.js (WebGL) e Leaflet, che jsdom non può eseguire: registrano le chiamate per i test.
import { vi } from 'vitest'

vi.mock('sigma', () => {
  type Stato = { x: number; y: number; ratio: number; angle: number }
  class Camera {
    stato: Stato = { x: 0.5, y: 0.5, ratio: 1, angle: 0 }
    chiamate: string[] = []
    getState() { return { ...this.stato } }
    animate(s: Partial<Stato>) { this.stato = { ...this.stato, ...s }; this.chiamate.push('animate'); return Promise.resolve() }
    animatedZoom() { this.stato.ratio /= 1.5; this.chiamate.push('zoom'); return Promise.resolve() }
    animatedUnzoom() { this.stato.ratio *= 1.5; this.chiamate.push('unzoom'); return Promise.resolve() }
    animatedReset() { this.stato = { x: 0.5, y: 0.5, ratio: 1, angle: 0 }; this.chiamate.push('reset'); return Promise.resolve() }
  }
  class Sigma {
    static istanze: Sigma[] = []
    handlers: Record<string, (e: never) => void> = {}
    killed = false
    camera = new Camera()
    bbox: unknown = null
    refreshes = 0
    impostazioni: Record<string, unknown> = {}
    constructor(public graph: { getNodeAttributes: (n: string) => { x: number; y: number; size: number } ; hasNode: (n: string) => boolean },
                public container: HTMLElement, public settings: Record<string, unknown>) {
      if (Sigma.senzaWebgl) throw new TypeError("Cannot read properties of null (reading 'blendFunc')")
      Sigma.istanze.push(this)
    }
    static senzaWebgl = false
    on(evento: string, fn: (e: never) => void) { this.handlers[evento] = fn; return this }
    kill() { this.killed = true }
    refresh() { this.refreshes++; return this }
    resize() { return this }
    getDimensions() { return { width: 800, height: 500 } }
    scaleSize(n = 1) { return n }
    createCanvas() { return document.createElement('canvas') }
    setSetting(k: string, v: unknown) { this.impostazioni[k] = v; return this }
    getCamera() { return this.camera }
    getBBox() { return { x: [0, 1], y: [0, 1] } }
    getCustomBBox() { return this.bbox }
    setCustomBBox(b: unknown) { this.bbox = b; return this }
    viewportToGraph(p: { x: number; y: number }) { return { x: p.x / 100, y: p.y / 100 } }
    graphToViewport(p: { x: number; y: number }) { return { x: p.x * 100, y: p.y * 100 } }
    /** La cornice della camera, da 0 a 1: qui un decimo delle coordinate del grafo, così le due non si confondono. */
    viewportToFramedGraph(p: { x: number; y: number }) { return { x: p.x / 1000, y: p.y / 1000 } }
    /** Come in Sigma tra una scelta e il disegno seguente: le coordinate sono quelle del grafo, non della cornice. */
    getNodeDisplayData(n: string) {
      if (!this.graph.hasNode(n)) return undefined
      const a = this.graph.getNodeAttributes(n)
      return { x: a.x, y: a.y, size: a.size }
    }
  }
  return { default: Sigma }
})

vi.mock('sigma/utils', () => ({
  // senza animazione: le posizioni finali subito
  animateNodes: vi.fn((g: { mergeNodeAttributes: (n: string, a: unknown) => void }, target: Record<string, unknown>, _o: unknown, fine?: () => void) => {
    for (const [n, p] of Object.entries(target)) g.mergeNodeAttributes(n, p)
    fine?.()
    return vi.fn()
  }),
}))

vi.mock('graphology-layout-forceatlas2', () => ({
  default: { assign: vi.fn(), inferSettings: vi.fn(() => ({})) },
}))

vi.mock('leaflet', () => {
  /** I segni portati sopra, dal più basso: come li disegnerebbe Leaflet. */
  const ordine: unknown[] = []
  const layer = () => {
    const l: Record<string, unknown> = {
      addTo: vi.fn(() => l), remove: vi.fn(), bindTooltip: vi.fn(() => l), bringToBack: vi.fn(() => l), setRadius: vi.fn(() => l), setStyle: vi.fn(() => l), bringToFront: vi.fn(() => { ordine.splice(0, ordine.length, ...ordine.filter(x => x !== l), l); return l }),
      isTooltipOpen: vi.fn(() => false), getTooltip: vi.fn(),
      handlers: {} as Record<string, () => void>,
    }
    l.on = vi.fn((ev: string, fn: () => void) => { (l.handlers as Record<string, () => void>)[ev] = fn; return l })
    return l
  }
  const mappa = { setView: vi.fn(function (this: unknown) { return this }), fitBounds: vi.fn(), remove: vi.fn(),
    createPane: vi.fn(() => ({ style: {} })), getZoom: vi.fn(() => 6), on: vi.fn() }
  const L = {
    mappa, ordine,
    map: vi.fn(() => mappa),
    canvas: vi.fn(() => ({})),
    tileLayer: vi.fn(() => layer()),
    geoJSON: vi.fn(() => layer()),
    circleMarker: vi.fn(() => layer()),
    polyline: vi.fn(() => layer()),
    layerGroup: vi.fn(() => layer()),
    latLngBounds: vi.fn(() => ({ pad: () => 'limiti' })),
  }
  return { default: L }
})
