// Zoom della linea del tempo di Esplora (REQ-ANA-31) e provenienza dei dati dalle sole fonti collegate (REQ-AGG-09).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { mount, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import TimeLine from '../src/components/TimeLine.vue'
import { parseExplore } from '../src/api'
import { aperto, conEstremo, dentro, ingrandisci, intorno, passoTacche, sposta } from '../src/tempo'

const arco = { da: 900, a: 1400 }

describe('Finestra di anni', () => {
  it('REQ-ANA-31 ingrandisce intorno al perno, senza uscire dai limiti né scendere sotto cinque anni', () => {
    const f = ingrandisci(arco, arco, 0.5, 1200)
    expect(f.a - f.da + 1).toBe(251)
    expect((1200.5 - f.da) / 251).toBeCloseTo((1200.5 - 900) / 501, 2)      // il perno resta sotto il puntatore
    expect(ingrandisci(f, arco, 100)).toEqual(arco)
    let g = arco
    for (let i = 0; i < 40; i++) g = ingrandisci(g, arco, 0.8, 1231)
    expect(g.a - g.da + 1).toBe(5)
    expect(g.da <= 1231 && g.a >= 1231).toBe(true)
    const passo = ingrandisci({ da: 1200, a: 1205 }, arco, 0.95)            // un passo si vede sempre
    expect(passo.a - passo.da + 1).toBe(5)
  })
  it('REQ-ANA-31 scorre fino ai bordi e mostra il periodo con un margine', () => {
    expect(sposta({ da: 1200, a: 1249 }, arco, 500)).toEqual({ da: 1351, a: 1400 })
    expect(sposta({ da: 1200, a: 1249 }, arco, -500)).toEqual({ da: 900, a: 949 })
    expect(intorno({ da: 1200, a: 1299 }, arco)).toEqual({ da: 1185, a: 1314 })
    expect(intorno({ da: 901, a: 901 }, arco)).toEqual({ da: 900, a: 904 })
    expect(dentro({ da: 1000, a: 1300 }, { da: 1250, a: 1252 })).toEqual({ da: 1250, a: 1252 })
    expect([1.5, 4, 9, 25, 60].map(p => passoTacche(p))).toEqual([50, 20, 5, 2, 1])
  })
})

describe('Periodo: le due caselle (REQ-UI-65)', () => {
  it('REQ-UI-65 una casella vuota non mette limiti; un estremo che scavalca l\'altro se lo porta dietro', () => {
    expect(conEstremo({ dal: null, al: null }, 'al', 1250)).toEqual({ dal: null, al: 1250 })
    expect(conEstremo({ dal: 1240, al: 1250 }, 'al', null)).toEqual({ dal: 1240, al: null })
    expect(conEstremo({ dal: 1240, al: 1250 }, 'dal', 1260)).toEqual({ dal: 1260, al: 1260 })
    expect(conEstremo({ dal: 1240, al: 1250 }, 'al', 1200)).toEqual({ dal: 1200, al: 1200 })
    expect(aperto({ da: 900, a: 1300 }, { da: 900, a: 1400 })).toEqual({ dal: null, al: 1300 })
    expect(parseExplore({ dal: '1250', al: '1200' })).toMatchObject({ dal: 1200, al: 1250 })
  })
})

