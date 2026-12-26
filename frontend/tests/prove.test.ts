// Letture verificabili (REQ-CMP-10): misura, soglia, incertezze e passi delle fonti accanto a ogni frase di Esplora.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
vi.mock('../src/api', async orig => ({ ...(await orig<typeof import('../src/api')>()), get: vi.fn() }))
import * as api from '../src/api'
import type { GraphData } from '../src/api'
import BaseFrase from '../src/components/BaseFrase.vue'
import { DOMANDE, lettura, type ContestoLettura } from '../src/esplora'
import { conBase, legamiDi, legamiForti, limitiLettura, menzioniInferite, type Base } from '../src/prove'
import { monta, simulaApi } from './aiuti'
import * as d from './dati'

const get = api.get as unknown as ReturnType<typeof vi.fn>
const misure = (comunita: number) => ({ grado: 0, forza: 0, betweenness: 0, closeness: 0, eigenvector: 0, comunita })
/** Due gruppi uniti da Ugo (3), che è a un passo dal centro Aldo (1). */
const rete: GraphData = {
  sha256: 'x', nodes: [[1, 'Aldo', 9, 'person', 2], [2, 'Berta', 4, 'person', 0], [3, 'Ugo', 3, 'person', 0], [4, 'Carlo', 2, 'person', 0], [5, 'Dino', 2, 'person', 0], [6, 'Elia', 1, 'person', 0]],
  edges: [[1, 2, 5], [1, 3, 1], [1, 5, 2], [3, 4, 4], [2, 5, 1], [1, 6, 1]],
  measures: { 1: misure(0), 2: misure(0), 3: misure(1), 4: misure(1), 5: misure(0), 6: misure(0) },
}
const ctx: ContestoLettura = { unita: 'sentence', persone: true }
const esiste = ([a, b]: [number, number]) => rete.edges.some(([x, y]) => (x === a && y === b) || (x === b && y === a))

