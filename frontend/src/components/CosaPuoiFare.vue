<!-- «Che cosa puoi fare qui» (REQ-UI-23): per ogni sezione, le azioni possibili e chi può farle, con il ruolo di chi
     guarda. Ciò che non si può fare non sparisce: resta scritto, con chi può farlo e dove, così l'esito di un'azione
     si conosce prima di cercarla (Vermeulen et al. 2013, doi:10.1145/2470654.2466255; Hutchins, Hollan e Norman 1985,
     doi:10.1207/s15327051hci0104_2). Si chiude e resta chiuso per chi l'ha già letto.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Check, Lock, LogIn } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { STATIC } from '../api'
import { chiPuo, ruoloDi, NOMI_RUOLO, type Permesso } from '../permessi'
import { sessione } from '../sessione'

const props = defineProps<{ sezione: string; voci: Permesso[] }>()
const route = useRoute()
const chiave = `msn-cosa-puoi-fare-${props.sezione}`
const aperto = ref((() => { try { return localStorage.getItem(chiave) !== 'chiuso' } catch { return true } })())
function alterna(e: Event) {
  aperto.value = (e.target as HTMLDetailsElement).open
  try { localStorage.setItem(chiave, aperto.value ? 'aperto' : 'chiuso') } catch { /* solo per comodità */ }
}
const ruolo = computed(() => ruoloDi(sessione.value, STATIC))
const righe = computed(() => props.voci.map(v => ({ ...v, ...chiPuo(v.chi, ruolo.value) })))
const quante = computed(() => righe.value.filter(r => r.puoi).length)
</script>

<template>
  <details class="cosa-puoi-fare" :open="aperto" @toggle="alterna">
    <summary>
      <span class="titolo">Che cosa puoi fare qui</span>
      <span class="ruolo">{{ NOMI_RUOLO[ruolo] }}</span>
      <span class="muted conto">{{ quante }} su {{ righe.length }}</span>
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
.cosa-puoi-fare { border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); margin: .4rem 0 1rem; font-size: .9rem; }
summary { cursor: pointer; display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; padding: .45rem .7rem; }
summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.titolo { font-weight: 700; }
.ruolo { background: var(--highlight); border-radius: 999px; padding: .05rem .55rem; font-size: .8rem; }
.conto { font-size: .8rem; }
ul { list-style: none; margin: 0; padding: .1rem .7rem .6rem; display: grid; gap: .3rem; }
li { display: flex; align-items: flex-start; gap: .45rem; }
li > span { flex: 1; }
.si-icona { color: var(--ok); flex: none; margin-top: .15rem; }
.no-icona { color: var(--muted); flex: none; margin-top: .15rem; }
li.no > span { color: var(--muted); }
.accedi { display: inline-flex; align-items: center; gap: .2rem; font-size: .82rem; white-space: nowrap; }
</style>
