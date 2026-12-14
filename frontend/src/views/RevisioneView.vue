<!-- Coda di revisione: edizione per edizione o sull'intera base (REQ-VAL-G4). La vedono tutti; chi ha un account
     segnala che cosa fare, decide un amministratore (REQ-VAL-G5). Per ogni edizione, le statistiche di qualità (REQ-VAL-G6).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DECISIONS, ESITI, STATIC, get, post, type Anomaly, type EdizioneRevisione, type Page } from '../api'
import ControlRuns from '../components/ControlRuns.vue'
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
const blocco = reactive({ decision: 'conferma', reason: '' })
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
function scegli(id: number | null) {
  void router.replace({ query: id ? { versione: String(id) } : {} })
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
  const r = await post<{ decise: number }>('anomalie/decidi-in-blocco/', {
    version: scelta.value, severity: filters.severity, rule: filters.rule, decision: blocco.decision, reason: blocco.reason })
  blocco.reason = ''
  return `${r.decise} anomalie segnate come riviste.`
})
const decidiEsito = () => azione(async () => {
  const r = await post<EdizioneRevisione>(`versioni/${scelta.value}/esito/`, { ...esitoForm })
  esitoForm.motivazione = ''
  return `Esito dell'edizione: ${r.esito}.`
})

const filtriBlocco = computed(() => [filters.severity && `gravità ${filters.severity}`, filters.rule && `regola ${filters.rule}`]
  .filter(Boolean).join(', ') || 'tutte le gravità e le regole')
const restanoGravi = computed(() => (edizione.value?.anomalie.alta_da_rivedere ?? 0) + (edizione.value?.anomalie.media_da_rivedere ?? 0))
const puoAgire = computed(() => !STATIC && sessione.value.autenticato)
const quando = (s: string | null) => s ? new Date(s).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' }) : '–'

watch(scelta, () => { esitoForm.esito = edizione.value?.esito ?? ''; void load() })
watch(edizione, e => { if (e && !esitoForm.esito) esitoForm.esito = e.esito })
onMounted(async () => { await caricaEdizioni(); await load() })
</script>

