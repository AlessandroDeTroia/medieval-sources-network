<!-- Il bordo tra due sezioni, da trascinare con il mouse o col dito (REQ-UI-60). Da tastiera: frecce per spostarlo, con
     Maiusc a passi più lunghi; Invio, o un doppio clic, torna alla misura iniziale. Le misure le applica chi lo usa: qui si
     dice solo quanto si è spostato, al più una volta per fotogramma. È un «separator» regolabile (WAI-ARIA, window splitter).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'
import { tr } from '../lingua'

const props = defineProps<{
  etichetta: string
  /** true: il bordo è una riga e si sposta in alto o in basso */
  orizzontale?: boolean
  /** da 0 a 100, per i lettori di schermo */
  valore: number
}>()
const emit = defineEmits<{ inizia: []; sposta: [px: number]; fissa: []; ripristina: [] }>()
const preso = ref(false)
let da = 0, ultimo = 0, fotogramma = 0

const punto = (e: PointerEvent) => (props.orizzontale ? e.clientY : e.clientX)
function applica() { fotogramma = 0; emit('sposta', ultimo - da) }
function prendi(e: PointerEvent) {
  if (e.button) return
  const el = e.currentTarget as HTMLElement
  el.setPointerCapture?.(e.pointerId)
  da = ultimo = punto(e); preso.value = true
  emit('inizia')
}
function muovi(e: PointerEvent) {
  if (!preso.value) return
  ultimo = punto(e)
  if (!fotogramma) fotogramma = requestAnimationFrame(applica)
}
function lascia() {
  if (!preso.value) return
  if (fotogramma) { cancelAnimationFrame(fotogramma); applica() }
  preso.value = false
  if (ultimo !== da) emit('fissa')                   // un clic senza spostamento non è una scelta
}
function tasto(e: KeyboardEvent) {
  const [meno, piu] = props.orizzontale ? ['ArrowUp', 'ArrowDown'] : ['ArrowLeft', 'ArrowRight']
  if (e.key === 'Enter') { e.preventDefault(); emit('ripristina'); return }
  if (e.key !== meno && e.key !== piu) return
  e.preventDefault()
  emit('inizia'); emit('sposta', (e.key === piu ? 1 : -1) * (e.shiftKey ? 64 : 16)); emit('fissa')
}
onBeforeUnmount(() => cancelAnimationFrame(fotogramma))
</script>

<template>
  <div class="bordo" :class="{ orizzontale, preso }" role="separator" tabindex="0" :aria-orientation="orizzontale ? 'horizontal' : 'vertical'"
       :aria-label="etichetta" :aria-valuenow="Math.round(valore)" aria-valuemin="0" aria-valuemax="100"
       :title="tr('Trascina per cambiare lo spazio; doppio clic per la misura iniziale')"
       @pointerdown="prendi" @pointermove="muovi" @pointerup="lascia" @pointercancel="lascia" @lostpointercapture="lascia"
       @dblclick="emit('ripristina')" @keydown="tasto"></div>
</template>

<style scoped>
.bordo { position: relative; z-index: 4; cursor: col-resize; touch-action: none; user-select: none; -webkit-user-select: none; border-radius: 4px; }
.bordo.orizzontale { cursor: row-resize; }
/* la presa: un trattino al centro, che si accende al passaggio */
.bordo::after { content: ''; position: absolute; inset: 0; margin: auto; width: 4px; height: 36px; border-radius: 2px; background: var(--muted); opacity: .45; }
.bordo.orizzontale::after { width: 36px; height: 4px; }
.bordo:hover, .bordo.preso { background: var(--highlight); }
.bordo:hover::after, .bordo.preso::after, .bordo:focus-visible::after { background: var(--accent); opacity: 1; }
.bordo:focus-visible { outline: 2px solid var(--link); outline-offset: -1px; }
</style>
