<!-- Scollegare o eliminare una fonte, o tutte quelle di un gruppo in una volta (REQ-AGG-10). Un solo punto, in «Fonti e
     corpus», con prima i numeri di che cosa cambierebbe e due strade affiancate: scollegare (consigliato) conserva tutto e
     si annulla; eliminare è definitivo, chiede di scrivere il nome e lascia le schede su cui qualcuno ha lavorato.
     Le conseguenze dette prima dell'azione e la conferma per ciò che non si annulla seguono Norman 1983
     (doi:10.1145/2163.358092) e Nielsen, Molich 1990 (doi:10.1145/97243.97281).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { ListChecks, LoaderCircle, Plug, Trash2, Unplug, X } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { get, post, type Attivita, type RiepilogoRimozione } from '../api'
import { segui } from '../attivita'
import { numero } from '../fonti'

const props = defineProps<{ tipo: 'fonte' | 'gruppo'; id: number; nome: string; versione?: number | null }>()
const emit = defineEmits<{ cambiata: []; chiudi: [] }>()

const r = ref<RiepilogoRimozione | null>(null)
const motivo = ref('')
const scritto = ref('')
const errore = ref('')
const esito = ref('')
const occupato = ref(false)
const inCoda = ref(false)
const fmt = numero
const base = computed(() => (props.tipo === 'fonte' ? `fonti/${props.id}` : `gruppi/${props.id}`))
const quante = computed(() => r.value?.fonti.length ?? 0)
const tutteSpente = computed(() => !!r.value && r.value.attive === 0)
const confermato = computed(() => scritto.value.trim() === props.nome.trim())
const oggetto = computed(() => (props.tipo === 'fonte' ? 'la fonte' : `le ${quante.value} fonti del gruppo`))

async function carica() {
  try { r.value = await get<RiepilogoRimozione>(`${base.value}/rimozione/`) } catch (e) { errore.value = (e as Error).message }
}
onMounted(carica)

async function collega(attiva: boolean) {
  if (!attiva && !motivo.value.trim()) { errore.value = 'Scrivi il motivo: resta visibile agli altri amministratori.'; return }
  errore.value = ''; esito.value = ''; occupato.value = true
  try {
    await post(`${base.value}/attiva/`, attiva ? { attiva } : { attiva, motivo: motivo.value.trim() })
    esito.value = attiva ? 'Ricollegata: conta di nuovo ovunque.' : 'Scollegata: i dati restano, si ricollega quando si vuole.'
    motivo.value = ''
    await carica(); emit('cambiata')
  } catch (e) { errore.value = (e as Error).message }
  finally { occupato.value = false }
}

function finito(a: Pick<Attivita, 'stato' | 'esito'>) {
  inCoda.value = false; occupato.value = false
  if (a.stato === 'errore') { errore.value = `Eliminazione non riuscita: ${a.esito}`; return }
  esito.value = `Eliminazione fatta: ${a.esito}.`
  emit('cambiata')
}
async function eliminaTutto() {
  if (!confermato.value) return
  errore.value = ''; esito.value = ''; occupato.value = true
  try {
    const risposta = await post<{ task: string; esito?: Record<string, number> }>(`${base.value}/elimina/`, { conferma: scritto.value })
    scritto.value = ''
    if (risposta.esito) {
      const e = risposta.esito
      finito({ stato: 'finita', esito: `${e.versioni} versioni, ${e.documenti} documenti; ${e.schede_eliminate} schede eliminate, ${e.schede_conservate} conservate` })
    } else { inCoda.value = true; segui(risposta.task, finito) }
  } catch (e) { errore.value = (e as Error).message; occupato.value = false }
}
</script>

