<!-- Panoramica dell'amministrazione (REQ-UI-20): che cosa chiede attenzione, in riquadri che aprono la scheda giusta,
     e le ultime notifiche come in un flusso di attività.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { BookOpen, GitMerge, History, Sparkles } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { get, type Arricchimento, type DaDecidere, type Notifica, type StatoVersioni } from '../api'
import type { Edizione } from '../catalogo'
import { caricaElenco, elenco, quando } from '../notifiche'
import Rotella from './Rotella.vue'

const emit = defineEmits<{ apri: [scheda: string] }>()
const catalogo = ref<Edizione[]>([])
const versioni = ref<StatoVersioni[]>([])
const lavori = ref<Arricchimento[]>([])
const proposte = ref<DaDecidere | null>(null)
const errore = ref('')
const caricato = ref(false)

onMounted(async () => {
  const r = await Promise.allSettled([
    get<Edizione[]>('catalogo/'), get<StatoVersioni[]>('fonti/versioni-in-uso/'),
    get<{ results: Arricchimento[] }>('arricchimenti/'), get<DaDecidere>('proposte/da-decidere/'), caricaElenco()])
  if (r[0].status === 'fulfilled') catalogo.value = r[0].value
  if (r[1].status === 'fulfilled') versioni.value = r[1].value
  if (r[2].status === 'fulfilled') lavori.value = r[2].value.results ?? []
  if (r[3].status === 'fulfilled') proposte.value = r[3].value
  caricato.value = true
  const ko = r.filter(x => x.status === 'rejected') as PromiseRejectedResult[]
  if (ko.length) errore.value = (ko[0].reason as Error).message
})

const riquadri = computed(() => [
  { scheda: 'edizioni', icona: BookOpen, titolo: 'Edizioni',
    cifra: catalogo.value.filter(e => e.fonte !== null).length,
    testo: `importate su ${catalogo.value.length.toLocaleString('it-IT')} nel catalogo · ${catalogo.value.filter(e => e.segui).length} seguite` },
  { scheda: 'versioni', icona: History, titolo: 'Versioni', cifra: versioni.value.length,
    testo: `fonti · ${versioni.value.filter(v => v.fissata).length} con una versione precedente fissata` },
  { scheda: 'arricchimenti', icona: Sparkles, titolo: 'Arricchimenti',
    cifra: lavori.value.filter(l => l.stato === 'in coda' || l.stato === 'in corso').length,
    testo: `in corso · ${lavori.value.filter(l => l.stato === 'errore').length} in errore tra gli ultimi` },
  { scheda: 'proposte', icona: GitMerge, titolo: 'Proposte', cifra: proposte.value?.totale ?? 0,
    testo: `in attesa di decisione${proposte.value?.relazioni ? `, di cui ${proposte.value.relazioni.toLocaleString('it-IT')} ${proposte.value.relazioni === 1 ? 'relazione' : 'relazioni'}` : ''}` },
])
</script>

<template>
  <section class="panoramica">
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    <div class="riquadri">
      <button v-for="r in riquadri" :key="r.scheda" type="button" class="riquadro" @click="emit('apri', r.scheda)">
        <component :is="r.icona" :size="22" aria-hidden="true" class="ico" />
        <span class="titolo">{{ r.titolo }}</span>
        <span v-if="!caricato"><span class="rotella" aria-hidden="true"></span><span class="sr-only">in arrivo</span></span>
        <span v-else><b class="cifra">{{ r.cifra.toLocaleString('it-IT') }}</b> {{ r.testo }}</span>
      </button>
    </div>
    <section class="card attivita">
      <h2>Ultime attività</h2>
      <p v-if="!caricato && !elenco.length"><Rotella testo="Carico le ultime attività…" /></p>
      <p v-else-if="!elenco.length" class="muted">Nessuna notifica per ora: importazioni, arricchimenti, segnalazioni e proposte compariranno qui.</p>
      <ul v-else>
        <li v-for="n in elenco.slice(0, 8)" :key="n.id" :class="[n.esito, { nuova: !n.letta }]">
          <RouterLink :to="n.collegamento || '/amministrazione'">{{ n.titolo }}</RouterLink>
          <span class="muted"> · {{ quando(n.creata_il) }}</span>
          <div v-if="n.testo" class="muted testo">{{ n.testo }}</div>
        </li>
      </ul>
    </section>
  </section>
</template>

<style scoped>
.riquadri { display: grid; grid-template-columns: repeat(auto-fill, minmax(14rem, 1fr)); gap: .8rem; margin-bottom: 1rem; }
.riquadro { display: flex; flex-direction: column; align-items: flex-start; gap: .2rem; padding: .9rem 1rem; text-align: left; font: inherit;
  background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 10px; cursor: pointer; }
.riquadro:hover { border-color: var(--accent); box-shadow: 0 2px 10px rgb(0 0 0 / .06); }
.ico { color: var(--accent); }
.titolo { font-weight: 700; font-family: var(--font-display); }
.riquadro span:last-child { color: var(--muted); font-size: .9rem; }
.cifra { color: var(--ink); font-size: 1.4rem; }
.attivita ul { list-style: none; padding: 0; margin: 0; }
.attivita li { padding: .5rem 0; border-bottom: 1px solid var(--line); }
.attivita li.nuova a { font-weight: 600; }
.attivita li.errore a { color: var(--crit); }
.testo { font-size: .88rem; }
</style>
