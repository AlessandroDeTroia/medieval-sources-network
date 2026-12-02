<!-- Mappa dei luoghi georeferenziati (Leaflet, OpenStreetMap). -->
<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { cssVar, tema } from '../tema'

const props = defineProps<{ places: { id: number; label: string; lat: number; lon: number; weight?: number }[] }>()
const el = ref<HTMLDivElement | null>(null)
let map: L.Map | null = null
let layer: L.LayerGroup | null = null

function draw() {
  if (!map) return
  layer?.remove()
  layer = L.layerGroup(props.places.map(p =>
    L.circleMarker([p.lat, p.lon], { radius: 4 + 3 * Math.sqrt(p.weight ?? 1), color: cssVar('--place', '#1d5b7a'), weight: 1, fillOpacity: .6 })
      .bindTooltip(`${p.label}${p.weight ? ` (${p.weight})` : ''}`))).addTo(map)
  if (props.places.length) map.fitBounds(L.latLngBounds(props.places.map(p => [p.lat, p.lon] as [number, number])).pad(.2))
}

onMounted(() => {
  map = L.map(el.value!).setView([41.5, 15.3], 6)
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; contributori di <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(map)
  draw()
})
watch(() => [props.places, tema.value], draw)
onBeforeUnmount(() => map?.remove())
</script>

<template>
  <div ref="el" style="height: clamp(280px, 50vh, 420px); border: 1px solid var(--line); border-radius: var(--radius)"></div>
</template>
