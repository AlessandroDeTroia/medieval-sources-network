// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Calcoli sul grafo fatti nel browser, sulla rete già arrivata dal server: filtri di visualizzazione per le reti
// grandi e il riquadro «In evidenza». Non chiedono nulla al server; le misure per nodo (grado, forza,
// betweenness, closeness, eigenvector, comunità) sono quelle calcolate dal server e qui si ordinano soltanto.
import type { GraphData } from './api'
import { analisiPonti, centriVicini, elenca, type AnalisiPonti } from './ponti'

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

// ------------------------------------------------------------------ grandezza di nodi e legami nel disegno (REQ-ANA-32)
/** Quanto i valori si distinguono: 0 se quasi tutti sono vicini al massimo, verso 1 se pochi spiccano sugli altri. */
export function contrasto(valori: number[]): number {
  if (!valori.length) return 0
  const v = [...valori].sort((a, b) => a - b)
  const max = v[v.length - 1]
  return max > 0 ? 1 - Math.max(0, v[Math.floor((v.length - 1) / 2)]) / max : 0
}
/** Raggio dei nodi in pixel. L'area segue il valore, ma il massimo dipende da due cose: lo spazio che ogni nodo ha nel
 *  riquadro, e quanto i valori si distinguono. Se il grado è lo stesso per tutti la grandezza non dice nulla: i nodi
 *  restano piccoli e si vedono i legami. */
export function raggioNodi(valori: number[], larghezza: number, altezza: number): (valore: number) => number {
  const max = valori.reduce((m, v) => Math.max(m, v), 0)
  const spazio = Math.sqrt((larghezza * altezza) / Math.max(1, valori.length))
  const ampio = Math.max(8, Math.min(16, 0.3 * spazio))
  const minimo = Math.max(2, Math.min(3.5, 0.08 * spazio))
  const tetto = minimo + (ampio - minimo) * (0.3 + 0.7 * contrasto(valori))
  return v => minimo + (tetto - minimo) * (max > 0 ? Math.sqrt(Math.max(0, v) / max) : 0)
}
/** Spessore dei legami in pixel, con lo stesso criterio: pesi tutti uguali, linee sottili tutte uguali. */
export function spessoreLegami(pesi: number[]): (peso: number) => number {
  const max = pesi.reduce((m, w) => Math.max(m, w), 0)
  const c = contrasto(pesi)
  return w => 0.9 + 3.6 * c * (max > 0 ? Math.sqrt(Math.max(0, w) / max) : 0)
}

