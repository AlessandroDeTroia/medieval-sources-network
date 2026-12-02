<!-- Scheda di un'entità: identificatori, varianti ricondotte e menzioni nelle fonti. -->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { get, type Entity, type Page } from '../api'

const props = defineProps<{ id: string }>()
type Occ = { surface: string; provenance: string; cert: string; fonte: string; versione: number; documento: number; testo: string }
const entity = ref<Entity | null>(null)
const mentions = ref<Page<Occ> | null>(null)
const error = ref('')

async function load() {
  try {
    entity.value = await get<Entity>(`entita/${props.id}/`)
    mentions.value = await get<Page<Occ>>(`entita/${props.id}/menzioni/`)
  } catch (e) { error.value = (e as Error).message }
}
onMounted(load)
watch(() => props.id, load)
</script>

<template>
  <p v-if="error" class="error">{{ error }}</p>
  <template v-if="entity">
    <h1>{{ entity.label }}</h1>
    <p class="muted">{{ entity.kind }} · id {{ entity.id }}
      <template v-if="entity.merged_into"> · ricondotta a <RouterLink :to="{ name: 'scheda', params: { id: entity.merged_into } }">entità {{ entity.merged_into }}</RouterLink></template>
    </p>
    <p v-if="entity.kind === 'person' && !entity.merged_into && !entity.attrs.escluso_dalle_reti">
      <RouterLink class="ego" :to="{ name: 'esplora', query: { persona: String(entity.id) } }">Rete ego e cronologia in Esplora</RouterLink>
    </p>
    <div class="grid2">
      <section class="card">
        <h2>Identificatori</h2>
        <ul>
          <li v-for="x in entity.external_ids" :key="x.scheme + x.value">
            <strong>{{ x.scheme }}</strong>:
            <a v-if="x.value.startsWith('http')" :href="x.value">{{ x.value }}</a><span v-else>{{ x.value }}</span>
            <span v-if="x.ignored" class="tag critico">ignorato dopo la validazione</span>
          </li>
        </ul>
      </section>
      <section class="card">
        <h2>Attributi</h2>
        <pre style="white-space: pre-wrap; margin: 0">{{ JSON.stringify(entity.attrs, null, 2) }}</pre>
      </section>
    </div>
    <h2>Menzioni nelle fonti ({{ mentions?.count ?? 0 }})</h2>
    <table v-if="mentions">
      <thead><tr><th>Forma</th><th>Fonte</th><th>Contesto</th><th>Provenienza</th></tr></thead>
      <tbody>
        <tr v-for="(m, i) in mentions.results" :key="i">
          <td>{{ m.surface }}</td>
          <td><RouterLink :to="{ name: 'lettore', params: { version: m.versione } }">{{ m.fonte }}</RouterLink></td>
          <td style="font-family: Georgia, serif">{{ m.testo }}</td>
          <td><code>{{ m.provenance }}</code></td>
        </tr>
      </tbody>
    </table>
  </template>
</template>
