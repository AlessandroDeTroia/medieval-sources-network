// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Ponti tra gruppi e porte verso il centro (REQ-ANA-36), calcolati nel browser sulla rete disegnata.
//
// La betweenness da sola mette in testa i nodi con più legami, cioè di nuovo i centri. Qui i centri si riconoscono e
// si tengono da parte, e tra gli altri si cerca chi mette in contatto gruppi diversi:
// - centro: z del grado ≥ 2,5 dentro il proprio gruppo (gli «hub» di Guimerà e Amaral 2005) o nell'intera rete;
//   se nessuno supera la soglia, il solo nodo con più legami;
// - ponte: intermediazione parziale di Gould e Fernandez (1989) tra gruppi diversi. Ogni coppia di vicini del nodo che
//   sta in due gruppi e non è legata direttamente vale 1 diviso il numero di chi la mette in contatto: 1 se c'è solo lui;
// - porta: chi sta a un passo da un centro ed è il tramite di persone che ne distano due, contate con lo stesso criterio.
// I gruppi sono le comunità di Louvain già calcolate dal server (docs/ponti-tra-gruppi.md).
import { LOCALE, tr } from './lingua'
import type { GraphData } from './api'

export interface Ponte {
  id: number; label: string
  valore: number                 // intermediazione parziale tra gruppi diversi
  grado: number
  gruppi: number                 // gruppi diversi tra i suoi vicini e il suo
  coppie: number | null          // coppie di gruppi diversi che si raggiungono in due passi solo da qui; null se stimato
  centri: number[]               // nodi centrali a un passo, dal più collegato
  porta: number                  // tramite verso il centro: somma parziale
  soli: number                   // nodi che arrivano al centro, in due passi, solo da qui
}
export interface AnalisiPonti {
  centri: { id: number; label: string }[]
  ponti: Ponte[]                 // tra gruppi, dal più forte, senza i centri
  porte: Ponte[]                 // verso il centro, da quella con più nodi che non hanno altra via, senza i centri
  valori: Map<number, number>    // il valore di ponte di ogni nodo, centri compresi
  /** «coppie»: conteggio esatto; «betweenness»: rete troppo fitta, betweenness divisa per il grado (Everett e Valente 2016) */
  metodo: 'coppie' | 'betweenness'
  /** falso se nessun nodo supera la soglia: il centro è solo quello con più legami */
  oltreSoglia: boolean
}
/** Soglia degli hub di Guimerà e Amaral (2005). */
export const Z_CENTRO = 2.5
/** Oltre questi passi (somma dei quadrati dei gradi) il conteggio delle coppie bloccherebbe la pagina. */
export const PASSI_MASSIMI = 20_000_000
/** Quanti ponti si mettono in risalto nel grafo e nella lettura. */
export const PONTI_IN_VISTA = 10

/** I nodi con molti più legami degli altri: dentro il proprio gruppo o nell'intera rete. */
function nodiCentrali(vicini: number[][], gruppo: number[], forza: number[]): { centri: Set<number>; oltreSoglia: boolean } {
  const conLegami = vicini.flatMap((v, i) => (v.length ? [i] : []))
  const centri = new Set<number>()
  const segna = (nodi: number[], valore: (i: number) => number) => {
    const media = nodi.reduce((s, i) => s + valore(i), 0) / nodi.length
    const scarto = Math.sqrt(nodi.reduce((s, i) => s + (valore(i) - media) ** 2, 0) / nodi.length)
    if (scarto > 0) for (const i of nodi) if ((valore(i) - media) / scarto >= Z_CENTRO) centri.add(i)
  }
  if (!conLegami.length) return { centri, oltreSoglia: false }
  segna(conLegami, i => vicini[i].length)
  const perGruppo = new Map<number, number[]>()
  for (const i of conLegami) {
    const g = perGruppo.get(gruppo[i])
    if (g) g.push(i); else perGruppo.set(gruppo[i], [i])
  }
  const interni = vicini.map((v, i) => v.reduce((s, j) => s + (gruppo[j] === gruppo[i] ? 1 : 0), 0))
  for (const nodi of perGruppo.values()) segna(nodi, i => interni[i])
  const oltreSoglia = centri.size > 0
  if (!oltreSoglia) centri.add(conLegami.reduce((m, i) =>
    vicini[i].length > vicini[m].length || (vicini[i].length === vicini[m].length && forza[i] > forza[m]) ? i : m))
  return { centri, oltreSoglia }
}

