// Comandi del grafo in Esplora: muovere la rete, disposizioni, reti grandi (REQ-ANA-13).
import { flushPromises, mount } from '@vue/test-utils'
import Sigma from 'sigma'
import forceAtlas2 from 'graphology-layout-forceatlas2'
import { animateNodes } from 'sigma/utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import GraphCanvas from '../src/components/GraphCanvas.vue'
import type { GraphData } from '../src/api'
import { spessoreLegami } from '../src/rete'
import * as d from './dati'

// Supervisore finto di ForceAtlas2 nel Web Worker: registra il grafo su cui lavora; il test fa le «iterazioni»
type Supervisore = { graph: { updateEachNodeAttributes: (f: (n: string, a: Attr) => Attr) => void }; avviato: boolean; ucciso: boolean }
const supervisori: Supervisore[] = []
vi.mock('graphology-layout-forceatlas2/worker', () => ({
  default: class {
    avviato = false
    ucciso = false
    constructor(public graph: unknown) { supervisori.push(this as unknown as Supervisore) }
    start() { this.avviato = true }
    kill() { this.ucciso = true }
  },
}))

type Attr = Record<string, unknown> & { x: number; y: number; size: number; color: string }
type Grafo = { order: number; size: number; getNodeAttributes: (n: string) => Attr; edge: (a: string, b: string) => string; hasNode: (n: string) => boolean }
type Finta = {
  graph: Grafo; handlers: Record<string, (e: unknown) => void>; killed: boolean; refreshes: number; bbox: unknown
  settings: { nodeReducer: (n: string, a: Attr) => Attr; edgeReducer: (e: string, a: Attr) => Attr; hideEdgesOnMove: boolean }
  camera: { stato: { x: number; y: number; ratio: number }; chiamate: string[] }
}
const istanze = () => (Sigma as unknown as { istanze: Finta[] }).istanze
const ultima = () => istanze().at(-1)!
const attendi = (ms = 30) => new Promise(r => setTimeout(r, ms))
const pulsante = (w: ReturnType<typeof mount>, testo: string) => w.findAll('button').find(b => b.text().startsWith(testo))!
const monta = (run: GraphData = d.rete, extra: Record<string, unknown> = {}) =>
  mount(GraphCanvas, { props: { run, sizeBy: 'forza', colorBy: 'comunita', ...extra }, attachTo: document.body })

function reteGrande(n: number): GraphData {
  const nodes = Array.from({ length: n }, (_, i) => [i, `N${i}`, 1, 'person', 0] as GraphData['nodes'][number])
  const edges = Array.from({ length: n - 1 }, (_, i) => [i, i + 1, 1] as GraphData['edges'][number])
  const measures = Object.fromEntries(nodes.map(([id]) => [String(id), { forza: 1, comunita: id % 3 }]))
  return { sha256: 'b'.repeat(64), nodes, edges, measures }
}

afterEach(() => { vi.mocked(forceAtlas2.assign).mockClear(); document.body.innerHTML = '' })

