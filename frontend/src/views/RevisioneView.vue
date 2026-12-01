<!-- Coda di revisione: anomalie trovate dalla validazione e decisioni dello studioso. -->
<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { DECISIONS, get, post, type Anomaly, type Page } from '../api'
import ControlRuns from '../components/ControlRuns.vue'

const filters = reactive({ severity: '', decision_status: 'automatica, non rivista', rule: '', ambito: '', attiva: 'true' })
const page = ref<Page<Anomaly> | null>(null)
const editing = ref<number | null>(null)
const form = reactive({ decision: 'adattare', reason: '' })
const error = ref('')

async function load(url?: string) {
  error.value = ''
  try {
    page.value = url ? await (await fetch(url, { credentials: 'same-origin' })).json() : await get<Page<Anomaly>>('anomalie/', filters)
  } catch (e) { error.value = (e as Error).message }
}
function open(a: Anomaly) { editing.value = a.id; form.decision = a.decision; form.reason = '' }
async function save(a: Anomaly) {
  try {
    Object.assign(a, await post<Anomaly>(`anomalie/${a.id}/decide/`, form))
    editing.value = null
  } catch (e) { error.value = (e as Error).message }
}
onMounted(() => load())
</script>

<template>
  <h1>Coda di revisione</h1>
  <p class="muted">Ogni anomalia ha una decisione predefinita applicata quando il controllo la trova. Qui la si conferma o la si cambia, sempre con una motivazione.</p>
  <ControlRuns @updated="load()" />
  <form class="row" @submit.prevent="load()">
    <label>Gravità<select v-model="filters.severity"><option value="">tutte</option><option>alta</option><option>media</option><option>bassa</option></select></label>
    <label>Stato<select v-model="filters.decision_status"><option value="">tutti</option><option>automatica, non rivista</option><option>rivista</option></select></label>
    <label>Ambito<select v-model="filters.ambito"><option value="">tutti</option><option value="versione">versioni delle fonti</option><option value="portale">intera base e reti</option></select></label>
    <label>Rilevamento<select v-model="filters.attiva"><option value="true">ancora rilevate</option><option value="false">non più rilevate</option><option value="">tutte</option></select></label>
    <label>Regola<input v-model="filters.rule" placeholder="es. voce_di_rinvio" /></label>
    <button>Filtra</button>
  </form>
  <p v-if="error" class="error">{{ error }}</p>
  <template v-if="page">
    <p class="muted">{{ page.count }} anomalie</p>
    <table>
      <thead><tr><th>Gravità</th><th>Regola</th><th>Oggetto</th><th>Messaggio</th><th>Decisione</th><th></th></tr></thead>
      <tbody>
        <template v-for="a in page.results" :key="a.id">
          <tr>
            <td><span class="tag" :class="a.severity">{{ a.severity }}</span></td>
            <td>
              <code>{{ a.rule }}</code><br><span class="muted">livello {{ a.level }}</span>
              <span v-if="a.ambito === 'portale'" class="tag" style="margin-left:.3rem">intera base</span>
              <span v-if="a.attiva === false" class="tag ok" style="margin-left:.3rem">non più rilevata</span>
            </td>
            <td>{{ a.target }}</td>
            <td>{{ a.message }}</td>
            <td>{{ a.decision }}<br><span class="muted">{{ a.decision_status }}</span></td>
            <td><button class="secondary" @click="open(a)">Decidi</button></td>
          </tr>
          <tr v-if="editing === a.id">
            <td colspan="6">
              <form class="row" @submit.prevent="save(a)">
                <label>Decisione<select v-model="form.decision"><option v-for="d in DECISIONS" :key="d">{{ d }}</option></select></label>
                <label style="flex:1">Motivazione (obbligatoria)<input v-model="form.reason" required /></label>
                <button>Salva</button>
                <button type="button" class="secondary" @click="editing = null">Annulla</button>
              </form>
            </td>
          </tr>
        </template>
      </tbody>
    </table>
    <p class="row" style="margin-top:.8rem">
      <button class="secondary" :disabled="!page.previous" @click="load(page.previous!)">Precedenti</button>
      <button class="secondary" :disabled="!page.next" @click="load(page.next!)">Successive</button>
    </p>
  </template>
</template>
