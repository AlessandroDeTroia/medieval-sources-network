<!-- Revisione in una pagina sola (REQ-UI-34), pensata per moltissime edizioni.
     - Panoramica prima, poi filtri e dettaglio a richiesta (Shneiderman 1996, doi:10.1109/VL.1996.545307): in testa
       quante edizioni sono attive, trattenute, da rivedere, segnalate, e ognuno di questi numeri è un filtro;
       l'elenco mostra le dieci edizioni con più anomalie da rivedere, così il dettaglio resta vicino; le altre si
       raggiungono con le pagine, la ricerca e i gruppi.
     - L'esito fa da cancello (REQ-VAL-G8): una versione nuova si ammette o si rifiuta qui, e la pagina dice che cosa
       usa intanto il portale.
     - Ogni anomalia offre solo le scelte che hanno senso, ciascuna con il suo effetto detto prima (REQ-VAL-G9,
       vedi AnomaliaRevisione.vue). Non ci sono più due viste: chi può decidere decide sul posto, gli altri segnalano.
     - Molte cose insieme (REQ-UI-35): si scelgono più edizioni per ammetterle o rifiutarle in una volta, e più anomalie
       (righe, intervalli, gruppi per regola, tutte quelle dei filtri) per decidere o segnalare su tutte, con
       l'anteprima di che cosa cambierà (vedi ElencoAnomalie.vue).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import {
  Ban, ChevronLeft, ChevronRight, Eye, RefreshCw, Search, ShieldCheck, X,
} from 'lucide-vue-next'
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { STATIC, get, post, type EdizioneRevisione, type ElencoRevisione } from '../api'
import ElencoAnomalie from '../components/ElencoAnomalie.vue'
import ControlRuns from '../components/ControlRuns.vue'
import CosaPuoiFare from '../components/CosaPuoiFare.vue'
import IconaAzione from '../components/IconaAzione.vue'
import Rotella from '../components/Rotella.vue'
import StatisticheEdizione from '../components/StatisticheEdizione.vue'
import { PERMESSI_REVISIONE, motivoBlocco, ruoloDi } from '../permessi'
import { usaAttesa } from '../attesa'
import { sessione } from '../sessione'

const route = useRoute()
const router = useRouter()

// ------------------------------------------------------------------ elenco delle edizioni
type Stato = keyof ElencoRevisione['riepilogo']
const FILTRI: { stato: Stato; testo: string; spiega: string }[] = [
  { stato: 'attive', testo: 'Attive', spiega: 'Le edizioni in uso nel portale e le versioni nuove trattenute' },
  { stato: 'trattenute', testo: 'Da ammettere', spiega: 'Versioni nuove ferme al cancello: il portale usa ancora la precedente' },
  { stato: 'segnalate', testo: 'Segnalate', spiega: 'Edizioni attive con anomalie segnalate dagli studiosi e non ancora decise' },
  { stato: 'da_rivedere', testo: 'Da rivedere', spiega: 'Edizioni attive con anomalie non ancora riviste' },
  { stato: 'tutte', testo: 'Tutte', spiega: 'Anche le versioni precedenti, rifiutate e delle fonti scollegate' },
]
const elenco = ref<ElencoRevisione | null>(null)
const ricerca = reactive({
  stato: (FILTRI.some(f => f.stato === route.query.stato) ? route.query.stato : 'attive') as Stato,
  q: String(route.query.q ?? ''), gruppo: String(route.query.gruppo ?? ''), pagina: 1,
})
const error = ref('')
const messaggio = ref('')
/** «elenco» e «edizione» per le letture, il nome dell'azione per le decisioni (REQ-UI-37) */
const attesa = usaAttesa()
const occupato = ref(false)
let richiestaElenco = 0

async function caricaElenco() {
  const mia = ++richiestaElenco
  try {
    edizioniScelte.clear()
    const r = await attesa.durante('elenco', () => get<ElencoRevisione>('versioni/revisione/', {
      stato: ricerca.stato, pagina: ricerca.pagina, ...(ricerca.q ? { q: ricerca.q } : {}),
      ...(ricerca.gruppo ? { gruppo: ricerca.gruppo } : {}) }))
    if (mia === richiestaElenco) elenco.value = r
  } catch (e) { if (mia === richiestaElenco) error.value = (e as Error).message }
}
function filtra(stato: Stato) { ricerca.stato = stato; ricerca.pagina = 1; void caricaElenco() }
function pagina(delta: number) { ricerca.pagina += delta; void caricaElenco() }
function cerca() { ricerca.pagina = 1; void caricaElenco() }

