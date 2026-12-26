<!-- Le decisioni personali sulle schede (REQ-MOD-08): valgono solo nella vista di chi le ha prese. Da qui si vedono
     tutte, si annullano e si propongono agli amministratori, una per una o più insieme (REQ-MOD-10, REQ-MOD-15);
     accanto, che cosa è successo alla proposta. Si arriva da Esplora, dalla scheda e dal menu dell'utente.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { TIPI_DECISIONE, elimina, get, post, proponibile, type Decisione } from '../api'
import { usaAttesa } from '../attesa'
import { aggiornaDaDecidere } from '../proposte'
import { sessione } from '../sessione'
import Rotella from './Rotella.vue'

type Filtro = 'tutte' | 'da-proporre' | 'attesa' | 'rifiutate'
const FILTRI: { id: Filtro; nome: string; vale: (d: Decisione) => boolean }[] = [
  { id: 'tutte', nome: 'Tutte', vale: () => true },
  { id: 'da-proporre', nome: 'Mai proposte', vale: d => proponibile(d) && d.proposta?.stato !== 'rifiutata' },
  { id: 'attesa', nome: 'In attesa di risposta', vale: d => !proponibile(d) },
  { id: 'rifiutate', nome: 'Rifiutate', vale: d => d.proposta?.stato === 'rifiutata' },
]
const decisioni = ref<Decisione[]>([])
const errore = ref('')
const errori = ref<string[]>([])
const stato = ref('')
const caricato = ref(false)
const filtro = ref<Filtro>('tutte')
const scelte = ref<number[]>([])
const nota = ref('')
const attesa = usaAttesa()

const quante = (f: Filtro) => decisioni.value.filter(FILTRI.find(x => x.id === f)!.vale).length
const mostrate = computed(() => decisioni.value.filter(FILTRI.find(x => x.id === filtro.value)!.vale))
const sceglibili = computed(() => mostrate.value.filter(proponibile))
const tutteScelte = computed(() => !!sceglibili.value.length && sceglibili.value.every(d => scelte.value.includes(d.id)))
const senzaNota = computed(() => decisioni.value.some(d => scelte.value.includes(d.id) && !d.nota))
const descrivi = (d: Decisione) => `${d.entita_scheda.label} ${TIPI_DECISIONE[d.tipo]}${d.bersaglio_scheda ? ` ${d.bersaglio_scheda.label}` : ''}`
const data = (iso: string) => iso ? new Date(iso).toLocaleDateString('it-IT') : ''

async function carica() {
  try {
    decisioni.value = await get<Decisione[]>('decisioni/')
    scelte.value = scelte.value.filter(i => decisioni.value.some(d => d.id === i && proponibile(d)))
  } catch (e) { errore.value = (e as Error).message }
  caricato.value = true
}
onMounted(carica)

function pulisci() { errore.value = ''; errori.value = []; stato.value = '' }
/** Cambiando filtro la scelta riparte: non si propone ciò che non si vede. */
function filtra(f: Filtro) { filtro.value = f; scelte.value = [] }
function scegliTutte() { scelte.value = tutteScelte.value ? [] : sceglibili.value.map(d => d.id) }

async function proponi() {
  pulisci()
  try {
    const r = await attesa.durante('proponi', () => post<{ proposte: unknown[]; errori: { id: number; errore: string }[] }>(
      'decisioni/proponi/', { ids: scelte.value, nota: nota.value.trim() }))
    const n = r.proposte.length
    if (n) stato.value = n === 1
      ? `Proposta inviata: ${sessione.value.amministratore ? 'è tra le proposte da decidere' : 'la decide un amministratore'}.`
      : `${n} proposte inviate: ${sessione.value.amministratore ? 'sono tra le proposte da decidere' : 'le decide un amministratore'}.`
    errori.value = r.errori.map(x => {
      const d = decisioni.value.find(y => y.id === x.id)
      return `${d ? descrivi(d) : `Decisione ${x.id}`}: ${x.errore}`
    })
    scelte.value = []
    nota.value = ''
    if (sessione.value.amministratore) void aggiornaDaDecidere()
    await carica()
  } catch (e) { errore.value = (e as Error).message }
}
async function annulla(d: Decisione) {
  pulisci()
  try {
    await attesa.durante(`annulla-${d.id}`, () => elimina(`decisioni/${d.id}/`))
    stato.value = `Decisione annullata: ${descrivi(d)}.${proponibile(d) ? '' : ' La proposta già inviata resta all\'amministratore.'}`
    await carica()
  } catch (e) { errore.value = (e as Error).message }
}
</script>