export interface VoceEvidenza { id: number; label: string; valore: number }
export interface Evidenze {
  nodi: number; archi: number; densita: number; gradoMedio: number
  componenti: number; principale: number; quotaPrincipale: number; isolati: number
  centralizzazione: number                        // del grado, Freeman (1978): 1 = stella, 0 = tutti uguali
  transitivita: number | null                     // triangoli chiusi sulle triadi (Wasserman e Faust 1994); null se troppo costosa
  conInferenze: number                            // nodi con almeno una menzione inferita
  primi: Record<string, VoceEvidenza[]>          // i primi 3 per misura
  ponti: AnalisiPonti                             // ponti tra gruppi e porte verso il centro, senza i nodi centrali (REQ-ANA-36)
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
export function evidenze(rete: GraphData, quanti = 3, ponti: AnalisiPonti = analisiPonti(rete)): Evidenze {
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

// ------------------------------------------------------------------ spiegazioni in parole (REQ-ANA-14, REQ-CMP-02, REQ-CMP-10)
// Frasi fisse con i valori della rete inseriti: le soglie scelgono la formulazione, non c'è testo generato.
// Ogni termine tecnico porta con sé il valore e la definizione, che l'interfaccia mostra al passaggio o al tocco.
// Le soglie sono indicative (Wasserman e Faust 1994; Freeman 1978; Newman 2006 per la modularità): non sono test
// statistici. Per dire se una struttura è più marcata del caso servono le verifiche sul modello nullo delle reti salvate.

/** Un termine con il suo valore e una definizione breve, mostrati insieme. */
export interface Termine { t: string; valore: string; spiega: string }
export type Pezzo = string | Termine
export interface Spiegazione { tema: string; pezzi: Pezzo[] }
export interface Contesto { unita?: string; modularita?: number; persone?: boolean }

const n0 = (v: number) => v.toLocaleString('it-IT', { maximumFractionDigits: 0 })
const n1 = (v: number) => v.toLocaleString('it-IT', { maximumFractionDigits: 1 })
const n2 = (v: number) => v.toLocaleString('it-IT', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const pc = (v: number) => `${n0(100 * v)}%`
const DOVE: Record<string, string> = { sentence: 'nella stessa frase', paragraph: 'nello stesso paragrafo', document: 'nello stesso documento' }

/** Definizioni brevi delle misure, usate anche come suggerimenti nelle tabelle. */
export const DEFINIZIONI: Record<string, string> = {
  densita: 'quota dei legami possibili che ci sono davvero: 1 vuol dire tutti legati a tutti, 0 nessun legame',
  gradoMedio: 'con quanti altri nodi è legato, in media, ciascun nodo',
  centralizzazione: 'quanto i legami si concentrano su pochi nodi (Freeman 1978): 1 è una stella attorno a un solo nodo, 0 tutti con lo stesso numero di legami',
  transitivita: 'quota delle terne collegate che si chiudono in triangolo: se A è legato a B e a C, quanto spesso anche B e C sono legati',
  componenti: 'gruppi di nodi collegati tra loro, anche indirettamente, ma senza alcun legame con il resto',
  inferite: 'nodi con almeno una menzione che non è nel testo ma è dedotta, dalla fonte o dal portale',
  grado: 'numero di nodi diversi con cui il nodo è legato',
  forza: 'somma dei pesi dei legami: conta anche quante volte i nodi compaiono insieme',
  betweenness: 'quota dei percorsi più brevi tra due altri nodi che passano da questo: misura l\'intermediazione',
  ponte: 'coppie di nodi di gruppi diversi, non legati tra loro, che il nodo mette in contatto: ognuna vale 1 se c\'è solo lui, meno se ci sono altri tramiti (Gould e Fernandez 1989)',
  porta: 'nodi a due passi dal centro che ci arrivano passando da qui: ognuno vale 1 se è l\'unico tramite, meno se ce ne sono altri',
  centrali: 'nodi con molti più legami degli altri, nel loro gruppo o nell\'intera rete (z del grado almeno 2,5: Guimerà e Amaral 2005)',
  closeness: 'quanto il nodo è vicino, in media, a tutti gli altri della sua componente',
  eigenvector: 'centralità di chi è legato a nodi a loro volta centrali: una misura di prestigio (Bonacich 1987)',
  modularita: 'quanto la rete si divide in comunità con molti legami dentro e pochi fuori (Newman 2006): sopra 0,3 la divisione è netta',
  comunita: 'gruppi di nodi più legati tra loro che con il resto, trovati con il metodo di Louvain',
}

function coesione(e: Evidenze, c: Contesto): Spiegazione {
  const dens: Termine = { t: '', valore: `densità ${n2(e.densita)}`, spiega: DEFINIZIONI.densita }
  const fitta = e.densita >= 0.3
  dens.t = fitta ? 'molto densa' : e.densita >= 0.1 ? 'abbastanza densa' : e.densita >= 0.03 ? 'rada' : 'molto rada'
  const gm: Termine = { t: `${n1(e.gradoMedio)} altri`, valore: `grado medio ${n1(e.gradoMedio)}`, spiega: DEFINIZIONI.gradoMedio }
  const pezzi: Pezzo[] = [`Con ${n0(e.nodi)} nodi e ${n0(e.archi)} legami la rete è `, dens, `: ogni nodo è legato in media a `, gm, '. ']
  const comp: Termine = { t: '', valore: `${e.componenti} componenti`, spiega: DEFINIZIONI.componenti }
  if (e.componenti === 1) {
    comp.t = 'tutta collegata'
    pezzi.push('È ', comp, ': da ogni nodo si arriva a ogni altro. ')
  } else {
    comp.t = `${e.componenti} parti separate`
    pezzi.push('È divisa in ', comp, `; la maggiore raccoglie il ${pc(e.quotaPrincipale)} dei nodi. `)
  }
  const dove = DOVE[c.unita ?? ''] ?? 'nella stessa unità'
  if (fitta) pezzi.push(`Vuol dire che molti compaiono ${dove} con molti altri: un ambiente ristretto, in cui quasi tutti si incontrano.`)
  else if (e.componenti > 1 && e.quotaPrincipale < 0.5) pezzi.push(`Vuol dire che le fonti descrivono cerchie che non compaiono mai ${dove}: conviene guardarle una per una, o cercare chi potrebbe collegarle.`)
  else if (e.componenti > 1) pezzi.push(`Le parti staccate sono figure che le fonti non mettono mai ${dove} con il gruppo principale.`)
  else pezzi.push(`Ognuno compare ${dove} con pochi altri: chi collega gruppi diversi conta molto.`)
  return { tema: 'Coesione', pezzi }
}

function centro(e: Evidenze): Spiegazione {
  const cz: Termine = { t: '', valore: `centralizzazione ${n2(e.centralizzazione)}`, spiega: DEFINIZIONI.centralizzazione }
  cz.t = e.centralizzazione >= 0.5 ? 'accentrata' : e.centralizzazione >= 0.2 ? 'raccolta attorno ad alcuni centri' : 'diffusa, senza un centro netto'
  const pezzi: Pezzo[] = ['La rete è ', cz, '. ']
  const g = e.primi.grado[0], f = e.primi.forza[0], ei = e.primi.eigenvector[0]
  if (g) {
    pezzi.push(`Il nodo con più legami è ${g.label}: `,
      { t: `${n0(g.valore)} legami`, valore: `grado ${n0(g.valore)}`, spiega: DEFINIZIONI.grado },
      e.nodi > 1 ? `, il ${pc(g.valore / (e.nodi - 1))} degli altri nodi. ` : '. ')
  }
  if (f && f.id !== g?.id) {
    pezzi.push(`Per intensità dei legami, cioè per quante volte compare insieme agli altri, emerge invece ${f.label} (`,
      { t: 'forza', valore: `forza ${n1(f.valore)}`, spiega: DEFINIZIONI.forza }, '). ')
  }
  if (ei && ei.id !== g?.id) {
    pezzi.push(`${ei.label} ha meno legami ma con figure a loro volta centrali: è il più `,
      { t: 'prestigioso', valore: `eigenvector ${n2(ei.valore)}`, spiega: DEFINIZIONI.eigenvector }, ' della rete. ')
  } else if (ei) {
    pezzi.push('Lo stesso nodo è anche il più ', { t: 'prestigioso', valore: `eigenvector ${n2(ei.valore)}`, spiega: DEFINIZIONI.eigenvector },
      ', legato a figure a loro volta centrali. ')
  }
  if (e.centralizzazione >= 0.5) pezzi.push('Nelle fonti, quasi tutto passa da qui: è il segno di un potere personale o di un punto di vista della fonte che ruota attorno a una figura.')
  else if (e.centralizzazione < 0.2) pezzi.push('Nessuno domina: il potere, se c\'è, va cercato nelle posizioni di collegamento più che nel numero di legami.')
  return { tema: 'Chi sta al centro', pezzi }
}

function ponti(e: Evidenze): Spiegazione {
  const b = e.primi.betweenness[0]
  if (!b) return { tema: 'Chi fa da ponte', pezzi: ['Nessun nodo fa da intermediario: ogni gruppo è chiuso in sé, o tutti sono legati direttamente.'] }
  const pezzi: Pezzo[] = [`L'intermediario principale è ${b.label}: da lì passa il `,
    { t: `${pc(b.valore)} dei percorsi più brevi`, valore: `betweenness ${n2(b.valore)}`, spiega: DEFINIZIONI.betweenness }, ' tra gli altri nodi. ']
  const g = e.primi.grado[0]
  if (g && g.id === b.id) pezzi.push('È lo stesso nodo con più legami: centro e intermediazione coincidono, chi vuole raggiungere altri passa da lì. ')
  const p = e.ponti.ponti[0], porta = e.ponti.porte[0]
  if (p) {
    const vicino = centriVicini(e.ponti, p)
    pezzi.push('Tolti i ', { t: 'nodi centrali', valore: elenca(e.ponti.centri.map(x => x.label), 4), spiega: DEFINIZIONI.centrali },
      `, il primo ponte tra gruppi è ${p.label}: con ${n0(p.grado)} legami `,
      { t: `mette in contatto ${n0(p.gruppi)} gruppi`, valore: e.ponti.metodo === 'coppie' ? `ponte ${n1(p.valore)}` : `betweenness per legame ${n2(p.valore)}`,
        spiega: e.ponti.metodo === 'coppie' ? DEFINIZIONI.ponte : 'molta intermediazione per pochi legami (Everett e Valente 2016)' },
      vicino.length ? ` e sta a un passo da ${elenca(vicino)}. ` : '. ')
  }
  if (porta) {
    pezzi.push(porta.id === p?.id ? 'È anche la prima ' : `${porta.label} è la prima `,
      { t: 'porta verso il centro', valore: `porta ${n1(porta.porta)}`, spiega: DEFINIZIONI.porta },
      porta.soli ? `: ${porta.soli === 1 ? 'un nodo ci arriva' : `${n0(porta.soli)} nodi ci arrivano`}, in due passi, solo da lì. ` : '. ')
  }
  if (p || porta) pezzi.push('Una posizione così può dare influenza o esporre a pressioni dalle due parti: lo dicono le fonti, non la rete.')
  return { tema: 'Chi fa da ponte', pezzi }
}

function gruppi(e: Evidenze, c: Contesto): Spiegazione {
  const pezzi: Pezzo[] = []
  const com: Termine = { t: `${e.comunita.numero} comunità`, valore: `${e.comunita.numero} comunità`, spiega: DEFINIZIONI.comunita }
  const g = e.comunita.grandi[0]
  if (e.comunita.numero === 1) pezzi.push('Tutti i nodi stanno in una sola ', { ...com, t: 'comunità' })
  else pezzi.push('Si distinguono ', com)
  if (c.modularita !== undefined && e.comunita.numero > 1) {
    const m = c.modularita
    pezzi.push(', ', { t: m >= 0.4 ? 'ben separate' : m >= 0.3 ? 'riconoscibili' : 'poco separate', valore: `modularità ${n2(m)}`, spiega: DEFINIZIONI.modularita })
  }
  pezzi.push(g && e.comunita.numero > 1 ? `; la maggiore, con ${n0(g.nodi)} nodi, ruota attorno a ${g.guida.label}. ` : '. ')
  if (e.transitivita !== null) {
    const tr: Termine = { t: '', valore: `transitività ${n2(e.transitivita)}`, spiega: DEFINIZIONI.transitivita }
    tr.t = e.transitivita >= 0.5 ? 'molti triangoli chiusi' : e.transitivita >= 0.2 ? 'una parte dei triangoli chiusi' : 'pochi triangoli chiusi'
    pezzi.push('Ci sono ', tr, e.transitivita >= 0.5
      ? ': gli amici degli amici si conoscono. Con la co-presenza è in parte atteso, perché chi compare nella stessa unità è legato a tutti gli altri. '
      : ': i legami non formano cerchie chiuse, ma catene che si possono seguire. ')
  }
  if (e.nodi && e.conInferenze / e.nodi >= 0.5) {
    pezzi.push('Attenzione: ', { t: `il ${pc(e.conInferenze / e.nodi)} dei nodi`, valore: `${n0(e.conInferenze)} nodi con menzioni inferite`, spiega: DEFINIZIONI.inferite },
      ' ha menzioni inferite, quindi la rete dipende dalle identificazioni fatte dalla fonte o dal portale.')
  }
  return { tema: 'Gruppi e cerchie', pezzi }
}

/** Le spiegazioni della rete mostrata: coesione, centro, ponti, gruppi. Sempre le stesse frasi, con i valori dentro. */
export function spiegazioni(e: Evidenze, c: Contesto = {}): Spiegazione[] {
  if (e.nodi < 2) return [{ tema: 'Coesione', pezzi: ['Con un solo nodo non c\'è una rete da descrivere.'] }]
  return [coesione(e, c), centro(e), ponti(e), gruppi(e, c)]
}

/** La stessa spiegazione come testo semplice (esportazione, lettori di schermo, test). */
export const comeTesto = (s: Spiegazione) => s.pezzi.map(p => typeof p === 'string' ? p : p.t).join('').trim()
