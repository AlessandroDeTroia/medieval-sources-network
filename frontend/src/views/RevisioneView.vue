<!-- Coda di revisione: edizione per edizione o sull'intera base (REQ-VAL-G4). La vedono tutti; chi ha un account
     segnala che cosa fare, decide un amministratore (REQ-VAL-G5). Per ogni edizione, le statistiche di qualità (REQ-VAL-G6).
     Due viste (REQ-UI-28): «Consulta», per tutti, mostra lo stato e le decisioni prese; «Decidi», solo per gli
     amministratori e loro vista di partenza, raccoglie ciò che cambia la base (decisioni, decisioni in blocco, esito,
     controlli). Separare consultazione e azioni riduce gli errori di modo (Norman 1983, doi:10.1145/2163.358092).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import {
  BookOpenCheck, Check, ChevronLeft, ChevronRight, CornerDownLeft, Eye, Filter, Flag, FlagOff, Gavel, Info, ListChecks, OctagonAlert, Pencil,
  RefreshCw, Send, TriangleAlert, X,
} from 'lucide-vue-next'
import { computed, onMounted, reactive, ref, watch, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DECISIONS, ESITI, STATIC, UNIRE, get, post, type Anomaly, type EdizioneRevisione, type Page } from '../api'
import ControlRuns from '../components/ControlRuns.vue'
import CosaPuoiFare from '../components/CosaPuoiFare.vue'
import IconaAzione from '../components/IconaAzione.vue'
import { PERMESSI_REVISIONE, motivoBlocco, ruoloDi } from '../permessi'
import type { RouteLocationRaw } from 'vue-router'
import StatisticheEdizione from '../components/StatisticheEdizione.vue'
import { sessione } from '../sessione'

const route = useRoute()
const router = useRouter()
const edizioni = ref<EdizioneRevisione[]>([])
const scelta = computed<number | null>(() => (route.query.versione ? Number(route.query.versione) : null))
const edizione = computed(() => edizioni.value.find(e => e.id === scelta.value) ?? null)

// gravità e segnalazioni si possono aprire dall'indirizzo (collegamenti delle notifiche, REQ-UI-18)
const filters = reactive({ severity: String(route.query.gravita ?? ''), decision_status: 'automatica, non rivista', rule: '',
  ambito: '', attiva: 'true', segnalate: route.query.segnalate === 'true' ? 'true' : '' })
const page = ref<Page<Anomaly> | null>(null)
const editing = ref<number | null>(null)
const form = reactive({ decision: 'adattare', reason: '' })
/** «decidi» per gli amministratori, «segnala» per gli altri */
const modo = ref<'decidi' | 'segnala'>('decidi')
const blocco = reactive({ decision: 'conferma', reason: '', gruppo: route.query.blocco === 'gruppo' })
const esitoForm = reactive({ esito: '', motivazione: '' })
const error = ref('')
const messaggio = ref('')
const occupato = ref(false)

const query = computed(() => scelta.value
  ? { ...filters, ambito: '', version: scelta.value }
  : filters)

async function caricaEdizioni() {
  try { edizioni.value = await get<EdizioneRevisione[]>('versioni/revisione/') } catch (e) { error.value = (e as Error).message }
}
async function load(url?: string) {
  error.value = ''
  try {
    page.value = url ? await (await fetch(url, { credentials: 'same-origin' })).json() : await get<Page<Anomaly>>('anomalie/', query.value)
  } catch (e) { error.value = (e as Error).message }
}
/** Vista: «decidi» solo per gli amministratori, ed è la loro vista di partenza; gli altri consultano (REQ-UI-28). */
const decide = computed(() => !STATIC && sessione.value.amministratore && route.query.vista !== 'consulta')
const conVista = (q: Record<string, string>): RouteLocationRaw =>
  ({ query: { ...q, ...(route.query.vista ? { vista: String(route.query.vista) } : {}) } })