// ------------------------------------------------------------------ più edizioni insieme (REQ-UI-35)
const edizioniScelte = reactive(new Set<number>())
const tutteLePagina = computed(() => !!elenco.value?.results.length && elenco.value.results.every(e => edizioniScelte.has(e.id)))
function scegliEdizioniPagina(si: boolean) { for (const e of elenco.value?.results ?? []) si ? edizioniScelte.add(e.id) : edizioniScelte.delete(e.id) }
const esitoMolte = reactive({ motivazione: '' })
const esitoInBlocco = (esito: string) => azione(`blocco-${esito}`, async () => {
  const r = await post<{ edizioni_decise: number; esito: string }>('versioni/esito-in-blocco/',
    { ids: [...edizioniScelte], esito, motivazione: esitoMolte.motivazione })
  esitoMolte.motivazione = ''
  edizioniScelte.clear()
  return `Esito di ${r.edizioni_decise} edizioni: ${r.esito}.`
})

// ------------------------------------------------------------------ un'edizione
const scelta = computed<number | null>(() => (route.query.versione ? Number(route.query.versione) : null))
const edizione = ref<EdizioneRevisione | null>(null)
async function caricaEdizione() {
  // ricaricando la stessa edizione la pagina resta com'è (moduli compresi); cambiandola si svuota
  if (edizione.value?.id !== scelta.value) edizione.value = null
  if (!scelta.value) return
  const id = scelta.value
  try {
    const r = await attesa.durante(`edizione-${id}`, () => get<EdizioneRevisione>(`versioni/${id}/revisione/`))
    if (id === scelta.value) edizione.value = r
  }
  catch (e) { error.value = (e as Error).message }
}
/** scelta dall'elenco: aperta l'edizione, la pagina ci porta (il dettaglio sta sotto l'elenco) */
let scorri = false
function scegli(id: number | null) {
  scorri = id !== null
  const q: Record<string, string> = id ? { versione: String(id) } : {}
  void router.replace({ query: q })
}
async function caricaEScorri() {
  await caricaEdizione()
  if (!scorri) return
  scorri = false
  await nextTick()
  document.querySelector('section.edizione')?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
}

// ------------------------------------------------------------------ anomalie (ElencoAnomalie.vue)
const elencoAnomalie = ref<InstanceType<typeof ElencoAnomalie> | null>(null)
/** con l'edizione aperta: le sue anomalie, o quelle di tutto il suo gruppo di fonti (REQ-AGG-10) */
const tuttoIlGruppo = ref(route.query.blocco === 'gruppo')
const gruppoAnomalie = computed(() => (tuttoIlGruppo.value && edizione.value?.gruppo ? edizione.value.gruppo.id : null))
const caricaAnomalie = () => elencoAnomalie.value?.carica()
function anomalieCambiate() { void Promise.all([caricaElenco(), caricaEdizione()]) }

// ------------------------------------------------------------------ chi può che cosa
const decide = computed(() => !STATIC && sessione.value.amministratore)
const puoSegnalare = computed(() => !STATIC && sessione.value.autenticato && !sessione.value.amministratore)
const ruolo = computed(() => ruoloDi(sessione.value, STATIC))
const bloccoSegnala = computed(() => motivoBlocco('account', ruolo.value))

