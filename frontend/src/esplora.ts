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
import { formatoNumeri, LOCALE, percento, tr } from './lingua'
import type { ArcoStrati, DateVita, Exploration, GraphData, IntervalloAnni, LegameLuogo } from './api'
import { analisiPonti, centriVicini, descriviPonte, elenca, PONTI_IN_VISTA, Z_CENTRO, type AnalisiPonti } from './ponti'
import { LEGAMI_PER_FRASE, legamiDi, legamiForti, menzioniInferite, type Base, type Coppia, type Frase } from './prove'
import { componenti, sogliaModularita, type Arco, type Nodo } from './rete'

// ------------------------------------------------------------------ domande, viste, modalità
export type Domanda = 'centro' | 'ponte' | 'gruppi' | 'legami' | 'tempo' | 'dove'
export type Modo = 'base' | 'avanzata'
export type Mostra = 'grafo' | 'insieme' | 'mappa' | 'matrice' | 'analisi'
export type OrdineMatrice = 'gruppo' | 'grado' | 'nome'

/** Le domande della lettura guidata. «breve» è il nome nel selettore, «etichetta» la domanda intera (titolo della
 *  lettura e suggerimento), «guida» dice come leggere il disegno che la domanda sceglie (dimensione, colore, archi);
 *  «guidaAvanzata» ciò che vale anche nell'avanzata, dove dimensione e colore li sceglie chi guarda. */
export interface VoceDomanda { id: Domanda; etichetta: string; breve: string; compito: string; guida: string; guidaAvanzata?: string }
export const DOMANDE: VoceDomanda[] = [
  { id: 'centro', etichetta: tr('Chi sta al centro'), breve: tr('Centro'), compito: tr('trovare il massimo del grado'),
    guida: tr('Nodi più grandi: più legami. In rosso i primi tre.') },
  { id: 'ponte', etichetta: tr('Chi fa da ponte'), breve: tr('Ponti'), compito: tr('connettività: intermediazione'),
    guida: tr('In rosso i ponti: chi, senza essere al centro, unisce gruppi diversi. Più grandi: più coppie in contatto. Tinte chiare: i gruppi. Scuri: i nodi centrali.') },
  { id: 'gruppi', etichetta: tr('Quali gruppi'), breve: tr('Gruppi'), compito: tr('connettività: gruppi'),
    guida: tr('Un colore per gruppo: chi è citato più spesso insieme.') },
  { id: 'legami', etichetta: tr('Che relazioni dichiarano le fonti'), breve: tr('Relazioni'), compito: tr('attributi dei legami: tipo di relazione'),
    guida: tr('Nodi più grandi: più relazioni dichiarate, in rosso i primi tre. Archi colorati: un colore per livello di relazione; grigi: citati insieme.'),
    guidaAvanzata: tr('Archi colorati: relazioni dichiarate, un colore per livello. Archi grigi: citati insieme.') },
  { id: 'tempo', etichetta: tr('Che cosa cambia nel tempo'), breve: tr('Tempo'), compito: tr('seguire il cambiamento'),
    guida: tr('In rosso chi sta al centro, periodo per periodo. Tocca un periodo, o scegli gli anni sulla linea del tempo, per vederne la rete.') },
  { id: 'dove', etichetta: tr('Quali luoghi contano'), breve: tr('Luoghi'), compito: tr('attributi: luogo'),
    guida: tr('Sulla mappa, linee tra i luoghi legati alle stesse persone. Nel grafo, nodi più grandi: più luoghi, in rosso i primi tre. Tocca una persona o un luogo per accendere gli altri.'),
    guidaAvanzata: tr('Sulla mappa, linee tra i luoghi legati alle stesse persone.') },
]
export const DOMANDA_PREDEFINITA: Domanda = 'centro'
/** Esplora si apre con rete e mappa affiancate, per ogni domanda e in entrambe le modalità (REQ-UI-56). */
export const MOSTRA_PREDEFINITA: Mostra = 'insieme'
export const VISTE: { id: Mostra; etichetta: string }[] = [
  { id: 'grafo', etichetta: tr('Grafo') }, { id: 'insieme', etichetta: tr('Grafo e mappa') },
  { id: 'mappa', etichetta: tr('Mappa') }, { id: 'matrice', etichetta: tr('Matrice') }, { id: 'analisi', etichetta: tr('Analisi') },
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
  return domanda === 'ponte' ? 'ponte' : 'grado'
}

