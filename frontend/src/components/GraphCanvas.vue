<!-- Disegno della rete con Sigma.js (WebGL, adatto a reti grandi) e comandi per muoverla (REQ-ANA-02, REQ-ANA-13).
     Il grafo resta lo stesso finché non cambia la rete: dimensione, colore, tema e nodo scelto aggiornano solo gli
     attributi, senza ricalcolare la disposizione. Le posizioni si ricordano per nodo, così filtrare o passare a una rete
     vicina conserva la «mappa mentale» (Misue et al. 1995). ForceAtlas2 (Jacomy et al. 2014) gira in un Web Worker (o a fette brevi), senza
     bloccare la pagina, e si può fermare; le altre disposizioni (cerchio per comunità, comunità annidate, distanziamento)
     arrivano con un'animazione. Un clic sullo sfondo (o Esc) toglie la scelta. Le relazioni dichiarate dalle fonti (parentele,
     uffici, signorie) hanno il colore del loro livello, a tinta piena se dichiarate o convalidate, chiara se inferite; un
     clic su un legame lo sceglie (REQ-ANA-17). Con «fissa» i nodi già disposti restano dove sono: accendere o spegnere un
     livello si confronta sullo stesso disegno. Chi muore nel periodo ha un cerchio tratteggiato attorno e l'anno nel nome
     (REQ-ANA-35). Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { LOCALE, tr } from '../lingua'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Graph from 'graphology'
import Sigma from 'sigma'
import type { MouseCoords } from 'sigma/types'
import { animateNodes } from 'sigma/utils'
import forceAtlas2 from 'graphology-layout-forceatlas2'
import FA2Layout from 'graphology-layout-forceatlas2/worker'
import circlepack from 'graphology-layout/circlepack'
import noverlap from 'graphology-layout-noverlap'
import { CircleHelp } from 'lucide-vue-next'
import type { GraphData } from '../api'
import { allargaCentro, mescola, opacitaLegami, raggioNodi, spessoreLegami, velato } from '../rete'
import { corpoNomi, disponiNomi, type Cerchio, type NomeDaPorre, type Riquadro } from '../nomi'
import { cssVar, tema } from '../tema'

const props = defineProps<{
  /** la grandezza dei nodi decisa dalla domanda (relazioni dichiarate, luoghi): prende il posto di sizeBy (REQ-UI-63) */
  valori?: Map<number, number> | null
  run: GraphData; sizeBy: string; colorBy: string; focus?: number | number[] | null; selected?: string | null
  /** nodi da tenere accesi (gli altri si attenuano): vicini del nodo scelto, persone di un luogo scelto sulla mappa */
  accesi?: number[] | null
  /** connessione comune: chi compare con tutte le persone scelte (REQ-ANA-25) */
  anelli?: number[] | null
  /** con colorBy «evidenza»: i nodi che la domanda mette in risalto */
  primi?: number[] | null
  /** ponti tra gruppi e nodi centrali (REQ-ANA-36): danno la grandezza con sizeBy «ponte» e il colore con colorBy «ponti» */
  ponti?: { centri: number[]; primi: number[]; valori: Map<number, number> } | null
  /** relazioni dichiarate da disegnare sopra la co-presenza, con il colore del loro livello; «inferita» a tinta chiara */
  relazioni?: { a: number; b: number; colore: string; inferita?: boolean }[] | null
  /** con «solo persone in vita»: chi muore dentro il periodo scelto, con l'anno (REQ-ANA-35) */
  morti?: Map<number, string> | null
  /** la disposizione resta ferma: niente forze se i nodi sono già noti, i nuovi accanto ai vicini (REQ-ANA-17) */
  fissa?: boolean
  /** il legame scelto, in risalto */
  legame?: [number, number] | null
  /** riempie l'altezza che gli dà la vista (Esplora a tutto schermo): l'aiuto passa in un pulsante «?» */
  riempi?: boolean
  /** la vista ha già il suo comando «Tutta pagina»: niente schermo intero del solo grafo */
  senzaSchermo?: boolean
  /** la vista è quella del telefono: l'aiuto parla di dita e non di rotella e puntatore (REQ-UI-58) */
  tocco?: boolean
}>()
const COME_SI_USA_COL_DITO = tr('Un dito sposta la rete, due dita la ingrandiscono. Tocca una persona, o un legame, per vedere che cosa ne dicono le fonti; dopo averla toccata puoi anche trascinarla. Un tocco sullo sfondo toglie la scelta.')
const COME_SI_USA = tr('Trascina un nodo per spostarlo, lo sfondo per muovere la rete; rotella o pizzico per lo zoom. Passando sopra un nodo restano in vista i suoi legami; un clic su un legame ne mostra tipi e prove; un clic sullo sfondo, o Esc, toglie la scelta.')
const emit = defineEmits<{ select: [id: string]; deselect: []; nonTrovato: [testo: string]; selectEdge: [a: number, b: number] }>()
const wrap = ref<HTMLDivElement | null>(null)
const el = ref<HTMLDivElement | null>(null)
let renderer: Sigma | null = null
/** Gli archi cambiano anche numero e piano: Sigma va avvisato, altrimenti cerca un arco che non ha ancora in memoria e si ferma. */
const REINDICIZZA = { attributes: ['zIndex'] }
let g: Graph | null = null

/** Reti fino a questa dimensione si dispongono subito; oltre, a fette, mostrando l'avanzamento. */
const SUBITO = 300
/** Oltre questi archi, durante lo spostamento si nascondono: il disegno resta fluido. */
const MOLTI_ARCHI = 3000
/** Oltre questi nodi le forze usano l'approssimazione di Barnes e Hut (1986): n log n invece di n² per iterazione. */
const BARNES_HUT = 1000
/** Fino a questi archi i legami si possono scegliere con un clic: oltre, il disegno per il clic costa troppo. */
const ARCHI_CLICCABILI = 30000

// colori dal tema in uso (variabili CSS), con i valori della prima veste come ripiego
const DEFAULT_PALETTE = '#7a2e1d,#1d5b7a,#2f6b3a,#a06a00,#5b3d7a,#7a5b1d,#1d7a6b,#7a1d4f'
function colours() {
  return {
    palette: cssVar('--graph-palette', DEFAULT_PALETTE).split(',').map(c => c.trim()),
    kind: { person: cssVar('--pers', '#7a2e1d'), place: cssVar('--place', '#1d5b7a'), group: cssVar('--group', '#2f6b3a') } as Record<string, string>,
    edge: cssVar('--graph-edge', '#d6cfc2'), label: cssVar('--graph-label', '#1f1d1a'),
    muted: cssVar('--graph-muted', '#c9c1b4'), inferred: cssVar('--graph-inferred', '#c9643f'),
    other: cssVar('--muted', '#6b655c'), font: cssVar('--font-body', 'system-ui'),
    surface: cssVar('--surface', '#ffffff'), rubric: cssVar('--rubric', '#b0391d'), accent: cssVar('--accent', '#23448c'),
  }
}
let c = colours()

// ------------------------------------------------------------------ posizioni ricordate
const posizioni = new Map<string, { x: number; y: number }>()
function salvaPosizioni() {
  g?.forEachNode((n, a) => posizioni.set(n, { x: a.x, y: a.y }))
}

