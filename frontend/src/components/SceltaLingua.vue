<!-- Scelta della lingua, dalla testata di ogni pagina (REQ-UI-57). Le lingue sono scritte ciascuna nella propria, senza
     bandiere, che indicano Paesi e non lingue. Cambiando lingua si resta sulla stessa pagina, con gli stessi filtri.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Languages } from 'lucide-vue-next'
import { LINGUA, LINGUE, cambiaLingua, tr, type Lingua } from '../lingua'
</script>

<template>
  <span class="scelta-lingua" :title="tr('Lingua')">
    <Languages :size="18" aria-hidden="true" /><span aria-hidden="true">{{ LINGUA.toUpperCase() }}</span>
    <select :value="LINGUA" :aria-label="tr('Lingua')" @change="cambiaLingua(($event.target as HTMLSelectElement).value as Lingua)">
      <option v-for="l in LINGUE" :key="l.id" :value="l.id" :lang="l.id">{{ l.nome }}</option>
    </select>
  </span>
</template>

<style scoped>
/* il menu è quello del browser, trasparente sopra la sigla: su ogni schermo occupa poco e si apre al tocco */
.scelta-lingua { position: relative; display: inline-flex; align-items: center; gap: .25rem; padding: .3rem .5rem; border-radius: 999px; font-size: .85rem; color: var(--ink); }
.scelta-lingua:hover { background: var(--highlight); }
.scelta-lingua:focus-within { outline: 2px solid var(--accent); outline-offset: 1px; }
select { position: absolute; inset: 0; width: 100%; min-height: 0; height: 100%; opacity: 0; cursor: pointer; }
</style>
