<!-- Gli eventi con più partecipanti di una scheda: battaglie, assemblee, giuramenti (REQ-MOD-04). Gli atti stanno a parte.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { ArrowUpRight } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { STATIC, post, type EventoScheda } from '../api'
import { tr } from '../lingua'
import { aperta, sessione } from '../sessione'
import { intervallo } from '../tre-date'

defineProps<{ scheda: { id: number }; voci: EventoScheda[] }>()
const emit = defineEmits<{ cambiati: [] }>()
const amministra = computed(() => !STATIC && sessione.value.amministratore)
const errore = ref('')
const inCorso = ref(0)
async function togli(e: EventoScheda, partecipazione: number) {
  errore.value = ''; inCorso.value = partecipazione
  try { await post(`eventi/${e.id}/togli-partecipante/`, { partecipazione }); emit('cambiati') } catch (x) { errore.value = (x as Error).message } finally { inCorso.value = 0 }
}
</script>

<template>
  <section v-if="voci.length" class="card eventi">
    <h2>{{ tr('Eventi') }}</h2>
    <p class="muted small">{{ tr('Partecipare allo stesso evento non vuol dire far parte dello stesso gruppo.') }}</p>
    <ul>
      <li v-for="e in voci" :key="e.id">
        <p><strong>{{ e.nome }}</strong> <span class="muted">{{ tr(e.tipo_etichetta) }}<template v-if="intervallo(e.periodo.da, e.periodo.a)"> · {{ intervallo(e.periodo.da, e.periodo.a) }}</template></span>
          <template v-if="e.luogo"> · <RouterLink :to="{ name: 'scheda', params: { id: e.luogo.id } }">{{ e.luogo.label }}</RouterLink></template></p>
        <ul class="chi">
          <li v-for="p in e.partecipanti" :key="p.id" :class="{ questa: p.scheda.id === scheda.id }">
            <RouterLink :to="{ name: 'scheda', params: { id: p.scheda.id } }">{{ p.scheda.label }}</RouterLink>
            {{ ' ' }}<span class="muted small">{{ tr(p.ruolo_etichetta) }}<template v-if="p.parte"> · {{ p.parte }}</template> ·
              <RouterLink v-if="p.versione && aperta('lettore')" :title="p.passo" :to="{ name: 'lettore', params: { version: p.versione }, query: { documento: String(p.documento) } }">{{ p.fonte }} <ArrowUpRight :size="13" aria-hidden="true" /></RouterLink><template v-else>{{ p.fonte }}</template></span>
            <button v-if="amministra" type="button" class="link small" :disabled="!!inCorso" :aria-busy="inCorso === p.id" :aria-label="`Togli ${p.scheda.label} da ${e.nome}`" @click="togli(e, p.id)">togli</button>
          </li>
        </ul>
      </li>
    </ul>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </section>
</template>

<style scoped>
h2 { font-size: 1.05rem; margin: 0 0 .3rem; }
ul { list-style: none; margin: 0; padding: 0; } p { max-width: none; margin: .15rem 0; }
.eventi > ul > li { border-top: 1px solid var(--line); padding: .5rem 0; max-width: none; }
.chi { display: grid; gap: .15rem; font-size: .92rem; } .chi li { max-width: none; } .questa { font-weight: 600; }
.link { background: none; border: 0; padding: 0; margin-left: .5rem; min-height: 0; color: var(--link); cursor: pointer; font: inherit; text-decoration: underline; }
</style>