// ------------------------------------------------------------------ azioni sull'edizione (amministratori)
async function azione(nome: string, fn: () => Promise<string>) {
  error.value = ''; messaggio.value = ''; occupato.value = true
  try { messaggio.value = await attesa.durante(nome, fn); await Promise.all([caricaElenco(), caricaEdizione(), caricaAnomalie()]) }
  catch (e) { error.value = (e as Error).message }
  finally { occupato.value = false }
}
const versioneDi = (e: { versione: string; id: number }) => e.versione || `versione ${e.id}`
/** Ammettere, ammettere con riserva, rifiutare: l'esito decide se la versione entra nel portale. */
const esitoForm = reactive({ motivazione: '' })
const ESITO_AZIONI = [
  { esito: 'accettato', testo: 'Ammetti', icona: ShieldCheck, effetto: 'entra nel portale al posto della versione in uso' },
  { esito: 'accettato con riserva', testo: 'Ammetti con riserva', icona: ShieldCheck, effetto: 'entra nel portale, segnalata con la riserva' },
  { esito: 'rifiutato', testo: 'Rifiuta', icona: Ban, effetto: 'non entra nel portale; resta in uso la versione di prima' },
] as const
const decidiEsito = (esito: string) => azione(`esito-${esito}`, async () => {
  const r = await post<EdizioneRevisione & { edizioni_decise?: number }>(`versioni/${scelta.value}/esito/`,
    { esito, motivazione: esitoForm.motivazione, ...(gruppoAnomalie.value ? { gruppo: true } : {}) })
  esitoForm.motivazione = ''
  return gruppoAnomalie.value ? `Esito di ${r.edizioni_decise} edizioni del gruppo: ${r.esito}.` : `Esito della versione: ${r.esito}.`
})
const ricontrolla = () => azione('ricontrolla', async () => {
  const r = await post<{ stats: { nuove?: number; non_piu_rilevate?: number; ancora_presenti?: number } }>(`versioni/${scelta.value}/ricontrolla/`, {})
  return `Controlli rieseguiti: ${r.stats.nuove ?? 0} nuove, ${r.stats.ancora_presenti ?? 0} ancora presenti, ${r.stats.non_piu_rilevate ?? 0} non più rilevate.`
})
const restanoGravi = computed(() => (edizione.value?.anomalie.alta_da_rivedere ?? 0) + (edizione.value?.anomalie.media_da_rivedere ?? 0))

// ------------------------------------------------------------------ parole e segni
const CLASSE_STATO: Record<string, string> = { 'in uso': 'accettato', trattenuta: 'quarantena', precedente: '', rifiutata: 'rifiutato', scollegata: '' }
const quando = (s: string | null) => s ? new Date(s).toLocaleDateString('it-IT', { dateStyle: 'medium' }) : '–'
function frase(e: EdizioneRevisione): string {
  const altra = e.in_uso ? `la versione «${versioneDi(e.in_uso)}», importata il ${quando(e.in_uso.importata)}` : 'nessun\'altra versione'
  switch (e.stato) {
    case 'in uso': return e.fissata ? 'È la versione che il portale usa, fissata da un amministratore.' : 'È la versione che il portale usa.'
    case 'trattenuta': return `Versione nuova trattenuta (esito «${e.esito}»): finché non è ammessa, il portale usa ${altra}.`
    case 'rifiutata': return `Rifiutata: non entra nel portale, che usa ${altra}.`
    case 'scollegata': return 'La fonte è scollegata: questa edizione non conta da nessuna parte.'
    default: return `Versione precedente: il portale usa ${altra}.`
  }
}

watch(scelta, () => { messaggio.value = ''; void caricaEScorri() })
onMounted(() => Promise.all([caricaElenco(), caricaEdizione()]))
</script>

