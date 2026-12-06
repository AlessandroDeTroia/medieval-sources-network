// Calcoli sul grafo fatti nel browser: filtri della vista e riquadro «In evidenza» (REQ-ANA-13, REQ-ANA-14).
import { describe, expect, it } from 'vitest'
import type { GraphData } from '../src/api'
import { LAVORO_MASSIMO_TRIANGOLI, componenti, evidenze, filtra, gradiETransitivita, lettura, type Evidenze } from '../src/rete'

// triangolo 1-2-3 più la coda 3-4, e la coppia staccata 5-6
const rete: GraphData = {
  sha256: 'a'.repeat(64),
  nodes: [[1, 'Carlo', 9, 'person', 2], [2, 'Bertrando', 5, 'person', 0], [3, 'Guido', 4, 'person', 0],
          [4, 'Lucera', 3, 'place', 0], [5, 'Pietro', 2, 'person', 0], [6, 'Ugo', 2, 'person', 0]],
  edges: [[1, 2, 5], [1, 3, 2], [2, 3, 1], [3, 4, 1], [5, 6, 3]],
  measures: {
    '1': { grado: 2, forza: 7, betweenness: 0, closeness: 0.6, eigenvector: 0.6, comunita: 0 },
    '2': { grado: 2, forza: 6, betweenness: 0, closeness: 0.6, eigenvector: 0.5, comunita: 0 },
    '3': { grado: 3, forza: 4, betweenness: 0.4, closeness: 0.8, eigenvector: 0.55, comunita: 0 },
    '4': { grado: 1, forza: 1, betweenness: 0, closeness: 0.5, eigenvector: 0.2, comunita: 1 },
    '5': { grado: 1, forza: 3, betweenness: 0, closeness: 1, eigenvector: 0, comunita: 2 },
    '6': { grado: 1, forza: 3, betweenness: 0, closeness: 1, eigenvector: 0, comunita: 2 },
  },
}
const ids = (r: { nodes: GraphData['nodes'] }) => r.nodes.map(n => n[0])

describe('Filtri della vista', () => {
  it('REQ-ANA-13 componenti dalla più grande', () => {
    expect(componenti(rete.nodes, rete.edges).map(c => [...c].sort())).toEqual([[1, 2, 3, 4], [5, 6]])
  })

  it('REQ-ANA-13 senza filtri la rete resta com\'è', () => {
    const v = filtra(rete, { pesoMinimo: 0, soloComponentePrincipale: false, massimoNodi: 0 })
    expect(v.nodes).toHaveLength(6); expect(v.edges).toHaveLength(5); expect(v.nascosti).toBe(0)
    expect(v.measures).toBe(rete.measures)
  })

  it('REQ-ANA-13 peso minimo: cadono i legami deboli e i nodi rimasti soli', () => {
    const v = filtra(rete, { pesoMinimo: 2, soloComponentePrincipale: false, massimoNodi: 0 })
    expect(v.edges).toEqual([[1, 2, 5], [1, 3, 2], [5, 6, 3]])
    expect(ids(v)).toEqual([1, 2, 3, 5, 6])
    expect(v.nascosti).toBe(1)
  })

  it('REQ-ANA-13 solo la componente principale e i nodi più forti', () => {
    expect(ids(filtra(rete, { pesoMinimo: 0, soloComponentePrincipale: true, massimoNodi: 0 }))).toEqual([1, 2, 3, 4])
    const forti = filtra(rete, { pesoMinimo: 0, soloComponentePrincipale: false, massimoNodi: 3 })
    expect(ids(forti)).toEqual([1, 2, 3])
    expect(forti.edges).toHaveLength(3)
    // insieme: prima i più forti (Lucera, forza 1, resta fuori), poi la loro componente principale
    expect(ids(filtra(rete, { pesoMinimo: 0, soloComponentePrincipale: true, massimoNodi: 5 }))).toEqual([1, 2, 3])
    expect(filtra({ ...rete, nodes: [], edges: [] }, { pesoMinimo: 0, soloComponentePrincipale: true, massimoNodi: 0 }).nodes).toEqual([])
  })
})

