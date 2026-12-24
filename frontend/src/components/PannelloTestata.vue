<!-- Pannello delle notifiche e delle attività (REQ-UI-18, REQ-UI-29), che si apre da un'icona della testata. Al computer
     è una tendina sotto l'icona. Sul telefono (REQ-UI-64) l'icona non è sul bordo e una tendina larga quanto lo schermo
     ne usciva a sinistra: lì è un foglio in basso, sopra la barra delle sezioni, con un pulsante per chiuderlo; in
     orizzontale sta a destra, alto quanto lo schermo. Si chiude anche con Esc o toccando fuori.
     Va messo accanto al suo pulsante, nello stesso elemento: un clic lì non conta come «fuori».
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { X } from 'lucide-vue-next'
import { onBeforeUnmount, onMounted, ref } from 'vue'

defineProps<{ id: string; titolo: string }>()
const emit = defineEmits<{ chiudi: [] }>()
const pannello = ref<HTMLElement | null>(null)

/** Chiuso con un comando, il fuoco torna al pulsante; chi tocca altrove è già altrove. */
function chiudi() {
  pannello.value?.parentElement?.querySelector<HTMLElement>('button[aria-expanded]')?.focus()
  emit('chiudi')
}
function fuori(ev: MouseEvent) {
  if (!pannello.value?.parentElement?.contains(ev.target as Node)) emit('chiudi')
}
function tasto(ev: KeyboardEvent) { if (ev.key === 'Escape') chiudi() }
// in cattura: il menu dell'utente ferma il clic sul suo pulsante, e resterebbero aperti insieme
onMounted(() => { document.addEventListener('click', fuori, true); document.addEventListener('keydown', tasto); pannello.value?.focus() })
onBeforeUnmount(() => { document.removeEventListener('click', fuori, true); document.removeEventListener('keydown', tasto) })
</script>

<template>
  <div class="velo" @click="chiudi"></div>
  <div :id="id" ref="pannello" class="pannello" role="dialog" :aria-label="titolo" tabindex="-1">
    <div class="testa">
      <strong>{{ titolo }}</strong>
      <div class="accanto"><slot name="testa" /></div>
      <button type="button" class="chiudi" aria-label="Chiudi" title="Chiudi" @click="chiudi"><X :size="20" aria-hidden="true" /></button>
    </div>
    <slot />
  </div>
</template>

<style scoped>
.velo, .chiudi { display: none; }
.pannello { position: absolute; right: 0; top: calc(100% + .4rem); z-index: 50; width: min(28rem, 92vw); max-height: 70vh; overflow: auto; overscroll-behavior: contain;
  background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 8px; box-shadow: 0 10px 30px rgb(0 0 0 / .18); }
.pannello:focus { outline: none; }
.testa { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: .5rem; padding: .7rem .9rem; border-bottom: 1px solid var(--line);
  position: sticky; top: 0; z-index: 1; background: var(--surface); }
.accanto { display: contents; }
@media (max-width: 640px), (max-width: 1023px) and (max-height: 559px) {
  .velo { display: block; position: fixed; inset: 0; z-index: 49; background: rgb(0 0 0 / .4); touch-action: none; }
  .pannello { position: fixed; inset: auto .4rem calc(var(--sotto, 0px) + .4rem); width: auto; max-height: 75svh; border-radius: 12px; }
  .testa { padding: .3rem .4rem .5rem .9rem; gap: 0 .5rem; }
  .testa strong { flex: 1; font-size: 1.05rem; }
  .chiudi { display: inline-flex; align-items: center; justify-content: center; width: 44px; min-height: 44px; padding: 0; background: none; border: 0; color: var(--ink); cursor: pointer; }
  .accanto { display: flex; flex-wrap: wrap; order: 1; flex-basis: 100%; justify-content: space-between; align-items: center; gap: 0 .8rem; padding-right: .5rem; }
  .accanto:empty { display: none; }
}
@media (min-width: 641px) and (max-width: 1023px) and (max-height: 559px) {
  .pannello { inset: .4rem calc(env(safe-area-inset-right) + .4rem) .4rem auto; width: 28rem; max-height: none; }
}
</style>