describe('Su che cosa poggia una frase', () => {
  it('REQ-CMP-10 i legami più forti, di tutta la rete e di un nodo; le menzioni inferite di chi è nominato', () => {
    expect(legamiForti(rete)).toEqual([[1, 2], [3, 4], [1, 5]])
    expect(legamiDi(rete, 3)).toEqual([[3, 4], [3, 1]])
    expect(legamiDi(rete, 1, x => x !== 2, 1)).toEqual([[1, 5]])
    expect(menzioniInferite(rete, [1, 2])).toBe('Aldo, menzioni inferite: 2 su 9')
    expect(menzioniInferite(rete, [2])).toBeUndefined()
  })

  it('REQ-CMP-10 «Centro», «Ponti», «Gruppi»: ogni frase che dà un risultato rimanda a legami della rete', () => {
    for (const domanda of ['centro', 'ponte', 'gruppi'] as const) {
      const frasi = lettura(domanda, rete, { ...ctx, modularita: 0.2 }).frasi.filter(f => f.misura || f.soglia)
      expect(frasi.length, domanda).toBeGreaterThan(1)
      for (const f of frasi) { expect(f.coppie?.length, f.testo).toBeGreaterThan(0); expect(f.coppie!.every(esiste), f.testo).toBe(true) }
    }
  })

  it('REQ-CMP-10 la soglia usata è scritta con il valore di questa rete', () => {
    const [primo, stacco] = lettura('centro', rete, ctx).frasi
    expect(primo).toMatchObject({ misura: 'grado 4', incerto: 'Aldo, menzioni inferite: 2 su 9', coppie: [[1, 2], [1, 5], [1, 3]] })
    expect(stacco).toMatchObject({ testo: 'Il primo non stacca gli altri: seguono Berta (2), Ugo (2).', soglia: '«stacca» da 2,5 volte i legami del secondo; qui 2' })
    const [ponte] = lettura('ponte', rete, ctx).frasi
    expect(ponte.testo).toContain('Il primo ponte tra gruppi è Ugo')
    expect(ponte.soglia).toBe('«centrale» da z del grado 2,5 (Guimerà e Amaral 2005): qui nessuno la supera e vale il nodo con più legami')
    expect(ponte.coppie).toEqual([[3, 4], [3, 1]])                                            // un legame per gruppo
    expect(lettura('gruppi', rete, { ...ctx, modularita: 0.2 }).frasi[0].soglia).toBe('modularità 0,20: «poco separate» sotto 0,30')
    expect(lettura('gruppi', rete, ctx).frasi[0].soglia).toBeUndefined()                      // rete disegnata in parte: la misura non vale
  })

  it('REQ-CMP-10 «Tempo», «Relazioni» e «Luoghi»: passi, schede e relazioni da rivedere', () => {
    const e = d.esplorazione({ persona_nel_tempo: [{ anno: 1250, menzioni: 1 }], luoghi: [{ id: 21, label: 'Lucera', lat: 41, lon: 15, weight: 2 }] })
    const tempo = lettura('tempo', rete, { ...ctx, esplorazione: e, dal: 1250, scelte: [1] }).frasi
    expect(tempo[0].coppie).toBeUndefined()
    expect(tempo[1].coppie).toEqual([[1, 2], [1, 5], [1, 3]])
    expect(tempo[2].scheda).toEqual({ id: 1, label: 'Aldo' })
    const arco = (a: number, b: number, strati: Record<string, number>, validato: boolean) => ({ a, b, strati, tipi: ['x'], origini: { fonte: 1 }, certezze: [], validato })
    const rel = lettura('legami', rete, { ...ctx, relazioni: { livelli: { parentela: 'parentela' }, accesi: ['parentela'], copresenza: true, coppie: { parentela: 2 },
      archi: [arco(1, 2, { parentela: 1 }, false), arco(3, 4, { parentela: 1, copresenza: 4 }, true)] } }).frasi
    expect(rel[0]).toMatchObject({ coppie: [[3, 4], [1, 2]], incerto: 'coppie con sole relazioni inferite, da rivedere: 1 su 2' })
    expect(rel[1].coppie).toEqual([[1, 2]])                                                   // quella che la co-presenza non vedrebbe
    const dove = lettura('dove', rete, { ...ctx, esplorazione: e, luoghi: { persone: new Map([[21, 2], [22, 2]]), legami: [[21, 22, 2]], nome: id => (id === 21 ? 'Lucera' : 'Troia'),
      chi: [{ id: 1, label: 'Aldo', luoghi: 2 }], diOgnuno: new Map([[1, new Set([21, 22])], [2, new Set([21, 22])]]) } }).frasi
    expect(dove[0]).toMatchObject({ coppie: [[1, 21], [2, 21]], scheda: { id: 21, label: 'Lucera' } })
    expect(dove[1].coppie).toEqual([[1, 21], [1, 22], [2, 21], [2, 22]])
    expect(dove[2].coppie).toEqual([[1, 21]])
  })

  it('REQ-CMP-10 i limiti dell\'intera lettura: nodi nascosti, menzioni inferite, date', () => {
    expect(limitiLettura({ nodes: rete.nodes.slice(1), edges: [] }, {})).toEqual([])
    expect(limitiLettura(rete, { intera: { nodi: 20, legami: 40 }, ridotta: { nodi: 3000, legami: 9000 }, senza: 'Ugo', periodo: { senzaData: 7, ereditate: 0.4 } })).toEqual([
      'Nodi nascosti: le frasi contano solo ciò che è disegnato, nodi 6 su 20 e legami 6 su 40; il resto lo lasciano fuori i filtri del disegno.',
      'Rete ridotta ai nodi più legati: l\'ambito ha 3000 nodi e 9000 legami, chi ne ha pochi non è contato.',
      'Ugo è fuori dalla rete per prova.',
      'Menzioni inferite, cioè dedotte e non scritte nel testo: i nodi che ne hanno almeno una sono 1 su 6.',
      expect.stringMatching(/^Date incerte: .*\(Ratcliffe 2000\)\.$/), 'Documenti senza data, fuori dal periodo: 7.',
      'Date ereditate dalla fonte o dalla raccolta: portano il 40% del peso.'])
    expect(conBase({ testo: 'Frase.', misura: 'grado 4', soglia: 's' })).toBe('Frase. [misura: grado 4; soglia: s]')
    expect(conBase({ testo: 'Frase.' })).toBe('Frase.')
  })

  it('REQ-CMP-10 le parole delle domande non interpretano la storia', () => {
    for (const { id } of DOMANDE) for (const f of lettura(id, rete, ctx).frasi) expect(f.testo).not.toMatch(/potere|influenza|prestigi|domina/)
  })
})