describe('Grafo: stile senza ridisegnare', () => {
  it('REQ-ANA-13 dimensione, colore e nodo scelto aggiornano lo stesso grafo, senza nuova disposizione', async () => {
    const w = monta()
    const s = ultima(), quante = istanze().length
    const prima = { ...s.graph.getNodeAttributes('11') }
    const galvano = s.graph.getNodeAttributes('12').size
    expect(forceAtlas2.assign).toHaveBeenCalledTimes(1)             // rete piccola: disposta subito
    await w.setProps({ sizeBy: 'betweenness' })
    await w.setProps({ colorBy: 'tipo' })
    await w.setProps({ focus: 12, selected: '21' })
    expect(istanze().length).toBe(quante)
    expect(forceAtlas2.assign).toHaveBeenCalledTimes(1)
    const dopo = s.graph.getNodeAttributes('11')
    expect([dopo.x, dopo.y]).toEqual([prima.x, prima.y])
    expect(s.graph.getNodeAttributes('12').size).toBeLessThan(galvano)   // betweenness 0: il nodo rimpicciolisce
    expect(s.graph.getNodeAttributes('12').forceLabel).toBe(true)
    expect(s.graph.getNodeAttributes('21').highlighted).toBe(true)
    expect(s.graph.getNodeAttributes('11').forceLabel).toBeUndefined()
    expect(s.camera.chiamate).toContain('animate')                 // il nodo scelto da fuori si porta al centro
  })

  it('REQ-ANA-35 chi muore nel periodo ha l\'anno nel nome e un cerchio attorno; tolto il periodo torna com\'era', async () => {
    const archi: number[][] = []
    const tela = { scale: vi.fn(), setLineDash: vi.fn(), beginPath: vi.fn(), stroke: vi.fn(), arc: (...a: number[]) => { archi.push(a) },
      measureText: () => ({ width: 100 }), roundRect: vi.fn(), fill: vi.fn(), fillText: vi.fn() }
    const spia = vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(tela as never)
    const w = monta(d.rete, { morti: new Map([[12, '1268']]) })
    const s = ultima(), quante = istanze().length
    const nome = d.rete.nodes.find(n => n[0] === 12)![1]
    expect(s.graph.getNodeAttributes('12').label).toBe(`${nome} †1268`)
    s.handlers.afterRender(undefined)
    expect(archi).toHaveLength(1)
    expect(archi[0][2]).toBe(s.graph.getNodeAttributes('12').size + 3)
    await w.setProps({ morti: new Map() })
    s.handlers.afterRender(undefined)
    expect(archi).toHaveLength(1)
    expect(s.graph.getNodeAttributes('12').label).toBe(nome)
    expect(istanze().length).toBe(quante)                          // stesso grafo, nessuna nuova disposizione
    spia.mockRestore()
  })

  it('REQ-UI-66 i nomi hanno un fondo, non si coprono e chi è scelto è in grassetto; Sigma non scrive i suoi', async () => {
    const testi: { t: string; font: string }[] = [], fondi: number[][] = []
    const tela: Record<string, unknown> = { scale: vi.fn(), beginPath: vi.fn(), fill: vi.fn(), measureText: (t: string) => ({ width: t.length * 50 }),
      roundRect: (...q: number[]) => { fondi.push(q) }, fillText: (t: string) => { testi.push({ t, font: String(tela.font) }) } }
    const spia = vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(tela as never)
    const w = monta()
    const s = ultima()
    expect((s.settings as Record<string, unknown>).renderLabels).toBe(false)
    d.rete.nodes.forEach(([id], i) => Object.assign(s.graph.getNodeAttributes(String(id)), { x: 3, y: 2 + i * .05 }))   // quasi uno sull'altro
    await w.setProps({ selected: '12' })
    testi.length = fondi.length = 0
    s.handlers.afterRender(undefined)
    expect(testi[0].t).toBe(d.rete.nodes.find(n => n[0] === 12)![1])          // chi è scelto prende posto per primo
    expect(testi[0].font).toMatch(/^700 /)
    expect(testi.slice(1).every(t => t.font.startsWith('400 '))).toBe(true)
    expect(fondi).toHaveLength(testi.length)
    expect(testi.length).toBeGreaterThan(1)
    fondi.forEach(([x, y, l, h], i) => fondi.slice(i + 1).forEach(([x2, y2, l2, h2]) =>
      expect(x < x2 + l2 && x2 < x + l && y < y2 + h2 && y2 < y + h).toBe(false)))
    spia.mockRestore()
  })

  it('REQ-ANA-36 ponti in rosso e con il nome, centri scuri di grandezza media, legami tra gruppi in tinta', () => {
    const run: GraphData = { ...d.rete, sha256: 'e'.repeat(64), nodes: [1, 2, 3, 4].map(i => [i, `N${i}`, 1, 'person', 0]), edges: [[1, 2, 1], [2, 3, 1], [1, 4, 1]],
      measures: { 1: { comunita: 1 }, 2: { comunita: 1 }, 3: { comunita: 2 }, 4: { comunita: 1 } } }
    monta(run, { sizeBy: 'ponte', colorBy: 'ponti', ponti: { centri: [1], primi: [2], valori: new Map([[1, 90], [2, 3], [3, 0], [4, 0]]) } })
    const g = ultima().graph as Grafo & { getEdgeAttributes: (e: string) => Attr }
    const nodo = (n: string) => g.getNodeAttributes(n)
    expect(nodo('2').color).toBe('#b0391d')
    expect(nodo('2').forceLabel).toBe(true)
    expect(nodo('1').color).not.toBe(nodo('4').color)
    expect(nodo('2').size).toBeGreaterThan(nodo('1').size)                             // il centro non schiaccia i ponti
    expect(nodo('1').size).toBeGreaterThan(nodo('4').size)
    const arco = (a: string, b: string) => g.getEdgeAttributes(g.edge(a, b)).color
    expect(arco('2', '3')).not.toBe(arco('1', '2'))                                    // solo il passaggio tra gruppi
    expect(arco('1', '4')).toBe(arco('1', '2'))
  })

  it('REQ-ANA-13 cambiando rete le posizioni dei nodi rimasti si conservano', async () => {
    const w = monta()
    ultima().handlers.downNode({ node: '12' })
    ultima().handlers.moveBody({ event: { x: 250, y: -100, preventSigmaDefault: vi.fn(), original: { preventDefault: vi.fn(), stopPropagation: vi.fn() } } })
    ultima().handlers.upStage({})
    await w.setProps({ run: { ...d.rete, sha256: 'c'.repeat(64), nodes: [...d.rete.nodes, [13, 'Giordano Lancia', 3, 'person', 0]], edges: [...d.rete.edges, [12, 13, 1]] } })
    const g = ultima().graph
    expect(g.order).toBe(4)
    expect([g.getNodeAttributes('12').x, g.getNodeAttributes('12').y]).toEqual([2.5, -1])
    // il nodo nuovo nasce vicino al suo vicino già disposto, poi la disposizione lo sistema
    expect(Math.abs(g.getNodeAttributes('13').x - 2.5)).toBeLessThan(0.05)
    expect(forceAtlas2.assign).toHaveBeenCalledTimes(2)
  })
})

