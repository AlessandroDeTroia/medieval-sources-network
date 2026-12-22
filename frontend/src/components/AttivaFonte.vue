<!-- Fonte attiva o disattivata (REQ-AGG-09). Disattivata, la fonte resta nella base con le sue versioni ma non conta da
     nessuna parte (schede, reti, Esplora, mappe, date, controlli) e non si aggiorna di notte. Lo stato si vede sempre,
     con chi l'ha spenta, quando e perché; solo un amministratore la spegne, con il motivo, o la riaccende.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Power, PowerOff } from 'lucide-vue-next'
import { ref } from 'vue'
import { post, type StatoVersioni } from '../api'

const props = defineProps<{ fonte: StatoVersioni; modifica: boolean }>()
const emit = defineEmits<{ cambiata: [StatoVersioni] }>()
const chiede = ref(false)
const motivo = ref('')
const errore = ref('')
const occupato = ref(false)
const data = (d: string | null | undefined) => (d ? new Date(d).toLocaleDateString('it-IT') : '')

async function imposta(attiva: boolean) {
  if (!attiva && !motivo.value.trim()) { errore.value = 'Scrivi il motivo: resta visibile a tutti gli amministratori.'; return }
  occupato.value = true; errore.value = ''
  try {
    const nuovo = await post<StatoVersioni>(`fonti/${props.fonte.fonte}/attiva/`, attiva ? { attiva } : { attiva, motivo: motivo.value.trim() })
    emit('cambiata', nuovo)
    chiede.value = false; motivo.value = ''
  } catch (e) { errore.value = (e as Error).message }
  finally { occupato.value = false }
}
</script>

<template>
  <div class="attiva-fonte" :class="{ spenta: fonte.attiva === false }">
    <p v-if="fonte.attiva === false" class="avviso forte" role="status">
      <PowerOff :size="15" aria-hidden="true" /> <strong>Fonte disattivata</strong><template v-if="fonte.disattivata_da"> da {{ fonte.disattivata_da }}</template><template v-if="fonte.disattivata_il"> il {{ data(fonte.disattivata_il) }}</template>:
      «{{ fonte.disattivata_motivo }}». Non conta in schede, reti, Esplora, mappe, date e controlli, e non si aggiorna di notte.
      <button v-if="modifica" type="button" class="secondary" :disabled="occupato" :aria-busy="occupato" @click="imposta(true)"><Power :size="14" aria-hidden="true" /> Riattiva</button>
    </p>
    <template v-else-if="modifica">
      <button type="button" class="secondary spegni" :aria-expanded="chiede" @click="chiede = !chiede; errore = ''">
        <PowerOff :size="14" aria-hidden="true" /> Disattiva la fonte</button>
      <form v-if="chiede" class="conferma" @submit.prevent="imposta(false)">
        <p class="small">Disattivata, «{{ fonte.titolo }}» resta nella base con tutte le versioni, ma non conta più da nessuna parte
          (schede, reti, Esplora, mappe, date, controlli) e non si aggiorna di notte. Si riattiva quando si vuole, com'era.</p>
        <label>Motivo <textarea v-model="motivo" rows="2" required placeholder="es. edizione importata per errore, da rivedere"></textarea></label>
        <p class="riga"><button type="submit" :disabled="occupato" :aria-busy="occupato">Disattiva</button>
          <button type="button" class="secondary" @click="chiede = false">Lascia attiva</button></p>
      </form>
    </template>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </div>
</template>

<style scoped>
.attiva-fonte { margin: .3rem 0 .6rem; }
.avviso { display: flex; flex-wrap: wrap; align-items: center; gap: .35rem; }
.avviso button, .spegni { display: inline-flex; align-items: center; gap: .3rem; font-size: .85rem; padding: .15rem .6rem; }
.conferma { margin-top: .5rem; border: 1px solid var(--line); border-radius: var(--radius); padding: .6rem .7rem; max-width: 42rem; }
.conferma textarea { width: 100%; }
.riga { display: flex; gap: .4rem; margin: .4rem 0 0; }
.small { font-size: .85rem; margin: 0 0 .4rem; }
</style>
