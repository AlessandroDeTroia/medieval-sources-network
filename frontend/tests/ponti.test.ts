// Ponti tra gruppi e porte verso il centro (REQ-ANA-36): i centri si tengono da parte, poi si contano le coppie.
import { describe, expect, it } from 'vitest'
import type { GraphData } from '../src/api'
import { lettura } from '../src/esplora'
import { analisiPonti, centriVicini, descriviPonte, elenca } from '../src/ponti'

/** Rete di prova: gruppo per nodo, legami; le misure del server che servono qui sono comunità, forza e betweenness. */
function rete(gruppi: number[], archi: [number, number][], betweenness: Record<number, number> = {}): GraphData {
  return {
    sha256: 'p', nodes: gruppi.map((_, i) => [i, `N${i}`, 1, 'person', 0]), edges: archi.map(([a, b]) => [a, b, 1]),
    measures: Object.fromEntries(gruppi.map((g, i) => [String(i), {
      comunita: g, forza: archi.filter(e => e.includes(i)).length, betweenness: betweenness[i] ?? 0 }])),
  }
}
// una stella attorno a 0 (dodici raggi, 1–12); 1 porta a 13 e 14, di un altro gruppo; 2 porta a 15, del suo gruppo
const stella = rete([...Array(13).fill(0), 1, 1, 0],
  [...Array.from({ length: 12 }, (_, i) => [0, i + 1] as [number, number]), [1, 13], [1, 14], [13, 14], [2, 15]])

describe('Ponti tra gruppi', () => {
  it('REQ-ANA-36 il centro si riconosce e resta fuori; il ponte è chi, accanto a lui, porta a un altro gruppo', () => {
    const a = analisiPonti(stella)
    expect(a.metodo).toBe('coppie')
    expect(a.centri).toEqual([{ id: 0, label: 'N0' }])
    expect(a.ponti).toEqual([{ id: 1, label: 'N1', valore: 2, grado: 3, gruppi: 2, coppie: 2, centri: [0], porta: 2, soli: 2 }])
    expect(a.porte.map(p => [p.id, p.soli])).toEqual([[1, 2], [2, 1]])              // 2 resta nel suo gruppo: porta, non ponte
    expect(descriviPonte(a, a.ponti[0])).toBe('2 gruppi · a un passo da N0')
    expect(descriviPonte(a, a.porte[1])).toBe('1 gruppo · a un passo da N0')
    expect(centriVicini(a, a.ponti[0])).toEqual(['N0'])
  })

  it('REQ-ANA-36 una coppia con più tramiti si divide tra loro; una coppia già legata non conta', () => {
    // 1 e 4 in gruppi diversi, in contatto tramite 2 e 3; il centro è 0
    const archi: [number, number][] = [[0, 5], [0, 6], [0, 7], [0, 8], [1, 2], [1, 3], [2, 4], [3, 4]]
    const g = [0, 1, 1, 2, 2, 0, 0, 0, 0]
    const a = analisiPonti(rete(g, archi))
    expect([a.valori.get(2), a.valori.get(3)]).toEqual([0.5, 0.5])
    expect(a.ponti.filter(p => p.id === 2 || p.id === 3).map(p => p.coppie)).toEqual([0, 0])
    const legati = analisiPonti(rete(g, [...archi, [1, 4]]))
    expect([legati.valori.get(2), legati.valori.get(3)]).toEqual([0, 0])
  })

  it('REQ-ANA-36 senza nodi oltre la soglia il centro è il più collegato; reti vuote o senza gruppi non hanno ponti', () => {
    const a = analisiPonti(rete([0, 0, 1], [[0, 1], [1, 2]]))
    expect(a.centri.map(c => c.id)).toEqual([1])
    expect(a.ponti).toEqual([])
    expect(analisiPonti(rete([], []))).toMatchObject({ centri: [], ponti: [], porte: [] })
    expect(analisiPonti({ ...stella, measures: {} }).ponti).toEqual([])
  })

  it('REQ-ANA-36 rete troppo fitta: betweenness divisa per il grado, solo per chi tocca altri gruppi, e lo si dichiara', () => {
    const a = analisiPonti({ ...stella, measures: { ...stella.measures, 1: { comunita: 0, betweenness: .3 }, 2: { comunita: 0, betweenness: .4 } } }, 10)
    expect(a.metodo).toBe('betweenness')
    expect(a.ponti.map(p => [p.id, p.coppie])).toEqual([[1, null]])
    expect(a.ponti[0].valore).toBeCloseTo(.1)
    expect(lettura('ponte', stella, { unita: 'sentence', persone: true, ponti: a }).frasi[0].testo)
      .toBe('Il primo ponte tra gruppi è N1: con 3 legami mette in contatto 2 gruppi e sta a un passo da N0.')
  })

  it('REQ-ANA-36 la lettura usa le porte quando nessuno unisce gruppi', () => {
    const l = lettura('ponte', { ...stella, measures: {} }, { unita: 'sentence', persone: true })
    expect(l.frasi[0].testo).toMatch(/^Nessun ponte tra gruppi/)
    expect(l.frasi[1].testo).toBe('N1 è la prima porta verso il centro: 2 persone arrivano a un nodo centrale, in due passi, solo da lì.')
    expect(l.titoloPrimi).toBe('Porte verso il centro (in rosso nel grafo)')
    expect(l.primi.map(p => p.id)).toEqual([1, 2])
  })

  it('elenchi brevi di nomi', () => {
    expect([[], ['A'], ['A', 'B'], ['A', 'B', 'C'], ['A', 'B', 'C', 'D']].map(x => elenca(x))).toEqual(['', 'A', 'A e B', 'A, B e C', 'A, B e altri 2'])
  })
})
