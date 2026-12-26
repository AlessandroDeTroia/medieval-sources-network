<!-- Le mie decisioni su una scheda (REQ-MOD-08, REQ-MOD-10): unire a un'altra scheda, separare un'unione della base
     comune, escludere dalle reti o rimettervi. Valgono solo nella vista di chi le prende; la base comune non cambia,
     se non quando un amministratore accetta una proposta. Prima di unire il server segnala i problemi (stessa frase,
     tempi lontani, identificativi esterni diversi) e si conferma.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  ErroreApi, MIE_DECISIONI, STATIC, TIPI_DECISIONE, elimina, get, post, proponibile,
  type Avviso, type Decisione, type Entity, type Page, type TipoDecisione,
} from '../api'
import { usaAttesa } from '../attesa'
import { caricaSessione, sessione } from '../sessione'
import { TIPO_ENTITA } from '../etichette'
import Rotella from './Rotella.vue'

const props = defineProps<{ entity: Entity }>()
const emit = defineEmits<{ cambiate: [] }>()
const decisioni = ref<Decisione[]>([])
const errore = ref('')
const stato = ref('')
const attesa = usaAttesa()

const identita = computed(() => decisioni.value.find(d => d.tipo === 'unisci' || d.tipo === 'separa') ?? null)
const reti = computed(() => decisioni.value.find(d => d.tipo === 'escludi' || d.tipo === 'includi') ?? null)
/** Esclusa dalle mie reti: decisione personale, altrimenti la base comune. */
const esclusa = computed(() => reti.value ? reti.value.tipo === 'escludi' : !!props.entity.attrs.escluso_dalle_reti)

async function carica() {
  errore.value = ''
  if (STATIC || !(await caricaSessione()).autenticato) { decisioni.value = []; return }
  try { decisioni.value = await attesa.durante('elenco', () => get<Decisione[]>('decisioni/', { entita: props.entity.id })) } catch (e) { errore.value = (e as Error).message }
}
onMounted(carica)
watch(() => props.entity.id, () => { annullaUnione(); void carica() })

// ------------------------------------------------------------------ prendere una decisione
const nota = ref('')
const avvisi = ref<Avviso[]>([])
let inAttesa: { tipo: TipoDecisione; bersaglio: number | null } | null = null

async function decidi(tipo: TipoDecisione, bersaglio: number | null = null, conferma = false) {
  errore.value = ''
  stato.value = ''
  try {
    await attesa.durante(conferma ? 'conferma' : tipo === 'unisci' ? `unisci-${bersaglio}` : tipo, () =>
      post<Decisione>('decisioni/', { entita: props.entity.id, tipo, bersaglio, nota: nota.value, conferma }))
    avvisi.value = []
    inAttesa = null
    annullaUnione()
    nota.value = ''
    stato.value = 'Decisione salvata: vale solo nella tua vista.'
    await carica()
    emit('cambiate')
  } catch (e) {
    if (e instanceof ErroreApi && e.status === 409) {
      avvisi.value = (e.dati.avvisi ?? []) as Avviso[]
      inAttesa = { tipo, bersaglio }
    } else errore.value = (e as Error).message
  }
}
function confermaComunque() { if (inAttesa) void decidi(inAttesa.tipo, inAttesa.bersaglio, true) }
function lasciaPerdere() { avvisi.value = []; inAttesa = null }

async function annulla(d: Decisione) {
  errore.value = ''
  try { await attesa.durante(`annulla-${d.id}`, () => elimina(`decisioni/${d.id}/`)); stato.value = 'Decisione annullata.'; await carica(); emit('cambiate') }
  catch (e) { errore.value = (e as Error).message }
}
async function proponi(d: Decisione) {
  errore.value = ''
  try { await attesa.durante(`proponi-${d.id}`, () => post(`decisioni/${d.id}/proponi/`, { nota: d.nota })); stato.value = 'Proposta inviata: la decide un amministratore.'; await carica() }
  catch (e) { errore.value = (e as Error).message }
}

// ------------------------------------------------------------------ unire: cercare la scheda giusta
const unendo = ref(false)
const cerca = ref('')
const trovate = ref<Entity[]>([])
/** da quando si scrive a quando arriva la risposta: intanto «nessuna scheda» non si può dire */
const cercando = ref(false)
let cercaId = 0
let cercaTimer: ReturnType<typeof setTimeout> | undefined
watch(cerca, t => {
  clearTimeout(cercaTimer)
  const mia = ++cercaId
  cercando.value = t.trim().length >= 2
  if (!cercando.value) { trovate.value = []; return }
  cercaTimer = setTimeout(async () => {
    try {
      const r = await get<Page<Entity>>('entita/', { kind: props.entity.kind, q: t.trim() })
      if (mia === cercaId) trovate.value = r.results.filter(e => e.id !== props.entity.id).slice(0, 8)
    } catch { if (mia === cercaId) trovate.value = [] } finally { if (mia === cercaId) cercando.value = false }
  }, 200)
})
function annullaUnione() { unendo.value = false; cerca.value = ''; trovate.value = [] }
</script>