<template>
  <section class="rimuovi" :aria-label="`Scollegare o eliminare «${nome}»`">
    <header>
      <strong>Scollegare o eliminare «{{ nome }}»</strong>
      <button type="button" class="chiudi" aria-label="Chiudi" @click="emit('chiudi')"><X :size="16" aria-hidden="true" /></button>
    </header>
    <p v-if="!r && !errore" class="muted"><LoaderCircle :size="14" class="gira" aria-hidden="true" /> Conto che cosa cambierebbe…</p>
    <template v-if="r">
      <p class="numeri">
        <template v-if="tipo === 'gruppo'">{{ quante }} fonti ({{ r.attive }} collegate) · </template>{{ fmt(r.versioni) }} versioni ·
        {{ fmt(r.documenti) }} documenti · {{ fmt(r.menzioni) }} menzioni · {{ fmt(r.schede.coinvolte) }} schede, di cui
        {{ fmt(r.schede.anche_altrove) }} anche in altre fonti
      </p>
      <div class="strade">
        <div class="strada">
          <h4><Unplug :size="16" aria-hidden="true" /> Scollega <span class="tag tenue">consigliato</span></h4>
          <p>{{ tipo === 'fonte' ? 'La fonte resta' : 'Le fonti restano' }} con versioni, schede e decisioni, ma non
            {{ tipo === 'fonte' ? 'conta' : 'contano' }} più in schede, reti, Esplora, mappe, date e controlli, e non si
            aggiorna di notte. Si ricollega quando si vuole, com'era.</p>
          <template v-if="!tutteSpente">
            <label>Motivo <input v-model="motivo" :placeholder="`perché scolleghi ${oggetto}`" /></label>
            <button type="button" :disabled="occupato" @click="collega(false)"><Unplug :size="15" aria-hidden="true" /> Scollega {{ oggetto }}</button>
          </template>
          <button v-if="r.attive < quante" type="button" class="secondary" :disabled="occupato" @click="collega(true)">
            <Plug :size="15" aria-hidden="true" /> Ricollega{{ tipo === 'gruppo' ? ` le ${quante - r.attive} scollegate` : '' }}</button>
        </div>
        <div class="strada pericolosa">
          <h4><Trash2 :size="16" aria-hidden="true" /> Elimina definitivamente</h4>
          <ul>
            <li>se ne vanno {{ fmt(r.versioni) }} versioni con documenti, frasi, menzioni, affermazioni e {{ fmt(r.anomalie) }} anomalie;</li>
            <li>{{ fmt(r.schede.da_eliminare) }} schede che resterebbero senza menzioni si eliminano;
              <strong>{{ fmt(r.schede.conservate) }}</strong> restano, perché qualcuno ci ha lavorato (decisioni, proposte, dati esterni, unioni);</li>
            <li v-if="r.reti_salvate">{{ r.reti_salvate }} reti salvate restano, ma senza queste versioni non si potranno ricalcolare;</li>
            <li v-if="r.edizioni_nel_catalogo">{{ r.edizioni_nel_catalogo === 1 ? "l'edizione resta" : `le ${r.edizioni_nel_catalogo} edizioni restano` }}
              nel catalogo, non più {{ r.edizioni_nel_catalogo === 1 ? 'seguita: si può reimportare' : 'seguite: si possono reimportare' }};</li>
            <li v-if="tipo === 'gruppo'">anche il gruppo si elimina.</li>
          </ul>
          <form @submit.prevent="eliminaTutto">
            <label>Per confermare scrivi <strong>{{ nome }}</strong>
              <input v-model="scritto" autocomplete="off" spellcheck="false" :aria-describedby="`nome-${tipo}-${id}`" /></label>
            <span :id="`nome-${tipo}-${id}`" class="sr-only">Il nome esatto, per evitare eliminazioni per sbaglio</span>
            <button type="submit" class="pericolo" :disabled="!confermato || occupato"><Trash2 :size="15" aria-hidden="true" /> Elimina</button>
          </form>
        </div>
      </div>
      <p v-if="tipo === 'gruppo' && versione" class="blocco">
        <RouterLink :to="{ name: 'revisione', query: { versione, vista: 'decidi', blocco: 'gruppo' } }">
          <ListChecks :size="15" aria-hidden="true" /> Decidi in blocco anomalie ed esito di tutte le edizioni del gruppo</RouterLink>
      </p>
    </template>
    <p v-if="inCoda" class="muted" role="status"><LoaderCircle :size="14" class="gira" aria-hidden="true" /> Eliminazione in corso: si vede anche tra le Attività.</p>
    <p v-if="esito" class="ok" role="status">{{ esito }}</p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </section>
</template>

<style scoped>
.rimuovi { grid-column: 1 / -1; border: 1px solid var(--line); border-radius: 8px; padding: .6rem .8rem; background: var(--surface); margin: .4rem 0; }
header { display: flex; justify-content: space-between; align-items: center; gap: .5rem; }
.chiudi { background: none; border: 0; padding: .2rem; min-height: 0; color: var(--muted); cursor: pointer; }
.numeri { font-size: .85rem; color: var(--muted); margin: .3rem 0 .5rem; font-family: var(--font-data); max-width: none; }
.strade { display: grid; grid-template-columns: repeat(auto-fit, minmax(17rem, 1fr)); gap: .6rem; }
.strada { border: 1px solid var(--line); border-radius: 6px; padding: .5rem .7rem; display: flex; flex-direction: column; gap: .4rem; }
.strada h4 { margin: 0; display: flex; align-items: center; gap: .35rem; font-size: .95rem; }
.strada p, .strada ul { margin: 0; font-size: .86rem; max-width: none; }
.strada ul { padding-left: 1.1rem; }
.strada label { display: flex; flex-direction: column; gap: .2rem; font-size: .85rem; }
.strada button { align-self: flex-start; display: inline-flex; gap: .3rem; align-items: center; }
.pericolosa { border-color: var(--crit); }
.pericolosa h4 { color: var(--crit); }
.pericolosa form { display: flex; flex-direction: column; gap: .4rem; }
button.pericolo { background: var(--crit); border-color: var(--crit); color: #fff; }
.tag.tenue { background: var(--highlight); color: var(--ink); font-weight: 400; }
.blocco { margin: .5rem 0 0; }
.blocco a { display: inline-flex; gap: .3rem; align-items: center; }
.ok { color: var(--ok); }
.gira { animation: gira 1.1s linear infinite; vertical-align: -2px; }
@keyframes gira { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .gira { animation: none; } }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
