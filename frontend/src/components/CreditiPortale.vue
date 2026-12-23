<!-- I crediti del portale con i collegamenti (REQ-NF-12): implementato da Alessandro De Troia, con la collaborazione
     del prof. Fulvio Delle Donne, nel contesto del progetto CESURA. Usato nella banda in alto e nelle note legali.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { tr } from '../lingua'
import { CREDITI as C } from '../crediti'
</script>

<template>
  <span class="crediti">{{ tr('Sito implementato da') }} <strong>{{ C.autore }}</strong>
    (<a :href="`mailto:${C.email}`">{{ C.email }}</a>, ORCID <a :href="C.orcidUrl">{{ C.orcid }}</a>{{ tr(') con la collaborazione del') }} <a :href="C.collaborazioneUrl">{{ C.collaborazione }}</a>
    {{ tr('nel contesto del progetto') }} <a :href="C.progettoUrl">{{ C.progetto }}</a></span>
</template>
