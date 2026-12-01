<!-- Vista di analisi: rete, misure per nodo, statistiche globali, luoghi su mappa. -->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { STATIC, get, type Entity, type NetworkRun, type NetworkRunSummary, type Page } from '../api'
import GraphCanvas from '../components/GraphCanvas.vue'
import PlacesMap from '../components/PlacesMap.vue'
import NetworkChecks from '../components/NetworkChecks.vue'

const props = defineProps<{ id?: string }>()
const runs = ref<NetworkRunSummary[]>([])
const run = ref<NetworkRun | null>(null)
const places = ref<Entity[]>([])
const sizeBy = ref('forza')
const colorBy = ref('comunita')
const KIND_LABEL: Record<string, string> = { person: 'persona', place: 'luogo', group: 'gruppo' }
const describe = (r: NetworkRunSummary) => [
  r.params.unita === 'paragraph' ? 'co-occorrenza nello stesso paragrafo' : 'co-occorrenza nella stessa frase',
  (r.params.tipi ?? []).map(t => KIND_LABEL[t] ?? t).join(' e '),
  r.params.include_inferenze ? 'menzioni inferite incluse' : 'solo menzioni marcate nella fonte',
].join(' · ')
const sortBy = ref('forza')
const selected = ref<string | null>(null)
const error = ref('')
const MEASURES = ['grado', 'forza', 'betweenness', 'closeness', 'eigenvector']
const EXPORTS = [
  { code: 'graphml', label: 'GraphML' }, { code: 'gexf', label: 'GEXF (Gephi)' },
  { code: 'csv-nodi', label: 'CSV nodi' }, { code: 'csv-archi', label: 'CSV archi' },
]

type Row = { id: number; label: string; menzioni: number; tipo: string; inferite: number } & Record<string, number | string>
const rows = computed<Row[]>(() => run.value
  ? run.value.nodes.map(([id, label, menzioni, tipo, inferite]) =>
      ({ ...(run.value!.measures[String(id)] ?? {}), id, label, menzioni, tipo, inferite }) as Row)
      .sort((a, b) => (Number(b[sortBy.value]) || 0) - (Number(a[sortBy.value]) || 0))
  : [])
const selectedRow = computed(() => rows.value.find(r => String(r.id) === selected.value))
const geo = computed(() => places.value.filter(p => p.latitude !== null && p.longitude !== null)
  .map(p => ({ id: p.id, label: p.label, lat: p.latitude!, lon: p.longitude! })))
const fmt = (v: unknown) => typeof v === 'number' ? (Number.isInteger(v) ? String(v) : v.toFixed(4)) : String(v ?? '–')

async function load() {
  error.value = ''
  try {
    runs.value = (await get<Page<NetworkRunSummary>>('reti/')).results.sort((a, b) => a.id - b.id)
    const id = props.id || runs.value[0]?.id
    run.value = id ? await get<NetworkRun>(`reti/${id}/`) : null
    places.value = (await get<Page<Entity>>('entita/', { kind: 'place' })).results
  } catch (e) { error.value = (e as Error).message }
}
onMounted(load)
watch(() => props.id, load)
</script>

