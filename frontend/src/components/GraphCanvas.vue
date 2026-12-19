<!-- Disegno della rete con Sigma.js (WebGL, adatto a reti grandi) e comandi per muoverla (REQ-ANA-02, REQ-ANA-13).
     Il grafo resta lo stesso finché non cambia la rete: dimensione, colore, tema e nodo scelto aggiornano solo gli
     attributi, senza ricalcolare la disposizione. Le posizioni si ricordano per nodo, così filtrare o passare a una rete
     vicina conserva la «mappa mentale» (Misue et al. 1995). ForceAtlas2 (Jacomy et al. 2014) gira in un Web Worker (o a fette brevi), senza
     bloccare la pagina, e si può fermare; le altre disposizioni (cerchio per comunità, comunità annidate, distanziamento)
     arrivano con un'animazione. Un clic sullo sfondo (o Esc) toglie la scelta. Le relazioni dichiarate dalle fonti (parentele,
     uffici, signorie) hanno il colore del loro livello, a tinta piena se dichiarate o convalidate, chiara se inferite; un
     clic su un legame lo sceglie (REQ-ANA-17). Con «fissa» i nodi già disposti restano dove sono: accendere o spegnere un
     livello si confronta sullo stesso disegno. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Graph from 'graphology'
import Sigma from 'sigma'
import { animateNodes } from 'sigma/utils'
import forceAtlas2 from 'graphology-layout-forceatlas2'
import FA2Layout from 'graphology-layout-forceatlas2/worker'
import circlepack from 'graphology-layout/circlepack'
import noverlap from 'graphology-layout-noverlap'
import { CircleHelp } from 'lucide-vue-next'
import type { GraphData } from '../api'
import { cssVar, tema } from '../tema'

const props = defineProps<{
  run: GraphData; sizeBy: string; colorBy: string; focus?: number | number[] | null; selected?: string | null
  /** nodi da tenere accesi (gli altri si attenuano): vicini del nodo scelto, persone di un luogo scelto sulla mappa */
  accesi?: number[] | null
  /** connessione comune: chi compare con tutte le persone scelte (REQ-ANA-25) */
  anelli?: number[] | null
  /** con colorBy «evidenza»: i nodi che la domanda mette in risalto */
  primi?: number[] | null
  /** modalità base: niente comandi di disposizione (Shneiderman 2003, interfaccia a strati) */
  semplice?: boolean
  /** relazioni dichiarate da disegnare sopra la co-presenza, con il colore del loro livello; «inferita» a tinta chiara */
  relazioni?: { a: number; b: number; colore: string; inferita?: boolean }[] | null
  /** la disposizione resta ferma: niente forze se i nodi sono già noti, i nuovi accanto ai vicini (REQ-ANA-17) */
  fissa?: boolean
  /** il legame scelto, in risalto */
  legame?: [number, number] | null
  /** riempie l'altezza che gli dà la vista (Esplora a tutto schermo): l'aiuto passa in un pulsante «?» */
  riempi?: boolean
}>()
const COME_SI_USA = 'Trascina un nodo per spostarlo, lo sfondo per muovere la rete; rotella o pizzico per lo zoom. '
  + 'Passando sopra un nodo restano in vista i suoi legami; un clic su un legame ne mostra tipi e prove; un clic sullo sfondo, o Esc, toglie la scelta.'
