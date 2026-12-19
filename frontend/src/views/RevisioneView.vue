<!-- Revisione in una pagina sola (REQ-UI-34), pensata per moltissime edizioni.
     - Panoramica prima, poi filtri e dettaglio a richiesta (Shneiderman 1996, doi:10.1109/VL.1996.545307): in testa
       quante edizioni sono attive, trattenute, da rivedere, segnalate, e ognuno di questi numeri è un filtro;
       l'elenco è a pagine, con ricerca e gruppi, e mostra per prime le versioni trattenute, poi quelle in uso.
     - L'esito fa da cancello (REQ-VAL-G8): una versione nuova si ammette o si rifiuta qui, e la pagina dice che cosa
       usa intanto il portale.
     - Ogni anomalia offre solo le scelte che hanno senso, ciascuna con il suo effetto detto prima (REQ-VAL-G9,
       vedi AnomaliaRevisione.vue). Non ci sono più due viste: chi può decidere decide sul posto, gli altri segnalano.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import {
  Ban, Check, ChevronLeft, ChevronRight, Eye, ListChecks, RefreshCw, Search, ShieldCheck, X,
} from 'lucide-vue-next'
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { STATIC, get, post, type Anomaly, type EdizioneRevisione, type ElencoRevisione, type Page } from '../api'
import AnomaliaRevisione from '../components/AnomaliaRevisione.vue'
import ControlRuns from '../components/ControlRuns.vue'
import CosaPuoiFare from '../components/CosaPuoiFare.vue'
import IconaAzione from '../components/IconaAzione.vue'
import StatisticheEdizione from '../components/StatisticheEdizione.vue'
import { PERMESSI_REVISIONE, motivoBlocco, ruoloDi } from '../permessi'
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
const occupato = ref(false)

async function caricaElenco() {
  try {
    elenco.value = await get<ElencoRevisione>('versioni/revisione/', {
      stato: ricerca.stato, pagina: ricerca.pagina, ...(ricerca.q ? { q: ricerca.q } : {}),
      ...(ricerca.gruppo ? { gruppo: ricerca.gruppo } : {}) })
  } catch (e) { error.value = (e as Error).message }
}
function filtra(stato: Stato) { ricerca.stato = stato; ricerca.pagina = 1; void caricaElenco() }
function pagina(delta: number) { ricerca.pagina += delta; void caricaElenco() }
function cerca() { ricerca.pagina = 1; void caricaElenco() }

