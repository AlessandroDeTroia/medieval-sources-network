<!-- Le versioni di una fonte (REQ-AGG-08): quale si usa, chi l'ha scelta e perché, che cosa cambia ciascuna rispetto alla
     precedente nel testo (REQ-VAL-16) e nella rete (REQ-AGG-07); un amministratore ne fissa una precedente o disattiva
     la fonte (REQ-AGG-09), sempre con il motivo. Una versione fissata mostra che ne esiste una più recente: visibilità dello stato e prevenzione degli errori
     (Nielsen e Molich 1990, doi:10.1145/97243.97281). Si apre sotto la riga dell'edizione (REQ-UI-39).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { STATIC, post, type StatoVersioni } from '../api'
import { sessione } from '../sessione'
import { cambiamenti, piuRecente } from '../versioni'
import AttivaFonte from './AttivaFonte.vue'
import ReteToccata from './ReteToccata.vue'

const props = defineProps<{ fonte: StatoVersioni }>()
const emit = defineEmits<{ cambiata: [StatoVersioni] }>()
const f = computed(() => props.fonte)
const scelta = ref<number | null>(props.fonte.in_uso)
const motivo = ref('')
const esito = ref('')
const inviando = ref(false)
watch(() => props.fonte.in_uso, v => { scelta.value = v })

const data = (d: string | null) => (d ? new Date(d).toLocaleDateString('it-IT') : '')
const pct = (x: number | null) => (x === null || x === undefined ? '–' : `${Math.round(x * 100)}%`)
const amministra = computed(() => !STATIC && sessione.value.amministratore)
const modifica = computed(() => amministra.value && f.value.versioni.length > 1)
const cambiata = computed(() => scelta.value !== f.value.in_uso)
const serveMotivo = computed(() => scelta.value !== f.value.ultima)

async function salva(versione: number | null) {
  esito.value = ''
  inviando.value = true
  try {
    const nuovo = await post<StatoVersioni>(`fonti/${f.value.fonte}/versione-in-uso/`,
      { versione, motivo: versione === null ? '' : motivo.value })
    emit('cambiata', nuovo)
    scelta.value = nuovo.in_uso
    motivo.value = ''
    esito.value = nuovo.fissata ? 'Versione fissata.' : 'Si usa di nuovo l\'ultima versione.'
  } catch (e) { esito.value = (e as Error).message } finally { inviando.value = false }
}
</script>

<template>
  <div class="fonte-versioni">
    <AttivaFonte :fonte="f" :modifica="amministra" @cambiata="n => emit('cambiata', n)" />
    <p v-if="!f.versioni.length" class="muted">Nessuna versione importata.</p>
    <p v-else-if="f.fissata" class="avviso forte" role="status">
      In uso una versione precedente, scelta da {{ f.scelta_da ?? 'un amministratore' }} il {{ data(f.scelta_il) }}:
      «{{ f.motivo }}». Esiste una versione più recente: <strong>{{ piuRecente(f)?.etichetta }}</strong>
      ({{ data(piuRecente(f)?.importata ?? null) }}).
    </p>
    <p v-else class="muted">In uso l'ultima versione importata.</p>
    <div v-if="f.versioni.length" class="tabella"><table>
      <thead><tr><th v-if="modifica"><span class="sr-only">Scelta</span></th><th>Versione</th><th>Importata</th>
        <th>Esito</th><th class="num">Conformità allo schema</th><th>Rispetto alla precedente</th></tr></thead>
      <tbody>
        <tr v-for="v in f.versioni" :key="v.id" :class="{ 'in-uso': v.id === f.in_uso }">
          <td v-if="modifica"><input :id="`v-${f.fonte}-${v.id}`" v-model="scelta" type="radio"
                                        :name="`versione-${f.fonte}`" :value="v.id"></td>
          <td><label :for="`v-${f.fonte}-${v.id}`"><code>{{ v.etichetta }}</code></label>
            <span v-if="v.id === f.in_uso" class="tag accettato">in uso</span>
            <span v-if="v.id === f.ultima" class="tag">ultima</span></td>
          <td>{{ data(v.importata) }}</td>
          <td>{{ v.esito }}</td>
          <td class="num">{{ pct(v.conformita_schema) }}</td>
          <td><span v-if="!v.confronto" class="muted">prima versione</span>
            <ul v-else class="cambiamenti"><li v-for="c in cambiamenti(v.confronto)" :key="c">{{ c }}</li></ul>
            <ReteToccata v-if="v.confronto && !STATIC" :versione="v.id" :fonte="f.fonte" :subito="v.id === f.ultima"
                         :in-esplora="v.id === f.in_uso && f.attiva !== false" /></td>
        </tr>
      </tbody>
    </table></div>
    <form v-if="modifica" class="scelta" @submit.prevent="salva(scelta === f.ultima ? null : scelta)">
      <label v-if="cambiata && serveMotivo">Motivo (obbligatorio)
        <textarea v-model="motivo" rows="2" required placeholder="Perché si usa questa versione e non l'ultima"></textarea>
      </label>
      <button type="submit" :disabled="!cambiata || (serveMotivo && !motivo.trim()) || inviando" :aria-busy="inviando">
        {{ serveMotivo ? 'Usa la versione scelta' : 'Torna all\'ultima versione' }}</button>
      <span v-if="esito" role="status" class="muted"> {{ esito }}</span>
    </form>
  </div>
</template>

<style scoped>
.tabella { overflow-x: auto; position: relative; }
tr.in-uso td { font-weight: 600; }
.cambiamenti { margin: 0; padding-left: 1rem; }
.scelta { margin-top: .6rem; display: flex; flex-wrap: wrap; gap: .6rem; align-items: end; }
.scelta label { display: flex; flex-direction: column; flex: 1 1 22rem; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>
