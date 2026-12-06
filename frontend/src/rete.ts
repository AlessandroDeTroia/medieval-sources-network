// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Calcoli sul grafo fatti nel browser, sulla rete già arrivata dal server: filtri di visualizzazione per le reti
// grandi e il riquadro «In evidenza». Non chiedono nulla al server; le misure per nodo (grado, forza,
// betweenness, closeness, eigenvector, comunità) sono quelle calcolate dal server e qui si ordinano soltanto.
import type { GraphData } from './api'

export type Nodo = GraphData['nodes'][number]          // [id, etichetta, menzioni, tipo, inferite]
export type Arco = GraphData['edges'][number]          // [a, b, peso]

export interface FiltriVista {
  pesoMinimo: number             // legami più deboli di così non si disegnano
  soloComponentePrincipale: boolean
  massimoNodi: number            // 0 = tutti; altrimenti i primi per forza
}
export const FILTRI_PREDEFINITI: FiltriVista = { pesoMinimo: 0, soloComponentePrincipale: false, massimoNodi: 0 }
/** Oltre questa soglia la vista parte dai nodi più forti: disegnare tutto rallenta senza aggiungere leggibilità. */
export const NODI_MOLTI = 1500

/** Componenti connesse (visita in ampiezza): elenco di insiemi di id, dalla più grande. */
export function componenti(nodi: Nodo[], archi: Arco[]): Set<number>[] {
  const vicini = new Map<number, number[]>(nodi.map(([id]) => [id, []]))
  for (const [a, b] of archi) { vicini.get(a)?.push(b); vicini.get(b)?.push(a) }
  const visti = new Set<number>()
  const out: Set<number>[] = []
  for (const [id] of nodi) {
    if (visti.has(id)) continue
    const comp = new Set<number>([id])
    const coda = [id]
    visti.add(id)
    while (coda.length) {
      for (const v of vicini.get(coda.pop()!) ?? []) {
        if (!visti.has(v)) { visti.add(v); comp.add(v); coda.push(v) }
      }
    }
    out.push(comp)
  }
  return out.sort((x, y) => y.size - x.size)
}

/** La rete da disegnare: filtri della vista applicati alla rete calcolata (misure invariate). */
export function filtra(rete: GraphData, f: FiltriVista): GraphData & { nascosti: number } {
  let archi = rete.edges.filter(([, , w]) => w >= f.pesoMinimo)
  let nodi = rete.nodes
  if (f.pesoMinimo > 0) {                     // un nodo rimasto senza legami non dice più nulla
    const usati = new Set(archi.flatMap(([a, b]) => [a, b]))
    nodi = nodi.filter(([id]) => usati.has(id))
  }
  if (f.massimoNodi > 0 && nodi.length > f.massimoNodi) {
    const forza = (id: number) => rete.measures[String(id)]?.forza ?? 0
    const tenuti = new Set([...nodi].sort((x, y) => forza(y[0]) - forza(x[0])).slice(0, f.massimoNodi).map(([id]) => id))
    nodi = nodi.filter(([id]) => tenuti.has(id))
  }
  let ids = new Set(nodi.map(([id]) => id))
  archi = archi.filter(([a, b]) => ids.has(a) && ids.has(b))
  if (f.soloComponentePrincipale && nodi.length) {
    const principale = componenti(nodi, archi)[0]
    nodi = nodi.filter(([id]) => principale.has(id))
    ids = principale
    archi = archi.filter(([a, b]) => ids.has(a) && ids.has(b))
  }
  return { ...rete, nodes: nodi, edges: archi, nascosti: rete.nodes.length - nodi.length }
}

export interface VoceEvidenza { id: number; label: string; valore: number }
export interface Evidenze {
  nodi: number; archi: number; densita: number; gradoMedio: number
  componenti: number; principale: number; quotaPrincipale: number; isolati: number
  centralizzazione: number                        // del grado, Freeman (1978): 1 = stella, 0 = tutti uguali
  transitivita: number | null                     // triangoli chiusi sulle triadi (Wasserman e Faust 1994); null se troppo costosa
  conInferenze: number                            // nodi con almeno una menzione inferita
  primi: Record<string, VoceEvidenza[]>          // i primi 3 per misura
  ponti: VoceEvidenza[]                           // betweenness alta rispetto al grado
  legami: { a: VoceEvidenza; b: VoceEvidenza; peso: number }[]
  comunita: { numero: number; grandi: { comunita: number; nodi: number; guida: VoceEvidenza }[] }
}
export const MISURE_EVIDENZA = ['grado', 'forza', 'betweenness', 'closeness', 'eigenvector'] as const

/** Oltre questo lavoro (somma, sui legami, del grado minore dei due estremi) la transitività non si calcola nel browser. */
export const LAVORO_MASSIMO_TRIANGOLI = 5_000_000

