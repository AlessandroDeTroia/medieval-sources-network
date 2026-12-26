// Calcoli sul grafo fatti nel browser: filtri della vista e riquadro «In evidenza» (REQ-ANA-13, REQ-ANA-14).
import { describe, expect, it } from 'vitest'
import type { GraphData } from '../src/api'
import { LAVORO_MASSIMO_TRIANGOLI, allargaCentro, componenti, contrasto, evidenze, filtra, gradiETransitivita, opacitaLegami, raggioNodi, spessoreLegami, velato, spiegazioni, comeTesto, DEFINIZIONI, type Evidenze, type Termine } from '../src/rete'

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
    expect(e.ponti.centri.map(v => v.label)).toEqual(['Guido'])            // il più collegato è il centro, non un ponte
    expect(e.ponti.ponti).toEqual([])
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

  it('REQ-ANA-14 REQ-CMP-02 REQ-CMP-10 spiegazioni in parole: frasi fisse con i valori, termini con valore e definizione', () => {
    const sp = spiegazioni(e, { unita: 'document', modularita: 0.45 })
    expect(sp.map(x => x.tema)).toEqual(['Coesione', 'Chi sta al centro', 'Chi fa da ponte', 'Gruppi e cerchie'])
    const [coes, centro, ponte, gruppi] = sp.map(comeTesto)
    expect(coes).toBe('La rete è molto densa: ogni nodo è legato in media a 1,7 altri. '
      + 'È divisa in 2 parti separate; la maggiore raccoglie il 67% dei nodi. '
      + 'Vuol dire che molti compaiono nello stesso documento con molti altri.')
    expect(centro).toContain('La rete è raccolta attorno ad alcuni centri.')
    expect(centro).toContain('Il nodo con più legami è Guido: 3 legami, il 60% degli altri nodi.')
    expect(centro).toContain('emerge invece Carlo (forza)')
    expect(centro).toContain('Carlo ha meno legami ma con nodi a loro volta centrali: è il primo per eigenvector.')
    expect(ponte).toContain("L'intermediario principale è Guido: da lì passa il 40% dei percorsi più brevi")
    expect(ponte).toContain('centro e intermediazione coincidono')
    expect(gruppi).toBe('Si distinguono 3 comunità, ben separate; la maggiore, con 3 nodi, ruota attorno a Carlo. '
      + 'Ci sono molti triangoli chiusi: chi è legato allo stesso nodo spesso è legato anche tra sé. Con la co-presenza è in parte atteso, perché chi compare nella stessa unità è legato a tutti gli altri.')
    // e i legami da cui vengono le frasi, per leggerne i passi
    expect(sp.every(x => x.coppie!.length > 0 && x.coppie!.length <= 3)).toBe(true)
    // ogni termine porta il valore e la definizione
    const termini = sp.flatMap(x => x.pezzi).filter((p): p is Termine => typeof p !== 'string')
    expect(termini.find(t => t.t === 'molto densa')).toEqual({ t: 'molto densa', valore: 'densità 0,33', spiega: DEFINIZIONI.densita })
    expect(termini.find(t => t.t === 'ben separate')!.valore).toBe('modularità 0,45')
    expect(termini.every(t => t.valore && t.spiega)).toBe(true)
  })

  it('REQ-ANA-14 spiegazioni: le soglie scelgono la formulazione', () => {
    const testo = (x: Partial<Evidenze>, c = {}) => spiegazioni({ ...e, ...x }, c).map(comeTesto).join(' ')
    expect(testo({ densita: 0.15 })).toContain('abbastanza densa')
    expect(testo({ densita: 0.05, componenti: 1, quotaPrincipale: 1 })).toContain('è rada')
    expect(testo({ densita: 0.05, componenti: 1, quotaPrincipale: 1 })).toContain('È tutta collegata')
    expect(testo({ densita: 0.05, componenti: 1 }, { unita: 'sentence' })).toContain('Ognuno compare nella stessa frase con pochi altri')
    expect(testo({ densita: 0.01, quotaPrincipale: 0.3, componenti: 5 })).toContain('le parti non compaiono mai nella stessa unità')
    expect(testo({ densita: 0.01, quotaPrincipale: 0.8 }, { unita: 'paragraph' })).toContain('le fonti non mettono mai nello stesso paragrafo con il gruppo principale')
    expect(testo({ densita: 0.01 })).toContain('molto rada')
    expect(testo({ centralizzazione: 0.7 })).toContain('accentrata')
    expect(testo({ centralizzazione: 0.7 })).toContain('I legami si concentrano su pochi nodi.')
    expect(testo({ centralizzazione: 0.1 })).toContain('diffusa, senza un centro netto')
    expect(testo({ centralizzazione: 0.1 })).toContain('Nessun nodo raccoglie molti più legami degli altri.')
    expect(testo({}, { modularita: 0.35 })).toContain('riconoscibili')
    expect(testo({}, { modularita: 0.1 })).toContain('poco separate')
    expect(testo({ transitivita: 0.3 })).toContain('una parte dei triangoli chiusi')
    expect(testo({ transitivita: 0.1 })).toContain('pochi triangoli chiusi: i legami non formano cerchie chiuse')
    expect(testo({ transitivita: 0.3 })).not.toContain('catene')
    // la scala usata si legge accanto, con il valore (REQ-CMP-10)
    const soglie = (x: Partial<Evidenze>, c = {}) => spiegazioni({ ...e, ...x }, c).map(s => s.soglia)
    expect(soglie({ densita: 0.05 })[0]).toBe('densità 0,05: «rada» da 0,03, «abbastanza densa» da 0,10')
    expect(soglie({ densita: 0.01 })[0]).toBe('densità 0,01: «molto rada» sotto 0,03')
    expect(soglie({ densita: 0.4, centralizzazione: 0.1 }).slice(0, 2)).toEqual(['densità 0,40: «molto densa» da 0,30', 'centralizzazione 0,10: «diffusa, senza un centro netto» sotto 0,20'])
    expect(soglie({ transitivita: 0.1 }, { modularita: 0.35 })[3]).toBe('modularità 0,35: «riconoscibili» da 0,30, «ben separate» da 0,40; transitività 0,10: «pochi triangoli chiusi» sotto 0,20')
    // nessuna frase dice che cosa voglia dire la rete nella storia: spetta allo studioso
    for (const x of [{ centralizzazione: 0.7 }, { centralizzazione: 0.1 }, { densita: 0.5 }]) expect(testo(x)).not.toMatch(/potere|influenza|prestigi|domina/)
    expect(testo({ transitivita: null })).not.toContain('triangoli')
    expect(testo({ conInferenze: 4 })).toContain('Attenzione: il 67% dei nodi ha menzioni inferite')
    // senza intermediari, senza ponti diversi dal primo, con un solo nodo
    expect(testo({ primi: { ...e.primi, betweenness: [] } })).toContain('Nessun nodo fa da intermediario')
    const stessi = { ...e.primi, grado: [e.primi.forza[0]], eigenvector: [e.primi.forza[0]] }
    const ponte = { id: 1, label: 'Carlo', valore: 2, grado: 3, gruppi: 2, coppie: 2, centri: [3], porta: 2, soli: 2 }
    const t = testo({ primi: stessi, ponti: { ...e.ponti, ponti: [ponte], porte: [ponte] } })
    expect(t).toContain('Lo stesso nodo è anche il primo per eigenvector')
    expect(t).not.toContain('emerge invece')
    expect(t).toContain('Tolti i nodi centrali, il primo ponte tra gruppi è Carlo: con 3 legami mette in contatto 2 gruppi e sta a un passo da Guido.')
    expect(t).toContain('È anche la prima porta verso il centro: 2 nodi ci arrivano, in due passi, solo da lì.')
    expect(testo({ primi: { ...e.primi, grado: [], forza: [], eigenvector: [] } })).toContain('La rete è raccolta')
    expect(testo({ comunita: { numero: 1, grandi: e.comunita.grandi } }, { modularita: 0.5 })).toContain('Tutti i nodi stanno in una sola comunità.')
    expect(spiegazioni({ ...e, nodi: 1 }).map(comeTesto)).toEqual(["Con un solo nodo non c'è una rete da descrivere."])
  })
})