<template>
  <h1>Analisi</h1>
  <p v-if="error" class="error">{{ error }}</p>
  <p v-if="!run" class="muted">Nessuna rete calcolata. <RouterLink to="/costruttore">Costruiscine una</RouterLink>.</p>
  <template v-if="run">
    <div class="row">
      <label>Rete
        <select :value="run.id" @change="$router.push({ name: 'analisi', params: { id: ($event.target as HTMLSelectElement).value } })">
          <option v-for="r in runs" :key="r.id" :value="r.id">{{ r.spec_name }} ({{ r.stats.nodi }} nodi, {{ r.stats.archi }} archi)</option>
        </select>
      </label>
      <label>Dimensione dei nodi
        <select v-model="sizeBy"><option v-for="m in MEASURES" :key="m">{{ m }}</option></select>
      </label>
      <label>Colore dei nodi
        <select v-model="colorBy"><option value="comunita">comunità</option><option value="tipo">tipo</option><option value="inferenze">con menzioni inferite</option></select>
      </label>
    </div>
    <p style="margin:.6rem 0 .2rem">{{ describe(run) }}</p>
    <p class="muted" style="font-size:.8rem; margin-top:0">Calcolata il {{ new Date(run.created_at).toLocaleString('it-IT') }} · impronta <code>{{ run.sha256 }}</code></p>
    <p v-if="!STATIC" class="export" style="font-size:.85rem">Esporta:
      <a v-for="f in EXPORTS" :key="f.code" :href="`/api/reti/${run.id}/esporta/?formato=${f.code}`" style="margin-right:.6rem">{{ f.label }}</a>
    </p>

    <div class="grid2" style="grid-template-columns: 3fr 1fr">
      <GraphCanvas :run="run" :size-by="sizeBy" :color-by="colorBy" @select="selected = $event" />
      <aside class="card">
        <h2>Statistiche</h2>
        <table><tbody><tr v-for="(v, k) in run.stats" :key="k"><td>{{ k }}</td><td class="num">{{ fmt(v) }}</td></tr></tbody></table>
        <template v-if="selectedRow">
          <h2>{{ selectedRow.label }}</h2>
          <table><tbody>
            <tr><td>tipo</td><td class="num">{{ KIND_LABEL[selectedRow.tipo] ?? selectedRow.tipo }}</td></tr>
            <tr v-for="k in ['menzioni', 'inferite', ...MEASURES, 'comunita']" :key="k"><td>{{ k }}</td><td class="num">{{ fmt((selectedRow as Record<string, unknown>)[k]) }}</td></tr>
          </tbody></table>
          <RouterLink :to="{ name: 'scheda', params: { id: selectedRow.id } }">Apri la scheda</RouterLink>
        </template>
      </aside>
    </div>

    <h2>Misure per nodo</h2>
    <p class="muted">Betweenness e closeness sono calcolate sulla distanza 1/peso (Newman 2001; Opsahl et al. 2010); comunità con Louvain (Blondel et al. 2008).</p>
    <table>
      <thead><tr><th>Nome</th><th>Tipo</th><th class="num">Menzioni</th><th class="num">di cui inferite</th>
        <th v-for="m in MEASURES" :key="m" class="num" style="cursor:pointer" @click="sortBy = m">{{ m }}{{ sortBy === m ? ' ▾' : '' }}</th><th class="num">Comunità</th></tr></thead>
      <tbody>
        <tr v-for="r in rows.slice(0, 100)" :key="r.id" :style="String(r.id) === selected ? 'background:#f7ecd4' : ''" @click="selected = String(r.id)">
          <td>{{ r.label }}</td><td>{{ KIND_LABEL[r.tipo] ?? r.tipo }}</td><td class="num">{{ r.menzioni }}</td><td class="num">{{ r.inferite || '' }}</td>
          <td v-for="m in MEASURES" :key="m" class="num">{{ fmt((r as Record<string, unknown>)[m]) }}</td>
          <td class="num">{{ (r as Record<string, unknown>).comunita }}</td>
        </tr>
      </tbody>
    </table>
  </template>

  <NetworkChecks v-if="run" :run="run" @updated="load" />

  <h2>Luoghi georeferenziati</h2>
  <PlacesMap v-if="geo.length" :places="geo" />
  <p v-else class="muted">Nessun luogo con coordinate. Le coordinate arriveranno dal modulo di arricchimento geografico (Wikidata, GeoNames).</p>
  <h2>Serie temporali</h2>
  <p class="muted">Disponibili quando i documenti avranno date normalizzate (notBefore/notAfter); è il passo successivo, con le fonti documentarie.</p>
</template>