const emit = defineEmits<{ select: [id: string]; deselect: []; nonTrovato: [testo: string]; selectEdge: [a: number, b: number] }>()
const wrap = ref<HTMLDivElement | null>(null)
const el = ref<HTMLDivElement | null>(null)
let renderer: Sigma | null = null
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
    rubric: cssVar('--rubric', '#b0391d'), accent: cssVar('--accent', '#23448c'),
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
  // reduce e non Math.max(...): con decine di migliaia di nodi lo spread supera i limiti della pila
  const primi = new Set((props.primi ?? []).map(String))
  const max = props.run.nodes.reduce((m, [id]) => Math.max(m, props.run.measures[String(id)]?.[props.sizeBy] ?? 0), 1e-9)
  g.updateEachNodeAttributes((n, a) => {
    const m = props.run.measures[n] ?? {}
    return {
      ...a,
      size: 3 + 14 * Math.sqrt((m[props.sizeBy] ?? 0) / max),
      color: props.colorBy === 'tipo' ? c.kind[a.tipo] ?? c.other
        : props.colorBy === 'inferenze' ? (a.inferite ? c.inferred : c.muted)
        : props.colorBy === 'evidenza' ? (primi.has(n) ? c.rubric : c.other)
        : c.palette[(m.comunita ?? 0) % c.palette.length],
    }
  })
  g.updateEachEdgeAttributes((_e, a) => ({ ...a, color: c.edge }))
  evidenzia()
  renderer?.setSetting('labelColor', { color: c.label })
}
/** Le persone della rete ego e il nodo scelto hanno sempre l'etichetta. */
function evidenzia() {
  if (!g) return
  const fuoco = new Set(([] as number[]).concat(props.focus ?? [], props.anelli ?? []).map(String))
  accesi = props.accesi ? new Set(props.accesi.map(String)) : null
  anelli = new Set((props.anelli ?? []).map(String))
  g.updateEachNodeAttributes((n, a) => {
    const segnato = fuoco.has(n) || n === props.selected
    const { forceLabel: _f, highlighted: _h, ...resto } = a
    return segnato ? { ...resto, forceLabel: true, highlighted: true } : resto
  })
  renderer?.refresh()
}

// ------------------------------------------------------------------ sopra un nodo: i suoi vicini
const sopra = ref<string | null>(null)
let vicini = new Set<string>()
/** Reti con molti legami: mentre le forze girano si disegnano solo i nodi (come nello spostamento della vista).
 *  Disegnare decine di migliaia di legami a ogni passo occupa il filo principale e rallenta anche il worker. */
const senzaArchi = ref(false)
let accesi: Set<string> | null = null
let anelli = new Set<string>()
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
  if (sopra.value) return g.hasExtremity(e, sopra.value) ? { ...a, size: Math.max(Number(a.size), 1.5) } : { ...a, hidden: true }
  if (a.relazione) {                       // con un nodo o un legame scelto restano solo le relazioni dei suoi nodi
    if (scelto && props.legame && !g.hasExtremity(e, String(props.legame[0])) && !g.hasExtremity(e, String(props.legame[1]))) return { ...a, hidden: true }
    if (props.selected && g.hasNode(props.selected) && !g.hasExtremity(e, props.selected)) return { ...a, hidden: true }
    return a.inferita ? { ...a, color: chiaro(String(a.relazione)), size: Math.max(Number(a.size), 1.6), zIndex: 1 }
      : { ...a, color: a.relazione, size: Math.max(Number(a.size), 2.5), zIndex: 2 }
  }
  if (accesi && !(accesi.has(g.source(e)) && accesi.has(g.target(e)))) return { ...a, hidden: true }
  return a
}

/** Il colore del livello a tinta chiara, per le relazioni inferite e non ancora riviste. */
function chiaro(colore: string) {
  const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(colore.trim())
  return m ? `rgba(${parseInt(m[1], 16)},${parseInt(m[2], 16)},${parseInt(m[3], 16)},0.45)` : colore
}
/** L'arco del legame scelto, se è nel grafo. */
let scelto: string | null = null
function segnaLegame() {
  const l = props.legame
  scelto = l && g && g.hasNode(String(l[0])) && g.hasNode(String(l[1])) ? g.edge(String(l[0]), String(l[1])) ?? null : null
}

// ------------------------------------------------------------------ relazioni dichiarate sopra la co-presenza
/** Una coppia già citata insieme prende il colore del livello; una coppia legata senza essere citata insieme riceve
 *  un arco in più, senza peso (non tira i nodi nelle forze). Togliendo le relazioni la rete torna com'era. */