function scegli(id: number | null) {
  void router.replace(conVista(id ? { versione: String(id) } : {}))
}
function vista(v: 'consulta' | 'decidi') {
  editing.value = null
  const q: Record<string, string> = scelta.value ? { versione: String(scelta.value) } : {}
  if (v === 'consulta') q.vista = 'consulta'
  void router.replace({ query: q })
}
const mia = (a: Anomaly) => a.segnalazioni?.find(x => x.autore === sessione.value.utente)
function open(a: Anomaly) {
  modo.value = sessione.value.amministratore ? 'decidi' : 'segnala'
  const m = modo.value === 'segnala' ? mia(a) : undefined
  editing.value = a.id; form.decision = m?.decision ?? a.decision; form.reason = m?.reason ?? ''
}
/** L'amministratore parte da una segnalazione: stessa decisione, motivazione che la cita. */
function usaSegnalazione(a: Anomaly, x: NonNullable<Anomaly['segnalazioni']>[number]) {
  modo.value = 'decidi'; editing.value = a.id; form.decision = x.decision
  form.reason = `Come segnalato da ${x.autore}: ${x.reason}`
}
async function save(a: Anomaly) {
  try {
    Object.assign(a, await post<Anomaly>(`anomalie/${a.id}/${modo.value === 'decidi' ? 'decide' : 'segnala'}/`, form))
    editing.value = null
    await caricaEdizioni()
  } catch (e) { error.value = (e as Error).message }
}
async function ritira(a: Anomaly) {
  try {
    Object.assign(a, await post<Anomaly>(`anomalie/${a.id}/segnala/`, { ritira: true }))
    editing.value = null
    await caricaEdizioni()
  } catch (e) { error.value = (e as Error).message }
}
async function azione(fn: () => Promise<string>) {
  error.value = ''; messaggio.value = ''; occupato.value = true
  try { messaggio.value = await fn(); await Promise.all([caricaEdizioni(), load()]) }
  catch (e) { error.value = (e as Error).message }
  finally { occupato.value = false }
}
const ricontrolla = () => azione(async () => {
  const r = await post<{ stats: { nuove?: number; non_piu_rilevate?: number; ancora_presenti?: number } }>(`versioni/${scelta.value}/ricontrolla/`, {})
  return `Controlli rieseguiti sull'edizione: ${r.stats.nuove ?? 0} nuove, ${r.stats.ancora_presenti ?? 0} ancora presenti, ${r.stats.non_piu_rilevate ?? 0} non più rilevate.`
})
const decidiInBlocco = () => azione(async () => {
  const r = await post<{ decise: number; edizioni?: number }>('anomalie/decidi-in-blocco/', {
    version: scelta.value, severity: filters.severity, rule: filters.rule, decision: blocco.decision, reason: blocco.reason,
    ...(sulGruppo.value ? { gruppo: true } : {}) })
  blocco.reason = ''
  return `${r.decise} anomalie segnate come riviste${sulGruppo.value ? ` in ${r.edizioni} edizioni del gruppo` : ''}.`
})
const decidiEsito = () => azione(async () => {
  const r = await post<EdizioneRevisione & { edizioni_decise?: number }>(`versioni/${scelta.value}/esito/`,
    { ...esitoForm, ...(sulGruppo.value ? { gruppo: true } : {}) })
  esitoForm.motivazione = ''
  return sulGruppo.value ? `Esito di ${r.edizioni_decise} edizioni del gruppo: ${r.esito}.` : `Esito dell'edizione: ${r.esito}.`
})

/** Decidere una volta sola su tutte le edizioni del gruppo (REQ-AGG-10): si sceglie qui, vale per i due moduli sotto. */
const sulGruppo = computed(() => blocco.gruppo && !!edizione.value?.gruppo)
const filtriBlocco = computed(() => [filters.severity && `gravità ${filters.severity}`, filters.rule && `regola ${filters.rule}`]
  .filter(Boolean).join(', ') || 'tutte le gravità e le regole')
