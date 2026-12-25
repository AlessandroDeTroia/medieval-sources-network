<!-- Le tre date insieme (REQ-MOD-06): quando il fatto, quando il documento che lo attesta, quando fu scritta l'opera;
     ognuna con la certezza e, se il passo non dice quando, lo si legge. Un fatto posteriore al suo testo è segnalato.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { computed } from 'vue'
import { tr } from '../lingua'
import { AVVISI, voci, type TreDate } from '../tre-date'

const props = defineProps<{ date: TreDate }>()
const righe = computed(() => voci(props.date))
</script>

<template>
  <div class="tre-date small">
    <dl :aria-label="tr('Date del fatto, del documento e della redazione')">
      <div v-for="r in righe" :key="r.codice" :class="r.codice">
        <dt>{{ r.nome }}</dt>
        <dd>{{ r.data }}<span v-if="r.nota" class="muted">{{ ` (${r.nota})` }}</span></dd>
      </div>
    </dl>
    <p v-for="a in date.avvisi ?? []" :key="a" class="avviso">{{ AVVISI[a] ?? a }}</p>
  </div>
</template>

<style scoped>
.tre-date { flex-basis: 100%; min-width: 0; }
dl { display: flex; flex-wrap: wrap; gap: .1rem 1rem; margin: 0; }
dl div { display: flex; flex-wrap: wrap; gap: 0 .35rem; min-width: 0; }
dt { color: var(--muted); } dd { margin: 0; }
.avviso { margin: .15rem 0 0; color: var(--warn); }
</style>