function applicaRelazioni() {
  if (!g) return
  const aggiunti: string[] = []
  g.forEachEdge((e, a) => { if (a.soloRelazione) aggiunti.push(e) })
  for (const e of aggiunti) g.dropEdge(e)
  g.updateEachEdgeAttributes((_e, a) => {
    if (!a.relazione) return a
    const { relazione: _r, inferita: _i, ...resto } = a
    return resto
  })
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
  g = new Graph({ type: 'undirected' })
  const n = props.run.nodes.length
  let mancanti = 0
  props.run.nodes.forEach(([id, label, menzioni, tipo, inferite], i) => {
    const key = String(id)
    const noto = posizioni.get(key)
    if (!noto) mancanti++
    const angle = (2 * Math.PI * i) / n                    // posizione iniziale deterministica
    g!.addNode(key, {
      label, menzioni, tipo, inferite, comunita: props.run.measures[key]?.comunita ?? 0,
      x: noto?.x ?? Math.cos(angle), y: noto?.y ?? Math.sin(angle), size: 3, color: c.other,
    })
  })
  for (const [a, b, w] of props.run.edges) {
    const ka = String(a), kb = String(b)
    if (g.hasNode(ka) && g.hasNode(kb) && !g.hasEdge(ka, kb))
      g.addEdge(ka, kb, { weight: w, size: Math.max(0.5, Math.min(1 + Math.log2(w), 6)), color: c.edge })  // pesi aoristici anche < 1
  }
  applicaRelazioni()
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
      labelRenderedSizeThreshold: 8, labelFont: c.font, labelColor: { color: c.label }, zIndex: true,
      hideEdgesOnMove: g.size > MOLTI_ARCHI, nodeReducer, edgeReducer, enableEdgeEvents: g.size <= ARCHI_CLICCABILI,
    })
    senzaWebgl.value = false
  } catch {
    senzaWebgl.value = true                   // browser senza WebGL: il resto di Esplora funziona lo stesso
    return
  }
  collegaEventi(renderer)
  salvaPosizioni()
  if (mancanti && !ferma && g.order > SUBITO) forze({ maxIter: 300, maxMs: 8000 })
}

