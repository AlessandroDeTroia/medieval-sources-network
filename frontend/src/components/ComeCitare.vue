<!-- «Come citare» il portale, in piccolo nel piè di pagina, con la stessa forma di Textor (REQ-UI-48). La versione è
     quella del rilascio (CITATION.cff); l'indirizzo è sempre quello di CESURA, da qualunque nome si consulti il portale.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { CITAZIONE as Z, CREDITI as C, RILASCIO } from '../crediti'
</script>

<template>
  <section class="come-citare" aria-label="Come citare">
    <p><strong>Come citare.</strong> {{ C.portale }} è stato ideato e sviluppato da {{ Z.autori }} per
      <a :href="C.progettoUrl">{{ Z.ente }}</a>. Chi lo usa, o pubblica ricerche realizzate con esso, è tenuto a citarne
      la fonte:</p>
    <p class="voce"><cite>{{ C.portale }}</cite>. {{ Z.descrizione }}, ideato e realizzato per {{ Z.ente }} da
      {{ Z.autori }}, versione {{ RILASCIO.versione }}, <a :href="Z.url">{{ Z.url }}</a></p>
    <p>Le edizioni restano dei rispettivi curatori, che ne hanno la responsabilità scientifica.</p>
  </section>
</template>
