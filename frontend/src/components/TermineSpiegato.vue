<!-- Un termine delle statistiche con il suo valore e la definizione, mostrati al passaggio del puntatore,
     al tocco o con il tasto Tab (REQ-CMP-10). La definizione è collegata con aria-describedby, così la legge
     anche un lettore di schermo. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { useId } from 'vue'

defineProps<{ t: string; valore: string; spiega: string }>()
const id = useId()
</script>

<template>
  <span class="termine" tabindex="0" :aria-describedby="id">{{ t }}<span :id="id" role="tooltip" class="suggerimento"><strong>{{ valore }}</strong>: {{ spiega }}</span></span>
</template>

<style scoped>
.termine { position: relative; border-bottom: 1px dotted currentColor; cursor: help; }
.termine:focus-visible { outline: 2px solid var(--accent, #7a2e1d); outline-offset: 1px; border-radius: 2px; }
.suggerimento {
  position: absolute; z-index: 20; left: 50%; bottom: calc(100% + .4rem); transform: translateX(-50%);
  width: max-content; max-width: min(19rem, 80vw); padding: .45rem .6rem; border-radius: 4px;
  background: var(--ink, #1f1d1a); color: var(--surface, #fff); font-size: .8rem; line-height: 1.35; font-weight: 400;
  text-align: left; white-space: normal; box-shadow: 0 2px 8px rgb(0 0 0 / .2);
  /* nascosto fuori dal disegno: invisibile ma largo farebbe scorrere la pagina di lato; il lettore di schermo
     lo legge lo stesso, attraverso aria-describedby */
  display: none;
  pointer-events: none;
}
.suggerimento strong { font-weight: 600; }
.termine:hover .suggerimento, .termine:focus .suggerimento { display: block; }
</style>