describe('Passi sotto la frase', () => {
  const base: Base = { misura: 'grado 4', soglia: 'da 2,5', incerto: 'Aldo, menzioni inferite: 2 su 9', coppie: [[1, 2]], scheda: { id: 1, label: 'Aldo' } }
  const nome = (id: number) => ({ 1: 'Aldo', 2: 'Berta' })[id] ?? '?'
  const passo = (n: number) => ({ segmento: n, testo: `Aldus et Berta ${n}`, documento: `Doc. ${n}`, documento_id: n, versione: 7, fonte: 'Codice' })
  const insieme = (totale: number) => ({ a: 1, b: 2, unita: 'sentence', totale, passi: [1, 2, 3].slice(0, totale).map(passo) })
  beforeEach(() => { get.mockReset() })

  it('REQ-CMP-10 si chiedono solo aprendoli, con i filtri della rete, e portano al lettore', async () => {
    const chiesti = vi.fn((_: Record<string, string>) => insieme(3))
    simulaApi(api as never, { 'esplora/legame/': chiesti })
    const { wrapper } = await monta(BaseFrase, { base, ambito: { fonti: '3', dal: '1250' }, nome })
    expect(wrapper.text()).toContain('grado 4')
    expect(wrapper.text()).toContain('soglia: da 2,5')
    expect(wrapper.find('.incerto').text()).toBe('Aldo, menzioni inferite: 2 su 9')
    expect(get).not.toHaveBeenCalled()
    await wrapper.find('button').trigger('click'); await flushPromises()
    expect(chiesti).toHaveBeenCalledWith({ fonti: '3', dal: '1250', a: '1', b: '2' })
    expect(wrapper.find('h4').text()).toBe('Aldo – Berta')
    expect(wrapper.findAll('.passo-frase').map(p => p.text())).toEqual(['«Aldus et Berta 1»', '«Aldus et Berta 2»'])
    expect(wrapper.find('li a').attributes('href')).toBe('/lettore/7?documento=1')
    expect(wrapper.text()).toContain('Citati insieme in 3 passi: qui i primi 2.')
    await wrapper.setProps({ ambito: { fonti: '4' } }); await flushPromises()                  // altri filtri: altri passi
    expect(chiesti).toHaveBeenLastCalledWith({ fonti: '4', a: '1', b: '2' })
    await wrapper.find('button').trigger('click')
    expect(wrapper.find('.passi-frase').exists()).toBe(false)
  })

  it('REQ-CMP-10 relazioni dichiarate, legame senza passi, errore', async () => {
    const relazione = { id: 5, soggetto: { label: 'Aldo' }, oggetto: { label: 'Berta' }, tipo_etichetta: 'padre di', origine: 'modulo', status: 'non verificato', contesto: 'Aldus pater Berte', versione: 7, documento_id: 9, fonte: 'Codice' }
    simulaApi(api as never, { 'esplora/relazioni/': d.page([relazione, { ...relazione, id: 6, status: 'rifiutato' }]) })
    const { wrapper } = await monta(BaseFrase, { base, ambito: {}, nome, relazioni: true, copresenza: false })
    await wrapper.find('button').trigger('click'); await flushPromises()
    expect(wrapper.findAll('.passo-frase').map(p => p.text())).toEqual(['«Aldus pater Berte»'])
    expect(wrapper.find('li').text()).toContain('Aldo padre di Berta · inferita')
    simulaApi(api as never, { 'esplora/legame/': insieme(0) })
    await wrapper.setProps({ relazioni: false, copresenza: true }); await flushPromises()
    expect(wrapper.text()).toContain('Nessun passo trovato: il legame può venire da un archivio esterno.')
    simulaApi(api as never, {})
    await wrapper.setProps({ ambito: { fonti: '9' } }); await flushPromises()
    expect(wrapper.text()).toContain('I passi non si possono leggere ora.')
  })
})