// ------------------------------------------------------------------ attributi di stile
function stile() {
  if (!g) return
  c = colours()
  const primi = new Set((props.primi ?? []).map(String))
  // con «ponte» i centri hanno una grandezza media e fissa: la scala resta ai ponti, che altrimenti sparirebbero
  const centri = new Set((props.ponti?.centri ?? []).map(String))
  const ponti = new Set((props.ponti?.primi ?? []).map(String))
  const perPonte = props.sizeBy === 'ponte'
  let massimoPonte = 0
  if (perPonte) props.ponti?.valori.forEach((v, id) => { if (!centri.has(String(id))) massimoPonte = Math.max(massimoPonte, v) })
  const valore = (id: string | number) => props.valori ? props.valori.get(Number(id)) ?? 0 : !perPonte ? Number(props.run.measures[String(id)]?.[props.sizeBy]) || 0
    : centri.has(String(id)) ? (massimoPonte || 1) / 3 : props.ponti?.valori.get(Number(id)) ?? 0
  const raggio = raggioNodi(props.run.nodes.map(([id]) => valore(id)), el.value?.clientWidth || LARGHEZZA, el.value?.clientHeight || ALTEZZA)
  let massimo = 0
  g.updateEachNodeAttributes((n, a) => {
    const m = props.run.measures[n] ?? {}
    const size = raggio(valore(n))
    massimo = Math.max(massimo, size)
    return {
      ...a,
      size,
      color: props.colorBy === 'tipo' ? c.kind[a.tipo] ?? c.other
        : props.colorBy === 'inferenze' ? (a.inferite ? c.inferred : c.muted)
        : props.colorBy === 'evidenza' ? (primi.has(n) ? c.rubric : c.other)
        : props.colorBy === 'ponti' && ponti.has(n) ? c.rubric
        : props.colorBy === 'ponti' && centri.has(n) ? c.label
        : props.colorBy === 'ponti' ? mescola(tinta(m.comunita), c.surface, .62)
        : tinta(m.comunita),
    }
  })
  tingiLegami()
  massimoRaggio = massimo
  evidenzia()
}
/** Colore, opacità e spessore dei legami. */
function tingiLegami() {
  if (!g) return
  const quanti = props.run.edges.length
  const spessore = spessoreLegami(props.run.edges.map(e => e[2]))
  const pesoMassimo = props.run.edges.reduce((m, e) => Math.max(m, e[2]), 0) || 1
  grigi = grigiPer(quanti)
  // tra molti legami anche le linee si assottigliano: quelle dei legami forti coprirebbero le altre
  const finezza = .6 + .4 * opacitaPer(quanti)
  const forza = (peso: unknown) => Math.round((FORZE - 1) * Math.sqrt((Number(peso) || 0) / pesoMassimo))
  // i legami con cui un ponte passa da un gruppo all'altro prendono una punta del suo rosso
  const passaggio = props.colorBy === 'ponti' ? velato(mescola(c.edge, c.rubric, .5), .6) : null
  const ponti = new Set((props.ponti?.primi ?? []).map(String))
  const gruppo = (n: string) => props.run.measures[n]?.comunita ?? 0
  g.updateEachEdgeAttributes((_e, a, s, t) => {
    const size = a.soloRelazione ? a.size : spessore(Number(a.weight) || 0) * finezza
    return passaggio && !a.soloRelazione && (ponti.has(s) || ponti.has(t)) && gruppo(s) !== gruppo(t)
      ? { ...a, color: passaggio, size: Math.max(size, 1.4), zIndex: 1 }
      : { ...a, color: grigi[forza(a.weight)], forza: forza(a.weight), size, zIndex: 0 }
  }, REINDICIZZA)
}
/** Misure del riquadro quando il browser non le dà ancora. */
const LARGHEZZA = 800, ALTEZZA = 500
/** Il grigio dei legami è quello del tema, rinforzato di poco verso il colore del testo perché le linee sottili non si
 *  perdano; quando diventano trasparenti parte più scuro, così dove si sovrappongono la trama resta visibile. */
const RINFORZO = .1, RINFORZO_VELATI = .2
/** Gradini di opacità secondo il peso: tra molti legami restano più visibili quelli ripetuti nelle fonti. */
const FORZE = 5
let grigi: string[] = [], grigiAccesi: string[] = []
const opacitaPer = (quanti: number) => opacitaLegami(quanti, el.value?.clientWidth || LARGHEZZA, el.value?.clientHeight || ALTEZZA)
/** I grigi, dal legame più debole al più forte, quando nel riquadro se ne disegnano `quanti` (REQ-UI-61). */
function grigiPer(quanti: number) {
  const opacita = opacitaPer(quanti)
  const grigio = mescola(c.edge, c.label, RINFORZO + (RINFORZO_VELATI - RINFORZO) * (1 - opacita))
  return Array.from({ length: FORZE }, (_, i) => velato(grigio, Math.min(1, opacita * (1 + i / 2))))
}
/** I legami di chi si è scelto o indicato: più scuri e mai sotto la metà dell'opacità, leggibili anche in una rete fitta. */
let grigioVicini = ''
function preparaVicini(n: string | null | undefined) {
  if (n && g?.hasNode(n)) grigioVicini = velato(mescola(c.edge, c.label, .3), Math.max(.5, opacitaPer(g.degree(n))))
}
/** Opacità delle relazioni dichiarate, secondo quante ne sono accese. */
let opacitaRelazioni = 1
let massimoRaggio = 0
/** I nomi compaiono per i nodi più grandi di questa rete, qualunque sia la scala; avvicinandosi anche per gli altri. */
const sogliaNomi = (massimo: number) => Math.min(8, massimo * .55)
/** Il colore di un gruppo: la tavolozza ricomincia quando i gruppi sono più dei colori. */
const tinta = (comunita?: number) => c.palette[(comunita ?? 0) % c.palette.length]
/** Le persone della rete ego e il nodo scelto hanno sempre l'etichetta; con «ponti» anche i primi ponti. */
function evidenzia() {
  if (!g) return
  const fuoco = new Set(([] as number[]).concat(props.focus ?? [], props.anelli ?? []).map(String))
  accesi = props.accesi ? new Set(props.accesi.map(String)) : null
  anelli = new Set((props.anelli ?? []).map(String))
  preparaVicini(props.selected)
  // con una parte sola della rete accesa i legami disegnati sono meno: l'opacità segue quelli
  if (accesi) {
    let quanti = 0
    g.forEachEdge((_e, a, s, t) => { if (!a.soloRelazione && accesi!.has(s) && accesi!.has(t)) quanti++ })
    grigiAccesi = grigiPer(quanti)
  }
  // pochi nomi sempre in vista, perché non si coprano: gli altri compaiono avvicinandosi
  const nominati = new Set(props.colorBy === 'ponti' ? (props.ponti?.primi ?? []).slice(0, 5).map(String) : [])
  // solo i nodi che cambiano: ogni aggiornamento di tutti farebbe rielaborare a Sigma l'intera rete una volta in più
  const cambiati: [string, string, boolean][] = []
  g.forEachNode((n, a) => {
    const segnato = fuoco.has(n) || n === props.selected, nome = segnato || nominati.has(n)
    if (!!a.forceLabel !== nome) cambiati.push([n, 'forceLabel', nome])
    if (!!a.highlighted !== segnato) cambiati.push([n, 'highlighted', segnato])
  })
  for (const [n, k, si] of cambiati) { if (si) g.setNodeAttribute(n, k, true); else g.removeNodeAttribute(n, k) }
  renderer?.refresh({ schedule: true })               // un disegno solo, nel prossimo fotogramma, insieme alla mappa
}

// ------------------------------------------------------------------ sopra un nodo: i suoi vicini
const sopra = ref<string | null>(null)
let vicini = new Set<string>()
/** Reti con molti legami: mentre le forze girano si disegnano solo i nodi (come nello spostamento della vista).
 *  Disegnare decine di migliaia di legami a ogni passo occupa il filo principale e rallenta anche il worker. */