describe('Grafo: muovere la rete', () => {
  it('REQ-ANA-13 zoom, inquadratura e frecce da tastiera', async () => {
    const w = monta()
    const cam = ultima().camera
    await w.find('button[aria-label=Avvicina]').trigger('click')
    await w.find('button[aria-label=Allontana]').trigger('click')
    await pulsante(w, 'Adatta').trigger('click')
    expect(cam.chiamate).toEqual(['zoom', 'unzoom', 'reset'])
    const tela = w.find('.grafo-canvas')
    await tela.trigger('keydown', { key: '+' })
    await tela.trigger('keydown', { key: 'ArrowRight' })
    expect(cam.stato.x).toBeCloseTo(0.5 + 0.1 / 1.5)
    await tela.trigger('keydown', { key: 'ArrowUp' })
    await tela.trigger('keydown', { key: 'ArrowLeft' })
    await tela.trigger('keydown', { key: 'ArrowDown' })
    await tela.trigger('keydown', { key: '-' })
    await tela.trigger('keydown', { key: '0' })
    await tela.trigger('keydown', { key: 'x' })                       // altri tasti: nulla
    expect(cam.chiamate.at(-1)).toBe('reset')
  })

  it('REQ-ANA-13 trascinare un nodo blocca la cornice e ne ricorda la posizione', () => {
    monta()
    const s = ultima()
    const evento = { x: 100, y: 50, preventSigmaDefault: vi.fn(), original: { preventDefault: vi.fn(), stopPropagation: vi.fn() } }
    s.handlers.moveBody({ event: evento })                           // nessun nodo preso: la rete si sposta come sempre
    expect(evento.preventSigmaDefault).not.toHaveBeenCalled()
    s.handlers.downNode({ node: '21' })
    expect(s.bbox).not.toBeNull()
    s.handlers.moveBody({ event: evento })
    expect(evento.preventSigmaDefault).toHaveBeenCalled()
    expect([s.graph.getNodeAttributes('21').x, s.graph.getNodeAttributes('21').y]).toEqual([1, 0.5])
    s.handlers.upNode({})
    expect(s.bbox).toBeNull()
    s.handlers.upStage({})                                           // rilascio senza trascinamento: nulla
  })

  it('REQ-ANA-13 passando sopra un nodo restano in vista i suoi legami', () => {
    monta()
    const s = ultima()
    const a = (n: string) => s.graph.getNodeAttributes(n)
    expect(s.settings.nodeReducer('21', a('21')).color).toBe(a('21').color)
    s.handlers.enterNode({ node: '12' })
    expect(s.settings.nodeReducer('11', a('11')).label).toBe('Manfredi di Svevia')     // vicino
    expect(s.settings.nodeReducer('21', a('21')).label).toBe('')                       // lontano: spento
    expect(s.settings.edgeReducer(s.graph.edge('11', '12'), { size: 1 } as Attr).hidden).toBeUndefined()
    expect(s.settings.edgeReducer(s.graph.edge('11', '21'), { size: 1 } as Attr).hidden).toBe(true)
    s.handlers.leaveNode({})
    expect(s.settings.nodeReducer('21', a('21')).label).toBe('Lucera')
    expect(s.settings.edgeReducer(s.graph.edge('11', '21'), { size: 1 } as Attr).hidden).toBeUndefined()
    expect(s.refreshes).toBeGreaterThan(0)
  })

  it('REQ-ANA-13 REQ-ANA-22 chi si sceglie da un elenco va al centro della vista, e la rete non sparisce', async () => {
    const w = monta()
    const s = ultima()
    // una rete larga: usate come posto della camera, queste coordinate la porterebbero su un riquadro vuoto
    Object.assign(s.graph.getNodeAttributes('12'), { x: 6, y: 4 })
    await w.setProps({ selected: '12', accesi: [12] })
    expect(s.camera.chiamate).toEqual(['animate'])
    expect(s.camera.stato.x).toBeCloseTo(0.6)
    expect(s.camera.stato.y).toBeCloseTo(0.4)
    await w.setProps({ selected: '999' })                            // non disegnato: la vista resta dov'è
    expect(s.camera.chiamate).toEqual(['animate'])
  })

  it('REQ-ANA-13 trova un nodo per nome e lo porta al centro', async () => {
    const w = monta()
    const input = w.find('input[type=search]')
    await input.setValue('galvano')
    await w.find('form').trigger('submit')
    expect(w.emitted('select')).toEqual([['12']])
    expect(ultima().camera.chiamate).toEqual(['animate'])
    await w.setProps({ selected: '12' })                             // già inquadrato: non si rianima
    expect(ultima().camera.chiamate).toEqual(['animate'])
    await input.setValue('Lucera'); await w.find('form').trigger('submit')
    expect(w.emitted('select')!.at(-1)).toEqual(['21'])
    await input.setValue('Federico'); await w.find('form').trigger('submit')
    expect(w.text()).toContain('nessun nodo con questo nome')
    await input.setValue(' '); await w.find('form').trigger('submit')
    expect(w.text()).not.toContain('nessun nodo con questo nome')
    ultima().handlers.clickNode({ node: '11' })
    await w.setProps({ selected: '11' })
    expect(ultima().camera.chiamate).toHaveLength(2)                // scelto sul grafo: resta dov'è
  })

  it('REQ-ANA-13 un clic sullo sfondo, o Esc, toglie la scelta; chi non è disegnato si cerca fuori dal grafo', async () => {
    const w = monta(d.rete, { selected: '11' })
    ultima().handlers.clickStage({})
    expect(w.emitted('deselect')).toHaveLength(1)
    await w.find('.grafo-canvas').trigger('keydown', { key: 'Escape' })
    expect(w.emitted('deselect')).toHaveLength(2)
    // non trovato tra i nodi: lo si dice a chi usa il grafo, che può mostrare altro al posto dell'avviso
    const conSpazio = mount(GraphCanvas, { props: { run: d.rete, sizeBy: 'forza', colorBy: 'comunita' },
      slots: { trovati: '<p class="altrove">cerco altrove</p>' }, attachTo: document.body })
    await conSpazio.find('input[type=search]').setValue('Federico')
    await conSpazio.find('form').trigger('submit')
    expect(conSpazio.emitted('nonTrovato')).toEqual([['Federico']])
    expect(conSpazio.find('.altrove').exists()).toBe(true)
    expect(conSpazio.text()).not.toContain('nessun nodo con questo nome')
    await conSpazio.find('input[type=search]').setValue('Feder')                    // si riscrive: l'esito sparisce
    expect(conSpazio.find('.altrove').exists()).toBe(false)
  })

  it('REQ-ANA-15 relazioni dichiarate sopra la co-presenza, con il colore del livello; via le relazioni, la rete torna com\'era', async () => {
    const w = monta(d.rete, { relazioni: [{ a: 11, b: 12, colore: '#123456' }, { a: 12, b: 21, colore: '#654321' }, { a: 11, b: 99, colore: '#000' }] })
    const s = ultima()
    const g = s.graph as unknown as Grafo & { size: number; getEdgeAttributes: (e: string) => Attr; hasEdge: (a: string, b: string) => boolean }
    expect(g.size).toBe(3)                                                         // 12–21 non è citata insieme: un arco in più
    const gia = s.settings.edgeReducer(g.edge('11', '12'), g.getEdgeAttributes(g.edge('11', '12')))
    expect([gia.color, gia.size <= 2, gia.zIndex]).toEqual(['#899aab', true, 2])      // leggera: il colore del livello sfumato (REQ-UI-43)
    expect(g.getEdgeAttributes(g.edge('12', '21'))).toMatchObject({ weight: 0, soloRelazione: true })
    expect(s.settings.edgeReducer(g.edge('11', '21'), g.getEdgeAttributes(g.edge('11', '21'))).color).not.toBe('#123456')
    await w.setProps({ accesi: [11, 12] })                                          // le relazioni restano in vista anche fuori dagli accesi
    expect(s.settings.edgeReducer(g.edge('12', '21'), g.getEdgeAttributes(g.edge('12', '21'))).hidden).toBeUndefined()
    await w.setProps({ selected: '21' })                                            // scelto un nodo: solo le sue relazioni
    expect(s.settings.edgeReducer(g.edge('11', '12'), g.getEdgeAttributes(g.edge('11', '12'))).hidden).toBe(true)
    expect(s.settings.edgeReducer(g.edge('12', '21'), g.getEdgeAttributes(g.edge('12', '21'))).hidden).toBeUndefined()
    await w.setProps({ relazioni: null })
    expect(g.size).toBe(2)
    expect(g.getEdgeAttributes(g.edge('11', '12')).relazione).toBeUndefined()
  })

  it('REQ-UI-43 le relazioni sono leggere nella rete intera e a colore pieno per il nodo sotto il puntatore o scelto', async () => {
    const w = monta(d.rete, { relazioni: [{ a: 11, b: 12, colore: '#123456' }] })
    const s = ultima()
    const g = s.graph as unknown as Grafo & { getEdgeAttributes: (e: string) => Attr; on: (e: string, f: (p: { hints?: { attributes?: string[] } }) => void) => void }
    const arco = () => s.settings.edgeReducer(g.edge('11', '12'), { ...g.getEdgeAttributes(g.edge('11', '12')), size: 9 })
    expect(arco()).toMatchObject({ color: '#899aab', size: 1.3 })                     // anche se il legame pesa molto
    s.handlers.enterNode({ node: '11' })
    expect(arco()).toMatchObject({ color: '#123456', size: 2.4 })
    s.handlers.leaveNode({ node: '11' })
    expect(arco().color).toBe('#899aab')
    await w.setProps({ selected: '11' })
    expect(arco().color).toBe('#123456')
    // spegnere le relazioni chiede a Sigma di reindicizzare gli archi: senza, il disegno si fermava con un errore
    const avvisi: unknown[] = []
    g.on('eachEdgeAttributesUpdated', p => avvisi.push(p.hints?.attributes))
    await w.setProps({ relazioni: null })
    expect(avvisi.length).toBeGreaterThan(0)
    expect(avvisi.every(x => (x as string[] | undefined)?.includes('zIndex'))).toBe(true)
  })

  it('REQ-UI-61 con molti legami le linee diventano trasparenti e sottili, i legami forti e quelli di chi si sceglie restano leggibili', async () => {
    const n = 60, nodi = Array.from({ length: n }, (_, i) => [i, `N${i}`, 1, 'person', 0] as GraphData['nodes'][number])
    const archi: GraphData['edges'] = []
    for (let a = 0; a < n; a++) for (let b = a + 1; b < n; b++) archi.push([a, b, a === 0 && b === 1 ? 20 : 1])
    const measures = Object.fromEntries(nodi.map(([id]) => [String(id), d.rete.measures['11']]))
    const opaco = (c: unknown) => String(c).length === 9 ? parseInt(String(c).slice(7), 16) / 255 : 1
    const w = monta({ sha256: '9'.repeat(64), nodes: nodi, edges: archi, measures })
    const s = ultima(), g = s.graph as unknown as Grafo & { getEdgeAttributes: (e: string) => Attr }
    const arco = (a: string, b: string) => s.settings.edgeReducer(g.edge(a, b), g.getEdgeAttributes(g.edge(a, b)))
    expect(opaco(arco('2', '3').color)).toBeLessThan(.4)
    expect(opaco(arco('0', '1').color)).toBeGreaterThan(1.8 * opaco(arco('2', '3').color))      // il legame più ripetuto
    expect(Number(arco('2', '3').size)).toBeLessThan(.8 * spessoreLegami(archi.map(e => e[2]))(1))
    await w.setProps({ selected: '2' })
    expect(opaco(arco('2', '3').color)).toBeGreaterThanOrEqual(.49)
    expect(opaco(arco('4', '5').color)).toBeLessThan(.4)
    s.handlers.enterNode({ node: '4' })
    expect(opaco(arco('4', '5').color)).toBeGreaterThanOrEqual(.49)
    s.handlers.leaveNode({ node: '4' })
    await w.setProps({ selected: null, accesi: [5, 6, 7] })                          // tre legami soli: tornano pieni
    expect(opaco(arco('5', '6').color)).toBe(1)
    expect(arco('5', '9').hidden).toBe(true)
    // una rete piccola resta com'era, a tinta piena
    monta(d.rete)
    const s2 = ultima(), g2 = s2.graph as unknown as typeof g
    expect(opaco(g2.getEdgeAttributes(g2.edge('11', '12')).color)).toBe(1)
  })

  it('REQ-ANA-17 un clic su un legame lo sceglie e lo mette in risalto; le relazioni inferite a tinta chiara', async () => {
    const w = monta(d.rete, { relazioni: [{ a: 11, b: 12, colore: '#123456', inferita: true }, { a: 12, b: 21, colore: '#654321' }] })
    const s = ultima()
    const g = s.graph as unknown as Grafo & { getEdgeAttributes: (e: string) => Attr }
    expect((s.settings as unknown as { enableEdgeEvents: boolean }).enableEdgeEvents).toBe(true)
    const arco = (a: string, b: string) => s.settings.edgeReducer(g.edge(a, b), g.getEdgeAttributes(g.edge(a, b)))
    expect(arco('11', '12').color).toBe('#b8c2cc')                                  // inferita: il colore del livello, più chiaro
    expect(arco('12', '21').color).toBe('#b2a190')                                  // dichiarata: più deciso
    s.handlers.clickEdge({ edge: g.edge('12', '21') })
    expect(w.emitted('selectEdge')).toEqual([[12, 21]])
    await w.setProps({ legame: [21, 12] })                                          // l'ordine non conta
    expect(arco('12', '21')).toMatchObject({ size: 4, zIndex: 3 })
    expect(arco('12', '21').color).not.toBe('#b2a190')
    await w.setProps({ legame: [11, 99] })                                          // un legame fuori dal grafo non segna nulla
    expect(arco('12', '21').color).toBe('#b2a190')
    // scelto un legame, restano solo le relazioni dei suoi due nodi
    const quattro: GraphData = { ...d.rete, nodes: [...d.rete.nodes, [13, 'Riccardo Filangieri', 2, 'person', 0]], edges: [...d.rete.edges, [12, 13, 1]] }
    await w.setProps({ run: quattro, relazioni: [{ a: 11, b: 12, colore: '#123456' }, { a: 12, b: 13, colore: '#654321' }], legame: [11, 21] })
    const s2 = ultima(), g2 = s2.graph as unknown as Grafo & { getEdgeAttributes: (e: string) => Attr }
    const arco2 = (a: string, b: string) => s2.settings.edgeReducer(g2.edge(a, b), g2.getEdgeAttributes(g2.edge(a, b)))
    expect([arco2('11', '12').hidden, arco2('12', '13').hidden]).toEqual([undefined, true])
    await w.setProps({ legame: null })
    expect(arco2('12', '13').hidden).toBeUndefined()
  })

  it('REQ-UI-43 accese le relazioni, chi era ai margini si avvicina ai suoi parenti; la componente principale resta ferma', async () => {
    const con = (archi: number[][]): GraphData => ({ ...d.rete, nodes: [...d.rete.nodes, [13, 'Riccardo Filangieri', 2, 'person', 0], [14, 'Pietro', 1, 'person', 0]],
      edges: [...d.rete.edges, ...archi] as GraphData['edges'] })
    const w = monta(con([]))
    const fermi = () => Object.fromEntries(['11', '12', '21', '13', '14'].map(n => [n, ultima().graph.getNodeAttributes(n).fixed]))
    vi.mocked(forceAtlas2.assign).mockClear()
    await w.setProps({ run: con([[12, 21, 1]]), fissa: true }); await flushPromises()   // un legame dentro la parte principale: niente si muove
    expect(forceAtlas2.assign).not.toHaveBeenCalled()
    await w.setProps({ run: con([[12, 21, 1], [11, 13, 1]]) })                          // Riccardo era isolato: si muove, con Pietro
    expect(fermi()).toEqual({ 11: true, 12: true, 21: true, 13: false, 14: false })
    await vi.waitFor(() => expect(forceAtlas2.assign).toHaveBeenCalled())
    w.unmount()
  })

  it('REQ-ANA-17 con «fissa» accendere un livello non muove i nodi già disposti', async () => {
    const w = monta()
    const prima = ultima()
    const dove = (s: Finta, n: string) => { const a = s.graph.getNodeAttributes(n); return [a.x, a.y] }
    const noti = ['11', '12', '21'].map(n => dove(prima, n))
    vi.mocked(forceAtlas2.assign).mockClear()
    const conNuovo: GraphData = { ...d.rete, nodes: [...d.rete.nodes, [13, 'Riccardo Filangieri', 2, 'person', 0]], edges: [...d.rete.edges, [11, 13, 1]] }
    await w.setProps({ run: conNuovo, fissa: true }); await flushPromises()
    const dopo = ultima()
    expect(dopo).not.toBe(prima)
    expect(forceAtlas2.assign).not.toHaveBeenCalled()                               // niente forze: la figura resta quella
    expect(['11', '12', '21'].map(n => dove(dopo, n))).toEqual(noti)
    const [x, y] = dove(dopo, '13'), [x11, y11] = dove(dopo, '11')
    expect(Math.hypot(x - x11, y - y11)).toBeLessThan(0.1)                           // il nuovo accanto al suo vicino
    await w.setProps({ run: { ...conNuovo, nodes: [...conNuovo.nodes, [14, 'Pietro', 1, 'person', 0]] }, fissa: false }); await flushPromises()
    expect(forceAtlas2.assign).toHaveBeenCalled()                                    // senza «fissa» le forze ripartono
  })

  it('REQ-ANA-13 schermo intero', async () => {
    const w = monta()
    const el = w.find('.grafo-wrap').element as HTMLElement & { requestFullscreen: () => Promise<void> }
    let pieno: Element | null = null
    Object.defineProperty(document, 'fullscreenElement', { configurable: true, get: () => pieno })
    el.requestFullscreen = vi.fn(async () => { pieno = el; document.dispatchEvent(new Event('fullscreenchange')) })
    document.exitFullscreen = vi.fn(async () => { pieno = null; document.dispatchEvent(new Event('fullscreenchange')) })
    await pulsante(w, 'Schermo intero').trigger('click'); await flushPromises()
    expect(w.find('.grafo-wrap').classes()).toContain('pieno')
    await pulsante(w, 'Esci dallo schermo intero').trigger('click'); await flushPromises()
    expect(w.find('.grafo-wrap').classes()).not.toContain('pieno')
    el.requestFullscreen = vi.fn(async () => { throw new Error('negato') })
    await pulsante(w, 'Schermo intero').trigger('click'); await flushPromises()
    expect(w.find('.grafo-wrap').classes()).not.toContain('pieno')
  })
})