<template>
  <h1>Revisione</h1>
  <p class="muted">Che cosa hanno trovato i controlli nelle edizioni, e che cosa farne. In testa le edizioni con più
    anomalie da rivedere.</p>
  <CosaPuoiFare sezione="revisione" :voci="PERMESSI_REVISIONE" />
  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <p v-if="attesa.di('elenco') && !elenco"><Rotella testo="Carico le edizioni…" /></p>
  <!-- panoramica: ogni numero è un filtro -->
  <div v-if="elenco" class="riepilogo" role="group" aria-label="Quali edizioni mostrare">
    <button v-for="f in FILTRI" :key="f.stato" type="button" class="filtro" :class="{ premuto: ricerca.stato === f.stato, urgente: f.stato === 'trattenute' && elenco.riepilogo.trattenute }"
            :aria-pressed="ricerca.stato === f.stato" :title="f.spiega" @click="filtra(f.stato)">
      <strong>{{ elenco.riepilogo[f.stato] }}</strong> {{ f.testo }}
    </button>
  </div>
  <p v-if="elenco?.riepilogo.trattenute && ricerca.stato !== 'trattenute'" class="avviso" role="status">
    {{ elenco.riepilogo.trattenute === 1 ? 'Una versione nuova aspetta' : `${elenco.riepilogo.trattenute} versioni nuove aspettano` }}
    di essere ammessa o rifiutata: finché non si decide, il portale usa la versione di prima.
    <button type="button" class="link" @click="filtra('trattenute')">{{ elenco.riepilogo.trattenute === 1 ? 'Mostrala' : 'Mostrale' }}</button>
  </p>

  <section class="card">
    <form class="row cerca" role="search" @submit.prevent="cerca">
      <label class="largo">Cerca una fonte o un portale<input v-model="ricerca.q" type="search" :aria-busy="attesa.di('elenco') && !!ricerca.q" placeholder="es. Registri, Textor" /></label>
      <label v-if="elenco?.gruppi.length">Gruppo<select v-model="ricerca.gruppo" :aria-busy="attesa.di('elenco') && !!ricerca.gruppo" @change="cerca">
        <option value="">tutti</option>
        <option v-for="g in elenco.gruppi" :key="g.id" :value="String(g.id)">{{ g.nome }} ({{ g.edizioni }}<template v-if="g.da_rivedere">, {{ g.da_rivedere }} da rivedere</template>)</option>
      </select></label>
      <IconaAzione :icona="Search" testo="Cerca" tipo="submit" etichetta="Cerca tra le edizioni" />
    </form>

    <div v-if="elenco" class="attende" :aria-busy="attesa.di('elenco')">
      <p v-if="!elenco.results.length" class="muted">Nessuna edizione con questi filtri.</p>
      <p v-else-if="elenco.pagine > 1 && elenco.pagina === 1" class="muted piccolo prime">Le prime {{ elenco.results.length }} edizioni
        su {{ elenco.count }}, da quella con più anomalie da rivedere. Le altre sono nelle pagine seguenti o con la ricerca.</p>
      <div v-if="elenco.results.length" class="tabella">
        <table class="edizioni">
          <thead><tr><th v-if="decide"><input type="checkbox" :checked="tutteLePagina" aria-label="Scegli tutte le edizioni di questa pagina"
            @change="scegliEdizioniPagina(($event.target as HTMLInputElement).checked)" /></th><th>Edizione</th><th>Nel portale</th><th class="num">Da rivedere</th><th class="num">Segnalate</th><th><span class="sr-only">Azioni</span></th></tr></thead>
          <tbody>
            <tr v-for="e in elenco.results" :key="e.id" :class="{ scelta: e.id === scelta, spuntata: edizioniScelte.has(e.id) }">
              <td v-if="decide"><input type="checkbox" :checked="edizioniScelte.has(e.id)" :aria-label="`Scegli «${e.fonte}» ${versioneDi(e)}`"
                @change="($event.target as HTMLInputElement).checked ? edizioniScelte.add(e.id) : edizioniScelte.delete(e.id)" /></td>
              <td>{{ e.fonte }} <span class="muted">· {{ versioneDi(e) }} · {{ e.portale }}<template v-if="e.gruppo"> · {{ e.gruppo.nome }}</template></span></td>
              <td><span class="tag" :class="CLASSE_STATO[e.stato ?? '']">{{ e.stato }}</span>
                <div v-if="e.stato === 'trattenuta' && e.in_uso" class="muted piccolo">in uso: {{ versioneDi(e.in_uso) }}</div></td>
              <td class="num"><strong>{{ e.anomalie.da_rivedere }}</strong>
                <span v-if="e.anomalie.alta_da_rivedere" class="muted piccolo"> · {{ e.anomalie.alta_da_rivedere }} alta</span></td>
              <td class="num">{{ e.anomalie.segnalate ?? 0 }}</td>
              <td><IconaAzione :icona="Eye" lato="destra" :premuto="e.id === scelta" :occupato="e.id !== edizione?.id && attesa.di(`edizione-${e.id}`)"
                :etichetta="e.id === scelta ? 'Chiudi l\'edizione' : `Rivedi «${e.fonte}» ${versioneDi(e)}`"
                @click="scegli(e.id === scelta ? null : e.id)" /></td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="messaggio && !edizione" class="ok" role="status">{{ messaggio }}</p>
      <form v-if="decide && edizioniScelte.size" class="barra-edizioni row" aria-label="Edizioni scelte" @submit.prevent>
        <strong>{{ edizioniScelte.size }} edizioni scelte</strong>
        <label class="largo">Motivazione (obbligatoria)<input v-model="esitoMolte.motivazione" required /></label>
        <IconaAzione v-for="x in ESITO_AZIONI" :key="x.esito" :icona="x.icona" :testo="x.testo" :etichetta="`${x.testo} tutte le scelte: ${x.effetto}`"
                     :disabilitato="occupato || !esitoMolte.motivazione.trim()" :occupato="attesa.di(`blocco-${x.esito}`)" @click="esitoInBlocco(x.esito)" />
        <IconaAzione :icona="X" etichetta="Togli la scelta delle edizioni" variante="tenue" @click="edizioniScelte.clear()" />
      </form>
      <p v-if="elenco.pagine > 1" class="row pagine">
        <IconaAzione :icona="ChevronLeft" etichetta="Edizioni precedenti" lato="sinistra" :disabilitato="elenco.pagina <= 1" @click="pagina(-1)" />
        <span class="muted">pagina {{ elenco.pagina }} di {{ elenco.pagine }} · {{ elenco.count }} edizioni</span>
        <IconaAzione :icona="ChevronRight" etichetta="Edizioni successive" :disabilitato="elenco.pagina >= elenco.pagine" @click="pagina(1)" />
      </p>
    </div>
  </section>

  <p v-if="scelta && !edizione && attesa.di(`edizione-${scelta}`)" class="card"><Rotella testo="Apro l'edizione…" /></p>
  <section v-if="edizione" class="card edizione">
    <h2>{{ edizione.fonte }} <span class="muted">· {{ versioneDi(edizione) }}</span>
      <IconaAzione :icona="X" etichetta="Chiudi l'edizione" variante="tenue" lato="destra" @click="scegli(null)" /></h2>
    <p class="uso" :class="CLASSE_STATO[edizione.stato ?? '']"><span class="tag" :class="CLASSE_STATO[edizione.stato ?? '']">{{ edizione.stato }}</span> {{ frase(edizione) }}</p>
    <p class="muted">Esito «{{ edizione.esito }}»
      <template v-if="edizione.esito_proposto && edizione.esito_proposto !== edizione.esito"> (gli indicatori propongono «{{ edizione.esito_proposto }}»)</template>
      <template v-if="edizione.esito_deciso_da"> · deciso da {{ edizione.esito_deciso_da }} il {{ quando(edizione.esito_deciso_il) }}<template v-if="edizione.motivazione">: «{{ edizione.motivazione }}»</template></template>
      · {{ edizione.documenti }} documenti · {{ edizione.anomalie.aperte }} anomalie aperte, {{ edizione.anomalie.da_rivedere }} da rivedere,
      {{ edizione.anomalie.riviste }} riviste<template v-if="edizione.rielaborata_il"> · rielaborata il {{ edizione.rielaborata_il }}</template></p>
    <p v-if="messaggio" class="ok" role="status">{{ messaggio }}</p>

    <div v-if="decide" class="azioni">
      <p v-if="edizione.gruppo" class="row gruppo-blocco">
        <label><input v-model="tuttoIlGruppo" type="checkbox" />
          Tutto il gruppo «{{ edizione.gruppo.nome }}» ({{ edizione.gruppo.edizioni }} edizioni) insieme</label>
        <span class="muted">vale per l'esito qui sotto e per le anomalie mostrate più in basso</span>
      </p>

      <form v-if="edizione.stato !== 'scollegata'" class="row esito" @submit.prevent>
        <strong>{{ edizione.stato === 'in uso' ? 'Esito' : 'Entra nel portale?' }}</strong>
        <label class="largo">Motivazione (obbligatoria)<input v-model="esitoForm.motivazione" required /></label>
        <IconaAzione v-for="x in ESITO_AZIONI" :key="x.esito" :icona="x.icona" :testo="x.testo"
                     :variante="x.esito === 'accettato' && edizione.stato === 'trattenuta' ? 'primaria' : 'normale'"
                     :etichetta="`${x.testo}: ${x.effetto}`" :disabilitato="occupato || !esitoForm.motivazione.trim() || edizione.esito === x.esito" :occupato="attesa.di(`esito-${x.esito}`)"
                     @click="decidiEsito(x.esito)" />
        <p v-if="restanoGravi" class="avviso piccolo">Restano {{ restanoGravi }} anomalie di gravità alta o media non ancora riviste.</p>
      </form>

      <p><IconaAzione :icona="RefreshCw" testo="Ricontrolla" etichetta="Riesegue i controlli su questa edizione; le decisioni prese restano"
                      lato="sinistra" :disabilitato="occupato" :occupato="attesa.di('ricontrolla')" @click="ricontrolla" /></p>
    </div>

    <details class="statistiche">
      <summary>Statistiche di qualità</summary>
      <StatisticheEdizione :edizione="edizione" />
    </details>
  </section>

  <section class="card">
    <h2>Anomalie <span class="muted piccolo">{{ gruppoAnomalie ? `del gruppo «${edizione?.gruppo?.nome}»` : edizione ? `di «${edizione.fonte}»` : 'delle edizioni in uso e dell\'intera base' }}</span></h2>
    <ElencoAnomalie ref="elencoAnomalie" :versione="scelta" :gruppo="gruppoAnomalie" :puo-decidere="decide" :puo-segnalare="puoSegnalare"
                    :blocco-segnala="bloccoSegnala" :severita="String(route.query.gravita ?? '')" :solo-segnalate="route.query.segnalate === 'true'"
                    @cambiate="anomalieCambiate" />
  </section>

  <details class="card controlli">
    <summary>Controlli eseguiti</summary>
    <ControlRuns @updated="caricaElenco(); caricaAnomalie()" />
  </details>
