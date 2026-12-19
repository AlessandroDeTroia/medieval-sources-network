<!-- Decisioni personali e proposte per la base comune (REQ-MOD-08, REQ-MOD-10). Ognuno vede le sue decisioni e le sue
     proposte; un amministratore vede le proposte in attesa e le accetta o le rifiuta con una motivazione. Solo
     l'accettazione cambia la base comune. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { aggiornaDaDecidere } from '../proposte'
import { onMounted, reactive, ref } from 'vue'
import { TIPI_DECISIONE, get, post, type Decisione, type Proposta } from '../api'
import { sessione } from '../sessione'

const decisioni = ref<Decisione[]>([])
const proposte = ref<Proposta[]>([])
const motivazioni = reactive<Record<number, string>>({})
const errore = ref('')

async function carica() {
  errore.value = ''
  try {
    ;[decisioni.value, proposte.value] = await Promise.all([get<Decisione[]>('decisioni/'), get<Proposta[]>('proposte/')])
  } catch (e) { errore.value = (e as Error).message }
}
onMounted(carica)

async function esito(p: Proposta, e: 'accettata' | 'rifiutata') {
  errore.value = ''
  try { await post(`proposte/${p.id}/esito/`, { esito: e, motivazione: motivazioni[p.id] ?? '' }); void aggiornaDaDecidere(); await carica() }
  catch (err) { errore.value = (err as Error).message }
}
const data = (s: string | null) => s ? new Date(s).toLocaleDateString('it-IT') : ''
</script>

<template>
  <section class="card" aria-labelledby="titolo-decisioni">
    <h2 id="titolo-decisioni">Le mie decisioni sulle schede</h2>
    <p class="muted small">Valgono solo nella tua vista: nelle schede e in Esplora con «le mie decisioni». Si cambiano dalla scheda.</p>
    <table v-if="decisioni.length">
      <thead><tr><th>Scheda</th><th>Decisione</th><th>Nota</th><th>Proposta</th></tr></thead>
      <tbody>
        <tr v-for="d in decisioni" :key="d.id">
          <td><RouterLink :to="`/schede/${d.entita}`">{{ d.entita_scheda.label }}</RouterLink></td>
          <td>{{ TIPI_DECISIONE[d.tipo] }} <RouterLink v-if="d.bersaglio_scheda" :to="`/schede/${d.bersaglio_scheda.id}`">{{ d.bersaglio_scheda.label }}</RouterLink></td>
          <td>{{ d.nota }}</td>
          <td>{{ d.proposta?.stato ?? '—' }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else class="muted">Nessuna decisione personale.</p>
  </section>

  <section class="card" aria-labelledby="titolo-proposte">
    <h2 id="titolo-proposte">{{ sessione.amministratore ? 'Proposte per la base comune' : 'Le mie proposte per la base comune' }}</h2>
    <p v-if="sessione.amministratore" class="muted small">Accettare una proposta cambia la base comune per tutti e la scheda ne
      conserva la storia; per rifiutare serve una motivazione, che chi ha proposto legge.</p>
    <table v-if="proposte.length">
      <thead><tr><th>Data</th><th v-if="sessione.amministratore">Da</th><th>Scheda</th><th>Proposta</th><th>Problemi segnalati</th><th>Esito</th></tr></thead>
      <tbody>
        <tr v-for="p in proposte" :key="p.id">
          <td>{{ data(p.creata_il) }}</td>
          <td v-if="sessione.amministratore">{{ p.autore_nome }}</td>
          <td><RouterLink :to="`/schede/${p.entita}`">{{ p.entita_scheda.label }}</RouterLink></td>
          <td>{{ TIPI_DECISIONE[p.tipo] }} <RouterLink v-if="p.bersaglio_scheda" :to="`/schede/${p.bersaglio_scheda.id}`">{{ p.bersaglio_scheda.label }}</RouterLink>
            <div v-if="p.nota" class="muted small">{{ p.nota }}</div></td>
          <td><ul v-if="p.avvisi.length" class="avvisi"><li v-for="a in p.avvisi" :key="a.codice">{{ a.messaggio }}</li></ul><span v-else class="muted">nessuno</span></td>
          <td>
            <template v-if="p.stato === 'in attesa' && sessione.amministratore">
              <input v-model="motivazioni[p.id]" type="text" placeholder="motivazione" :aria-label="`Motivazione per la proposta ${p.id}`" />
              <button type="button" @click="esito(p, 'accettata')">Accetta</button>
              <button type="button" class="secondary" @click="esito(p, 'rifiutata')">Rifiuta</button>
            </template>
            <template v-else>{{ p.stato }}<span v-if="p.decisa_da_nome" class="muted small"> · {{ p.decisa_da_nome }}, {{ data(p.decisa_il) }}</span>
              <div v-if="p.motivazione" class="muted small">{{ p.motivazione }}</div></template>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-else class="muted">Nessuna proposta.</p>
    <p v-if="errore" class="error">{{ errore }}</p>
  </section>
</template>

<style scoped>
.avvisi { margin: 0; padding-left: 1rem; font-size: .85rem; }
td input { width: 10rem; margin-bottom: .25rem; }
td button { font-size: .8rem; padding: .15rem .5rem; margin-right: .2rem; }
</style>