/** Grado (sulla rete data) e transitività globale: 3 × triangoli / triadi connesse. */
export function gradiETransitivita(nodi: Nodo[], archi: Arco[]): { gradi: Map<number, number>; transitivita: number | null } {
  const vicini = new Map<number, Set<number>>(nodi.map(([id]) => [id, new Set()]))
  for (const [a, b] of archi) { if (a !== b) { vicini.get(a)?.add(b); vicini.get(b)?.add(a) } }
  const gradi = new Map([...vicini].map(([id, v]) => [id, v.size]))
  let lavoro = 0
  for (const [a, b] of archi) lavoro += Math.min(gradi.get(a) ?? 0, gradi.get(b) ?? 0)
  if (lavoro > LAVORO_MASSIMO_TRIANGOLI) return { gradi, transitivita: null }
  let triangoli = 0
  for (const [a, b] of archi) {
    if (a === b) continue
    const [piccolo, grande] = (gradi.get(a) ?? 0) <= (gradi.get(b) ?? 0) ? [vicini.get(a)!, vicini.get(b)!] : [vicini.get(b)!, vicini.get(a)!]
    for (const v of piccolo) if (grande.has(v)) triangoli++
  }
  triangoli /= 3                                    // ogni triangolo contato una volta per lato
  let triadi = 0
  for (const d of gradi.values()) triadi += (d * (d - 1)) / 2
  return { gradi, transitivita: triadi ? (3 * triangoli) / triadi : 0 }
}

/** Il riquadro «In evidenza»: numeri della rete visibile e i nodi che emergono per ciascuna misura. */
export function evidenze(rete: GraphData, quanti = 3): Evidenze {
  const n = rete.nodes.length
  const m = rete.edges.length
  const label = new Map(rete.nodes.map(([id, l]) => [id, l]))
  const misura = (id: number, k: string) => rete.measures[String(id)]?.[k] ?? 0
  const voce = (id: number, valore: number): VoceEvidenza => ({ id, label: label.get(id) ?? String(id), valore })
  const comps = componenti(rete.nodes, rete.edges)
  const primi: Record<string, VoceEvidenza[]> = {}
  for (const k of MISURE_EVIDENZA) {
    primi[k] = rete.nodes.map(([id]) => voce(id, misura(id, k)))
      .filter(v => v.valore > 0).sort((x, y) => y.valore - x.valore || x.label.localeCompare(y.label)).slice(0, quanti)
  }
  // ponti: nodi con betweenness alta in proporzione ai loro legami (Burt 1992: chi colma un buco strutturale)
  const ponti = rete.nodes
    .filter(([id]) => misura(id, 'grado') >= 2 && misura(id, 'betweenness') > 0)
    .map(([id]) => voce(id, misura(id, 'betweenness') / misura(id, 'grado')))
    .sort((x, y) => y.valore - x.valore).slice(0, quanti)
  const legami = [...rete.edges].sort((x, y) => y[2] - x[2]).slice(0, quanti)
    .map(([a, b, w]) => ({ a: voce(a, 0), b: voce(b, 0), peso: w }))
  const perComunita = new Map<number, number[]>()
  for (const [id] of rete.nodes) {
    const c = misura(id, 'comunita')
    perComunita.set(c, [...(perComunita.get(c) ?? []), id])
  }
  const grandi = [...perComunita.entries()].sort((x, y) => y[1].length - x[1].length).slice(0, quanti)
    .map(([c, ids]) => {
      const guida = ids.reduce((best, id) => misura(id, 'forza') > misura(best, 'forza') ? id : best, ids[0])
      return { comunita: c, nodi: ids.length, guida: voce(guida, misura(guida, 'forza')) }
    })
  const conLegami = new Set(rete.edges.flatMap(([a, b]) => [a, b]))
  const { gradi, transitivita } = gradiETransitivita(rete.nodes, rete.edges)
  let gmax = 0
  for (const d of gradi.values()) gmax = Math.max(gmax, d)
  let scarto = 0
  for (const d of gradi.values()) scarto += gmax - d
  return {
    nodi: n, archi: m, densita: n > 1 ? (2 * m) / (n * (n - 1)) : 0, gradoMedio: n ? (2 * m) / n : 0,
    componenti: comps.length, principale: comps[0]?.size ?? 0, quotaPrincipale: n ? (comps[0]?.size ?? 0) / n : 0,
    isolati: rete.nodes.filter(([id]) => !conLegami.has(id)).length,
    centralizzazione: n > 2 ? scarto / ((n - 1) * (n - 2)) : 0, transitivita,
    conInferenze: rete.nodes.filter(n => n[4] > 0).length,
    primi, ponti, legami, comunita: { numero: perComunita.size, grandi },
  }
}

/** Una lettura in parole dei numeri della rete. Le soglie sono indicative, non test statistici:
 *  per dire se una struttura è più marcata del caso servono le verifiche sul modello nullo delle reti salvate. */
export function lettura(e: Evidenze): string {
  const frasi: string[] = []
  if (e.componenti > 1 && e.quotaPrincipale < 0.5) frasi.push('La rete è frammentata: nessuna componente raccoglie metà dei nodi.')
  else if (e.componenti > 1) frasi.push(`Una componente principale con il ${Math.round(100 * e.quotaPrincipale)}% dei nodi e ${e.componenti - 1} ${e.componenti === 2 ? 'gruppo staccato' : 'gruppi staccati'}.`)
  if (e.centralizzazione >= 0.5) frasi.push('È accentrata: pochi nodi hanno gran parte dei legami.')
  else if (e.centralizzazione <= 0.1 && e.nodi > 3) frasi.push('Non ha un centro netto: i legami sono distribuiti.')
  if (e.densita >= 0.3) frasi.push('È densa: molti dei legami possibili ci sono.')
  else if (e.densita < 0.05 && e.nodi > 20) frasi.push('È rada: ogni nodo è legato a pochi altri.')
  if (e.transitivita !== null && e.transitivita >= 0.5) frasi.push('Molti triangoli chiusi: con la co-presenza è atteso, perché chi compare nella stessa unità è legato a tutti gli altri.')
  return frasi.join(' ')
}
