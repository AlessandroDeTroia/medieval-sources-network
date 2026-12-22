<!-- Le fonti importate con la versione in uso (REQ-AGG-08), una riga ciascuna; un clic apre le versioni sotto la riga
     (FonteVersioni.vue). Si usa nella scheda Edizioni (REQ-UI-39): per chi non amministra, che il catalogo non lo vede,
     con tutte le fonti; per gli amministratori con le sole fonti che non vengono dal catalogo, passate da CatalogoEdizioni.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { ChevronDown, ChevronRight } from 'lucide-vue-next'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { STATIC, get, type StatoVersioni } from '../api'
import { sessione } from '../sessione'
import Rotella from './Rotella.vue'
import FonteVersioni from './FonteVersioni.vue'

const props = defineProps<{ /** le fonti da mostrare; senza, si leggono tutte */ fonti?: StatoVersioni[]; titolo?: string
  /** la fonte da aprire subito (dall'indirizzo) */ apri?: number | null }>()
const emit = defineEmits<{ cambiata: [StatoVersioni] }>()
const lette = ref<StatoVersioni[]>([])
const fonti = computed(() => props.fonti ?? lette.value)
const errore = ref('')
const caricato = ref(!!props.fonti)
const cerca = ref('')
const aperte = reactive(new Set<number>())
/** Con poche fonti l'elenco si legge a colpo d'occhio: la ricerca serve oltre. */
const CON_RICERCA = 10
const visibili = computed(() => {
  const t = cerca.value.trim().toLowerCase()
  return t ? fonti.value.filter(f => `${f.titolo} ${f.portale} ${f.slug}`.toLowerCase().includes(t)) : fonti.value
})
const inUso = (f: StatoVersioni) => f.versioni.find(v => v.id === f.in_uso)?.etichetta
function alterna(id: number) { if (!aperte.delete(id)) aperte.add(id) }
function aggiorna(nuovo: StatoVersioni) {
  lette.value = lette.value.map(x => (x.fonte === nuovo.fonte ? nuovo : x))
  emit('cambiata', nuovo)
}

watch(() => props.apri, id => { if (id) aperte.add(id) }, { immediate: true })
onMounted(async () => {
  if (!props.fonti) {
    try { lette.value = await get<StatoVersioni[]>('fonti/versioni-in-uso/') } catch (e) { errore.value = (e as Error).message }
    caricato.value = true
  }
  if (!props.fonti && fonti.value.length === 1) aperte.add(fonti.value[0].fonte)          // una sola: niente da scegliere
})
</script>

<template>
  <section class="card versioni-in-uso">
    <h2>{{ titolo ?? 'Fonti e versioni in uso' }}</h2>
    <p class="muted"><slot>Reti, Esplora e controlli del portale usano l'ultima versione importata di ogni fonte. Un amministratore
      può fissarne una precedente, per esempio mentre si verifica che cosa ha cambiato la nuova, oppure disattivare
      la fonte del tutto; serve sempre il motivo.
      <template v-if="STATIC">Nella versione dimostrativa si può solo consultare.</template>
      <template v-else-if="!sessione.amministratore">Solo gli amministratori possono cambiarla.</template></slot></p>
    <p v-if="errore" class="error">{{ errore }}</p>
    <p v-if="!caricato"><Rotella testo="Carico le fonti…" /></p>
    <input v-if="fonti.length > CON_RICERCA" v-model="cerca" type="search" class="cerca" placeholder="Cerca una fonte o un portale"
           aria-label="Cerca tra le fonti importate">
    <p v-if="cerca.trim() && !visibili.length" class="muted">Nessuna fonte con queste parole.</p>
    <ul v-else-if="visibili.length" class="fonti">
      <li v-for="f in visibili" :key="f.fonte" :data-fonte="f.fonte">
        <button type="button" class="testa" :aria-expanded="aperte.has(f.fonte)" @click="alterna(f.fonte)">
          <component :is="aperte.has(f.fonte) ? ChevronDown : ChevronRight" :size="16" aria-hidden="true" />
          <span><strong>{{ f.titolo }}</strong> <span class="muted">· {{ f.portale }} · {{ f.versioni.length }} {{ f.versioni.length === 1 ? 'versione' : 'versioni' }}<template
            v-if="inUso(f)"> · in uso {{ inUso(f) }}</template></span></span>
          <span v-if="f.fissata" class="tag attenzione">versione fissata</span>
          <span v-if="f.attiva === false" class="tag rifiutato">disattivata</span>
        </button>
        <FonteVersioni v-if="aperte.has(f.fonte)" class="dettaglio" :fonte="f" @cambiata="aggiorna" />
      </li>
    </ul>
  </section>
</template>

<style scoped>
.cerca { width: 100%; max-width: 26rem; margin-bottom: .5rem; }
.fonti { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--line); }
.fonti li { border-bottom: 1px solid var(--line); scroll-margin-top: 5rem; max-width: none; }
.testa { display: flex; align-items: center; gap: .5rem; width: 100%; padding: .55rem .2rem; background: none; border: 0; border-radius: 0;
  color: var(--ink); font: inherit; text-align: left; cursor: pointer; }
.testa:hover { background: var(--highlight); }
.testa svg { flex: none; }
.dettaglio { padding: .2rem .2rem .9rem 1.7rem; }
@media (max-width: 860px) { .dettaglio { padding-left: .2rem; } }
</style>