describe('In evidenza', () => {
  const e = evidenze(rete)

  it('REQ-ANA-14 numeri della rete: densità, grado medio, componenti, centralizzazione, transitività', () => {
    expect(e.nodi).toBe(6); expect(e.archi).toBe(5)
    expect(e.densita).toBeCloseTo(5 / 15)
    expect(e.gradoMedio).toBeCloseTo(10 / 6)
    expect(e.componenti).toBe(2); expect(e.principale).toBe(4); expect(e.quotaPrincipale).toBeCloseTo(4 / 6)
    expect(e.isolati).toBe(0)
    // gradi 2,2,3,1,1,1: Σ(3 − d) = 8, diviso (n−1)(n−2) = 20
    expect(e.centralizzazione).toBeCloseTo(0.4)
    // un triangolo; triadi connesse 1+1+3+0+0+0 = 5
    expect(e.transitivita).toBeCloseTo(3 / 5)
    expect(e.conInferenze).toBe(1)
  })

  it('REQ-ANA-14 REQ-CMP-02 i primi tre per misura, i ponti, i legami più forti, le comunità', () => {
    expect(e.primi.forza.map(v => v.label)).toEqual(['Carlo', 'Bertrando', 'Guido'])
    expect(e.primi.grado[0]).toEqual({ id: 3, label: 'Guido', valore: 3 })
    expect(e.primi.betweenness.map(v => v.label)).toEqual(['Guido'])      // gli zeri non si elencano
    expect(e.primi.closeness.map(v => v.label)).toEqual(['Pietro', 'Ugo', 'Guido'])   // a pari valore, in ordine alfabetico
    expect(e.ponti).toEqual([{ id: 3, label: 'Guido', valore: 0.4 / 3 }])
    expect(e.legami.map(l => [l.a.label, l.b.label, l.peso])).toEqual([['Carlo', 'Bertrando', 5], ['Pietro', 'Ugo', 3], ['Carlo', 'Guido', 2]])
    expect(e.comunita.numero).toBe(3)
    expect(e.comunita.grandi[0]).toEqual({ comunita: 0, nodi: 3, guida: { id: 1, label: 'Carlo', valore: 7 } })
    expect(evidenze(rete, 1).primi.forza).toHaveLength(1)
  })

  it('REQ-ANA-14 casi limite: un solo nodo, misure assenti, rete vuota', () => {
    const solo = evidenze({ ...rete, nodes: [[1, 'Solo', 1, 'person', 0]], edges: [], measures: {} })
    expect(solo).toMatchObject({ nodi: 1, densita: 0, centralizzazione: 0, transitivita: 0, isolati: 1, componenti: 1 })
    expect(solo.primi.forza).toEqual([])
    expect(solo.comunita.grandi[0].guida.label).toBe('Solo')
    const vuota = evidenze({ ...rete, nodes: [], edges: [], measures: {} })
    expect(vuota).toMatchObject({ nodi: 0, gradoMedio: 0, quotaPrincipale: 0, principale: 0 })
  })

  it('REQ-ANA-14 la transitività si salta quando costerebbe troppo al browser', () => {
    // rete completa di k nodi: lavoro k(k−1)/2 × (k−1), oltre la soglia per k = 230
    const completa = (k: number) => {
      const archi: GraphData['edges'] = []
      for (let i = 0; i < k; i++) for (let j = i + 1; j < k; j++) archi.push([i, j, 1])
      return [Array.from({ length: k }, (_, i) => [i, String(i), 1, 'person', 0] as GraphData['nodes'][number]), archi] as const
    }
    expect(230 * 229 * 229 / 2).toBeGreaterThan(LAVORO_MASSIMO_TRIANGOLI)
    expect(gradiETransitivita(...completa(230)).transitivita).toBeNull()
    expect(gradiETransitivita(...completa(20)).transitivita).toBeCloseTo(1)
  })

  it('REQ-ANA-14 lettura in parole', () => {
    const base: Evidenze = { ...e, componenti: 1, quotaPrincipale: 1, centralizzazione: 0.3, densita: 0.1, transitivita: 0.2, nodi: 30 }
    expect(lettura(base)).toBe('')
    expect(lettura({ ...base, componenti: 4, quotaPrincipale: 0.3 })).toContain('frammentata')
    expect(lettura({ ...base, componenti: 2, quotaPrincipale: 0.9 })).toContain('90% dei nodi e 1 gruppo staccato')
    expect(lettura({ ...base, componenti: 3, quotaPrincipale: 0.8 })).toContain('2 gruppi staccati')
    expect(lettura({ ...base, centralizzazione: 0.7 })).toContain('accentrata')
    expect(lettura({ ...base, centralizzazione: 0.05 })).toContain('Non ha un centro netto')
    expect(lettura({ ...base, densita: 0.5 })).toContain('densa')
    expect(lettura({ ...base, densita: 0.01 })).toContain('rada')
    expect(lettura({ ...base, transitivita: 0.8 })).toContain('triangoli chiusi')
  })
})
