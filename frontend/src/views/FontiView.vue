<!-- Fonti e corpus: edizioni importate, esito del corpus e indicatori di qualità. -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { get, type Corpus, type Page, type Source, type SourceVersion, type StatoVersioni } from '../api'
import ConfrontoVersione from '../components/ConfrontoVersione.vue'

const corpora = ref<Corpus[]>([])
const sources = ref<Source[]>([])
const versions = ref<SourceVersion[]>([])
const selected = ref<SourceVersion | null>(null)
const inUso = ref<Map<number, StatoVersioni>>(new Map())
const error = ref('')

const versionsBySource = computed(() => {
  const m = new Map<number, SourceVersion[]>()
  for (const v of versions.value) m.set(v.source, [...(m.get(v.source) ?? []), v])
  return m
})
const outcomeClass = (o: string) =>
  ({ accettato: 'accettato', 'accettato con riserva': 'riserva', 'in quarantena': 'quarantena', rifiutato: 'rifiutato' })[o] ?? ''
const fmt = (v: number | null) => (v === null || v === undefined ? '–' : Number.isInteger(v) ? String(v) : v.toFixed(3))

onMounted(async () => {
  try {
    const [c, s, v] = await Promise.all([
      get<Page<Corpus>>('corpora/'), get<Page<Source>>('fonti/'), get<Page<SourceVersion>>('versioni/'),
    ])
    corpora.value = c.results; sources.value = s.results; versions.value = v.results
  } catch (e) { error.value = (e as Error).message }
  try {   // quale versione usano reti ed Esplora: l'ultima, o una precedente fissata (REQ-AGG-08)
    inUso.value = new Map((await get<StatoVersioni[]>('fonti/versioni-in-uso/')).map(x => [x.fonte, x]))
  } catch { /* lo stato si mostra solo se c'è */ }
})
</script>

<template>
  <h1>Fonti e corpus</h1>
  <p class="muted">Edizioni importate dai portali di origine, con l'esito della valutazione di qualità.</p>
  <p v-if="error" class="error">{{ error }}</p>

  <p v-if="corpora.length" class="muted">Corpus: <span v-for="c in corpora" :key="c.id" class="tag" style="margin-right:.3rem">{{ c.name }}</span></p>

  <table>
    <thead><tr><th>Fonte</th><th>Portale</th><th>Tipo</th><th>Versione</th><th>Esito</th><th></th></tr></thead>
    <tbody>
      <template v-for="s in sources" :key="s.id">
        <tr v-for="(v, i) in versionsBySource.get(s.id) ?? [null]" :key="v?.id ?? `s${s.id}`">
          <td><strong v-if="i === 0">{{ s.title }}</strong></td>
          <td>{{ i === 0 ? s.portal : '' }}</td>
          <td>{{ i === 0 ? s.kind : '' }}</td>
          <td><code v-if="v" :title="v.sha256">{{ v.label || v.sha256.slice(0, 12) }}</code><span v-else class="muted">non importata</span>
            <span v-if="v && inUso.get(s.id)?.in_uso === v.id" class="tag accettato"
                  :title="inUso.get(s.id)?.fissata ? `Fissata: ${inUso.get(s.id)?.motivo}` : 'Ultima versione importata'">in uso</span></td>
          <td><span v-if="v" class="tag" :class="outcomeClass(v.outcome)">{{ v.outcome }}</span></td>
          <td v-if="v">
            <button class="secondary" @click="selected = v">Qualità</button>
            <RouterLink :to="{ name: 'lettore', params: { version: v.id } }" style="margin-left:.6rem">Testo</RouterLink>
            <RouterLink :to="{ name: 'revisione', query: { versione: v.id } }" style="margin-left:.6rem">Revisione</RouterLink>
          </td>
          <td v-else></td>
        </tr>
      </template>
    </tbody>
  </table>

  <section v-if="selected" class="card" style="margin-top:1.5rem">
    <h2>Indicatori di qualità – versione {{ selected.label || selected.sha256.slice(0, 12) }}</h2>
    <p>
      Esito: <span class="tag" :class="outcomeClass(selected.outcome)">{{ selected.outcome }}</span>
      · Pubblicabile: <strong>{{ selected.evaluation?.pubblicabile ? 'sì' : 'no' }}</strong>
      <span v-if="selected.outcome_reason" class="muted"> · {{ selected.outcome_reason }}</span>
    </p>
    <table>
      <thead><tr><th>Indicatore</th><th class="num">Valore</th><th>Livello</th></tr></thead>
      <tbody>
        <tr v-for="ind in selected.evaluation?.indicatori ?? []" :key="ind.code">
          <td>{{ ind.label }} <span v-if="ind.solo_pubblicazione" class="muted">(solo per la pubblicazione)</span></td>
          <td class="num">{{ fmt(ind.valore) }}</td>
          <td><span class="tag" :class="ind.livello">{{ ind.livello }}</span></td>
        </tr>
      </tbody>
    </table>
    <ConfrontoVersione :versione="selected" />
  </section>
</template>
