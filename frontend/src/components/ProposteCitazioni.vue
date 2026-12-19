<!-- Proposte sulla marcatura dei passi (REQ-MOD-13). Un amministratore vede ogni proposta nel suo passo, con il tratto
     evidenziato, la marcatura di prima e quella proposta, gli avvisi e la nota, e la accetta o la rifiuta (rifiutare
     chiede il motivo). Chi non amministra vede le sue proposte, con l'esito, e ritira quelle ancora in attesa.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { ArrowRight } from 'lucide-vue-next'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { elimina, get, post, type Page, type PropostaCitazione } from '../api'
import { TIPO_ENTITA } from '../etichette'
import { aggiornaDaDecidere } from '../proposte'
import { sessione } from '../sessione'

const TIPO: Record<string, string> = { ...TIPO_ENTITA, institution: 'istituzione' }
const proposte = ref<PropostaCitazione[]>([])
const totale = ref(0)
const stato = ref<'in attesa' | ''>('in attesa')
const motivazioni = reactive<Record<number, string>>({})
const errore = ref('')
const caricando = ref(false)
const amministratore = computed(() => sessione.value.amministratore)

async function carica() {
  errore.value = ''
  caricando.value = true
  try {
    const r = await get<Page<PropostaCitazione>>('proposte-citazioni/', stato.value ? { stato: stato.value } : {})
    proposte.value = r.results
    totale.value = r.count
  } catch (e) { errore.value = (e as Error).message } finally { caricando.value = false }
}
onMounted(carica)
watch(stato, carica)

async function decidi(p: PropostaCitazione, esito: 'accettata' | 'rifiutata') {
  errore.value = ''
  try {
    await post(`proposte-citazioni/${p.id}/esito/`, { esito, motivazione: motivazioni[p.id] ?? '' })
    void aggiornaDaDecidere()
    await carica()
  } catch (e) { errore.value = (e as Error).message }
}
async function ritira(p: PropostaCitazione) {
  errore.value = ''
  try { await elimina(`proposte-citazioni/${p.id}/`); await carica() } catch (e) { errore.value = (e as Error).message }
}
const data = (s: string | null) => (s ? new Date(s).toLocaleDateString('it-IT') : '')
const verso = (p: PropostaCitazione) => p.entita_scheda
  ? { label: p.entita_scheda.label, tipo: TIPO[p.entita_scheda.kind] ?? p.entita_scheda.kind, id: p.entita_scheda.id }
  : { label: p.nuova_label, tipo: TIPO[p.nuova_kind] ?? p.nuova_kind, id: null }
</script>

