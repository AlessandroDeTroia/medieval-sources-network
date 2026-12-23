// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Logica del banco di lavoro di Esplora, senza disegno: domande della modalità base e loro letture in parole,
// connessione comune, esperimento «senza…», legami persona–luogo per collegare grafo e mappa, matrice delle
// adiacenze, cronologia dei passi. Tutto si calcola nel browser sulla rete già arrivata dal server.
//
// Fondamenti (docs/esplora-interfaccia.md, docs/persone-e-luoghi.md):
// - ogni domanda è un compito sui grafi della tassonomia di Lee et al. (2006);
// - le letture stanno ai livelli 2 e 3 di Lundgard e Satyanarayan (2022): numeri della rete e schemi che ne
//   seguono, niente interpretazione storica automatica;
// - la cronologia registra passi di significato, non clic (Heer e Shneiderman 2012).
import type { ArcoStrati, DateVita, Exploration, GraphData, IntervalloAnni, LegameLuogo } from './api'
import { analisiPonti, centriVicini, descriviPonte, elenca, PONTI_IN_VISTA, type AnalisiPonti } from './ponti'
import { componenti, type Arco, type Nodo } from './rete'

// ------------------------------------------------------------------ domande, viste, modalità
export type Domanda = 'centro' | 'ponte' | 'gruppi' | 'legami' | 'tempo' | 'dove'
export type Modo = 'base' | 'avanzata'
export type Mostra = 'grafo' | 'insieme' | 'mappa' | 'matrice' | 'analisi'
export type OrdineMatrice = 'gruppo' | 'grado' | 'nome'

/** Le domande della lettura guidata. «breve» è il nome nel selettore, «etichetta» la domanda intera (titolo della
 *  lettura e suggerimento), «guida» dice come leggere il disegno che la domanda sceglie (dimensione, colore, archi). */
export interface VoceDomanda { id: Domanda; etichetta: string; breve: string; compito: string; guida: string }
export const DOMANDE: VoceDomanda[] = [
  { id: 'centro', etichetta: 'Chi sta al centro', breve: 'Centro', compito: 'trovare il massimo del grado',
    guida: 'Nodi più grandi: più legami. In rosso i primi tre.' },
  { id: 'ponte', etichetta: 'Chi fa da ponte', breve: 'Ponti', compito: 'connettività: intermediazione',
    guida: 'In rosso i ponti: chi, senza essere al centro, unisce gruppi diversi. Più grandi: più coppie in contatto. Tinte chiare: i gruppi. Scuri: i nodi centrali.' },
  { id: 'gruppi', etichetta: 'Quali gruppi', breve: 'Gruppi', compito: 'connettività: gruppi',
    guida: 'Un colore per gruppo: chi è citato più spesso insieme.' },
  { id: 'legami', etichetta: 'Che relazioni dichiarano le fonti', breve: 'Relazioni', compito: 'attributi dei legami: tipo di relazione',
    guida: 'Archi colorati: relazioni dichiarate, un colore per livello. Archi grigi: citati insieme.' },
  { id: 'tempo', etichetta: 'Che cosa cambia nel tempo', breve: 'Tempo', compito: 'seguire il cambiamento',
    guida: 'Nodi più grandi: legami più frequenti. Scegli gli anni sulla linea del tempo.' },
  { id: 'dove', etichetta: 'Dove', breve: 'Luoghi', compito: 'attributi: luogo',
    guida: 'Tocca una persona: sulla mappa si accendono i suoi luoghi; tocca un luogo: si accendono le sue persone.' },
]
export const DOMANDA_PREDEFINITA: Domanda = 'centro'
/** Esplora si apre con rete e mappa affiancate, per ogni domanda e in entrambe le modalità (REQ-UI-56). */
export const MOSTRA_PREDEFINITA: Mostra = 'insieme'
export const VISTE: { id: Mostra; etichetta: string }[] = [
  { id: 'grafo', etichetta: 'Grafo' }, { id: 'insieme', etichetta: 'Grafo e mappa' },
  { id: 'mappa', etichetta: 'Mappa' }, { id: 'matrice', etichetta: 'Matrice' }, { id: 'analisi', etichetta: 'Analisi' },
]

/** Nella base la matrice compare solo con «Quali gruppi» (Okoe et al. 2019; Ren et al. 2019). */
export const matriceAmmessa = (modo: Modo, domanda: Domanda) => modo === 'avanzata' || domanda === 'gruppi'
/** «Analisi» (In evidenza, misure per nodo, verifiche) è della sola modalità avanzata. */
export const analisiAmmessa = (modo: Modo) => modo === 'avanzata'
/** La vista che si mostra davvero: la matrice o l'analisi non ammesse ricadono sulla vista predefinita. */
export const vistaEffettiva = (mostra: Mostra, modo: Modo, domanda: Domanda): Mostra =>
  (mostra === 'matrice' && !matriceAmmessa(modo, domanda)) || (mostra === 'analisi' && !analisiAmmessa(modo)) ? MOSTRA_PREDEFINITA : mostra
/** La misura che dà la dimensione dei nodi nella base: la decide la domanda. */
export function misuraDellaDomanda(domanda: Domanda): string {
  return domanda === 'ponte' ? 'ponte' : domanda === 'tempo' ? 'forza' : 'grado'
}

/** Che cosa si aggiunge o si toglie passando da una modalità all'altra (REQ-UI-16). */
export const NOTE_MODO: Record<Modo, string> = {
  base: 'Modalità base: tolte la scelta della misura e del colore, il peso minimo dei legami, l\'ambito per portale, tipo e raccolta, '
    + '«Che cosa collegare», l\'unità del legame, la scheda Misure, la matrice fuori da «Quali gruppi» e la vista «Analisi». '
    + 'Ciò che stavi guardando resta.',
  avanzata: 'Modalità avanzata: in più la scelta della misura e del colore, il peso minimo dei legami, l\'ambito per portale, '
    + 'tipo e raccolta, «Che cosa collegare», l\'unità del legame, la scheda Misure, la matrice sempre disponibile, la vista '
    + '«Analisi» (in evidenza, misure per nodo). Ciò che stavi guardando resta.',
}

