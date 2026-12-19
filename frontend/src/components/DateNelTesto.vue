<!-- Date scritte nei passi e non marcate (REQ-ARR-32). Il modulo «non-marcati» le propone; un amministratore le legge nel
     loro contesto e le accetta (la data passa al documento) o le rifiuta, sempre con una motivazione.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { aggiornaDaDecidere } from '../proposte'
import { onMounted, reactive, ref, watch } from 'vue'
import { get, post, type DataNelTesto, type Page } from '../api'
import { sessione } from '../sessione'

const date = ref<DataNelTesto[]>([])
const totale = ref(0)
const stato = ref<'proposta' | 'accettata' | 'rifiutata'>('proposta')
const motivazioni = reactive<Record<number, string>>({})
const errore = ref('')

const CERTEZZA: Record<string, string> = { high: 'alta', medium: 'media', low: 'bassa' }

async function carica() {
  errore.value = ''
  try {
    const p = await get<Page<DataNelTesto>>('date-nel-testo/', { stato: stato.value })
    date.value = p.results; totale.value = p.count
  } catch (e) { errore.value = (e as Error).message }
}
onMounted(carica)
watch(stato, carica)

async function decidi(d: DataNelTesto, esito: 'accettata' | 'rifiutata') {
  errore.value = ''
  if (!(motivazioni[d.id] ?? '').trim()) { errore.value = 'Serve una motivazione.'; return }
  try { await post(`date-nel-testo/${d.id}/decidi/`, { esito, motivazione: motivazioni[d.id] }); void aggiornaDaDecidere(); await carica() }
  catch (err) { errore.value = (err as Error).message }
}
const giorni = (d: DataNelTesto) => d.not_before === d.not_after ? d.not_before : `${d.not_before} – ${d.not_after}`
</script>

<template>
  <section class="card" aria-labelledby="titolo-date-testo">
    <h2 id="titolo-date-testo">Date nel testo</h2>
    <p class="muted small">Date scritte nei passi ma non marcate, trovate dal modulo «Nomi e date non marcati». Accettarne una
      dà la data al documento; anni e giorni sono letti come nel testo (calendario giuliano, senza conversione dello stile).</p>
    <label>Mostra
      <select v-model="stato" aria-label="Stato delle date">
        <option value="proposta">da decidere</option><option value="accettata">accettate</option><option value="rifiutata">rifiutate</option>
      </select></label>
    <span class="muted small"> {{ totale }} in tutto<template v-if="totale > date.length">, le prime {{ date.length }}</template></span>
    <table v-if="date.length">
      <thead><tr><th>Documento</th><th>Passo</th><th>Data letta</th><th>Esito</th></tr></thead>
      <tbody>
        <tr v-for="d in date" :key="d.id">
          <td>{{ d.documento.titolo || d.documento.xml_id }}<div class="muted small">{{ d.fonte_titolo }}</div></td>
          <td class="passo">{{ d.contesto.prima }}<mark>{{ d.contesto.data }}</mark>{{ d.contesto.dopo }}</td>
          <td>{{ giorni(d) }}<div class="muted small">certezza {{ CERTEZZA[d.certezza] ?? d.certezza }}<template
            v-if="d.evidenza.indizione"> · indizione {{ d.evidenza.indizione.citata }}
            {{ d.evidenza.indizione.concorda ? 'concorda' : `non concorda (attesa ${d.evidenza.indizione.attesa}, stile ${d.evidenza.indizione.stile})` }}</template></div></td>
          <td>
            <template v-if="d.stato === 'proposta' && sessione.amministratore">
              <input v-model="motivazioni[d.id]" type="text" placeholder="motivazione" :aria-label="`Motivazione per la data ${d.id}`" />
              <button type="button" @click="decidi(d, 'accettata')">Accetta</button>
              <button type="button" class="secondary" @click="decidi(d, 'rifiutata')">Rifiuta</button>
            </template>
            <template v-else>{{ d.stato }}<span v-if="d.decisa_da" class="muted small"> · {{ d.decisa_da }}</span>
              <div v-if="d.motivazione" class="muted small">{{ d.motivazione }}</div></template>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-else class="muted">Nessuna data.</p>
    <p v-if="errore" class="error">{{ errore }}</p>
  </section>
</template>

<style scoped>
.passo { max-width: 32rem; font-size: .85rem; }
td input { width: 10rem; margin-bottom: .25rem; }
td button { font-size: .8rem; padding: .15rem .5rem; margin-right: .2rem; }
</style>
