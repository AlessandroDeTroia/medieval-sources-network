<!-- Le decisioni personali sulle schede (REQ-MOD-08): valgono solo nella vista di chi le ha prese, si cambiano dalla
     scheda; accanto, che cosa è successo alla proposta per la base comune, se c'è (REQ-MOD-10).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { TIPI_DECISIONE, get, type Decisione } from '../api'
import Rotella from './Rotella.vue'

const decisioni = ref<Decisione[]>([])
const errore = ref('')
const caricato = ref(false)
onMounted(async () => {
  try { decisioni.value = await get<Decisione[]>('decisioni/') } catch (e) { errore.value = (e as Error).message }
  caricato.value = true
})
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
          <td>{{ d.proposta?.stato ?? '—' }}<span v-if="d.proposta?.motivazione" class="muted small"> · {{ d.proposta.motivazione }}</span></td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="!caricato"><Rotella testo="Carico le tue decisioni…" /></p>
    <p v-else-if="!errore" class="muted">Nessuna decisione personale.</p>
    <p v-if="errore" class="error">{{ errore }}</p>
  </section>
</template>