describe('Linea del tempo: zoom', () => {
  const serie = Array.from({ length: 501 }, (_, i) => ({ anno: 900 + i, documenti: i === 300 ? 50 : 1 }))
  const rett = (el: Element) => { el.getBoundingClientRect = () => ({ left: 0, top: 0, width: 900, height: 150, right: 900, bottom: 150, x: 0, y: 0, toJSON: () => ({}) }) }
  function monta(props: Record<string, unknown> = {}) {
    const w = mount(TimeLine, { props: { series: serie, dal: null, al: null, ...props }, global: { stubs: { RouterLink: true } } })
    w.findAll('svg.colonne, svg.insieme').forEach(s => rett(s.element))
    return w
  }
  const vista = (w: VueWrapper) => { const g = w.findAll('g.year title').map(t => Number(t.text().split(':')[0])); return [g[0], g.at(-1)] }
  const bottone = (w: VueWrapper, nome: string) => w.find(`button[aria-label^="${nome}"]`)
  /** ascissa del centro di un anno, con tutto l'arco in vista (margine 28, disegno largo 900) */
  const px = (y: number) => 28 + (y - 900 + 0.5) * (844 / 501)

  it('REQ-ANA-31 pulsanti: ingrandisci, scorri, periodo scelto, tutto l\'arco; le date in vista sono scritte', async () => {
    const w = monta({ dal: 1200, al: 1250 })
    expect(vista(w)).toEqual([900, 1400])
    expect(w.find('.letto').text()).toBe('In vista 900–1400 · periodo scelto 1200–1250')
    expect(bottone(w, 'Riduci').attributes('aria-disabled')).toBe('true')
    await bottone(w, 'Ingrandisci sul periodo').trigger('click')
    expect(vista(w)).toEqual([1192, 1258])
    expect(w.findAll('text.tick').map(t => t.text())).toEqual(['1195', '1200', '1205', '1210', '1215', '1220', '1225', '1230', '1235', '1240', '1245', '1250', '1255'])
    await bottone(w, 'Anni seguenti').trigger('click')
    expect(vista(w)).toEqual([1214, 1280])
    await bottone(w, 'Riduci').trigger('click')
    expect(vista(w)[0]).toBeLessThan(1214)
    await bottone(w, 'Tutto').trigger('click')
    expect(vista(w)).toEqual([900, 1400])
    expect(w.emitted('period')).toBeUndefined()                    // guardare non cambia la rete
  })

  it('REQ-ANA-31 rotellina: ingrandisce sull\'anno sotto il puntatore; dove la pagina scorre vuole Ctrl', async () => {
    const w = monta({ compatta: true })
    await w.find('svg.colonne').trigger('wheel', { deltaY: -100, clientX: 450 })
    const [da, a] = vista(w)
    expect(a - da + 1).toBe(401)
    await w.find('svg.colonne').trigger('wheel', { deltaY: 100, clientX: 450 })
    expect(vista(w)).toEqual([900, 1400])
    const largo = monta()
    await largo.find('svg.colonne').trigger('wheel', { deltaY: -100, clientX: 450 })
    expect(vista(largo)).toEqual([900, 1400])
    await largo.find('svg.colonne').trigger('wheel', { deltaY: -100, clientX: 450, ctrlKey: true })
    expect(vista(largo)[0]).toBeGreaterThan(900)
  })

  it('REQ-ANA-31 REQ-ANA-10 trascinando sulle colonne si sceglie il periodo, una volta sola al rilascio', async () => {
    const w = monta()
    const svg = w.find('svg.colonne')
    await svg.trigger('pointerdown', { clientX: px(1250), button: 0 })
    await svg.trigger('pointermove', { clientX: px(1194) })
    expect(w.find('.letto').text()).toContain('1194–1250')
    expect(w.emitted('period')).toBeUndefined()
    await svg.trigger('pointerup', { clientX: px(1194) })
    await w.findAll('g.year')[0].trigger('click')                  // il clic che segue il rilascio non conta
    expect(w.emitted('period')).toEqual([[1194, 1250]])
    await svg.trigger('pointerdown', { clientX: px(1000), button: 0 })
    await svg.trigger('pointerup', { clientX: px(1000) })
    await w.findAll('g.year')[100].trigger('click')
    expect(w.emitted('period')!.at(-1)).toEqual([1000, 1000])      // senza trascinare, il clic sceglie l'anno
  })

  it('REQ-UI-65 striscia d\'insieme: le maniglie sono gli estremi del periodo, il centro lo sposta, fuori se ne traccia uno', async () => {
    const w = monta()
    const s = w.find('svg.insieme')
    const trascina = async (da: number, a: number) => {
      await s.trigger('pointerdown', { clientX: da, button: 0 }); await s.trigger('pointermove', { clientX: a }); await s.trigger('pointerup')
      const [dal, al] = w.emitted('period')!.at(-1) as [number | null, number | null]
      await w.setProps({ dal, al })
      return [dal, al]
    }
    expect(await trascina(872, px(1300))).toEqual([null, 1300])                  // solo la fine: l'inizio resta senza limite
    expect(w.find('.letto').text()).toContain('periodo scelto fino al 1300')
    expect(w.emitted('anteprima')).toEqual([[{ dal: null, al: 1300 }], [null]])  // le caselle lo scrivono mentre si trascina
    expect(await trascina(28, px(1100))).toEqual([1100, 1300])
    expect(await trascina(px(1200), px(1150))).toEqual([1050, 1250])
    expect(await trascina(px(1050) - 1, px(1300))).toEqual([1250, 1250])         // non scavalca l'altra maniglia
    expect(await trascina(px(1000), px(1020))).toEqual([1000, 1020])             // fuori dal periodo: uno nuovo
    expect(await trascina(px(1020), px(1400))).toEqual([1000, null])
    expect(w.find('.letto').text()).toContain('periodo scelto dal 1000 in poi')
    expect(await trascina(px(1000) - 1, px(900))).toEqual([null, null])          // tutte e due ai bordi: nessun periodo
    expect(vista(w)).toEqual([900, 1400])
    const quanti = w.emitted('period')!.length
    await s.trigger('pointerdown', { clientX: px(1200), button: 0 }); await s.trigger('pointerup')
    expect(w.emitted('period')).toHaveLength(quanti)                             // un tocco non sceglie niente
  })

  it('REQ-UI-65 con la linea ingrandita: «Usa questi anni», un estremo scritto fuori vista si raggiunge, un tocco sulla striscia porta lì la vista', async () => {
    const w = monta({ dal: 1200, al: 1250 })
    await bottone(w, 'Ingrandisci sul periodo').trigger('click')
    await w.find('.usa-vista button, button.usa-vista').trigger('click')
    expect(w.emitted('period')).toEqual([[1192, 1258]])
    await w.setProps({ dal: 1192, al: 1258 })
    expect(w.find('.usa-vista').exists()).toBe(false)
    await w.setProps({ dal: 1192, al: 1300 })
    expect(vista(w)[1]).toBeGreaterThanOrEqual(1300)
    const [da, a] = vista(w)
    const s = w.find('svg.insieme')
    await s.trigger('pointerdown', { clientX: px(1000), button: 0 }); await s.trigger('pointerup')
    expect(vista(w)[1] - vista(w)[0]).toBe(a - da)
    expect(vista(w)[0]).toBeLessThan(1000)
    expect(w.emitted('period')).toHaveLength(1)
  })

  it('REQ-ANA-31 le altezze si misurano sugli anni in vista', async () => {
    const w = monta({ dal: 1000, al: 1010 })
    const alta = () => Math.max(...w.findAll('rect.bar').map(r => Number(r.attributes('height'))))
    const prima = Number(w.findAll('g.year')[100].find('rect.bar').attributes('height'))
    await bottone(w, 'Ingrandisci sul periodo').trigger('click')
    expect(alta()).toBeGreaterThan(prima * 40)
  })

  it('REQ-ANA-31 un periodo scelto altrove fuori vista si raggiunge; con altre fonti la finestra resta solo se ha senso', async () => {
    const w = monta({ dal: 1200, al: 1250 })
    await bottone(w, 'Ingrandisci sul periodo').trigger('click')
    await w.setProps({ dal: 1000, al: 1020 })
    expect(vista(w)).toEqual([997, 1023])
    await w.setProps({ dal: null, al: null })
    expect(vista(w)).toEqual([997, 1023])
    await w.setProps({ series: serie.filter(s => s.anno >= 1200) })
    expect(vista(w)).toEqual([1200, 1400])
  })

  it('REQ-ANA-31 REQ-AGG-09 pochi anni: niente zoom; la didascalia dice da quante fonti collegate vengono i dati', () => {
    const w = mount(TimeLine, { props: { series: [{ anno: 1250, documenti: 1 }, { anno: 1253, documenti: 1 }], dal: null, al: null, fonti: 3 } })
    expect(w.find('.zoom').exists()).toBe(false)
    expect(w.find('svg.insieme').exists()).toBe(false)
    expect(w.find('figcaption').text()).toContain('3 fonti collegate: quelle scollegate non contano')
  })
})
