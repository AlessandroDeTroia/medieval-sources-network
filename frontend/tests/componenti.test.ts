// Componenti: grafo (Sigma.js), mappa (Leaflet), guscio dell'applicazione e router.
import { flushPromises, mount } from '@vue/test-utils'
import Sigma from 'sigma'
import L from 'leaflet'
import { describe, expect, it, vi } from 'vitest'
import GraphCanvas from '../src/components/GraphCanvas.vue'
import PlacesMap from '../src/components/PlacesMap.vue'
import TimeLine from '../src/components/TimeLine.vue'
import { RILASCIO } from '../src/crediti'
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
    expect(mappa.fitBounds).toHaveBeenCalledWith('limiti', { maxZoom: 9 })
    await w.setProps({ places: [] })
    expect(L.layerGroup).toHaveBeenCalledTimes(2)
    w.unmount()
    expect(mappa.remove).toHaveBeenCalled()
  })

  it('REQ-ANA-34 i cerchi si ricalcolano a ogni zoom; i meno citati sopra, il luogo scelto sempre visibile', () => {
    const mappa = (L as unknown as { mappa: Record<string, ReturnType<typeof vi.fn>> }).mappa
    vi.mocked(L.circleMarker).mockClear()
    mappa.getZoom.mockReturnValue(4)
    const fitti = Array.from({ length: 30 }, (_, i) => ({ id: i + 1, label: `L${i}`, lat: 41 + (i % 6) * .1, lon: 15 + Math.floor(i / 6) * .1, weight: i ? 1 : 50 }))
    const w = mount(PlacesMap, { props: { places: fitti, scelto: 5 } })
    const segni = vi.mocked(L.circleMarker).mock.results.map(r => r.value as { setRadius: ReturnType<typeof vi.fn> })
    const raggio = (i: number) => segni[i].setRadius.mock.calls.at(-1)![0] as number
    expect(vi.mocked(L.circleMarker).mock.calls[0][0]).toEqual([41, 15])            // il più citato sotto a tutti
    const [largo, scelto] = [raggio(0), raggio(segni.length - 1)]
    expect(largo).toBeLessThan(7.5)
    expect(scelto).toBe(6)
    mappa.getZoom.mockReturnValue(10)
    mappa.on.mock.calls.filter(c => c[0] === 'zoomend').at(-1)![1]()
    expect(raggio(0)).toBeGreaterThan(largo * 2)
    mappa.getZoom.mockReturnValue(6)
    w.unmount()
  })

  it('REQ-ANA-04 rete tra luoghi: linee sotto i cerchi, con le persone in comune, e quella scelta in risalto', async () => {
    vi.mocked(L.polyline).mockClear(); vi.mocked(L.layerGroup).mockClear()
    const posti = [1, 2, 3].map(id => ({ id, label: `L${id}`, lat: 40 + id, lon: 15 }))
    const w = mount(PlacesMap, { props: { places: posti, legami: [[1, 2, 5], [2, 3, 1], [1, 99, 4]] } })     // 99 non è sulla mappa
    const linee = () => vi.mocked(L.polyline).mock.results.map(r => r.value as { bindTooltip: ReturnType<typeof vi.fn>; handlers: Record<string, () => void> })
    expect(linee()).toHaveLength(2)
    expect(linee().map(l => l.bindTooltip.mock.calls[0][0])).toEqual(['L2 – L3: 1 persona in comune', 'L1 – L2: 5 persone in comune'])    // i forti sopra
    const gruppo = vi.mocked(L.layerGroup).mock.calls.at(-1)![0] as unknown[]
    expect(gruppo.slice(0, 2)).toEqual(linee())                                                           // prima le linee, poi i cerchi
    expect(gruppo).toHaveLength(5)
    linee()[1].handlers.click()
    expect(w.emitted('selectLegame')).toEqual([[1, 2]])
    const tratto = (i: number) => vi.mocked(L.polyline).mock.calls.at(i)![1] as { opacity: number }
    const prima = tratto(0).opacity
    await w.setProps({ legameScelto: [1, 2] })
    expect(tratto(-1).opacity).toBeGreaterThan(.8)
    expect(tratto(-2).opacity).toBeLessThan(prima)
    await w.setProps({ legami: [], legameScelto: null })
    expect(vi.mocked(L.layerGroup).mock.calls.at(-1)![0]).toHaveLength(3)
    w.unmount()
  })

  it('REQ-ANA-37 ogni luogo ha il colore del suo legame, quelli in rilievo stanno sopra, e un clic sullo sfondo toglie la scelta', async () => {
    const mappa = (L as unknown as { mappa: Record<string, ReturnType<typeof vi.fn>> }).mappa
    vi.mocked(L.circleMarker).mockClear()
    const w = mount(PlacesMap, { props: { places: luoghi, colori: { 1: '#aa0000', 2: '#0000aa' }, rilievo: [1] } })
    const segni = () => vi.mocked(L.circleMarker).mock.calls.slice(-2).map(c => c[1] as unknown as { fillColor: string; bubblingMouseEvents: boolean })
    expect(segni().map(s => s.fillColor)).toEqual(['#0000aa', '#aa0000'])            // Lucera sopra, anche se più citata
    await w.setProps({ scelto: 2 })
    expect(segni().map(s => s.fillColor)).toEqual(['#aa0000', '#0000aa'])            // il luogo scelto tiene il suo colore
    await w.setProps({ scelto: null, accesi: [2] })
    expect(segni()[0].fillColor).not.toBe('#aa0000')                                 // con una persona scelta gli altri si spengono
    expect(segni()[1].fillColor).toBe('#0000aa')
    expect(segni().every(s => s.bubblingMouseEvents === false)).toBe(true)           // il clic su un luogo non arriva allo sfondo
    mappa.on.mock.calls.filter(c => c[0] === 'click').at(-1)![1]()
    expect(w.emitted('deselect')).toHaveLength(1)
    w.unmount()
  })

  it('REQ-ANA-37 un luogo con relazioni molto citato non è più grande degli altri; se lo sono tutti conta il peso', async () => {
    vi.mocked(L.circleMarker).mockClear()
    const posti = Array.from({ length: 12 }, (_, i) => ({ id: i + 1, label: `L${i}`, lat: 41 + i * .1, lon: 15, weight: [500, 300][i] ?? 2 }))
    const w = mount(PlacesMap, { props: { places: posti, rilievo: [1] } })
    const raggi = () => {
      const n = vi.mocked(L.circleMarker).mock.calls.length - posti.length
      return new Map(vi.mocked(L.circleMarker).mock.calls.slice(n).map((c, i) => [Math.round(((c[0] as number[])[0] - 41) * 10) + 1,
        (vi.mocked(L.circleMarker).mock.results[n + i].value as { setRadius: ReturnType<typeof vi.fn> }).setRadius.mock.calls.at(-1)![0] as number]))
    }
    expect(raggi().get(1)!).toBeLessThan(raggi().get(2)!)
    expect(raggi().get(1)!).toBeGreaterThan(raggi().get(3)!)                          // ma si trova
    await w.setProps({ rilievo: posti.map(p => p.id) })
    expect(raggi().get(1)!).toBeGreaterThan(raggi().get(2)!)
    w.unmount()
  })

  it('REQ-ANA-04 tessere di OpenStreetMap: server unico e Referer con la sola origine del sito', () => {
    const w = mount(PlacesMap, { props: { places: luoghi } })
    const [url, opzioni] = vi.mocked(L.tileLayer).mock.calls.at(-1)! as unknown as [string, { referrerPolicy: string; attribution: string }]
    expect(url).toBe('https://tile.openstreetmap.org/{z}/{x}/{y}.png')
    expect(opzioni.referrerPolicy).toBe('strict-origin-when-cross-origin')
    expect(opzioni.attribution).toContain('OpenStreetMap')
    w.unmount()
  })

  it('REQ-ANA-04 sfondo semplice con le sole terre emerse quando le tessere non arrivano, o se richiesto', async () => {
    vi.mocked(L.geoJSON).mockClear()
    const w = mount(PlacesMap, { props: { places: luoghi }, attachTo: document.body })
    const tessere = vi.mocked(L.tileLayer).mock.results.at(-1)!.value as { handlers: Record<string, () => void>; remove: ReturnType<typeof vi.fn> }
    for (let i = 0; i < 3; i++) tessere.handlers.tileerror()        // qualche tessera persa: si resta sulle tessere
    await flushPromises()
    expect(L.geoJSON).not.toHaveBeenCalled()
    tessere.handlers.tileerror()
    await vi.waitFor(() => expect(L.geoJSON).toHaveBeenCalledTimes(1))
    expect(tessere.remove).toHaveBeenCalled()
    const [geo, opzioni] = vi.mocked(L.geoJSON).mock.calls[0] as unknown as [{ features: { geometry: { type: string } }[] }, { attribution: string }]
    expect(geo.features[0].geometry.type).toBe('MultiPolygon')
    expect(opzioni.attribution).toContain('Natural Earth')
    await flushPromises()
    expect(w.find('.mappa').attributes('data-sfondo')).toBe('semplice')
    tessere.handlers.tileerror()                                       // altre tessere perse: lo sfondo è già quello
    await flushPromises()
    expect(L.geoJSON).toHaveBeenCalledTimes(1)
    w.unmount()
    const s = mount(PlacesMap, { props: { places: luoghi, semplice: true } })
    await vi.waitFor(() => expect(L.geoJSON).toHaveBeenCalledTimes(2))
    s.unmount()
  })
})