const senzaArchi = ref(false)
let accesi: Set<string> | null = null
let anelli = new Set<string>()
/** Vero per i nodi in secondo piano: lontani da quello sotto il puntatore, o fuori da quelli da tenere accesi. */
const attenuato = (n: string) => sopra.value ? n !== sopra.value && !vicini.has(n) : !anelli.has(n) && !!accesi && !accesi.has(n)
function nodeReducer(n: string, a: Record<string, unknown>) {
  if (sopra.value) {
    if (n === sopra.value || vicini.has(n)) return a
    return { ...a, color: c.muted, label: '', forceLabel: false, zIndex: 0 }
  }
  if (anelli.has(n)) return { ...a, color: c.accent, zIndex: 2 }
  if (accesi && !accesi.has(n)) return { ...a, color: c.muted, label: '', forceLabel: false, zIndex: 0 }
  return a
}
function edgeReducer(e: string, a: Record<string, unknown>) {
  if (!g) return a
  if (senzaArchi.value) return { ...a, hidden: true }
  if (scelto && e === scelto) return { ...a, color: c.accent, size: Math.max(Number(a.size), 4), zIndex: 3 }
  if (sopra.value) {
    if (!g.hasExtremity(e, sopra.value)) return { ...a, hidden: true }
    return a.relazione ? { ...a, ...trattoRelazione(a, true), zIndex: 2 } : { ...a, color: grigioVicini, size: Math.max(Number(a.size), 1.5) }
  }
  if (a.relazione) {                       // con un nodo o un legame scelto restano solo le relazioni dei suoi nodi
    if (scelto && props.legame && !g.hasExtremity(e, String(props.legame[0])) && !g.hasExtremity(e, String(props.legame[1]))) return { ...a, hidden: true }
    if (props.selected && g.hasNode(props.selected) && !g.hasExtremity(e, props.selected)) return { ...a, hidden: true }
    // colore pieno solo per le relazioni di ciò che si è scelto; le altre leggere, perché si legga anche il contesto
    const inPrimoPiano = !!props.selected || !!scelto
    return { ...a, ...trattoRelazione(a, inPrimoPiano), zIndex: a.inferita ? 1 : 2 }
  }
  if (accesi && !(accesi.has(g.source(e)) && accesi.has(g.target(e)))) return { ...a, hidden: true }
  if (props.selected && g.hasNode(props.selected) && g.hasExtremity(e, props.selected)) return { ...a, color: grigioVicini }
  return accesi && !a.zIndex ? { ...a, color: grigiAccesi[Number(a.forza) || 0] } : a
}

/** Colore e spessore di una relazione (REQ-UI-43): il colore del livello sfumato verso lo sfondo, di più se la relazione è
 *  inferita e non ancora rivista. In primo piano, con il nodo o il legame scelto, il colore è pieno se dichiarata. */
function trattoRelazione(a: Record<string, unknown>, inPrimoPiano: boolean) {
  const sfuma = inPrimoPiano ? (a.inferita ? .45 : 0) : a.inferita ? .7 : .5
  const [minimo, massimo] = inPrimoPiano ? [1.4, 2.4] : a.inferita ? [.7, 1] : [.9, 1.3]
  const colore = mescola(String(a.relazione), c.surface, sfuma)
  return { color: inPrimoPiano ? colore : velato(colore, opacitaRelazioni), size: Math.min(massimo, Math.max(minimo, Number(a.size))) }
}
/** L'arco del legame scelto, se è nel grafo. */
let scelto: string | null = null
function segnaLegame() {
  const l = props.legame
  scelto = l && g && g.hasNode(String(l[0])) && g.hasNode(String(l[1])) ? g.edge(String(l[0]), String(l[1])) ?? null : null
}

// ------------------------------------------------------------------ chi muore dentro il periodo (REQ-ANA-35)
/** L'anno accanto al nome: «Manfredi †1266». */
function nominaMorti() {
  g?.updateEachNodeAttributes((n, a) => {
    const anno = props.morti?.get(Number(n))
    return { ...a, label: anno ? `${a.nome} †${anno}` : a.nome }
  })
}
/** Il piano pronto per un disegno nuovo, alla misura del riquadro e alla finezza dello schermo. */
function pulisci(r: Sigma, tela: HTMLCanvasElement) {
  const x = tela.getContext('2d')
  if (!x) return null
  const scala = window.devicePixelRatio || 1
  const { width, height } = r.getDimensions()
  tela.width = width * scala                     // assegnare la misura pulisce anche il disegno di prima
  tela.height = height * scala
  tela.style.width = `${width}px`
  tela.style.height = `${height}px`
  x.scale(scala, scala)
  return x
}
/** Un cerchio tratteggiato attorno al nodo, su un piano sotto i nomi: colore e grandezza restano alle misure. */
function cerchiaMorti(r: Sigma, tela: HTMLCanvasElement) {
  const x = pulisci(r, tela)
  if (!x || !g || !props.morti?.size) return
  x.strokeStyle = c.label
  x.lineWidth = 1.5
  x.setLineDash([3, 2.5])
  for (const id of props.morti.keys()) {
    const n = String(id)
    if (!g.hasNode(n) || attenuato(n)) continue
    const a = g.getNodeAttributes(n), p = r.graphToViewport({ x: a.x, y: a.y })
    x.beginPath()
    x.arc(p.x, p.y, r.scaleSize(a.size) + 3, 0, 2 * Math.PI)
    x.stroke()
  }
}

// ------------------------------------------------------------------ i nomi (REQ-UI-66)
/** Quanti nomi si leggono anche dove i nodi sono fitti, oltre a chi si è scelto o cercato: secondo lo spazio, due sul
 *  telefono e fino a cinque in un riquadro largo. */
const nomiSempre = (larghezza: number, altezza: number) => Math.max(2, Math.min(5, Math.floor((larghezza * altezza) / 50000)))
/** Margini del riquadro dietro il nome. */
const BORDO_X = 4, BORDO_Y = 1.5
/** Il lato su cui stava ogni nome nel disegno precedente. */
let lati = new Map<string, number>()
/** Larghezza dei nomi già misurati, per un corpo di 100 pixel; vale finché non cambia il carattere. */
let larghezze = new Map<string, number>(), carattereMisurato = ''
/** I comandi che stanno sopra il disegno: un nome lì sotto non si leggerebbe. */
function comandiSopra(): Riquadro[] {
  const base = el.value?.getBoundingClientRect()
  if (!base) return []
  return [...wrap.value?.querySelectorAll('.riempi .zoom, .tela > :not(.grafo-canvas)') ?? []].map(e => {
    const q = e.getBoundingClientRect()
    return { x: q.left - base.left, y: q.top - base.top, larghezza: q.width, altezza: q.height }
  }).filter(q => q.larghezza && q.altezza)
}
/** I nomi con un fondo del colore del riquadro, disposti perché non si coprano (nomi.ts). Sigma da solo li scrive sempre a
 *  destra del nodo, senza guardare che cosa c'è. */
function scriviNomi(r: Sigma, tela: HTMLCanvasElement) {
  const x = pulisci(r, tela)
  if (!x || !g) return
  const { width, height } = r.getDimensions(), soglia = sogliaNomi(massimoRaggio)
  const corpo = corpoNomi(r.getCamera().getState().ratio, parseFloat(getComputedStyle(document.body).fontSize) || 16, width)
  const carattere = (forte: boolean, quanto: number) => `${forte ? 700 : 400} ${quanto}px ${c.font}`
  if (carattereMisurato !== c.font) { larghezze = new Map(); carattereMisurato = c.font }
  const misura = (nome: string, forte: boolean) => {
    const k = `${forte ? 'f' : ''}|${nome}`
    let l = larghezze.get(k)
    if (l === undefined) { x.font = carattere(forte, 100); larghezze.set(k, l = x.measureText(nome).width) }
    return l * corpo / 100
  }
  const primi = new Set(props.colorBy === 'evidenza' ? (props.primi ?? []).map(String) : [])
  const nodi: Cerchio[] = []
  const candidati: (NomeDaPorre & { nome: string; grado: number; grandezza: number; forte: boolean })[] = []
  // tra tutti i nodi, non solo quelli in vista: spostando la rete i nomi di sempre restano gli stessi
  const grandi = new Set(g.mapNodes((n, a) => ({ n, s: (primi.has(n) ? 1e3 : 0) + (Number(a.size) || 0) }))
    .sort((a, b) => b.s - a.s).slice(0, nomiSempre(width, height)).map(v => v.n))
  g.forEachNode((n, a) => {
    const p = r.graphToViewport({ x: a.x, y: a.y }), raggio = r.scaleSize(a.size), spento = attenuato(n)
    if (p.x < -raggio || p.y < -raggio || p.x > width + raggio || p.y > height + raggio) return
    nodi.push({ id: n, x: p.x, y: p.y, r: raggio, spento, risalto: primi.has(n) })
    if (spento || !a.label) return
    const forte = n === sopra.value || n === props.selected
    // prima chi si indica o si è scelto, poi le persone cercate e i ponti, poi chi la domanda mette in risalto e i più grandi
    const grado = n === sopra.value ? 4 : n === props.selected ? 3 : a.forceLabel ? 2 : grandi.has(n) ? 1 : 0
    if (!grado && raggio < soglia) return
    candidati.push({ id: n, x: p.x, y: p.y, r: raggio + (forte || a.highlighted ? 3 : props.morti?.has(Number(n)) ? 4 : 0), nome: a.label, forte, grado, sempre: grado > 0,
      grandezza: Number(a.size) || 0, larghezza: misura(a.label, forte) + 2 * BORDO_X, altezza: corpo * 1.15 + 2 * BORDO_Y })
  })
  // a pari grandezza decide l'id: l'ordine non cambia da un disegno all'altro
  candidati.sort((a, b) => b.grado - a.grado || b.grandezza - a.grandezza || Number(b.id) - Number(a.id))
  const posti = disponiNomi(candidati, nodi, { larghezza: width, altezza: height }, { occupati: comandiSopra(), prima: lati, almeno: Math.round((width * height) / 14000) })
  lati = new Map(posti.map(p => [p.id, p.lato]))
  const chi = new Map(candidati.map(n => [n.id, n]))
  x.textBaseline = 'middle'
  for (const p of posti) {
    const n = chi.get(p.id)!
    x.globalAlpha = .86
    x.fillStyle = c.surface
    x.beginPath()
    x.roundRect(p.x, p.y, p.larghezza, p.altezza, 4)
    x.fill()
    x.globalAlpha = 1
    x.fillStyle = c.label
    x.font = carattere(n.forte, corpo)
    x.fillText(n.nome, p.x + BORDO_X, p.y + p.altezza / 2 + corpo * .04)
  }
}
/** Attorno a chi si indica o si è scelto resta un alone; il nome lo scrive scriviNomi, con i colori del tema. */
function alone(x: CanvasRenderingContext2D, d: { x: number; y: number; size: number }) {
  x.save()
  x.fillStyle = c.surface
  x.shadowBlur = 8
  x.shadowColor = c.label
  x.beginPath()
  x.arc(d.x, d.y, d.size + 2, 0, 2 * Math.PI)
  x.fill()
  x.restore()
}

