<!-- Rotellina di attesa (REQ-UI-37): dove non c'è ancora niente da mostrare, dice che la risposta sta arrivando e, con
     «testo», che cosa si aspetta. Su pulsanti, campi, tabelle ed elenchi già presenti basta aria-busy (attesa.ts).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { tr } from '../lingua'

defineProps<{ testo?: string }>()
</script>

<template>
  <span class="rotella-riga muted" role="status"><span class="rotella" aria-hidden="true"></span><span
    :class="{ 'sr-only': !testo }">{{ testo || tr('Caricamento in corso') }}</span></span>
</template>