/** Che cosa si aggiunge o si toglie passando da una modalità all'altra (REQ-UI-16). */
export const NOTE_MODO: Record<Modo, string> = {
  base: tr('Modalità base: tolte la scelta della misura e del colore, il peso minimo dei legami, l\'ambito per portale, tipo e raccolta, «Che cosa collegare», l\'unità del legame, la scheda Misure, la matrice fuori da «Quali gruppi» e la vista «Analisi». Ciò che stavi guardando resta.'),
  avanzata: tr('Modalità avanzata: in più la scelta della misura e del colore, il peso minimo dei legami, l\'ambito per portale, tipo e raccolta, «Che cosa collegare», l\'unità del legame, la scheda Misure, la matrice sempre disponibile, la vista «Analisi» (in evidenza, misure per nodo). Ciò che stavi guardando resta.'),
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
export const ORDINE_TIPI_LUOGO = ['presenza-in', 'presenza', 'ufficio-in', 'signore-di', 'possesso-di', 'origine-da']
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
const anni = ([da, a]: IntervalloAnni) => da === null ? tr('non oltre il {a}', { a }) : a === null ? tr('non prima del {da}', { da }) : da === a ? String(da) : tr('tra il {da} e il {a}', { da, a })
/** «1194–1250», «nascita 1230, morte non nota»: le date come sono state lette, senza gli estremi calcolati. */
export function descriviVita(d: DateVita): string {
  const { nascita: n, morte: m, floruit: f } = d
  if (n && m) return n[0] === n[1] && m[0] === m[1] ? `${n[0]}–${m[0]}` : tr('nascita {0}, morte {1}', { 0: anni(n), 1: anni(m) })
  if (n) return tr('nascita {0}, morte non nota', { 0: anni(n) })
  if (m) return tr('nascita non nota, morte {0}', { 0: anni(m) })
  return f ? tr('attività {0}', { 0: anni(f) }) : ''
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
  const scelte = [...conLegami].sort((a, b) => grado(adj, b[0]) - grado(adj, a[0]) || a[1].localeCompare(b[1], LOCALE)).slice(0, quante)
  const confronta: Record<OrdineMatrice, (a: Nodo, b: Nodo) => number> = {
    gruppo: (a, b) => comunita(a[0]) - comunita(b[0]) || grado(adj, b[0]) - grado(adj, a[0]),
    grado: (a, b) => grado(adj, b[0]) - grado(adj, a[0]) || a[1].localeCompare(b[1], LOCALE),
    nome: (a, b) => a[1].localeCompare(b[1], LOCALE),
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
export interface Lettura { titolo: string; frasi: Frase[]; titoloPrimi: string; primi: VocePrimi[] }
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
  /** per «Quali luoghi contano»: chi è legato a quali luoghi; null finché i legami persona–luogo non arrivano */
  luoghi?: LuoghiInLettura | null
  /** per «Che cosa cambia nel tempo»: chi sta al centro è già detto periodo per periodo */
  perPeriodi?: boolean
  /** quanto i gruppi sono separati (Newman 2006); assente se la rete disegnata non è quella misurata */
  modularita?: number
}
/** Quante persone per luogo, i legami tra luoghi dal più forte e le persone disegnate legate a più luoghi. */
export interface LuoghiInLettura {
  persone: Map<number, number>; legami: [number, number, number][]; nome: (id: number) => string
  chi: { id: number; label: string; luoghi: number }[]
  /** i luoghi di ogni persona: i legami da cui vengono le frasi */
  diOgnuno?: Map<number, Set<number>>
}
const STESSA: Record<string, string> = { sentence: tr('nella stessa frase'), paragraph: tr('nello stesso paragrafo'), document: tr('nello stesso documento') }
const pct = percento
const n0 = formatoNumeri({ maximumFractionDigits: 0 })
const uno = (k: number, s: string, p: string) => `${n0(k)} ${k === 1 ? s : p}`

/** Da quante volte i legami del secondo il primo si dice staccato dagli altri. Scelta del portale, non un test statistico. */
export const STACCO_CENTRO = 2.5
/** Aggiunge una frase con la sua base (misura, soglia, incertezze, legami da cui viene). */
function dire(out: Lettura, testo: string, base: Base = {}) { out.frasi.push({ testo, ...base }) }
const n1 = formatoNumeri({ maximumFractionDigits: 1 })
const n2 = formatoNumeri({ minimumFractionDigits: 2, maximumFractionDigits: 2 })
const misuraGrado = (n: number) => tr('grado {0}', { 0: n0(n) })

/** La lettura della domanda scelta: frasi fisse con i numeri della rete disegnata, ognuna con ciò su cui poggia (REQ-CMP-10). */
export function lettura(domanda: Domanda, rete: GraphData, c: ContestoLettura): Lettura {
  const titolo = DOMANDE.find(d => d.id === domanda)!.etichetta
  const adj = adiacenze(rete)
  const chi = c.persone ? [tr('persona'), tr('persone')] : [tr('nodo'), tr('nodi')]
  // con i livelli delle relazioni accesi un legame non è più solo la citazione insieme (REQ-ANA-15)
  const testo = STESSA[c.unita] ?? STESSA.sentence
  const stessa = c.legami === 'relazioni' ? tr('in una relazione dichiarata') : c.legami === 'entrambi' ? tr('{testo} o in una relazione dichiarata', { testo }) : testo
  const visibili = rete.nodes.filter(([id]) => grado(adj, id) > 0)
  const misura = (id: number, k: string) => rete.measures[String(id)]?.[k] ?? 0
  const perGrado = [...visibili].sort((a, b) => grado(adj, b[0]) - grado(adj, a[0]) || b[2] - a[2] || a[1].localeCompare(b[1], LOCALE))
  const out: Lettura = { titolo, frasi: [], titoloPrimi: '', primi: [] }
  if (domanda === 'dove') return letturaDove(out, rete, c)
  if (domanda === 'tempo') return letturaTempo(out, rete, c, perGrado, adj, chi)
  if (domanda === 'legami') return letturaLegami(out, rete, c, chi)
  if (!visibili.length) { dire(out, tr('Nessun legame visibile con le scelte attuali.')); return out }

  if (domanda === 'centro') {
    const [a, b, d] = perGrado
    const ga = grado(adj, a[0]), gb = b ? grado(adj, b[0]) : 0
    dire(out, tr('Al centro c\'è {0}: compare {stessa} con {2}, il {3} di {4} con almeno un legame.', { 0: a[1], stessa, 2: uno(ga, chi[0], chi[1]), 3: pct(ga / Math.max(1, visibili.length - 1)), 4: c.persone ? tr('quelle') : tr('quelli') }),
      { misura: misuraGrado(ga), incerto: menzioniInferite(rete, [a[0]]), coppie: legamiDi(rete, a[0]) })
    if (b) {
      const seguono = [b, d].filter(x => x !== undefined)
      // i loro legami oltre a quello con il primo, i cui passi stanno già sotto la frase precedente
      const altri = (id: number) => { const senza = legamiDi(rete, id, x => x !== a[0], 2); return senza.length ? senza : legamiDi(rete, id, undefined, 1) }
      dire(out, ga >= STACCO_CENTRO * gb
        ? tr('Il primo stacca gli altri: il secondo è {0} ({1}).', { 0: b[1], 1: n0(gb) })
        : tr('Il primo non stacca gli altri: seguono {0}.', { 0: seguono.map(x => `${x[1]} (${n0(grado(adj, x[0]))})`).join(', ') }),
      { soglia: tr('«stacca» da {0} volte i legami del secondo; qui {1}', { 0: n1(STACCO_CENTRO), 1: n1(ga / gb) }),
        incerto: menzioniInferite(rete, seguono.map(x => x[0])), coppie: seguono.flatMap(x => altri(x[0])).slice(0, LEGAMI_PER_FRASE) })
    }
    out.titoloPrimi = tr('{0} con più legami', { 0: c.persone ? tr('Le persone') : tr('I nodi') })
    out.primi = perGrado.slice(0, 5).map(([id, label]) => ({ id, label, valore: uno(grado(adj, id), chi[0], chi[1]) }))
  } else if (domanda === 'ponte') {
    letturaPonti(out, rete, c.ponti ?? analisiPonti(rete), chi)
  } else if (domanda === 'gruppi') {
    const per = new Map<number, Nodo[]>()
    for (const n of visibili) { const k = misura(n[0], 'comunita'); per.set(k, [...(per.get(k) ?? []), n]) }
    const gruppi = [...per.values()].map(m => m.sort((a, b) => grado(adj, b[0]) - grado(adj, a[0]))).sort((a, b) => b.length - a.length)
    const [g1, g2] = gruppi
    dire(out, tr('Si distinguono {0} di {1} citate più spesso insieme. Il maggiore ({2}) ruota attorno a {3}{4}.', { 0: uno(gruppi.length, tr('gruppo'), tr('gruppi')), 1: chi[1], 2: n0(g1.length), 3: g1[0][1], 4: g2 ? tr('; il secondo ({0}) attorno a {1}', { 0: n0(g2.length), 1: g2[0][1] }) : '' }), {
      misura: c.modularita === undefined ? tr('comunità di Louvain (Blondel et al. 2008)') : tr('comunità di Louvain (Blondel et al. 2008), modularità {0}', { 0: n2(c.modularita) }),
      soglia: c.modularita === undefined || gruppi.length < 2 ? undefined : sogliaModularita(c.modularita),
      incerto: menzioniInferite(rete, [g1, g2].filter(g => g !== undefined).map(g => g[0][0])),
      coppie: [g1, g2].filter(g => g !== undefined).flatMap((g, i) => { const suoi = new Set(g.map(n => n[0])); return legamiDi(rete, g[0][0], x => suoi.has(x), 2 - i) }),
    })
    const parti = componenti(visibili, rete.edges)
    dire(out, parti.length > 1
      ? tr('La rete ha {0} parti non collegate tra loro: la maggiore ne raccoglie {1}, le altre {2} non hanno legami con essa.', { 0: n0(parti.length), 1: n0(parti[0].size), 2: n0(parti.length - 1) })
      : tr('Tutte le {0} sono collegate tra loro, direttamente o per tramite.', { 0: chi[1] }),
    { misura: tr('{0} componenti', { 0: n0(parti.length) }),
      coppie: parti.length > 1 ? parti.slice(1, 1 + LEGAMI_PER_FRASE).flatMap(p => legamiForti(rete, a => p.has(a), 1)) : legamiForti(rete) })
    out.titoloPrimi = tr('I gruppi maggiori (colori nel grafo)')
    out.primi = gruppi.slice(0, 5).map((g, i) => ({ id: g[0][0], label: g[0][1], valore: tr('gruppo {0}, {1}', { 0: i + 1, 1: uno(g.length, chi[0], chi[1]) }) }))
  }
  return out
}

/** Chi unisce gruppi diversi e chi fa da porta verso il centro; i nodi centrali si nominano a parte (REQ-ANA-36). */
function letturaPonti(out: Lettura, rete: GraphData, a: AnalisiPonti, chi: string[]): void {
  const gruppo = (id: number) => rete.measures[String(id)]?.comunita ?? 0
  const centri = new Set(a.centri.map(x => x.id))
  /** Un legame per gruppo, il più forte: mostra quali gruppi il ponte mette in contatto. */
  const versoIGruppi = (id: number) => {
    const visti = new Set<number>()
    return legamiDi(rete, id, undefined, Infinity).filter(([, x]) => !visti.has(gruppo(x)) && visti.add(gruppo(x))).slice(0, LEGAMI_PER_FRASE)
  }
  const sogliaCentri = a.oltreSoglia === false
    ? tr('«centrale» da z del grado {0} (Guimerà e Amaral 2005): qui nessuno la supera e vale il nodo con più legami', { 0: n1(Z_CENTRO) })
    : tr('«centrale» da z del grado {0} (Guimerà e Amaral 2005)', { 0: n1(Z_CENTRO) })
  const [p] = a.ponti, [porta] = a.porte
  const mostrati = a.ponti.slice(0, PONTI_IN_VISTA)
  if (p) {
    const vicino = centriVicini(a, p)
    dire(out, tr('Il primo ponte tra gruppi è {0}: con {1} mette in contatto {2} gruppi{3}.{4}', { 0: p.label, 1: uno(p.grado, tr('legame'), tr('legami')), 2: n0(p.gruppi), 3: vicino.length ? ` ${tr('e sta a un passo da {0}', { 0: elenca(vicino) })}` : '', 4: (p.coppie ? ` ${tr('{0} di {1} di gruppi diversi {2} in due passi solo da lì.', { 0: p.coppie === 1 ? tr('Una coppia') : tr('{0} coppie', { 0: n0(p.coppie) }), 1: chi[1], 2: p.coppie === 1 ? tr('si raggiunge') : tr('si raggiungono') })}` : '') }),
      { misura: a.metodo === 'coppie' ? tr('ponte {0} (Gould e Fernandez 1989)', { 0: n1(p.valore) }) : tr('betweenness per legame {0} (Everett e Valente 2016)', { 0: n2(p.valore) }),
        soglia: sogliaCentri, incerto: menzioniInferite(rete, [p.id]), coppie: versoIGruppi(p.id) })
    const accanto = mostrati.filter(x => x.centri.length).length
    if (mostrati.length > 1) dire(out, tr('{0} a un passo da un nodo centrale.', { 0: accanto === mostrati.length ? tr('Tutti i {0} ponti elencati stanno', { 0: n0(mostrati.length) }) : tr('{0} dei {1} ponti elencati {2}', { 0: n0(accanto), 1: n0(mostrati.length), 2: accanto === 1 ? tr('sta') : tr('stanno') }) }),
      { soglia: sogliaCentri, coppie: mostrati.filter(x => x.centri.length).slice(0, LEGAMI_PER_FRASE).map(x => [x.id, x.centri[0]]) })
  } else {
    dire(out, tr('Nessun ponte tra gruppi: tolti i nodi centrali, nessun altro mette in contatto {0} di gruppi diversi.', { 0: chi[1] }), { soglia: sogliaCentri })
  }
  if (porta) dire(out, tr('{0} {1} la prima porta verso il centro{2}', { 0: porta.label, 1: porta.id === p?.id ? tr('è anche') : tr('è'), 2: (porta.soli ? tr(': {0} {1} a un nodo centrale, in due passi, solo da lì.', { 0: uno(porta.soli, chi[0], chi[1]), 1: porta.soli === 1 ? tr('arriva') : tr('arrivano') }) : '.') }),
    { misura: tr('porta {0}', { 0: n1(porta.porta) }), incerto: menzioniInferite(rete, [porta.id]),
      // il legame con il centro, poi quelli con chi al centro non arriva da sé
      coppie: [...porta.centri.slice(0, 1).map((x): Coppia => [porta.id, x]),
        ...legamiDi(rete, porta.id, x => !centri.has(x) && !rete.edges.some(([m, n]) => (m === x && centri.has(n)) || (n === x && centri.has(m))), LEGAMI_PER_FRASE - 1)] })
  if (a.centri.length) {
    const nomi = elenca(a.centri.map(x => x.label), 3)
    dire(out, a.centri.length === 1 ? tr('Il nodo centrale ({0}) resta fuori dall\'elenco: collega molti perché ha molti legami.', { 0: nomi })
      : tr('I {n} nodi centrali ({0}) restano fuori dall\'elenco: collegano molti perché hanno molti legami.', { n: n0(a.centri.length), 0: nomi }),
    { soglia: sogliaCentri, incerto: menzioniInferite(rete, a.centri.slice(0, 3).map(x => x.id)), coppie: a.centri.slice(0, LEGAMI_PER_FRASE).flatMap(x => legamiDi(rete, x.id, undefined, 1)) })
  }
  if (p) dire(out, tr('I gruppi sono calcolati dai legami: con altri filtri possono cambiare, e con loro i ponti.'))
  out.titoloPrimi = p ? tr('Ponti tra gruppi (in rosso nel grafo)') : porta ? tr('Porte verso il centro (in rosso nel grafo)') : ''
  out.primi = (p ? mostrati : a.porte.slice(0, PONTI_IN_VISTA)).map(x => ({ id: x.id, label: x.label, valore: descriviPonte(a, x) }))
}

function letturaTempo(out: Lettura, rete: GraphData, c: ContestoLettura, perGrado: Nodo[], adj: Adiacenze, chi: string[]): Lettura {
  const d = c.esplorazione?.disponibili
  if (!d?.anni || !d.linea_del_tempo.length) {
    dire(out, tr('Le fonti scelte non hanno documenti datati: la linea del tempo non si può usare. Nelle cronache il tempo è l\'ordine del racconto, che arriverà come asse a parte.'))
  } else {
    const picco = [...d.linea_del_tempo].sort((a, b) => b.documenti - a.documenti)[0]
    dire(out, tr('{0} documenti datati tra il {1} e il {2}; l\'anno con più documenti è il {3}', { 0: n0(d.documenti.datati), 1: d.anni.min, 2: d.anni.max, 3: `${picco.anno} (${n0(picco.documenti)}). ${d.documenti.non_datati ? (d.documenti.non_datati === 1 ? tr('1 documento non ha data.') : tr('{0} documenti non hanno data.', { 0: n0(d.documenti.non_datati) })) : ''}`.trim() }), { misura: tr('conta i documenti, non i passi') })
    if (c.dal != null || c.al != null) {
      const [a] = perGrado
      dire(out, a ? tr('Nel periodo {0}–{1} al centro c\'è {2}, con {3}.', { 0: c.dal ?? '…', 1: c.al ?? '…', 2: a[1], 3: uno(grado(adj, a[0]), chi[0], chi[1]) })
        : tr('Nel periodo {0}–{1} non ci sono legami.', { 0: c.dal ?? '…', 1: c.al ?? '…' }),
        a && { misura: misuraGrado(grado(adj, a[0])), incerto: menzioniInferite(rete, [a[0]]), coppie: legamiDi(rete, a[0]) })
    } else {
      dire(out, tr('Tocca un anno sulla linea del tempo per vedere la rete di quell\'anno; con Maiusc allarghi il periodo.'))
    }
    const pt = c.esplorazione?.persona_nel_tempo ?? []
    if (c.scelte?.length && pt.length) {
      const p = [...pt].sort((a, b) => b.menzioni - a.menzioni)[0]
      dire(out, tr('Le menzioni {0} vanno dal {1} al {2}, con il massimo nel {3}.', { 0: c.scelte.length === 1 ? tr('della persona scelta') : tr('delle persone scelte'), 1: pt[0].anno, 2: pt[pt.length - 1].anno, 3: p.anno }),
        { misura: tr('menzioni per anno del documento'),
          scheda: c.scelte.length === 1 ? { id: c.scelte[0], label: adj.etichetta.get(c.scelte[0]) ?? '' } : undefined })
    }
  }
  if (c.perPeriodi) return out
  out.titoloPrimi = tr('Chi sta al centro nel periodo mostrato')
  out.primi = perGrado.slice(0, 5).map(([id, label]) => ({ id, label, valore: uno(grado(adj, id), chi[0], chi[1]) }))
  return out
}

function letturaLegami(out: Lettura, rete: GraphData, c: ContestoLettura, chi: string[]): Lettura {
  const r = c.relazioni
  if (!r || r === 'carico') { dire(out, tr('Raccolgo le relazioni dichiarate nell\'ambito…')); return out }
  if (r === 'assenti') { dire(out, tr('La versione dimostrativa non contiene le relazioni dichiarate: si leggono nel portale.')); return out }
  if (r === 'spenti') {
    dire(out, tr('Nessun livello delle relazioni è acceso: accendi parentela, uffici o signorie in «Legami», il pannello sul disegno della rete.'))
    return out
  }
  const stessa = STESSA[c.unita] ?? STESSA.sentence
  const totale = r.accesi.reduce((s, k) => s + (r.coppie[k] ?? 0), 0)
  if (!totale) {
    dire(out, tr('Le fonti dell\'ambito non dichiarano relazioni (parentele, uffici, signorie) già riviste nei livelli accesi: la rete mostra solo chi è citato {stessa}.', { stessa }))
    dire(out, tr('Le relazioni lette dalle formule entrano dopo la revisione, oppure includendo le menzioni inferite.'))
    return out
  }
  const qui = relazioniNellaRete(rete, r.archi)
  const perLivello = new Map<string, number>()
  for (const l of qui) for (const k of livelliDi(l)) perLivello.set(k, (perLivello.get(k) ?? 0) + 1)
  const fuori = Math.max(0, totale - [...perLivello.values()].reduce((a, b) => a + b, 0))
  if (!qui.length) {
    dire(out, tr('Nell\'ambito {0}, ma nessuna tra {1}: {2} persone o luoghi che questa rete non mostra.', { 0: totale === 1 ? tr('c\'è 1 relazione dichiarata') : tr('ci sono {0} relazioni dichiarate', { 0: n0(totale) }), 1: c.persone ? tr('le persone disegnate') : tr('i nodi disegnati'), 2: totale === 1 ? tr('lega') : tr('legano') }))
    return out
  }
  const ordine = Object.keys(r.livelli)
  const elenco = [...perLivello.entries()].sort((a, b) => b[1] - a[1] || ordine.indexOf(a[0]) - ordine.indexOf(b[0]))
    .map(([k, n]) => `${n0(n)} ${r.livelli[k] ?? k}`)
  const coinvolti = new Set(qui.flatMap(l => [l.a, l.b]))
  const forti = [...qui].sort((x, y) => Object.values(y.strati).reduce((a, b) => a + b, 0) - Object.values(x.strati).reduce((a, b) => a + b, 0))
  const prime = (tieni: (l: ArcoStrati) => boolean = () => true) => forti.filter(tieni).slice(0, LEGAMI_PER_FRASE).map((l): Coppia => [l.a, l.b])
  const daRivedere = qui.filter(l => !l.validato).length
  dire(out, tr('Le fonti dichiarano {0} tra {1} della rete: {2}.{3}', { 0: uno(qui.length, tr('relazione'), tr('relazioni')), 1: uno(coinvolti.size, chi[0], chi[1]), 2: elenco.join(', '), 3: fuori === 1 ? ` ${tr('Un\'altra lega persone o luoghi non disegnati.')}`
      : fuori > 1 ? ` ${tr('Altre {0} legano persone o luoghi non disegnati.', { 0: n0(fuori) })}` : '' }),
    { misura: tr('coppie con almeno una relazione'), coppie: prime(),
      incerto: daRivedere ? tr('coppie con sole relazioni inferite, da rivedere: {0} su {1}', { 0: n0(daRivedere), 1: n0(qui.length) }) : undefined })
  if (!r.copresenza) dire(out, tr('La co-presenza è spenta: la rete e le sue misure seguono solo le relazioni dichiarate. Riaccendila per vedere quante coppie legate sono anche citate {stessa}.', { stessa }))
  else {
    const insieme = qui.filter(l => (l.strati.copresenza ?? 0) > 0).length
    if (insieme === qui.length) dire(out, tr('Tutte le coppie legate compaiono anche {stessa}.', { stessa }), { coppie: prime() })
    else if (!insieme) dire(out, tr('Nessuna coppia legata compare {stessa}: la sola co-presenza non vedrebbe queste relazioni.', { stessa }), { coppie: prime() })
    else dire(out, tr('{0} su {1} ({2}) compaiono anche {stessa}; {4}', { 0: n0(insieme), 1: n0(qui.length), 2: pct(insieme / qui.length), stessa, 4: (qui.length - insieme === 1 ? tr('l\'altra è legata senza essere citata insieme: la sola co-presenza non la vedrebbe.')
        : tr('le altre {0} sono legate senza essere citate insieme: la sola co-presenza non le vedrebbe.', { 0: n0(qui.length - insieme) })) }),
      { coppie: prime(l => !((l.strati.copresenza ?? 0) > 0)) })
  }
  const conteggio = new Map<number, Map<string, number>>()
  for (const l of qui) for (const id of [l.a, l.b]) {
    const m = conteggio.get(id) ?? new Map<string, number>()
    for (const k of livelliDi(l)) m.set(k, (m.get(k) ?? 0) + 1)
    conteggio.set(id, m)
  }
  const quante = (id: number) => qui.filter(l => l.a === id || l.b === id).length
  const nome = new Map(rete.nodes.map(n => [n[0], n[1]]))
  out.titoloPrimi = tr('{0} con più relazioni dichiarate', { 0: c.persone ? tr('Le persone') : tr('I nodi') })
  out.primi = [...conteggio.keys()].sort((a, b) => quante(b) - quante(a) || nome.get(a)!.localeCompare(nome.get(b)!, LOCALE)).slice(0, 5)
    .map(id => ({ id, label: nome.get(id)!, valore: `${uno(quante(id), tr('relazione'), tr('relazioni'))}: `
      + [...conteggio.get(id)!.keys()].sort((x, y) => ordine.indexOf(x) - ordine.indexOf(y)).map(k => r.livelli[k] ?? k).join(', ') }))
  return out
}

function letturaDove(out: Lettura, rete: GraphData, c: ContestoLettura): Lettura {
  const luoghi = [...(c.esplorazione?.luoghi ?? [])].sort((a, b) => b.weight - a.weight)
  const stessa = STESSA[c.unita] ?? STESSA.sentence
  if (!luoghi.length) {
    dire(out, tr('Nessun luogo dell\'ambito ha coordinate: la mappa resta vuota finché le schede dei luoghi non sono collegate a un archivio come Wikidata o GeoNames.'))
    return out
  }
  const l = c.luoghi?.persone.size ? c.luoghi : null
  const perPersone = l ? [...l.persone].sort((a, b) => b[1] - a[1] || l.nome(a[0]).localeCompare(l.nome(b[0]), LOCALE)) : []
  const persone = (n: number) => uno(n, tr('persona'), tr('persone'))
  const legateA = (luogo: number) => [...(l?.diOgnuno ?? [])].filter(([, suoi]) => suoi.has(luogo)).map(([id]) => id)
  if (l) {
    const [id, n] = perPersone[0], citato = luoghi[0]
    dire(out, tr('Il luogo legato a più persone è {0}: {1}.', { 0: l.nome(id), 1: persone(n) })
      + (citato.id === id ? ` ${tr('È anche il più citato.')}` : ` ${tr('Il più citato è invece {0}, con {1}.', { 0: citato.label, 1: uno(citato.weight, tr('menzione'), tr('menzioni')) })}`),
    { misura: tr('persone legate con i tipi di legame accesi'), coppie: legateA(id).slice(0, LEGAMI_PER_FRASE).map(x => [x, id]), scheda: { id: citato.id, label: citato.label } })
    const [coppia] = l.legami
    if (coppia && coppia[2] > 1) dire(out, tr('I due luoghi più uniti sono {0} e {1}: {2} legate a entrambi.', { 0: l.nome(coppia[0]), 1: l.nome(coppia[1]), 2: persone(coppia[2]) }),
      { misura: tr('persone in comune'), coppie: legateA(coppia[0]).filter(x => l.diOgnuno?.get(x)?.has(coppia[1])).slice(0, 2).flatMap((x): Coppia[] => [[x, coppia[0]], [x, coppia[1]]]) })
    else if (perPersone.length > 1) dire(out, tr('Nessuna coppia di luoghi ha più di una persona in comune.'))
    const chi = l.chi.filter(x => x.luoghi > 1).slice(0, 3)
    if (chi.length) dire(out, tr('Legami con più luoghi: {0}.', { 0: chi.map(x => `${x.label} (${n0(x.luoghi)})`).join(', ') }),
      { misura: tr('luoghi legati a ogni persona'), incerto: menzioniInferite(rete, chi.map(x => x.id)),
        coppie: chi.flatMap((x): Coppia[] => [...(l.diOgnuno?.get(x.id) ?? [])].slice(0, 1).map(y => [x.id, y])) })
  } else dire(out, tr('I luoghi più citati sono {0}.', { 0: luoghi.slice(0, 3).map(x => x.label).join(', ') }),
    { misura: tr('numero di menzioni'), scheda: { id: luoghi[0].id, label: luoghi[0].label } })
  const tipi = (c.esplorazione?.legami_luoghi?.tipi ?? []).filter(t => t.coppie > 0)
  if (!tipi.length) dire(out, tr('Il legame tra persona e luogo qui è la citazione {stessa}: non dice che la persona vi sia stata.', { stessa }))
  else dire(out, tr('Oltre alla citazione {stessa}, che non dice che la persona vi sia stata, le fonti scelte legano persone e luoghi con {1}: sulla mappa ogni tipo ha il suo colore e il suo significato, e si accende dalla legenda.', { stessa, 1: tipi.map(t => `${t.etichetta} (${uno(t.coppie, tr('coppia'), tr('coppie'))}${t.origine === 'esterno' ? tr(', dato esterno') : ''})`).join(', ') }))
  if (l) {
    out.titoloPrimi = tr('Luoghi legati a più persone')
    out.primi = perPersone.slice(0, 6).map(([id, n]) => ({ id, label: l.nome(id), valore: persone(n), luogo: true }))
    return out
  }
  out.titoloPrimi = tr('Luoghi più citati')
  out.primi = luoghi.slice(0, 6).map(l => ({ id: l.id, label: l.label, valore: uno(l.weight, tr('menzione'), tr('menzioni')), luogo: true }))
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

const n = formatoNumeri()
const variazione = (a: number, b: number, uno: string, molti: string) =>
  a === b ? `${n(b)} ${b === 1 ? uno : molti}` : tr('{0} {1} (prima {2})', { 0: n(b), 1: b === 1 ? uno : molti, 2: n(a) })

/** Esito di un aggiornamento finito: rete nuova, uguale alla precedente o vuota. */
export function esitoAggiornamento(prima: Impronta | null, dopo: Impronta | null, nomi: [string, string]): { fase: 'fatto' | 'uguale'; testo: string } {
  if (!dopo) return { fase: 'fatto', testo: tr('Aggiornata: nessuna rete con queste scelte.') }
  if (prima && prima.sha === dopo.sha) return { fase: 'uguale', testo: tr('Nessun cambiamento: con queste scelte la rete è la stessa di prima.') }
  if (!prima) return { fase: 'fatto', testo: tr('Aggiornata: {0} {1}, {2} {3}.', { 0: n(dopo.nodi), 1: dopo.nodi === 1 ? nomi[0] : nomi[1], 2: n(dopo.legami), 3: dopo.legami === 1 ? tr('legame') : tr('legami') }) }
  if (prima.nodi === dopo.nodi && prima.legami === dopo.legami)
    return { fase: 'fatto', testo: tr('Aggiornata: stessi numeri ({0} {1}, {2} legami), pesi o nodi diversi.', { 0: n(dopo.nodi), 1: nomi[1], 2: n(dopo.legami) }) }
  return { fase: 'fatto', testo: tr('Aggiornata: {0}, {1}.', { 0: variazione(prima.nodi, dopo.nodi, nomi[0], nomi[1]), 1: variazione(prima.legami, dopo.legami, tr('legame'), tr('legami')) }) }
}

/** Le viste mostrano una rete superata mentre si aspetta o si calcola, e dopo un errore. */
export const reteSuperata = (f: FaseAggiornamento) => f === 'in-attesa' || f === 'calcolo' || f === 'errore'
