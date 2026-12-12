<!-- Scheda di un'entità: identificatori, varianti ricondotte e menzioni nelle fonti. -->
<script setup lang="ts">
import { SCHEMA_ID, TIPO_ENTITA, attributi, valoreId } from '../etichette'
import { onMounted, ref, watch } from 'vue'
import { get, type Entity, type Page } from '../api'
import DatiWikidata from '../components/DatiWikidata.vue'
import PresenzeRegesta from '../components/PresenzeRegesta.vue'
import DecisioniScheda from '../components/DecisioniScheda.vue'
import { STATIC } from '../api'
import { sessione } from '../sessione'

const props = defineProps<{ id: string }>()
type Occ = { surface: string; provenance: string; cert: string; fonte: string; versione: number; documento: number; testo: string }
const entity = ref<Entity | null>(null)
const mentions = ref<Page<Occ> | null>(null)
const error = ref('')
/** Menzioni nella vista personale: comprendono quelle delle schede che ho ricondotto a questa. */
const personale = ref(false)
watch(personale, load)

async function load() {
  try {
    entity.value = await get<Entity>(`entita/${props.id}/`)
    mentions.value = await get<Page<Occ>>(`entita/${props.id}/menzioni/`, personale.value ? { vista: 'personale' } : {})
  } catch (e) { error.value = (e as Error).message }
}
onMounted(load)
watch(() => props.id, load)
</script>

<template>
  <p v-if="error" class="error">{{ error }}</p>
  <template v-if="entity">
    <h1>{{ entity.label }}</h1>
    <p class="muted">{{ TIPO_ENTITA[entity.kind] ?? entity.kind }} · scheda {{ entity.id }}
      <template v-if="entity.merged_into"> · ricondotta a <RouterLink :to="{ name: 'scheda', params: { id: entity.merged_into } }">entità {{ entity.merged_into }}</RouterLink></template>
    </p>
    <p v-if="entity.kind === 'person' && !entity.merged_into && !entity.attrs.escluso_dalle_reti">
      <RouterLink class="ego" :to="{ name: 'esplora', query: { persona: String(entity.id) } }">Rete ego e cronologia in Esplora</RouterLink>
    </p>
    <DecisioniScheda :entity="entity" @cambiate="load" />
    <div class="grid2">
      <section class="card">
        <h2>Identificatori</h2>
        <ul>
          <li v-for="x in entity.external_ids" :key="x.scheme + x.value">
            <strong>{{ SCHEMA_ID[x.scheme] ?? x.scheme }}</strong>:
            <a v-if="x.value.startsWith('http')" :href="x.value" rel="noopener" target="_blank">{{ valoreId(x.scheme, x.value) }}</a><span v-else>{{ valoreId(x.scheme, x.value) }}</span>
            <span v-if="x.ignored" class="tag critico">ignorato dopo la validazione</span>
          </li>
        </ul>
      </section>
      <section class="card">
        <h2>Attributi</h2>
        <dl v-if="attributi(entity.attrs).length" class="attributi">
          <template v-for="[k, v] in attributi(entity.attrs)" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></template>
        </dl>
        <p v-else class="muted">Nessun attributo oltre al nome.</p>
        <p v-if="entity.latitude != null && entity.longitude != null" class="muted">Coordinate: {{ entity.latitude }}, {{ entity.longitude }}</p>
      </section>
    </div>
    <DatiWikidata v-if="entity.kind === 'person'" :entita="entity.id" />
    <PresenzeRegesta v-if="entity.kind === 'person'" :entita="entity.id" />
    <h2>Menzioni nelle fonti ({{ mentions?.count ?? 0 }})</h2>
    <label v-if="!STATIC && sessione.autenticato" class="check"><input v-model="personale" type="checkbox" /> <span>comprese le schede che ho ricondotto a questa</span></label>
    <table v-if="mentions">
      <thead><tr><th>Forma</th><th>Fonte</th><th>Contesto</th><th>Provenienza</th></tr></thead>
      <tbody>
        <tr v-for="(m, i) in mentions.results" :key="i">
          <td>{{ m.surface }}</td>
          <td><RouterLink :to="{ name: 'lettore', params: { version: m.versione }, query: m.documento ? { documento: String(m.documento) } : {} }">{{ m.fonte }}</RouterLink></td>
          <td class="testo-fonte">{{ m.testo }}</td>
          <td><code>{{ m.provenance }}</code></td>
        </tr>
      </tbody>
    </table>
  </template>
</template>

<style scoped>
.attributi { display: grid; grid-template-columns: max-content 1fr; gap: .2rem .8rem; margin: 0; }
.attributi dt { color: var(--muted); }
.attributi dd { margin: 0; }
</style>
