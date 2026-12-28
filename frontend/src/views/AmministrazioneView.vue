<!-- Amministrazione a schede (REQ-UI-20): panoramica, edizioni con le loro versioni (REQ-UI-39, REQ-AGG-08),
     arricchimenti (REQ-ARR-25), proposte e relazioni in una casella sola (REQ-UI-36), notifiche (REQ-UI-18), progetto e moduli
     installati, con le opzioni dei connettori (la chiave di Textor, REQ-CON-12, sta nel connettore «textor»), e le
     proposte verso Textor con il loro esito (REQ-CON-11, REQ-CON-13) e le chiavi dell'API pubblica (REQ-NF-15) e i
     suggerimenti di chi consulta il portale (REQ-UI-67), solo per gli amministratori.
     Una scheda alla volta, aperta dall'indirizzo (?scheda=…) così si può tornare e condividere; si vedono solo le
     schede che il proprio ruolo può usare. Schede con il modello ARIA (frecce, Home, Fine).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { Activity, BellRing, BookOpen, GitMerge, Info, KeyRound, LayoutDashboard, MessageSquare, Puzzle, Send, Sparkles } from 'lucide-vue-next'
import { computed, nextTick, onMounted, ref, watch, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { STATIC, get, type Project } from '../api'
import ArricchimentiPannello from '../components/ArricchimentiPannello.vue'
import CatalogoEdizioni from '../components/CatalogoEdizioni.vue'
import ChiaviApi from '../components/ChiaviApi.vue'
import ModuliPannello from '../components/ModuliPannello.vue'
import PanoramicaAmministrazione from '../components/PanoramicaAmministrazione.vue'
import PreferenzeNotifiche from '../components/PreferenzeNotifiche.vue'
import MieDecisioni from '../components/MieDecisioni.vue'
import ProposteCoda from '../components/ProposteCoda.vue'
import RegistroAttivita from '../components/RegistroAttivita.vue'
import Rotella from '../components/Rotella.vue'
import SuggerimentiRicevuti from '../components/SuggerimentiRicevuti.vue'
import VersioniInUso from '../components/VersioniInUso.vue'
import VersoTextor from '../components/VersoTextor.vue'
import { inCorso } from '../attivita'
import { cifra, daDecidere, descrivi } from '../proposte'
import { sessione } from '../sessione'

interface Scheda { id: string; nome: string; icona: Component; per: 'tutti' | 'accesso' | 'amministratori' }
const SCHEDE: Scheda[] = [
  { id: 'panoramica', nome: 'Panoramica', icona: LayoutDashboard, per: 'amministratori' },
  { id: 'edizioni', nome: 'Edizioni', icona: BookOpen, per: 'tutti' },
  { id: 'arricchimenti', nome: 'Arricchimenti', icona: Sparkles, per: 'tutti' },
  { id: 'moduli', nome: 'Moduli', icona: Puzzle, per: 'tutti' },
  { id: 'attivita', nome: 'Attività', icona: Activity, per: 'amministratori' },
  { id: 'proposte', nome: 'Proposte', icona: GitMerge, per: 'accesso' },
  { id: 'textor', nome: 'Verso Textor', icona: Send, per: 'amministratori' },
  { id: 'api', nome: 'Chiavi API', icona: KeyRound, per: 'amministratori' },
  { id: 'suggerimenti', nome: 'Suggerimenti', icona: MessageSquare, per: 'amministratori' },
  { id: 'notifiche', nome: 'Notifiche', icona: BellRing, per: 'accesso' },
  { id: 'progetto', nome: 'Progetto', icona: Info, per: 'tutti' },
]

const route = useRoute()
const router = useRouter()
const project = ref<Project | null>(null)
const error = ref('')
const amministratore = computed(() => !STATIC && sessione.value.amministratore)
const visibili = computed(() => SCHEDE.filter(s => s.per === 'tutti'
  || (s.per === 'accesso' && !STATIC && sessione.value.autenticato) || (s.per === 'amministratori' && amministratore.value)))
/** Indirizzi di schede che non ci sono più: «Versioni» sta nelle Edizioni, su quelle importate (REQ-UI-39); «Relazioni» porta alla casella delle proposte con le sole relazioni
 *  (REQ-UI-36). La chiave di Textor sta nel connettore «textor» dei Moduli; «Verso Textor» è l'invio delle proposte. */
const VECCHIE: Record<string, Record<string, string>> = {
  versioni: { scheda: 'edizioni', stato: 'importate' },
  relazioni: { scheda: 'proposte', tipi: 'relazione' },
}
watch(() => route.query.scheda, s => {
  const nuova = VECCHIE[String(s ?? '')]
  if (nuova) void router.replace({ query: { ...route.query, ...nuova } })
}, { immediate: true })
/** Finché l'indirizzo vecchio non è riscritto la casella aspetta: aprendo la prima voce lo riscriverebbe con i parametri di prima. */
const daRiscrivere = computed(() => !!VECCHIE[String(route.query.scheda ?? '')])
const attiva = computed(() => {
  const q = VECCHIE[String(route.query.scheda ?? '')]?.scheda ?? String(route.query.scheda ?? '')
  return visibili.value.find(s => s.id === q)?.id ?? visibili.value[0].id
})
/** Nella scheda Proposte: la casella o le proprie decisioni personali. */
const vistaProposte = computed(() => (route.query.vista === 'decisioni' ? 'decisioni' : 'casella'))
const linguette = ref<HTMLElement[]>([])
/** Il numero sulla scheda: le proposte che aspettano un amministratore (REQ-UI-32) e le attività in coda o in
 *  corso (REQ-UI-29), come il numero accanto alla campanella; si aggiornano da soli mentre la pagina è aperta. */
const contatore = (id: string) => !amministratore.value ? 0
  : id === 'proposte' ? daDecidere.value.totale : id === 'attivita' ? inCorso.value : 0
const spiega = (id: string) => id === 'attivita'
  ? `${inCorso.value === 1 ? 'una attività' : `${inCorso.value} attività`} in coda o in corso` : descrivi(daDecidere.value)

function apri(id: string, fuoco = false) {
  // ogni scheda tiene nell'indirizzo i suoi filtri: cambiando scheda si riparte puliti
  void router.replace({ query: id === attiva.value ? { ...route.query } : { scheda: id } })
  if (fuoco) void nextTick(() => linguette.value[visibili.value.findIndex(s => s.id === id)]?.focus())
}
function tasti(ev: KeyboardEvent, i: number) {
  const n = visibili.value.length
  const j = ev.key === 'ArrowRight' ? (i + 1) % n : ev.key === 'ArrowLeft' ? (i - 1 + n) % n
    : ev.key === 'Home' ? 0 : ev.key === 'End' ? n - 1 : -1
  if (j < 0) return
  ev.preventDefault()
  apri(visibili.value[j].id, true)
}

onMounted(async () => { try { project.value = await get<Project>('progetto/') } catch (e) { error.value = (e as Error).message } })
</script>

<template>
  <h1>Amministrazione</h1>
  <p v-if="error" class="error">{{ error }}</p>
  <div class="schede" role="tablist" aria-label="Sezioni dell'amministrazione">
    <button v-for="(s, i) in visibili" :id="`linguetta-${s.id}`" :key="s.id" ref="linguette" type="button" role="tab"
            :aria-selected="attiva === s.id" :aria-controls="`scheda-${s.id}`" :tabindex="attiva === s.id ? 0 : -1"
            :title="contatore(s.id) ? `${s.nome}: ${spiega(s.id)}` : s.nome" :class="{ attiva: attiva === s.id }" @click="apri(s.id)" @keydown="tasti($event, i)">
      <component :is="s.icona" :size="18" aria-hidden="true" /><span class="nome">{{ s.nome }}</span>
      <span v-if="contatore(s.id)" class="contatore-scheda"><span aria-hidden="true">{{ cifra(contatore(s.id)) }}</span><span
        class="sr-only">{{ `, ${spiega(s.id)}` }}</span></span>
    </button>
  </div>

  <div :id="`scheda-${attiva}`" role="tabpanel" :aria-labelledby="`linguetta-${attiva}`" class="pannello-scheda">
    <PanoramicaAmministrazione v-if="attiva === 'panoramica'" @apri="apri" />

    <template v-else-if="attiva === 'edizioni'">
      <CatalogoEdizioni v-if="amministratore" />
      <template v-else>
        <VersioniInUso />
        <p class="muted">Il catalogo completo dei portali, con l'importazione e gli aggiornamenti notturni, è riservato agli
          amministratori<template v-if="STATIC">; non è disponibile nella versione dimostrativa.</template><template v-else>:
            <RouterLink to="/accedi?dopo=/amministrazione">accedere</RouterLink> con un account di amministratore.</template></p>
      </template>
    </template>

    <template v-else-if="attiva === 'arricchimenti'">
      <ArricchimentiPannello v-if="amministratore" />
      <section v-else class="card">
        <h2>Arricchimenti</h2>
        <p class="muted">Relazioni dalle formule, dati da Wikidata, coordinate e GeoNames dei luoghi, proposte di concordanza,
          presenze dai Regesta Imperii: si avviano da qui, in coda, con un registro di chi li ha avviati e com'è andata.
          <template v-if="STATIC">Non disponibili nella versione dimostrativa.</template>
          <template v-else>Riservati agli amministratori: <RouterLink to="/accedi?dopo=/amministrazione">accedere</RouterLink>
            con un account di amministratore.</template></p>
      </section>
    </template>

    <ModuliPannello v-else-if="attiva === 'moduli'" :apri="String(route.query.modulo ?? '')" />
    <RegistroAttivita v-else-if="attiva === 'attivita'" />
    <template v-else-if="attiva === 'proposte'">
      <template v-if="vistaProposte === 'decisioni'">
        <p><RouterLink :to="{ query: { scheda: 'proposte' } }">← {{ amministratore ? 'Proposte da decidere' : 'Le mie proposte' }}</RouterLink></p>
        <MieDecisioni />
      </template>
      <ProposteCoda v-else-if="!daRiscrivere">
        <template #destra><RouterLink :to="{ query: { scheda: 'proposte', vista: 'decisioni' } }">Le mie decisioni sulle schede</RouterLink></template>
      </ProposteCoda>
    </template>
    <VersoTextor v-else-if="attiva === 'textor'" />
    <ChiaviApi v-else-if="attiva === 'api'" />
    <SuggerimentiRicevuti v-else-if="attiva === 'suggerimenti'" />
    <PreferenzeNotifiche v-else-if="attiva === 'notifiche'" />

    <template v-else>
      <p v-if="!project && !error"><Rotella testo="Carico…" /></p>
      <section v-if="project" class="card">
        <h2>{{ project.name }}</h2>
        <p>Opera di <strong>{{ project.author }}</strong> · <a :href="`mailto:${project.email}`">{{ project.email }}</a> ·
          ORCID <a :href="project.orcid">{{ project.orcid.replace('https://orcid.org/', '') }}</a> · licenza {{ project.license }}</p>
      </section>
      <section class="card">
        <h2>Pannello di amministrazione</h2>
        <p>Soglie degli indicatori, esiti dei corpus, regole di corrispondenza e utenti si gestiscono nel pannello Django.
          Ogni modifica di soglia viene registrata con autore, data e motivazione.</p>
        <a v-if="!STATIC" href="/admin/"><button>Apri il pannello</button></a>
        <p v-else class="muted">Il pannello non è disponibile nella versione dimostrativa.</p>
      </section>
      <section class="card">
        <h2>Moduli installati</h2>
        <p>Connettori, arricchimenti, regole e misure, con versione, bibliografia e opzioni, sono nella scheda
          <button type="button" class="link" @click="apri('moduli')">Moduli</button>.</p>
      </section>
    </template>
  </div>
</template>

<style scoped>
.schede { position: relative; display: flex; gap: .2rem; border-bottom: 1px solid var(--line); margin-bottom: 1rem; overflow-x: auto; scrollbar-width: thin; }
.schede button { display: inline-flex; align-items: center; gap: .35rem; padding: .55rem .6rem; background: none; border: 0;
  border-bottom: 3px solid transparent; color: var(--muted); font: inherit; cursor: pointer; white-space: nowrap; border-radius: 6px 6px 0 0; }
.schede svg { flex: none; }
.schede button:hover { background: var(--highlight); color: var(--ink); }
.schede button.attiva { color: var(--ink); border-bottom-color: var(--rubric); font-weight: 600; }
.tabella { overflow-x: auto; }

.link { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; padding: 0; text-decoration: underline; min-height: 0; }
@media (max-width: 899px) {
  /* tutte le schede in vista, con icona e nome, su più righe: undici icone in fila uscivano dallo schermo (REQ-UI-68) */
  .schede { display: grid; grid-template-columns: repeat(auto-fill, minmax(4.4rem, 1fr)); gap: .2rem; overflow: visible; padding-bottom: .3rem; }
  .schede button { position: relative; flex-direction: column; justify-content: center; gap: .15rem; min-width: 0; padding: .45rem .1rem .35rem; }
  .schede .nome { font-size: .72rem; line-height: 1.2; }
  .schede .contatore-scheda { position: absolute; top: .15rem; left: calc(50% + 8px); min-width: .95rem; height: .95rem; padding: 0 .2rem; font-size: .6rem; line-height: .95rem; }
}
</style>