describe('Guscio dell\'applicazione', () => {
  it('REQ-NF-01 REQ-NF-12 REQ-UI-48 attribuzione in testata e piè di pagina, menu delle sette viste', async () => {
    const { router } = await import('../src/router')
    const App = (await import('../src/App.vue')).default
    await router.push('/amministrazione')
    await router.isReady()
    const w = mount(App, { global: { plugins: [router], stubs: { RouterView: true } } })
    await flushPromises()
    expect(w.find('.attribution').text()).toContain('Alessandro De Troia')
    expect(w.find('.attribution').text()).toContain('0009-0004-0661-6516')
    // REQ-NF-12: crediti completi, con i collegamenti
    expect(w.find('.attribution').text()).toContain('Fulvio Delle Donne')
    expect(w.find('.attribution').text()).toContain('CESURA')
    const link = w.findAll('.attribution a').map(a => a.attributes('href'))
    expect(link).toEqual(expect.arrayContaining(['mailto:alessandrodetroia@gmail.com', 'https://orcid.org/0009-0004-0661-6516',
      'https://www.fulviodelledonne.it', 'https://www.cesura.info']))
    expect(w.find('footer').text()).toContain('AGPL-3.0-or-later')
    // REQ-UI-48: come citare il portale, nella forma di Textor, con i due autori e l'indirizzo di CESURA
    const testo = w.find('footer .come-citare').text().replace(/\s+/g, ' ')
    const ente = 'CESURA – Centro Europeo di Studi su Umanesimo e Rinascimento Aragonese'
    expect(testo).toMatch(/^Come citare\. Medieval Sources Network\. Portale per l'analisi/)
    expect(testo).not.toContain('è tenuto a citarne')
    expect(testo).toContain(`narrative e documentarie, ideato e realizzato per ${ente} da Alessandro De Troia e Fulvio Delle Donne, `
      + `versione ${RILASCIO.versione}, https://network.cesura.info`)
    expect(testo).toContain('Le edizioni restano dei rispettivi curatori')
    expect(w.findAll('.come-citare a').map(a => a.attributes('href'))).toEqual(['https://www.cesura.info', 'https://network.cesura.info'])
    expect(w.findAll('nav a')).toHaveLength(7)
    expect(w.find('footer .privacy a').attributes('href')).toBe('/privacy')          // REQ-UI-51
    expect(w.find('.demo').exists()).toBe(false)
    // REQ-NF-13: pagina di servizio, titolo breve e fuori dagli indici
    expect(document.title).toBe('Amministrazione – Medieval Sources Network')
    expect(document.head.querySelector('meta[name="robots"]')?.getAttribute('content')).toBe('noindex, follow')
  })
})

describe('Router', () => {
  it('REQ-UI-01 REQ-UI-07 REQ-NF-10 ogni vista ha un percorso e un titolo', async () => {
    const { router } = await import('../src/router')
    const rotte = router.getRoutes()
    expect(rotte.map(r => r.name).filter(Boolean).sort()).toEqual(
      ['accedi', 'amministrazione', 'bibliografia', 'esplora', 'fonti', 'lettore', 'privacy', 'progetto', 'revisione', 'scheda', 'schede'])
    for (const r of rotte.filter(r => r.name)) {
      expect(r.meta.title).toBeTruthy()
      const c = r.components!.default as unknown
      // le viste già visitate sono risolte; le altre si caricano su richiesta
      const vista = typeof c === 'function' ? (await (c as () => Promise<{ default: unknown }>)()).default : c
      expect(vista).toBeTruthy()
    }
  })
})

describe('Indirizzi delle versioni precedenti', () => {
  it('REQ-UI-04 REQ-UI-05 Costruttore e Analisi portano a Esplora, con la rete salvata', async () => {
    const { router } = await import('../src/router')
    await router.push('/analisi/4')
    expect(router.currentRoute.value.fullPath).toBe('/esplora?rete=4')
    await router.push('/analisi')
    expect(router.currentRoute.value.fullPath).toBe('/esplora')
    await router.push('/costruttore')
    expect(router.currentRoute.value.name).toBe('esplora')
  })
})

describe('Linea del tempo', () => {
  const serie = [{ anno: 1250, documenti: 2 }, { anno: 1253, documenti: 0.5 }]

  it('REQ-ANA-05 una colonna per anno con il peso aoristico, periodo evidenziato', () => {
    const w = mount(TimeLine, { props: { series: serie, dal: 1250, al: 1251 } })
    expect(w.findAll('g.year')).toHaveLength(4)                    // anche gli anni senza documenti
    expect(w.findAll('rect.bar')).toHaveLength(2)
    expect(w.findAll('rect.bar.fuori')).toHaveLength(1)
    expect(w.find('g.year title').text()).toContain('1250: 2 documenti')
    expect(w.findAll('text.tick').map(t => t.text())).toEqual(['1250', '1251', '1252', '1253'])
    expect(w.find('path.persona').exists()).toBe(false)
  })

  it('REQ-ANA-10 clic su un anno sceglie il periodo; Maiusc+clic lo estende', async () => {
    const w = mount(TimeLine, { props: { series: serie, dal: null, al: null } })
    await w.findAll('g.year')[3].trigger('click')
    expect(w.emitted('period')).toEqual([[1253, 1253]])
    await w.setProps({ dal: 1253, al: 1253 })
    await w.findAll('g.year')[0].trigger('click', { shiftKey: true })
    expect(w.emitted('period')!.at(-1)).toEqual([1250, 1253])
    await w.setProps({ dal: null, al: 1251 })
    await w.findAll('g.year')[3].trigger('click', { shiftKey: true })
    expect(w.emitted('period')!.at(-1)).toEqual([1251, 1253])
  })

  it('REQ-ANA-06 menzioni della persona sovrapposte; tacche diradate su periodi lunghi', () => {
    const lunga = Array.from({ length: 120 }, (_, i) => ({ anno: 1150 + i, documenti: 1 }))
    const w = mount(TimeLine, { props: { series: lunga, persona: [{ anno: 1200, menzioni: 3 }], dal: null, al: null } })
    expect(w.find('path.persona').attributes('d')).toMatch(/^M/)
    expect(w.findAll('text.tick').map(t => t.text())).toEqual(['1150', '1160', '1170', '1180', '1190', '1200', '1210', '1220', '1230', '1240', '1250', '1260'])
    expect(w.find('figcaption').text()).toContain('menzioni della persona')
  })

  it('nessun documento datato', () => {
    const w = mount(TimeLine, { props: { series: [], dal: null, al: null } })
    expect(w.text()).toContain('Nessun documento datato')
  })
})

describe('Grafo: persona in evidenza', () => {
  it('REQ-ANA-06 il nodo della persona scelta ha sempre l\'etichetta', () => {
    mount(GraphCanvas, { props: { run: d.rete, sizeBy: 'forza', colorBy: 'comunita', focus: 11 } })
    const g = istanze().at(-1)!.graph
    expect(g.getNodeAttributes('11').forceLabel).toBe(true)
    expect(g.getNodeAttributes('12').forceLabel).toBeUndefined()
  })
})
