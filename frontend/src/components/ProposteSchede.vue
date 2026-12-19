<!-- Decisioni personali e proposte per la base comune (REQ-MOD-08, REQ-MOD-10). Ognuno vede le sue decisioni e le sue
     proposte; un amministratore vede le proposte in attesa e le accetta o le rifiuta con una motivazione. Solo
     l'accettazione cambia la base comune. Chi decide filtra per stato, tipo e scheda (come scheda proposta, come
     bersaglio o tutte e due: così vede insieme tutto ciò che riguarda una scheda) e decide una proposta alla volta o
     più insieme, scegliendole, sempre con una conferma.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { Filter, X } from 'lucide-vue-next'
import { aggiornaDaDecidere } from '../proposte'
import { computed, onMounted, reactive, ref } from 'vue'
import { TIPI_DECISIONE, get, post, type Decisione, type Proposta, type TipoDecisione } from '../api'
import { sessione } from '../sessione'

const decisioni = ref<Decisione[]>([])
const proposte = ref<Proposta[]>([])
const motivazioni = reactive<Record<number, string>>({})
const errore = ref('')

async function carica() {
  errore.value = ''
  try {
    ;[decisioni.value, proposte.value] = await Promise.all([get<Decisione[]>('decisioni/'), get<Proposta[]>('proposte/')])
  } catch (e) { errore.value = (e as Error).message }
}
onMounted(carica)

async function esito(p: Proposta, e: 'accettata' | 'rifiutata') {
  errore.value = ''
  try { await post(`proposte/${p.id}/esito/`, { esito: e, motivazione: motivazioni[p.id] ?? '' }); void aggiornaDaDecidere(); await carica() }
  catch (err) { errore.value = (err as Error).message }
}
const data = (s: string | null) => s ? new Date(s).toLocaleDateString('it-IT') : ''

