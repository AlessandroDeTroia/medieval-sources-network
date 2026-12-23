<!-- Scelta della lingua, dalla testata di ogni pagina (REQ-UI-57): un pulsante con la sigla e una tendina come quella
     dell'utente. Le lingue sono scritte ciascuna nella propria, senza bandiere, che indicano Paesi e non lingue; quella
     in uso ha la spunta. Sono collegamenti veri alla stessa pagina, con gli stessi filtri: si aprono anche in un'altra
     scheda. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Check, Globe } from 'lucide-vue-next'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { LINGUA, LINGUE, cambiaLingua, conLingua, tr, type Lingua } from '../lingua'

const aperto = ref(false)
const radice = ref<HTMLElement | null>(null)
const pulsante = ref<HTMLButtonElement | null>(null)
/** L'indirizzo di questa pagina nel momento in cui si apre la tendina: i filtri lo cambiano mentre si naviga. */
const qui = ref('')
function apriChiudi() {
  qui.value = window.location.pathname
  aperto.value = !aperto.value
}
const verso = (l: Lingua) => conLingua(qui.value, l) + window.location.search + window.location.hash
function scegli(ev: MouseEvent, l: Lingua) {
  if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.button) return     // in un'altra scheda: ci pensa il browser
  ev.preventDefault()
  aperto.value = false
  if (l !== LINGUA) cambiaLingua(l)
}
function fuori(ev: Event) {
  if (aperto.value && !radice.value?.contains(ev.target as Node)) aperto.value = false
}
function tasto(ev: KeyboardEvent) {
  if (ev.key === 'Escape' && aperto.value) { aperto.value = false; pulsante.value?.focus() }
}
// in cattura: il menu dell'utente ferma il clic sul suo pulsante, e le due tendine resterebbero aperte insieme
onMounted(() => { document.addEventListener('click', fuori, true); document.addEventListener('focusin', fuori); document.addEventListener('keydown', tasto) })
onBeforeUnmount(() => { document.removeEventListener('click', fuori, true); document.removeEventListener('focusin', fuori); document.removeEventListener('keydown', tasto) })
</script>

<template>
  <div ref="radice" class="scelta-lingua">
    <button ref="pulsante" type="button" class="apri" :aria-label="`${tr('Lingua')}: ${LINGUE.find(l => l.id === LINGUA)?.nome}`" :title="tr('Lingua')"
            :aria-expanded="aperto" aria-controls="menu-lingua" @click="apriChiudi">
      <Globe :size="20" aria-hidden="true" /><span aria-hidden="true">{{ LINGUA.toUpperCase() }}</span>
    </button>
    <ul v-if="aperto" id="menu-lingua" class="tendina">
      <li v-for="l in LINGUE" :key="l.id">
        <a class="voce" :href="verso(l.id)" :lang="l.id" :hreflang="l.id" :aria-current="l.id === LINGUA ? 'true' : undefined" @click="scegli($event, l.id)">
          {{ l.nome }}<Check v-if="l.id === LINGUA" :size="18" aria-hidden="true" /></a>
      </li>
    </ul>
  </div>
</template>

<style scoped>
/* come «Accedi» e la tendina di MenuUtente.vue */
.scelta-lingua { position: relative; }
.apri { display: inline-flex; align-items: center; gap: .3rem; padding: .3rem .5rem; border: 0; border-radius: 999px; background: none; color: var(--ink); font: inherit; cursor: pointer; }
.apri:hover, .apri[aria-expanded='true'] { background: var(--highlight); }
.tendina { position: absolute; right: 0; top: calc(100% + .4rem); z-index: 50; min-width: 11rem; margin: 0; padding: .3rem 0; list-style: none;
  background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 8px; box-shadow: 0 10px 30px rgb(0 0 0 / .18); }
.voce { display: flex; align-items: center; justify-content: space-between; gap: .6rem; padding: .55rem .9rem; color: inherit; text-decoration: none; }
.voce:hover { background: var(--highlight); }
.voce[aria-current] { font-weight: 700; }
.voce svg { color: var(--accent); }
@media (pointer: coarse) { .voce { min-height: 44px; } }
</style>