export function analisiPonti(rete: GraphData, passiMassimi = PASSI_MASSIMI): AnalisiPonti {
  const n = rete.nodes.length
  const indice = new Map(rete.nodes.map(([id], i) => [id, i]))
  const misura = (i: number, k: string) => rete.measures[String(rete.nodes[i][0])]?.[k] ?? 0
  const insiemi = rete.nodes.map(() => new Set<number>())
  for (const [a, b] of rete.edges) {
    const i = indice.get(a), j = indice.get(b)
    if (i !== undefined && j !== undefined && i !== j) { insiemi[i].add(j); insiemi[j].add(i) }
  }
  const vicini = insiemi.map(s => [...s])
  const gruppo = rete.nodes.map((_, i) => misura(i, 'comunita'))
  const { centri, oltreSoglia } = nodiCentrali(vicini, gruppo, rete.nodes.map((_, i) => misura(i, 'forza')))

  const valore = new Array<number>(n).fill(0)
  const sole = new Array<number>(n).fill(0)
  const esatto = vicini.reduce((s, v) => s + v.length ** 2, 0) <= passiMassimi
  if (esatto) {
    // per ogni nodo s: a quanti passano per due passi verso t, e da chi; ogni coppia si incontra due volte, una per verso
    const tramiti = new Int32Array(n)
    for (let s = 0; s < n; s++) {
      const toccati: number[] = []
      for (const v of vicini[s]) for (const t of vicini[v]) if (tramiti[t]++ === 0) toccati.push(t)
      for (const v of vicini[s]) for (const t of vicini[v]) {
        if (t <= s || gruppo[t] === gruppo[s] || insiemi[s].has(t)) continue
        valore[v] += 1 / tramiti[t]
        if (tramiti[t] === 1) sole[v]++
      }
      for (const t of toccati) tramiti[t] = 0
    }
  } else {
    for (let i = 0; i < n; i++) {
      if (vicini[i].length > 1 && vicini[i].some(j => gruppo[j] !== gruppo[i])) valore[i] = misura(i, 'betweenness') / vicini[i].length
    }
  }

  const porta = new Array<number>(n).fill(0)
  const soli = new Array<number>(n).fill(0)
  const aUnPasso = vicini.map((v, i) => !centri.has(i) && v.some(j => centri.has(j)))
  for (let i = 0; i < n; i++) {
    if (centri.has(i) || aUnPasso[i]) continue
    const tramite = vicini[i].filter(j => aUnPasso[j])
    for (const j of tramite) porta[j] += 1 / tramite.length
    if (tramite.length === 1) soli[tramite[0]]++
  }

  const perGrado = (i: number, j: number) => vicini[j].length - vicini[i].length || rete.nodes[i][1].localeCompare(rete.nodes[j][1], LOCALE)
  const voce = (i: number): Ponte => ({
    id: rete.nodes[i][0], label: rete.nodes[i][1], valore: valore[i], grado: vicini[i].length,
    gruppi: new Set([gruppo[i], ...vicini[i].map(j => gruppo[j])]).size, coppie: esatto ? sole[i] : null,
    centri: vicini[i].filter(j => centri.has(j)).sort(perGrado).map(j => rete.nodes[j][0]), porta: porta[i], soli: soli[i],
  })
  const ordina = (di: number[], poi: number[] = di) => rete.nodes.map((_, i) => i).filter(i => !centri.has(i) && poi[i] > 0)
    .sort((i, j) => di[j] - di[i] || poi[j] - poi[i] || perGrado(i, j)).map(voce)
  return {
    centri: [...centri].sort(perGrado).map(i => ({ id: rete.nodes[i][0], label: rete.nodes[i][1] })),
    ponti: ordina(valore), porte: ordina(soli, porta),
    valori: new Map(rete.nodes.map(([id], i) => [id, valore[i]])), metodo: esatto ? 'coppie' : 'betweenness', oltreSoglia,
  }
}

/** «A», «A e B», «A, B e altri 3». */
export function elenca(nomi: string[], quanti = 2): string {
  if (nomi.length > quanti + 1) return tr('{0} e altri {1}', { 0: nomi.slice(0, quanti).join(', '), 1: nomi.length - quanti })
  return nomi.length > 1 ? `${nomi.slice(0, -1).join(', ')} ${tr('e')} ${nomi[nomi.length - 1]}` : nomi[0] ?? ''
}
/** I nodi centrali a un passo da un ponte, per nome. */
export function centriVicini(a: AnalisiPonti, p: Ponte): string[] {
  const nome = new Map(a.centri.map(c => [c.id, c.label]))
  return p.centri.map(id => nome.get(id)!)
}
/** «3 gruppi · a un passo da Manfredi di Svevia». */
export function descriviPonte(a: AnalisiPonti, p: Ponte): string {
  const vicino = centriVicini(a, p)
  return `${p.gruppi === 1 ? tr('1 gruppo') : tr('{0} gruppi', { 0: p.gruppi })}${vicino.length ? ` ${tr('· a un passo da {0}', { 0: elenca(vicino) })}` : ''}`
}