const restanoGravi = computed(() => (edizione.value?.anomalie.alta_da_rivedere ?? 0) + (edizione.value?.anomalie.media_da_rivedere ?? 0))
const puoAgire = computed(() => !STATIC && sessione.value.autenticato)
const ruolo = computed(() => ruoloDi(sessione.value, STATIC))
const bloccoSegnala = computed(() => motivoBlocco('account', ruolo.value))
const bloccoAmministratore = computed(() => motivoBlocco('amministratori', ruolo.value))
/** Esito con lo stesso colore di «Fonti e corpus». */
const CLASSE_ESITO: Record<string, string> = { accettato: 'accettato', 'accettato con riserva': 'riserva', 'in quarantena': 'quarantena', rifiutato: 'rifiutato' }
/** «unire» si offre solo per un duplicato candidato tra due schede (REQ-ARR-28). */
const decisioniPer = (a: Anomaly): string[] => (a.rule === 'duplicato_candidato' ? [...DECISIONS, UNIRE] : [...DECISIONS])
/** Gravità con icona, colore e parola. */
const GRAVITA: Record<string, Component> = { alta: OctagonAlert, media: TriangleAlert, bassa: Info }
const etichettaAzione = (a: Anomaly) => sessione.value.amministratore ? `Decidi l'anomalia ${a.code}`
  : mia(a) ? `Cambia la tua segnalazione sull'anomalia ${a.code}` : `Segnala che cosa fare dell'anomalia ${a.code}`
const quando = (s: string | null) => s ? new Date(s).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' }) : '–'

watch(scelta, () => { esitoForm.esito = edizione.value?.esito ?? ''; void load() })
watch(edizione, e => { if (e && !esitoForm.esito) esitoForm.esito = e.esito })
onMounted(async () => { await caricaEdizioni(); await load() })
</script>