</template>

<style scoped>
.riepilogo { display: flex; flex-wrap: wrap; gap: .4rem; margin: .4rem 0 .6rem; }
.filtro { border: 1px solid var(--line); background: var(--surface); color: var(--ink); border-radius: 999px; padding: .25rem .8rem; cursor: pointer; font-size: .9rem; }
.filtro.premuto { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
.filtro.urgente:not(.premuto) { border-color: var(--warn); }
.filtro.urgente:not(.premuto) strong { color: var(--warn); }
.tabella { overflow-x: auto; }
.prime { margin: .5rem 0 .2rem; }
.link { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; padding: 0; text-decoration: underline; min-height: 0; }
tr.scelta td { background: var(--highlight); }
.piccolo { font-size: .8rem; }
.largo { flex: 1; min-width: 12rem; }
.cerca { align-items: end; }
.pagine { align-items: center; justify-content: center; margin-top: .6rem; }
.edizione h2 { display: flex; align-items: baseline; gap: .4rem; }
.uso { padding: .4rem .6rem; border-radius: var(--radius); background: var(--highlight); }
.uso.quarantena { background: var(--warn-bg); }
.uso.rifiutato { background: var(--crit-bg); }
.azioni { display: grid; gap: .6rem; margin: .6rem 0; }
.azioni form { align-items: end; border-top: 1px solid var(--line); padding-top: .6rem; }
.ok { color: var(--ok); background: var(--ok-bg); padding: .4rem .6rem; border-radius: var(--radius); }
.avviso { color: var(--warn); background: var(--warn-bg); padding: .35rem .6rem; border-radius: var(--radius); }
.azioni .avviso { margin: 0; flex-basis: 100%; }
tr.spuntata td { background: var(--highlight); }
.barra-edizioni { position: sticky; bottom: 0; z-index: 5; align-items: end; margin-top: .6rem; padding: .6rem .8rem; background: var(--surface);
  border: 1px solid var(--accent); border-radius: var(--radius); box-shadow: 0 -4px 14px rgb(0 0 0 / .08); }
.spunta { flex-direction: row; align-items: center; gap: .3rem; }
.statistiche summary, .controlli summary { cursor: pointer; font-weight: 600; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
