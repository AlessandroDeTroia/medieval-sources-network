<!-- Che cosa cambia nella rete della fonte tra una versione e la precedente, con le reti personali più toccate (REQ-AGG-07).
     Per l'ultima versione si legge subito, per le altre a richiesta: il confronto ricalcola due reti.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { get, type ReteCambiata } from '../api'
import { cambiLegami, cambiRete } from '../versioni'
import Rotella from './Rotella.vue'

const props = defineProps<{ versione: number; fonte: number; subito?: boolean
  /** la versione è quella in uso: solo allora Esplora mostra questa rete */ inEsplora?: boolean }>()
const cambi = ref<ReteCambiata | null>(null)
const errore = ref('')
const inArrivo = ref(false)

async function carica() {
  errore.value = ''; inArrivo.value = true
  try { cambi.value = (await get<{ cambi: ReteCambiata | null }>(`versioni/${props.versione}/rete-cambiata/`)).cambi }
  catch (e) { errore.value = (e as Error).message } finally { inArrivo.value = false }
}
onMounted(() => { if (props.subito) void carica() })
</script>

<template>
  <div class="rete-toccata">
    <Rotella v-if="inArrivo" testo="Confronto le reti…" />
    <template v-else-if="cambi">
      <p v-if="!cambiRete(cambi).length">La rete della fonte resta la stessa.</p>
      <template v-else>
        <p><strong>Nella rete della fonte:</strong> {{ cambiRete(cambi).join(', ') }}.</p>
        <details v-if="cambi.piu_toccate.length" :open="inEsplora">
          <summary>Reti personali toccate<template v-if="cambi.reti_personali > cambi.piu_toccate.length">: le {{ cambi.piu_toccate.length }} più cambiate su {{ cambi.reti_personali.toLocaleString('it-IT') }}</template></summary>
          <ul><li v-for="p in cambi.piu_toccate" :key="p.id">
            <RouterLink v-if="inEsplora && p.presente" :to="{ name: 'esplora', query: { fonti: String(fonte), persona: String(p.id) } }">{{ p.nome }}</RouterLink>
            <template v-else>{{ p.nome }}</template><span class="muted">: {{ cambiLegami(p).join(', ') }}</span></li></ul>
        </details>
      </template>
    </template>
    <template v-else>
      <p v-if="errore" class="error">{{ errore }}</p>
      <button type="button" class="leggero" @click="carica">{{ errore ? 'Riprova' : 'Che cosa cambia nella rete' }}</button>
    </template>
  </div>
</template>

<style scoped>
.rete-toccata { margin-top: .35rem; font-weight: 400; }
.rete-toccata p { margin: 0 0 .15rem; }
summary { cursor: pointer; }
ul { margin: 0; padding-left: 1rem; }
.leggero { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; font-size: .85rem; padding: 0; min-height: 0; }
</style>