<template>
  <h1>Coda di revisione</h1>
  <p class="muted">Le anomalie trovate dai controlli, edizione per edizione, con le decisioni prese e le statistiche di qualità.</p>
  <CosaPuoiFare sezione="revisione" :voci="PERMESSI_REVISIONE" />

  <div class="viste" role="tablist" aria-label="Vista della revisione">
    <IconaAzione :icona="BookOpenCheck" testo="Consulta" ruolo="tab" :premuto="!decide" lato="sinistra"
                 etichetta="Lo stato della revisione, le anomalie e le decisioni prese: per tutti. Chi ha un account segnala." @click="vista('consulta')" />
    <IconaAzione :icona="Gavel" testo="Decidi" ruolo="tab" :premuto="decide" :bloccato="bloccoAmministratore"
                 etichetta="Decidere anomalie ed esiti, in blocco o una alla volta, e rieseguire i controlli: solo amministratori" @click="vista('decidi')" />
  </div>
  <p v-if="decide" class="muted nota-vista">Qui le decisioni cambiano la base comune; ogni decisione chiede la motivazione.</p>

  <section class="card">
    <h2>Edizioni</h2>
    <div class="tabella">
      <table class="edizioni">
        <thead><tr><th>Edizione</th><th>Esito</th><th class="num">Da rivedere</th><th v-for="g in ['alta', 'media', 'bassa']" :key="g" class="num" :title="`Anomalie di gravità ${g}`"><component :is="GRAVITA[g]" :size="15" aria-hidden="true" :class="`icona-${g}`" /><span class="sr-only">gravità </span>{{ g }}</th>
          <th class="num">Riviste</th><th class="num"><Flag :size="14" aria-hidden="true" /> Segnalate</th><th><span class="sr-only">Azioni</span></th></tr></thead>
        <tbody>
          <tr v-for="e in edizioni" :key="e.id" :class="{ scelta: e.id === scelta }">
            <td>{{ e.fonte }} <span class="muted">· {{ e.versione || `versione ${e.id}` }} · {{ e.portale }}</span></td>
            <td><span class="tag" :class="CLASSE_ESITO[e.esito]">{{ e.esito }}</span>
              <div v-if="e.esito_deciso_da" class="muted piccolo">deciso da {{ e.esito_deciso_da }}</div></td>
            <td class="num"><strong>{{ e.anomalie.da_rivedere }}</strong></td>
            <td class="num">{{ e.anomalie.alta }}</td><td class="num">{{ e.anomalie.media }}</td><td class="num">{{ e.anomalie.bassa }}</td>
            <td class="num">{{ e.anomalie.riviste }}</td>
            <td class="num">{{ e.anomalie.segnalate ?? 0 }}</td>
            <td><IconaAzione :icona="Eye" lato="destra" :premuto="e.id === scelta"
              :etichetta="e.id === scelta ? 'Torna a tutte le edizioni' : `Rivedi «${e.fonte}» ${e.versione || `versione ${e.id}`}`"
              @click="scegli(e.id === scelta ? null : e.id)" /></td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <section v-if="edizione" class="card edizione">
    <h2>{{ edizione.fonte }} <span class="muted">· {{ edizione.versione || `versione ${edizione.id}` }}</span></h2>
    <p>
      Esito <strong>{{ edizione.esito }}</strong>
      <span v-if="edizione.esito_proposto && edizione.esito_proposto !== edizione.esito" class="muted">(proposto dagli indicatori: {{ edizione.esito_proposto }})</span>
      <template v-if="edizione.esito_deciso_da"> · deciso da {{ edizione.esito_deciso_da }} il {{ quando(edizione.esito_deciso_il) }}<template v-if="edizione.motivazione">: «{{ edizione.motivazione }}»</template></template>
    </p>
    <p class="muted">{{ edizione.documenti }} documenti · {{ edizione.anomalie.aperte }} anomalie aperte, {{ edizione.anomalie.da_rivedere }} da rivedere,
      {{ edizione.anomalie.riviste }} riviste, {{ edizione.anomalie.non_piu_rilevate }} non più rilevate · ultimo controllo {{ quando(edizione.ultimo_controllo) }}
      <template v-if="edizione.rielaborata_il"> · rielaborata il {{ edizione.rielaborata_il }}</template></p>
    <p v-if="messaggio" class="ok" role="status">{{ messaggio }}</p>

    <StatisticheEdizione :edizione="edizione" />

    <div v-if="decide" class="azioni">
      <IconaAzione :icona="RefreshCw" testo="Ricontrolla" etichetta="Riesegue i controlli su questa edizione; le decisioni prese restano"
                   lato="sinistra" :disabilitato="occupato" @click="ricontrolla" />

      <p v-if="edizione.gruppo" class="row gruppo-blocco">
        <label><input v-model="blocco.gruppo" type="checkbox" />
          Decidi su tutte le {{ edizione.gruppo.edizioni }} edizioni del gruppo «{{ edizione.gruppo.nome }}», una volta sola</label>
        <span class="muted">vale per la decisione in blocco e per l'esito qui sotto; le fonti scollegate restano fuori</span>
      </p>
      <form class="row" @submit.prevent="decidiInBlocco">
        <strong>Decisione in blocco</strong>
        <span class="muted">sulle anomalie aperte e non ancora riviste {{ sulGruppo ? 'di tutte le edizioni del gruppo' : 'di questa edizione' }} ({{ filtriBlocco }})</span>
        <label>Decisione<select v-model="blocco.decision"><option value="conferma">conferma la predefinita</option>
          <option v-for="d in DECISIONS" :key="d">{{ d }}</option></select></label>
        <label style="flex:1">Motivazione (obbligatoria)<input v-model="blocco.reason" required /></label>
        <IconaAzione :icona="ListChecks" testo="Applica" tipo="submit" variante="primaria" etichetta="Applica la decisione a tutte le anomalie filtrate" :disabilitato="occupato" />
      </form>

      <form class="row" @submit.prevent="decidiEsito">
        <strong>{{ sulGruppo ? 'Esito delle edizioni del gruppo' : "Esito dell'edizione" }}</strong>
        <label>Esito<select v-model="esitoForm.esito"><option v-for="x in ESITI" :key="x">{{ x }}</option></select></label>
        <label style="flex:1">Motivazione (obbligatoria)<input v-model="esitoForm.motivazione" required /></label>
        <IconaAzione :icona="Gavel" testo="Decidi l'esito" tipo="submit" variante="primaria" etichetta="Fissa l'esito dell'edizione con la motivazione" :disabilitato="occupato" />
        <p v-if="restanoGravi" class="avviso">Restano {{ restanoGravi }} anomalie di gravità alta o media non ancora riviste.</p>
      </form>
    </div>
  </section>

  <ControlRuns @updated="caricaEdizioni(); load()" />
  <form class="row" @submit.prevent="load()">
    <label>Gravità<select v-model="filters.severity"><option value="">tutte</option><option>alta</option><option>media</option><option>bassa</option></select></label>
    <label>Stato<select v-model="filters.decision_status"><option value="">tutti</option><option>automatica, non rivista</option><option>rivista</option></select></label>
    <label v-if="!scelta">Ambito<select v-model="filters.ambito"><option value="">tutti</option><option value="versione">versioni delle fonti</option><option value="portale">intera base e reti</option></select></label>
    <label>Rilevamento<select v-model="filters.attiva"><option value="true">ancora rilevate</option><option value="false">non più rilevate</option><option value="">tutte</option></select></label>
    <label>Segnalazioni<select v-model="filters.segnalate"><option value="">tutte</option><option value="true">segnalate, da decidere</option></select></label>
    <label>Regola<input v-model="filters.rule" placeholder="es. voce_di_rinvio" /></label>
    <IconaAzione :icona="Filter" testo="Filtra" tipo="submit" etichetta="Applica i filtri all'elenco delle anomalie" />
  </form>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <template v-if="page">
    <p class="muted">{{ page.count }} anomalie<template v-if="edizione"> di «{{ edizione.fonte }}»</template></p>
    <table>
      <thead><tr><th>Gravità</th><th>Regola</th><th>Oggetto</th><th>Messaggio</th><th>Decisione</th><th></th></tr></thead>
      <tbody>
        <template v-for="a in page.results" :key="a.id">
          <tr>
            <td><span class="tag gravita" :class="a.severity"><component :is="GRAVITA[a.severity] ?? Info" :size="13" aria-hidden="true" /> {{ a.severity }}</span></td>
            <td>
              <code>{{ a.rule }}</code><br><span class="muted">livello {{ a.level }}</span>
              <span v-if="a.ambito === 'portale'" class="tag" style="margin-left:.3rem">intera base</span>
              <span v-if="a.attiva === false" class="tag ok" style="margin-left:.3rem">non più rilevata</span>
            </td>
            <td>{{ a.target }}</td>
            <td>{{ a.message }}
              <ul v-if="a.segnalazioni?.length" class="segnalazioni" :aria-label="`Segnalazioni sull'anomalia ${a.code}`">
                <li v-for="x in a.segnalazioni" :key="x.id">
                  <strong>{{ x.autore }}</strong> propone <em>{{ x.decision }}</em>: «{{ x.reason }}» <span class="muted">{{ quando(x.aggiornata_il) }}</span>
                  <IconaAzione v-if="decide" :icona="CornerDownLeft" variante="tenue"
                               :etichetta="`Decidi partendo dalla segnalazione di ${x.autore}`" @click="usaSegnalazione(a, x)" />
                </li>
              </ul>
            </td>
            <td>{{ a.decision }}<br><span class="muted">{{ a.decision_status }}<template v-if="a.decisa_da"> da {{ a.decisa_da }}</template></span></td>
            <td><IconaAzione v-if="decide || (puoAgire && !sessione.amministratore)" :icona="decide ? Gavel : mia(a) ? Pencil : Flag" :etichetta="etichettaAzione(a)"
                             :premuto="editing === a.id" lato="destra" @click="open(a)" />
              <IconaAzione v-else-if="puoAgire" :icona="Gavel" variante="tenue" lato="destra" :etichetta="`Decidi l'anomalia ${a.code} nella vista «Decidi»`"
                           :to="{ query: { ...(scelta ? { versione: String(scelta) } : {}) } }" />
              <IconaAzione v-else :icona="Flag" variante="tenue" lato="destra" :etichetta="`Segnala che cosa fare dell'anomalia ${a.code}`" :bloccato="bloccoSegnala" /></td>
          </tr>
          <tr v-if="editing === a.id">
            <td colspan="6">
              <form class="row" @submit.prevent="save(a)">
                <label>{{ modo === 'decidi' ? 'Decisione' : 'Che cosa fare' }}<select v-model="form.decision"><option v-for="d in decisioniPer(a)" :key="d">{{ d }}</option></select></label>
                <label style="flex:1">Motivazione (obbligatoria)<input v-model="form.reason" required /></label>
                <IconaAzione :icona="modo === 'decidi' ? Check : Send" tipo="submit" variante="primaria"
                             :testo="modo === 'decidi' ? 'Salva' : 'Invia'" :etichetta="modo === 'decidi' ? 'Salva la decisione' : 'Invia la segnalazione agli amministratori'" />
                <IconaAzione v-if="modo === 'segnala' && mia(a)" :icona="FlagOff" etichetta="Ritira la tua segnalazione" @click="ritira(a)" />
                <IconaAzione :icona="X" etichetta="Annulla" lato="destra" @click="editing = null" />
              </form>
              <p v-if="form.decision === UNIRE" class="muted unire">
                {{ modo === 'decidi' ? 'Salvando, le due schede si uniscono subito.' : 'Chiedi agli amministratori di unire le due schede.' }}
                Resta principale quella scelta dai criteri del controllo dei duplicati (per impostazione il nome in italiano), che si
                ordinano in <RouterLink to="/amministrazione?scheda=moduli">Amministrazione → Moduli</RouterLink>; l'unione si annulla dalla scheda.</p>
            </td>
          </tr>
        </template>
      </tbody>
    </table>
    <p class="row" style="margin-top:.8rem">
      <IconaAzione :icona="ChevronLeft" etichetta="Anomalie precedenti" lato="sinistra" :disabilitato="!page.previous" @click="load(page.previous!)" />
      <IconaAzione :icona="ChevronRight" etichetta="Anomalie successive" :disabilitato="!page.next" @click="load(page.next!)" />
    </p>
  </template>
