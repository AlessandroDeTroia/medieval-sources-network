<!-- Anomalie da rivedere, anche a migliaia (REQ-UI-35).
     - Righe compatte con la casella: si sceglie una riga, un intervallo (clic con il tasto Maiuscolo), la pagina, oppure
       «tutte quelle che rispondono ai filtri», come nelle caselle di posta.
     - «Per regola» raggruppa le anomalie dello stesso tipo, con un esempio e quante sono: si rivede un gruppo
       aprendolo e lo si sceglie intero con una casella (prima la panoramica, poi il dettaglio: Shneiderman 1996,
       doi:10.1109/VL.1996.545307).
     - La barra in basso mostra quante sono scelte e le decisioni; prima di confermare dice che cosa cambierà, per
       tipo, e che cosa si salterà (feedforward: Vermeulen et al. 2013, doi:10.1145/2470654.2466255). Un'operazione
       grande si conferma con la motivazione e si annulla cambiando decisione (Norman 1983, doi:10.1145/2163.358092).
     Gli amministratori decidono, chi ha un account segnala.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Ban, Check, ChevronDown, ChevronLeft, ChevronRight, ChevronRight as Apri, Clock, Columns2, GitMerge, ListChecks, Rows3, WandSparkles, X } from 'lucide-vue-next'
