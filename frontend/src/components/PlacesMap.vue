<!-- Mappa dei luoghi georeferenziati (Leaflet). Sfondo: le tessere di OpenStreetMap; dove non si possono caricare
     (la versione dimostrativa le blocca, un'installazione può non avere rete) uno sfondo semplice con le sole terre
     emerse di Natural Earth, senza confini moderni, che non c'erano nel Medioevo. Lo sfondo semplice è nel pacchetto
     (src/assets/terre-mediterraneo.json, generato da scripts/sfondo-mappa.mjs) e si carica solo quando serve.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { tr } from '../lingua'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { STATIC } from '../api'
import { daInquadrare, distanzaTipica, raggioLuoghi } from '../mappa'
import { trattoLegame, type LegameLL } from '../rete-luoghi'
import { cssVar, tema } from '../tema'
import Rotella from './Rotella.vue'

const props = defineProps<{
  places: { id: number; label: string; lat: number; lon: number; weight?: number }[]; semplice?: boolean
  /** luoghi legati alla persona scelta nel grafo: in risalto, gli altri attenuati (REQ-ANA-22) */
  accesi?: number[] | null
  /** il luogo scelto sulla mappa */
  scelto?: number | null
  /** testo del suggerimento di un luogo, per esempio «3 frasi con Manfredi»: si chiede solo quando il suggerimento si apre */
  note?: (id: number) => string
  /** colore dei luoghi secondo il tipo di legame, lo stesso della legenda (REQ-UI-15, REQ-ANA-37); senza, il blu dei luoghi */
  colori?: Record<number, string>
  /** luoghi da tenere sopra gli altri: quelli legati da più di una citazione, che sono pochi. Li distingue il colore, e restano
   *  piccoli anche se molto citati: sopra gli altri, un cerchio grande li coprirebbe (REQ-ANA-37) */
  rilievo?: number[]
  /** rete tra luoghi: coppie con il numero di persone in comune, disegnate sotto i cerchi (REQ-ANA-04) */
  legami?: LegameLL[]
  /** il legame tra luoghi scelto */
  legameScelto?: [number, number] | null
}>()
const emit = defineEmits<{ select: [id: number]; deselect: []; selectLegame: [a: number, b: number] }>()
const el = ref<HTMLDivElement | null>(null)
const sfondo = ref<'tessere' | 'semplice'>('tessere')
const tessereInArrivo = ref(false)
let map: L.Map | null = null
let layer: L.LayerGroup | null = null
let tessere: L.TileLayer | null = null
let terre: L.GeoJSON | null = null
/** Tessere non caricate prima di passare allo sfondo semplice: una o due possono mancare per caso. */
const ERRORI_TESSERE = 4

/** I cerchi stanno su un piano loro, sopra le terre. Su canvas il clic ha qualche pixel di tolleranza: i luoghi piccoli
 *  della mappa larga si toccano lo stesso. */
const PIANO = 'luoghi'
const TOLLERANZA = 4
/** Con il dito serve più margine (REQ-UI-58). */
const TOLLERANZA_DITO = 10
const colDito = () => { try { return window.matchMedia('(pointer: coarse)').matches } catch { return false } }
let tela: L.Renderer | undefined
/** Il luogo scelto e quelli accesi si trovano anche se poco citati. */
const RAGGIO_SCELTO = 6, RAGGIO_ACCESO = 4
/** Il raggio dei luoghi in rilievo tra gli altri: poco più del più piccolo sulla mappa. Se sono tutti in rilievo il colore
 *  non li distingue dagli altri, e la grandezza torna a seguire il peso. */
const RILIEVO_MIN = 3, RILIEVO_RAPPORTO = 1.6
let cerchi: { segno: L.CircleMarker; peso: number; almeno: number; inRilievo: boolean }[] = []
let distanza = Infinity
/** Raggio e stile già dati a ogni cerchio: chi non cambia non si ridisegna. */
let raggi = new WeakMap<L.CircleMarker, number>()
let stili = new WeakMap<L.CircleMarker, string>()

/** A ogni zoom i cerchi si adattano allo spazio tra i luoghi (REQ-ANA-34). */
function ridimensionaCerchi() {
  if (!map) return
  const raggio = raggioLuoghi(cerchi.map(c => c.peso), distanza, map.getZoom())
  const misti = cerchi.some(c => !c.inRilievo)
  const rilievo = Math.max(RILIEVO_MIN, RILIEVO_RAPPORTO * raggio(0))
  for (const c of cerchi) {
    const r = Math.max(c.almeno, misti && c.inRilievo ? rilievo : raggio(c.peso))
    if (raggi.get(c.segno) !== r) { c.segno.setRadius(r); raggi.set(c.segno, r) }
  }
}

/** Le linee tra i luoghi. Stanno sulla stessa tela dei cerchi, aggiunte prima: così restano sotto, e un clic su un luogo
 *  non finisce su una linea (due tele sovrapposte lascerebbero il clic solo a quella di sopra). */
function linee(): L.Polyline[] {
  const legami = props.legami ?? []
  if (!legami.length) return []
  const posto = new Map(props.places.map(p => [p.id, p]))
  const pesi = legami.map(l => l[2]), massimo = Math.max(...pesi), minimo = Math.min(...pesi)
  const colore = cssVar('--map-link', '#6b7683'), forte = cssVar('--ink', '#1c2127')
  const scelto = ([a, b]: LegameLL) => props.legameScelto?.[0] === a && props.legameScelto?.[1] === b
  // dal più debole: i forti, pochi, stanno sopra; quello scelto sopra tutti
  return [...legami].sort((x, y) => Number(scelto(x)) - Number(scelto(y)) || x[2] - y[2]).flatMap(l => {
    const [a, b, n] = l, da = posto.get(a), al = posto.get(b)
    if (!da || !al) return []
    const tratto = trattoLegame(n, massimo, minimo, legami.length)
    return [L.polyline([[da.lat, da.lon], [al.lat, al.lon]], {
      renderer: tela, pane: PIANO, bubblingMouseEvents: false, color: scelto(l) ? forte : colore,
      ...(scelto(l) ? { weight: Math.max(2, tratto.weight), opacity: .85 } : props.legameScelto ? { ...tratto, opacity: tratto.opacity * .4 } : tratto),
    }).bindTooltip(tr('{0} – {1}: {2} in comune', { 0: da.label, 1: al.label, 2: n === 1 ? tr('1 persona') : tr('{n} persone', { n }) }), { sticky: true })
      .on('click', () => emit('selectLegame', a, b))]
  })
}

/** Il cerchio di ogni luogo. Una scelta cambia colore, bordo e ordine dei cerchi che ci sono già: rifarli tutti a ogni clic
 *  occupava gran parte del tempo tra il clic e la risposta (REQ-ANA-22). */
let segni = new Map<number, L.CircleMarker>()
let luoghiDisegnati: typeof props.places | null = null
let ordine: number[] = []
/** Quanti cerchi, dal fondo, stanno già nell'ordine nuovo: basta portare sopra gli altri, uno dopo l'altro. */
function giaInOrdine(prima: number[], ora: number[]) {
  let n = 0
  for (const id of prima) if (id === ora[n]) n++
  return n
}
const suggerimento = (p: (typeof props.places)[number], nota = props.note?.(p.id)) => `${p.label}${p.weight ? ` (${p.weight})` : ''}${nota ? ` · ${nota}` : ''}`

/** I cerchi dei luoghi, senza ancora lo stile: solo quando i luoghi sono altri. */
function creaCerchi() {
  layer?.remove()
  segni = new Map(props.places.map(p => [p.id, L.circleMarker([p.lat, p.lon], { renderer: tela, pane: PIANO, bubblingMouseEvents: false })   // il clic su un luogo non è anche un clic sullo sfondo
    .bindTooltip(() => suggerimento(p))                         // il testo si scrive quando si apre
    .on('click', () => emit('select', p.id)) as L.CircleMarker]))
  layer = L.layerGroup([...segni.values()]).addTo(map!)
  // confronta ogni luogo con tutti gli altri: non va rifatto a ogni scelta
  distanza = distanzaTipica(props.places)
  luoghiDisegnati = props.places
  ordine = []
}
let tratti: L.LayerGroup | null = null
/** Le linee disegnate, per non rifarle se non cambiano. */
let trattiDi: unknown[] = []
function disegnaLinee(): boolean {
  const ora = [props.legami, props.legameScelto?.join(), props.places, tema.value]
  if (ora.every((x, i) => x === trattiDi[i])) return false
  trattiDi = ora
  tratti?.remove()
  const nuove = linee()
  tratti = nuove.length ? L.layerGroup(nuove).addTo(map!) : null
  return nuove.length > 0
}

function draw(inquadra = true) {
  if (!map) return
  if (temaTerre !== tema.value) coloraTerre()
  if (luoghiDisegnati !== props.places) creaCerchi()
  const lineeNuove = disegnaLinee()
  const accesi = props.accesi ? new Set(props.accesi) : null
  const rilievo = new Set(props.rilievo)
  const luogo = cssVar('--place', '#1d5b7a'), spento = cssVar('--graph-muted', '#c4cad0')
  const bordo = cssVar('--surface', '#ffffff'), inchiostro = cssVar('--ink', '#1c2127')
  // sopra il luogo scelto, poi gli accesi e quelli in rilievo; a pari condizione i meno citati, che i grandi altrimenti coprirebbero
  const piano = (id: number) => (props.scelto === id ? 3 : accesi?.has(id) ? 2 : rilievo.has(id) ? 1 : 0)
  const ordinati = [...props.places].sort((a, b) => piano(a.id) - piano(b.id) || (b.weight ?? 1) - (a.weight ?? 1))
  cerchi = ordinati.map(p => {
    const segno = segni.get(p.id)!, acceso = accesi?.has(p.id), io = props.scelto === p.id
    const inOmbra = accesi && !acceso && !io
    const stile = { color: io ? inchiostro : bordo, weight: io ? 3 : .8, fillColor: inOmbra ? spento : props.colori?.[p.id] ?? luogo, fillOpacity: inOmbra ? .45 : .8 }
    const chiave = Object.values(stile).join()
    if (stili.get(segno) !== chiave) { segno.setStyle(stile); stili.set(segno, chiave) }
    if (segno.isTooltipOpen()) segno.getTooltip()?.update()
    return { segno, peso: p.weight ?? 1, almeno: io ? RAGGIO_SCELTO : acceso ? RAGGIO_ACCESO : 0, inRilievo: rilievo.has(p.id) }
  })
  // chi viene dopo sta sopra; le linee appena aggiunte tornano sotto i cerchi
  const nuovo = ordinati.map(p => p.id)
  for (const c of cerchi.slice(lineeNuove ? 0 : giaInOrdine(ordine, nuovo))) c.segno.bringToFront()
  ordine = nuovo
  if (inquadra && props.places.length) map.fitBounds(L.latLngBounds(daInquadrare(props.places).map(p => [p.lat, p.lon] as [number, number])).pad(.1), { maxZoom: 9 })
  ridimensionaCerchi()
}

/** Le terre cambiano colore solo con il tema: rifarle a ogni scelta ridisegnava tutte le coste. */
let temaTerre = tema.value
function coloraTerre() {
  temaTerre = tema.value
  terre?.setStyle({ color: cssVar('--map-coast', '#9a8f7c'), weight: .7, fillColor: cssVar('--map-land', '#e8e1d3'), fillOpacity: 1 })
  if (el.value && sfondo.value === 'semplice') el.value.style.background = cssVar('--map-sea', '#f5f2ec')
}

async function sfondoSemplice() {
  if (!map || terre) return
  tessere?.remove()
  tessereInArrivo.value = false
  tessere = null
  sfondo.value = 'semplice'
  const geo = (await import('../assets/terre-mediterraneo.json')).default as GeoJSON.FeatureCollection
  if (!map) return
  terre = L.geoJSON(geo, { interactive: false, attribution: tr('Terre emerse: <a href="https://www.naturalearthdata.com/">Natural Earth</a>') }).addTo(map)
  terre.bringToBack()
  coloraTerre()
}

onMounted(() => {
  map = L.map(el.value!).setView([41.5, 15.3], 6)
  map.createPane(PIANO).style.zIndex = '450'
  tela = L.canvas({ pane: PIANO, tolerance: colDito() ? TOLLERANZA_DITO : TOLLERANZA })
  map.on('zoomend', ridimensionaCerchi)
  map.on('click', () => emit('deselect'))           // sullo sfondo: via la scelta, come nel grafo
  if (props.semplice || STATIC) {                 // la versione dimostrativa non può caricare tessere esterne
    void sfondoSemplice()
  } else {
    let errori = 0
    // I server di OpenStreetMap bloccano (tessera «Access blocked», 403) le richieste dalle pagine web senza
    // Referer, e il portale ha Referrer-Policy «same-origin». Le sole tessere mandano l'origine del sito, non
    // l'indirizzo della pagina. Nome unico del server: i sottodomini a/b/c sono superati.
    tessere = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: tr('&copy; contributori di <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'),
      referrerPolicy: 'strict-origin-when-cross-origin',
    }).on('loading', () => { tessereInArrivo.value = true }).on('load', () => { tessereInArrivo.value = false }).on('tileerror', () => { if (++errori >= ERRORI_TESSERE) void sfondoSemplice() }).addTo(map)
  }
  draw()
})
/** Si inquadra di nuovo solo se i luoghi sono altri: un cambio di soli valori non sposta la vista di chi sta guardando. */
const quali = () => props.places.map(p => p.id).sort((a, b) => a - b).join()
let inquadrati = quali()
// un solo disegno anche quando cambiano insieme i luoghi e la scelta; i valori arrivano sempre nuovi, non modificati sul posto
watch(() => [props.places, tema.value, props.accesi, props.scelto, props.note, props.colori, props.rilievo, props.legami, props.legameScelto], ([places], [prima]) => {
  const ora = places === prima ? inquadrati : quali()
  draw(ora !== inquadrati)
  inquadrati = ora
})
/** Dopo un cambio di disposizione (grafo e mappa affiancati) la mappa ricalcola le sue misure. */
function ridimensiona() { map?.invalidateSize() }
let osserva: ResizeObserver | null = null
onMounted(() => {
  if (typeof ResizeObserver === 'undefined' || !el.value) return
  osserva = new ResizeObserver(ridimensiona)          // Leaflet si accorge da sé solo della finestra
  osserva.observe(el.value)
})
onBeforeUnmount(() => { osserva?.disconnect(); map?.remove(); map = null })
/** Porta un luogo nella parte della mappa che resta in vista, quando un foglio ne copre il fondo o il lato destro (REQ-UI-58). */
function scopri(id: number, libero: { larghezza: number; altezza: number }) {
  const p = props.places.find(x => x.id === id)
  if (!map || !p) return
  const m = map.getSize()
  map.panInside([p.lat, p.lon], { paddingTopLeft: [30, 30], paddingBottomRight: [Math.max(30, m.x - libero.larghezza + 30), Math.max(30, m.y - libero.altezza + 30)] })
}
defineExpose({ sfondo, ridimensiona, scopri })
</script>

<template>
  <div ref="el" class="mappa" :data-sfondo="sfondo"><span v-if="tessereInArrivo" class="tessere-in-arrivo"><Rotella :testo="tr('Carico la mappa…')" /></span></div>
</template>

<style scoped>
.tessere-in-arrivo { position: absolute; top: .5rem; left: 50%; transform: translateX(-50%); z-index: 1000; pointer-events: none;
  padding: .15rem .6rem; border-radius: 999px; background: var(--surface); font: .82rem/1.5 var(--font-body); }
/* i piani di Leaflet sono larghi zero: il «max-width: 100%» generale delle tele nasconderebbe i cerchi */
.mappa :deep(.leaflet-pane > canvas) { max-width: none; }
.mappa { height: var(--altezza-mappa, clamp(280px, 50vh, 420px)); border: 1px solid var(--line); border-radius: var(--radius); }
</style>
