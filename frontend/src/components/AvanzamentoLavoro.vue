<!-- Avanzamento di un lavoro lungo e, per chi può, il comando per interromperlo (REQ-ARR-29): barra con la quota,
     fase, tempo trascorso e stima di quello che resta (Myers 1985, doi:10.1145/317456.317459). L'interruzione chiede
     una conferma nella pagina stessa, perché annulla tutte le modifiche del lavoro; nessuna finestra di dialogo.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { CircleStop } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import type { Avanzamento } from '../api'
import { restano } from '../attivita'

const props = defineProps<{ avanzamento?: Avanzamento | null; interrompibile?: boolean; inCoda?: boolean }>()
const emit = defineEmits<{ interrompi: [] }>()
const conferma = ref(false)
const inviata = ref(false)
const chiesta = computed(() => inviata.value || !!props.avanzamento?.interruzione_chiesta)
const percento = computed(() => Math.round((props.avanzamento?.quota ?? 0) * 100))
const trascorsi = computed(() => {
  const s = Math.round(props.avanzamento?.trascorsi_s ?? 0)
  return s < 60 ? `${s} s` : s < 3600 ? `${Math.round(s / 60)} min` : `${Math.floor(s / 3600)} h ${Math.round((s % 3600) / 60)} min`
})
function interrompi() {
  conferma.value = false
  inviata.value = true
  emit('interrompi')
}
</script>

<template>
  <div class="avanzamento">
    <template v-if="avanzamento">
      <div class="barra" role="progressbar" :aria-valuenow="percento" aria-valuemin="0" aria-valuemax="100"
           :aria-label="`Completamento ${percento}%`"><span :style="{ width: `${percento}%` }"></span></div>
      <p class="righe"><strong>{{ percento }}%</strong><template v-if="avanzamento.fase"> · {{ avanzamento.fase }}</template>
        · da {{ trascorsi }} · {{ restano(avanzamento.restano_s) }}</p>
    </template>
    <p v-else-if="inCoda" class="righe">In coda: parte appena il lavoro precedente finisce.</p>
    <p v-else class="righe">In corso: l'avanzamento compare appena il lavoro lo segnala.</p>
    <template v-if="interrompibile">
      <p v-if="chiesta" class="righe chiesta" role="status">Interruzione chiesta: si ferma al prossimo passo e annulla le modifiche.</p>
      <p v-else-if="conferma" class="conferma" role="group" aria-label="Conferma dell'interruzione">
        Interrompere? Le modifiche ancora in corso saranno annullate; quelle già concluse restano.
        <button type="button" class="critico" @click="interrompi">Sì, interrompi</button>
        <button type="button" class="secondary" @click="conferma = false">No, continua</button>
      </p>
      <button v-else type="button" class="secondary ferma" @click="conferma = true">
        <CircleStop :size="16" aria-hidden="true" /> Interrompi</button>
    </template>
  </div>
</template>

<style scoped>
.avanzamento { display: flex; flex-direction: column; gap: .3rem; margin-top: .3rem; }
.barra { height: .45rem; border-radius: 999px; background: var(--line); overflow: hidden; }
.barra span { display: block; height: 100%; background: var(--accent); transition: width .4s ease; }
.righe { margin: 0; font-size: .82rem; color: var(--muted); max-width: none; }
.righe strong { color: var(--ink); }
.chiesta { color: var(--crit); }
.conferma { margin: 0; font-size: .85rem; display: flex; flex-wrap: wrap; align-items: center; gap: .4rem; max-width: none; }
.conferma button, .ferma { min-height: 0; padding: .2rem .55rem; font-size: .82rem; }
.ferma { align-self: flex-start; display: inline-flex; gap: .3rem; align-items: center; }
.critico { background: var(--crit); color: #fff; border-color: var(--crit); }
@media (pointer: coarse) { .conferma button, .ferma { min-height: 44px; padding: .2rem .8rem; } }
@media (prefers-reduced-motion: reduce) { .barra span { transition: none; } }
</style>
