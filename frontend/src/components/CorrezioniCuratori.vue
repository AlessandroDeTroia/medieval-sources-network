<!-- Le correzioni decise nel portale su un'edizione, in un file per i suoi curatori (REQ-ARR-06, docs/correzioni-curatori.md),
     solo per gli amministratori: prima quante e di che tipo, poi il file. Nulla parte da qui: il file lo manda chi lo scarica.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Download, X } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { get, type RiepilogoCorrezioni } from '../api'
import { numero } from '../fonti'
import IconaAzione from './IconaAzione.vue'
import Rotella from './Rotella.vue'

const props = defineProps<{ id: number; nome: string }>()
const emit = defineEmits<{ chiudi: [] }>()
const FORMATI = [
  { id: 'html', nome: 'Pagina da leggere (HTML)' },
  { id: 'csv', nome: 'Tabella (CSV)' },
]
const r = ref<RiepilogoCorrezioni | null>(null)
const errore = ref('')
const indirizzo = (formato: string) => `/api/fonti/${props.id}/correzioni/?formato=${formato}`

onMounted(async () => {
  try { r.value = await get<RiepilogoCorrezioni>(`fonti/${props.id}/correzioni/`) } catch (e) { errore.value = (e as Error).message }
})
</script>

<template>
  <section class="correzioni" :aria-label="`Correzioni per i curatori: ${nome}`">
    <div class="testa">
      <h4>Correzioni per i curatori</h4>
      <IconaAzione :icona="X" etichetta="Chiudi" variante="tenue" lato="destra" @click="emit('chiudi')" />
    </div>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    <p v-else-if="!r"><Rotella testo="Raccolgo le correzioni…" /></p>
    <template v-else>
      <p v-if="!r.totale" class="muted">Nessuna correzione: su questa edizione non c'è ancora nulla di deciso che i curatori possano usare.</p>
      <template v-else>
        <ul>
          <li v-for="t in r.per_tipo" :key="t.tipo">{{ t.nome }}: <strong>{{ numero(t.n) }}</strong></li>
        </ul>
        <p class="scarica">
          <a v-for="f in FORMATI" :key="f.id" :href="indirizzo(f.id)" download><Download :size="16" aria-hidden="true" /> {{ f.nome }}</a>
        </p>
        <p class="muted piccolo">Nel file ci sono i motivi scritti decidendo, non i nomi di chi ha deciso. Conviene rileggerlo prima di mandarlo.</p>
        <p v-if="r.inviate_a_textor" class="muted piccolo">{{ numero(r.inviate_a_textor) }} già inviate a Textor: il file lo dice, con l'esito.</p>
      </template>
      <p v-if="r.in_conflitto" class="muted piccolo">{{ r.in_conflitto === 1 ? 'Una decisione è' : `${numero(r.in_conflitto)} decisioni sono` }} in conflitto con la versione nuova
        e restano fuori finché non si scioglie: <RouterLink :to="{ name: 'amministrazione', query: { scheda: 'proposte', tipi: 'conflitto', fonte: id } }">vedi i conflitti</RouterLink>.</p>
    </template>
  </section>
</template>

<style scoped>
.correzioni { border-top: 1px solid var(--line); padding-top: .4rem; }
.testa { display: flex; align-items: center; justify-content: space-between; }
h4 { margin: 0; font-size: .95rem; }
ul { margin: .2rem 0 .5rem; padding-left: 1.1rem; font-size: .9rem; }
.scarica { display: flex; flex-wrap: wrap; gap: .4rem 1.2rem; margin: .3rem 0; }
.scarica a { display: inline-flex; align-items: center; gap: .3rem; min-height: 2.1rem; }
.piccolo { font-size: .82rem; margin: .2rem 0 0; }
</style>