<template>
  <section class="card proposte-citazioni" aria-labelledby="titolo-citazioni">
    <h2 id="titolo-citazioni">{{ amministratore ? 'Proposte sulle citazioni' : 'Le mie proposte sulle citazioni' }}</h2>
    <p class="muted small">
      <template v-if="amministratore">Chi legge propone di marcare un tratto di un passo, o di ricondurlo a un'altra scheda.
        Accettando, le marcature toccate dal tratto lasciano il posto a quella proposta (restano fotografate qui) e le reti
        si ricalcolano; una scheda nuova si crea, provvisoria. Per rifiutare serve una motivazione, che chi ha proposto legge.</template>
      <template v-else>Si propongono dal Lettore: scegli un tratto del testo, o una menzione, e la scheda giusta. Le decide un amministratore.</template>
    </p>
    <div class="filtro" role="group" aria-label="Quali proposte">
      <label><input v-model="stato" type="radio" value="in attesa" /> in attesa</label>
      <label><input v-model="stato" type="radio" value="" /> tutte</label>
    </div>
    <p v-if="caricando && !proposte.length" class="muted">Carico le proposte…</p>
    <p v-else-if="!proposte.length" class="muted">{{ stato ? 'Nessuna proposta in attesa.' : 'Nessuna proposta.' }}</p>
    <ul v-else class="elenco">
      <li v-for="p in proposte" :key="p.id" class="proposta">
        <p class="passo"><span class="muted">{{ p.contesto.prima }}</span><mark>{{ p.contesto.testo }}</mark><span class="muted">{{ p.contesto.dopo }}</span></p>
        <p class="cambio">
          <span v-if="p.prima.length" class="da">{{ p.prima.map(m => `«${m.surface}» ${m.label}`).join(' · ') }}</span>
          <span v-else class="da muted">non marcato</span>
          <ArrowRight :size="15" aria-label="diventa" />
          <strong>«{{ p.testo }}»</strong>{{ ' ' }}
          <RouterLink v-if="verso(p).id" :to="`/schede/${verso(p).id}`">{{ verso(p).label }}</RouterLink>
          <template v-else>{{ verso(p).label }} <span class="nuova">scheda nuova</span></template>
          <small class="muted">{{ ` (${verso(p).tipo})` }}</small>
        </p>
        <p class="muted small">
          {{ p.fonte }} · <RouterLink v-if="p.documento" :to="{ name: 'lettore', params: { version: p.versione }, query: { documento: String(p.documento) } }">{{ p.documento_xml_id }}</RouterLink>
          <template v-else>{{ p.documento_xml_id }}</template>
          · <template v-if="amministratore">{{ p.autore_nome }}, </template>{{ data(p.creata_il) }}</p>
        <p v-if="p.nota" class="nota">{{ p.nota }}</p>
        <ul v-if="p.avvisi.length" class="avvisi"><li v-for="a in p.avvisi" :key="a.codice + a.messaggio" :class="a.livello">{{ a.messaggio }}</li></ul>
        <div v-if="p.stato === 'in attesa' && amministratore" class="decidi">
          <input v-model="motivazioni[p.id]" type="text" placeholder="motivazione (serve per rifiutare)" :aria-label="`Motivazione per la proposta «${p.testo}»`" />
          <button type="button" @click="decidi(p, 'accettata')">Accetta</button>
          <button type="button" class="secondary" @click="decidi(p, 'rifiutata')">Rifiuta</button>
        </div>
        <p v-else-if="p.stato === 'in attesa'" class="small">In attesa di decisione.
          <button v-if="p.mia" type="button" class="link" @click="ritira(p)">Ritira</button></p>
        <p v-else class="small esito" :class="p.stato">{{ p.stato }}<span v-if="p.decisa_da_nome" class="muted"> · {{ p.decisa_da_nome }}, {{ data(p.decisa_il) }}</span>
          <span v-if="p.motivazione" class="muted"> · {{ p.motivazione }}</span></p>
      </li>
    </ul>
    <p v-if="totale > proposte.length" class="muted small">Le prime {{ proposte.length }} di {{ totale }}.</p>
    <p v-if="errore" class="error">{{ errore }}</p>
  </section>
</template>

<style scoped>
.filtro { display: flex; gap: 1rem; margin: .3rem 0 .6rem; }
.filtro label { flex-direction: row; align-items: center; gap: .3rem; display: inline-flex; }
.filtro input { min-height: 0; padding: 0; margin: 0; }
.elenco { list-style: none; padding: 0; margin: 0; }
.proposta { border-top: 1px solid var(--line); padding: .7rem 0; }
.passo { font-family: var(--font-text, inherit); margin: 0 0 .3rem; max-width: none; }
.passo mark { background: var(--highlight); color: var(--ink); padding: 0 .1rem; border-bottom: 2px solid var(--rubric); }
.cambio { display: flex; flex-wrap: wrap; align-items: center; gap: .35rem; margin: 0 0 .2rem; }
.da { text-decoration: line-through; text-decoration-color: var(--muted); }
.da.muted { text-decoration: none; font-style: italic; }
.nuova { font-size: .72rem; border: 1px dashed currentColor; border-radius: 3px; padding: 0 .25rem; }
.nota { font-style: italic; margin: .2rem 0; }
.avvisi { margin: .2rem 0; padding-left: 1.1rem; font-size: .85rem; }
.avvisi .attenzione { color: var(--warn, #8a5a00); }
.decidi { display: flex; flex-wrap: wrap; gap: .4rem; align-items: center; margin-top: .3rem; }
.decidi input { flex: 1 1 14rem; max-width: 24rem; }
.esito.accettata { color: var(--ok, #2f6b3a); }
.link { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; padding: 0; text-decoration: underline; min-height: 0; }
</style>