// ------------------------------------------------------------------ relazioni dichiarate sopra la co-presenza
/** Una coppia già citata insieme prende il colore del livello; una coppia legata senza essere citata insieme riceve
 *  un arco in più, senza peso (non tira i nodi nelle forze). Togliendo le relazioni la rete torna com'era. */
function applicaRelazioni() {
  if (!g) return
  opacitaRelazioni = Math.max(.35, opacitaPer(props.relazioni?.length ?? 0))
  const aggiunti: string[] = []
  g.forEachEdge((e, a) => { if (a.soloRelazione) aggiunti.push(e) })
  for (const e of aggiunti) g.dropEdge(e)
  g.updateEachEdgeAttributes((_e, a) => {
    if (!a.relazione) return a
    const { relazione: _r, inferita: _i, ...resto } = a
    return resto
  }, REINDICIZZA)
  for (const r of props.relazioni ?? []) {
    const ka = String(r.a), kb = String(r.b)
    if (ka === kb || !g.hasNode(ka) || !g.hasNode(kb)) continue
    const e = g.edge(ka, kb)
    if (e === undefined) g.addEdge(ka, kb, { weight: 0, size: 1, color: r.colore, relazione: r.colore, inferita: !!r.inferita, soloRelazione: true })
    else if (!g.getEdgeAttribute(e, 'relazione')) g.mergeEdgeAttributes(e, { relazione: r.colore, inferita: !!r.inferita })
  }
  segnaLegame()
}

// ------------------------------------------------------------------ costruzione
function costruisci() {
  fermaTutto()
  renderer?.kill()
  renderer = null
  if (!el.value) return
  salvaPosizioni()
  const prima = g
  g = new Graph({ type: 'undirected' })
  const n = props.run.nodes.length
  let mancanti = 0
  props.run.nodes.forEach(([id, label, menzioni, tipo, inferite], i) => {
    const key = String(id)
    const noto = posizioni.get(key)
    if (!noto) mancanti++
    const angle = (2 * Math.PI * i) / n                    // posizione iniziale deterministica
    g!.addNode(key, {
      label, nome: label, menzioni, tipo, inferite, comunita: props.run.measures[key]?.comunita ?? 0,
      x: noto?.x ?? Math.cos(angle), y: noto?.y ?? Math.sin(angle), size: 3, color: c.other,
    })
  })
  for (const [a, b, w] of props.run.edges) {
    const ka = String(a), kb = String(b)
    if (g.hasNode(ka) && g.hasNode(kb) && !g.hasEdge(ka, kb))
      g.addEdge(ka, kb, { weight: w, size: 1, color: c.edge })                 // lo spessore lo dà stile()
  }
  applicaRelazioni()
  nominaMorti()
  stile()
  // con la disposizione ferma i nodi noti non si muovono: niente forze, i nuovi accanto ai vicini o in un anello attorno
  const ferma = !!props.fissa && mancanti < g.order
  // nodi nuovi vicino ai loro vicini già disposti: la rete non «salta»
  if (mancanti && mancanti < g.order) {
    let r = 0
    posizioni.forEach(p => { r = Math.max(r, Math.abs(p.x), Math.abs(p.y)) })
    const scarto = ferma ? 0.03 * (r || 1) : 0.01
    g.forEachNode((nodo, a) => {
      if (posizioni.has(nodo)) return
      const noti = g!.neighbors(nodo).map(v => posizioni.get(v)).filter((p): p is { x: number; y: number } => !!p)
      if (noti.length) g!.mergeNodeAttributes(nodo, {
        x: noti.reduce((s, p) => s + p.x, 0) / noti.length + scarto * a.x, y: noti.reduce((s, p) => s + p.y, 0) / noti.length + scarto * a.y,
      })
      else if (ferma) g!.mergeNodeAttributes(nodo, { x: 1.15 * (r || 1) * a.x, y: 1.15 * (r || 1) * a.y })
    })
  }
  // rete grande vista per la prima volta: si parte dalle comunità raccolte in dischi invece che da un solo cerchio.
  // Le forze hanno meno da sciogliere e la figura si assesta prima, senza la fase «a cono» dei nodi in fila.
  if (mancanti === g.order && g.order > SUBITO) {
    const seme = semeComunita()
    g.updateEachNodeAttributes((n, a) => ({ ...a, ...seme[n] }))
  }
  if (mancanti && !ferma && g.order > 1 && g.order <= SUBITO) {
    forceAtlas2.assign(g, { iterations: 300, settings: impostazioniForze() })
  }
  try {
    renderer = new Sigma(g, el.value, {
      renderLabels: false, defaultDrawNodeHover: alone, zIndex: true,
      hideEdgesOnMove: g.size > MOLTI_ARCHI, nodeReducer, edgeReducer, enableEdgeEvents: g.size <= ARCHI_CLICCABILI,
    })
    senzaWebgl.value = false
  } catch {
    senzaWebgl.value = true                   // browser senza WebGL: il resto di Esplora funziona lo stesso
    return
  }
  collegaEventi(renderer)
  const r = renderer, tela = r.createCanvas('morti', { beforeLayer: 'labels', style: { pointerEvents: 'none' } })
  const nomi = r.createCanvas('nomi', { beforeLayer: 'hovers', style: { pointerEvents: 'none' } })
  r.on('afterRender', () => { cerchiaMorti(r, tela); scriviNomi(r, nomi) })
  if (mancanti && !ferma && g.order > 1 && g.order <= SUBITO) staccaNodi()
  salvaPosizioni()
  if (mancanti && !ferma && g.order > SUBITO) forze({ maxIter: 300, maxMs: 8000, poiDistanzia: true })
  else if (ferma && prima) avvicinaLegati(prima)
}
/** Accese le relazioni, chi stava ai margini si avvicina ai suoi parenti (REQ-UI-43): lasciati dov'erano, i loro legami
 *  attraversavano tutta la rete. La componente principale di prima resta ferma, così il disegno si riconosce. */