<template>
  <section class="card" aria-labelledby="titolo-decisioni">
    <h2 id="titolo-decisioni">Le mie decisioni sulle schede</h2>
    <p class="muted small">Valgono solo nella tua vista: nelle schede e in <RouterLink to="/esplora?vista=personale">Esplora con le mie decisioni</RouterLink>.
      Per farle valere per tutti, sceglile e proponile: un amministratore le accetta o le rifiuta con un motivo. Una
      decisione accettata entra nella base comune ed esce da questo elenco: la ritrovi tra le
      <RouterLink :to="{ path: '/amministrazione', query: { scheda: 'proposte', tipi: 'scheda', stato: 'accettata' } }">proposte accettate</RouterLink>.</p>

    <template v-if="decisioni.length">
      <div class="filtri-decisioni" role="group" aria-label="Quali decisioni">
        <button v-for="f in FILTRI" :key="f.id" type="button" class="secondary" :class="{ attivo: filtro === f.id }"
                :aria-pressed="filtro === f.id" @click="filtra(f.id)">{{ f.nome }} <span class="muted">{{ quante(f.id) }}</span></button>
      </div>
      <div v-if="scelte.length" class="barra-proposta">
        <label v-if="senzaNota" class="nota">Nota per l'amministratore (facoltativa)
          <input v-model="nota" type="text" maxlength="500" placeholder="vale per le decisioni scelte che non hanno una nota" /></label>
        <button type="button" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di('proponi')" @click="proponi">
          {{ scelte.length === 1 ? 'Proponi all\'amministratore' : `Proponi ${scelte.length} decisioni all'amministratore` }}</button>
      </div>
    </template>
    <p v-if="stato" class="ok small" role="status">{{ stato }}</p>
    <div v-if="errori.length" class="avviso" role="alert"><p>Non proposte:</p><ul><li v-for="e in errori" :key="e">{{ e }}</li></ul></div>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>

    <table v-if="mostrate.length" class="elenco-decisioni">
      <thead><tr>
        <th><input v-if="sceglibili.length" type="checkbox" :checked="tutteScelte" aria-label="Scegli tutte quelle da proporre" @change="scegliTutte" /></th>
        <th>Scheda</th><th>Decisione</th><th>Nota</th><th>Presa il</th><th>Proposta</th><th><span class="sr-only">Comandi</span></th>
      </tr></thead>
      <tbody>
        <tr v-for="d in mostrate" :key="d.id">
          <td><input v-if="proponibile(d)" v-model="scelte" type="checkbox" :value="d.id" :aria-label="`Scegli: ${descrivi(d)}`" /></td>
          <td><RouterLink :to="`/schede/${d.entita}`">{{ d.entita_scheda.label }}</RouterLink></td>
          <td>{{ TIPI_DECISIONE[d.tipo] }} <RouterLink v-if="d.bersaglio_scheda" :to="`/schede/${d.bersaglio_scheda.id}`">{{ d.bersaglio_scheda.label }}</RouterLink>
            <span v-for="a in d.avvisi" :key="a.codice" class="avviso-riga small">{{ a.messaggio }}</span></td>
          <td class="nota-propria">{{ d.nota }}</td>
          <td class="data">{{ data(d.aggiornata_il) }}</td>
          <td>{{ d.proposta?.stato ?? 'mai proposta' }}<span v-if="d.proposta?.motivazione" class="muted small"> · {{ d.proposta.motivazione }}</span></td>
          <td><button type="button" class="secondary" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di(`annulla-${d.id}`)"
                      :aria-label="`Annulla: ${descrivi(d)}`" @click="annulla(d)">Annulla</button></td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="!caricato"><Rotella testo="Carico le tue decisioni…" /></p>
    <p v-else-if="decisioni.length" class="muted">Nessuna decisione con questo filtro.</p>
    <p v-else-if="!errore" class="muted">Nessuna decisione personale. Si prendono dalla pagina di una
      <RouterLink to="/schede">scheda</RouterLink>, nel riquadro «Le mie decisioni»: unire, separare o togliere dalle reti.</p>
  </section>
</template>

<style scoped>
.filtri-decisioni { display: flex; flex-wrap: wrap; gap: .4rem; margin: .6rem 0; }
.filtri-decisioni .attivo { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); }
.barra-proposta { display: flex; flex-wrap: wrap; gap: .6rem; align-items: flex-end; padding: .6rem; margin-bottom: .6rem;
  background: var(--highlight); border-radius: var(--radius); }
.barra-proposta .nota { flex: 1 1 18rem; }
.data { white-space: nowrap; }
.avviso-riga { display: block; color: var(--warn); }
.ok { color: var(--ok); }
/* telefono: una decisione per blocco, con la casella a sinistra, invece di una tabella da scorrere di lato */
@media (max-width: 640px) {
  .elenco-decisioni, .elenco-decisioni tbody { display: block; }
  .elenco-decisioni th:not(:first-child) { display: none; }
  .elenco-decisioni tbody tr { display: grid; grid-template-columns: 2.4rem 1fr; padding: .5rem 0; border-bottom: 1px solid var(--line); }
  .elenco-decisioni td { grid-column: 2; border: 0; padding: .15rem 0; }
  .elenco-decisioni td:first-child { grid-column: 1; grid-row: 1 / span 6; }
  .elenco-decisioni .nota-propria:empty { display: none; }
}
</style>
