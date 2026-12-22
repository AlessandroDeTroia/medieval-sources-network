<!-- Mappa dei luoghi georeferenziati (Leaflet). Sfondo: le tessere di OpenStreetMap; dove non si possono caricare
     (la versione dimostrativa le blocca, un'installazione può non avere rete) uno sfondo semplice con le sole terre
     emerse di Natural Earth, senza confini moderni, che non c'erano nel Medioevo. Lo sfondo semplice è nel pacchetto
     (src/assets/terre-mediterraneo.json, generato da scripts/sfondo-mappa.mjs) e si carica solo quando serve.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { STATIC } from '../api'
import { cssVar, tema } from '../tema'
import Rotella from './Rotella.vue'

const props = defineProps<{
  places: { id: number; label: string; lat: number; lon: number; weight?: number }[]; semplice?: boolean
  /** luoghi legati alla persona scelta nel grafo: in risalto, gli altri attenuati (REQ-ANA-22) */
  accesi?: number[] | null
  /** il luogo scelto sulla mappa */
  scelto?: number | null
  /** testo del suggerimento per i luoghi accesi, per esempio «3 frasi con Manfredi» */
  note?: Record<number, string>
  /** colore dei luoghi accesi secondo il tipo di legame (REQ-UI-15); senza, il rosso della rubrica */
  colori?: Record<number, string>
}>()
const emit = defineEmits<{ select: [id: number] }>()
const el = ref<HTMLDivElement | null>(null)
const sfondo = ref<'tessere' | 'semplice'>('tessere')
const tessereInArrivo = ref(false)
let map: L.Map | null = null
let layer: L.LayerGroup | null = null
let tessere: L.TileLayer | null = null
let terre: L.GeoJSON | null = null
/** Tessere non caricate prima di passare allo sfondo semplice: una o due possono mancare per caso. */
const ERRORI_TESSERE = 4

function draw(inquadra = true) {
  if (!map) return
  layer?.remove()
  // area del cerchio proporzionale al peso, rispetto al luogo più citato: i grandi non coprono i vicini
  const max = props.places.reduce((m, p) => Math.max(m, p.weight ?? 1), 1)
  const accesi = props.accesi ? new Set(props.accesi) : null
  const luogo = cssVar('--place', '#1d5b7a'), rubrica = cssVar('--rubric', '#b0391d'), spento = cssVar('--graph-muted', '#c4cad0')
  // i luoghi accesi sopra gli altri
  const ordinati = [...props.places].sort((a, b) => Number(accesi?.has(a.id) ?? 0) - Number(accesi?.has(b.id) ?? 0))
  layer = L.layerGroup(ordinati.map(p => {
    const acceso = accesi?.has(p.id), io = props.scelto === p.id
    const colore = io ? luogo : accesi ? (acceso ? props.colori?.[p.id] ?? rubrica : spento) : luogo
    return L.circleMarker([p.lat, p.lon], {
      radius: 3 + 15 * Math.sqrt((p.weight ?? 1) / max), color: io ? cssVar('--ink', '#1c2127') : colore, weight: io ? 3 : 1,
      fillColor: colore, fillOpacity: accesi && !acceso && !io ? .35 : .65,
    })
      .bindTooltip(`${p.label}${p.weight ? ` (${p.weight})` : ''}${props.note?.[p.id] ? ` · ${props.note[p.id]}` : ''}`)
      .on('click', () => emit('select', p.id))
  })).addTo(map)
  if (inquadra && props.places.length) map.fitBounds(L.latLngBounds(props.places.map(p => [p.lat, p.lon] as [number, number])).pad(.2), { maxZoom: 9 })
  coloraTerre()
}

function coloraTerre() {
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
  terre = L.geoJSON(geo, { interactive: false, attribution: 'Terre emerse: <a href="https://www.naturalearthdata.com/">Natural Earth</a>' }).addTo(map)
  terre.bringToBack()
  coloraTerre()
}

onMounted(() => {
  map = L.map(el.value!).setView([41.5, 15.3], 6)
  if (props.semplice || STATIC) {                 // la versione dimostrativa non può caricare tessere esterne
    void sfondoSemplice()
  } else {
    let errori = 0
    // I server di OpenStreetMap bloccano (tessera «Access blocked», 403) le richieste dalle pagine web senza
    // Referer, e il portale ha Referrer-Policy «same-origin». Le sole tessere mandano l'origine del sito, non
    // l'indirizzo della pagina. Nome unico del server: i sottodomini a/b/c sono superati.
    tessere = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; contributori di <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      referrerPolicy: 'strict-origin-when-cross-origin',
    }).on('loading', () => { tessereInArrivo.value = true }).on('load', () => { tessereInArrivo.value = false }).on('tileerror', () => { if (++errori >= ERRORI_TESSERE) void sfondoSemplice() }).addTo(map)
  }
  draw()
})
/** Si inquadra di nuovo solo se i luoghi sono altri: un cambio di soli valori non sposta la vista di chi sta guardando. */
const quali = () => props.places.map(p => p.id).sort((a, b) => a - b).join()
let inquadrati = quali()
watch(() => [props.places, tema.value], () => {
  const ora = quali()
  draw(ora !== inquadrati)
  inquadrati = ora
})
watch(() => [props.accesi, props.scelto, props.note, props.colori], () => draw(false), { deep: true })
/** Dopo un cambio di disposizione (grafo e mappa affiancati) la mappa ricalcola le sue misure. */
function ridimensiona() { map?.invalidateSize() }
let osserva: ResizeObserver | null = null
onMounted(() => {
  if (typeof ResizeObserver === 'undefined' || !el.value) return
  osserva = new ResizeObserver(ridimensiona)          // Leaflet si accorge da sé solo della finestra
  osserva.observe(el.value)
})
onBeforeUnmount(() => { osserva?.disconnect(); map?.remove(); map = null })
defineExpose({ sfondo, ridimensiona })
</script>

<template>
  <div ref="el" class="mappa" :data-sfondo="sfondo"><span v-if="tessereInArrivo" class="tessere-in-arrivo"><Rotella testo="Carico la mappa…" /></span></div>
</template>

<style scoped>
.tessere-in-arrivo { position: absolute; top: .5rem; left: 50%; transform: translateX(-50%); z-index: 1000; pointer-events: none;
  padding: .15rem .6rem; border-radius: 999px; background: var(--surface); font: .82rem/1.5 var(--font-body); }
.mappa { height: var(--altezza-mappa, clamp(280px, 50vh, 420px)); border: 1px solid var(--line); border-radius: var(--radius); }
</style>
