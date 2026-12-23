<!-- «Come citare» il portale, in piccolo nel piè di pagina (REQ-UI-48). Versione e anno sono quelli del rilascio
     (CITATION.cff); l'indirizzo è quello da cui si consulta il portale.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { AUTORI_CITAZIONE, CREDITI as C, RILASCIO } from '../crediti'

const indirizzo = window.location.origin
const anno = RILASCIO.data.slice(0, 4)
const oggi = new Date().toLocaleDateString('it-IT', { dateStyle: 'long' })
</script>

<template>
  <p class="come-citare"><strong>Come citare:</strong>
    {{ AUTORI_CITAZIONE.join(', ') }}, <cite>{{ C.portale }}</cite>, versione {{ RILASCIO.versione }}, {{ anno }},
    progetto {{ C.progetto }}, <a :href="indirizzo">{{ indirizzo }}</a> (consultato il {{ oggi }}).</p>
</template>
