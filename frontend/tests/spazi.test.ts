// Sezioni di Esplora da allargare e restringere (REQ-UI-60): misure ricordate, bordo da trascinare, vista.
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import BordoMobile from '../src/components/BordoMobile.vue'
import { altezzaTempo, leggiSpazi, ricordaSpazi, TEMPO_INIZIALE } from '../src/spazi'
import EsploraView from '../src/views/EsploraView.vue'
import * as d from './dati'
import { monta, simulaApi } from './aiuti'

vi.mock('../src/api', async importa => ({ ...(await importa<typeof import('../src/api')>()), get: vi.fn(), post: vi.fn(), all: vi.fn() }))
const api = await import('../src/api')

const evento = (tipo: string, x: number, y = 0) => Object.assign(new Event(tipo, { bubbles: true }), { clientX: x, clientY: y, button: 0, pointerId: 1 })
const trascina = async (el: Element, dx: number, dy = 0) => {
  el.dispatchEvent(evento('pointerdown', 100, 100)); el.dispatchEvent(evento('pointermove', 100 + dx, 100 + dy)); el.dispatchEvent(evento('pointerup', 100 + dx, 100 + dy))
  await flushPromises()
}
const memoria = () => JSON.parse(localStorage.getItem('msn-esplora') ?? 'null')
beforeEach(() => { localStorage.removeItem('msn-esplora'); altezzaTempo.value = TEMPO_INIZIALE })

describe('Misure ricordate', () => {
  it('REQ-UI-60 si rileggono; valori guasti o fuori misura non rompono la vista', () => {
    expect(leggiSpazi()).toEqual({})
    ricordaSpazi({ filtri: 300, rete: .6, filtriAperti: false })
    expect(leggiSpazi()).toEqual({ filtri: 300, rete: .6, filtriAperti: false })
    localStorage.setItem('msn-esplora', '{"filtri":9999,"lettura":"x","rete":null,"tempoAperto":"si"}')
    expect(leggiSpazi()).toEqual({ filtri: 480 })
    for (const guasto of ['non json', 'null', '3']) { localStorage.setItem('msn-esplora', guasto); expect(leggiSpazi()).toEqual({}) }
  })
})

describe('Bordo', () => {
  it('REQ-UI-60 trascinamento, tastiera, ritorno alla misura iniziale; un clic fermo non è una scelta', async () => {
    const w = mount(BordoMobile, { props: { etichetta: 'Larghezza dei filtri', valore: 20 } })
    expect(w.attributes()).toMatchObject({ role: 'separator', tabindex: '0', 'aria-orientation': 'vertical', 'aria-valuenow': '20', 'aria-label': 'Larghezza dei filtri' })
    await trascina(w.element, 0)
    expect(w.emitted('fissa')).toBeUndefined()
    await trascina(w.element, 40)
    expect(w.emitted('sposta')!.at(-1)).toEqual([40])
    expect(w.emitted('fissa')).toHaveLength(1)
    await w.trigger('keydown', { key: 'ArrowLeft', shiftKey: true })
    expect(w.emitted('sposta')!.at(-1)).toEqual([-64])
    await w.trigger('keydown', { key: 'ArrowUp' })                              // non è il suo verso
    expect(w.emitted('fissa')).toHaveLength(2)
    await w.trigger('keydown', { key: 'Enter' })
    await w.trigger('dblclick')
    expect(w.emitted('ripristina')).toHaveLength(2)
    await w.setProps({ orizzontale: true })
    await trascina(w.element, 0, -30)
    expect(w.emitted('sposta')!.at(-1)).toEqual([-30])
  })
})

