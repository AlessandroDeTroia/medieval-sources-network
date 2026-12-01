// Sostituti di Sigma.js (WebGL) e Leaflet, che jsdom non può eseguire: registrano le chiamate per i test.
import { vi } from 'vitest'

vi.mock('sigma', () => {
  class Sigma {
    static istanze: Sigma[] = []
    handlers: Record<string, (e: { node: string }) => void> = {}
    killed = false
    constructor(public graph: unknown, public container: HTMLElement, public settings: unknown) { Sigma.istanze.push(this) }
    on(evento: string, fn: (e: { node: string }) => void) { this.handlers[evento] = fn; return this }
    kill() { this.killed = true }
  }
  return { default: Sigma }
})

vi.mock('graphology-layout-forceatlas2', () => ({
  default: { assign: vi.fn(), inferSettings: vi.fn(() => ({})) },
}))

vi.mock('leaflet', () => {
  const layer = () => ({ addTo: vi.fn(function (this: unknown) { return this }), remove: vi.fn(), bindTooltip: vi.fn(function (this: unknown) { return this }) })
  const mappa = { setView: vi.fn(function (this: unknown) { return this }), fitBounds: vi.fn(), remove: vi.fn() }
  const L = {
    mappa,
    map: vi.fn(() => mappa),
    tileLayer: vi.fn(() => layer()),
    circleMarker: vi.fn(() => layer()),
    layerGroup: vi.fn(() => layer()),
    latLngBounds: vi.fn(() => ({ pad: () => 'limiti' })),
  }
  return { default: L }
})
