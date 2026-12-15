<!-- Indicatori di qualità e confronto con la versione precedente, per la versione in uso di una fonte (REQ-UI-27).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { X } from 'lucide-vue-next'
import type { SourceVersion } from '../api'
import ConfrontoVersione from './ConfrontoVersione.vue'
import IconaAzione from './IconaAzione.vue'

defineProps<{ versione: SourceVersion; nome: string; etichetta: string }>()
const emit = defineEmits<{ chiudi: [] }>()
const fmt = (v: number | null) => (v === null || v === undefined ? '–' : Number.isInteger(v) ? String(v) : v.toFixed(3))
</script>

<template>
  <section class="qualita" :aria-label="`Indicatori di qualità: ${nome}`">
    <div class="testa"><h4>Indicatori di qualità · versione {{ etichetta }}</h4>
      <IconaAzione :icona="X" etichetta="Chiudi gli indicatori" variante="tenue" lato="destra" @click="emit('chiudi')" /></div>
    <p class="muted">Pubblicabile: <strong>{{ versione.evaluation?.pubblicabile ? 'sì' : 'no' }}</strong><template v-if="versione.outcome_reason"> · {{ versione.outcome_reason }}</template></p>
    <div class="scorri"><table><thead><tr><th>Indicatore</th><th class="num">Valore</th><th>Livello</th></tr></thead>
      <tbody><tr v-for="ind in versione.evaluation?.indicatori ?? []" :key="ind.code">
        <td>{{ ind.label }} <span v-if="ind.solo_pubblicazione" class="muted">(solo per la pubblicazione)</span></td>
        <td class="num">{{ fmt(ind.valore) }}</td><td><span class="tag" :class="ind.livello">{{ ind.livello }}</span></td></tr></tbody></table></div>
    <ConfrontoVersione :versione="versione" />
  </section>
</template>

<style scoped>
.qualita { grid-column: 1 / -1; border-top: 1px solid var(--line); margin-top: .4rem; padding-top: .4rem; }
.testa { display: flex; align-items: center; gap: .4rem; }
.testa h4 { margin: 0; flex: 1; font-size: .95rem; }
.scorri { overflow-x: auto; }
</style>