// ------------------------------------------------------------------ indirizzo: parametri dell'interfaccia
/** Stato dell'interfaccia che sta nell'indirizzo accanto ai parametri della rete (REQ-ANA-11). */
/** ``tipiLuogo``: i tipi di legame persona–luogo accesi sulla mappa; null = tutti quelli presenti (REQ-UI-15).
 *  ``reteLuoghi``: la rete tra luoghi sulla mappa (REQ-ANA-04); null = spenta, 'auto' = soglia automatica, un numero = quante
 *  persone in comune servono almeno. */
export interface StatoVista { modo: Modo; domanda: Domanda; mostra: Mostra; tipiLuogo: string[] | null; reteLuoghi: 'auto' | number | null }
export const VISTA_PREDEFINITA: StatoVista = { modo: 'base', domanda: DOMANDA_PREDEFINITA, mostra: MOSTRA_PREDEFINITA, tipiLuogo: null, reteLuoghi: null }

export function vistaDaIndirizzo(raw: Record<string, unknown>): StatoVista {
  const s = (k: string) => (Array.isArray(raw[k]) ? raw[k][0] : raw[k]) as string | undefined
  const modo = s('modo') === 'avanzata' ? 'avanzata' : 'base'
  const domanda = (DOMANDE.find(d => d.id === s('domanda'))?.id ?? DOMANDA_PREDEFINITA)
  const mostra = VISTE.find(v => v.id === s('mostra'))?.id ?? MOSTRA_PREDEFINITA
  const t = s('tipiluogo')
  const tipiLuogo = t === undefined ? null : t.split(',').map(x => x.trim()).filter(x => /^[a-z0-9-]+$/.test(x))
  const r = s('reteluoghi')
  const reteLuoghi = r === 'auto' ? 'auto' as const : /^[1-9]\d{0,4}$/.test(r ?? '') ? Number(r) : null
  return { modo, domanda, mostra, tipiLuogo, reteLuoghi }
}
/** Solo i valori diversi dal predefinito, come per i parametri della rete. */
export function vistaInIndirizzo(v: StatoVista): Record<string, string> {
  const out: Record<string, string> = {}
  if (v.modo !== 'base') out.modo = v.modo
  if (v.domanda !== DOMANDA_PREDEFINITA) out.domanda = v.domanda
  if (v.mostra !== MOSTRA_PREDEFINITA) out.mostra = v.mostra
  if (v.tipiLuogo) out.tipiluogo = v.tipiLuogo.join(',')
  if (v.reteLuoghi) out.reteluoghi = String(v.reteLuoghi)
  return out
}

// ------------------------------------------------------------------ adiacenze
export interface Adiacenze { vicini: Map<number, Map<number, number>>; etichetta: Map<number, string>; tipo: Map<number, string> }
export function adiacenze(rete: GraphData): Adiacenze {
  const vicini = new Map<number, Map<number, number>>(rete.nodes.map(([id]) => [id, new Map()]))
  for (const [a, b, w] of rete.edges) {
    if (!vicini.has(a) || !vicini.has(b) || a === b) continue
    vicini.get(a)!.set(b, w)
    vicini.get(b)!.set(a, w)
  }
  return {
    vicini, etichetta: new Map(rete.nodes.map(([id, l]) => [id, l])), tipo: new Map(rete.nodes.map(([id, , , t]) => [id, t])),
  }
}
export const grado = (adj: Adiacenze, id: number) => adj.vicini.get(id)?.size ?? 0