function avvicinaLegati(prima: Graph) {
  if (!g) return
  const fermi = new Set(principale(prima))
  const serve = g.someEdge((_e, _a, s, t) => prima.hasNode(s) && prima.hasNode(t) && !prima.hasEdge(s, t) && !(fermi.has(s) && fermi.has(t)))
  if (serve) forze({ maxIter: 400, maxMs: 6000, fermi })
}
/** I nodi della componente connessa più grande. */
function principale(rete: Graph): string[] {
  const visti = new Set<string>()
  let maggiore: string[] = []
  rete.forEachNode(n => {
    if (visti.has(n)) return
    visti.add(n)
    const parte = [n]
    for (let i = 0; i < parte.length; i++) rete.forEachNeighbor(parte[i], v => { if (!visti.has(v)) { visti.add(v); parte.push(v) } })
    if (parte.length > maggiore.length) maggiore = parte
  })
  return maggiore
}

// ------------------------------------------------------------------ con il dito (REQ-UI-58)
/** Quanto può essere lontano dal bordo di un nodo il tocco che lo sceglie: un nodo di pochi punti sotto un polpastrello non si centra. */
const TOLLERANZA_DITO = 16
type Tocco = { x: number; y: number; original?: Event }
const colDito = (e?: Tocco) => !!e?.original && 'touches' in e.original
/** Il nodo più vicino al dito, se è abbastanza vicino; tra quelli in secondo piano solo se non ce n'è un altro. */
function nodoVicino(r: Sigma, e: Tocco): string | null {
  let scelto: string | null = null, minima = Infinity
  g?.forEachNode((n, a) => {
    const p = r.graphToViewport({ x: a.x, y: a.y }), d = Math.hypot(p.x - e.x, p.y - e.y) - r.scaleSize(a.size)
    if (d > TOLLERANZA_DITO) return
    const costo = d + (attenuato(n) ? TOLLERANZA_DITO : 0)
    if (costo < minima) { minima = costo; scelto = n }
  })
  return scelto
}
/** Dove sta un nodo nella cornice della camera. Non da getNodeDisplayData: tra una scelta e il disegno seguente Sigma vi
 *  tiene le coordinate del grafo, non ancora ridotte alla cornice, e la camera finirebbe lontano dalla rete, su un riquadro vuoto. */
function nellaCornice(nodo: string) {
  if (!renderer || !g?.hasNode(nodo)) return null
  const { x, y } = g.getNodeAttributes(nodo)
  return renderer.viewportToFramedGraph(renderer.graphToViewport({ x, y }))
}
/** Porta un nodo nella parte del disegno che resta in vista, quando un foglio ne copre il fondo o il lato destro. */
function scopri(nodo: string, libero: { larghezza: number; altezza: number }) {
  const d = nellaCornice(nodo)
  if (!renderer || !d) return
  const cam = renderer.getCamera(), s = cam.getState(), margine = 28
  // se «inquadra» sta già portando il nodo al centro, si parte da dove arriverà
  const p = renderer.framedGraphToViewport(d, { cameraState: arrivo ?? s })
  const dx = p.x > libero.larghezza - margine ? p.x - libero.larghezza / 2 : p.x < margine ? p.x - libero.larghezza / 2 : 0
  const dy = p.y > libero.altezza - margine ? p.y - libero.altezza / 2 : p.y < margine ? p.y - libero.altezza / 2 : 0
  if (!dx && !dy) return
  const da = { ...s, ...arrivo }
  const a = renderer.viewportToFramedGraph({ x: 0, y: 0 }, { cameraState: da }), b = renderer.viewportToFramedGraph({ x: dx, y: dy }, { cameraState: da })
  void cam.animate({ ...da, x: da.x + b.x - a.x, y: da.y + b.y - a.y }, { duration: durata() })
}
/** Dove sta andando la vista mentre «inquadra» la muove. */
let arrivo: { x: number; y: number; ratio: number; angle: number } | null = null

function collegaEventi(r: Sigma) {
  const scegli = (node: string) => { daQui = node; emit('select', node) }
  r.on('clickNode', ({ node }) => scegli(node))
  // clic sullo sfondo, non dopo un trascinamento (Sigma non lo conta come clic): via la scelta
  r.on('clickStage', e => {
    const vicino = colDito(e?.event) ? nodoVicino(r, e.event) : null
    if (vicino) scegli(vicino)
    else emit('deselect')
  })
  // un legame: tipi, livelli, prove e certezza nel riquadro (REQ-ANA-17)
  r.on('clickEdge', ({ edge, event }) => {
    const vicino = colDito(event) ? nodoVicino(r, event) : null
    if (vicino) scegli(vicino)
    else if (g) emit('selectEdge', Number(g.source(edge)), Number(g.target(edge)))
  })
  r.on('enterEdge', () => { if (el.value) el.value.style.cursor = 'pointer' })
  r.on('leaveEdge', () => { if (el.value) el.value.style.cursor = '' })
  // il dito non «passa sopra»: senza questo, dopo uno spostamento la rete resterebbe spenta attorno al nodo di partenza
  r.on('enterNode', ({ node, event }) => { if (colDito(event)) return; sopra.value = node; preparaVicini(node); vicini = new Set(g?.neighbors(node) ?? []); r.refresh({ skipIndexation: true, schedule: true }) })
  r.on('leaveNode', () => {
    if (sopra.value === null) return                  // col dito nessun nodo era in primo piano: niente da ridisegnare
    sopra.value = null; preparaVicini(props.selected); vicini = new Set(); r.refresh({ skipIndexation: true, schedule: true })
  })
  // trascinare un nodo: la cornice resta ferma mentre lo si sposta
  r.on('downNode', ({ node, event }) => {
    // col dito si parte quasi sempre da sopra un nodo: muove la rete, e trascina il nodo solo se è quello già scelto
    if (colDito(event) && node !== props.selected) return
    fermaTutto()
    trascinato = node
    if (!r.getCustomBBox()) r.setCustomBBox(r.getBBox())
  })
  r.on('moveBody', ({ event }) => {
    if (!trascinato || !g) return
    const p = r.viewportToGraph(event)
    g.mergeNodeAttributes(trascinato, { x: p.x, y: p.y })
    event.preventSigmaDefault()
    event.original.preventDefault()
    event.original.stopPropagation()
  })
  const rilascia = () => {
    if (!trascinato) return
    trascinato = null
    r.setCustomBBox(null)
    salvaPosizioni()
  }
  /** Alzato il dito nessun nodo è più «sotto il puntatore»: senza dirlo a Sigma, il nome dell'ultimo toccato resterebbe sul disegno. */
  const alzaDito = (e?: { event?: Tocco }) => {
    if (colDito(e?.event)) r.getMouseCaptor?.().emit('mousemove', { ...e!.event, x: -1e4, y: -1e4 } as MouseCoords)
  }
  r.on('upNode', e => { rilascia(); alzaDito(e) })
  r.on('upStage', e => { rilascia(); alzaDito(e) })
}
let trascinato: string | null = null
const senzaWebgl = ref(false)
let daQui: string | null = null          // nodo scelto con un clic sul grafo: non serve inquadrarlo

// ------------------------------------------------------------------ ForceAtlas2 a fette
const inCorso = ref(false)
const iterazioni = ref(0)
let corsa: { fermo: boolean } | null = null
let timer: ReturnType<typeof setTimeout> | undefined
let annullaAnimazione: (() => void) | null = null
/** ForceAtlas2 in un Web Worker: il calcolo esce dal filo principale e la pagina resta pronta ai clic. */
let supervisore: {
  layout: FA2Layout; ombra: Graph; conta: () => void
  scadenza: ReturnType<typeof setTimeout>; disegno: ReturnType<typeof setInterval>
} | null = null
/** Ogni quanto il grafo disegnato riceve le posizioni calcolate dal worker. */
const OGNI_MS = 150

