<!-- Perché un luogo di GeoNames è proposto per una scheda (REQ-ARR-16): nome cercato, distanza dai luoghi citati accanto,
     certezza e omonimi scartati. Righe di un elenco di definizioni: sta dentro un <dl>.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import type { LuogoGeonames } from '../api'
import { urlArchivio } from '../etichette'

defineProps<{ luogo: Partial<LuogoGeonames> }>()
const CERTEZZA: Record<string, string> = { medium: 'media', low: 'bassa: un solo luogo accanto' }
</script>

<template>
  <dt>Nome cercato</dt><dd>«{{ luogo.nome_cercato }}»</dd>
  <dt>Coordinate</dt><dd>{{ luogo.lat }}, {{ luogo.lon }}</dd>
  <dt>Distanza</dt><dd>{{ luogo.distanza_km?.toLocaleString('it-IT') }} km dal centro dei luoghi citati
    {{ luogo.contesto === 'passo' ? 'negli stessi passi' : 'negli stessi documenti' }} ({{ luogo.luoghi_vicini }}): {{ luogo.vicini?.join(', ') }}</dd>
  <dt>Certezza</dt><dd>{{ CERTEZZA[luogo.certezza ?? ''] ?? luogo.certezza }}</dd>
  <template v-if="luogo.altri?.length"><dt>Omonimi più lontani</dt>
    <dd><template v-for="(a, i) in luogo.altri" :key="a.id">{{ i ? ', ' : '' }}<a :href="urlArchivio('geonames', a.id)" rel="noopener" target="_blank">{{ a.etichetta }}</a></template></dd></template>
</template>

<style scoped>
dt { color: var(--muted); } dd { margin: 0; }
</style>
