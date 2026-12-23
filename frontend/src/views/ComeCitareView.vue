<!-- «Come citare» il portale, con la stessa forma di Textor (REQ-UI-48), dal piè di pagina (REQ-UI-52). La versione è
     quella del rilascio (CITATION.cff); l'indirizzo è sempre quello di CESURA, da qualunque nome si consulti il portale.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { CITAZIONE as Z, CREDITI as C, DOI, RILASCIO } from '../crediti'
</script>

<template>
  <article class="come-citare">
    <h1>Come citare</h1>
    <p class="citazione"><cite>{{ C.portale }}</cite>. {{ Z.descrizione }}, ideato e realizzato per
      <a :href="C.progettoUrl">{{ Z.ente }}</a> da {{ Z.autori }}, versione {{ RILASCIO.versione }},
      <template v-if="DOI"><a :href="DOI">{{ DOI }}</a>, </template>
      <a :href="Z.url">{{ Z.url }}</a></p>
    <p>Le edizioni restano dei rispettivi curatori, che ne hanno la responsabilità scientifica.</p>
  </article>
</template>

<style scoped>
.come-citare { max-width: 70ch; margin: 0 auto; overflow-wrap: anywhere; }
.citazione { padding: .8rem 1rem; border-left: 3px solid var(--rubric); background: var(--surface); }
</style>