<template>
  <h1>Coda di revisione</h1>
  <p class="muted">Ogni anomalia ha una decisione predefinita applicata quando il controllo la trova. La revisione è visibile a tutti:
    chi ha un account può segnalare che cosa farne, con una motivazione; la decisione finale, sulle anomalie e sull'esito
    di ogni edizione, spetta sempre a un amministratore. Per ogni edizione ci sono anche le statistiche che aiutano a capirne la qualità.</p>

  <section class="card">
    <h2>Edizioni</h2>
    <div class="tabella">
      <table class="edizioni">
        <thead><tr><th>Edizione</th><th>Esito</th><th class="num">Da rivedere</th><th class="num">alta</th><th class="num">media</th><th class="num">bassa</th><th class="num">Riviste</th><th class="num">Segnalate</th><th></th></tr></thead>
        <tbody>
          <tr v-for="e in edizioni" :key="e.id" :class="{ scelta: e.id === scelta }">
            <td>{{ e.fonte }} <span class="muted">· {{ e.versione || `versione ${e.id}` }} · {{ e.portale }}</span></td>
            <td><span class="tag" :class="{ ok: e.esito === 'accettato', crit: e.esito === 'rifiutato' }">{{ e.esito }}</span>
              <div v-if="e.esito_deciso_da" class="muted piccolo">deciso da {{ e.esito_deciso_da }}</div></td>
            <td class="num"><strong>{{ e.anomalie.da_rivedere }}</strong></td>
            <td class="num">{{ e.anomalie.alta }}</td><td class="num">{{ e.anomalie.media }}</td><td class="num">{{ e.anomalie.bassa }}</td>
            <td class="num">{{ e.anomalie.riviste }}</td>
            <td class="num">{{ e.anomalie.segnalate ?? 0 }}</td>
            <td><button type="button" class="secondary" :aria-pressed="e.id === scelta" @click="scegli(e.id === scelta ? null : e.id)">
              {{ e.id === scelta ? 'Tutte' : 'Rivedi' }}</button></td>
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

    <div v-if="!STATIC && sessione.amministratore" class="azioni">
      <button type="button" :disabled="occupato" @click="ricontrolla">Ricontrolla questa edizione</button>

      <form class="row" @submit.prevent="decidiInBlocco">
        <strong>Decisione in blocco</strong>
        <span class="muted">sulle anomalie aperte e non ancora riviste di questa edizione ({{ filtriBlocco }})</span>
        <label>Decisione<select v-model="blocco.decision"><option value="conferma">conferma la predefinita</option>
          <option v-for="d in DECISIONS" :key="d">{{ d }}</option></select></label>
        <label style="flex:1">Motivazione (obbligatoria)<input v-model="blocco.reason" required /></label>
        <button :disabled="occupato">Applica</button>
      </form>

      <form class="row" @submit.prevent="decidiEsito">
        <strong>Esito dell'edizione</strong>
        <label>Esito<select v-model="esitoForm.esito"><option v-for="x in ESITI" :key="x">{{ x }}</option></select></label>
        <label style="flex:1">Motivazione (obbligatoria)<input v-model="esitoForm.motivazione" required /></label>
        <button :disabled="occupato">Decidi l'esito</button>
        <p v-if="restanoGravi" class="avviso">Restano {{ restanoGravi }} anomalie di gravità alta o media non ancora riviste.</p>
      </form>
    </div>
    <p v-else-if="puoAgire" class="muted">Puoi segnalare che cosa fare di ciascuna anomalia qui sotto; le decisioni, la decisione in blocco,
      un nuovo controllo e l'esito dell'edizione spettano a un amministratore.</p>
    <p v-else-if="!STATIC" class="muted"><RouterLink :to="{ name: 'accedi', query: { dopo: route.fullPath } }">Accedere</RouterLink> per segnalare che cosa fare.</p>
  </section>

  <ControlRuns @updated="caricaEdizioni(); load()" />
  <form class="row" @submit.prevent="load()">
    <label>Gravità<select v-model="filters.severity"><option value="">tutte</option><option>alta</option><option>media</option><option>bassa</option></select></label>
    <label>Stato<select v-model="filters.decision_status"><option value="">tutti</option><option>automatica, non rivista</option><option>rivista</option></select></label>
    <label v-if="!scelta">Ambito<select v-model="filters.ambito"><option value="">tutti</option><option value="versione">versioni delle fonti</option><option value="portale">intera base e reti</option></select></label>
    <label>Rilevamento<select v-model="filters.attiva"><option value="true">ancora rilevate</option><option value="false">non più rilevate</option><option value="">tutte</option></select></label>
    <label>Segnalazioni<select v-model="filters.segnalate"><option value="">tutte</option><option value="true">segnalate, da decidere</option></select></label>
    <label>Regola<input v-model="filters.rule" placeholder="es. voce_di_rinvio" /></label>
    <button>Filtra</button>
  </form>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <template v-if="page">
    <p class="muted">{{ page.count }} anomalie<template v-if="edizione"> di «{{ edizione.fonte }}»</template></p>
    <table>
      <thead><tr><th>Gravità</th><th>Regola</th><th>Oggetto</th><th>Messaggio</th><th>Decisione</th><th></th></tr></thead>
      <tbody>
        <template v-for="a in page.results" :key="a.id">
          <tr>
            <td><span class="tag" :class="a.severity">{{ a.severity }}</span></td>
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
                  <button v-if="puoAgire && sessione.amministratore" type="button" class="link" @click="usaSegnalazione(a, x)">Usa</button>
                </li>
              </ul>
            </td>
            <td>{{ a.decision }}<br><span class="muted">{{ a.decision_status }}<template v-if="a.decisa_da"> da {{ a.decisa_da }}</template></span></td>
            <td><button v-if="puoAgire" class="secondary" @click="open(a)">
              {{ sessione.amministratore ? 'Decidi' : mia(a) ? 'Cambia segnalazione' : 'Segnala' }}</button></td>
          </tr>
          <tr v-if="editing === a.id">
            <td colspan="6">
              <form class="row" @submit.prevent="save(a)">
                <label>{{ modo === 'decidi' ? 'Decisione' : 'Che cosa fare' }}<select v-model="form.decision"><option v-for="d in DECISIONS" :key="d">{{ d }}</option></select></label>
                <label style="flex:1">Motivazione (obbligatoria)<input v-model="form.reason" required /></label>
                <button>{{ modo === 'decidi' ? 'Salva la decisione' : 'Invia la segnalazione' }}</button>
                <button v-if="modo === 'segnala' && mia(a)" type="button" class="secondary" @click="ritira(a)">Ritira la segnalazione</button>
                <button type="button" class="secondary" @click="editing = null">Annulla</button>
              </form>
            </td>
          </tr>
        </template>
      </tbody>
    </table>
    <p class="row" style="margin-top:.8rem">
      <button class="secondary" :disabled="!page.previous" @click="load(page.previous!)">Precedenti</button>
      <button class="secondary" :disabled="!page.next" @click="load(page.next!)">Successive</button>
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
button.link { background: none; border: 0; padding: 0 .2rem; color: var(--link); text-decoration: underline; cursor: pointer; font-size: inherit; }
</style>