/** Nome breve per le etichette strette: «Manfredi di Svevia» → «Manfredi». */
export const breve = (l: string) => l.split(/,| di | d’| d'| de /)[0].trim() || l

// ------------------------------------------------------------------ connessione comune (REQ-ANA-25)
/** Chi compare con tutte le persone scelte (Lee et al. 2006): distinto dall'unione delle reti ego. */
export function connessioneComune(rete: GraphData, scelte: number[]): number[] {
  if (scelte.length < 2) return []
  const adj = adiacenze(rete)
  if (scelte.some(p => !adj.vicini.has(p))) return []
  return rete.nodes.map(([id]) => id)
    .filter(id => !scelte.includes(id) && scelte.every(p => adj.vicini.get(p)!.has(id)))
    .sort((a, b) => grado(adj, b) - grado(adj, a))
}

// ------------------------------------------------------------------ «che cosa succede senza…»
/** La rete senza un nodo: esperimento sulla vista, i dati non cambiano. */
export function senzaNodo<T extends GraphData>(rete: T, id: number | null): T {
  if (id === null || !rete.nodes.some(n => n[0] === id)) return rete
  return { ...rete, nodes: rete.nodes.filter(n => n[0] !== id), edges: rete.edges.filter(([a, b]) => a !== id && b !== id) }
}
export interface EffettoSenza { prima: { parti: number; maggiore: number }; dopo: { parti: number; maggiore: number }; isolati: number }
/** Quante parti separate e quanto è grande la maggiore, prima e dopo aver tolto il nodo (punti di articolazione). */
export function effettoSenza(rete: GraphData, id: number): EffettoSenza {
  const conLegami = (n: Nodo[], a: Arco[]) => { const usati = new Set(a.flatMap(([x, y]) => [x, y])); return n.filter(([k]) => usati.has(k)) }
  const prima = componenti(conLegami(rete.nodes, rete.edges), rete.edges)
  const r = senzaNodo(rete, id)
  const conL = conLegami(r.nodes, r.edges)
  const dopo = componenti(conL, r.edges)
  // chi aveva legami e li perde tutti togliendo il nodo
  const primaConLegami = new Set(rete.edges.flatMap(([a, b]) => [a, b]))
  const isolati = r.nodes.filter(([k]) => primaConLegami.has(k) && !conL.some(n => n[0] === k)).length
  return {
    prima: { parti: prima.length, maggiore: prima[0]?.size ?? 0 },
    dopo: { parti: dopo.length, maggiore: dopo[0]?.size ?? 0 }, isolati,
  }
}

// ------------------------------------------------------------------ persone e luoghi (REQ-ANA-22)
/** Legami persona–luogo della rete a due tipi di nodi: [persona, luogo, peso]. */
export type LegamePL = [number, number, number]
export function legamiPersonaLuogo(rete: GraphData | null | undefined): LegamePL[] {
  if (!rete) return []
  const tipo = new Map(rete.nodes.map(([id, , , t]) => [id, t]))
  const out: LegamePL[] = []
  for (const [a, b, w] of rete.edges) {
    if (tipo.get(a) === 'person' && tipo.get(b) === 'place') out.push([a, b, w])
    else if (tipo.get(a) === 'place' && tipo.get(b) === 'person') out.push([b, a, w])
  }
  return out
}
/** I luoghi di una o più persone, con il peso sommato, dal più forte. */
export function luoghiDi(legami: LegamePL[], persone: number[]): Map<number, number> {
  const out = new Map<number, number>()
  for (const [p, l, w] of legami) if (persone.includes(p)) out.set(l, (out.get(l) ?? 0) + w)
  return new Map([...out.entries()].sort((a, b) => b[1] - a[1]))
}
/** Le persone di un luogo, con il peso, dalla più forte. */
export function personeDi(legami: LegamePL[], luogo: number): Map<number, number> {
  const out = new Map<number, number>()
  for (const [p, l, w] of legami) if (l === luogo) out.set(p, (out.get(p) ?? 0) + w)
  return new Map([...out.entries()].sort((a, b) => b[1] - a[1]))
}

// ------------------------------------------------------------------ tipi di legame persona–luogo (REQ-ARR-23, REQ-UI-15)
/** «Citati insieme»: la co-presenza nel testo, letta dalla rete a due tipi di nodi. */
export const COPRESENZA_LUOGO = 'copresenza'
/** Dal legame che dice di più a quello che dice di meno: dà il colore a un luogo legato in più modi. */
export const ORDINE_TIPI_LUOGO = ['presenza', 'ufficio-in', 'signore-di', 'origine-da']
/** Per un luogo (o una persona): attestazioni per tipo di legame. */
export type PerTipo = Map<string, number>
const somma = (t: PerTipo) => [...t.values()].reduce((a, b) => a + b, 0)
const tipizzato = (t: PerTipo) => [...t.keys()].some(k => k !== COPRESENZA_LUOGO)
function ordina<K>(m: Map<K, PerTipo>): Map<K, PerTipo> {
  // prima i legami che dicono qualcosa di più della co-presenza, poi i più attestati
  return new Map([...m.entries()].sort((a, b) => Number(tipizzato(b[1])) - Number(tipizzato(a[1])) || somma(b[1]) - somma(a[1])))
}
function aggiungi<K>(m: Map<K, PerTipo>, k: K, tipo: string, n: number) {
  const t = m.get(k) ?? new Map<string, number>()
  t.set(tipo, (t.get(tipo) ?? 0) + n)
  m.set(k, t)
}
/** I luoghi delle persone date (null: di tutte), per tipo di legame, con i soli tipi accesi. */
export function luoghiPerTipo(pl: LegamePL[], tipizzati: LegameLuogo[], persone: number[] | null, accesi: Set<string>): Map<number, PerTipo> {
  const chi = persone && new Set(persone)
  const out = new Map<number, PerTipo>()
  if (accesi.has(COPRESENZA_LUOGO)) for (const [p, l, w] of pl) if (!chi || chi.has(p)) aggiungi(out, l, COPRESENZA_LUOGO, w)
  for (const [p, l, tipo, n] of tipizzati) if ((!chi || chi.has(p)) && accesi.has(tipo)) aggiungi(out, l, tipo, n)
  return ordina(out)
}
/** Le persone di un luogo, per tipo di legame, con i soli tipi accesi. */
export function personePerTipo(pl: LegamePL[], tipizzati: LegameLuogo[], luogo: number, accesi: Set<string>): Map<number, PerTipo> {
  const out = new Map<number, PerTipo>()
  if (accesi.has(COPRESENZA_LUOGO)) for (const [p, l, w] of pl) if (l === luogo) aggiungi(out, p, COPRESENZA_LUOGO, w)
  for (const [p, l, tipo, n] of tipizzati) if (l === luogo && accesi.has(tipo)) aggiungi(out, p, tipo, n)
  return ordina(out)
}
export interface LuogoMappa { id: number; label: string; lat: number; lon: number; weight?: number }
/** I luoghi da disegnare sulla mappa con i filtri attivi (REQ-ANA-33).
 *  - `citati`: i luoghi citati nell'ambito e nel periodo, con le menzioni; con una rete ego, quelli citati con le persone scelte;
 *  - `coordinate`: tutti i luoghi con coordinate che si conoscono, per quelli legati solo da un ufficio, un'origine…;
 *  - `pl` e `tipizzati`: i legami persona–luogo già ristretti alle persone della rete in vista;
 *  - `persone`: chi porta i luoghi sulla mappa; null senza rete ego né filtri del disegno (vale tutto l'ambito).
 *  Con «citati insieme» acceso e nessuna restrizione restano tutti i luoghi citati. Altrimenti un luogo c'è solo se un
 *  legame acceso lo porta, e il cerchio conta quei legami. */
export function luoghiInVista(citati: LuogoMappa[], coordinate: LuogoMappa[], pl: LegamePL[], tipizzati: LegameLuogo[],
                              accesi: Set<string>, persone: Set<number> | null, citatiValgono: boolean): LuogoMappa[] {
  const copresenza = accesi.has(COPRESENZA_LUOGO)
  const out = new Map<number, LuogoMappa>()
  if (copresenza && citatiValgono) for (const l of citati) out.set(l.id, l)
  const noti = new Map([...coordinate, ...citati].map(l => [l.id, l]))
  const somma = new Map<number, number>()
  const conta = (p: number, l: number, n: number) => { if ((!persone || persone.has(p)) && !out.has(l)) somma.set(l, (somma.get(l) ?? 0) + n) }
  if (copresenza) for (const [p, l, w] of pl) conta(p, l, w)
  for (const [p, l, tipo, n] of tipizzati) if (accesi.has(tipo)) conta(p, l, n)
  for (const [id, n] of somma) {
    const l = noti.get(id)
    if (l) out.set(id, { id, label: l.label, lat: l.lat, lon: l.lon, weight: Math.round(n * 1000) / 1000 })
  }
  return [...out.values()]
}
/** Il tipo che dà il colore: il primo nell'ordine di forza, poi gli altri tipi dichiarati, infine la co-presenza. */
export function tipoPrincipale(t: PerTipo): string {
  return ORDINE_TIPI_LUOGO.find(k => t.has(k)) ?? [...t.keys()].find(k => k !== COPRESENZA_LUOGO) ?? COPRESENZA_LUOGO
}
/** «ha un ufficio in (2) · citati insieme in 3 frasi»: i tipi del legame, dal più forte. */
export function descriviTipi(t: PerTipo, etichette: Record<string, string>, copresenza: (n: number) => string): string {
  const chiavi = [...t.keys()].sort((a, b) => {
    const i = (k: string) => k === COPRESENZA_LUOGO ? 99 : (ORDINE_TIPI_LUOGO.indexOf(k) + 1 || 50)
    return i(a) - i(b)
  })
  return chiavi.map(k => k === COPRESENZA_LUOGO ? copresenza(t.get(k)!) : `${etichette[k] ?? k}${t.get(k)! > 1 ? ` (${t.get(k)})` : ''}`).join(' · ')
}

// ------------------------------------------------------------------ date di vita (REQ-ANA-35)
const anni = ([da, a]: IntervalloAnni) => da === null ? `non oltre il ${a}` : a === null ? `non prima del ${da}` : da === a ? String(da) : `tra il ${da} e il ${a}`
/** «1194–1250», «nascita 1230, morte non nota»: le date come sono state lette, senza gli estremi calcolati. */
export function descriviVita(d: DateVita): string {
  const { nascita: n, morte: m, floruit: f } = d
  if (n && m) return n[0] === n[1] && m[0] === m[1] ? `${n[0]}–${m[0]}` : `nascita ${anni(n)}, morte ${anni(m)}`
  if (n) return `nascita ${anni(n)}, morte non nota`
  if (m) return `nascita non nota, morte ${anni(m)}`
  return f ? `attività ${anni(f)}` : ''
}

/** L'anno della morte se cade di sicuro nel periodo: per intero, quando la data è un intervallo (REQ-ANA-35). */
export function morteNelPeriodo(d: DateVita, dal: number | null, al: number | null): string {
  if (!d.morte || (dal === null && al === null)) return ''
  const [da, a] = d.morte
  if (da === null || a === null) return ''                 // «dopo il 1267»: non si sa se cade nel periodo
  return (dal === null || da >= dal) && (al === null || a <= al) ? (da === a ? `${da}` : `${da}/${a}`) : ''
}

// ------------------------------------------------------------------ matrice delle adiacenze
export interface Matrice { righe: { id: number; label: string }[]; celle: number[][]; mostrate: number; totale: number; ordine: OrdineMatrice }
/** Le persone più collegate, ordinate per gruppo, grado o nome; dice sempre quante su quante (Ren et al. 2019). */
export function matrice(rete: GraphData, ordine: OrdineMatrice, quante = 30): Matrice {
  const adj = adiacenze(rete)
  const conLegami = rete.nodes.filter(([id]) => grado(adj, id) > 0)
  const comunita = (id: number) => rete.measures[String(id)]?.comunita ?? 0
  const scelte = [...conLegami].sort((a, b) => grado(adj, b[0]) - grado(adj, a[0]) || a[1].localeCompare(b[1], 'it')).slice(0, quante)
  const confronta: Record<OrdineMatrice, (a: Nodo, b: Nodo) => number> = {
    gruppo: (a, b) => comunita(a[0]) - comunita(b[0]) || grado(adj, b[0]) - grado(adj, a[0]),
    grado: (a, b) => grado(adj, b[0]) - grado(adj, a[0]) || a[1].localeCompare(b[1], 'it'),
    nome: (a, b) => a[1].localeCompare(b[1], 'it'),
  }
  scelte.sort(confronta[ordine])
  return {
    righe: scelte.map(([id, label]) => ({ id, label })),
    celle: scelte.map(([a]) => scelte.map(([b]) => (a === b ? 0 : adj.vicini.get(a)?.get(b) ?? 0))),
    mostrate: scelte.length, totale: conLegami.length, ordine,
  }
}

// ------------------------------------------------------------------ letture in parole (REQ-CMP-10)
export interface VocePrimi { id: number; label: string; valore: string; luogo?: boolean }
export interface Lettura { titolo: string; frasi: string[]; titoloPrimi: string; primi: VocePrimi[] }
/** Le relazioni dichiarate sulla rete, dai livelli accesi (REQ-ANA-15): archi con relazioni, nomi dei livelli, livelli
 *  accesi, co-presenza accesa o no, coppie legate nell'ambito per livello acceso (anche tra nodi non disegnati). */
export interface RelazioniAmbito {
  archi: ArcoStrati[]; livelli: Record<string, string>; accesi: string[]; copresenza: boolean; coppie: Record<string, number>
}
/** I livelli delle relazioni di un arco (senza la co-presenza). */
export function livelliDi(arco: ArcoStrati): string[] {
  return Object.keys(arco.strati).filter(k => k !== 'copresenza')
}
/** Gli archi con relazioni tra nodi disegnati: gli altri legano persone o luoghi che la rete non mostra. */
export function relazioniNellaRete(rete: GraphData, archi: ArcoStrati[]): ArcoStrati[] {
  const ids = new Set(rete.nodes.map(n => n[0]))
  return archi.filter(l => l.a !== l.b && ids.has(l.a) && ids.has(l.b) && livelliDi(l).length > 0)
}
export interface ContestoLettura {
  /** 'sentence' | 'paragraph' | 'document' */
  unita: string
  /** come chiamare i nodi: persone, o nodi quando ci sono anche luoghi e gruppi */
  persone: boolean
  esplorazione?: Exploration | null
  dal?: number | null
  al?: number | null
  scelte?: number[]
  /** per «Che relazioni dichiarano le fonti»: le relazioni dei livelli accesi; «spenti» senza livelli accesi,
   *  «assenti» nella versione dimostrativa, «carico» mentre la rete con i livelli si calcola */
  relazioni?: RelazioniAmbito | 'carico' | 'spenti' | 'assenti' | null
  /** i ponti già calcolati sulla stessa rete; senza, si calcolano qui */
  ponti?: AnalisiPonti | null
  /** di che cosa sono fatti i legami disegnati: il testo (predefinito), testo e relazioni, solo relazioni */
  legami?: 'testo' | 'entrambi' | 'relazioni'
}
const STESSA: Record<string, string> = { sentence: 'nella stessa frase', paragraph: 'nello stesso paragrafo', document: 'nello stesso documento' }
const pct = (x: number) => `${Math.round(x * 100)}%`
const n0 = (v: number) => v.toLocaleString('it-IT', { maximumFractionDigits: 0 })
const uno = (k: number, s: string, p: string) => `${n0(k)} ${k === 1 ? s : p}`

/** La lettura della domanda scelta: frasi fisse con i numeri della rete disegnata; le soglie sono indicative. */
export function lettura(domanda: Domanda, rete: GraphData, c: ContestoLettura): Lettura {
  const titolo = DOMANDE.find(d => d.id === domanda)!.etichetta
  const adj = adiacenze(rete)
  const chi = c.persone ? ['persona', 'persone'] : ['nodo', 'nodi']
  // con i livelli delle relazioni accesi un legame non è più solo la citazione insieme (REQ-ANA-15)
  const testo = STESSA[c.unita] ?? STESSA.sentence
  const stessa = c.legami === 'relazioni' ? 'in una relazione dichiarata' : c.legami === 'entrambi' ? `${testo} o in una relazione dichiarata` : testo
  const visibili = rete.nodes.filter(([id]) => grado(adj, id) > 0)
  const misura = (id: number, k: string) => rete.measures[String(id)]?.[k] ?? 0
  const perGrado = [...visibili].sort((a, b) => grado(adj, b[0]) - grado(adj, a[0]) || b[2] - a[2] || a[1].localeCompare(b[1], 'it'))
  const out: Lettura = { titolo, frasi: [], titoloPrimi: '', primi: [] }
  if (domanda === 'dove') return letturaDove(out, c)
  if (domanda === 'tempo') return letturaTempo(out, c, perGrado, adj, chi)
  if (domanda === 'legami') return letturaLegami(out, rete, c, chi)
  if (!visibili.length) { out.frasi.push('Nessun legame visibile con le scelte attuali.'); return out }

  if (domanda === 'centro') {
    const [a, b, d] = perGrado
    const ga = grado(adj, a[0]), gb = b ? grado(adj, b[0]) : 0
    out.frasi.push(`Al centro c'è ${a[1]}: compare ${stessa} con ${uno(ga, chi[0], chi[1])}, il ${pct(ga / Math.max(1, visibili.length - 1))} `
      + `di ${c.persone ? 'quelle' : 'quelli'} con almeno un legame.`)
    if (b) out.frasi.push(gb && ga >= 2.5 * gb
      ? `Nessun altro si avvicina: ha più del doppio dei legami del secondo, ${b[1]} (${n0(gb)}).`
      : `Il centro è condiviso: ${b[1]}${d ? ` e ${d[1]}` : ''} hanno un numero di legami vicino.`)
    out.titoloPrimi = `${c.persone ? 'Le persone' : 'I nodi'} con più legami`
    out.primi = perGrado.slice(0, 5).map(([id, label]) => ({ id, label, valore: uno(grado(adj, id), chi[0], chi[1]) }))
  } else if (domanda === 'ponte') {
    letturaPonti(out, c.ponti ?? analisiPonti(rete), chi)
  } else if (domanda === 'gruppi') {
    const per = new Map<number, Nodo[]>()
    for (const n of visibili) { const k = misura(n[0], 'comunita'); per.set(k, [...(per.get(k) ?? []), n]) }
    const gruppi = [...per.values()].map(m => m.sort((a, b) => grado(adj, b[0]) - grado(adj, a[0]))).sort((a, b) => b.length - a.length)
    const [g1, g2] = gruppi
    out.frasi.push(`Si distinguono ${uno(gruppi.length, 'gruppo', 'gruppi')} di ${chi[1]} citate più spesso insieme. `
      + `Il maggiore (${n0(g1.length)}) ruota attorno a ${g1[0][1]}${g2 ? `; il secondo (${n0(g2.length)}) attorno a ${g2[0][1]}` : ''}.`)
    const parti = componenti(visibili, rete.edges)
    out.frasi.push(parti.length > 1
      ? `La rete ha ${n0(parti.length)} parti non collegate tra loro: la maggiore ne raccoglie ${n0(parti[0].size)}, `
        + `le altre ${n0(parti.length - 1)} compaiono in episodi a sé.`
      : `Tutte le ${chi[1]} sono collegate tra loro, direttamente o per tramite.`)
    out.titoloPrimi = 'I gruppi maggiori (colori nel grafo)'
    out.primi = gruppi.slice(0, 5).map((g, i) => ({ id: g[0][0], label: g[0][1], valore: `gruppo ${i + 1}, ${uno(g.length, chi[0], chi[1])}` }))
  }
  return out
}

/** Chi unisce gruppi diversi e chi fa da porta verso il centro; i nodi centrali si nominano a parte (REQ-ANA-36). */
function letturaPonti(out: Lettura, a: AnalisiPonti, chi: string[]): void {
  const [p] = a.ponti, [porta] = a.porte
  const mostrati = a.ponti.slice(0, PONTI_IN_VISTA)
  if (p) {
    const vicino = centriVicini(a, p)
    out.frasi.push(`Il primo ponte tra gruppi è ${p.label}: con ${uno(p.grado, 'legame', 'legami')} mette in contatto ${n0(p.gruppi)} gruppi`
      + `${vicino.length ? ` e sta a un passo da ${elenca(vicino)}` : ''}.`
      + (p.coppie ? ` ${p.coppie === 1 ? 'Una coppia' : `${n0(p.coppie)} coppie`} di ${chi[1]} di gruppi diversi ${p.coppie === 1 ? 'si raggiunge' : 'si raggiungono'} in due passi solo da lì.` : ''))
    const accanto = mostrati.filter(x => x.centri.length).length
    if (mostrati.length > 1) out.frasi.push(`${accanto === mostrati.length ? `Tutti i ${n0(mostrati.length)} ponti elencati stanno` : `${n0(accanto)} dei ${n0(mostrati.length)} ponti elencati ${accanto === 1 ? 'sta' : 'stanno'}`} a un passo da un nodo centrale.`)
  } else {
    out.frasi.push(`Nessun ponte tra gruppi: tolti i nodi centrali, nessun altro mette in contatto ${chi[1]} di gruppi diversi.`)
  }
  if (porta) out.frasi.push(`${porta.label} ${porta.id === p?.id ? 'è anche' : 'è'} la prima porta verso il centro`
    + (porta.soli ? `: ${uno(porta.soli, chi[0], chi[1])} ${porta.soli === 1 ? 'arriva' : 'arrivano'} a un nodo centrale, in due passi, solo da lì.` : '.'))
  if (a.centri.length) out.frasi.push(`${a.centri.length === 1 ? 'Il nodo centrale' : `I ${n0(a.centri.length)} nodi centrali`} (${elenca(a.centri.map(x => x.label), 3)}) `
    + `${a.centri.length === 1 ? 'resta' : 'restano'} fuori dall'elenco: ${a.centri.length === 1 ? 'collega' : 'collegano'} molti perché ${a.centri.length === 1 ? 'ha' : 'hanno'} molti legami.`)
  if (p) out.frasi.push('I gruppi sono calcolati dai legami: con altri filtri possono cambiare, e con loro i ponti.')
  out.titoloPrimi = p ? 'Ponti tra gruppi (in rosso nel grafo)' : porta ? 'Porte verso il centro (in rosso nel grafo)' : ''
  out.primi = (p ? mostrati : a.porte.slice(0, PONTI_IN_VISTA)).map(x => ({ id: x.id, label: x.label, valore: descriviPonte(a, x) }))
}

function letturaTempo(out: Lettura, c: ContestoLettura, perGrado: Nodo[], adj: Adiacenze, chi: string[]): Lettura {
  const d = c.esplorazione?.disponibili
  if (!d?.anni || !d.linea_del_tempo.length) {
    out.frasi.push('Le fonti scelte non hanno documenti datati: la linea del tempo non si può usare. Nelle cronache il tempo '
      + 'è l\'ordine del racconto, che arriverà come asse a parte.')
  } else {
    const picco = [...d.linea_del_tempo].sort((a, b) => b.documenti - a.documenti)[0]
    out.frasi.push(`${n0(d.documenti.datati)} documenti datati tra il ${d.anni.min} e il ${d.anni.max}; l'anno con più documenti è il `
      + `${picco.anno} (${n0(picco.documenti)}). ${d.documenti.non_datati ? (d.documenti.non_datati === 1 ? '1 documento non ha data.' : `${n0(d.documenti.non_datati)} documenti non hanno data.`) : ''}`.trim())
    if (c.dal != null || c.al != null) {
      const [a] = perGrado
      out.frasi.push(a ? `Nel periodo ${c.dal ?? '…'}–${c.al ?? '…'} al centro c'è ${a[1]}, con ${uno(grado(adj, a[0]), chi[0], chi[1])}.`
        : `Nel periodo ${c.dal ?? '…'}–${c.al ?? '…'} non ci sono legami.`)
    } else {
      out.frasi.push('Tocca un anno sulla linea del tempo per vedere la rete di quell\'anno; con Maiusc allarghi il periodo.')
    }
    const pt = c.esplorazione?.persona_nel_tempo ?? []
    if (c.scelte?.length && pt.length) {
      const p = [...pt].sort((a, b) => b.menzioni - a.menzioni)[0]
      out.frasi.push(`Le menzioni ${c.scelte.length === 1 ? 'della persona scelta' : 'delle persone scelte'} vanno dal ${pt[0].anno} al `
        + `${pt[pt.length - 1].anno}, con il massimo nel ${p.anno}.`)
    }
  }
  out.titoloPrimi = 'Chi sta al centro nel periodo mostrato'
  out.primi = perGrado.slice(0, 5).map(([id, label]) => ({ id, label, valore: uno(grado(adj, id), chi[0], chi[1]) }))
  return out
}

function letturaLegami(out: Lettura, rete: GraphData, c: ContestoLettura, chi: string[]): Lettura {
  const r = c.relazioni
  if (!r || r === 'carico') { out.frasi.push('Raccolgo le relazioni dichiarate nell\'ambito…'); return out }
  if (r === 'assenti') { out.frasi.push('La versione dimostrativa non contiene le relazioni dichiarate: si leggono nel portale.'); return out }
  if (r === 'spenti') {
    out.frasi.push('Nessun livello delle relazioni è acceso: accendi parentela, uffici o signorie nella legenda sotto il grafo.')
    return out
  }
  const stessa = STESSA[c.unita] ?? STESSA.sentence
  const totale = r.accesi.reduce((s, k) => s + (r.coppie[k] ?? 0), 0)
  if (!totale) {
    out.frasi.push('Le fonti dell\'ambito non dichiarano relazioni (parentele, uffici, signorie) già riviste nei livelli accesi: la rete '
      + `mostra solo chi è citato ${stessa}.`)
    out.frasi.push('Le relazioni lette dalle formule entrano dopo la revisione, oppure includendo le menzioni inferite.')
    return out
  }
  const qui = relazioniNellaRete(rete, r.archi)
  const perLivello = new Map<string, number>()
  for (const l of qui) for (const k of livelliDi(l)) perLivello.set(k, (perLivello.get(k) ?? 0) + 1)
  const fuori = Math.max(0, totale - [...perLivello.values()].reduce((a, b) => a + b, 0))
  if (!qui.length) {
    out.frasi.push(`Nell'ambito ${totale === 1 ? 'c\'è 1 relazione dichiarata' : `ci sono ${n0(totale)} relazioni dichiarate`}, ma nessuna tra `
      + `${c.persone ? 'le persone disegnate' : 'i nodi disegnati'}: ${totale === 1 ? 'lega' : 'legano'} persone o luoghi che questa rete non mostra.`)
    return out
  }
  const ordine = Object.keys(r.livelli)
  const elenco = [...perLivello.entries()].sort((a, b) => b[1] - a[1] || ordine.indexOf(a[0]) - ordine.indexOf(b[0]))
    .map(([k, n]) => `${n0(n)} ${r.livelli[k] ?? k}`)
  const coinvolti = new Set(qui.flatMap(l => [l.a, l.b]))
  out.frasi.push(`Le fonti dichiarano ${uno(qui.length, 'relazione', 'relazioni')} tra ${uno(coinvolti.size, chi[0], chi[1])} della rete: `
    + `${elenco.join(', ')}.${fuori === 1 ? ' Un\'altra lega persone o luoghi non disegnati.'
      : fuori > 1 ? ` Altre ${n0(fuori)} legano persone o luoghi non disegnati.` : ''}`)
  if (!r.copresenza) out.frasi.push('La co-presenza è spenta: la rete e le sue misure seguono solo le relazioni dichiarate. Riaccendila per vedere '
    + `quante coppie legate sono anche citate ${stessa}.`)
  else {
    const insieme = qui.filter(l => (l.strati.copresenza ?? 0) > 0).length
    if (insieme === qui.length) out.frasi.push(`Tutte le coppie legate compaiono anche ${stessa}.`)
    else if (!insieme) out.frasi.push(`Nessuna coppia legata compare ${stessa}: la sola co-presenza non vedrebbe queste relazioni.`)
    else out.frasi.push(`${n0(insieme)} su ${n0(qui.length)} (${pct(insieme / qui.length)}) compaiono anche ${stessa}; `
      + (qui.length - insieme === 1 ? 'l\'altra è legata senza essere citata insieme: la sola co-presenza non la vedrebbe.'
        : `le altre ${n0(qui.length - insieme)} sono legate senza essere citate insieme: la sola co-presenza non le vedrebbe.`))
  }
  const conteggio = new Map<number, Map<string, number>>()
  for (const l of qui) for (const id of [l.a, l.b]) {
    const m = conteggio.get(id) ?? new Map<string, number>()
    for (const k of livelliDi(l)) m.set(k, (m.get(k) ?? 0) + 1)
    conteggio.set(id, m)
  }
  const quante = (id: number) => qui.filter(l => l.a === id || l.b === id).length
  const nome = new Map(rete.nodes.map(n => [n[0], n[1]]))
  out.titoloPrimi = `${c.persone ? 'Le persone' : 'I nodi'} con più relazioni dichiarate`
  out.primi = [...conteggio.keys()].sort((a, b) => quante(b) - quante(a) || nome.get(a)!.localeCompare(nome.get(b)!, 'it')).slice(0, 5)
    .map(id => ({ id, label: nome.get(id)!, valore: `${uno(quante(id), 'relazione', 'relazioni')}: `
      + [...conteggio.get(id)!.keys()].sort((x, y) => ordine.indexOf(x) - ordine.indexOf(y)).map(k => r.livelli[k] ?? k).join(', ') }))
  return out
}

function letturaDove(out: Lettura, c: ContestoLettura): Lettura {
  const luoghi = [...(c.esplorazione?.luoghi ?? [])].sort((a, b) => b.weight - a.weight)
  const stessa = STESSA[c.unita] ?? STESSA.sentence
  if (!luoghi.length) {
    out.frasi.push('Nessun luogo dell\'ambito ha coordinate: la mappa resta vuota finché le schede dei luoghi non sono collegate '
      + 'a un archivio come Wikidata o GeoNames.')
    return out
  }
  out.frasi.push(`I luoghi più citati sono ${luoghi.slice(0, 3).map(l => l.label).join(', ')}. Grafo e mappa si rispondono: tocca una `
    + 'persona e si accendono i suoi luoghi; tocca un luogo e si accendono le persone citate con esso.')
  const tipi = (c.esplorazione?.legami_luoghi?.tipi ?? []).filter(t => t.coppie > 0)
  if (!tipi.length) out.frasi.push(`Il legame tra persona e luogo qui è la citazione ${stessa}: non dice che la persona vi sia stata.`)
  else out.frasi.push(`Oltre alla citazione ${stessa}, che non dice che la persona vi sia stata, le fonti scelte legano persone e luoghi `
    + `con ${tipi.map(t => `${t.etichetta} (${uno(t.coppie, 'coppia', 'coppie')}${t.origine === 'esterno' ? ', dato esterno' : ''})`).join(', ')}: `
    + 'sulla mappa ogni tipo ha il suo colore e il suo significato, e si accende dalla legenda.')
  out.titoloPrimi = 'Luoghi più citati'
  out.primi = luoghi.slice(0, 6).map(l => ({ id: l.id, label: l.label, valore: uno(l.weight, 'menzione', 'menzioni'), luogo: true }))
  return out
}

// ------------------------------------------------------------------ cronologia dei passi (REQ-UI-17)
/** Indietro e Avanti su passi di significato; un passo uguale al precedente non si registra. */
export class Cronologia<T> {
  storia: T[] = []
  futuro: T[] = []
  constructor(private massimo = 50) {}
  /** Si registra lo stato da cui ci si allontana. */
  registra(precedente: T) {
    if (this.storia.length && JSON.stringify(this.storia[this.storia.length - 1]) === JSON.stringify(precedente)) return
    this.storia = [...this.storia, precedente].slice(-this.massimo)
    this.futuro = []
  }
  indietro(attuale: T): T | null {
    const p = this.storia.at(-1)
    if (p === undefined) return null
    this.storia = this.storia.slice(0, -1)
    this.futuro = [...this.futuro, attuale]
    return p
  }
  avanti(attuale: T): T | null {
    const p = this.futuro.at(-1)
    if (p === undefined) return null
    this.futuro = this.futuro.slice(0, -1)
    this.storia = [...this.storia, attuale]
    return p
  }
}

// ------------------------------------------------------------------ stato dell'aggiornamento (REQ-UI-21)
// Lo stato del sistema deve essere sempre visibile (Nielsen e Molich 1990, doi:10.1145/97243.97281): entro un
// decimo di secondo da un cambio di filtro si dice che la rete va ricalcolata, e grafo, mappa e lettura si
// velano finché il calcolo non finisce, perché mostrano ancora la rete precedente (Card et al. 1991,
// doi:10.1145/108844.108874; Myers 1985, doi:10.1145/317456.317459). Alla fine si dice che cosa è cambiato,
// anche quando non è cambiato nulla: un ridisegno senza segnale passa inosservato (Rensink et al. 1997,
// doi:10.1111/j.1467-9280.1997.tb00427.x; Nowell et al. 2001, doi:10.1109/INFVIS.2001.963274).
export type FaseAggiornamento = 'fermo' | 'in-attesa' | 'calcolo' | 'fatto' | 'uguale' | 'errore' | 'mancante'
export interface Impronta { sha: string; nodi: number; legami: number }
export const improntaDi = (r: { sha256: string; nodes: unknown[]; edges: unknown[] } | null | undefined): Impronta | null =>
  r ? { sha: r.sha256, nodi: r.nodes.length, legami: r.edges.length } : null

const n = (v: number) => v.toLocaleString('it-IT')
const variazione = (a: number, b: number, uno: string, molti: string) =>
  a === b ? `${n(b)} ${b === 1 ? uno : molti}` : `${n(b)} ${b === 1 ? uno : molti} (prima ${n(a)})`

/** Esito di un aggiornamento finito: rete nuova, uguale alla precedente o vuota. */
export function esitoAggiornamento(prima: Impronta | null, dopo: Impronta | null, nomi: [string, string]): { fase: 'fatto' | 'uguale'; testo: string } {
  if (!dopo) return { fase: 'fatto', testo: 'Aggiornata: nessuna rete con queste scelte.' }
  if (prima && prima.sha === dopo.sha) return { fase: 'uguale', testo: 'Nessun cambiamento: con queste scelte la rete è la stessa di prima.' }
  if (!prima) return { fase: 'fatto', testo: `Aggiornata: ${n(dopo.nodi)} ${dopo.nodi === 1 ? nomi[0] : nomi[1]}, ${n(dopo.legami)} ${dopo.legami === 1 ? 'legame' : 'legami'}.` }
  if (prima.nodi === dopo.nodi && prima.legami === dopo.legami)
    return { fase: 'fatto', testo: `Aggiornata: stessi numeri (${n(dopo.nodi)} ${nomi[1]}, ${n(dopo.legami)} legami), pesi o nodi diversi.` }
  return { fase: 'fatto', testo: `Aggiornata: ${variazione(prima.nodi, dopo.nodi, nomi[0], nomi[1])}, ${variazione(prima.legami, dopo.legami, 'legame', 'legami')}.` }
}

/** Le viste mostrano una rete superata mentre si aspetta o si calcola, e dopo un errore. */
export const reteSuperata = (f: FaseAggiornamento) => f === 'in-attesa' || f === 'calcolo' || f === 'errore'