<template>
  <section v-if="!STATIC" class="card decisioni" aria-labelledby="mie-decisioni">
    <h2 id="mie-decisioni">Le mie decisioni</h2>
    <p v-if="!sessione.autenticato" class="muted">
      <RouterLink :to="`/accedi?dopo=/schede/${entity.id}`">Accedi</RouterLink> per unire, separare o escludere questa
      scheda nella tua vista, senza cambiare la base comune.</p>
    <template v-else>
      <p class="muted small">Valgono solo per te, nelle schede e in Esplora con «le mie decisioni». La base comune non cambia:
        se pensi che una decisione valga per tutti, proponila a un amministratore.
        <RouterLink :to="MIE_DECISIONI">Vedi tutte le mie decisioni</RouterLink></p>
      <p v-if="attesa.di('elenco') && !decisioni.length"><Rotella testo="Carico le tue decisioni…" /></p>
      <ul v-if="decisioni.length" class="elenco">
        <li v-for="d in decisioni" :key="d.id">
          <strong>{{ TIPI_DECISIONE[d.tipo] }}</strong>{{ d.bersaglio_scheda ? ' ' : '' }}<RouterLink v-if="d.bersaglio_scheda" :to="`/schede/${d.bersaglio_scheda.id}`">{{ d.bersaglio_scheda.label }}</RouterLink>
          <span v-if="d.nota" class="muted"> · {{ d.nota }}</span>
          <span v-for="a in d.avvisi" :key="a.codice" class="tag avviso-tag" :title="a.messaggio">{{ a.messaggio }}</span>
          <span class="azioni">
            <button type="button" class="secondary" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di(`annulla-${d.id}`)" @click="annulla(d)">Annulla</button>
            <button v-if="proponibile(d)" type="button" class="secondary" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di(`proponi-${d.id}`)" @click="proponi(d)">Proponi per la base comune</button>
            <span v-else class="tag">proposta {{ d.proposta?.stato }}</span>
            <span v-if="d.proposta?.stato === 'rifiutata'" class="muted small"> (rifiutata: {{ d.proposta.motivazione }})</span>
          </span>
        </li>
      </ul>

      <div class="comandi">
        <template v-if="!identita">
          <button v-if="!unendo" type="button" class="secondary" @click="unendo = true">Unisci a un'altra scheda…</button>
          <button v-if="entity.merged_into" type="button" class="secondary" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di('separa')" @click="decidi('separa')">Separa per me dall'unione</button>
        </template>
        <button v-if="esclusa" type="button" class="secondary" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di('includi')" @click="decidi('includi')">Rimetti nelle mie reti</button>
        <button v-else type="button" class="secondary" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di('escludi')" @click="decidi('escludi')">Escludi dalle mie reti</button>
      </div>
      <label class="nota">Nota (facoltativa)<input v-model="nota" type="text" maxlength="500" placeholder="perché: fonte, regesto, ragionamento" /></label>

      <div v-if="unendo" class="unione">
        <label>Scheda a cui ricondurre «{{ entity.label }}» ({{ TIPO_ENTITA[entity.kind] ?? entity.kind }})
          <input v-model="cerca" type="search" placeholder="almeno due lettere" aria-label="Cerca la scheda a cui unire" :aria-busy="cercando" autocomplete="off" />
        </label>
        <ul v-if="trovate.length" class="trovate" aria-label="Schede trovate">
          <li v-for="e in trovate" :key="e.id">
            <button type="button" class="link" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di(`unisci-${e.id}`)" @click="decidi('unisci', e.id)">{{ e.label }} <small class="muted">scheda {{ e.id }} · {{ e.mention_count }} menzioni</small></button>
          </li>
        </ul>
        <p v-else-if="cerca.trim().length >= 2 && !cercando" class="muted small">Nessuna scheda con questo nome.</p>
        <button type="button" class="secondary" @click="annullaUnione">Lascia perdere</button>
      </div>

      <div v-if="avvisi.length" class="avviso conferma" role="alertdialog" aria-labelledby="titolo-avvisi">
        <p id="titolo-avvisi"><strong>Prima di unire, controlla:</strong></p>
        <ul><li v-for="a in avvisi" :key="a.codice">{{ a.messaggio }}</li></ul>
        <button type="button" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di('conferma')" @click="confermaComunque">Unisci comunque</button>
        <button type="button" class="secondary" @click="lasciaPerdere">Lascia perdere</button>
      </div>
      <p v-if="stato" class="ok small" role="status">{{ stato }}</p>
    </template>
    <p v-if="errore" class="error">{{ errore }}</p>
  </section>
</template>

<style scoped>
.decisioni .elenco { list-style: none; padding: 0; margin: 0 0 .6rem; }
.decisioni .elenco li { padding: .35rem 0; border-bottom: 1px solid var(--line); }
.azioni { display: inline-flex; flex-wrap: wrap; gap: .3rem; margin-left: .5rem; vertical-align: middle; }
.azioni button, .comandi button { font-size: .82rem; padding: .2rem .55rem; }
.comandi { display: flex; flex-wrap: wrap; gap: .4rem; margin: .3rem 0 .5rem; }
.nota { display: block; font-size: .85rem; margin-bottom: .4rem; }
.nota input { width: 100%; }
.unione { margin: .5rem 0; }
.trovate { list-style: none; padding: 0; margin: .3rem 0; border: 1px solid var(--line); border-radius: 4px; }
.trovate li + li { border-top: 1px solid var(--line); }
.trovate .link { display: block; width: 100%; text-align: left; background: transparent; border: 0; color: var(--ink); padding: .3rem .5rem; cursor: pointer; }
.trovate .link:hover, .trovate .link:focus-visible { background: var(--highlight); }
.conferma { margin-top: .5rem; }
.conferma ul { margin: .2rem 0 .5rem; }
.avviso-tag { background: var(--warn-bg); color: var(--warn); margin-left: .3rem; }
.ok { color: var(--ok); }
</style>