// ------------------------------------------------------------------ un'edizione
const scelta = computed<number | null>(() => (route.query.versione ? Number(route.query.versione) : null))
const edizione = ref<EdizioneRevisione | null>(null)
async function caricaEdizione() {
  // ricaricando la stessa edizione la pagina resta com'è (moduli compresi); cambiandola si svuota
  if (edizione.value?.id !== scelta.value) edizione.value = null
  if (!scelta.value) return
  try { edizione.value = await get<EdizioneRevisione>(`versioni/${scelta.value}/revisione/`) }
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

// ------------------------------------------------------------------ anomalie
const filtri = reactive({ severity: String(route.query.gravita ?? ''), stato: 'da rivedere', q: '',
  segnalate: route.query.segnalate === 'true' })
const anomalie = ref<Page<Anomaly> | null>(null)
const query = computed(() => ({
  ...(scelta.value ? { version: scelta.value } : { in_uso: 'true' }),
  ...(filtri.severity ? { severity: filtri.severity } : {}),
  ...(filtri.stato === 'da rivedere' ? { decision_status: 'automatica, non rivista', attiva: 'true' }
    : filtri.stato === 'riviste' ? { decision_status: 'rivista' }
      : filtri.stato === 'non più rilevate' ? { attiva: 'false' } : {}),
  ...(filtri.segnalate ? { segnalate: 'true' } : {}),
  ...(filtri.q ? { q: filtri.q } : {}),
}))
async function caricaAnomalie(url?: string) {
  try {
    anomalie.value = url ? await (await fetch(url, { credentials: 'same-origin' })).json() : await get<Page<Anomaly>>('anomalie/', query.value)
  } catch (e) { error.value = (e as Error).message }
}
function cambiata(nuova: Anomaly) {
  if (!anomalie.value) return
  const i = anomalie.value.results.findIndex(x => x.id === nuova.id)
  if (i >= 0) anomalie.value.results[i] = nuova
  void Promise.all([caricaElenco(), caricaEdizione()])
}

// ------------------------------------------------------------------ chi può che cosa
const decide = computed(() => !STATIC && sessione.value.amministratore)
const puoSegnalare = computed(() => !STATIC && sessione.value.autenticato && !sessione.value.amministratore)
const ruolo = computed(() => ruoloDi(sessione.value, STATIC))
const bloccoSegnala = computed(() => motivoBlocco('account', ruolo.value))

// ------------------------------------------------------------------ azioni sull'edizione (amministratori)
async function azione(fn: () => Promise<string>) {
  error.value = ''; messaggio.value = ''; occupato.value = true
  try { messaggio.value = await fn(); await Promise.all([caricaElenco(), caricaEdizione(), caricaAnomalie()]) }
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
const decidiEsito = (esito: string) => azione(async () => {
  const r = await post<EdizioneRevisione & { edizioni_decise?: number }>(`versioni/${scelta.value}/esito/`,
    { esito, motivazione: esitoForm.motivazione, ...(sulGruppo.value ? { gruppo: true } : {}) })
  esitoForm.motivazione = ''
  return sulGruppo.value ? `Esito di ${r.edizioni_decise} edizioni del gruppo: ${r.esito}.` : `Esito della versione: ${r.esito}.`
})
const ricontrolla = () => azione(async () => {
  const r = await post<{ stats: { nuove?: number; non_piu_rilevate?: number; ancora_presenti?: number } }>(`versioni/${scelta.value}/ricontrolla/`, {})
  return `Controlli rieseguiti: ${r.stats.nuove ?? 0} nuove, ${r.stats.ancora_presenti ?? 0} ancora presenti, ${r.stats.non_piu_rilevate ?? 0} non più rilevate.`
})
/** Decisione in blocco sulle anomalie da rivedere (filtro di gravità compreso), sull'edizione o sul suo gruppo. */
const blocco = reactive({ reason: '', gruppo: route.query.blocco === 'gruppo' })
const sulGruppo = computed(() => blocco.gruppo && !!edizione.value?.gruppo)
const decidiInBlocco = (decision: 'accettare' | 'rifiutare') => azione(async () => {
  const r = await post<{ decise: number; saltate: number; edizioni?: number }>('anomalie/decidi-in-blocco/', {
    version: scelta.value, severity: filtri.severity, decision, reason: blocco.reason, ...(sulGruppo.value ? { gruppo: true } : {}) })
  blocco.reason = ''
  const dove = sulGruppo.value ? ` in ${r.edizioni} edizioni del gruppo` : ''
  return `${r.decise} anomalie decise «${decision === 'accettare' ? 'va bene' : 'escludi'}»${dove}`
    + (r.saltate ? `; ${r.saltate} lasciate da rivedere perché non indicano nulla da escludere.` : '.')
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

watch(scelta, () => { messaggio.value = ''; void caricaEScorri(); void caricaAnomalie() })
onMounted(() => Promise.all([caricaElenco(), caricaEdizione(), caricaAnomalie()]))
</script>

<template>
  <h1>Revisione</h1>
  <p class="muted">Che cosa hanno trovato i controlli nelle edizioni, e che cosa farne. In testa le versioni nuove da ammettere,
    poi le edizioni in uso nel portale.</p>
  <CosaPuoiFare sezione="revisione" :voci="PERMESSI_REVISIONE" />
  <p v-if="error" class="error" role="alert">{{ error }}</p>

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
  </p>

  <section class="card">
    <form class="row cerca" role="search" @submit.prevent="cerca">
      <label class="largo">Cerca una fonte o un portale<input v-model="ricerca.q" type="search" placeholder="es. Registri, Textor" /></label>
      <label v-if="elenco?.gruppi.length">Gruppo<select v-model="ricerca.gruppo" @change="cerca">
        <option value="">tutti</option>
        <option v-for="g in elenco.gruppi" :key="g.id" :value="String(g.id)">{{ g.nome }} ({{ g.edizioni }}<template v-if="g.da_rivedere">, {{ g.da_rivedere }} da rivedere</template>)</option>
      </select></label>
      <IconaAzione :icona="Search" testo="Cerca" tipo="submit" etichetta="Cerca tra le edizioni" />
    </form>

    <template v-if="elenco">
      <p v-if="!elenco.results.length" class="muted">Nessuna edizione con questi filtri.</p>
      <div v-else class="tabella">
        <table class="edizioni">
          <thead><tr><th>Edizione</th><th>Nel portale</th><th class="num">Da rivedere</th><th class="num">Segnalate</th><th><span class="sr-only">Azioni</span></th></tr></thead>
          <tbody>
            <tr v-for="e in elenco.results" :key="e.id" :class="{ scelta: e.id === scelta }">
              <td>{{ e.fonte }} <span class="muted">· {{ versioneDi(e) }} · {{ e.portale }}<template v-if="e.gruppo"> · {{ e.gruppo.nome }}</template></span></td>
              <td><span class="tag" :class="CLASSE_STATO[e.stato ?? '']">{{ e.stato }}</span>
                <div v-if="e.stato === 'trattenuta' && e.in_uso" class="muted piccolo">in uso: {{ versioneDi(e.in_uso) }}</div></td>
              <td class="num"><strong>{{ e.anomalie.da_rivedere }}</strong>
                <span v-if="e.anomalie.alta_da_rivedere" class="muted piccolo"> · {{ e.anomalie.alta_da_rivedere }} alta</span></td>
              <td class="num">{{ e.anomalie.segnalate ?? 0 }}</td>
              <td><IconaAzione :icona="Eye" lato="destra" :premuto="e.id === scelta"
                :etichetta="e.id === scelta ? 'Chiudi l\'edizione' : `Rivedi «${e.fonte}» ${versioneDi(e)}`"
                @click="scegli(e.id === scelta ? null : e.id)" /></td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="elenco.pagine > 1" class="row pagine">
        <IconaAzione :icona="ChevronLeft" etichetta="Edizioni precedenti" lato="sinistra" :disabilitato="elenco.pagina <= 1" @click="pagina(-1)" />
        <span class="muted">pagina {{ elenco.pagina }} di {{ elenco.pagine }} · {{ elenco.count }} edizioni</span>
        <IconaAzione :icona="ChevronRight" etichetta="Edizioni successive" :disabilitato="elenco.pagina >= elenco.pagine" @click="pagina(1)" />
      </p>
    </template>
  </section>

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
        <label><input v-model="blocco.gruppo" type="checkbox" />
          Decidi una volta sola per tutte le {{ edizione.gruppo.edizioni }} edizioni del gruppo «{{ edizione.gruppo.nome }}»</label>
        <span class="muted">vale per l'esito e per la decisione in blocco qui sotto</span>
      </p>

      <form v-if="edizione.stato !== 'scollegata'" class="row esito" @submit.prevent>
        <strong>{{ edizione.stato === 'in uso' ? 'Esito' : 'Entra nel portale?' }}</strong>
        <label class="largo">Motivazione (obbligatoria)<input v-model="esitoForm.motivazione" required /></label>
        <IconaAzione v-for="x in ESITO_AZIONI" :key="x.esito" :icona="x.icona" :testo="x.testo"
                     :variante="x.esito === 'accettato' && edizione.stato === 'trattenuta' ? 'primaria' : 'normale'"
                     :etichetta="`${x.testo}: ${x.effetto}`" :disabilitato="occupato || !esitoForm.motivazione.trim() || edizione.esito === x.esito"
                     @click="decidiEsito(x.esito)" />
        <p v-if="restanoGravi" class="avviso piccolo">Restano {{ restanoGravi }} anomalie di gravità alta o media non ancora riviste.</p>
      </form>

      <form class="row" @submit.prevent>
        <strong>In blocco</strong>
        <span class="muted">le anomalie da rivedere {{ sulGruppo ? 'di tutto il gruppo' : 'di questa edizione' }}{{ filtri.severity ? ` di gravità ${filtri.severity}` : '' }}</span>
        <label class="largo">Motivazione (obbligatoria)<input v-model="blocco.reason" required /></label>
        <IconaAzione :icona="Check" testo="Vanno bene" etichetta="Tutte «va bene»: i dati restano come sono e contano" :disabilitato="occupato || !blocco.reason.trim()" @click="decidiInBlocco('accettare')" />
        <IconaAzione :icona="Ban" testo="Escludi" etichetta="Tutte «escludi», dove indicano qualcosa da escludere; le altre restano da rivedere" :disabilitato="occupato || !blocco.reason.trim()" @click="decidiInBlocco('rifiutare')" />
      </form>
      <p><IconaAzione :icona="RefreshCw" testo="Ricontrolla" etichetta="Riesegue i controlli su questa edizione; le decisioni prese restano"
                      lato="sinistra" :disabilitato="occupato" @click="ricontrolla" /></p>
    </div>

    <details class="statistiche">
      <summary>Statistiche di qualità</summary>
      <StatisticheEdizione :edizione="edizione" />
    </details>
  </section>

  <section class="card">
    <h2>Anomalie <span class="muted piccolo">{{ edizione ? `di «${edizione.fonte}»` : 'delle edizioni in uso e dell\'intera base' }}</span></h2>
    <form class="row" @submit.prevent="caricaAnomalie()">
      <label>Gravità<select v-model="filtri.severity" @change="caricaAnomalie()"><option value="">tutte</option><option>alta</option><option>media</option><option>bassa</option></select></label>
      <label>Stato<select v-model="filtri.stato" @change="caricaAnomalie()"><option>da rivedere</option><option>riviste</option><option>non più rilevate</option><option>tutte</option></select></label>
      <label class="spunta"><input v-model="filtri.segnalate" type="checkbox" @change="caricaAnomalie()" /> solo le segnalate</label>
      <label class="largo">Cerca<input v-model="filtri.q" type="search" placeholder="nel messaggio, nella regola, nel bersaglio" /></label>
      <IconaAzione :icona="ListChecks" testo="Mostra" tipo="submit" etichetta="Applica i filtri alle anomalie" />
    </form>
    <template v-if="anomalie">
      <p class="muted">{{ anomalie.count }} anomalie</p>
      <ul class="anomalie">
        <AnomaliaRevisione v-for="a in anomalie.results" :key="a.id" :anomalia="a" :puo-decidere="decide"
                           :puo-segnalare="puoSegnalare" :blocco-segnala="bloccoSegnala" @cambiata="cambiata" />
      </ul>
      <p v-if="anomalie.previous || anomalie.next" class="row">
        <IconaAzione :icona="ChevronLeft" etichetta="Anomalie precedenti" lato="sinistra" :disabilitato="!anomalie.previous" @click="caricaAnomalie(anomalie.previous!)" />
        <IconaAzione :icona="ChevronRight" etichetta="Anomalie successive" :disabilitato="!anomalie.next" @click="caricaAnomalie(anomalie.next!)" />
      </p>
    </template>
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
.anomalie { padding: 0; margin: 0; }
.spunta { flex-direction: row; align-items: center; gap: .3rem; }
.statistiche summary, .controlli summary { cursor: pointer; font-weight: 600; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
