<!-- Dopo aver unito o diviso delle schede: quanto cambiano centralità e comunità (REQ-VAL-22). A richiesta, perché il
     confronto ricalcola due reti.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { ref } from 'vue'
import { get, type EffettoCorrezione } from '../api'
import { fraseComunita, fraseRete, postoIntermediario } from '../correzione'
import Rotella from './Rotella.vue'

const props = defineProps<{ anomalia: number }>()
const effetto = ref<EffettoCorrezione | null>(null)
const errore = ref('')
const inArrivo = ref(false)

async function carica() {
  errore.value = ''; inArrivo.value = true
  try { effetto.value = await get<EffettoCorrezione>(`anomalie/${props.anomalia}/effetto-rete/`) }
  catch (e) { errore.value = (e as Error).message } finally { inArrivo.value = false }
}
</script>

<template>
  <div class="effetto-rete" aria-live="polite">
    <Rotella v-if="inArrivo" testo="Confronto la rete prima e dopo…" />
    <template v-else-if="effetto">
      <h4>Quanto cambia la rete</h4>
      <div class="scorre">
        <table>
          <thead><tr><th scope="col"></th><th scope="col">Scheda</th><th scope="col">Legami</th><th scope="col">Posto per legami</th><th scope="col">Posto come intermediario</th></tr></thead>
          <tbody>
            <template v-for="q in (['prima', 'dopo'] as const)" :key="q">
              <tr v-for="(s, i) in effetto[q].schede" :key="`${q}-${s.id}`" :class="q">
                <th v-if="!i" scope="rowgroup" :rowspan="effetto[q].schede.length">{{ q === 'prima' ? 'Prima' : 'Dopo' }}</th>
                <td><RouterLink :to="`/schede/${s.id}`">{{ s.nome }}</RouterLink></td>
                <td>{{ s.grado.toLocaleString('it-IT') }}</td><td>{{ s.posti.grado }}º</td><td>{{ postoIntermediario(s) }}</td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
      <p v-if="effetto.altre.length">Altre schede che cambiano posto come intermediario:
        <template v-for="(x, i) in effetto.altre" :key="x.id"><template v-if="i">, </template><RouterLink :to="`/schede/${x.id}`">{{ x.nome }}</RouterLink> (prima {{ x.prima }}º, ora {{ x.dopo }}º)</template>.</p>
      <p v-else>Nessun'altra scheda tra le prime cambia posto come intermediario.</p>
      <p>{{ fraseComunita(effetto).join(' ') }}</p>
      <p class="muted">{{ fraseRete(effetto) }}</p>
    </template>
    <template v-else>
      <p v-if="errore" class="error" role="alert">{{ errore }}</p>
      <button type="button" class="leggero" @click="carica">{{ errore ? 'Riprova' : 'Quanto cambia la rete' }}</button>
    </template>
  </div>
</template>

<style scoped>
.effetto-rete { margin: .5rem 0; font-size: .9rem; min-width: 0; }
h4 { margin: 0 0 .25rem; font-size: 1rem; }
p { margin: .3rem 0; }
.scorre { overflow-x: auto; }
table { border-collapse: collapse; }
th, td { text-align: left; padding: .2rem .9rem .2rem 0; vertical-align: top; }
tbody tr.dopo:has(th) > * { border-top: 1px solid var(--line); }
.leggero { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; padding: 0; min-height: 0; }
</style>
