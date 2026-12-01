<!-- Costruttore di reti: si sceglie cosa mettere in rete, da quali versioni delle fonti, con quali parametri. -->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { STATIC, get, post, type NetworkSpec, type Page, type Source, type SourceVersion } from '../api'

const router = useRouter()
const sources = ref<Map<number, string>>(new Map())
const versions = ref<SourceVersion[]>([])
const specs = ref<NetworkSpec[]>([])
const chosen = ref<number[]>([])
const spec = ref<NetworkSpec>({ name: '', method: 'co-occorrenza', unit: 'sentence', kinds: ['person'], layers: [], filters: {}, include_inferred: false, profile: null })
const specId = ref<number | ''>('')
const status = ref('')
const error = ref('')

onMounted(async () => {
  try {
    const [s, v, sp] = await Promise.all([get<Page<Source>>('fonti/'), get<Page<SourceVersion>>('versioni/'), get<Page<NetworkSpec>>('specifiche-rete/')])
    sources.value = new Map(s.results.map(x => [x.id, x.title]))
    versions.value = v.results.filter(x => x.outcome !== 'rifiutato')
    specs.value = sp.results
  } catch (e) { error.value = (e as Error).message }
})

async function run() {
  error.value = ''; status.value = 'Calcolo in corso…'
  try {
    let id = specId.value
    if (id === '') id = (await post<NetworkSpec>('specifiche-rete/', spec.value)).id!
    const res = await post<{ task: string; run?: number }>(`specifiche-rete/${id}/calcola/`, { versions: chosen.value })
    if (res.run) router.push({ name: 'analisi', params: { id: res.run } })
    else status.value = `Calcolo accodato (lavoro ${res.task}). Il risultato comparirà nella vista Analisi.`
  } catch (e) { error.value = (e as Error).message; status.value = '' }
}
</script>

<template>
  <h1>Costruttore di reti</h1>
  <p class="muted">Per calcolare una rete serve l'accesso come studioso. Ogni calcolo salva parametri, versioni delle fonti e impronta SHA-256, così è riproducibile.</p>
  <div class="grid2">
    <section class="card">
      <h2>1. Versioni delle fonti</h2>
      <p v-if="!versions.length" class="muted">Nessuna versione importata.</p>
      <label v-for="v in versions" :key="v.id" style="flex-direction: row; gap: .5rem; color: var(--ink)">
        <input v-model="chosen" type="checkbox" :value="v.id" />
        {{ sources.get(v.source) }} <code>{{ v.label || v.sha256.slice(0, 10) }}</code>
        <span class="muted">({{ v.outcome }})</span>
      </label>
    </section>
    <section class="card">
      <h2>2. Specifica</h2>
      <label>Specifica esistente
        <select v-model="specId"><option value="">— nuova —</option><option v-for="s in specs" :key="s.id" :value="s.id">{{ s.name }}</option></select>
      </label>
      <template v-if="specId === ''">
        <label>Nome<input v-model="spec.name" required /></label>
        <label>Unità di co-occorrenza
          <select v-model="spec.unit"><option value="sentence">frase</option><option value="paragraph">paragrafo</option><option value="document">documento</option></select>
        </label>
        <label>Nodi
          <select v-model="spec.kinds" multiple><option value="person">persone</option><option value="place">luoghi</option><option value="group">gruppi</option></select>
        </label>
        <label style="flex-direction: row; gap: .5rem"><input v-model="spec.include_inferred" type="checkbox" /> includere le menzioni ricavate per inferenza</label>
      </template>
    </section>
  </div>
  <p class="row">
    <button :disabled="STATIC || !chosen.length || (specId === '' && !spec.name)" @click="run">Calcola la rete</button>
    <span v-if="STATIC" class="muted">Disattivato nella versione dimostrativa: la rete già calcolata è nella vista <RouterLink to="/analisi">Analisi</RouterLink>.</span>
    <span>{{ status }}</span>
  </p>
  <p v-if="error" class="error">{{ error }}</p>
</template>