describe('Esplora', () => {
  /** Una finestra di larghezza e altezza date: valgono le regole min/max delle media query usate dalla vista. */
  function finestra(w: number, h: number) {
    vi.stubGlobal('matchMedia', (regola: string) => ({
      matches: regola.split(',').some(r => [...r.matchAll(/\((min|max)-(width|height): (\d+)px\)/g)].every(([, m, lato, n]) =>
        m === 'min' ? (lato === 'width' ? w : h) >= +n : (lato === 'width' ? w : h) <= +n) && /min-|max-/.test(r)),
      addEventListener: vi.fn(), removeEventListener: vi.fn(),
    }))
  }
  const apri = async (indirizzo = '/esplora') => {
    simulaApi(api as never, { 'esplora/ambito/': d.ambito, 'reti/': d.page(d.reti), 'versioni/': d.page(d.versioni), 'esplora/': () => d.esplorazione() })
    const { wrapper } = await monta(EsploraView, {}, indirizzo)
    await flushPromises()
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      const m = this.matches('.pannello') ? [200, 500] : this.matches('.riquadro-lettura') ? [250, 500] : this.matches('.riquadro-grafo, .riquadro-mappa') ? [500, 300] : [1000, 400]
      return { width: m[0], height: m[1], top: 0, left: 0, right: m[0], bottom: m[1], x: 0, y: 0 } as DOMRect
    })
    return wrapper
  }
  const bordo = (w: Awaited<ReturnType<typeof apri>>, nome: string) => w.find(`.bordo-${nome}`)
  const aperto = (w: Awaited<ReturnType<typeof apri>>, classe: string) => w.find(classe).attributes('aria-expanded')
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals() })

  it('REQ-UI-60 su un portatile rete e mappa partono grandi: filtri e linea del tempo chiusi, a richiesta', async () => {
    finestra(1400, 700)
    let w = await apri()
    expect([aperto(w, '.apri-filtri'), aperto(w, '.apri-tempo'), aperto(w, '.apri-lettura')]).toEqual(['false', 'false', 'true'])
    expect(memoria()).toBeNull()                                                // finché non si sceglie nulla, nulla si scrive
    await w.find('.apri-filtri').trigger('click')
    expect(memoria()).toEqual({ filtriAperti: true })
    w = await apri()
    expect(aperto(w, '.apri-filtri')).toBe('true')                              // alla visita dopo si ritrova
    w = await apri('/esplora?dal=1260')
    expect(aperto(w, '.apri-tempo')).toBe('true')                               // un periodo scelto si vede
    finestra(1920, 950); localStorage.removeItem('msn-esplora')
    w = await apri()
    expect([aperto(w, '.apri-filtri'), aperto(w, '.apri-tempo')]).toEqual(['true', 'true'])
  })

  it('REQ-UI-60 i bordi cambiano le misure, le ricordano e chiudono un pannello trascinato oltre il minimo', async () => {
    finestra(1920, 950)
    const w = await apri()
    const stile = () => (w.find('.banco').element as HTMLElement).style
    await trascina(bordo(w, 'filtri').element, 60)
    expect(stile().getPropertyValue('--filtri-scelti')).toBe('260px')
    await trascina(bordo(w, 'lettura').element, -50)
    expect(stile().getPropertyValue('--lettura-scelta')).toBe('300px')
    await trascina(bordo(w, 'mappa').element, 100)
    expect(stile().getPropertyValue('--rete-fr')).toBe('0.6fr')
    await trascina(bordo(w, 'tempo').element, 0, -40)
    expect(altezzaTempo.value).toBe(90)
    expect(memoria()).toEqual({ filtri: 260, filtriAperti: true, lettura: 300, letturaAperta: true, rete: .6, tempo: 90, tempoAperto: true })
    await trascina(bordo(w, 'filtri').element, -180)
    expect(aperto(w, '.apri-filtri')).toBe('false')
    await trascina(bordo(w, 'tempo').element, 0, 200)
    expect(aperto(w, '.apri-tempo')).toBe('false')
    expect(memoria()).toMatchObject({ filtri: 260, filtriAperti: false, tempo: 90, tempoAperto: false })   // la misura resta per quando si riapre
    for (const b of ['filtri', 'lettura', 'mappa', 'tempo']) await bordo(w, b).trigger('dblclick')
    expect(memoria()).toEqual({ filtriAperti: true, letturaAperta: true, tempoAperto: false })
    expect(stile().getPropertyValue('--rete-fr')).toBe('')
  })

  it('REQ-UI-60 sul telefono si sposta solo il bordo tra rete e mappa, con una misura sua', async () => {
    finestra(390, 844)
    const w = await apri()
    expect(['filtri', 'lettura', 'tempo'].map(b => bordo(w, b).exists())).toEqual([false, false, false])
    expect(bordo(w, 'mappa').attributes('aria-orientation')).toBe('horizontal')
    await trascina(bordo(w, 'mappa').element, 0, 60)
    expect(memoria()).toEqual({ reteSopra: .6 })
  })
})