</template>

<style scoped>
.tabella { overflow-x: auto; }
tr.scelta td { background: var(--highlight); }
.piccolo { font-size: .8rem; }
.azioni { display: grid; gap: .8rem; margin-top: .6rem; }
.azioni form { align-items: end; border-top: 1px solid var(--line); padding-top: .6rem; }
.ok { color: var(--ok); background: var(--ok-bg); padding: .4rem .6rem; border-radius: var(--radius); }
.avviso { color: var(--warn); background: var(--warn-bg); padding: .3rem .6rem; border-radius: var(--radius); margin: 0; flex-basis: 100%; }
.tag.crit { color: var(--crit); background: var(--crit-bg); }
.segnalazioni { margin: .35rem 0 0; padding-left: 1rem; font-size: .85rem; }
.segnalazioni li { margin-bottom: .2rem; }
.viste { display: flex; gap: .3rem; margin: .2rem 0 .6rem; border-bottom: 1px solid var(--line); padding-bottom: .4rem; }
.nota-vista { margin: -.2rem 0 .8rem; font-size: .88rem; }
.tag.gravita { display: inline-flex; align-items: center; gap: .25rem; }
th .icona-alta { color: var(--crit); } th .icona-media { color: var(--warn); } th .icona-bassa { color: var(--muted); }
th svg { vertical-align: -2px; margin-right: .15rem; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
.unire { font-size: .85rem; margin: .3rem 0 0; }
</style>
