<!-- Una scelta sì/no nei filtri di Esplora come etichetta (REQ-UI-26): accesa, si vede con la × per toglierla;
     spenta, c'è «+ …» per aggiungerla. Così menzioni inferite e date ereditate si comportano come fonti e persone.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
defineProps<{ attiva: boolean; testo: string; aggiungi: string; togli: string }>()
const emit = defineEmits<{ cambia: [boolean] }>()
</script>

<template>
  <span v-if="attiva" class="scelta-filtro accesa">
    <span><slot>{{ testo }}</slot></span>
    <button type="button" class="togli" :aria-label="togli" :title="togli" @click="emit('cambia', false)">×</button>
  </span>
  <button v-else type="button" class="scelta-filtro aggiungi" @click="emit('cambia', true)">+ {{ aggiungi }}</button>
</template>

<style scoped>
.scelta-filtro { display: inline-flex; align-items: center; gap: .15rem; border-radius: 999px; font-size: .85rem; margin: .1rem 0 .3rem; }
.accesa { background: var(--highlight); border: 1px solid var(--line); padding: .1rem .2rem .1rem .6rem; }
.aggiungi { border: 1px dashed var(--line); background: transparent; color: var(--link); padding: .15rem .6rem; cursor: pointer; font: inherit; font-size: .85rem; min-height: 0; }
.aggiungi:hover, .aggiungi:focus-visible { border-color: var(--accent); }
.togli { border: 0; background: transparent; color: var(--ink); font-size: 1rem; line-height: 1; padding: .1rem .35rem; min-width: 0; min-height: 0; cursor: pointer; }
.togli:hover, .togli:focus-visible { color: var(--crit); }
</style>