function collegaEventi(r: Sigma) {
  r.on('clickNode', ({ node }) => { daQui = node; emit('select', node) })
  // clic sullo sfondo, non dopo un trascinamento (Sigma non lo conta come clic): via la scelta
  r.on('clickStage', () => emit('deselect'))
  // un legame: tipi, livelli, prove e certezza nel riquadro (REQ-ANA-17)
  r.on('clickEdge', ({ edge }) => { if (g) emit('selectEdge', Number(g.source(edge)), Number(g.target(edge))) })
  r.on('enterEdge', () => { if (el.value) el.value.style.cursor = 'pointer' })
  r.on('leaveEdge', () => { if (el.value) el.value.style.cursor = '' })
  r.on('enterNode', ({ node }) => { sopra.value = node; vicini = new Set(g?.neighbors(node) ?? []); r.refresh({ skipIndexation: true }) })
  r.on('leaveNode', () => { sopra.value = null; vicini = new Set(); r.refresh({ skipIndexation: true }) })
  // trascinare un nodo: la cornice resta ferma mentre lo si sposta
  r.on('downNode', ({ node }) => {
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
  r.on('upNode', rilascia)
  r.on('upStage', rilascia)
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
function forze({ maxIter = Infinity, maxMs = 30000 } = {}) {
  fermaTutto()
  if (!g || g.order < 2) return
  const questa = { fermo: false }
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
      setTimeout(() => { if (supervisore?.layout === layout) fermaForze() }, 0)
    }
    ombra.on('eachNodeAttributesUpdated', conta)
    supervisore = {
      layout, ombra, conta,
      scadenza: setTimeout(fermaForze, maxMs),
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
    if (iterazioni.value >= maxIter || performance.now() - inizio >= maxMs) return fermaForze()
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
  forze({ maxIter: Math.max(300, Math.min(2000, n)) })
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
/** Allarga i nodi che si sovrappongono sullo schermo, spostandoli il meno possibile. */
function distanzia() {
  if (!g || !renderer) return
  fermaTutto()
  const r = renderer
  anima(noverlap(g, {
    maxIterations: 150, settings: { ratio: 1.15, margin: 2 },
    inputReducer: (n, a) => { const p = r.graphToViewport(a); return { x: p.x, y: p.y, size: r.getNodeDisplayData(n)?.size ?? a.size ?? 1 } },
    outputReducer: (_n, a) => { const p = r.viewportToGraph(a); return { x: p.x, y: p.y } },
  }))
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
  const d = renderer?.getNodeDisplayData(nodo)
  if (!d) return
  renderer!.getCamera().animate({ x: d.x, y: d.y, ratio: Math.min(renderer!.getCamera().getState().ratio, 0.35) }, { duration: durata() * 2 })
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

const cerca = ref('')
const trovato = ref<string | null>(null)
watch(cerca, () => { trovato.value = null })
const etichette = computed(() => [...new Set(props.run.nodes.map(n => n[1]))].sort((a, b) => a.localeCompare(b, 'it')).slice(0, 5000))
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
onMounted(() => {
  costruisci()
  document.addEventListener('fullscreenchange', suSchermo)
})
// rete e relazioni cambiano spesso insieme (livelli accesi o spenti): con una rete nuova si ricostruisce tutto, relazioni
// comprese; aggiungerle prima al grafo vecchio farebbe ridisegnare a Sigma archi che non ci sono più
watch([() => props.run, () => props.relazioni], ([run], [prima]) => {
  if (run !== prima) costruisci()
  else { applicaRelazioni(); renderer?.refresh() }
})
watch(() => [props.sizeBy, props.colorBy, tema.value, props.primi], stile, { deep: true })
watch(() => [props.focus, props.accesi, props.anelli], evidenzia, { deep: true })
watch(() => props.legame, () => { segnaLegame(); renderer?.refresh() })
watch(() => props.selected, s => {
  evidenzia()
  if (s && s !== daQui) inquadra(s)                 // scelto dalla tabella o dal riquadro: lo si porta al centro
  daQui = null
})
onBeforeUnmount(() => {
  fermaTutto()
  renderer?.kill()
  document.removeEventListener('fullscreenchange', suSchermo)
})
defineExpose({ forze, fermaForze, daCapo, cerchio, comunita, distanzia, adatta, posizioni })
</script>

<template>
  <div ref="wrap" class="grafo-wrap" :class="{ pieno: schermoIntero, riempi }">
    <div class="barra" role="toolbar" aria-label="Comandi del grafo">
      <span class="gruppo" aria-label="Vista">
        <button type="button" class="secondary icona" title="Avvicina (+)" aria-label="Avvicina" @click="zoomAvanti">+</button>
        <button type="button" class="secondary icona" title="Allontana (−)" aria-label="Allontana" @click="zoomIndietro">−</button>
        <button type="button" class="secondary" title="Tutta la rete nella cornice (0)" @click="adatta">Adatta</button>
        <button type="button" class="secondary" :aria-pressed="schermoIntero" @click="alternaSchermo">{{ schermoIntero ? 'Esci dallo schermo intero' : 'Schermo intero' }}</button>
      </span>
      <span v-if="!semplice" class="gruppo" aria-label="Disposizione">
        <button v-if="!inCorso" type="button" class="secondary" title="Continua la disposizione a forze (ForceAtlas2) dalle posizioni attuali" @click="forze()">Forze</button>
        <button v-else type="button" class="ferma" @click="fermaForze">Ferma ({{ iterazioni }})</button>
        <button type="button" class="secondary" title="Ricomincia la disposizione a forze da zero" @click="daCapo">Da capo</button>
        <button type="button" class="secondary" title="Nodi in cerchio, raggruppati per comunità" @click="cerchio">Cerchio</button>
        <button type="button" class="secondary" title="Ogni comunità raccolta in un disco" @click="comunita">Comunità</button>
        <button type="button" class="secondary" title="Allarga i nodi sovrapposti" @click="distanzia">Distanzia</button>
      </span>
      <form class="gruppo cerca" role="search" @submit.prevent="trova">
        <input v-model="cerca" type="search" list="grafo-etichette" placeholder="trova un nodo" aria-label="Trova un nodo nel grafo" />
        <datalist id="grafo-etichette"><option v-for="l in etichette" :key="l" :value="l" /></datalist>
        <button type="submit" class="secondary">Trova</button>
        <small v-if="trovato === 'nessuno' && !$slots.trovati" class="muted">nessun nodo con questo nome</small>
      </form>
      <details v-if="riempi" class="come">
        <summary title="Come si muove il grafo" aria-label="Come si muove il grafo"><CircleHelp :size="16" aria-hidden="true" /></summary>
        <p class="aiuto">{{ COME_SI_USA }}</p>
      </details>
    </div>
    <!-- chi non è tra i nodi disegnati: la vista che usa il grafo può cercarlo nell'ambito -->
    <slot v-if="trovato === 'nessuno'" name="trovati" :testo="cerca" />
    <p v-if="senzaWebgl" class="avviso-webgl">Questo browser non può disegnare il grafo (manca WebGL, o è disattivato).
      Misure, «In evidenza», linea del tempo e mappa restano disponibili qui sotto.</p>
    <div ref="el" class="grafo-canvas" tabindex="0" aria-label="Grafo della rete: frecce per spostare, + e − per lo zoom, 0 per adattare" @keydown="tasti"></div>
    <p v-if="!riempi || inCorso" class="aiuto muted"><template v-if="!riempi">{{ COME_SI_USA }}</template><template v-if="inCorso"> Disposizione in corso: puoi fermarla quando la figura ti basta.<template v-if="senzaArchi"> Intanto si vedono solo i nodi: i legami ricompaiono quando si ferma.</template></template></p>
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
.pieno .grafo-canvas { height: auto; flex: 1; }
.pieno { height: 100vh; }
.aiuto { font-size: .78rem; margin: 0; }
/* a tutto schermo: il riquadro prende l'altezza che resta, e l'aiuto si apre dal «?» sopra il grafo */
.riempi { height: 100%; min-height: 0; }
.riempi .grafo-canvas { flex: 1 1 auto; height: auto; min-height: 0; }
.riempi .barra { flex-wrap: wrap; row-gap: .3rem; }  /* una riga sola se ci sta; accanto alla mappa va a capo invece di finirle sotto */
.riempi .gruppo:not(.cerca) { flex: none; flex-wrap: nowrap; }
.riempi .cerca { flex: 1 1 9rem; min-width: min(9rem, 100%); flex-wrap: nowrap; }
.riempi .cerca input { width: auto; flex: 1 1 8rem; min-width: 5rem; }
.riempi.pieno { height: 100vh; }
.come { position: relative; margin-left: auto; }
.come summary { list-style: none; cursor: pointer; display: inline-flex; padding: .2rem; color: var(--muted); border-radius: 4px; }
.come summary::-webkit-details-marker { display: none; }
.come summary:hover, .come[open] summary { color: var(--ink); background: var(--highlight); }
.come .aiuto { position: absolute; right: 0; top: 100%; z-index: 5; width: min(26rem, 80vw); background: var(--surface); color: var(--ink);
  border: 1px solid var(--line); border-radius: var(--radius); padding: .5rem .7rem; box-shadow: 0 4px 16px rgb(0 0 0 / .12); }
.avviso-webgl { background: var(--warn-bg); color: var(--warn); border-radius: 4px; padding: .4rem .6rem; font-size: .85rem; margin: 0; }
</style>
