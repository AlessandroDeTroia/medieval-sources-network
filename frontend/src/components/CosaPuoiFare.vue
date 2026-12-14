<!-- «Che cosa puoi fare qui» (REQ-UI-23): per ogni sezione, le azioni possibili e chi può farle, con il ruolo di chi
     guarda. Ciò che non si può fare non sparisce: resta scritto, con chi può farlo e dove, così l'esito di un'azione
     si conosce prima di cercarla (Vermeulen et al. 2013, doi:10.1145/2470654.2466255; Hutchins, Hollan e Norman 1985,
     doi:10.1207/s15327051hci0104_2). È sempre chiuso all'apertura della pagina e piccolo, per non ingombrare la vista:
     una riga con il ruolo e il conto delle azioni possibili, che si apre a richiesta (scelta di Alessandro De Troia,
     14 dicembre 2026).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Check, ChevronDown, Info, Lock, LogIn } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { STATIC } from '../api'
import { chiPuo, ruoloDi, NOMI_RUOLO, type Permesso } from '../permessi'
import { sessione } from '../sessione'

const props = defineProps<{ sezione: string; voci: Permesso[] }>()
const route = useRoute()
const aperto = ref(false)
function alterna(e: Event) { aperto.value = (e.target as HTMLDetailsElement).open }
const ruolo = computed(() => ruoloDi(sessione.value, STATIC))
const righe = computed(() => props.voci.map(v => ({ ...v, ...chiPuo(v.chi, ruolo.value) })))
const quante = computed(() => righe.value.filter(r => r.puoi).length)
</script>

<template>
  <details class="cosa-puoi-fare" :class="sezione" :open="aperto" @toggle="alterna">
    <summary :title="`Che cosa puoi fare in questa sezione (${NOMI_RUOLO[ruolo]})`">
      <Info :size="14" aria-hidden="true" />
      <span class="titolo">Che cosa puoi fare qui</span>
      <span class="ruolo">{{ NOMI_RUOLO[ruolo] }} · {{ quante }} su {{ righe.length }}</span>
      <ChevronDown class="freccia" :size="14" aria-hidden="true" />
    </summary>
    <ul>
      <li v-for="r in righe" :key="r.testo" :class="{ no: !r.puoi }">
        <Check v-if="r.puoi" class="si-icona" :size="16" aria-label="puoi" />
        <Lock v-else class="no-icona" :size="16" aria-label="non puoi" />
        <span>{{ r.testo }}<span v-if="!r.puoi" class="muted">{{ ` · ${r.perche}` }}</span><template
          v-if="r.puoi && r.dove">{{ ' · ' }}<RouterLink :to="r.dove.to">{{ r.dove.testo }}</RouterLink></template></span>
        <RouterLink v-if="!r.puoi && r.accedi" class="accedi" :to="{ name: 'accedi', query: { dopo: route.fullPath } }">
          <LogIn :size="14" aria-hidden="true" /> Accedi</RouterLink>
      </li>
    </ul>
  </details>
</template>

<style scoped>
/* piccolo e chiuso: una riga discreta; aperto, un riquadro sotto la riga */
.cosa-puoi-fare { display: inline-block; max-width: 100%; margin: .1rem 0 .7rem; font-size: .8rem; color: var(--muted); }
summary { list-style: none; cursor: pointer; display: inline-flex; flex-wrap: wrap; align-items: center; gap: .3rem;
  border: 1px solid var(--line); border-radius: 999px; padding: .1rem .6rem; background: var(--surface); }
summary::-webkit-details-marker { display: none; }
summary:hover { border-color: var(--accent); color: var(--ink); }
summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.titolo { font-weight: 600; color: var(--ink); }
.ruolo { font-size: .76rem; }
.freccia { transition: transform .15s; }
details[open] .freccia { transform: rotate(180deg); }
@media (prefers-reduced-motion: reduce) { .freccia { transition: none; } }
ul { list-style: none; margin: .35rem 0 0; padding: .5rem .7rem; display: grid; gap: .25rem; border: 1px solid var(--line);
  border-radius: var(--radius); background: var(--surface); font-size: .82rem; color: var(--ink); max-width: 46rem; }
li { display: flex; align-items: flex-start; gap: .4rem; max-width: none; }
li > span { flex: 1; }
.si-icona { color: var(--ok); flex: none; margin-top: .15rem; }
.no-icona { color: var(--muted); flex: none; margin-top: .15rem; }
li.no > span { color: var(--muted); }
.accedi { display: inline-flex; align-items: center; gap: .2rem; font-size: .78rem; white-space: nowrap; }
</style>