function impostazioniForze() {
  return { ...forceAtlas2.inferSettings(g!), edgeWeightInfluence: 1, barnesHutOptimize: g!.order > BARNES_HUT }
}
/** Generatore fissato: stessa rete, stessa figura. */
function generatore() {
  let seme = 42
  return () => { seme = (seme * 16807) % 2147483647; return (seme - 1) / 2147483646 }
}
/** Comunità (Louvain, dal server) in dischi con il circle packing: punto di partenza delle forze per le reti grandi. */
function semeComunita() {
  return circlepack(g!, { hierarchyAttributes: ['comunita'], rng: generatore() })
}
function copiaPosizioni(da: Graph) {
  if (!g) return
  g.updateEachNodeAttributes((n, a) => (da.hasNode(n) ? { ...a, x: da.getNodeAttribute(n, 'x'), y: da.getNodeAttribute(n, 'y') } : a))
}
function conWorker() {
  return typeof Worker !== 'undefined' && !!g && g.order > SUBITO
}
let bloccati = false
function fermaForze() {
  if (corsa) corsa.fermo = true
  corsa = null
  clearTimeout(timer)
  if (supervisore) {
    const s = supervisore
    supervisore = null
    s.layout.kill()
    s.ombra.off('eachNodeAttributesUpdated', s.conta)
    clearTimeout(s.scadenza)
    clearInterval(s.disegno)
    copiaPosizioni(s.ombra)                   // l'ultima figura calcolata
  }
  if (bloccati) { bloccati = false; g?.updateEachNodeAttributes((_n, a) => ({ ...a, fixed: false })) }
  if (senzaArchi.value) { senzaArchi.value = false; renderer?.refresh() }
  if (inCorso.value) salvaPosizioni()
  inCorso.value = false
}
function fermaTutto() {
  fermaForze()
  annullaAnimazione?.()
  annullaAnimazione = null
}
/** Fette di circa 12 ms tra un disegno e l'altro: la pagina resta reattiva anche con migliaia di nodi. */
function forze({ maxIter = Infinity, maxMs = 30000, fermi = null as Set<string> | null, poiDistanzia = false } = {}) {
  fermaTutto()
  if (!g || g.order < 2) return
  // «fixed» è letto dalle forze: quei nodi attirano gli altri ma non si spostano
  if (fermi) { bloccati = true; g.updateEachNodeAttributes((n, a) => ({ ...a, fixed: fermi.has(n) })) }
  const questa = { fermo: false }
  const fine = () => { fermaForze(); if (poiDistanzia) allarga() }
  corsa = questa
  inCorso.value = true
  iterazioni.value = 0
  const settings = impostazioniForze()
  const inizio = performance.now()
  senzaArchi.value = g.size > MOLTI_ARCHI
  // Sigma rielabora i legami solo quando cambiano: il riduttore va riapplicato a tutti adesso
  if (senzaArchi.value) renderer?.refresh()
  if (conWorker()) {
    // Il worker fa un'iterazione per messaggio e riscrive tutte le posizioni: su una copia, non sul grafo disegnato,
    // altrimenti Sigma rielaborerebbe tutti i legami a ogni iterazione. Il disegno si aggiorna ogni OGNI_MS.
    const ombra = g.copy()
    const layout = new FA2Layout(ombra, { settings })
    let fatte = 0
    // Fermare dopo il messaggio del worker, non dentro: kill() azzera le matrici che il supervisore usa subito dopo
    const conta = () => {
      if (++fatte !== maxIter) return
      iterazioni.value = fatte
      setTimeout(() => { if (supervisore?.layout === layout) fine() }, 0)
    }
    ombra.on('eachNodeAttributesUpdated', conta)
    supervisore = {
      layout, ombra, conta,
      scadenza: setTimeout(fine, maxMs),
      disegno: setInterval(() => { iterazioni.value = fatte; copiaPosizioni(ombra) }, OGNI_MS),
    }
    layout.start()
    return
  }
  let k = 1
  const passo = () => {
    if (questa.fermo || !g) return
    const t0 = performance.now()
    forceAtlas2.assign(g, { iterations: k, settings })
    iterazioni.value += k
    const dt = performance.now() - t0
    k = Math.max(1, Math.min(50, dt > 0 ? Math.round((k * 12) / dt) : k * 2))
    if (iterazioni.value >= maxIter || performance.now() - inizio >= maxMs) return fine()
    timer = setTimeout(passo, 0)
  }
  timer = setTimeout(passo, 0)
}
function daCapo() {
  if (!g) return
  const n = g.order
  let i = 0
  if (n > SUBITO) {
    fermaTutto()
    const seme = semeComunita()
    g.updateEachNodeAttributes((nodo, a) => ({ ...a, ...seme[nodo] }))
  } else {
    g.updateEachNodeAttributes((_n, a) => { const t = (2 * Math.PI * i++) / n; return { ...a, x: Math.cos(t), y: Math.sin(t) } })
  }
  forze({ maxIter: Math.max(300, Math.min(2000, n)), poiDistanzia: n > SUBITO })
}

// ------------------------------------------------------------------ disposizioni con animazione
const riduciMovimento = () => { try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches } catch { return false } }
function estensione() {
  let e = 0
  g?.forEachNode((_n, a) => { e = Math.max(e, Math.abs(a.x), Math.abs(a.y)) })
  return e || 1
}
function anima(target: Record<string, { x: number; y: number }>) {
  if (!g) return
  if (riduciMovimento()) {
    g.updateEachNodeAttributes((n, a) => ({ ...a, ...target[n] }))
    salvaPosizioni()
    return
  }
  annullaAnimazione = animateNodes(g, target, { duration: 600, easing: 'quadraticInOut' }, () => { annullaAnimazione = null; salvaPosizioni() })
}
/** Cerchio con i nodi della stessa comunità contigui e, dentro, i più grandi per primi: meno incroci tra comunità. */
function cerchio() {
  if (!g) return
  fermaTutto()
  const r = estensione()
  const nodi = g.mapNodes((n, a) => ({ n, c: Number(a.comunita) || 0, s: Number(a.size) || 0 }))
    .sort((x, y) => x.c - y.c || y.s - x.s)
  const target: Record<string, { x: number; y: number }> = {}
  nodi.forEach(({ n }, i) => { const t = (2 * Math.PI * i) / nodi.length; target[n] = { x: r * Math.cos(t), y: r * Math.sin(t) } })
  anima(target)
}
/** Comunità come cerchi annidati (circle packing): ogni comunità raccolta in un disco. */
function comunita() {
  if (!g) return
  fermaTutto()
  const r = estensione()
  const target = semeComunita()
  // alla stessa scala della figura attuale: ripetere il comando non la allarga
  const e = Object.values(target).reduce((m, p) => Math.max(m, Math.abs(p.x), Math.abs(p.y)), 1e-9)
  for (const p of Object.values(target)) { p.x *= r / e; p.y *= r / e }
  anima(target)
}
/** Le posizioni senza sovrapposizioni sullo schermo, spostando i nodi il meno possibile. */
function staccate(r: Sigma, margin: number) {
  return noverlap(g!, {
    maxIterations: 150, settings: { ratio: 1.15, margin },
    inputReducer: (n, a) => { const p = r.graphToViewport(a); return { x: p.x, y: p.y, size: r.getNodeDisplayData(n)?.size ?? a.size ?? 1 } },
    outputReducer: (_n, a) => { const p = r.viewportToGraph(a); return { x: p.x, y: p.y } },
  })
}
function distanzia() {
  if (!g || !renderer) return
  fermaTutto()
  anima(staccate(renderer, 2))
}
/** Rete grande appena disposta (REQ-UI-62): il centro si allarga e i nodi che si coprono si scostano. Il calcolo va a fette,
 *  su una copia senza legami, e si ferma comunque dopo DISTANZIA_MS; poi i nodi scivolano al loro posto. */