// ------------------------------------------------------------------ filtri
type Ruolo = 'entrambe' | 'proposta' | 'bersaglio'
const RUOLI: Record<Ruolo, string> = { entrambe: 'come proposta o come bersaglio', proposta: 'solo come scheda proposta', bersaglio: 'solo come bersaglio' }
const filtro = reactive({ stato: '', tipo: '' as '' | TipoDecisione, testo: '', ruolo: 'entrambe' as Ruolo })
/** Le schede delle proposte caricate, per sceglierne una: «nome (#id)», perché i nomi si ripetono. */
const schede = computed(() => {
  const m = new Map<number, string>()
  for (const p of proposte.value) {
    m.set(p.entita, p.entita_scheda.label)
    if (p.bersaglio_scheda) m.set(p.bersaglio_scheda.id, p.bersaglio_scheda.label)
  }
  return [...m].map(([id, label]) => ({ id, voce: `${label} (#${id})` })).sort((a, b) => a.voce.localeCompare(b.voce, 'it'))
})
/** La scheda scelta: dalla voce dell'elenco, o dal nome se è uno solo. */
const scheda = computed<number | null>(() => {
  const t = filtro.testo.trim()
  if (!t) return null
  const id = t.match(/\(#(\d+)\)\s*$/)
  if (id) return Number(id[1])
  const stessi = schede.value.filter(x => x.voce.toLowerCase().startsWith(`${t.toLowerCase()} (#`))
  return stessi.length === 1 ? stessi[0].id : null
})
const visibili = computed(() => proposte.value.filter(p =>
  (!filtro.stato || p.stato === filtro.stato) && (!filtro.tipo || p.tipo === filtro.tipo)
  && (scheda.value === null || (filtro.ruolo !== 'bersaglio' && p.entita === scheda.value)
      || (filtro.ruolo !== 'proposta' && p.bersaglio === scheda.value))))
function soloScheda(id: number, label: string) {
  filtro.testo = `${label} (#${id})`; filtro.ruolo = 'entrambe'
}
const filtrate = computed(() => !!(filtro.stato || filtro.tipo || filtro.testo.trim()))
function azzera() { Object.assign(filtro, { stato: '', tipo: '', testo: '', ruolo: 'entrambe' }) }

// ------------------------------------------------------------------ più proposte insieme
const scelte = ref<Set<number>>(new Set())
const daDecidere = computed(() => visibili.value.filter(p => p.stato === 'in attesa'))
const selezionate = computed(() => daDecidere.value.filter(p => scelte.value.has(p.id)))
const tutteScelte = computed(() => daDecidere.value.length > 0 && selezionate.value.length === daDecidere.value.length)
function scegli(p: Proposta, si: boolean) {
  const s = new Set(scelte.value); if (si) s.add(p.id); else s.delete(p.id); scelte.value = s; conferma.value = null
}
function scegliTutte(si: boolean) {
  scelte.value = si ? new Set(daDecidere.value.map(p => p.id)) : new Set(); conferma.value = null
}
const motivazioneInsieme = ref('')
const conferma = ref<'accettata' | 'rifiutata' | null>(null)
const lavoro = ref(false)
const resoconto = ref<{ decise: number; errori: { id: number; errore: string; nome: string }[] } | null>(null)
const etichetta = (p: Proposta) => `${p.entita_scheda.label} ${TIPI_DECISIONE[p.tipo]}${p.bersaglio_scheda ? ` ${p.bersaglio_scheda.label}` : ''}`
async function decidiInsieme() {
  if (!conferma.value || !selezionate.value.length) return
  lavoro.value = true; errore.value = ''; resoconto.value = null
  const per = new Map(selezionate.value.map(p => [p.id, p]))
  try {
    const r = await post<{ decise: Proposta[]; errori: { id: number; errore: string }[] }>('proposte/esiti/', {
      ids: [...per.keys()], esito: conferma.value, motivazione: motivazioneInsieme.value })
    resoconto.value = { decise: r.decise.length,
      errori: r.errori.map(x => ({ ...x, nome: per.has(x.id) ? etichetta(per.get(x.id)!) : `proposta ${x.id}` })) }
    scelte.value = new Set(r.errori.map(x => x.id).filter(id => per.has(id)))   // restano scelte quelle non decise
    conferma.value = null; motivazioneInsieme.value = ''
    void aggiornaDaDecidere(); await carica()
  } catch (err) { errore.value = (err as Error).message } finally { lavoro.value = false }
}
</script>

<template>
  <section class="card" aria-labelledby="titolo-decisioni">
    <h2 id="titolo-decisioni">Le mie decisioni sulle schede</h2>
    <p class="muted small">Valgono solo nella tua vista: nelle schede e in Esplora con «le mie decisioni». Si cambiano dalla scheda.</p>
    <table v-if="decisioni.length">
      <thead><tr><th>Scheda</th><th>Decisione</th><th>Nota</th><th>Proposta</th></tr></thead>
      <tbody>
        <tr v-for="d in decisioni" :key="d.id">
          <td><RouterLink :to="`/schede/${d.entita}`">{{ d.entita_scheda.label }}</RouterLink></td>
          <td>{{ TIPI_DECISIONE[d.tipo] }} <RouterLink v-if="d.bersaglio_scheda" :to="`/schede/${d.bersaglio_scheda.id}`">{{ d.bersaglio_scheda.label }}</RouterLink></td>
          <td>{{ d.nota }}</td>
          <td>{{ d.proposta?.stato ?? '—' }}</td>
        </tr>
      </tbody>
    </table>
    <p v-else class="muted">Nessuna decisione personale.</p>
  </section>

  <section class="card" aria-labelledby="titolo-proposte">
    <h2 id="titolo-proposte">{{ sessione.amministratore ? 'Proposte per la base comune' : 'Le mie proposte per la base comune' }}</h2>
    <p v-if="sessione.amministratore" class="muted small">Accettare una proposta cambia la base comune per tutti e la scheda ne
      conserva la storia; per rifiutare serve una motivazione, che chi ha proposto legge.</p>
    <form v-if="proposte.length" class="filtri-proposte" role="search" aria-label="Filtra le proposte" @submit.prevent>
      <label>Stato <select v-model="filtro.stato">
        <option value="">tutti</option><option value="in attesa">in attesa</option>
        <option value="accettata">accettate</option><option value="rifiutata">rifiutate</option></select></label>
      <label>Tipo <select v-model="filtro.tipo">
        <option value="">tutti</option><option v-for="(t, k) in TIPI_DECISIONE" :key="k" :value="k">{{ t }}</option></select></label>
      <label class="scheda">Scheda <input v-model="filtro.testo" type="search" list="schede-proposte" placeholder="nome della scheda"
        autocomplete="off" /></label>
      <datalist id="schede-proposte"><option v-for="x in schede" :key="x.id" :value="x.voce" /></datalist>
      <label>che compare <select v-model="filtro.ruolo" :disabled="!filtro.testo.trim()">
        <option v-for="(t, k) in RUOLI" :key="k" :value="k">{{ t }}</option></select></label>
      <button v-if="filtrate" type="button" class="secondary" @click="azzera"><X :size="14" aria-hidden="true" /> Togli i filtri</button>
      <span class="muted small" role="status">{{ filtro.testo.trim() && scheda === null ? 'scegli una scheda dall\'elenco · ' : '' }}{{ visibili.length }} di {{ proposte.length }}</span>
    </form>

    <div v-if="sessione.amministratore && daDecidere.length" class="insieme" :class="{ attiva: selezionate.length }">
      <label class="tutte"><input type="checkbox" :checked="tutteScelte" :indeterminate="!!selezionate.length && !tutteScelte"
        @change="scegliTutte(($event.target as HTMLInputElement).checked)" />
        {{ selezionate.length ? `${selezionate.length} scelte` : `Scegli tutte le ${daDecidere.length} in attesa qui sotto` }}</label>
      <template v-if="selezionate.length">
        <input v-model="motivazioneInsieme" type="text" placeholder="motivazione (per rifiutare è obbligatoria)"
               aria-label="Motivazione per le proposte scelte" />
        <template v-if="!conferma">
          <button type="button" @click="conferma = 'accettata'">Accetta le {{ selezionate.length }}</button>
          <button type="button" class="secondary" :disabled="!motivazioneInsieme.trim()"
                  :title="motivazioneInsieme.trim() ? '' : 'Per rifiutare serve una motivazione'" @click="conferma = 'rifiutata'">Rifiuta le {{ selezionate.length }}</button>
        </template>
        <span v-else class="conferma" role="alert">
          {{ conferma === 'accettata' ? `Accetti ${selezionate.length} ${selezionate.length === 1 ? 'proposta' : 'proposte'}? Cambiano la base comune per tutti.`
            : `Rifiuti ${selezionate.length} ${selezionate.length === 1 ? 'proposta' : 'proposte'}?` }}
          <button type="button" :disabled="lavoro" @click="decidiInsieme">{{ lavoro ? 'Decido…' : 'Conferma' }}</button>
          <button type="button" class="secondary" @click="conferma = null">Annulla</button>
        </span>
      </template>
    </div>
    <div v-if="resoconto" class="resoconto" role="status">
      <p>{{ resoconto.decise === 1 ? 'Decisa 1 proposta' : `Decise ${resoconto.decise} proposte` }}<template v-if="resoconto.errori.length">;
        {{ resoconto.errori.length === 1 ? '1 non decisa' : `${resoconto.errori.length} non decise` }} (restano scelte):</template></p>
      <ul v-if="resoconto.errori.length"><li v-for="x in resoconto.errori" :key="x.id">{{ x.nome }}: {{ x.errore }}</li></ul>
    </div>

    <table v-if="visibili.length">
      <thead><tr><th v-if="sessione.amministratore"><span class="sr-only">Scegli</span></th><th>Data</th><th v-if="sessione.amministratore">Da</th>
        <th>Scheda</th><th>Proposta</th><th>Problemi segnalati</th><th>Esito</th></tr></thead>
      <tbody>
        <tr v-for="p in visibili" :key="p.id" :class="{ scelta: scelte.has(p.id) && p.stato === 'in attesa' }">
          <td v-if="sessione.amministratore"><input v-if="p.stato === 'in attesa'" type="checkbox" :checked="scelte.has(p.id)"
            :aria-label="`Scegli la proposta ${p.id}`" @change="scegli(p, ($event.target as HTMLInputElement).checked)" /></td>
          <td>{{ data(p.creata_il) }}</td>
          <td v-if="sessione.amministratore">{{ p.autore_nome }}</td>
          <td><RouterLink :to="`/schede/${p.entita}`">{{ p.entita_scheda.label }}</RouterLink>
            <button type="button" class="filtra" :aria-label="`Tutte le proposte di ${p.entita_scheda.label}`"
                    :title="`Tutte le proposte di ${p.entita_scheda.label}`" @click="soloScheda(p.entita, p.entita_scheda.label)"><Filter :size="12" aria-hidden="true" /></button></td>
          <td>{{ TIPI_DECISIONE[p.tipo] }} <RouterLink v-if="p.bersaglio_scheda" :to="`/schede/${p.bersaglio_scheda.id}`">{{ p.bersaglio_scheda.label }}</RouterLink>
            <button v-if="p.bersaglio_scheda" type="button" class="filtra" :aria-label="`Tutte le proposte di ${p.bersaglio_scheda.label}`"
                    :title="`Tutte le proposte di ${p.bersaglio_scheda.label}`" @click="soloScheda(p.bersaglio_scheda.id, p.bersaglio_scheda.label)"><Filter :size="12" aria-hidden="true" /></button>
            <div v-if="p.nota" class="muted small">{{ p.nota }}</div></td>
          <td><ul v-if="p.avvisi.length" class="avvisi"><li v-for="a in p.avvisi" :key="a.codice">{{ a.messaggio }}</li></ul><span v-else class="muted">nessuno</span></td>
          <td>
            <template v-if="p.stato === 'in attesa' && sessione.amministratore">
              <input v-model="motivazioni[p.id]" type="text" placeholder="motivazione" :aria-label="`Motivazione per la proposta ${p.id}`" />
              <button type="button" @click="esito(p, 'accettata')">Accetta</button>
              <button type="button" class="secondary" @click="esito(p, 'rifiutata')">Rifiuta</button>
            </template>
            <template v-else>{{ p.stato }}<span v-if="p.decisa_da_nome" class="muted small"> · {{ p.decisa_da_nome }}, {{ data(p.decisa_il) }}</span>
              <div v-if="p.motivazione" class="muted small">{{ p.motivazione }}</div></template>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="proposte.length" class="muted">Nessuna proposta con questi filtri.</p>
    <p v-else class="muted">Nessuna proposta.</p>
    <p v-if="errore" class="error">{{ errore }}</p>
  </section>
</template>

<style scoped>
.avvisi { margin: 0; padding-left: 1rem; font-size: .85rem; }
td input { width: 10rem; margin-bottom: .25rem; }
td button { font-size: .8rem; padding: .15rem .5rem; margin-right: .2rem; }
.filtri-proposte { display: flex; flex-wrap: wrap; gap: .5rem .8rem; align-items: flex-end; margin: .6rem 0; }
.filtri-proposte label { display: flex; flex-direction: column; font-size: .85rem; gap: .15rem; }
.filtri-proposte .scheda input { min-width: 16rem; }
.filtri-proposte [role=status] { margin-left: auto; }
.insieme { display: flex; flex-wrap: wrap; gap: .4rem .6rem; align-items: center; padding: .4rem .6rem; margin: .4rem 0;
  border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); position: sticky; top: 4.5rem; z-index: 2; }
.insieme.attiva { border-color: var(--accent); background: var(--highlight); }
.insieme .tutte { display: inline-flex; flex-direction: row; align-items: center; gap: .35rem; font-weight: 600; }
.insieme input[type=text] { flex: 1 1 16rem; }
.conferma { display: inline-flex; flex-wrap: wrap; align-items: center; gap: .4rem; font-weight: 600; }
.resoconto { margin: .4rem 0; font-size: .9rem; }
.resoconto ul { margin: .2rem 0; padding-left: 1.2rem; }
tr.scelta td { background: var(--highlight); }
td .filtra { background: none; border: 0; color: var(--muted); padding: 0 .2rem; margin: 0; min-height: 0; cursor: pointer; vertical-align: middle; }
td .filtra:hover { color: var(--link); }
</style>
