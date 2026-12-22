<!-- Registro dei controlli: ultime esecuzioni e avvio di una nuova, solo amministratori (REQ-VAL-G1, REQ-VAL-G3, REQ-VAL-G5). -->
<script setup lang="ts">
import { RefreshCw } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { STATIC, get, post, type Page, type ValidationRun } from '../api'
import { segui } from '../attivita'
import { motivoBlocco, ruoloDi } from '../permessi'
import { sessione } from '../sessione'
import IconaAzione from './IconaAzione.vue'
import Rotella from './Rotella.vue'

const emit = defineEmits<{ updated: [] }>()
const runs = ref<ValidationRun[]>([])
const busy = ref(false)
const caricato = ref(false)
const error = ref('')
const TRIGGER: Record<string, string> = { importazione: 'dopo l\'importazione', richiesta: 'su richiesta', pianificata: 'notturno', rielaborazione: 'dopo la rielaborazione' }

async function load() {
  try { runs.value = (await get<Page<ValidationRun>>('controlli/')).results.slice(0, 6) }
  catch (e) { error.value = (e as Error).message }
  caricato.value = true
}
/** In coda, il pulsante resta «In corso…» finché i controlli non finiscono (REQ-UI-29); poi si ricarica. */
async function riesegui() {
  busy.value = true; error.value = ''
  let inCoda = false
  try {
    const r = await post<{ task?: string; controlli?: number[] }>('controlli/', { ambito: 'tutto' })
    if (r?.task && !r.controlli) {
      inCoda = true
      segui(r.task, async a => {
        if (a.stato === 'errore') error.value = a.esito || 'I controlli non sono riusciti.'
        busy.value = false; await load(); emit('updated')
      })
    } else { await load(); emit('updated') }
  } catch (e) { error.value = (e as Error).message }
  finally { if (!inCoda) busy.value = false }
}
const blocco = computed(() => motivoBlocco('amministratori', ruoloDi(sessione.value, STATIC)))
const when = (s: string) => new Date(s).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' })
onMounted(load)
</script>

<template>
  <section class="card controls">
    <div class="row" style="justify-content: space-between">
      <h2 style="margin: 0">Controlli</h2>
      <IconaAzione :icona="RefreshCw" :testo="busy ? 'In corso…' : 'Riesegui'" lato="destra" :occupato="busy" :bloccato="blocco"
                   etichetta="Riesegue i controlli su tutta la base; le decisioni prese restano" @click="riesegui" />
    </div>
    <p class="muted">I controlli girano dopo ogni importazione, ogni notte e su richiesta. Una nuova esecuzione non tocca le decisioni prese: aggiunge le anomalie nuove e chiude quelle non più rilevate.</p>
    <table v-if="runs.length">
      <thead><tr><th>Quando</th><th>Ambito</th><th>Avvio</th><th class="num">Nuove</th><th class="num">Ancora presenti</th><th class="num">Non più rilevate</th></tr></thead>
      <tbody>
        <tr v-for="r in runs" :key="r.id">
          <td>{{ when(r.started_at) }}</td>
          <td>{{ r.scope === 'portale' ? 'intera base e reti' : `versione ${r.version}` }}</td>
          <td>{{ TRIGGER[r.trigger] ?? r.trigger }}</td>
          <template v-if="r.error"><td colspan="3" class="error">{{ r.error }}</td></template>
          <template v-else>
            <td class="num">{{ r.stats.nuove ?? 0 }}</td><td class="num">{{ r.stats.ancora_presenti ?? 0 }}</td>
            <td class="num">{{ r.stats.non_piu_rilevate ?? 0 }}</td>
          </template>
        </tr>
      </tbody>
    </table>
    <p v-else-if="!caricato"><Rotella testo="Carico i controlli…" /></p>
    <p v-else class="muted">Nessun controllo registrato.</p>
    <p v-if="error" class="error">{{ error }}</p>
  </section>
</template>
