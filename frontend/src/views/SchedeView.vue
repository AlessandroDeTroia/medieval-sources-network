<!-- Schede persona e gruppo: ricerca delle entità del portale. -->
<script setup lang="ts">
import { SCHEMA_ID, TIPO_ENTITA, valoreId } from '../etichette'
import { onMounted, ref } from 'vue'
import { get, type Entity, type Page } from '../api'

const q = ref('')
const kind = ref('person')
const page = ref<Page<Entity> | null>(null)
const error = ref('')

async function search(url?: string) {
  try {
    page.value = url
      ? await (await fetch(url, { credentials: 'same-origin' })).json()
      : await get<Page<Entity>>('entita/', { q: q.value, kind: kind.value })
  } catch (e) { error.value = (e as Error).message }
}
onMounted(() => search())
</script>

<template>
  <h1>Schede persona e gruppo</h1>
  <form class="row" @submit.prevent="search()">
    <label>Nome<input v-model="q" placeholder="es. Manfredi" /></label>
    <label>Tipo
      <select v-model="kind"><option value="person">persone</option><option value="place">luoghi</option><option value="group">gruppi</option><option value="">tutti</option></select>
    </label>
    <button>Cerca</button>
  </form>
  <p v-if="error" class="error">{{ error }}</p>
  <template v-if="page">
    <p class="muted">{{ page.count }} risultati</p>
    <table>
      <thead><tr><th>Nome</th><th>Tipo</th><th>Identificatori</th><th>Stato</th></tr></thead>
      <tbody>
        <tr v-for="e in page.results" :key="e.id">
          <td><RouterLink :to="{ name: 'scheda', params: { id: e.id } }">{{ e.label }}</RouterLink></td>
          <td>{{ TIPO_ENTITA[e.kind] ?? e.kind }}</td>
          <td><span v-for="x in e.external_ids.filter(x => x.scheme !== 'source')" :key="x.value" class="tag" :class="{ critico: x.ignored }" style="margin-right:.3rem" :title="x.value">{{ SCHEMA_ID[x.scheme] ?? x.scheme }} {{ valoreId(x.scheme, x.value) }}</span></td>
          <td>
            <span v-if="e.merged_into" class="tag">ricondotta</span>
            <span v-if="e.attrs?.escluso_dalle_reti" class="tag attenzione">esclusa dalle reti</span>
            <span v-if="e.provisional" class="tag" title="Creata da un'importazione e non ancora rivista">non rivista</span>
          </td>
        </tr>
      </tbody>
    </table>
    <p class="row" style="margin-top:.8rem">
      <button class="secondary" :disabled="!page.previous" @click="search(page.previous!)">Precedenti</button>
      <button class="secondary" :disabled="!page.next" @click="search(page.next!)">Successivi</button>
    </p>
  </template>
</template>
