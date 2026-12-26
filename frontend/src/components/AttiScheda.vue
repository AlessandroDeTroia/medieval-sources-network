<!-- Gli atti a cui partecipa una persona, con il suo ruolo; a richiesta, gli altri partecipanti di ogni atto (REQ-MOD-03, REQ-ARR-14).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { ArrowUpRight, Sparkles } from 'lucide-vue-next'
import { ref, watch } from 'vue'
import { STATIC, get, type AttoScheda, type ElencoAtti } from '../api'
import { tr } from '../lingua'
import { anniDi } from '../schede'
import { aperta } from '../sessione'
import { intervallo } from '../tre-date'
import AttoPartecipanti from './AttoPartecipanti.vue'

const props = defineProps<{ scheda: number; voci: AttoScheda[]; totale: number }>()
const elenco = ref<ElencoAtti | null>(null)
const ruolo = ref('')
const caricando = ref(false)
const errore = ref('')
let richiesta = 0
async function carica(pagina = 1) {
  const mia = ++richiesta
  errore.value = ''; caricando.value = true
  try {
    const r = await get<ElencoAtti>('atti/', { scheda: props.scheda, ruolo: ruolo.value, pagina })
    if (mia === richiesta) elenco.value = r
  } catch (e) { if (mia === richiesta) errore.value = (e as Error).message }
  finally { if (mia === richiesta) caricando.value = false }
}
watch(() => props.scheda, () => { richiesta++; elenco.value = null; ruolo.value = ''; caricando.value = false; errore.value = '' })
const lettore = (x: { versione: number; documento: number }) => ({ name: 'lettore', params: { version: x.versione }, query: { documento: String(x.documento) } })
</script>

<template>
  <section class="card">
    <h2>{{ tr('Partecipazione agli atti') }}</h2>
    <template v-if="!elenco">
      <ul class="relazioni">
        <li v-for="x in voci" :key="x.id">
          <span class="lettura">{{ x.etichetta }}</span>
          <RouterLink v-if="aperta('lettore')" :to="lettore(x)">{{ x.atto }}</RouterLink><span v-else>{{ x.atto }}</span>
          <span class="muted small"><template v-if="anniDi(x)">{{ `${anniDi(x)} · ` }}</template>{{ tr(x.stato) }}<template v-if="x.provenienza === 'prov-inference'"> · <Sparkles :size="13" class="inferita" aria-hidden="true" /> {{ tr('inferita') }}</template> · {{ x.fonte }}</span>
        </li>
      </ul>
      <p v-if="totale > voci.length" class="muted small">{{ tr('Si mostrano i primi {0} atti di {1}.', { 0: voci.length, 1: totale }) }}</p>
      <button v-if="!STATIC" type="button" class="secondary" :disabled="caricando" :aria-busy="caricando" @click="carica()">{{ tr('Mostra chi altro vi partecipa') }}</button>
    </template>
    <template v-else>
      <label v-if="elenco.per_ruolo.length > 1" class="ruolo">{{ tr('Ruolo di questa persona') }}
        <select v-model="ruolo" :aria-busy="caricando" @change="carica()">
          <option value="">{{ tr('tutti') }}</option>
          <option v-for="r in elenco.per_ruolo" :key="r.ruolo" :value="r.ruolo">{{ r.etichetta }} ({{ r.atti }})</option>
        </select>
      </label>
      <p class="muted small"><Sparkles :size="13" class="inferita" aria-hidden="true" /> {{ tr('Ruoli letti dalle formule del testo, non ancora controllati. Chi manca può avere un ruolo che le regole non riconoscono.') }}</p>
      <ul class="atti">
        <li v-for="a in elenco.atti" :key="a.id">
          <p><RouterLink v-if="aperta('lettore')" :to="lettore(a)">{{ a.titolo }} <ArrowUpRight :size="13" aria-hidden="true" /></RouterLink><strong v-else>{{ a.titolo }}</strong>
            {{ ' ' }}<span class="muted small"><template v-if="intervallo(a.da, a.a)">{{ `${intervallo(a.da, a.a)} · ` }}</template>{{ a.fonte }}</span></p>
          <AttoPartecipanti :atto="a" :scheda="scheda" senza-nota />
        </li>
      </ul>
      <div v-if="elenco.pagine > 1" class="row">
        <button type="button" class="secondary" :disabled="caricando || elenco.pagina <= 1" @click="carica(elenco.pagina - 1)">{{ tr('Precedenti') }}</button>
        <span class="muted small">{{ `${elenco.pagina} / ${elenco.pagine}` }}</span>
        <button type="button" class="secondary" :disabled="caricando || elenco.pagina >= elenco.pagine" @click="carica(elenco.pagina + 1)">{{ tr('Successivi') }}</button>
      </div>
    </template>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </section>
</template>

<style scoped>
h2 { font-size: 1.05rem; margin: 0 0 .5rem; }
.relazioni { list-style: none; margin: 0 0 .6rem; padding: 0; font-size: .92rem; display: grid; gap: .45rem; }
.relazioni li { display: flex; flex-wrap: wrap; gap: .4rem; align-items: baseline; }
.lettura { color: var(--muted); } .inferita { color: var(--warn); } .small { font-size: .82rem; }
.atti { list-style: none; margin: .4rem 0 0; padding: 0; } .atti > li { border-top: 1px solid var(--line); padding: .5rem 0 0; max-width: none; }
.atti p { margin: 0 0 .25rem; max-width: none; } .row { align-items: center; }
</style>