describe('Grafo: disposizioni', () => {
  it('REQ-ANA-13 cerchio con le comunità contigue, comunità annidate, distanziamento', async () => {
    const w = monta()
    const g = ultima().graph
    await pulsante(w, 'Cerchio').trigger('click')
    const r = (n: string) => Math.hypot(g.getNodeAttributes(n).x, g.getNodeAttributes(n).y)
    expect(r('11')).toBeCloseTo(r('12'))
    expect(r('11')).toBeCloseTo(r('21'))
    // comunità 0 (Manfredi, poi Galvano: più grande prima), poi comunità 1
    expect(g.getNodeAttributes('11').y).toBeCloseTo(0)
    expect(g.getNodeAttributes('11').x).toBeGreaterThan(0)
    await pulsante(w, 'Comunità').trigger('click')
    const pack = ['11', '12', '21'].map(n => [g.getNodeAttributes(n).x, g.getNodeAttributes(n).y])
    await pulsante(w, 'Comunità').trigger('click')
    expect(['11', '12', '21'].map(n => [g.getNodeAttributes(n).x, g.getNodeAttributes(n).y])).toEqual(pack)   // stessa figura
    await pulsante(w, 'Distanzia').trigger('click')
    expect(animateNodes).toHaveBeenCalledTimes(4)
    for (const n of ['11', '12', '21']) expect(Number.isFinite(g.getNodeAttributes(n).x)).toBe(true)
  })

  it('REQ-ANA-13 movimento ridotto: le disposizioni arrivano senza animazione', async () => {
    const prima = window.matchMedia
    window.matchMedia = vi.fn(() => ({ matches: true })) as never
    vi.mocked(animateNodes).mockClear()
    const w = monta()
    await pulsante(w, 'Cerchio').trigger('click')
    expect(animateNodes).not.toHaveBeenCalled()
    await w.find('button[aria-label=Avvicina]').trigger('click')
    window.matchMedia = prima
  })

  it('REQ-ANA-13 ForceAtlas2 a fette: si avvia, si ferma, ricomincia da capo', async () => {
    const w = monta()
    vi.mocked(forceAtlas2.assign).mockClear()
    await pulsante(w, 'Forze').trigger('click')
    await attendi()
    expect(w.text()).toMatch(/Ferma \(\d+\)/)
    expect(w.text()).toContain('Disposizione in corso')
    const fatte = vi.mocked(forceAtlas2.assign).mock.calls.length
    expect(fatte).toBeGreaterThan(1)
    await pulsante(w, 'Ferma').trigger('click')
    await attendi()
    expect(vi.mocked(forceAtlas2.assign).mock.calls.length).toBe(fatte)
    expect(pulsante(w, 'Forze').exists()).toBe(true)
    await pulsante(w, 'Da capo').trigger('click')
    await attendi(100)                                               // 300 iterazioni, poi si ferma da sé
    const iterazioni = vi.mocked(forceAtlas2.assign).mock.calls.slice(fatte).reduce((s, [, o]) => s + (o as { iterations: number }).iterations, 0)
    expect(iterazioni).toBeGreaterThanOrEqual(300)
    expect(w.text()).not.toContain('Disposizione in corso')
    w.unmount()
  })

  it('REQ-ANA-13 rete grande: disposizione a fette senza bloccare, archi nascosti durante lo spostamento', async () => {
    const w = monta(reteGrande(3200))
    const s = ultima()
    expect(forceAtlas2.assign).not.toHaveBeenCalled()               // nessun calcolo sincrono
    expect(s.settings.hideEdgesOnMove).toBe(true)
    await flushPromises()
    expect(w.text()).toContain('Disposizione in corso')
    await attendi()
    expect(forceAtlas2.assign).toHaveBeenCalled()
    s.handlers.downNode({ node: '5' })                               // prendere un nodo ferma la disposizione
    await flushPromises()
    expect(w.text()).not.toContain('Disposizione in corso')
    w.unmount()
    expect(s.killed).toBe(true)
  })

  it('REQ-ANA-13 rete grande con Web Worker: forze su una copia, disegno a intervalli, legami nascosti finché girano', async () => {
    vi.stubGlobal('Worker', class {})
    try {
      const w = monta(reteGrande(3200))
      const s = ultima()
      await flushPromises()
      const sup = supervisori.at(-1)!
      expect(sup.avviato).toBe(true)
      expect(sup.graph).not.toBe(s.graph)                          // il worker lavora su una copia
      expect(forceAtlas2.assign).not.toHaveBeenCalled()             // niente calcolo sul filo principale
      const arco = s.graph.edge('0', '1')
      expect(s.settings.edgeReducer(arco, s.graph.getNodeAttributes('0')).hidden).toBe(true)
      expect(w.text()).toContain('si vedono solo i nodi')
      // un'iterazione del worker: il grafo disegnato la riceve al passo di disegno successivo, non subito
      sup.graph.updateEachNodeAttributes((_n, a) => ({ ...a, x: 7, y: 8 }))
      expect(s.graph.getNodeAttributes('0').x).not.toBe(7)
      await attendi(200)
      expect(s.graph.getNodeAttributes('0')).toMatchObject({ x: 7, y: 8 })
      expect(w.text()).toMatch(/Ferma \(1\)/)
      await pulsante(w, 'Ferma').trigger('click')
      expect(sup.ucciso).toBe(true)
      expect(s.settings.edgeReducer(arco, s.graph.getNodeAttributes('0')).hidden).toBeFalsy()
      expect(w.text()).not.toContain('Disposizione in corso')
      w.unmount()
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('REQ-ANA-13 rete grande: al numero massimo di iterazioni il worker si ferma dopo il messaggio, non durante', async () => {
    vi.stubGlobal('Worker', class {})
    try {
      const w = monta(reteGrande(3200))
      await flushPromises()
      const sup = supervisori.at(-1)!
      expect(sup.avviato).toBe(true)
      for (let i = 0; i < 300; i++) sup.graph.updateEachNodeAttributes((_n, a) => ({ ...a, x: i, y: i }))
      expect(sup.ucciso).toBe(false)                              // il supervisore finisce di leggere il messaggio
      await attendi(10)
      expect(sup.ucciso).toBe(true)
      expect(w.text()).not.toContain('Disposizione in corso')
      w.unmount()
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('REQ-UI-62 rete grande: finite le forze i nodi ammucchiati si scostano; fermandole a mano restano dove sono', async () => {
    vi.stubGlobal('Worker', class {})
    try {
      const distanzaMinima = (s: ReturnType<typeof ultima>) => {
        const p = Array.from({ length: 40 }, (_, i) => s.graph.getNodeAttributes(String(i)))
        return Math.min(...p.flatMap((a, i) => p.slice(i + 1).map(b => Math.hypot(Number(a.x) - Number(b.x), Number(a.y) - Number(b.y)))))
      }
      // tutti in fila, vicinissimi, tranne uno lontano che fissa la scala
      const fila = (sup: (typeof supervisori)[number]) => sup.graph.updateEachNodeAttributes((n, a) => ({ ...a, x: n === '399' ? 1000 : Number(n) / 100, y: 0 }))
      const w = monta(reteGrande(400))
      await flushPromises()
      for (let i = 0; i < 300; i++) fila(supervisori.at(-1)!)
      await vi.waitFor(() => expect(distanzaMinima(ultima())).toBeGreaterThan(.5), { timeout: 4000 })
      w.unmount()
      const w2 = monta({ ...reteGrande(400), sha256: '8'.repeat(64) })
      await flushPromises()
      fila(supervisori.at(-1)!)
      await pulsante(w2, 'Ferma').trigger('click')
      await attendi(300)
      expect(distanzaMinima(ultima())).toBeLessThan(.02)
      w2.unmount()
    } finally {
      vi.unstubAllGlobals()
    }
  })

  it('reti di un solo nodo: nessuna disposizione a forze', async () => {
    const w = monta({ ...d.rete, nodes: [[1, 'Solo', 1, 'group', 0]], edges: [], measures: {} })
    await pulsante(w, 'Forze').trigger('click')
    expect(pulsante(w, 'Forze').exists()).toBe(true)
    expect(forceAtlas2.assign).not.toHaveBeenCalled()
  })

  it('REQ-ANA-13 browser senza WebGL: un avviso al posto del grafo, i comandi non si rompono', async () => {
    const S = Sigma as unknown as { senzaWebgl: boolean }
    S.senzaWebgl = true
    try {
      const w = monta()
      await flushPromises()
      expect(w.text()).toContain('Questo browser non può disegnare il grafo')
      await w.find('button[aria-label=Avvicina]').trigger('click')
      await pulsante(w, 'Distanzia').trigger('click')
      await pulsante(w, 'Cerchio').trigger('click')
      await w.setProps({ selected: '11' })
      S.senzaWebgl = false
      await w.setProps({ run: { ...d.rete, sha256: 'd'.repeat(64) } })
      await flushPromises()
      expect(w.text()).not.toContain('Questo browser non può disegnare il grafo')
    } finally { S.senzaWebgl = false }
  })
})