const DISTANZIA_FETTA = 8, DISTANZIA_FETTE = 8, DISTANZIA_MS = 1500
/** Parte del disegno che i nodi staccati possono riempire. */
const PIENO = .3
function allarga() {
  if (!g || !el.value) return
  const punti: Record<string, { x: number; y: number }> = {}
  g.forEachNode((n, a) => { punti[n] = { x: a.x, y: a.y } })
  const larghi = allargaCentro(punti, principale(g))
  // quanti pixel vale un'unità del disegno con la rete intera in vista: le grandezze dei nodi sono in pixel
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity
  for (const p of Object.values(larghi)) { x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y) }
  const margine = 60
  const scala = Math.min(((el.value.clientWidth || LARGHEZZA) - margine) / (x1 - x0 || 1), ((el.value.clientHeight || ALTEZZA) - margine) / (y1 - y0 || 1))
  // dove lo spazio non basta, come sul telefono, i nodi si scostano solo in parte: staccarli tutti cancellerebbe la forma
  let occupato = 0
  g.forEachNode((_n, a) => { occupato += Math.PI * a.size ** 2 })
  const quota = Math.min(1, Math.sqrt(PIENO * Math.PI * (Math.min(x1 - x0, y1 - y0) * scala / 2) ** 2 / (occupato || 1)))
  const copia = new Graph()
  g.forEachNode((n, a) => { copia.addNode(n, { x: larghi[n].x * scala, y: larghi[n].y * scala, size: a.size * quota }) })
  const inizio = performance.now()
  let fette = 0
  const passo = () => {
    noverlap.assign(copia, { maxIterations: DISTANZIA_FETTA, settings: { ratio: 1, margin: quota } })
    if (++fette < DISTANZIA_FETTE && performance.now() - inizio < DISTANZIA_MS) { timer = setTimeout(passo, 0); return }
    const target: Record<string, { x: number; y: number }> = {}
    copia.forEachNode((n, a) => { target[n] = { x: a.x / scala, y: a.y / scala } })
    anima(target)
  }
  timer = setTimeout(passo, 0)                  // fermaForze lo annulla, come le forze
}
/** Rete piccola appena disposta: i nodi troppo vicini si staccano subito, così tra loro si vedono i legami. */
function staccaNodi() {
  if (!g || !renderer) return
  const p = staccate(renderer, 6)
  g.updateEachNodeAttributes((n, a) => ({ ...a, ...p[n] }))
}

// ------------------------------------------------------------------ vista: zoom, inquadratura, schermo intero, ricerca
const durata = () => (riduciMovimento() ? 0 : 300)
function zoomAvanti() { renderer?.getCamera().animatedZoom({ duration: durata() }) }
function zoomIndietro() { renderer?.getCamera().animatedUnzoom({ duration: durata() }) }
function adatta() { renderer?.getCamera().animatedReset({ duration: durata() }) }
function sposta(dx: number, dy: number) {
  const cam = renderer?.getCamera()
  if (!cam) return
  const s = cam.getState()
  cam.animate({ x: s.x + dx * s.ratio, y: s.y + dy * s.ratio }, { duration: durata() / 2 })
}
function inquadra(nodo: string) {
  const d = nellaCornice(nodo)
  if (!d) return
  const cam = renderer!.getCamera(), s = cam.getState()
  const verso = arrivo = { x: d.x, y: d.y, ratio: Math.min(s.ratio, 0.35), angle: s.angle }
  void Promise.resolve(cam.animate(verso, { duration: durata() * 2 })).then(() => { if (arrivo === verso) arrivo = null })
}
const schermoIntero = ref(false)
async function alternaSchermo() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await wrap.value?.requestFullscreen()
  } catch { /* il browser può rifiutare: la vista resta com'è */ }
}
function suSchermo() {
  schermoIntero.value = document.fullscreenElement === wrap.value
  renderer?.resize()
  renderer?.refresh()
}
function tasti(e: KeyboardEvent) {
  const passo = 0.1
  const azioni: Record<string, () => void> = {
    '+': zoomAvanti, '=': zoomAvanti, '-': zoomIndietro, '0': adatta, Escape: () => emit('deselect'),
    ArrowLeft: () => sposta(-passo, 0), ArrowRight: () => sposta(passo, 0), ArrowUp: () => sposta(0, passo), ArrowDown: () => sposta(0, -passo),
  }
  const f = azioni[e.key]
  if (f) { e.preventDefault(); f() }
}

/** Il menu delle disposizioni si chiude dopo la scelta, o quando se ne esce. */
const menu = ref<HTMLElement | null>(null)
function chiudiMenu() { menu.value?.removeAttribute('open') }
function lasciaMenu(e: FocusEvent) { if (e.relatedTarget && !menu.value?.contains(e.relatedTarget as Node)) chiudiMenu() }

const cerca = ref('')
const trovato = ref<string | null>(null)
watch(cerca, () => { trovato.value = null })
const etichette = computed(() => [...new Set(props.run.nodes.map(n => n[1]))].sort((a, b) => a.localeCompare(b, LOCALE)).slice(0, 5000))
function trova() {
  const t = cerca.value.trim().toLowerCase()
  trovato.value = null
  if (!t || !g) return
  const esatto = props.run.nodes.find(n => n[1].toLowerCase() === t)
  const nodo = esatto ?? props.run.nodes.find(n => n[1].toLowerCase().includes(t))
  if (!nodo) { trovato.value = 'nessuno'; emit('nonTrovato', cerca.value.trim()); return }
  const key = String(nodo[0])
  daQui = key
  emit('select', key)
  inquadra(key)
}

// ------------------------------------------------------------------ ciclo di vita
// Sigma si accorge da sé solo della finestra: qui cambia anche il riquadro (pannelli chiusi, tutta pagina, mappa accanto)
let osserva: ResizeObserver | null = null
let ridisegno: ReturnType<typeof setTimeout> | undefined
function riquadroCambiato() {
  clearTimeout(ridisegno)
  ridisegno = setTimeout(() => { if (!renderer || !el.value?.clientWidth) return; renderer.resize(); stile() }, 60)
}
onMounted(() => {
  costruisci()
  if (typeof ResizeObserver !== 'undefined' && el.value) { osserva = new ResizeObserver(riquadroCambiato); osserva.observe(el.value) }
  document.addEventListener('fullscreenchange', suSchermo)
  // un carattere arrivato dopo il primo disegno cambia la larghezza dei nomi
  void document.fonts?.ready.then(() => { larghezze = new Map(); renderer?.refresh({ schedule: true, skipIndexation: true }) })
})
// rete e relazioni cambiano spesso insieme (livelli accesi o spenti): con una rete nuova si ricostruisce tutto, relazioni
// comprese; aggiungerle prima al grafo vecchio farebbe ridisegnare a Sigma archi che non ci sono più
watch([() => props.run, () => props.relazioni], ([run], [prima]) => {
  if (run !== prima) costruisci()
  else { applicaRelazioni(); renderer?.refresh() }
})
watch(() => [props.sizeBy, props.colorBy, tema.value, props.primi, props.ponti, props.valori], stile, { deep: true })
watch(() => props.morti, () => { nominaMorti(); renderer?.refresh() })
// una scelta cambia insieme nodo, legame e nodi accesi: un solo passaggio per tutti (REQ-ANA-22)
watch(() => [props.focus, props.accesi, props.anelli, props.selected, props.legame], () => { segnaLegame(); evidenzia() }, { deep: true })
watch(() => props.selected, s => {
  if (s && s !== daQui) inquadra(s)                 // scelto dalla tabella o dal riquadro: lo si porta al centro
  daQui = null
})
onBeforeUnmount(() => {
  osserva?.disconnect()
  clearTimeout(ridisegno)
  fermaTutto()
  renderer?.kill()
  document.removeEventListener('fullscreenchange', suSchermo)
})
defineExpose({ forze, fermaForze, daCapo, cerchio, comunita, distanzia, adatta, posizioni, scopri })
</script>