describe('Grandezza di nodi e legami', () => {
  it('REQ-ANA-32 valori uguali: nodi piccoli; valori distinti: chi spicca è grande', () => {
    const uguali = Array(24).fill(6) as number[]
    expect(contrasto(uguali)).toBe(0)
    expect(contrasto([])).toBe(0)
    expect(raggioNodi(uguali, 800, 400)(6)).toBeLessThan(8)                       // prima erano 17 per tutti
    const stella = [40, ...Array(23).fill(1)] as number[]
    const r = raggioNodi(stella, 800, 400)
    expect(r(40)).toBeGreaterThan(14)
    expect(r(1)).toBeLessThan(r(40) / 2)
    expect(r(20)).toBeLessThan(r(40))
  })
  it('REQ-ANA-32 più nodi nello stesso riquadro, nodi più piccoli; valori a zero o nessun nodo senza errori', () => {
    const v = (n: number) => [40, ...Array(n - 1).fill(1)] as number[]
    expect(raggioNodi(v(800), 800, 400)(40)).toBeLessThan(raggioNodi(v(20), 800, 400)(40))
    expect(raggioNodi([0, 0], 800, 400)(0)).toBeGreaterThan(0)
    expect(raggioNodi([], 800, 400)(0)).toBeGreaterThan(0)
  })
  it('REQ-ANA-32 legami: sottili se i pesi sono uguali, più spessi i più forti', () => {
    expect(spessoreLegami([5, 5, 5])(5)).toBeCloseTo(0.9)
    const s = spessoreLegami([1, 1, 1, 30])
    expect(s(30)).toBeGreaterThan(3)
    expect(s(1)).toBeLessThan(2)
    expect(spessoreLegami([])(0)).toBeCloseTo(0.9)
  })
  it('REQ-UI-61 legami: opachi se pochi, più trasparenti quanti più sono, meno in un riquadro grande', () => {
    expect(opacitaLegami(40, 800, 500)).toBe(1)
    expect(opacitaLegami(0, 800, 500)).toBe(1)
    expect(opacitaLegami(1000, 800, 500)).toBeLessThan(.35)
    expect(opacitaLegami(5000, 800, 500)).toBeLessThan(opacitaLegami(1000, 800, 500))
    expect(opacitaLegami(1000, 1200, 800)).toBeGreaterThan(opacitaLegami(1000, 800, 500))
    expect(opacitaLegami(1e6, 800, 500)).toBeGreaterThan(.05)                       // mai del tutto invisibili
  })
  it('REQ-UI-62 il gruppo principale si allarga verso l\'anello, di più al centro, senza cambiare direzioni né chi sta fuori', () => {
    const punti: Record<string, { x: number; y: number }> = { fuori: { x: 100, y: 0 }, fuori2: { x: -100, y: 0 } }
    const dentro: string[] = []
    for (let r = 1; r <= 4; r++) for (let k = 0; k < 8; k++) { const n = `${r}-${k}`, t = k * Math.PI / 4; dentro.push(n); punti[n] = { x: 10 * r * Math.cos(t), y: 10 * r * Math.sin(t) } }
    const nuovi = allargaCentro(punti, dentro)
    const cresce = (n: string) => Math.hypot(nuovi[n].x, nuovi[n].y) / Math.hypot(punti[n].x, punti[n].y)
    expect(cresce('1-1')).toBeGreaterThan(cresce('4-1'))
    expect(cresce('4-1')).toBeGreaterThan(1.5)
    expect(Math.hypot(nuovi['4-1'].x, nuovi['4-1'].y)).toBeLessThan(100)                // non copre l'anello
    expect(Math.atan2(nuovi['2-3'].y, nuovi['2-3'].x)).toBeCloseTo(Math.atan2(punti['2-3'].y, punti['2-3'].x))
    expect(nuovi.fuori).toEqual({ x: 100, y: 0 })
    expect(allargaCentro(punti, ['1-1'])).toBe(punti)
  })
  it('REQ-UI-61 un colore velato è già moltiplicato per la sua opacità, come lo somma Sigma', () => {
    expect(velato('#ff8000', .5)).toBe('#80400080')
    expect(velato('#ff8000', 1)).toBe('#ff8000')
    expect(velato('red', .5)).toBe('red')                                           // un colore non esadecimale resta com'è
  })
})