import { computed, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { get, post, type Anomaly, type Page } from '../api'
import { usaAttesa } from '../attesa'
import AnomaliaRevisione from './AnomaliaRevisione.vue'
import IconaAzione from './IconaAzione.vue'
import Rotella from './Rotella.vue'

const props = defineProps<{
  /** versione aperta; senza, le edizioni in uso e l'intera base */
  versione: number | null
  /** gruppo di fonti: le anomalie delle sue edizioni in uso */
  gruppo?: number | null
  puoDecidere: boolean
  puoSegnalare: boolean
  bloccoSegnala?: string
  severita?: string
  soloSegnalate?: boolean
}>()
const emit = defineEmits<{ cambiate: [] }>()

interface Gruppo { rule: string; severity: string; n: number; da_rivedere: number; edizioni: number; esempio: string }
interface Anteprima {
  totale: number; azione: 'decide' | 'segnala'; prova: boolean; stima: boolean; fatte: number; saltate: number
  per_tipo: { tipo: string; n: number; effetto: string }[]; saltate_per_tipo: { tipo: string; n: number }[]
  etichetta: string; in_coda?: boolean
}
const TIPI: Record<string, string> = { scheda: 'schede', coppia: 'coppie di schede', documento: 'date di documenti',
  fattoide: 'affermazioni', nessuno: 'osservazioni senza oggetto da cambiare' }
const DECISIONI = [
  { decisione: 'accettare', testo: 'Va bene', icona: Check },
  { decisione: 'rinviare', testo: 'Rinvia', icona: Clock },
  { decisione: 'rifiutare', testo: 'Escludi', icona: Ban },
  { decisione: 'adattare', testo: 'Adattare', icona: WandSparkles },
  { decisione: 'tenere entrambi', testo: 'Tenere entrambi', icona: Columns2 },
  { decisione: 'unire', testo: 'Unire', icona: GitMerge },
] as const

// ------------------------------------------------------------------ filtri
const filtri = reactive({ severity: props.severita ?? '', stato: 'da rivedere', q: '', segnalate: props.soloSegnalate ?? false })
const vista = ref<'righe' | 'regole'>('righe')
const base = computed<Record<string, string | number>>(() => ({
  ...(props.versione ? { version: props.versione } : { in_uso: 'true' }),
  ...(props.gruppo ? { gruppo: props.gruppo, in_uso: 'true' } : {}),
  ...(filtri.severity ? { severity: filtri.severity } : {}),
  ...(filtri.stato === 'da rivedere' ? { decision_status: 'automatica, non rivista', attiva: 'true' }
    : filtri.stato === 'rinviate' ? { decision_status: 'rivista', decision: 'rinviare' }
      : filtri.stato === 'riviste' ? { decision_status: 'rivista' }
        : filtri.stato === 'non più rilevate' ? { attiva: 'false' } : {}),
  ...(filtri.segnalate ? { segnalate: 'true' } : {}),
  ...(filtri.q ? { q: filtri.q } : {}),
}))
// con l'edizione aperta si guarda quella: il gruppo vale solo se scelto
const parametri = computed(() => {
  const p = { ...base.value }
  if (props.gruppo) delete p.version
  return p
})

// ------------------------------------------------------------------ dati
const anomalie = ref<Page<Anomaly> | null>(null)
const gruppi = ref<{ count: number; results: Gruppo[] } | null>(null)
const aperti = reactive<Record<string, Page<Anomaly> | null>>({})
const errore = ref('')
const attesa = usaAttesa()
const caricando = ref(false)
let richiesta = 0
async function carica(url?: string) {
  const mia = ++richiesta                               // vale solo l'ultima: i filtri cambiano mentre si aspetta
  errore.value = ''; caricando.value = true
  try {
    if (vista.value === 'regole' && !url) {
      const r = await get<{ count: number; results: Gruppo[] }>('anomalie/gruppi/', parametri.value)
      if (mia !== richiesta) return
      gruppi.value = r
      for (const k of Object.keys(aperti)) delete aperti[k]
    } else {
      const r: Page<Anomaly> = url ? await (await fetch(url, { credentials: 'same-origin' })).json()
        : await get<Page<Anomaly>>('anomalie/', parametri.value)
      if (mia !== richiesta) return
      anomalie.value = r
    }
  } catch (e) { if (mia === richiesta) errore.value = (e as Error).message } finally { if (mia === richiesta) caricando.value = false }
}
const chiave = (g: Gruppo) => `${g.rule}|${g.severity}`
async function apriGruppo(g: Gruppo, url?: string) {
  const k = chiave(g)
  if (aperti[k] && !url) { delete aperti[k]; return }
  try {
    aperti[k] = await attesa.durante(k, async () => url ? await (await fetch(url, { credentials: 'same-origin' })).json()
      : await get<Page<Anomaly>>('anomalie/', { ...parametri.value, rule: g.rule, severity: g.severity }))
  } catch (e) { errore.value = (e as Error).message }
}

// ------------------------------------------------------------------ scelta
const ids = reactive(new Set<number>())
const regoleScelte = reactive(new Set<string>())        // gruppi interi: «regola|gravità»
const tutte = ref(false)                                 // tutte quelle che rispondono ai filtri
let ultimo: number | null = null
function svuota() { ids.clear(); regoleScelte.clear(); tutte.value = false; anteprima.value = null; decisione.value = null; ultimo = null }
const totale = computed(() => (vista.value === 'regole' ? gruppi.value?.count : anomalie.value?.count) ?? 0)
const quante = computed(() => {
  if (tutte.value) return totale.value
  const daiGruppi = (gruppi.value?.results ?? []).filter(g => regoleScelte.has(chiave(g)))
  return ids.size + daiGruppi.reduce((s, g) => s + g.n, 0)
})
const pagina = computed(() => anomalie.value?.results ?? [])
const paginaScelta = computed(() => pagina.value.length > 0 && pagina.value.every(a => ids.has(a.id)))
function scegliRiga(a: Anomaly, si: boolean, ev: MouseEvent, elenco: Anomaly[]) {
  tutte.value = false
  const i = elenco.findIndex(x => x.id === a.id)
  if (ev.shiftKey && ultimo !== null) {                 // intervallo, come nelle caselle di posta
    const j = elenco.findIndex(x => x.id === ultimo)
    if (j >= 0) for (const x of elenco.slice(Math.min(i, j), Math.max(i, j) + 1)) si ? ids.add(x.id) : ids.delete(x.id)
  }
  si ? ids.add(a.id) : ids.delete(a.id)
  ultimo = a.id
  anteprima.value = null
}
function scegliPagina(si: boolean) {
  tutte.value = false
  for (const a of pagina.value) si ? ids.add(a.id) : ids.delete(a.id)
  anteprima.value = null
}
function scegliGruppo(g: Gruppo, si: boolean) {
  tutte.value = false
  si ? regoleScelte.add(chiave(g)) : regoleScelte.delete(chiave(g))
  anteprima.value = null
}
const tuttiGruppi = computed(() => !!gruppi.value?.results.length && gruppi.value.results.every(g => regoleScelte.has(chiave(g))))
function scegliTuttiGruppi(si: boolean) {
  for (const g of gruppi.value?.results ?? []) si ? regoleScelte.add(chiave(g)) : regoleScelte.delete(chiave(g))
  anteprima.value = null
}
/** che cosa si manda al server: le righe scelte e i gruppi interi o «tutte», con i filtri di adesso */
function corpo(): Record<string, unknown> {
  if (tutte.value) return { filtri: parametri.value }
  const out: Record<string, unknown> = { ids: [...ids] }
  if (regoleScelte.size) {
    // un gruppo è regola + gravità: si mandano le regole, e la gravità solo se è una sola
    const sc = [...regoleScelte].map(k => k.split('|'))
    const gravita = new Set(sc.map(([, s]) => s))
    out.filtri = { ...parametri.value, regole: [...new Set(sc.map(([r]) => r))],
      ...(gravita.size === 1 && !filtri.severity ? { severity: [...gravita][0] } : {}) }
  }
  return out
}

// ------------------------------------------------------------------ decisione su tutte le scelte
const anteprima = ref<Anteprima | null>(null)
const decisione = ref<string | null>(null)
const motivo = ref('')
const esito = ref('')
async function prova(d: string) {
  decisione.value = d; errore.value = ''
  try { anteprima.value = await attesa.durante(`prova-${d}`, () => post<Anteprima>('anomalie/selezione/', { ...corpo(), decision: d, prova: true })) }
  catch (e) { errore.value = (e as Error).message }
}
async function conferma() {
  if (!decisione.value) return
  errore.value = ''
  try {
    const r = await attesa.durante('conferma', () => post<Anteprima>('anomalie/selezione/', { ...corpo(), decision: decisione.value, reason: motivo.value }))
    const fatte = r.in_coda && r.fatte === undefined ? null : r.fatte
    esito.value = r.in_coda && fatte === null
      ? `${r.totale} anomalie in coda: si segue tra le attività in corso.`
      : `${fatte} anomalie ${props.puoDecidere ? 'decise' : 'segnalate'} «${r.etichetta ?? decisione.value}»`
        + (r.saltate ? `; ${r.saltate} saltate, perché questa scelta non vale per loro.` : '.')
    motivo.value = ''; decisione.value = null
    svuota()
    await carica()
    emit('cambiate')
  } catch (e) { errore.value = (e as Error).message }
}
function annulla() { anteprima.value = null; decisione.value = null }

function cambiata(nuova: Anomaly) {
  for (const p of [anomalie.value, ...Object.values(aperti)]) {
    const i = p?.results.findIndex(x => x.id === nuova.id) ?? -1
    if (p && i >= 0) p.results[i] = nuova
  }
  emit('cambiate')
}

// filtri o ambito cambiati: si ricarica e la scelta si svuota (riguardava un altro elenco)
watch([parametri, vista], () => { svuota(); esito.value = ''; void carica() }, { immediate: true })
const n = (x: number) => x.toLocaleString('it-IT')
defineExpose({ carica })
</script>

<template>
  <div class="elenco-anomalie">
    <form class="row filtri" @submit.prevent="carica()">
      <label>Gravità<select v-model="filtri.severity"><option value="">tutte</option><option>alta</option><option>media</option><option>bassa</option><option>info</option></select></label>
      <label>Stato<select v-model="filtri.stato"><option>da rivedere</option><option>rinviate</option><option>riviste</option><option>non più rilevate</option><option>tutte</option></select></label>
      <label class="spunta"><input v-model="filtri.segnalate" type="checkbox" /> solo le segnalate</label>
      <label class="largo">Cerca<input v-model.lazy="filtri.q" type="search" :aria-busy="caricando && !!filtri.q" placeholder="nel messaggio, nella regola, nel bersaglio" /></label>
      <div class="vista" role="group" aria-label="Come mostrare le anomalie">
        <button type="button" :aria-pressed="vista === 'righe'" @click="vista = 'righe'"><Rows3 :size="14" aria-hidden="true" /> Righe</button>
        <button type="button" :aria-pressed="vista === 'regole'" @click="vista = 'regole'"><ListChecks :size="14" aria-hidden="true" /> Per regola</button>
      </div>
    </form>
    <p v-if="esito" class="ok" role="status">{{ esito }}</p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>

    <p v-if="caricando && !(vista === 'righe' ? anomalie : gruppi)"><Rotella testo="Carico le anomalie…" /></p>
    <div class="attende" :aria-busy="caricando && !!(vista === 'righe' ? anomalie : gruppi)">
    <!-- righe -->
    <template v-if="vista === 'righe' && anomalie">
      <div class="intestazione">
        <label v-if="puoDecidere || puoSegnalare" class="spunta"><input type="checkbox" :checked="paginaScelta" :disabled="!pagina.length"
          aria-label="Scegli tutte le anomalie di questa pagina" @change="scegliPagina(($event.target as HTMLInputElement).checked)" /></label>
        <span class="muted">{{ n(anomalie.count) }} anomalie<template v-if="anomalie.count > pagina.length"> · {{ pagina.length }} in questa pagina</template></span>
      </div>
      <p v-if="paginaScelta && anomalie.count > pagina.length && !tutte" class="tutte">
        Scelte le {{ pagina.length }} anomalie di questa pagina.
        <button type="button" class="collegamento" @click="tutte = true; anteprima = null">Scegli tutte le {{ n(anomalie.count) }} che rispondono ai filtri</button>
      </p>
      <p v-if="tutte" class="tutte">Scelte tutte le {{ n(anomalie.count) }} anomalie che rispondono ai filtri.
        <button type="button" class="collegamento" @click="svuota()">Annulla la scelta</button></p>
      <p v-if="!pagina.length" class="muted">Nessuna anomalia con questi filtri.</p>
      <ul class="anomalie">
        <AnomaliaRevisione v-for="a in pagina" :key="a.id" :anomalia="a" :puo-decidere="puoDecidere" :puo-segnalare="puoSegnalare"
                           :blocco-segnala="bloccoSegnala" :scelta="puoDecidere || puoSegnalare ? tutte || ids.has(a.id) : undefined"
                           :scelta-dal-gruppo="tutte" @scegli="(si, ev) => scegliRiga(a, si, ev, pagina)" @cambiata="cambiata" />
      </ul>
      <p v-if="anomalie.previous || anomalie.next" class="row pagine">
        <IconaAzione :icona="ChevronLeft" etichetta="Anomalie precedenti" lato="sinistra" :disabilitato="!anomalie.previous" @click="carica(anomalie.previous!)" />
        <IconaAzione :icona="ChevronRight" etichetta="Anomalie successive" :disabilitato="!anomalie.next" @click="carica(anomalie.next!)" />
      </p>
    </template>

    <!-- per regola -->
    <template v-if="vista === 'regole' && gruppi">
      <p class="muted">{{ n(gruppi.count) }} anomalie in {{ gruppi.results.length }} gruppi per regola e gravità</p>
      <p v-if="!gruppi.results.length" class="muted">Nessuna anomalia con questi filtri.</p>
      <div v-else class="tabella"><table class="gruppi">
        <thead><tr>
          <th v-if="puoDecidere || puoSegnalare"><input type="checkbox" :checked="tuttiGruppi" aria-label="Scegli tutti i gruppi"
            @change="scegliTuttiGruppi(($event.target as HTMLInputElement).checked)" /></th>
          <th>Gravità</th><th>Regola ed esempio</th><th class="num">Anomalie</th><th class="num">Edizioni</th><th><span class="sr-only">Apri</span></th>
        </tr></thead>
        <tbody>
          <template v-for="g in gruppi.results" :key="chiave(g)">
            <tr :class="{ scelto: regoleScelte.has(chiave(g)) }">
              <td v-if="puoDecidere || puoSegnalare"><input type="checkbox" :checked="regoleScelte.has(chiave(g))"
                :aria-label="`Scegli tutto il gruppo ${g.rule}, gravità ${g.severity}`" @change="scegliGruppo(g, ($event.target as HTMLInputElement).checked)" /></td>
              <td><span class="tag" :class="g.severity">{{ g.severity }}</span></td>
              <td><code>{{ g.rule }}</code><div class="muted esempio">es. {{ g.esempio }}</div></td>
              <td class="num"><strong>{{ n(g.n) }}</strong><span v-if="g.da_rivedere !== g.n" class="muted"> ({{ n(g.da_rivedere) }} da rivedere)</span></td>
              <td class="num">{{ g.edizioni || 'intera base' }}</td>
              <td><IconaAzione :icona="aperti[chiave(g)] ? ChevronDown : Apri" :premuto="!!aperti[chiave(g)]" :occupato="attesa.di(chiave(g))" lato="destra"
                :etichetta="aperti[chiave(g)] ? `Chiudi il gruppo ${g.rule}` : `Rivedi le anomalie del gruppo ${g.rule}`" @click="apriGruppo(g)" /></td>
            </tr>
            <tr v-if="aperti[chiave(g)]" class="dentro">
              <td :colspan="puoDecidere || puoSegnalare ? 6 : 5">
                <ul class="anomalie">
                  <AnomaliaRevisione v-for="a in aperti[chiave(g)]!.results" :key="a.id" :anomalia="a" :puo-decidere="puoDecidere"
                    :puo-segnalare="puoSegnalare" :blocco-segnala="bloccoSegnala"
                    :scelta="puoDecidere || puoSegnalare ? ids.has(a.id) : undefined" :scelta-dal-gruppo="regoleScelte.has(chiave(g))"
                    @scegli="(si, ev) => scegliRiga(a, si, ev, aperti[chiave(g)]!.results)" @cambiata="cambiata" />
                </ul>
                <p v-if="aperti[chiave(g)]!.next || aperti[chiave(g)]!.previous" class="row pagine">
                  <IconaAzione :icona="ChevronLeft" etichetta="Precedenti nel gruppo" lato="sinistra" :disabilitato="!aperti[chiave(g)]!.previous" @click="apriGruppo(g, aperti[chiave(g)]!.previous!)" />
                  <IconaAzione :icona="ChevronRight" etichetta="Successive nel gruppo" :disabilitato="!aperti[chiave(g)]!.next" @click="apriGruppo(g, aperti[chiave(g)]!.next!)" />
                </p>
              </td>
            </tr>
          </template>
        </tbody>
      </table></div>
    </template>
    </div>

    <!-- barra della scelta: le decisioni su tutte le scelte, con l'anteprima -->
    <div v-if="quante > 0 && (puoDecidere || puoSegnalare)" class="barra" role="region" aria-label="Anomalie scelte">
      <div class="row">
        <strong>{{ n(quante) }} scelte</strong>
        <span class="muted">{{ puoDecidere ? 'Decidi per tutte:' : 'Segnala per tutte:' }}</span>
        <IconaAzione v-for="d in DECISIONI" :key="d.decisione" :icona="d.icona" :testo="d.testo" :premuto="decisione === d.decisione"
                     :etichetta="`${d.testo}: prima vedi che cosa cambierà`" :disabilitato="attesa.qualcuna.value" :occupato="attesa.di(`prova-${d.decisione}`)" @click="prova(d.decisione)" />
        <IconaAzione :icona="X" etichetta="Togli la scelta" variante="tenue" lato="sinistra" @click="svuota()" />
      </div>
      <form v-if="anteprima && decisione" class="anteprima" @submit.prevent="conferma">
        <p><strong>{{ DECISIONI.find(x => x.decisione === decisione)?.testo }}</strong> su {{ n(anteprima.totale) }} anomalie<template v-if="anteprima.stima"> (stima da un campione)</template>:</p>
        <ul>
          <li v-for="t in anteprima.per_tipo" :key="t.tipo"><strong>{{ n(t.n) }}</strong> {{ TIPI[t.tipo] ?? t.tipo }}: {{ t.effetto }}</li>
          <li v-if="anteprima.saltate" class="muted">{{ n(anteprima.saltate) }} saltate, perché questa scelta non vale per loro:
            {{ anteprima.saltate_per_tipo.map(t => `${n(t.n)} ${TIPI[t.tipo] ?? t.tipo}`).join(', ') }}</li>
        </ul>
        <template v-if="anteprima.per_tipo.length">
          <p v-if="!puoDecidere" class="muted">Decide un amministratore, partendo dalle segnalazioni.</p>
          <label class="largo">Motivazione (obbligatoria)<input v-model="motivo" required /></label>
          <IconaAzione :icona="Check" tipo="submit" variante="primaria" :testo="puoDecidere ? 'Conferma' : 'Invia le segnalazioni'"
                       :disabilitato="attesa.qualcuna.value || !motivo.trim()" :occupato="attesa.di('conferma')" :etichetta="puoDecidere ? 'Conferma la decisione su tutte' : 'Invia le segnalazioni agli amministratori'" />
        </template>
        <p v-else class="muted">Nessuna delle anomalie scelte ammette questa scelta.</p>
        <IconaAzione :icona="X" etichetta="Annulla" @click="annulla" />
      </form>
    </div>
    <p v-if="esito.includes('in coda')" class="muted"><RouterLink to="/amministrazione?scheda=attivita">Vai alle attività in corso</RouterLink></p>
  </div>
</template>

<style scoped>
.filtri { align-items: end; }
.largo { flex: 1; min-width: 12rem; }
.spunta { flex-direction: row; align-items: center; gap: .3rem; }
.vista { display: inline-flex; border: 1px solid var(--line); border-radius: var(--radius); overflow: hidden; }
.vista button { display: inline-flex; align-items: center; gap: .3rem; border: 0; background: var(--surface); color: var(--ink); padding: .3rem .6rem; cursor: pointer; }
.vista button[aria-pressed="true"] { background: var(--accent); color: var(--accent-ink); }
.intestazione { display: flex; gap: .6rem; align-items: center; padding: .3rem .25rem; border-bottom: 1px solid var(--line); }
.tutte { background: var(--highlight); padding: .35rem .6rem; border-radius: var(--radius); margin: .3rem 0; font-size: .9rem; }
.collegamento { background: none; border: 0; padding: 0; color: var(--accent); text-decoration: underline; cursor: pointer; font: inherit; }
.anomalie { padding: 0; margin: 0; }
.pagine { justify-content: center; margin-top: .5rem; }
.tabella { overflow-x: auto; }
.gruppi { width: 100%; }
.gruppi tr.scelto td { background: var(--highlight); }
.gruppi tr.dentro > td { padding: 0 0 .5rem 1.5rem; background: var(--surface); }
.esempio { font-size: .82rem; max-width: 34rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.barra { position: sticky; bottom: 0; z-index: 5; margin-top: .6rem; padding: .6rem .8rem; background: var(--surface);
  border: 1px solid var(--accent); border-radius: var(--radius); box-shadow: 0 -4px 14px rgb(0 0 0 / .08); }
.barra .row { align-items: center; }
.anteprima { display: flex; flex-wrap: wrap; gap: .5rem; align-items: end; margin-top: .5rem; border-top: 1px solid var(--line); padding-top: .5rem; }
.anteprima > p, .anteprima > ul { flex-basis: 100%; margin: 0; }
.anteprima ul { padding-left: 1.2rem; font-size: .9rem; }
.ok { color: var(--ok); background: var(--ok-bg); padding: .4rem .6rem; border-radius: var(--radius); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