<template>
  <div ref="wrap" class="grafo-wrap" :class="{ pieno: schermoIntero, riempi }">
    <div class="barra" role="toolbar" :aria-label="tr('Comandi del grafo')">
      <span class="gruppo zoom" role="group" :aria-label="tr('Vista')">
        <button type="button" class="secondary icona" :title="tr('Avvicina (+)')" :aria-label="tr('Avvicina')" @click="zoomAvanti">+</button>
        <button type="button" class="secondary icona" :title="tr('Allontana (−)')" :aria-label="tr('Allontana')" @click="zoomIndietro">−</button>
        <button type="button" class="secondary" :title="tr('Tutta la rete nella cornice (0)')" @click="adatta">{{ tr('Adatta') }}</button>
        <button v-if="!senzaSchermo" type="button" class="secondary" :aria-pressed="schermoIntero" @click="alternaSchermo">{{ schermoIntero ? tr('Esci dallo schermo intero') : tr('Schermo intero') }}</button>
      </span>
      <!-- nella vista piena le disposizioni stanno in un menu: la barra resta su una riga e l'altezza va al grafo -->
      <button v-if="riempi && inCorso" type="button" class="ferma" @click="fermaForze">{{ tr('Ferma ({iterazioni})', { iterazioni }) }}</button>
      <component :is="riempi ? 'details' : 'span'" ref="menu" class="disposizioni" @focusout="lasciaMenu">
        <summary v-if="riempi" :title="tr('Riposiziona i nodi della rete')">{{ tr('Disposizione') }}</summary>
        <span class="gruppo" role="group" :aria-label="tr('Disposizione')" @click="chiudiMenu">
          <button v-if="!inCorso" type="button" class="secondary" :title="tr('Continua la disposizione a forze (ForceAtlas2) dalle posizioni attuali')" @click="forze()">{{ tr('Forze') }}</button>
          <button v-else-if="!riempi" type="button" class="ferma" @click="fermaForze">{{ tr('Ferma ({iterazioni})', { iterazioni }) }}</button>
          <button type="button" class="secondary" :title="tr('Ricomincia la disposizione a forze da zero')" @click="daCapo">{{ tr('Da capo') }}</button>
          <button type="button" class="secondary" :title="tr('Nodi in cerchio, raggruppati per comunità')" @click="cerchio">{{ tr('Cerchio') }}</button>
          <button type="button" class="secondary" :title="tr('Ogni comunità raccolta in un disco')" @click="comunita">{{ tr('Comunità') }}</button>
          <button type="button" class="secondary" :title="tr('Allarga i nodi sovrapposti')" @click="distanzia">{{ tr('Distanzia') }}</button>
        </span>
      </component>
      <form class="gruppo cerca" role="search" @submit.prevent="trova">
        <input v-model="cerca" type="search" list="grafo-etichette" :placeholder="tr('trova un nodo')" :aria-label="tr('Trova un nodo nel grafo')" />
        <datalist id="grafo-etichette"><option v-for="l in etichette" :key="l" :value="l" /></datalist>
        <button type="submit" class="secondary">{{ tr('Trova') }}</button>
        <small v-if="trovato === 'nessuno' && !$slots.trovati" class="muted">{{ tr('nessun nodo con questo nome') }}</small>
      </form>
      <details v-if="riempi" class="come">
        <summary :title="tr('Come si muove il grafo')" :aria-label="tr('Come si muove il grafo')"><CircleHelp :size="16" aria-hidden="true" /></summary>
        <p class="aiuto">{{ tocco ? COME_SI_USA_COL_DITO : COME_SI_USA }}</p>
      </details>
    </div>
    <!-- chi non è tra i nodi disegnati: la vista che usa il grafo può cercarlo nell'ambito -->
    <slot v-if="trovato === 'nessuno'" name="trovati" :testo="cerca" />
    <p v-if="senzaWebgl" class="avviso-webgl">{{ tr('Questo browser non può disegnare il grafo (manca WebGL, o è disattivato). Misure, «In evidenza», linea del tempo e mappa restano disponibili qui sotto.') }}</p>
    <div class="tela">
      <div ref="el" class="grafo-canvas" tabindex="0" :aria-label="tr('Grafo della rete: frecce per spostare, + e − per lo zoom, 0 per adattare')" @keydown="tasti"></div>
      <!-- ciò che sta sul disegno, come la legenda dei legami -->
      <slot name="sopra" />
    </div>
    <p v-if="!riempi || inCorso" class="aiuto muted"><template v-if="!riempi">{{ COME_SI_USA }}</template><template v-if="inCorso">{{ ` ${tr('Disposizione in corso: puoi fermarla quando la figura ti basta.')}` }}<template v-if="senzaArchi">{{ ` ${tr('Intanto si vedono solo i nodi: i legami ricompaiono quando si ferma.')}` }}</template></template></p>
  </div>
</template>

<style scoped>
.grafo-wrap { display: flex; flex-direction: column; gap: .4rem; min-width: 0; }
.grafo-wrap.pieno { background: var(--bg, #fff); padding: .6rem; }
.barra { display: flex; flex-wrap: wrap; gap: .4rem .9rem; align-items: center; }
.gruppo { display: inline-flex; flex-wrap: wrap; gap: .25rem; align-items: center; }
.barra button { font-size: .8rem; padding: .2rem .55rem; }
.barra .icona { min-width: 2rem; font-weight: 600; }
.barra .ferma { font-size: .8rem; padding: .2rem .55rem; }
.cerca input { width: 12rem; font-size: .85rem; }
.grafo-canvas { height: clamp(320px, 62vh, 560px); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); touch-action: none; }
.grafo-canvas:focus-visible { outline: 2px solid var(--accent, #7a2e1d); outline-offset: 2px; }
.tela { position: relative; display: flex; flex-direction: column; min-width: 0; }
.pieno .tela { flex: 1; min-height: 0; }
.pieno .grafo-canvas { height: auto; flex: 1; }
.pieno { height: 100vh; }
.aiuto { font-size: .78rem; margin: 0; }
/* a tutto schermo: il riquadro prende l'altezza che resta, e l'aiuto si apre dal «?» sopra il grafo */
.riempi { height: 100%; min-height: 0; }
.riempi .tela { flex: 1 1 auto; min-height: 0; }
.riempi .grafo-canvas { flex: 1 1 auto; height: auto; min-height: 0; }
.riempi .barra { flex-wrap: wrap; row-gap: .3rem; }  /* una riga sola se ci sta; accanto alla mappa va a capo invece di finirle sotto */
.riempi .gruppo:not(.cerca) { flex: none; flex-wrap: nowrap; }
.riempi .cerca { flex: 1 1 9rem; min-width: min(9rem, 100%); flex-wrap: nowrap; }
.riempi .cerca input { width: auto; flex: 1 1 8rem; min-width: 5rem; }
.riempi.pieno { height: 100vh; }
.riempi { position: relative; gap: .25rem; }
.riempi .barra { flex-wrap: nowrap; gap: .4rem; }
/* i comandi dello zoom stanno sul grafo, come sulla mappa accanto */
.riempi .zoom { position: absolute; z-index: 3; left: .5rem; bottom: .5rem; flex-direction: column; align-items: flex-start; }
.riempi .zoom button { background: var(--surface); color: var(--ink); border: 1px solid var(--line); min-height: 0; }
.riempi .cerca input, .riempi .cerca button { min-height: 0; padding: .2rem .5rem; font-size: .8rem; }
.riempi .cerca .muted { white-space: nowrap; }
.disposizioni { position: relative; }
.riempi .disposizioni summary { list-style: none; cursor: pointer; font-size: .8rem; padding: .2rem .55rem; border: 1px solid var(--line); border-radius: var(--radius); white-space: nowrap; }
.riempi .disposizioni summary::-webkit-details-marker { display: none; }
.riempi .disposizioni summary::after { content: ' ▾'; color: var(--muted); }
.riempi .disposizioni .gruppo { position: absolute; z-index: 6; top: calc(100% + .2rem); left: 0; flex-direction: column; align-items: stretch; padding: .3rem;
  background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); box-shadow: 0 4px 16px rgb(0 0 0 / .15); }
.come { position: relative; margin-left: auto; }
.come summary { list-style: none; cursor: pointer; display: inline-flex; padding: .2rem; color: var(--muted); border-radius: 4px; }
.come summary::-webkit-details-marker { display: none; }
.come summary:hover, .come[open] summary { color: var(--ink); background: var(--highlight); }
.come .aiuto { position: absolute; right: 0; top: 100%; z-index: 5; width: min(26rem, 80vw); background: var(--surface); color: var(--ink);
  border: 1px solid var(--line); border-radius: var(--radius); padding: .5rem .7rem; box-shadow: 0 4px 16px rgb(0 0 0 / .12); }
/* col dito: comandi grandi quanto un polpastrello (WCAG 2.2, 2.5.8), senza togliere altezza al disegno */
@media (pointer: coarse) {
  .riempi .zoom button, .riempi .cerca input, .riempi .cerca button { min-height: 40px; }
  .riempi .zoom .icona { min-width: 40px; }
  .come summary, .riempi .disposizioni summary { min-height: 40px; min-width: 40px; display: inline-flex; align-items: center; justify-content: center; }
}
.avviso-webgl { background: var(--warn-bg); color: var(--warn); border-radius: 4px; padding: .4rem .6rem; font-size: .85rem; margin: 0; }
</style>
